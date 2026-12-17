# Querying with the Wrong Language, API, or Unsupported Features

An InfluxDB query can fail even when the statement looks valid because three components do not align: query language, API endpoint, and server version capabilities. For example, sending Flux to an InfluxQL endpoint usually produces a parse error; calling InfluxDB 2.x's Flux API against InfluxDB 3 does not make Flux supported; and valid InfluxQL on InfluxDB 1.x may still use statements unsupported by InfluxDB 2.x's compatibility API.

The proper workflow starts by identifying the product and version, recording the exact request, confirming the endpoint accepts that language, and checking whether the specific feature is supported in that version. Never tweak syntax randomly before verifying these three layers.

## 1. Distinguish Query Languages

InfluxDB spans multiple query languages across generations, with distinct syntax and data models.

| Language | How to recognize | Common model | Where used |
|---|---|---|---|
| InfluxQL | `SELECT ... FROM ... WHERE time ..., GROUP BY time()` | Measurement, tag, field, database, and retention policy | Native language of InfluxDB 1.x; 2.x compatibility API; supported on 3.x with version-specific limits |
| Flux | `from(bucket: ...)` piped through `range()` and `filter()` | Pipeline of tables with `_time`, `_measurement`, `_field`, `_value`, and tag columns | InfluxDB 1.8+ if Flux enabled; InfluxDB 2.x |
| SQL | `SELECT ... FROM table WHERE ...` | Database, table, columns, and SQL expressions | InfluxDB 3; SQL is the primary query language of this generation |

All three languages may involve keywords like `SELECT`, yet they are not directly interchangeable. InfluxQL uses `GROUP BY time(5m)`; Flux pipelines use `aggregateWindow()`; InfluxDB 3 SQL uses SQL syntax with DataFusion time expressions and window functions. Changing the endpoint name without translating the query body will not resolve errors.

### 1.1. Quick Recognition by Syntax

InfluxQL:

~~~sql
SELECT mean("temperature")
FROM "sensor"
WHERE time > now() - 1h
GROUP BY time(5m), "device"
~~~

Flux:

~~~flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature")
    |> group(columns: ["device"])
    |> aggregateWindow(every: 5m, fn: mean)
~~~

SQL in InfluxDB 3:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS window,
    device,
    AVG(temperature) AS mean_temperature
FROM sensor
WHERE time > now() - INTERVAL '1 hour'
GROUP BY window, device
ORDER BY window
~~~

The SQL example illustrates relational thinking over table data; verify exact function names and time syntax against your running InfluxDB 3 version. Never paste a Flux or InfluxQL query verbatim into the SQL API expecting the server to auto-translate it.

## 2. Language and API Matrix by Generation

This is the first check whenever a query reports a syntax error, unsupported query, or endpoint not found.

| Product | Query language | Common HTTP endpoint | Important notes |
|---|---|---|---|
| InfluxDB OSS 1.x | InfluxQL | `GET`/`POST /query` | Default language; `/query` endpoint accepts InfluxQL |
| InfluxDB OSS 1.8+ | Flux if enabled | `POST /api/v2/query` | Flux is bundled but disabled by default; requires `flux-enabled = true` |
| InfluxDB OSS 2.x | Flux | `POST /api/v2/query` | Query body is Flux; pass `org` or `orgID`, token, and Flux headers |
| InfluxDB OSS 2.x | 1.x-compatible InfluxQL | `GET`/`POST /query` | Bucket must have DBRP mapping; `SELECT` is read-only and supports a subset of commands |
| InfluxDB 3 Core | SQL | `GET`/`POST /api/v3/query_sql` | Requires database `db`, query `q`; v3 API uses token |
| InfluxDB 3 Core | InfluxQL | `GET`/`POST /api/v3/query_influxql` or v1-compatible `/query` | InfluxQL feature set is still being expanded |
| InfluxDB 3 Core | Flux | Unsupported | Rewrite query in SQL or InfluxQL |

InfluxDB 3 offers Core, Enterprise, and Cloud products whose API surfaces may vary. The v3 endpoint matrix above focuses on InfluxDB 3 Core; consult documentation for the exact product you run. Current InfluxData docs describe SQL and InfluxQL as the two languages of InfluxDB 3; Flux is not officially supported on InfluxDB 3 products.

### 2.1. InfluxDB 1.x: InfluxQL by Default, Flux Optional

On InfluxDB 1.x, InfluxQL is sent to `/query`. Flux is available only in InfluxDB 1.8 and later and is disabled by default. To enable Flux, set in `influxdb.conf`:

~~~toml
[http]
  flux-enabled = true
~~~

After changing configuration, restart InfluxDB per operational procedure, then send Flux to `/api/v2/query`. If the 1.x version is older than 1.8 or Flux is not enabled, Flux requests will fail to run even with valid syntax.

InfluxQL example on 1.x:

~~~sh
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT mean(\"usage_user\") FROM \"cpu\" WHERE time > now() - 1h"
~~~

Flux example on 1.8+ with Flux enabled:

~~~sh
curl --request POST "http://localhost:8086/api/v2/query" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data 'from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")'
~~~

If authentication is enabled, use the scheme and credentials configured on the server. On InfluxDB 1.8's v2-compatible Flux endpoint, documentation describes `Authorization: Token username:password`. Do not assume InfluxDB 2.x tokens work directly on every 1.x build.

### 2.2. InfluxDB 2.x: Native Flux and InfluxQL Compatibility

InfluxDB 2.x uses organizations and buckets. Flux queries buckets directly. InfluxQL can still be used via the 1.x compatibility API, but because InfluxQL relies on the database/retention policy model, the target bucket must be mapped to a DBRP pair.

Flux request:

~~~sh
curl --request POST "http://localhost:8086/api/v2/query?org=my-org" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data 'from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")'
~~~

InfluxQL request:

~~~sh
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --data-urlencode "db=metrics" \
  --data-urlencode "rp=autogen" \
  --data-urlencode 'q=SELECT mean("usage_user") FROM "cpu" WHERE time > now() - 1h'
~~~

In the Flux request, `org` or `orgID` routes the query to the organization and the query specifies the bucket via `from(bucket: ...)`. In the InfluxQL request, `db` and `rp` are legacy names in the DBRP mapping. Do not mechanically swap `org` for `db` or vice versa.

Inspect DBRP mappings via CLI:

~~~sh
influx v1 dbrp list
~~~

If a bucket lacks a mapping, create one with `influx v1 dbrp create` specifying the appropriate database, retention policy, and bucket ID. A missing or wrong mapping can cause InfluxQL queries to find no data even while Flux queries against the bucket work.

### 2.3. InfluxDB 3: SQL and InfluxQL, No Flux

InfluxDB 3 Core has its own CLI:

~~~sh
influxdb3 query \
  --database sensors \
  "SELECT * FROM environment WHERE time >= now() - INTERVAL '1 hour'"
~~~

To run InfluxQL, specify the language:

~~~sh
influxdb3 query \
  --database sensors \
  --language influxql \
  "SELECT * FROM environment WHERE time > now() - 1h"
~~~

HTTP SQL example:

~~~sh
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer INFLUX_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "q=SELECT * FROM environment WHERE time >= now() - INTERVAL '1 hour'"
~~~

HTTP InfluxQL example:

~~~sh
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer INFLUX_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "q=SELECT * FROM environment WHERE time > now() - 1h"
~~~

InfluxDB 3 Core also provides the v1-compatible `/query` endpoint for legacy InfluxQL clients. This endpoint still executes InfluxQL; it does not make Flux supported. A database in the v3 API is an InfluxDB 3 database, not a 2.x organization/bucket.

## 3. Check Endpoint, HTTP Method, and Headers

A query can use the right language yet fail because the request hits the wrong path, method, or headers.

| API | Method | Important headers | Body/parameters |
|---|---|---|---|
| InfluxDB 1.x `/query` | `GET` or `POST` | Authentication per config; `Accept` per format | `q`, `db`, `rp`, `epoch` |
| InfluxDB 1.8+ `/api/v2/query` | `POST` | `Content-Type: application/vnd.flux`, `Accept: application/csv`, `Authorization` if auth enabled | Body is Flux; query params may include `org`/`orgID` |
| InfluxDB 2.x `/api/v2/query` | `POST` | `Authorization: Token ...`, `Content-Type: application/vnd.flux`, `Accept: application/csv` | Body is Flux; requires `org` or `orgID` |
| InfluxDB 2.x `/query` | `GET` or `POST` | `Authorization: Token ...` | InfluxQL in `q`; `db` and optional `rp` |
| InfluxDB 3 `/api/v3/query_sql` | `GET` or `POST` | `Authorization: Bearer ...` per v3 API examples | `db` and `q`; `POST` can send JSON |
| InfluxDB 3 `/api/v3/query_influxql` | `GET` or `POST` | `Authorization: Bearer ...` per v3 API examples | `db` and `q`; `POST` can send JSON |

### 3.1. Distinguish Endpoint Errors from Syntax Errors

- HTTP 404 or `route not found`: check host, port, path, and product. InfluxDB 1.x/2.x typically use port 8086; InfluxDB 3 Core defaults to 8181.
- HTTP 405: HTTP method unsupported by that endpoint; check `GET`/`POST` per API.
- HTTP 400: request body, query parameters, or query syntax may be invalid. Read the error body before altering the query.
- HTTP 401: missing token, invalid token, or wrong auth scheme.
- HTTP 403: token recognized, but lacks required permissions.
- HTTP 404 with database/bucket not found: route may be right, but target resource routing is wrong.
- HTTP 422: request understood, but query or data cannot be processed semantically by the endpoint.
- HTTP 200 does not always guarantee every statement succeeded; for some InfluxQL-style responses, check `results`, `error`, and individual statement contents.

Do not conclude a language error from the status code alone. Save the verbatim response body with credentials redacted and correlate with server logs at the same timestamp.

### 3.2. URL-Encode Query Strings

For `GET` requests, spaces, quotes, and special characters must be URL-encoded. Use `--data-urlencode` in curl:

~~~sh
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode 'q=SELECT mean("usage_user") FROM "cpu" WHERE time > now() - 1h'
~~~

Do not assemble long queries into URLs by manually replacing spaces with plus signs when queries also contain `+`, `&`, `#`, or special characters. `POST` with an appropriate body is usually easier to read and less error-prone to encode.

## 4. Unsupported or Version-Varying Features

A syntactically valid InfluxQL or Flux statement does not guarantee every server supports that feature. Check the documentation for the exact target version and product.

### 4.1. InfluxQL Compatibility API in InfluxDB 2.x

InfluxDB OSS 2.x supports only a subset of InfluxQL via `/query`. Key groups:

| Statement/feature | Status in 2.x compatibility API | Resolution |
|---|---|---|
| `SELECT` | Supported in read-only mode | Use to query buckets with DBRP mappings |
| `SHOW DATABASES`, `SHOW SERIES`, `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SHOW FIELD KEYS` | Supported per documentation list | Verify exact command set on target minor version |
| `EXPLAIN ANALYZE` | Supported | Use to analyze InfluxQL queries |
| `DELETE`, `DROP MEASUREMENT` | Supported, deletes data | Run only after verifying predicate and permissions |
| `SELECT INTO` | Unsupported | Migrate to Flux `to()` or tasks |
| `CREATE`, `ALTER`, `GRANT`, `REVOKE`, `KILL` | Unsupported | Use InfluxDB 2.x admin API/CLI |
| `DROP` | Limited support | Verify target object and admin API |
| `SHOW SERIES CARDINALITY` | Unsupported | Use supported cardinality/schema queries |

Do not use `/query` to create databases, retention policies, or grant privileges as in InfluxDB 1.x. In InfluxDB 2.x, manage organizations, buckets, retention, and authorizations via 2.x API/CLI. DBRP merely provides a compatibility layer for InfluxQL queries.

### 4.2. Flux in InfluxDB 1.x and 2.x

- InfluxDB 1.8+ includes Flux, but `flux-enabled` must be turned on; older 1.x versions lack this Flux path.
- InfluxDB 2.x uses Flux as its primary query language via `/api/v2/query`.
- Flux queries normally start with `from(bucket: ...)`, `range()`, and pipe transformations `|>`.
- Flux does not run on the InfluxQL `/query` endpoint.

When a Flux package or function is missing, check the Flux version embedded in the server. You can query the Flux version in InfluxDB 2.x:

~~~flux
import "array"
import "runtime"

array.from(rows: [{version: runtime.version()}])
~~~

Do not infer available Flux functions solely from Telegraf or CLI versions. The server's Flux runtime executes the queries.

### 4.3. InfluxDB 3 Core: InfluxQL and Query Range Limits

InfluxDB 3 Core supports SQL and InfluxQL, but InfluxQL is being re-implemented for the v3 storage engine. Several features are incomplete:

- `SLIMIT` and `SOFFSET` are currently unsupported in InfluxDB 3 Core.
- Many metaqueries such as `SHOW DATABASES`, `SHOW RETENTION POLICIES`, `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SHOW TAG VALUES`, and cardinality queries are listed as unsupported in the current feature support table.
- Some InfluxQL functions are still under development; inspect the function support matrix before migrating queries.
- InfluxDB 3 Core limits query time ranges to roughly 72 hours for both recent and historical data under the default `query-file-limit` setting. This limit is specific to Core; do not apply it blindly to every InfluxDB 3 product.
- Flux is not supported in InfluxDB 3; rewrite in SQL or InfluxQL.

If a query works on InfluxDB 2.x yet errors on `SLIMIT`, `SOFFSET`, or metaqueries in Core, it is likely a feature limitation rather than a syntax error. If historical queries spanning more than roughly 72 hours fail on Core, split them into smaller windows and inspect `query-file-limit` configuration alongside version docs.

### 4.4. SQL in InfluxDB 3

InfluxDB 3 SQL is built on Apache Arrow DataFusion. SQL enables relational operations such as joins, unions, window functions, and standard SQL constructs implemented in DataFusion. It is not identical to InfluxQL even though both can start with `SELECT`.

Common differences that trip people up:

- Use `SHOW TABLES` and `SHOW COLUMNS IN table` to explore SQL schemas instead of assuming all InfluxQL metaqueries exist.
- Use `INTERVAL '1 day'` for durations in SQL expressions instead of InfluxQL duration syntax `1d`.
- Use double quotes for case-sensitive identifiers; use single quotes for string literals.
- The timestamp column is named `time`; legacy measurement names serve as table names in `FROM`.
- Function syntax, casts, and windowing must follow InfluxDB 3 SQL reference rather than taking Flux or InfluxQL functions and swapping parentheses.

Schema discovery example:

~~~sql
SHOW TABLES;
SHOW COLUMNS IN sensor;
~~~

Data read example:

~~~sql
SELECT time, device, temperature
FROM sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
~~~

## 5. Diagnose Common Errors

| Symptom | Possible cause | Verification and fix |
|---|---|---|
| `found FROM, unexpected pipe operator` or error near `from` | Flux sent to InfluxQL endpoint | Check request path; switch to `/api/v2/query` if server supports Flux |
| Error on `SELECT` or `FROM` when calling `/api/v2/query` | InfluxQL/SQL sent to Flux endpoint | Rewrite in Flux or use the right InfluxQL/SQL endpoint |
| `404 page not found` | Wrong API path or port from another generation | Check version, base URL, and route |
| Flux query reports endpoint missing on 1.x | Version older than 1.8 or Flux disabled | Check version and `flux-enabled` |
| Flux query reports unsupported on 3.x | Flux is not officially supported in InfluxDB 3 | Migrate to SQL or InfluxQL |
| InfluxQL reports database/bucket not found on 2.x | Missing/wrong DBRP mapping or `db`/`rp` mismatch | List mappings and cross-check bucket ID |
| InfluxQL reports `SELECT INTO` unsupported on 2.x | Compatibility API is read-only | Move output writes to Flux `to()` or tasks |
| `SHOW MEASUREMENTS` or `SHOW TAG KEYS` fails on 3 Core | Metaquery unsupported | Use SQL `SHOW TABLES`/`SHOW COLUMNS` or supported schema discovery |
| `SLIMIT`/`SOFFSET` fails on 3 Core | InfluxQL feature not implemented | Rewrite with SQL `LIMIT`/appropriate filters or drop series limit |
| Multi-day query fails on 3 Core | Exceeds Core `query-file`/time range limit | Split time range; inspect `query-file-limit` |
| HTTP 401 | Token or auth scheme mismatched for API | Check `Token`/`Bearer`/`Basic` per endpoint and permissions |
| HTTP 200 yet empty results | Wrong time range, DBRP, bucket, measurement, tag filter, or error inside response body | Check `results`, `error`, timestamps, and minimal query |
| Returns JSON while client expects CSV | Missing or wrong `Accept` header | Use `Accept: application/csv` for Flux API v2 or suitable format for API v3 |

### 5.1. Sequential Diagnosis

1. Record exact versions of InfluxDB, CLI, and client library.
2. Identify product: OSS 1.x, OSS 2.x, 3 Core, 3 Enterprise, or Cloud.
3. Log exact endpoint, method, headers, query parameters, and body; redact tokens.
4. Identify the language from query syntax.
5. Match endpoint against language in the Section 2 matrix.
6. Verify routing resources: `org`/`orgID`, `bucket`, DBRP, or `database`.
7. Run a minimal query targeting one measurement/table, one field, and a short time window.
8. Check specific feature support in the exact version's supported/unsupported table.
9. Read both HTTP status and response body; for InfluxQL, check `error` inside JSON results.
10. Change endpoint, headers, or rewrite query only after identifying the broken layer.

## 6. Converting Queries When a Language Is Unsupported

No automatic converter guarantees semantic equivalence across every InfluxQL, Flux, and SQL query. Conversions must preserve time ranges, group keys, null handling, data types, and result ordering.

### 6.1. From InfluxQL to Flux in InfluxDB 2.x

InfluxQL:

~~~sql
SELECT mean("temperature")
FROM "sensors"."autogen"."environment"
WHERE time > now() - 1h
  AND "site" = 'factory-a'
GROUP BY time(5m), "device"
~~~

Flux:

~~~flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "factory-a")
    |> group(columns: ["device"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

In this example, bucket `sensors` must be the bucket routed by DBRP `sensors.autogen` if matching the legacy query. Verify window alignment and empty-interval handling; `aggregateWindow()` is not by default equivalent to every InfluxQL `fill()` variant.

### 6.2. From Flux to SQL in InfluxDB 3

Flux:

~~~flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "factory-a")
    |> aggregateWindow(every: 5m, fn: mean)
~~~

Illustrative SQL:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS window,
    site,
    AVG(temperature) AS mean_temperature
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'factory-a'
GROUP BY window, site
ORDER BY window;
~~~

Compare results by window, tag, and timestamp. Confirm `date_bin()` and window expressions against the server's SQL/DataFusion version. If exact parity with Flux `aggregateWindow` is required, verify timezone, offset, window boundaries, and empty-window behavior before accepting the conversion.

### 6.3. Replacing Unsupported Administrative or Write Features

Some InfluxQL statements in 1.x both read data and manage databases, retention policies, or privileges. In 2.x, these move to organization, bucket, token, and DBRP resources via admin CLI/API. `SELECT INTO` used to persist query results should be migrated to Flux pipelines with `to()` or appropriate tasks. Do not send admin commands to the `/query` compatibility endpoint.

In 3.x, managing databases/tables and querying use corresponding v3 APIs. Do not assume 2.x DBRP mappings or buckets remain the routing model in the Core v3 API.

## 7. Inspect CLI and Client Libraries

An older CLI can connect to the right host while calling the wrong API or sending the wrong language.

| CLI | Purpose | Example |
|---|---|---|
| 1.x `influx` | InfluxQL shell | `influx` then run `SELECT ...` |
| 1.x `influx` with Flux | Flux REPL on 1.8+ with Flux enabled | `influx -type=flux -path-prefix=/api/v2/query` |
| 2.x `influx` | Flux queries and 2.x management | `influx query 'from(bucket: ...)'` |
| 2.x CLI `influx v1 shell` | InfluxQL via compatibility API | `influx v1 shell` |
| `influxdb3` | SQL or InfluxQL queries on 3.x | `influxdb3 query --database sensors --language influxql 'SELECT ...'` |

When using client libraries:

- Verify the client supports the exact server API and version.
- Verify whether the client generates Flux, InfluxQL, or SQL; do not judge merely by a `query()` method name.
- Check base URL, port, organization/database, bucket/DBRP, and auth scheme.
- Check whether the client automatically appends `/api/v2/query` or `/query` to the base URL.
- If an older client only supports InfluxDB 1.x, use the compatibility API when supported by the target product; do not assume all legacy statements work.
- With InfluxDB 3, consider v3 clients or Flight SQL when Arrow formats and matching capabilities are needed.

## 8. Post-Fix Verification Process

A fix is complete only when the request hits the right endpoint in a supported language and produces results matching business requirements.

### 8.1. Minimal Verification Suite

| Check | What to confirm |
|---|---|
| Endpoint | Exact host, port, path, and method |
| Content type | Body is Flux/JSON in the format expected by the endpoint |
| Authentication | Valid token, right scheme, and read permission on the resource |
| Routing | `org`, `bucket`, DBRP, or `database` points to the right data |
| Syntax | Parser accepts query in the right language |
| Feature support | Functions, statements, metaqueries, and clauses supported on target version |
| Time range | Start/stop, timezone, and precision match requirements |
| Result shape | Columns, grouping, nulls, sorting, and limits fit the application |
| Regression | Dashboards, alerts, and related queries continue working |

### 8.2. Compare Results Before and After Conversion

Pick a short window containing known data and save reference results:

- Number of points or rows returned.
- First/last timestamps and sample timestamps.
- Returned measurements/tables, tags, and fields.
- Min, max, mean, or relevant aggregates.
- Group keys and gap handling.
- Sort order, limit, and data types.

Never compare two queries run across different time ranges or different buckets/databases. While data is actively arriving, use a closed historical window or a fixed watermark so results do not shift between runs.

### 8.3. Document Reasons for Unsupported Features

When changing design due to missing features on the target version, record:

1. Legacy statement or function.
2. Legacy version and endpoint.
3. Error message and documentation confirming the limitation.
4. Chosen replacement approach.
5. Tested semantic differences.
6. Affected dashboards, alerts, or applications.

This prevents someone from reverting to the legacy query in a future deployment.

## 9. Complete Troubleshooting Example

### Symptom

A legacy dashboard sends a Flux query to InfluxDB 3 Core. The request returns a parser error near the `from` keyword.

### Collect Evidence

Record:

- Server: InfluxDB 3 Core, default port 8181.
- Endpoint: `/api/v2/query`.
- Body: `from(bucket: "sensors") |> range(start: -1h)`.
- HTTP response and matching server logs.
- Dashboard expects per-device temperatures over the last hour.

### Identify Root Cause

The endpoint and body belong to InfluxDB 2.x's Flux model. InfluxDB 3 does not support Flux; the error cannot be fixed by altering parentheses or adding a `Content-Type` header.

### Fix

Rewrite the query in SQL or InfluxQL. For SQL, use the corresponding database and table:

~~~sql
SELECT time, device, temperature
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time;
~~~

Send to `/api/v3/query_sql` with `db=sensors` and a v3-appropriate token.

### Verify

1. Inspect HTTP response and returned data format.
2. Compare point counts, timestamps, and values against the reference query over the same window.
3. Confirm the dashboard reads the right columns and timezone.
4. Test alerts and other queries sharing the same datasource.
5. Document the new language/API in dashboard configuration and runbooks.

If an application must retain Flux, it must continue running against an InfluxDB product that supports Flux; InfluxDB 3 is not a Flux-compatible backend.

## 10. Checklist for Wrong Query Language or API Issues

### Before Fixing

- [ ] Identified exact product and version.
- [ ] Identified query language from query text.
- [ ] Recorded endpoint, port, method, headers, query parameters, and body.
- [ ] Redacted tokens and credentials before saving logs.
- [ ] Confirmed whether the query reads, writes, or performs admin actions.

### During Diagnosis

- [ ] Matched endpoint against language and version.
- [ ] Checked whether Flux is enabled if using InfluxDB 1.8+.
- [ ] Checked DBRP if using InfluxQL on InfluxDB 2.x.
- [ ] Checked organization/bucket on 2.x Flux API.
- [ ] Checked database and v3 API on InfluxDB 3.
- [ ] Checked supported/unsupported statements, functions, and metaqueries.
- [ ] Read both HTTP status and response body.
- [ ] Built a minimal query to isolate dashboard/client bugs.

### After Fixing

- [ ] Request targets the right endpoint and method.
- [ ] Headers and authentication match the API.
- [ ] Query syntax is accepted by the parser.
- [ ] Features used in the query are supported by the version.
- [ ] Results are accurate in time range, tags, fields, groups, and values.
- [ ] Related dashboards, alerts, and client libraries tested.
- [ ] Configuration and operational docs updated with the exact language/API.

## References

- [Query data with InfluxQL — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP mappings, `/query` compatibility API, and supported/unsupported statements.
- [InfluxDB 1.x compatibility API — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — `/query`, `/write` compatibility endpoints, and InfluxQL limitations.
- [Query data with Flux — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — Flux syntax and query patterns.
- [Query API — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/api/query/) — method, headers, body, and response of the Flux API.
- [Enable Flux — InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux available in 1.8+ and requires `flux-enabled`.
- [Execute Flux queries — InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/flux/guides/execute-queries/) — `/api/v2/query` endpoint and headers for Flux on 1.x.
- [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — differences across InfluxDB 3 products and supported query languages.
- [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL, unsupported Flux, CLI, and Core query time range limits.
- [InfluxDB 3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — `/api/v3/query_sql`, `/api/v3/query_influxql`, parameters, and result formats.
- [InfluxDB v1 HTTP query API in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/) — `/query` endpoint, InfluxQL, and compatible auth.
- [InfluxQL feature support — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — support status for `SLIMIT`, `SOFFSET`, metaqueries, and functions.
- [SQL reference — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/sql/) — SQL syntax, identifiers, quoting, and literals.
- [SQL query guide — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — querying tables, schemas, and aggregations in SQL.

> Feature support depends on product, minor version, configuration, and endpoint. InfluxDB 3 Core's InfluxQL support matrix evolves as implementation progresses; consult current documentation for your exact product before deciding whether to retain or migrate a query.
