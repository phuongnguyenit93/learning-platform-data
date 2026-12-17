# InfluxDB 1.x /write and /query APIs

> **Chapter:** HTTP API. **Scope:** the two native HTTP endpoints of InfluxDB 1.x: **POST `/write`** for writing Line Protocol and **GET/POST `/query`** for executing InfluxQL. This lesson focuses on request structure, query parameters, authentication, responses, error handling, and hands-on practice with database/retention policy. v2 compatibility endpoints, Flux, and InfluxDB 3 APIs are outside the main flow.

In InfluxDB 1.x, applications typically interact with the server via the HTTP API on default port **8086**. Write pipelines send Line Protocol to `/write`; dashboards or reading applications send InfluxQL to `/query`. The two endpoints are used differently: `/write` receives measurement data in the **request body**, whereas `/query` receives the InfluxQL statement via the `q` parameter (in the query string or form body). Confusing these two body styles is a common reason requests fail to achieve their intended goal.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish the purpose, HTTP method, and request body of `/write` from `/query`.
2. Write Line Protocol to the right **database** and **retention policy (RP)** using `POST /write`.
3. Select the proper `precision` for input timestamps and understand the nanoseconds default.
4. Query data with InfluxQL via `GET /query`; use `POST /query` for `SELECT INTO` and administrative commands.
5. Read the JSON response structure: `results`, `statement_id`, `series`, `columns`, `values`, and per-statement errors.
6. Use Basic Authentication more safely than query-string credentials; distinguish native 1.x APIs from v2-compatible endpoints.
7. Handle HTTP status codes, empty results, multi-statement queries, chunked responses, and database/RP errors.
8. Integrate both endpoints with applications or Telegraf using proper authentication, timestamps, and request limits.

## 2. Two Endpoints and Data Flow

```mermaid
flowchart LR
    A["Application / Telegraf / gateway"] -->|"POST /write\nLine Protocol"| W["InfluxDB 1.x HTTP API"]
    W --> D["Database + Retention Policy"]
    C["Dashboard / client"] -->|"GET or POST /query\nInfluxQL"| Q["InfluxDB 1.x HTTP API"]
    D --> Q
    Q -->|"JSON results / series"| C
```

| Endpoint | Primary Method | Input | Language/Data | Purpose |
|---|---|---|---|---|
| `/write` | **POST** | Query params `db`, `rp`, `precision`; Line Protocol body | Line Protocol | Write points |
| `/query` | **GET** | Query params `db`, `q`, optional `epoch`, `chunked`, `pretty` | **InfluxQL** | Read `SELECT`, `SHOW` |
| `/query` | **POST** | Query params or form body with `q`, `db` | **InfluxQL** | `SELECT INTO`, `CREATE`, `ALTER`, `DELETE`, `DROP`, and admin commands |

The default local address is typically `http://localhost:8086`. If the server is configured with TLS, a reverse proxy, or a different port, use the actual deployment URL. Examples in this lesson run on **InfluxDB OSS 1.x** with the database already created.

**Remember:** the native 1.x `/query` endpoint executes **InfluxQL**, not Flux. InfluxDB 1.8 has separate v2-compatible endpoints such as `/api/v2/query`; they are not the native `/query` endpoint covered here.

## 3. POST /write: Writing Data to a Database

### 3.1 Request Structure

```http
POST /write?db=<database>&rp=<retention-policy>&precision=<unit> HTTP/1.1
Host: localhost:8086
Content-Type: text/plain
Authorization: Basic <credentials>

<line-protocol-point-1>
<line-protocol-point-2>
...
```

Components:

| Component | Required? | Meaning |
|---|---|---|
| Method `POST` | Yes | Write data |
| Path `/write` | Yes | Native write endpoint of InfluxDB 1.x |
| `db` | **Required** | Target database; database must exist |
| `rp` | No | Target retention policy; if omitted, uses the database's default RP |
| `precision` | No | Unit of numeric timestamps; defaults to **nanoseconds** |
| `u`, `p` | When using query-string authentication | Username and password |
| Authorization header | When using Basic Auth | Credentials sent in HTTP header |
| Request body | **Required** | One or more lines of Line Protocol |

The body is **plain Line Protocol**. Multiple points are separated by newlines; do not wrap points in a JSON array. Use `curl --data-binary` to preserve newlines and file contents. [1.x Write API Documentation](https://docs.influxdata.com/influxdb/v1/api/write/).

### 3.2 Parameters of /write

**`db` — target database**

For example `db=telemetry`. The database must exist; if misspelled or not yet created, the server returns a `database not found` error. Do not confuse 1.x `db` with OSS 2.x `bucket`.

**`rp` — target retention policy**

For example `rp=autogen` or `rp=raw_30d`. If `rp` is omitted, the server writes to the retention policy marked `DEFAULT` in the database. Choosing the wrong RP can cause data to be stored with a different retention duration than expected.

**`precision` — input timestamp precision**

| Value | Unit |
|---|---|
| `n` | Nanoseconds (default) |
| `u` | Microseconds |
| `ms` | Milliseconds |
| `s` | Seconds |
| `m` | Minutes |
| `h` | Hours |

If a Line Protocol line omits the trailing timestamp, the server uses the arrival time. If a numeric timestamp is provided, the value must match the request's `precision`.

Example for the same timestamp `2024-01-01T00:00:00Z`:

| Precision | Epoch |
|---|---:|
| `s` | `1704067200` |
| `ms` | `1704067200000` |
| `u` | `1704067200000000` |
| `n` | `1704067200000000000` |

Sending epoch seconds `1704067200` without setting `precision=s` causes InfluxDB to interpret that number as nanoseconds; the point will land at the wrong timestamp. Precision applies to the **entire request**, not per individual line.

### 3.3 Writing One Point with cURL

Assuming database `telemetry` and RP `autogen` already exist and the server is running on localhost:

```bash
curl --request POST \
  "http://localhost:8086/write?db=telemetry&rp=autogen&precision=s" \
  --user "$INFLUX_USER" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 1704067200'
```

This is one point for measurement `env_sensor`, with two fields and two tags, and a timestamp in epoch seconds. `--user` uses Basic Authentication. When only the username is passed, cURL prompts interactively for the password; for automated tasks, use a permission-restricted netrc file or secret manager integration. Avoid writing real passwords directly into shell history, command lines, or logs.

**Success response:** HTTP **204 No Content**. The server does not return JSON containing the written point; call `/query` to verify. [Write API Response Codes](https://docs.influxdata.com/influxdb/v1/api/write/).

### 3.4 Writing Multiple Points from a File

Create a UTF-8 file `batch.lp`:

```text
env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 1704067200
env_sensor,site=hcm,device_id=s-02 temperature_c=29.1,humidity_pct=61.0 1704067200
env_sensor,site=hn,device_id=s-03 temperature_c=27.8,humidity_pct=58.4 1704067210
```

Send the entire file in one request:

```bash
curl --request POST \
  "http://localhost:8086/write?db=telemetry&rp=autogen&precision=s" \
  --user "$INFLUX_USER" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
```

Each line is one point. Do not use data-sending flags that alter newlines; InfluxDB documentation recommends `--data-binary` to preserve the Line Protocol body verbatim.

**Batch size:** the 1.x API documentation suggests batches of about **5,000–10,000 points** as a starting point for throughput. This is neither a hard limit nor an optimal number for every workload. Benchmark against actual payload size, field count, tag cardinality, network, latency, and server resources. Use the coarsest precision that still distinguishes samples to support better compression.

### 3.5 Write Consistency in InfluxDB Enterprise 1.x

The `consistency` parameter is only for **InfluxDB Enterprise clusters**, not an option that behaves identically in all OSS deployments.

| Value | Condition to Return Success in Cluster |
|---|---|
| `any` | At least one node acknowledges or the receiving node queues the write in hinted handoff |
| `one` (default) | At least one node acknowledges; hinted handoff alone is not enough |
| `quorum` | A majority of replicas acknowledge |
| `all` | All replicas acknowledge |

Example:

```bash
curl --request POST \
  "http://influxdb-node:8086/write?db=telemetry&rp=autogen&precision=s&consistency=quorum" \
  --user "$INFLUX_USER" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
```

Only use `consistency=quorum` when the endpoint is an Enterprise cluster and the replication policy is well understood. It affects ACK conditions and does not replace backups or verifying that data is queryable. [Enterprise Write Consistency Documentation](https://docs.influxdata.com/enterprise_influxdb/v1/api/write/).

## 4. Reading /write Responses

| HTTP Status | Common Meaning | How to Handle |
|---|---|---|
| **204** | Write succeeded | Record batch acceptance; query to verify when needed |
| **400** | Line Protocol syntax error or field type conflict | Read message; fix offending line/data type before retrying |
| **401** | Unauthenticated or invalid credentials | Check auth config, user, and password |
| **404** | Database does not exist | Check `db`; create the right database before writing |
| **413** | Request entity too large | Split into smaller batches; measure bytes/points |
| **500** | Server error, e.g., retention policy does not exist | Check `rp`, server logs, and storage state |

For Enterprise clusters, unmet consistency can produce write failure/partial write messages depending on point count and replica state. When receiving an error, do not assume the entire batch failed to write: read the message, reconcile points via query, and preserve original timestamps when retrying.

A 204 response proves the server reported a successful write per the endpoint contract, but does not verify that **the source emitted every expected sample**. That is a separate check at the producer/collector layer.

## 5. GET /query: Read-Only InfluxQL Queries

### 5.1 Request Structure

```http
GET /query?db=<database>&q=<url-encoded-influxql> HTTP/1.1
Host: localhost:8086
Authorization: Basic <credentials>
Accept: application/json
```

Main parameters:

| Parameter | Required? | Meaning |
|---|---|---|
| `q` | **Required** | InfluxQL statement |
| `db` | Query-dependent | Default database to execute the query against |
| `epoch` | No | Output timestamp format: `ns`, `u`, `µ`, `ms`, `s`, `m`, `h` |
| `pretty` | No | Pretty-print JSON; not recommended for production |
| `chunked` | No | Stream results in multiple chunks |
| `u`, `p` | When using query-string authentication | Username/password |

`GET` is suitable for read statements like `SELECT` (without `INTO`) and `SHOW`. Operations that modify data/configuration should use `POST /query`. [1.x Query API Documentation](https://docs.influxdata.com/influxdb/v1/api/query/).

### 5.2 SELECT Queries with GET

Example fetching average and maximum temperature by site in 5-minute windows:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --header "Accept: application/json" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT mean("temperature_c") AS "mean_c", max("temperature_c") AS "max_c" FROM "autogen"."env_sensor" WHERE time > now() - 1h GROUP BY time(5m), "site" fill(null)' \
  --data-urlencode "epoch=ms"
```

Explanation:

- `--get` tells cURL to place the encoded parameters onto the query string.
- `--data-urlencode` encodes spaces, quotes, and InfluxQL characters in `q`.
- `db=telemetry` selects the database.
- `FROM "autogen"."env_sensor"` explicitly specifies the retention policy and measurement; omitting RP makes the server use the contextual default RP.
- `epoch=ms` only changes how timestamps are **returned** in the result, not the timestamp precision of already-written data.
- `GROUP BY time(5m), "site"` groups by time window and the `site` tag.

`GET` is unsuitable for very long queries if the URL exceeds proxy/server/client limits. Switch the query to a POST form body when needed.

### 5.3 JSON Response Structure

A successful query typically returns JSON containing `results`:

```json
{
  "results": [
    {
      "statement_id": 0,
      "series": [
        {
          "name": "env_sensor",
          "columns": ["time", "mean_c", "max_c"],
          "tags": {"site": "hcm"},
          "values": [
            ["2024-01-01T00:05:00Z", 28.7, 29.1]
          ]
        }
      ]
    }
  ]
}
```

Meaning:

- `results`: list of results per statement.
- `statement_id`: zero-based index of the statement in the request.
- `series`: list of returned series; may be absent when the query yields no data.
- `name`: measurement name.
- `columns`: column names corresponding to each element in `values`.
- `tags`: tag set of the series, if present.
- `values`: result rows, where element order must be matched against `columns`.

**An empty result is not necessarily an error.** If a query is valid but no points exist in the time range/filter, the response may contain `results` without `series`. Verify the database, measurement, RP, field, tag filters, and time range before concluding an API error.

### 5.4 Choosing epoch and chunked

**`epoch`** changes how timestamps are serialized in the response. Default is RFC3339; options are `ns`, `u`, `µ`, `ms`, `s`, `m`, or `h`. It only affects **query output**. Do not confuse `epoch` with `/write` `precision`.

**`chunked`** splits the response into parts instead of sending the entire result at once:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT "temperature_c" FROM "autogen"."env_sensor" WHERE time > now() - 7d' \
  --data-urlencode "chunked=true"
```

You can set `chunked` to a number to select chunk size by point count. Per the 1.x API, `chunked=true` chunks by series or every 10,000 points, whichever comes first. The client must read **multiple chunks** until the response stream ends; do not parse only the first chunk and treat it as the complete result.

`pretty=true` makes JSON readable during debugging, but increases response size and is not recommended for production.

## 6. POST /query: Long Queries, SELECT INTO, and Admin Commands

### 6.1 POST with form-urlencoded

`POST /query` accepts the InfluxQL statement and parameters as URL query parameters or an `application/x-www-form-urlencoded` form body. Example of a long query:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT mean("temperature_c") FROM "autogen"."env_sensor" WHERE time > now() - 30d GROUP BY time(1h), "site" fill(none)'
```

`--data-urlencode` encodes InfluxQL without manually replacing spaces with plus signs. `POST` can be used for read queries; it is specifically required for operations designated as POST by the API.

### 6.2 Creating a Database with POST

`CREATE`, `ALTER`, `DROP`, `DELETE`, `GRANT`, `REVOKE`, and several other administrative commands use `POST`. Example creating a lab database:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE DATABASE "telemetry_lab"'
```

Verify with `SHOW DATABASES` via GET:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode 'q=SHOW DATABASES'
```

Do not put administrative statements in `GET` just because they can be URL-encoded. Using the proper method lets clients, proxies, and audit logs distinguish read operations from mutations.

### 6.3 SELECT INTO Must Use POST

`SELECT ... INTO ...` writes query results as new points, so it is not a pure read query. Example writing hourly average temperatures to an analytics database:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT mean("temperature_c") AS "temperature_mean" INTO "analytics"."rollup_1h"."env_sensor" FROM "autogen"."env_sensor" WHERE time > now() - 24h GROUP BY time(1h), "site"'
```

In this example:

- `db=telemetry` is the default source database.
- `FROM "autogen"."env_sensor"` explicitly specifies the source RP and measurement.
- `INTO "analytics"."rollup_1h"."env_sensor"` explicitly specifies the target database, target RP, and target measurement.
- The client needs read permission on the source and write permission on the destination per the authentication configuration.
- `GROUP BY time(1h), "site"` determines the resolution and grouping of the new data.

Before running an `INTO` query, confirm the target retention policy/database exists, field types match, and the query time range is right. `SELECT INTO` creates new data; it does not alter source points.

## 7. Authentication and Access Permissions

### 7.1 Default Authentication in InfluxDB 1.x

In InfluxDB 1.x, **authentication is disabled by default**. When enabled, all HTTP requests require valid credentials. Common native methods:

1. **HTTP Basic Authentication** — username/password in the header.
2. **Query-string authentication** — `u` and `p` parameters.
3. Token scheme for **v2-compatible endpoints**; do not confuse v2 endpoint tokens with native `/write` and `/query` authentication.

Basic Auth example with cURL:

```bash
curl --user "$INFLUX_READ_USER" \
  --get "http://localhost:8086/query" \
  --data-urlencode 'q=SHOW DATABASES'
```

Query-string authentication:

```http
GET /query?db=telemetry&u=reader&p=<password>&q=SELECT+*+FROM+cpu
```

The query-string approach is unsuitable for production because credentials can appear in URLs, reverse proxy logs, access logs, and tool history. Prefer Basic Auth over TLS and protect credentials with a secret store. In cURL examples, pass only the username via `--user "$INFLUX_USER"`; cURL prompts interactively for the password instead of putting real passwords on the command line. For automated tasks, use a permission-restricted netrc file or secret manager integration, and never store passwords in source control. [InfluxDB 1.x Authentication Documentation](https://docs.influxdata.com/influxdb/v1/api/authentication/).

### 7.2 Enabling Authentication

In `influxdb.conf`, the `[http]` section needs:

```toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
```

Before enabling auth on a running system, you must:

1. Create at least one admin user.
2. Verify usernames/passwords and permissions of all clients.
3. Set `auth-enabled = true`.
4. Restart the server following operational procedures.
5. Test read-only and write access with the corresponding users; confirm unauthenticated requests are rejected.
6. Configure TLS/reverse proxy/firewall if the API is reachable from external networks.

If no admin user exists yet, InfluxDB 1.x's initial bootstrap behavior has an exception for creating an admin user; follow the setup procedure of your deployed version. Do not turn on auth and leave legacy collectors/dashboards sending unauthenticated requests.

### 7.3 Database Authorization

Create role-specific users and grants:

```sql
CREATE USER "telemetry_writer" WITH PASSWORD '<strong-password>';
CREATE USER "dashboard_reader" WITH PASSWORD '<strong-password>';

GRANT WRITE ON "telemetry" TO "telemetry_writer";
GRANT READ ON "telemetry" TO "dashboard_reader";
```

Use `POST /query` to execute these statements. Do not embed real passwords in scripts or shared history. A writer user only needs write permission on the target database; a dashboard reader only needs read permission. Admin accounts are for administration, not as default credentials for Telegraf or applications.

## 8. Distinguishing /write and /query Parameters

| Parameter | `/write` | `/query` |
|---|---|---|
| `db` | **Required**, target write database | Query database; optional if the query specifies its source |
| `rp` | Target RP; default RP if omitted | Usually specified in InfluxQL measurement path like `"autogen"."cpu"` |
| `precision` | **Input** timestamp unit | Unused |
| `epoch` | Unused | **Output** timestamp format |
| `q` | Unused; body is Line Protocol | **Required**, InfluxQL statement |
| `chunked` | Unused | Splits query results into chunks |
| `pretty` | Unused | Pretty-prints JSON |
| `u`, `p` | Query-string auth | Query-string auth |
| `consistency` | Enterprise cluster only | Unused for queries |

A common error is sending `q=...` to `/write`, or sending Line Protocol to `/query`. Endpoint and body type must match the goal.

## 9. Error Handling and Diagnostics

### 9.1 Errors on /write

| Code | Symptom | Check |
|---|---|---|
| 400 | Parse error or field type conflict | Line Protocol line, delimiters, field keys, and data types |
| 401 | Unauthorized | Is auth enabled? Are Basic credentials correct? |
| 404 | Database not found | Is `db` spelled right? Does the database exist? |
| 413 | Request too large | Split batch; check proxy/server body limits |
| 500 | Internal error, e.g., RP does not exist | Check `rp`, shard/storage, and server logs |

### 9.2 Errors on /query

| Code/Result | Symptom | Check |
|---|---|---|
| 200 with `series` | Query succeeded with results | Read `columns`/`values` in proper order |
| 200 without `series` | Valid query but no matching points found | Time range, database, RP, measurement, field, tags |
| 200 with `results[i].error` | A statement in the result reported an error | Inspect each `statement_id` and `error`, especially in multi-statement queries |
| 400 | InfluxQL syntax error or request missing `q` | Query encoding, quotes, syntax, and HTTP method |
| 401 | Authentication failed | Credentials and permissions |
| Query timeout/slow | Query scans too wide or returns too many points | Add time filters, limit columns/series, use chunked |

Do not check only the HTTP status. For multi-statement requests, read every `results` entry, `statement_id`, and `error`; a response can contain statement-level errors. For empty responses, distinguish a valid query with no data from syntax/auth errors.

### 9.3 Queries Returning Too Much Data

If a dashboard fetches millions of points at once:

- Restrict `WHERE time > ...` to the required window.
- Select only needed fields instead of `SELECT *`.
- Aggregate with `mean()`, `max()`, or `count()` when the goal is trends.
- Use `GROUP BY time(...)` where appropriate.
- Use `chunked=true` or an explicit chunk size if the client can read streaming responses.
- Set timeouts and limits at the application/proxy layer per operational requirements.

`chunked` transmits large results in multiple parts; it does not automatically make the query use less CPU or scan less data.

## 10. End-to-End Practice with InfluxDB 1.x

Assume an OSS 1.x server is running at `http://localhost:8086`, authentication is enabled, and the learner has appropriate users.

### Step 1 — Create Database and Retention Policy

Use `POST /query`:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE DATABASE "telemetry_lab"'
```

Create RP `raw_7d` and set it as default:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE RETENTION POLICY "raw_7d" ON "telemetry_lab" DURATION 7d REPLICATION 1 DEFAULT'
```

`REPLICATION 1` is an example for **single-node OSS**; Enterprise clusters must choose replication according to cluster architecture.

### Step 2 — Write Data

Write two points with epoch seconds:

```bash
NOW=$(date +%s)
curl --request POST \
  "http://localhost:8086/write?db=telemetry_lab&rp=raw_7d&precision=s" \
  --user "$INFLUX_WRITE_USER" \
  --header "Content-Type: text/plain" \
  --data-binary "env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 $NOW
env_sensor,site=hcm,device_id=s-02 temperature_c=29.1,humidity_pct=61.0 $NOW"
```

`date +%s` generates epoch seconds at execution time, so the new points fall within the 7-day retention of RP `raw_7d`. HTTP 204 indicates a successful write.

### Step 3 — Query Data

For historical timestamps, use an appropriate absolute time range:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode "db=telemetry_lab" \
  --data-urlencode 'q=SELECT "temperature_c", "humidity_pct" FROM "raw_7d"."env_sensor" WHERE time > now() - 15m'
```

The query uses a relative time range to read the two newly written points. If replacing it with a numeric timestamp literal, InfluxQL interprets that value as nanoseconds; `epoch=s` on the response only changes the **returned** timestamp unit, not how time literals are written in the query.

### Step 4 — Check Metadata

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode "db=telemetry_lab" \
  --data-urlencode 'q=SHOW RETENTION POLICIES ON "telemetry_lab"'
```

Verify that RP `raw_7d` is default and has a 7-day duration. If the data query returns empty, check the time range, database, and RP before trying to write again.

### Step 5 — Test an Admin Query via POST

Create an analytics database:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE DATABASE "analytics_lab"'
```

Then run `SHOW DATABASES` via GET to verify. This exercise clearly shows GET reading data and POST changing configuration.

## 11. Calling the API from Applications and Telegraf

### 11.1 Custom Applications

A minimal HTTP client should:

1. Keep the server URL and database in configuration.
2. Send Line Protocol via `POST /write` with a text body.
3. Explicitly declare `precision` if timestamps are not nanoseconds.
4. Use Basic Auth over TLS when authentication is enabled.
5. Inspect both HTTP status and error body.
6. Retry with backoff for transient errors, keeping timestamps and payloads unchanged to avoid creating duplicate points or unintended overwrites.
7. Measure request latency, points/batch, and error counts to monitor ingestion.

Do not directly concatenate untrusted values into InfluxQL queries. Validate/allowlist database, RP, measurement, and identifier names; escape literals per InfluxQL syntax.

### 11.2 Telegraf InfluxDB 1.x Output

For Telegraf writing to InfluxDB 1.x, the output plugin is typically `outputs.influxdb`:

```toml
[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "telemetry"
  retention_policy = "autogen"
  username = "$INFLUX_WRITE_USER"
  password = "$INFLUX_WRITE_PASSWORD"
  timeout = "5s"
```

Exact option names depend on the Telegraf version; check the plugin documentation for the installed release. Telegraf serializes metrics into Line Protocol and sends them to the corresponding endpoint. If you want to use a 2.x compatibility API endpoint, that is a different configuration/endpoint; do not mix `bucket`, `org`, `token` parameters into native 1.x configuration as if they were `/write` parameters.

## 12. API Security and Operations

- InfluxDB 1.x authentication is **disabled** by default; if the server is reachable from other networks, enable auth and restrict network access.
- Prefer Basic Auth over HTTPS/TLS or a reverse proxy; do not place passwords in URLs/query strings.
- Use separate users per database with `READ`/`WRITE` permissions; do not use admin for all collectors.
- Keep port 8086 restricted to necessary network scopes, firewall it, and monitor access logs.
- Do not expose debug/profiling endpoints publicly without access controls.
- Log response status, request duration, batch size, and retries to investigate failures.
- For Enterprise clusters, the `consistency` choice must match the replication factor and write acknowledgment requirements.

## 13. Distinguishing Native 1.x API from Compatibility APIs

InfluxDB 1.8+ may provide v2-compatible endpoints, but **native `/write` and `/query`** still follow their own rules:

| Aspect | Native InfluxDB 1.x | v2-compatible Endpoint on 1.8+ |
|---|---|---|
| Write | `POST /write?db=...&rp=...` | `POST /api/v2/write?bucket=database/rp` |
| Query | `GET/POST /query` with InfluxQL | `POST /api/v2/query` with Flux if config/version supports it |
| Target database | `db` | `bucket` maps to database/RP |
| Organization | Database/RP | `org` is ignored on 1.x |
| Auth token | Native v1 typically uses Basic or `u`/`p` | `Authorization: Token ...` per compatibility API |

If legacy applications already call `/write` and `/query`, there is no need to switch to v2 just because newer documentation exists. Conversely, if you want to use a 2.x client library, actively configure the compatibility endpoints and check supported features.

**Do not send Flux to native `/query`**: this endpoint executes InfluxQL. Official documentation clearly distinguishes native queries from v2-compatible Flux queries.

## 14. Practice Exercises

### Exercise A — Choosing the Right Endpoint

1. Send three lines of Line Protocol to database `telemetry`: which method/path?
2. Read `mean("temperature_c")` by site: which method/path?
3. Create a new database: which method/path?
4. Run `SELECT ... INTO ...`: which method/path?

**Answers:** (1) `POST /write`; (2) `GET /query`; (3) `POST /query`; (4) `POST /query`.

### Exercise B — Timestamp Precision

A client has epoch `1704067200000` in milliseconds. Which query string parameter is appropriate?

**Answer:** `precision=ms`. If `precision` is omitted, InfluxDB 1.x defaults to nanoseconds and timestamps will be wrong.

### Exercise C — Choosing RP

A database has RPs `raw_7d` and `rollup_180d`; the default RP is `raw_7d`. A client wants to write aggregated data to `rollup_180d`. Write the query string part.

**Answer:** `?db=telemetry&rp=rollup_180d&precision=s` (assuming timestamps are in seconds).

### Exercise D — Reading JSON Response

The response has no `results[0].series`, yet HTTP status is 200. Can you conclude the API failed?

**Answer:** No. The query may be valid but match no data within the time range/filters. Check the database, measurement, RP, timestamps, and tag conditions.

### Exercise E — GET or POST?

A regular `SELECT ...` query uses GET; the same query with `INTO` must use POST. Why?

**Answer:** `SELECT INTO` writes query results as new data, so it is no longer a read-only query.

### Exercise F — Authentication

The server has auth enabled, but the client sends `u`/`p` in the URL. Why should this not be kept?

**Answer:** URLs can appear in access logs, proxy logs, and tool history; use Basic Auth over TLS and restrict database permissions.

## 15. Deployment Checklist

Before moving an integration into production, confirm:

- [ ] Correct InfluxDB **1.x** version and native `/write` or `/query` endpoint.
- [ ] Target database exists; RP exists and matches default/target policy.
- [ ] `/write` uses POST, Line Protocol body, proper `db`, and proper `precision`.
- [ ] `/query` uses InfluxQL; GET for reads, POST for `SELECT INTO`/admin commands.
- [ ] `epoch` only formats output timestamps; not confused with write `precision`.
- [ ] HTTP status and response body are checked; JSON `results` are read per statement.
- [ ] Large queries have time filters, field filters, and `chunked` if the client needs streaming.
- [ ] Authentication is enabled when needed; credentials are not in URLs; users have least-privilege permissions.
- [ ] Client retries with backoff while preserving timestamps/payloads; monitors duplicates, errors, and timeouts.
- [ ] Endpoints are not publicly exposed without TLS, firewall, and proper access control.

## 16. Conclusion

In InfluxDB 1.x, **`POST /write` is the path for writing Line Protocol**, while **`GET/POST /query` is the path for executing InfluxQL**. `/write` requires a database and optional retention policy, and must specify the right timestamp precision. `/query` requires a `q` statement, returns JSON structured by `results/series/columns/values`, supports GET for read queries, and requires POST for `SELECT INTO` or administrative operations. Authentication, HTTP status codes, and response structures must be handled explicitly in clients to prevent writing to the wrong destination, misreading results, or causing unwanted point modifications on retry.

### Official Documentation

- [InfluxDB OSS 1.x — Write API (POST /write)](https://docs.influxdata.com/influxdb/v1/api/write/).
- [InfluxDB OSS 1.x — Query API (GET/POST /query)](https://docs.influxdata.com/influxdb/v1/api/query/).
- [InfluxDB OSS 1.x — HTTP API overview](https://docs.influxdata.com/influxdb/v1/api/).
- [InfluxDB OSS 1.x — Authentication](https://docs.influxdata.com/influxdb/v1/api/authentication/).
- [InfluxDB OSS 1.x — Query data guide](https://docs.influxdata.com/influxdb/v1/guides/querying_data/).
- [InfluxDB Enterprise 1.x — Write consistency](https://docs.influxdata.com/enterprise_influxdb/v1/api/write/).
- [InfluxDB OSS 1.x — CLI and API usage](https://docs.influxdata.com/influxdb/v1/tools/influx-cli/).
