# InfluxDB 3 /api/v3 Write and Query APIs

> **Chapter:** HTTP API. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides you through using InfluxDB 3's native HTTP APIs prefixed with **/api/v3** to write and query time-series data. Focus areas include the line protocol write endpoint, SQL/InfluxQL query endpoints, token authentication, database, precision, query parameters, responses, partial writes, WAL durability, common errors, and safe application integration.

## 1. Objectives and Scope

InfluxDB 3 provides a native HTTP API that can be used to write and query data without relying on the CLI. This API suits backends, integration services, operational tools, and applications calling InfluxDB over the network.

After this lesson, learners can:

1. Distinguish the write endpoint **/api/v3/write_lp** from query endpoints **/api/v3/query_sql** and **/api/v3/query_influxql**.
2. Send line protocol to the right database, choose explicit precision, and authenticate with a token.
3. Read HTTP responses, handle partial writes, and understand the effects of `accept_partial`/`no_sync`.
4. Send SQL or InfluxQL queries via the API, passing `database`, `format`, and parameters properly.
5. Handle timeouts, retries, batching, payload limits, authentication errors, and schema errors.
6. Verify data with a write → query → result comparison flow while protecting tokens and sensitive data.

**Version Scope:** content focuses on **InfluxDB 3 Core** and native v3 APIs documented for Core. InfluxDB 3 Enterprise/Cloud may have additional endpoints, limits, permissions, and features; consult documentation for your running edition. v1/v2 compatibility APIs are not the focus of this lesson.

## 2. /api/v3 Endpoint Map

| Purpose | Endpoint | HTTP Method | Payload/Format |
| --- | --- | --- | --- |
| Write line protocol | **/api/v3/write_lp** | POST | Text line protocol |
| Query SQL | **/api/v3/query_sql** | POST or GET per supported invocation | SQL; results can be JSON/CSV/Parquet depending on parameters and version capabilities |
| Query InfluxQL | **/api/v3/query_influxql** | POST or GET per supported invocation | InfluxQL; results per supported query API formats |

All endpoints require specifying a **database** and appropriate permissions. Do not confuse the write endpoint with query endpoints:

- **write_lp** accepts line protocol lines and writes points.
- **query_sql** sends SQL to the query engine.
- **query_influxql** sends compatible InfluxQL on 3 Core.

An API can accept a syntactically valid request and still return empty results due to the wrong database, time range, or filter. Always check responses and perform a readback query.

~~~mermaid
flowchart TD
  A["Application / script / gateway"] --> B{"Task"}
  B -->|"Write"| C["POST /api/v3/write_lp"]
  B -->|"SQL Query"| D["POST /api/v3/query_sql"]
  B -->|"InfluxQL Query"| E["POST /api/v3/query_influxql"]
  C --> F["Database + line protocol + precision"]
  D --> G["Database + SQL + format"]
  E --> H["Database + InfluxQL + format"]
  F --> I["Validate / WAL / write response"]
  G --> J["Query engine / result format"]
  H --> J
  I --> K["Readback / monitoring"]
  J --> K
~~~

## 3. Authentication, Database, and Connectivity

### 3.1. Token in Authorization Header

InfluxDB 3 Core uses tokens for authentication. For native v3 APIs, pass the token in the header:

~~~http
Authorization: Bearer YOUR_TOKEN
~~~

A token may be an admin/operator token or a resource token depending on granted permissions. Applications that only write to a needed database should use a token with corresponding write permissions; read components that only query should be granted read permissions. Do not use admin tokens across every service.

### 3.2. Environment Variables and HTTPS

In a Bash shell, you can hold tokens in environment variables:

~~~bash
export INFLUXDB3_HOST="https://influx.example.internal"
export INFLUXDB3_DATABASE="iot_raw"
export INFLUXDB3_AUTH_TOKEN="REPLACE_WITH_SECRET"
~~~

In production, fetch secrets from a secret manager or the runtime environment's secret management mechanism. Never place tokens in source code, committed config files, query logs, exception messages, or URL query strings. Use HTTPS over the network and keep TLS certificate verification enabled.

### 3.3. Connection Example with cURL

~~~bash
curl --silent --show-error \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://influx.example.internal/health"
~~~

The `/health` endpoint only checks server health status; it does not prove the token has permission to write or query a database. Verify permissions with a dedicated read/write request on an assigned test database.

## 4. Writing Data with /api/v3/write_lp

### 4.1. Request Structure

Native endpoint for writing line protocol:

~~~http
POST /api/v3/write_lp?db=DATABASE&precision=second
Authorization: Bearer TOKEN
Content-Type: text/plain; charset=utf-8

measurement,tag_key=tag_value field_key=field_value timestamp
~~~

Key parameters:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| **db** | Target database | Must exist and token must have write permission |
| **precision** | Timestamp unit | Can be `auto`, `nanosecond`, `microsecond`, `millisecond`, or `second` |
| **accept_partial** | Whether to accept valid lines when a batch has invalid lines | Defaults to `true` on native endpoint |
| **no_sync** | Whether to skip waiting for WAL sync before responding | Defaults to `false`; `true` lowers latency but reduces durability guarantees |

Timestamps omitted in line protocol are assigned arrival time by the server. For event-time sources, send explicit timestamps and choose the right precision.

### 4.2. Example Writing One Point

Assume database **iot_raw** is created, the token has write permission, and timestamps are in seconds:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/write_lp?db=iot_raw&precision=second" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800'
~~~

The timestamp in the example is Unix seconds for illustration only. When running for real, substitute a recent timestamp if the database has a short retention period. Do not send seconds timestamps while omitting `precision=second`, because default/`auto` could interpret them differently from the application contract.

### 4.3. Writing a Batch of Multiple Points

A line protocol body consists of multiple lines, one point per line:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644800
weather,site=hn-01,sensor=th-07 temperature_c=26.8,humidity_pct=74.0 1796644810
weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=70.8 1796644810
~~~

Send in one request:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/write_lp?db=iot_raw&precision=second" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @weather.lp
~~~

Batching reduces request overhead and increases throughput. However, oversized batches increase memory consumption, latency, and the blast radius when errors occur. Choose batch size based on line count, byte size, write rate, response time, and version/edition request limits.

### 4.4. Choosing Precision

The native write endpoint supports:

| precision Value | Timestamp Interpreted As |
| --- | --- |
| `auto` | Server infers from timestamp magnitude |
| `nanosecond` | Nanoseconds |
| `microsecond` | Microseconds |
| `millisecond` | Milliseconds |
| `second` | Seconds |

If the timestamp is `1796644800` (seconds), set `precision=second`. If the timestamp is `1796644800000` (milliseconds), set `precision=millisecond`. Do not rely on `auto` when the system might emit timestamps in mixed units; normalize at the producer.

### 4.5. no_sync and Write Durability

By default `no_sync=false`: the server waits for the WAL to be persisted per write endpoint mechanics before acknowledging. Setting `no_sync=true` can return responses earlier, but risks data loss if the server crashes before WAL synchronization. Only use it when you have measured the trade-off and the data can be regenerated; do not enable it just to improve benchmarks.

## 5. Partial Writes and accept_partial

### 5.1. Native Endpoint Default

With **/api/v3/write_lp**, `accept_partial` defaults to `true`. When a batch contains both valid and invalid lines, the server may write the valid lines and reject the erroneous lines; the response can be **400 Bad Request** along with partial write details.

This means **HTTP 400 does not necessarily mean zero lines were written**. Applications must parse the response body to determine:

- Which lines were rejected.
- Which parse, data type, schema, or limit error caused the failure.
- Which lines may have been accepted.
- Whether to resend the entire batch or only the failed lines.

### 5.2. When Batch-Level All-or-Nothing Is Needed

Set `accept_partial=false`:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/write_lp?db=iot_raw&precision=second&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @weather.lp
~~~

When an invalid line is present, the endpoint rejects the entire batch rather than writing the valid subset. This is a delivery-semantics decision; it does not replace a transaction between InfluxDB and the source system, nor does it make a sequence of multi-batch requests a single transaction.

### 5.3. Handling Partial Writes Properly

1. Keep the original batch and a correlation ID on the producer side.
2. When receiving 400, parse the body against the response schema of the running API.
3. Route faulty lines to a dead-letter/quarantine store for correction or separate handling.
4. Do not blindly resend the entire batch if part of it was already written.
5. Run a readback query or reconcile by timestamp/tags to determine state before retrying.

When request-level atomicity matters, choose `accept_partial=false`. For high-throughput ingestion where individual faulty lines can be handled separately, `accept_partial=true` can be helpful, provided the producer understands the response.

## 6. Querying SQL with /api/v3/query_sql

### 6.1. GET for Simple Queries

`GET` suits short queries whose parameters fit easily in the query string. Use `--get` and `--data-urlencode` so cURL encodes SQL properly:

~~~bash
curl --get "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, site, sensor, temperature_c FROM weather WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 20"
~~~

Required parameters:

- **db:** database to query.
- **q:** SQL statement.

Optional parameters include `format` and `params`.

### 6.2. POST for Long or Parameterized Queries

`POST` sends properties in a JSON body, convenient for long queries:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT sensor, AVG(temperature_c) AS mean_c FROM weather WHERE time >= now() - INTERVAL '1 hour' GROUP BY sensor ORDER BY sensor",
  "format": "json"
}
JSON
~~~

The body can include `db`, `q`, `format`, and `params`. Never directly concatenate user strings into SQL; when values come from external requests, use parameterized queries as covered in section 8.

### 6.3. Result Formats

| Format/Accept | Characteristics | When to Use |
| --- | --- | --- |
| **json** | Readable JSON, suits standard APIs | Applications parsing small/medium results |
| **jsonl** | Each line is a JSON object, streamable | Large results or row-by-row processing |
| **csv** | Tabular row/column data | Importing into spreadsheets or CSV pipelines |
| **parquet** | Binary columnar format | Data analytics and interchange with Parquet-capable tools |
| **pretty** | Human-readable display if supported by endpoint/version | Manual debugging |

The API reference documents `Accept` headers such as `application/json`, `application/jsonl`, `application/vnd.apache.parquet`, and `text/csv`; the query guide also includes the `format` parameter. Pick the format matching the actual API/version, and read the response `Content-Type` rather than guessing from file extensions.

Example requesting JSONL:

~~~bash
curl --get "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/jsonl" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, sensor, temperature_c FROM weather WHERE time >= now() - INTERVAL '1 hour'"
~~~

JSONL is well suited for reading row by row and streaming, avoiding parsing a huge JSON array in memory. If choosing Parquet, the client must understand how to decode Parquet and handle binary responses.

### 6.4. Reading Responses and Query Errors

HTTP 200 indicates the query executed successfully per the API; response body structure depends on `format`. Results can be an array of objects, JSONL, CSV, or binary. A query returning zero rows can still return 200 with an empty result set.

Common errors:

- **400 Bad Request:** SQL syntax error, missing/mismatched parameter type, or invalid query.
- **401 Unauthorized:** missing, wrong, or invalid token.
- **403 Forbidden:** valid token without permission to query the database.
- **404 Not Found:** database or endpoint does not exist.
- **405 Method Not Allowed:** HTTP method not supported by the endpoint.
- **422 Unprocessable Entity:** syntactically valid query that cannot be executed due to conditions/schema/limits.

Read the response body for specific error details. Do not write tokens or queries containing sensitive data into unprotected logs.

## 7. Querying InfluxQL with /api/v3/query_influxql

InfluxDB 3 Core supports both SQL and InfluxQL. The native v3 endpoint for InfluxQL is **/api/v3/query_influxql**; InfluxDB 2.x Flux is not supported on 3 Core.

### 7.1. GET with Query String

~~~bash
curl --get "https://influx.example.internal/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT MEAN(temperature_c) FROM weather WHERE time > now() - 1h GROUP BY time(5m), sensor"
~~~

### 7.2. POST with JSON Body

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT MEAN(temperature_c) FROM weather WHERE time > now() - 1h GROUP BY time(5m), sensor",
  "format": "json"
}
JSON
~~~

InfluxQL fits when maintaining queries written in InfluxDB 1.x syntax or needing time-series functions like `GROUP BY time`. SQL fits joins, schema inspection, and relational-style queries supported by 3 Core. Choose one language per query; do not send Flux to the InfluxQL endpoint.

### 7.3. When to Use the v1-Compatible /query Endpoint?

3 Core also exposes an InfluxDB 1.x-compatible **/query** endpoint. It helps legacy clients/connectors, though it is not the native v3 endpoint emphasized in this lesson. For new integrations, prefer `/api/v3/query_sql` or `/api/v3/query_influxql` to make database, language, and result format explicit.

| Endpoint | Language | Purpose |
| --- | --- | --- |
| `/api/v3/query_sql` | SQL | Native SQL query API |
| `/api/v3/query_influxql` | InfluxQL | Native InfluxQL query API |
| `/query` | InfluxQL v1 compatibility | Supporting legacy integrations |

## 8. Parameterized Queries: Safely Passing User Input into WHERE

### 8.1. Why Avoid String Concatenation?

Suppose an application accepts a sensor name from an HTTP request. If concatenated directly into SQL, user input could alter the query structure. Parameterized queries separate the statement from values, reducing the risk of SQL/InfluxQL injection.

In InfluxDB 3 Core, named parameters use **$parameter** syntax and are currently supported in **WHERE** expressions. Do not use parameters in place of table/column names, `SELECT`, `GROUP BY`, function arguments, or duration literals.

### 8.2. SQL POST with params

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT time, sensor, temperature_c FROM weather WHERE time >= $min_time AND temperature_c >= $min_temp AND sensor = $sensor ORDER BY time DESC",
  "params": {
    "min_time": "2026-12-01T00:00:00Z",
    "min_temp": 25.0,
    "sensor": "th-07"
  }
}
JSON
~~~

Supported parameter value types include `null`, `boolean`, `unsigned integer`, `integer`, `double`, and `string`. For time bounds, pass timestamps as strings. Every placeholder in the query must have a corresponding value; missing parameters cause an error.

### 8.3. Parameterized InfluxQL Queries

The `/api/v3/query_influxql` endpoint also supports `params`:

~~~bash
curl --request POST \
  "https://influx.example.internal/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary @- <<'JSON'
{
  "db": "iot_raw",
  "q": "SELECT temperature_c FROM weather WHERE time >= $min_time AND temperature_c >= $min_temp AND sensor = $sensor",
  "params": {
    "min_time": "2026-12-01T00:00:00Z",
    "min_temp": 25.0,
    "sensor": "th-07"
  }
}
JSON
~~~

### 8.4. Parameter Limitations

Parameters only substitute values within `WHERE` predicates. They cannot substitute identifiers like table/column names, functions or `GROUP BY` expressions, or `INTERVAL` literals. When dynamic table/column selection is needed, use an application-layer allowlist to map to controlled identifiers; never let users supply arbitrary identifiers.

Parameterized queries improve input safety, though current documentation does not promise query caching or faster execution; the primary goal is separating data from query text.

## 9. Response Formats and Result Handling in Applications

### 9.1. Do Not Assume Every Response Is an Identical JSON Object

The query API can return JSON, JSONL, CSV, or Parquet. Applications need to:

1. Check HTTP status before parsing the body.
2. Read `Content-Type` to know the actual response format.
3. Choose the parser matching the requested format.
4. Handle empty results without treating them as HTTP errors.
5. Read the error body on non-success statuses; do not just log a generic "query failed" string.

JSON can suit small results. JSONL enables row-by-row processing and suits large results. CSV is convenient for spreadsheet tools; Parquet fits columnar analytics pipelines but requires a compatible binary parser.

### 9.2. Chunking and Streaming

For large results, prefer streamable formats or split queries into time windows. Avoid loading the entire response into memory if you only need to aggregate groups. Some endpoints/formats stream results in their own way; check the behavior of the actual API and HTTP client.

Example handling JSONL via shell:

~~~bash
curl --get "https://influx.example.internal/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/jsonl" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, sensor, temperature_c FROM weather WHERE time >= now() - INTERVAL '1 hour'" \
  --output weather.jsonl
~~~

`weather.jsonl` is the output of the request; in production applications, process the stream directly if the HTTP library supports it and retain outputs per auditing requirements.

## 10. Query Limits and Splitting Workloads

### 10.1. Time Range Limit in InfluxDB 3 Core

Current **InfluxDB 3 Core** documentation notes a query time range limit of roughly **72 hours** (applying to both recent and historical data) to protect performance. Actual limits may vary by version, configuration, or edition; verify before designing long-term reports.

This means a database can store data for longer than 72 hours, yet a single Core query request is not necessarily permitted to scan a wider span. **Retention** and **query time range limit** are two distinct concepts.

### 10.2. Splitting Historical Queries into Windows

If you need to analyze 30 days, split into time windows smaller than the limit, such as 24-hour slices:

~~~sql
SELECT sensor, COUNT(*) AS samples, AVG(temperature_c) AS mean_c
FROM weather
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time < TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY sensor;
~~~

Run sequentially per day, record window start/end, and combine results at the application layer. If you need a weighted overall mean, sum the per-window totals and counts and divide total/count; do not take an unweighted average of daily means when sample counts differ across days.

### 10.3. Payload Limits and Query Cost

No single batch or query size fits every deployment. When a request is too large, a proxy or server can return a payload error; when a query is too broad, runtime and resource usage rise. Monitor:

- Line count and byte size of write batches.
- Returned row count, response bytes, and query duration.
- Database, table, time range, and filters used.
- 4xx/5xx rates, timeouts, and retry counts.
- Concurrency and timeout limits across client/proxy/server.

Reduce query cost with time predicates, selecting only necessary columns, filtering tags/fields appropriately, and using `LIMIT` when only test samples are needed. Avoid `SELECT *` on large tables when the application only needs two columns.

## 11. HTTP Errors and Retry Strategy

| Status / Symptom | Common Cause | Action |
| --- | --- | --- |
| **200** query | Query executed successfully | Parse according to format; account for potentially empty row set |
| **204** write | Write request accepted | Check response semantics, partial write, and readback per policy |
| **400** | Invalid line protocol or query; partial write | Read body, classify failing lines, do not blindly retry full payload |
| **401** | Missing/invalid token or wrong scheme | Check Bearer token, expiry/rotation, and secret injection |
| **403** | Valid token lacking permission | Grant least-privilege permission for needed database/action |
| **404** | Database or endpoint does not exist | Check `db`, URL, path, and version |
| **405** | HTTP method not supported | Use GET/POST matching the endpoint |
| **413** | Request exceeds proxy/server limits | Split batch or reduce response request size |
| **422** | Query/schema/limit cannot be processed | Read error details; check types, table/column/database limits |
| **429** | Rate limit/overload per deployment | Slow down, backoff, honor `Retry-After` if present |
| **5xx / timeout** | Server, network, or proxy error | Bounded retries, exponential backoff, and reconcile before resending |

### 11.1. Do Not Retry All Errors the Same Way

- Syntax errors, type mismatches, missing permissions, or wrong databases must be fixed in configuration/payload first.
- Timeouts do not prove the server failed to write; the request may have been processed while the response was lost.
- 429/5xx can be retried after backoff, but cap attempt count and total duration.
- 400 partial writes on the native write endpoint must be handled per the response body; do not resend the entire batch if part of it was written.

### 11.2. Application-Layer Idempotency

InfluxDB identifies points by measurement/table, tag set, and timestamp. Retrying a metric with the same identity and same values can yield a state equivalent to a single write. However, if two requests share the same identity with different field values, InfluxDB 3 merge/overwrite semantics do not guarantee the later write always wins.

Therefore:

1. Preserve the original timestamp and payload of a measurement across retries.
2. Never generate a new timestamp just to retry the same event.
3. For business events, store an event ID at the source/queue and establish appropriate deduplication rules.
4. Reconcile results via readback queries or queue state before deciding to resend.

The write API does not automatically provide an exactly-once transaction between InfluxDB and the event-producing system.

## 12. Application Integration Examples

### 12.1. Python Calling the Write API over HTTP

Example using `requests` to send a line protocol batch; requires installing the `requests` package and setting environment variables:

~~~python
import os
import requests

host = os.environ["INFLUXDB3_HOST"].rstrip("/")
token = os.environ["INFLUXDB3_AUTH_TOKEN"]
database = os.environ["INFLUXDB3_DATABASE"]

payload = "\n".join([
    "weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800",
    "weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644800",
])

response = requests.post(
    f"{host}/api/v3/write_lp",
    params={
        "db": database,
        "precision": "second",
        "accept_partial": "false",
    },
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "text/plain; charset=utf-8",
    },
    data=payload.encode("utf-8"),
    timeout=(3.0, 15.0),
)

if response.status_code not in (200, 204):
    raise RuntimeError(
        f"InfluxDB write failed: {response.status_code}: {response.text}"
    )
~~~

This example demonstrates a synchronous request with connect/read timeouts. Production code should add bounded retries for transient failures, partial-response parsing when `accept_partial=true`, correlation ID logging, and error content sanitization.

### 12.2. Python Calling the SQL Query API

~~~python
import os
import requests

host = os.environ["INFLUXDB3_HOST"].rstrip("/")
token = os.environ["INFLUXDB3_AUTH_TOKEN"]
database = os.environ["INFLUXDB3_DATABASE"]

query = """
SELECT sensor, AVG(temperature_c) AS mean_c
FROM weather
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY sensor
ORDER BY sensor
"""

response = requests.post(
    f"{host}/api/v3/query_sql",
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    },
    json={"db": database, "q": query, "format": "json"},
    timeout=(3.0, 30.0),
)
response.raise_for_status()
rows = response.json()
for row in rows:
    print(row["sensor"], row["mean_c"])
~~~

The JSON response structure depends on `format` and API version; the example illustrates handling a list of objects per the documented query API response. If the API returns a wrapper or different schema, check `Content-Type` and the response contract before parsing.

### 12.3. Using Parameterized Queries in Applications

When the sensor or threshold comes from external input, use a POST body with `params`:

~~~python
payload = {
    "db": database,
    "q": (
        "SELECT time, sensor, temperature_c FROM weather "
        "WHERE time >= $start_time AND sensor = $sensor "
        "AND temperature_c >= $minimum"
    ),
    "params": {
        "start_time": "2026-12-01T00:00:00Z",
        "sensor": "th-07",
        "minimum": 25.0,
    },
}

response = requests.post(
    f"{host}/api/v3/query_sql",
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    },
    json=payload,
    timeout=(3.0, 30.0),
)
response.raise_for_status()
~~~

Parameters only apply within `WHERE` expressions. If users must select a measurement/table, use an allowlist in code; never pass arbitrary table names directly.

## 13. Lab: write → query → verify via API

The lab runs on a **test InfluxDB 3 Core** instance with an **api_lab** database already created and a token having read/write permissions on that database. Do not use a production database.

### Step 1. Prepare Environment Variables

~~~bash
export INFLUXDB3_HOST="http://localhost:8181"
export INFLUXDB3_DATABASE="api_lab"
export INFLUXDB3_AUTH_TOKEN="REPLACE_WITH_LAB_TOKEN"
~~~

### Step 2. Write Two Points via Native Write API

~~~bash
curl --request POST \
  "$INFLUXDB3_HOST/api/v3/write_lp?db=$INFLUXDB3_DATABASE&precision=second&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<'LP'
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644800
LP
~~~

Replace the timestamps with two recent ones if lab retention is short. Keep `precision=second` matching the payload. If the request fails, read the response body before retrying.

### Step 3. Query with SQL

~~~bash
curl --get "$INFLUXDB3_HOST/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=$INFLUXDB3_DATABASE" \
  --data-urlencode "q=SELECT sensor, temperature_c, humidity_pct FROM weather ORDER BY time DESC LIMIT 10"
~~~

Expect both sensors `th-07` and `th-08`, temperatures `26.7` and `27.1`, and humidity `74.2` and `70.5`. If the query returns no rows, check whether the timestamps fall within the time range/retention, database, token, and table name.

### Step 4. Query the Same Data with InfluxQL

~~~bash
curl --get "$INFLUXDB3_HOST/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=$INFLUXDB3_DATABASE" \
  --data-urlencode 'q=SELECT temperature_c FROM weather WHERE time > now() - 1h'
~~~

If using historical timestamps, replace `now() - 1h` with a window covering the lab timestamps. The two languages have different syntax but read the same database/table.

### Step 5. Test Errors on a Dedicated Lab Database

- Send the wrong field type in a separate table to observe a schema error.
- Use a token lacking write permission to confirm 403.
- Send a batch with one invalid line using `accept_partial=true`, read the response body, and identify the rejected line.
- Repeat with `accept_partial=false` and compare semantics.
- Send a timestamp with mismatched precision and query the time range to observe the point landing elsewhere or being rejected.

Do not use faulty batches to test against tables serving production.

## 14. Security and API Operations Checklist

- [ ] Correct version/edition and native v3 endpoints.
- [ ] Database exists, token has permissions for the right actions/resources.
- [ ] Token is sent via `Authorization: Bearer` header, not in the URL.
- [ ] HTTPS/TLS is verified over the network.
- [ ] Line protocol has proper escaping, field types, and timestamp precision.
- [ ] Batches are bounded by line count and byte size.
- [ ] `accept_partial` is chosen intentionally and response bodies are parsed.
- [ ] `no_sync=false` stays default when durability matters.
- [ ] Queries include time predicates and select only needed columns.
- [ ] Use `params` for inputs in `WHERE`; identifiers are controlled by allowlists.
- [ ] Appropriate format chosen; JSONL/Parquet for large results if supported by the client.
- [ ] Retries have backoff, timeouts, attempt limits, and producer-side idempotency.
- [ ] Readback, error metrics, latency, request size, and audit logging are in place.
- [ ] Aware of Core's current time range limit and split query windows accordingly.

## 15. Self-Check Questions

1. **What is the native line protocol write endpoint?** `POST /api/v3/write_lp`.
2. **What are the SQL and InfluxQL endpoints?** `/api/v3/query_sql` and `/api/v3/query_influxql`.
3. **Where is the v3 token passed?** `Authorization: Bearer TOKEN`.
4. **What does `precision=second` mean?** Timestamps in the body are interpreted as Unix seconds.
5. **Does HTTP 400 on `write_lp` guarantee zero lines were written?** No if `accept_partial=true`; you must read the body.
6. **When should `accept_partial=false` be used?** When you want to reject the entire batch if any line is invalid.
7. **What does `no_sync=true` trade off?** Lower response latency in exchange for reduced assurance that data is persisted before acknowledgment.
8. **How do GET and POST queries differ?** GET passes query parameters in the URL; POST passes a JSON body, suited for long queries or `params`.
9. **Can parameterized queries replace table names?** No; placeholders are only supported in `WHERE` predicates per current documentation.
10. **What does an empty query with HTTP 200 mean?** The query succeeded but matched no rows in the filter scope; check database/time range/filters.
11. **Can Flux be used on InfluxDB 3 Core?** No; use SQL or InfluxQL.
12. **Does a 30-day retention guarantee a Core query can scan 30 days?** No; Core's query time range limit is a separate limit, currently documented at around 72 hours.

## 16. Official Documentation

- [InfluxDB 3 Core Write APIs](https://docs.influxdata.com/influxdb3/core/api/write-data/): write APIs and native/compatibility endpoints.
- [InfluxDB 3 Core write_lp endpoint](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): precision, accept_partial, no_sync, and write responses.
- [InfluxDB 3 Core Query data API reference](https://docs.influxdata.com/influxdb3/core/api/query-data/): GET/POST, db, q, params, format, and response codes.
- [Use the InfluxDB v3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/): querying SQL/InfluxQL over HTTP.
- [Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): named parameters, data types, and WHERE limits.
- [Parameterized InfluxQL queries](https://docs.influxdata.com/influxdb3/core/query-data/influxql/parameterized-queries/): using `params` with `query_influxql`.
- [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL and query time range limits.
- [InfluxDB 3 Core tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/): tokens, permissions, and credential management.

**Key Result to Remember:** `/api/v3/write_lp` accepts line protocol; `/api/v3/query_sql` and `/api/v3/query_influxql` execute queries; token, database, precision, format, and parameters must all match the API contract. A resilient integration also accounts for partial writes, durability, response formats, query limits, and retries, and proves data landed via readback rather than relying solely on a successful HTTP code.
