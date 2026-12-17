# Checking Readiness Status and Executing the First Write–Read Round Trip

> **Chapter:** Installation and Tools  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Context:** InfluxDB serves time-series data for metrics, sensors, and events. To reliably use tags, fields, timestamps, Telegraf, retention, dashboards, and alerts, you must first prove that a **point travels end-to-end from the client to the database and can be read back**. This lab provides separate examples for **InfluxDB OSS 2.x**, **InfluxDB 3 Core**, and **InfluxDB OSS 1.x**.

## 1. Goal: “Started” Is Different from “Application-Ready”

In a factory monitoring project, an operations team launches InfluxDB and sees the process is alive. Yet the dashboard stays blank: the write token works while the read token is wrong; the bucket was never created; or the gateway sends timestamps in the wrong unit. Simply seeing a server open a port does not prove the system is operational.

By the end of this lesson, learners will be able to:

1. Identify the **InfluxDB generation/product**, HTTP address, CLI version, and required authentication details.
2. Separate **process up**, **health endpoint**, **data access permissions**, **write accepted**, and **readback visible** into distinct verification checks.
3. Send a valid line protocol point with **measurement/table, tags, fields, and timestamp**; read the exact point back with **Flux (OSS 2.x)** or **SQL (3 Core)**.
4. Know when **InfluxQL (OSS 1.x)** applies, and why v1/v2 commands must not be pasted verbatim into native v3.
5. Diagnose **connection refused**, **401/403**, **404**, **400/422**, **204 with missing data**, time-window, retention, precision, and query-filter issues.
6. Expand the check into a practical **smoke test** before configuring Telegraf, Grafana, checks/alerts, or real sensor ingestion.

This lesson verifies an **already installed and running InfluxDB environment**; it does not mandate a specific OS, container runtime, or deployment topology. Commands illustrate **Bash/Linux/macOS** with curl; on Windows PowerShell, invoke **curl.exe** instead of PowerShell's curl alias and adapt environment variable syntax.

## 2. Six Readiness Layers to Verify

~~~mermaid
flowchart TD
    A["1. InfluxDB process/container running"] --> B["2. Port and HTTP endpoint reachable"]
    B --> C["3. Health returns valid status"]
    C --> D["4. Auth and target bucket/database valid"]
    D --> E["5. Line protocol write accepted"]
    E --> F["6. Query returns exact point, timestamp, tags, fields"]
    F --> G["Ready to connect Telegraf/dashboards/alerts"]
~~~

| Layer | Question to Answer | Appropriate Signal | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| 1. Process | Is the server/service running? | Process, service, or container is active | Not certain it is listening on HTTP |
| 2. Connectivity | Can the client reach the right host and port? | HTTP responds without timeout | Not certain permissions or schema are valid |
| 3. Health | Does the endpoint report the server can serve? | Valid **version-specific** health response | Does not prove write/read token permissions |
| 4. Target + auth | Are the bucket/database and credentials usable? | Targets list cleanly or API confirms valid rights | Does not prove payload writes succeed |
| 5. Write | Was a valid point accepted? | HTTP **204 No Content** from write API | Does not prove queries can read the point back |
| 6. Readback | Does a query retrieve the written point? | Row returned with exact fields, tags, timestamp | Does not prove production throughput/SLAs |

**Completion criterion:** you must reach layer **6**. A passing health check only verifies service liveness; readback catches mistakes such as writing to the wrong bucket, wrong database, wrong precision, or filtering the wrong field.

## 3. Identify Version and Tools Before Typing Commands

The “InfluxDB” product name spans multiple generations with different APIs and data layouts:

| Property | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Common local HTTP URL | http://localhost:8086 | http://localhost:8086 | http://localhost:8181 |
| Write target | **database** + retention policy | **organization** + **bucket** | **database** |
| Write endpoint | **POST /write** | **POST /api/v2/write** | **POST /api/v3/write_lp** |
| Read endpoint in lesson | **GET /query** | **POST /api/v2/query** | **GET /api/v3/query_sql** |
| Language | **InfluxQL** | **Flux** | **SQL** or **InfluxQL**, **Flux unsupported in 3 Core** |
| Quick health check | **GET /ping** (typically 204) | **GET /health** (pass/fail JSON) | **GET /health** (typically 200 with OK body, requires token by default) |
| Characteristic CLI | **influx** (v1) | **influx** (v2) | **influxdb3** |

**Ports are typical defaults**, not definitive proof of version: a server can use custom ports or sit behind a reverse proxy. Identify by deployment manifest and version endpoint rather than guessing solely from ports.

Verify curl is present:

~~~bash
curl --version
~~~

Check the matching CLI if installed:

~~~bash
# InfluxDB OSS 2.x:
influx version

# InfluxDB 3 Core:
influxdb3 --version
~~~

If using Docker, inspect container state with your container tooling; if running as an OS service, inspect the corresponding service unit. This lesson **assumes no specific container or service names** and provides no container/volume deletion commands.

### 3.1. Example Assumptions and Naming Conventions

Using consistent illustrative names:

| Parameter | Illustrative Value |
| --- | --- |
| OSS 2.x endpoint | **http://localhost:8086** |
| OSS 2.x organization | **plant-ops** |
| OSS 2.x bucket | **readiness_lab** |
| InfluxDB 3 Core endpoint | **http://localhost:8181** |
| InfluxDB 3 Core database | **readiness_lab** |
| Measurement (1.x/2.x), table (3 Core) | **first_probe** |
| Tag keys | **site**, **device** |
| Tag values | **lab-a**, **demo-01** |
| Fields | **temperature_c=26.4**, **ok=true** |
| Test query window | **Last 15 minutes** |

In each environment, **follow only the branch matching the running version**. Local commands work only once the server is installed/started, the port is open, and targets/tokens exist. There is no requirement to run all three InfluxDB generations on the same machine.

## 4. Reading Health Checks Accurately by Version

### 4.1. InfluxDB OSS 2.x: GET /health

~~~bash
curl -sS -i 'http://localhost:8086/health'
~~~

A healthy OSS 2.x server typically returns **HTTP 200** and JSON containing fields such as **status: "pass"**, **name**, **message**, and **version** (details may vary across releases). On **503/fail**, the server answers HTTP yet is not healthy—inspect logs. **401/403** may stem from a proxy or external access policy; inspect the actual architecture.

Never conclude from a successful **GET /health** that a token has bucket read rights. The write/read round trip below checks actual data permissions.

### 4.2. InfluxDB 3 Core: Authenticated GET /health

~~~bash
export INFLUXDB3_AUTH_TOKEN='REPLACE_WITH_INFLUXDB3_CORE_TOKEN'
curl -sS -i 'http://localhost:8181/health' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

**InfluxDB 3 Core requires authentication by default** on its health endpoint. A healthy response is typically **HTTP 200** with body **OK**. Receiving **401** without a token indicates **missing authentication**, not a stopped server. Receiving **403** with a token calls for inspecting token permissions.

To inspect 3 Core version metadata, use **GET /ping**, not HEAD:

~~~bash
curl -sS -i 'http://localhost:8181/ping' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

In InfluxDB 3 Core, **GET /ping** returns **HTTP 200** with build/version metadata in JSON and headers; **HEAD /ping can return 404**, so avoid legacy habits of probing health with HEAD. If targeting InfluxDB 3 Cloud instead of 3 Core, health endpoints also differ; consult product-specific docs.

### 4.3. InfluxDB OSS 1.x: GET /ping

~~~bash
curl -sS -i 'http://localhost:8086/ping'
~~~

On OSS 1.x, **GET /ping** normally returns **HTTP 204 No Content** with version headers. Adding **?verbose=true** can return HTTP 200. In some 1.8 builds, **/health** also returns pass/fail JSON; on 1.x, **/ping** remains the standard probe, though it does not prove any database exists yet.

### 4.4. Interpreting Common Responses

| Result | Likely Meaning | Remediation |
| --- | --- | --- |
| **Connection refused** | Nothing listening at host/port, or wrong bind | Check service, port mapping, bind address |
| **Timeout** | Network/firewall/proxy drop or stalled server | Trace path from client to server, routing/TLS |
| **HTTP 200** from health | Endpoint healthy per product rules | Still must test write and readback |
| **HTTP 204** from v1 /ping | v1 ping succeeded; empty body | Proceed to DB and write/query tests |
| **HTTP 401** from v3 /health | Missing or invalid token | Provide valid Authorization Bearer token |
| **HTTP 403** | Authenticated but insufficient privileges | Check token role/scope |
| **HTTP 404** | Wrong URL/path, wrong version, unrouted proxy | Cross-check target API |
| **HTTP 5xx** | Server or downstream backend failure | Inspect server logs and telemetry |

**Rule:** inspect **status code, body, and headers together**. An empty body on **204** does not mean missing data or failure.

## 5. Before the Write/Read Round Trip: Auth, Data Target, and Clocks

### 5.1. Preparing Organization/Bucket for OSS 2.x

Assume OSS 2.x has completed onboarding with organization **plant-ops** and a token holding **read/write** access on the test bucket. Create bucket **readiness_lab** if absent via UI or configured CLI:

~~~bash
influx bucket create --name readiness_lab --org plant-ops --retention 168h
~~~

**168h = 7 days.** If the bucket already exists, verify its name and permissions; **do not duplicate it**. A **write-only** token may yield 204 on write yet return 403 on query; for a full round trip, use a token with **both read and write permissions**, or two distinct tokens with clearly documented roles.

In Bash, export the token for the examples below:

~~~bash
export INFLUX_TOKEN='REPLACE_WITH_OSS_2X_READ_WRITE_TOKEN'
~~~

Never commit real tokens to docs/repositories or paste tokens into shared commands. In production, use a secret manager and TLS; localhost HTTP is strictly for local labs.

### 5.2. Preparing the Database for InfluxDB 3 Core

InfluxDB 3 Core uses **databases** rather than v2 native buckets. Assume an admin token has been created and the CLI is configured via environment variables or flags:

~~~bash
export INFLUXDB3_AUTH_TOKEN='REPLACE_WITH_INFLUXDB3_CORE_TOKEN'
influxdb3 create database --retention-period 7d readiness_lab
~~~

In 3 Core, **the retention period is set at database creation and cannot be changed afterward**; the lab uses 7 days for current test data. If the database already exists, confirm its name and retention without re-running creation. Creating databases requires an **admin token**, whereas write/query tokens follow deployment API permissions.

You can list databases via **influxdb3 show databases** or the management HTTP API with sufficient permissions. This lesson focuses on write/query and does not require issuing new admin tokens or deleting databases.

### 5.3. Checking Time

Sample writes omitting timestamps rely on the current time assigned by InfluxDB/the agent. Querying the **last 15 minutes** yields results only if client and server clocks align reasonably.

In production, synchronize UTC via NTP and specify explicit timestamp precision. For example, a hardcoded **2025-01-01** date from documentation **will not appear in a `-15m` query in 2026**, and may even exceed retention. That is why this lab omits timestamps on the first probe to get fresh data immediately.

## 6. Understanding the Test Point Before Writing

**One InfluxDB line protocol line** valid for both OSS 2.x and 3 Core:

~~~text
first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true
~~~

Anatomy:

| Part | Value | Meaning |
| --- | --- | --- |
| Measurement/table | **first_probe** | Table/measurement name for the lab |
| Tag keys/values | **device=demo-01**, **site=lab-a** | Identify source and site |
| Field set | **temperature_c=26.4**, **ok=true** | Float and boolean fields |
| Timestamp | **Omitted** | Server assigns current time upon ingestion |

The first space separates measurement/tags from fields. Commas separate tag pairs or field pairs. Field **temperature_c** is float; **ok** is boolean; **device/site** are tag strings. Do not confuse **tag keys** with field keys or wrap tag values in double quotes.

If supplying a numeric timestamp, declare precision on the write API: **OSS 2.x** accepts **s**, **ms**, **us**, **ns**, defaulting to **ns**; **3 Core native** accepts **second**, **millisecond**, **microsecond**, **nanosecond**, or **auto**, defaulting to auto. Never copy v2 precision strings blindly to native v3.

~~~mermaid
sequenceDiagram
    participant C as curl/Telegraf
    participant I as InfluxDB
    participant Q as Flux or SQL
    C->>I: POST line protocol: first_probe + tags + fields
    I-->>C: 204 No Content on write success
    C->>Q: Query 15-minute window + device=demo-01
    Q->>I: Read data by measurement/table
    I-->>Q: Row with time, device, temperature_c
    Q-->>C: CSV/JSON confirming readback
~~~

## 7. Primary Lab A — InfluxDB OSS 2.x

### 7.1. Step A1: Health and Bucket

Confirm `/health` passed, **plant-ops**, **readiness_lab**, and a read/write **INFLUX_TOKEN** exist. If the port is not 8086, update the URL in all commands below. Confirm the client hits the intended server using health and version info.

### 7.2. Step A2: Writing a Point via API v2

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=readiness_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true'
~~~

Expect **HTTP 204 No Content** if the point is valid. **precision=ns** illustrates the v2 default; since the line **has no timestamp**, no nanosecond conversion occurs.

**Do not treat 204 as proof that data is visible on a dashboard.** 204 indicates the write API accepted the point per endpoint contract, while a dashboard still needs an accurate query and refresh.

### 7.3. Step A3: Reading Back with Flux

~~~bash
curl -sS --request POST \
  'http://localhost:8086/api/v2/query?org=plant-ops' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary '
from(bucket: "readiness_lab")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "first_probe" and
    r._field == "temperature_c" and
    r.device == "demo-01" and
    r.site == "lab-a"
  )
  |> keep(columns: ["_time", "_value", "device", "site"])
'
~~~

Expect an **annotated CSV** response containing at least one row with **device=demo-01**, **site=lab-a**, **_value=26.4**, and **_time** near the write timestamp. Header lines starting with **#datatype/#group/#default** are valid Flux CSV metadata; do not mistake them for parse errors.

If the query returns no matching data rows:

1. Check **org and bucket** in the URL and query.
2. Check **first_probe**, field **temperature_c**, and tags **device/site** for exact case.
3. Widen **range(start: -1h)** in case of clock skew or delay between commands.
4. Check retention, read token rights, and prior write logs.
5. If a numeric timestamp was sent, double-check **precision**.

### 7.4. Step A4: Inspecting in the UI and Connecting Dashboards

Open OSS 2.x Data Explorer, select bucket **readiness_lab**, filter measurement **first_probe**, field **temperature_c**, and the **last 15 minutes**. Pick time-series visualization and inspect **demo-01**. If the Flux table shows rows while the chart stays blank, inspect panel time range, series selection, timezone, data source config, and refresh interval instead of writing repeatedly.

## 8. Primary Lab B — InfluxDB 3 Core

### 8.1. Step B1: Authenticated Health and Database

Ensure **INFLUXDB3_AUTH_TOKEN** is exported, call **GET /health** or **GET /ping** per Section 4, and verify database **readiness_lab** exists per Section 5. For InfluxDB 3 Core, the default HTTP API port is typically **8181**. Do not pass organization/bucket parameters to native v3 endpoints.

### 8.2. Step B2: Writing via /api/v3/write_lp

~~~bash
curl -sS -i --request POST \
  'http://localhost:8181/api/v3/write_lp?db=readiness_lab&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true'
~~~

Expect **HTTP 204 No Content**. Parameter **accept_partial=false** instructs the server to **reject the entire batch if any line is invalid**; this keeps smoke tests from mistaking partial batch ingestion for full success. For a single valid line like the example, behavior is identical.

**InfluxDB 3 Core auto-creates tables/columns from line protocol** in implicit schema mode (default), though the database must exist and the token must permit writes. Float fields, booleans, and tag columns are inferred from the payload; avoid mixing field types across later writes to the same table.

### 8.3. Step B3: Reading via the SQL HTTP API

~~~bash
curl -sS --get 'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=readiness_lab' \
  --data-urlencode "q=SELECT time, device, site, temperature_c FROM first_probe WHERE time >= NOW() - INTERVAL '15 minutes' AND device = 'demo-01' AND site = 'lab-a' ORDER BY time DESC LIMIT 10" \
  --data-urlencode 'format=json'
~~~

Expect JSON containing a row with **time**, **device**, **site**, and **temperature_c**, showing value **26.4**. InfluxDB 3 Core SQL queries **table first_probe**, tag columns **device/site**, field column **temperature_c**, and column **time**. Do not use Flux syntax **from(bucket:...)** on Core.

If the SQL query finds no rows, first run a simpler query against the **exact database**:

~~~bash
curl -sS --get 'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=readiness_lab' \
  --data-urlencode 'q=SELECT * FROM first_probe LIMIT 10' \
  --data-urlencode 'format=json'
~~~

When the raw query returns points while the 15-minute query returns empty, the cause is usually **time range**, **timestamp**, **tag filter**, or old data—do not assume the server failed to write.

### 8.4. Step B4: Understanding the Limits of “Readback = Success”

InfluxDB 3 Core writes through components such as write buffers, WAL, and Parquet; 204 from the v3 API means a valid write was accepted and becomes queryable per endpoint guarantees. However, durability across machine failures, backups, long-range historical queries, and recovery remain **separate checks**. The **no_sync** write option can alter WAL durability timing; the smoke test leaves the default enabled so checks are not weakened.

In 3 Core, query-range limits and long-term analytics depend on edition/configuration; a 15-minute lab query does not prove multi-month storage or historical query capability.

## 9. Reference Branch — InfluxDB OSS 1.x via InfluxQL

If your system runs **InfluxDB OSS 1.x**, the v2/v3 commands above do not apply verbatim. Example against a local v1 API with **authentication disabled or properly configured credentials**:

**Step C1 — Ping:**

~~~bash
curl -sS -i 'http://localhost:8086/ping'
~~~

Expect **HTTP 204**. In OSS 1.x, check permissions and create database **readiness_lab** if missing:

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'q=CREATE DATABASE readiness_lab'
~~~

If auth is enabled on v1, supply credentials per server config; never expect unauthenticated requests to succeed in production.

**Step C2 — Write:**

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/write?db=readiness_lab' \
  --data-binary 'first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true'
~~~

Expect **204**. The v1 endpoint takes **database** (and optionally retention policy), not **org/bucket** as in v2.

**Step C3 — Read via InfluxQL:**

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'db=readiness_lab' \
  --data-urlencode "q=SELECT temperature_c FROM first_probe WHERE time > now() - 15m"
~~~

Expect JSON returning **temperature_c=26.4** and a current timestamp. Add tag filters for **site** and **device** when distinguishing multiple sources.

**Remember:** V1, v2, and v3 all accept line protocol, yet target names, URLs, authentication, and query languages differ. The remainder of this lesson uses v2/v3 as the primary examples.

## 10. Precision Check: The “Write Succeeded, Data Landed in 1970” Bug

### 10.1. Same Instant, Different Units

Example timestamp **2025-01-01T00:00:00Z**:

| Timestamp Unit | Numeric Value | v2 Precision | Native v3 Precision |
| --- | ---: | --- | --- |
| Seconds | 1735689600 | **s** | **second** |
| Milliseconds | 1735689600000 | **ms** | **millisecond** |
| Microseconds | 1735689600000000 | **us** | **microsecond** |
| Nanoseconds | 1735689600000000000 | **ns** | **nanosecond** |

In v2, sending **1735689600000** (milliseconds) **without setting precision=ms** causes the v2 API to default to **ns**. The server interprets the timestamp as roughly **1970-01-01T00:28:55.6896Z** instead of 2025. Some configurations reject points outside retention; others accept them silently, hiding them from current-time queries.

In native v3, the default **auto** infers precision from magnitude; for safety in real pipelines, **specify precision explicitly**. Never rely on digit counts when ingesting timestamps near the Unix epoch or very old historical data.

### 10.2. Example Writing with Explicit Seconds Timestamp

The snippet below uses the client machine's **current UTC timestamp**:

~~~bash
NOW_SECONDS=$(date -u +%s)

# InfluxDB OSS 2.x: precision=s
curl -sS -i --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=readiness_lab&precision=s' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-binary "first_probe,device=demo-02,site=lab-a temperature_c=27.1 $NOW_SECONDS"
~~~

For InfluxDB 3 Core, the equivalent URL is **/api/v3/write_lp?db=readiness_lab&precision=second** with **Authorization: Bearer** and a v3 token, while the line protocol payload keeps the seconds timestamp. Use **date -u** only in Bash environments with a compatible `date` tool; in PowerShell, convert UTC to Unix epoch via .NET methods.

If real sensor timestamps drift, having the server assign `now` masks the clock issue. With sensors, test sensor-supplied timestamps as well and track **ingest_time − event_time** latency.

## 11. Extending to Telegraf, Dashboards, and Alerting

### 11.1. Distinguishing Manual Tests from Full Pipeline Tests

This lab uses curl to bypass the collector and answer “can InfluxDB accept writes and serve reads?” Moving to **Telegraf → InfluxDB** requires testing inputs, parsers, processors, buffers, outputs, and token permissions as well.

Example OSS 2.x Telegraf config collecting host RAM into the same lab bucket:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  omit_hostname = false

[[inputs.mem]]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "readiness_lab"
~~~

While Telegraf runs, inspect measurement **mem** over the last 15 minutes in Data Explorer/Flux. If curl write/read succeeds while Telegraf yields no metrics, isolate **agent config, input plugin, output URL, token, logs, or flush timing**. Never treat **telegraf --test** alone as proof that outputs wrote successfully, since test mode handles collection/display differently from continuous operation; verify data in the bucket via query.

For InfluxDB 3 Core, native output **outputs.influxdb_v3** uses **database** and a v3 token on Telegraf builds that include it; older Telegraf builds can use the documented v2 compatibility API. Never copy organization/bucket verbatim as native v3 flags.

### 11.2. Visualizing Once Queries Return Data

Connect a dashboarding tool (built-in InfluxDB UI on OSS 2.x or Grafana with the right data source). Verify the **right source/database**, time column, temperature value, and **device** tag to split series. Pick a **15-minute** range, matching display timezone, and refresh interval. If the query table returns rows while the panel stays empty, debug panel config instead of repeatedly writing points.

### 11.3. Alerting Is an Advanced Verification Layer

Writing **ok=true** does not automatically create alerts. Once data flows, test two independent rule types:

- **Threshold:** if **temperature_c > 32°C** over an appropriate window, fire an alert per device/site.
- **Missing data/deadman:** if a sensor reports every 10 seconds yet sends zero samples for 2 minutes, fire a connectivity alert.

InfluxDB OSS 2.x provides **Checks** and **Notification Rules**; on 3 Core, use Grafana Alerting or an edition-appropriate processing/alerting mechanism. Test notification delivery separately; passing curl write/read **does not prove alerts work**.

## 12. Common Incident Table: Scoping Faults by Symptom

| Symptom | Most Likely Cause | Practical Check |
| --- | --- | --- |
| **curl: connection refused** | Service stopped, wrong port, bind/port mapping | Check process/container, URL, firewall |
| **TLS handshake/certificate error** | http/https mismatch, untrusted internal CA | Check URL scheme, CA trust, proxy config |
| **/health 401 on v3 Core** | Token missing or invalid | Send **Authorization: Bearer** with valid token |
| **/ping returns 404 on HEAD in v3** | Wrong HTTP method | Use **GET /ping** |
| **Write 401/403** | Wrong token or missing target write scope | Check bucket/database rights and auth header type |
| **Write 404** | Wrong URL/API or missing target | Verify v2/v3 endpoint and bucket/db name |
| **Write 400** | Invalid line protocol, field type conflict, timestamp/precision | Inspect response body and raw payload |
| **Write 422 on v3** | Exceeded schema limits (tables/columns/tags/fields) | Check specific 3 Core schema error message |
| **Write 204, query empty** | Wrong time range, org/bucket/database, measurement, field, or tag | Query raw against right target, widen time range |
| **Query 401/403** | Token is write-only | Use a read-capable token or role |
| **Flux invalid on v3 Core** | Core lacks native Flux support | Use SQL/InfluxQL via v3 endpoints |
| **Values appear in 1970** | Millisecond timestamps interpreted as nanoseconds | Match numeric timestamp to URL precision |
| **Write succeeds, old points vanish** | Short retention or timestamps too old | Check bucket/database retention |
| **Dashboard empty, API query returns rows** | Panel filters, datasource, unit/timezone, refresh | View raw query table inside dashboard |
| **Multiple writes merge into one point** | Repeated test with identical tag/time, duplicate retries | Inspect point key; test with distinct run ID and valid timestamps |

In InfluxDB 3 Core, default **accept_partial** behavior may write valid lines in a batch while returning errors for invalid lines. When testing whole batches, pass **accept_partial=false** to reject the entire batch on any invalid line. Do not assume HTTP 400 on a multi-line batch means “zero lines were written” under default partial mode.

## 13. Acceptance Checklist for the First Write/Read Round Trip

Record results in the format below so another engineer can reproduce them:

| Verification Item | PASS Criterion | Evidence to Record in Runbook |
| --- | --- | --- |
| Version | Correct product, URL, API | Version/ping output and endpoint |
| Health | Version-appropriate status code/body | HTTP code + status summary line |
| Target | Org/bucket or database exists with intended retention | Target name and retention duration |
| Token | Write and read permissions verified | Scope/role, **never store real tokens** |
| Write | POST line protocol returns success code | HTTP 204, measurement/table, and test time |
| Read | Query returns the exact submitted point | time, device, site, temperature_c=26.4 |
| Timestamp | Valid instant, accurate unit, inside range | UTC timestamp from response |
| Schema | Correct tags and fields, no float/boolean mix-up | Raw query or field-type listing |
| Dashboard | Panel displays data properly when used | Query/panel and time range |
| Alert/collector | Verified independently if deployed | Telegraf metrics and rule test |

Illustrative result template:

~~~text
PRODUCT: InfluxDB OSS 2.x
HOST: http://localhost:8086
TARGET: org=plant-ops, bucket=readiness_lab
HEALTH: HTTP 200, status=pass
WRITE: HTTP 204
READ: 1+ rows, measurement=first_probe, device=demo-01, temperature_c=26.4
WINDOW: last 15 minutes
RESULT: PASS
~~~

**This template is an expected reference target**, not a log from a live run. When a check fails, record the last passing step, first error, and actual response so troubleshooting stays systematic.

## 14. Self-Check Exercises with Answers

**Exercise 1 — Health Is Not Enough.** An app sees OSS 2.x **/health** pass, yet Flux queries return 403. Is the system ready?

**Answer:** **Not application-ready**. Health only checks service liveness; you need a token authorized to read the target bucket. Writes and reads must also be verified independently.

**Exercise 2 — 204 Without a Body.** The write API returns **HTTP 204** with an empty response body. Is this an error?

**Answer:** No. **204 No Content** is the standard success response for write APIs. Proceed to query the target and time window to confirm the point.

**Exercise 3 — Wrong Generation.** You installed **InfluxDB 3 Core**, yet called **/api/v2/query** with Flux as in OSS 2.x. How do you fix it?

**Answer:** Call **/api/v3/query_sql** with SQL or a Core-supported InfluxQL endpoint. The native v3 target is a **database**, not an OSS 2.x org/bucket.

**Exercise 4 — Precision Bug.** A line protocol point carries **1735689600000** (ms in 2025), yet the v2 request omits precision. Why does Data Explorer show nothing in 2025?

**Answer:** V2 defaults to nanoseconds, interpreting the number as **1970**, or rejecting/dropping it via retention. Set **precision=ms**, or convert the timestamp accurately to ns.

**Exercise 5 — Missing Samples on Read.** Writing **first_probe,device=demo-01** succeeds, yet filtering **device=Demo-01** returns empty. Why?

**Answer:** Tag values are **case-sensitive**; **demo-01** and **Demo-01** are distinct values. Query the exact casing or normalize at the source.

**Exercise 6 — Point Overwrite Across Repeated Runs.** Two sources share the same measurement, identical tag set, and identical timestamp, with different temperature values; why don't two independent points appear?

**Answer:** Both share the **same point identity** (measurement/table + tag set + timestamp). TSM may merge/overwrite fields; 3 Core applies its own conflict rules. Add a tag distinguishing sources or supply distinct event timestamps instead of relying on identical-key retries.

**Exercise 7 — Choosing the Next Step.** curl write/read PASSED, yet Telegraf shows no metrics. What should you do?

**Answer:** Inspect Telegraf inputs/plugins, parser syntax, output URL/token, error logs, and flush interval. Since the direct API already PASSED, investigate the collector/pipeline first rather than assuming InfluxDB is down.

## 15. Official Reference Documentation

Docs and APIs may change across minor releases; verify against the exact product you operate:

1. [InfluxDB OSS 2.x — API quick start: health, write, Flux query](https://docs.influxdata.com/influxdb/v2/api/quick-start/).
2. [InfluxDB OSS 2.x — Write data through HTTP API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
3. [InfluxDB OSS 2.x — Query API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
4. [InfluxDB 3 Core — Server information: health and ping](https://docs.influxdata.com/influxdb3/core/api/server-information/).
5. [InfluxDB 3 Core — Write with /api/v3/write_lp](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
6. [InfluxDB 3 Core — SQL query with HTTP API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/).
7. [InfluxDB 3 Core — Create database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
8. [InfluxDB 3 Core — Write API, precision, accept_partial](https://docs.influxdata.com/influxdb3/core/api/write-data/).
9. [InfluxDB OSS 1.x — HTTP API and system](https://docs.influxdata.com/influxdb/v1/tools/api/).
10. [InfluxDB OSS 1.x — Get started with HTTP API](https://docs.influxdata.com/influxdb/v1/introduction/get-started/).
11. [Telegraf — Configuration and plugins](https://docs.influxdata.com/telegraf/v1/configuration/).

> **Practical conclusion:** A system passes the introductory readiness test only when **the server answers health appropriately, targets and tokens are valid, line protocol writes succeed, and a version-appropriate query reads back the exact tags, fields, and timestamp of the point**. That provides a solid base to expand into Telegraf collection, retention, alerting, and operational optimization.
