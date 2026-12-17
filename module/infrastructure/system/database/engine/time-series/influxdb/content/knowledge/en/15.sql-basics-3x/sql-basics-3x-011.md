# Query Parameters, Output Formats, and Streaming Results

> **Chapter:** SQL Basics (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Sending SQL queries to InfluxDB 3 via the HTTP API, choosing request parameters, passing values safely with parameterized queries, selecting JSON/JSONL/CSV/Parquet formats, and streaming large results. This lesson focuses on the request/response contract and client consumption; basic SELECT/WHERE syntax was covered previously.

## 1. From SQL Query to Application-Consumable Response

A dashboard may run SQL inside a web UI, whereas a backend service must send the same query over HTTP, authenticate, pass user-selected time ranges and sites, and forward results to the application. For InfluxDB 3 Core, the HTTP SQL query API is:

```text
GET  /api/v3/query_sql
POST /api/v3/query_sql
```

Both methods execute SQL against the selected database. They differ mainly in how parameters are transmitted:

- **GET:** parameters reside in the URL query string; convenient for short, simple queries.
- **POST:** parameters reside in a JSON request body; suited for long queries, many values, or parameterized queries.

A successful request depends on more than the SQL text. Clients must select the right database, a token with read privileges, the parameter delivery method, response format, and body-reading strategy. For large result sets, output format directly affects memory footprint and row-by-row processing capability.

```mermaid
flowchart TD
    A["App builds SQL + inputs"] --> B["POST or GET /api/v3/query_sql"]
    B --> C["Authorization + database + format + params"]
    C --> D["InfluxDB 3 Query Engine"]
    D --> E{"Response format"}
    E --> J["JSON: single JSON document"]
    E --> L["JSONL: one row per line"]
    E --> V["CSV: header + rows"]
    E --> P["Parquet: columnar binary data"]
    J --> R["Client parses full response"]
    L --> S["Client reads and processes line by line"]
    V --> T["CSV parser reads sequentially"]
    P --> U["Save file / read with Parquet engine"]
```

In this lesson, endpoints and examples target **InfluxDB 3 Core**. InfluxDB 3 Enterprise/Cloud offer similar query APIs per product docs, though host, TLS, permissions, and exact capabilities must be verified in your deployment environment.

## 2. Parameters of the HTTP SQL Query API

### 2.1. Endpoint and Methods

| Component | GET | POST |
|---|---|---|
| Path | `/api/v3/query_sql` | `/api/v3/query_sql` |
| SQL | Query parameter `q` | JSON property `q` |
| Database | Query parameter `db` | JSON property `db` |
| Response format | Query parameter `format` | JSON property `format` |
| Parameter values | JSON-encoded query parameter `params` | JSON property `params` |
| Request body | Not required for query-string mode | JSON, `Content-Type: application/json` |
| Suitable cases | Short queries, few parameters | Long queries, parameterized queries, application integration |

In both methods, `db` and `q` are required for the SQL query API. `format` and `params` are optional. When format is omitted, the HTTP API defaults to JSON.

### 2.2. Purpose of Each Parameter

| Parameter | Required? | Meaning |
|---|---|---|
| `db` | Yes | Name of the database to query |
| `q` | Yes | SQL statement to execute |
| `format` | No | Response format: `json`, `jsonl`, `csv`, `pretty`, or `parquet` |
| `params` | No | Parameter name-value pairs for parameterized queries |

The database is specified on the request, while the table goes in the SQL `FROM` clause. For instance, `db=plant_ops` selects the database; `FROM environment` selects the table inside that database. Do not confuse the database name with the table name.

### 2.3. Authentication and Headers

Requests require a token with query/read permission on the database. Common headers:

```http
Authorization: Bearer YOUR_DATABASE_TOKEN
Content-Type: application/json
Accept: application/jsonl
```

- `Authorization` carries the token. InfluxDB 3 examples use the `Bearer` scheme.
- `Content-Type: application/json` describes the JSON request body on POST.
- `Accept` indicates the response media type the client accepts. API docs list `application/json`, `application/jsonl`, `text/csv`, and `application/vnd.apache.parquet`.
- The `format` parameter selects format by short name; it can be passed in the query string or JSON body depending on the method used.

Never place tokens in the URL or the `q` parameter. URLs are frequently recorded in access logs, proxy logs, and terminal history. Use the Authorization header and protect tokens as secrets.

## 3. Sending Queries with GET

### 3.1. When Is GET Appropriate?

GET is convenient when queries are short, have few parameters, and can be safely URL-encoded. Example retrieving the five newest records from table `cpu`:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 5" \
  --data-urlencode "format=json"
```

`--get` tells curl to issue a GET request. `--data-urlencode` encodes each parameter properly, which is especially helpful when SQL contains spaces, quotes, plus signs, or special characters.

This example uses InfluxDB 3 Core's default local URL. Substitute your actual hostname, scheme, and port; do not assume managed services also listen on localhost.

### 3.2. Why Use --data-urlencode?

Never assemble SQL into a URL via naive string concatenation. SQL can contain spaces and newlines, single quotes for string literals, parentheses, comparison operators, and Unicode characters in tag names or string values.

If a URL is improperly encoded, the server may receive a truncated query or misparse parameters. Use an HTTP library or standard client URL-encoding to encode each query parameter.

### 3.3. Practical Limits of GET

GET is awkward for long SQL statements or requests with many dynamic values. URLs also face size limits imposed by browsers, proxies, and servers; query strings are commonly logged as well. For complex queries, multiple parameters, or backend services, POST JSON is usually easier to manage.

## 4. Sending Queries with POST JSON

### 4.1. Request Body Structure

POST places parameters inside a JSON object:

```json
{
  "db": "plant_ops",
  "q": "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 5",
  "format": "jsonl"
}
```

Sending with curl:

```bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "plant_ops",
    "q": "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '\''15 minutes'\'' ORDER BY time DESC LIMIT 5",
    "format": "jsonl"
  }'
```

In a shell, JSON and SQL quotes may require escaping. In real applications, use your language's JSON serializer to construct the body; never build JSON by concatenating unescaped inputs.

### 4.2. GET vs. POST

| Criterion | GET | POST |
|---|---|---|
| Short queries, quick tests | Very convenient | Suitable |
| Multi-line SQL | URL hard to read | JSON easy to read and maintain |
| Parameterized queries | Can pass JSON-encoded params in query string | Passes params object naturally in JSON |
| URL logs/history | Query appears in URL | Query resides in body |
| Structured body | No | Yes |
| Service recommendation | Use for simple requests | Usually preferred for complex requests |

POST does not make query execution inherently faster. Choosing between methods mainly affects representation, URL limits, and request maintainability.

## 5. Parameterized Queries: Passing Values Without String Concatenation

### 5.1. Why Parameterization Matters

Suppose a dashboard user selects a site and temperature threshold. Concatenating input directly into SQL is dangerous:

```text
sql = "SELECT * FROM environment WHERE site = '" + userSite + "'"
```

If input contains quotes or crafted SQL, query structure can be altered. Parameterized queries keep SQL structure fixed and send values separately in `params`. InfluxDB treats inputs as typed data rather than executing them as SQL code.

### 5.2. Named Placeholders

In SQL, write placeholders using `$` followed by the parameter name:

```sql
SELECT time, site, device_id, temp_c
FROM environment
WHERE time >= $min_time
  AND site = $site
  AND temp_c >= $min_temp
LIMIT 100;
```

Values are sent separately:

```json
{
  "min_time": "2026-12-07T00:00:00Z",
  "site": "hn_plant",
  "min_temp": 28.0
}
```

Placeholders `$min_time`, `$site`, and `$min_temp` must each have a corresponding value. If a parameter referenced in the query is missing, InfluxDB returns an error.

### 5.3. POST Parameterized Query Example

```bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "plant_ops",
    "q": "SELECT time, site, device_id, temp_c FROM environment WHERE time >= $min_time AND site = $site AND temp_c >= $min_temp ORDER BY time DESC LIMIT 100",
    "params": {
      "min_time": "2026-12-07T00:00:00Z",
      "site": "hn_plant",
      "min_temp": 28.0
    },
    "format": "jsonl"
  }'
```

`params` is an object mapping placeholder names (without the `$` prefix) to JSON values. Here the SQL structure remains fixed while the three values are supplied separately.

With GET, `params` is a JSON-encoded query parameter so the entire JSON must be URL-encoded. With POST, the JSON object is easier to read and less error-prone to escape; hence POST is generally better when passing multiple parameters.

GET example with two parameters; curl encodes both SQL and JSON params:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode 'q=SELECT time, site, temp_c FROM environment WHERE site = $site AND temp_c >= $threshold' \
  --data-urlencode 'params={"site":"hn_plant","threshold":28.0}' \
  --data-urlencode "format=jsonl"
```

### 5.4. Supported Parameter Data Types

InfluxDB 3 supports these value types:

| Type | JSON Example | Use Case |
|---|---|---|
| String | `"Kitchen"` | Tag or string field |
| Double / float64 | `22.5` | Temperature thresholds, ratios |
| Integer / int64 | `120` | Counters, quantities |
| Unsigned integer / uint64 | `1200` | Non-negative integer values |
| Boolean | `true` | On/off flags |
| Null | `null` | Null values where expressions allow |

Values must be compatible with the column type in the schema. Do not pass numbers as strings for numeric comparisons; for example, `22.5` is not `"22.5"`.

### 5.5. Parameterizing Timestamps

You can pass timestamp literals as string parameters:

```sql
SELECT time, room, temp
FROM home
WHERE time >= $start_time
  AND time < $stop_time;
```

Body:

```json
{
  "db": "home",
  "q": "SELECT time, room, temp FROM home WHERE time >= $start_time AND time < $stop_time",
  "params": {
    "start_time": "2026-12-07T00:00:00Z",
    "stop_time": "2026-12-08T00:00:00Z"
  }
}
```

InfluxDB interprets string parameters compared against the time column as timestamp literals. Use ISO 8601 with an explicit timezone to avoid confusing UTC with local time.

### 5.6. Where Parameters Are Not Supported

In InfluxDB 3, parameters are supported in `WHERE` predicate expressions. Do not assume placeholders can substitute any part of SQL.

| Do Not Parameterize | Unsupported Example Under Current Rules | How to Handle |
|---|---|---|
| Table names | `FROM $table_name` | Choose table from an application allowlist |
| Column names in SELECT | `SELECT $column` | Map valid choices to query templates |
| GROUP BY | `GROUP BY $tag` | Select a predefined query structure |
| Function arguments | `avg($temp)` | Write fixed column names in SQL |
| Duration literals | `INTERVAL $minutes` | Use a set of vetted query templates or fixed intervals |

If an application lets users pick tables or columns, never concatenate arbitrary raw input. Validate input against an allowed identifier list and select a predefined query template. Parameterization protects **values** in WHERE; it does not replace validation for dynamic SQL structure.

### 5.7. Parameterized Queries Are Not Prepared Statements

Distinguish three concepts:

- **Parameterized query:** SQL with placeholders and a request sending values separately in `params`.
- **Prepared statement:** a protocol or engine mechanism that prepares/compiles a statement for reuse.
- **Query cache:** storing query results or plans to lower cost on repeat runs.

InfluxDB 3 parameterized queries separate query structure from input data and mitigate SQL injection. This feature does not currently imply DataFusion prepared statements, query caching, or automatic performance gains. Do not run benchmarks assuming parameterization speeds up queries by itself.

## 6. Choosing Output Formats

The HTTP SQL API supports `json`, `jsonl`, `csv`, `pretty`, and `parquet` formats. The default is `json`.

| Format | Structure | Strengths | When to Use |
|---|---|---|---|
| `json` | Single JSON document containing rows | Ubiquitous, easy to integrate | Small/medium result sets, app APIs |
| `jsonl` | Each row is one JSON object per line | Sequential reading, streaming-friendly | Large result sets, row-by-row pipelines |
| `csv` | Header line plus CSV records | Compact, compatible with spreadsheets and ETL | Tabular exports |
| `pretty` | Aligned human-readable table | Easy to inspect in terminal | Exploration, manual checks |
| `parquet` | Columnar binary file | Efficient for analytics and file storage | Data lakes, Spark, DuckDB, Arrow/Parquet tooling |

### 6.1. JSON: Convenient for Applications

Illustrative JSON result:

```json
[
  {
    "time": "2026-12-07T08:00:00Z",
    "room": "Kitchen",
    "temp": 23.1
  },
  {
    "time": "2026-12-07T08:05:00Z",
    "room": "Kitchen",
    "temp": 23.4
  }
]
```

JSON works well when a client parses the whole response into an array/object. For large result sets, full-document parsing increases memory usage because the app typically holds many rows simultaneously. When sequential processing is needed, prefer JSONL.

### 6.2. JSONL: One JSON Object per Line

JSONL (*JSON Lines*) separates rows by newlines:

```json
{"time":"2026-12-07T08:00:00Z","room":"Kitchen","temp":23.1}
{"time":"2026-12-07T08:05:00Z","room":"Kitchen","temp":23.4}
{"time":"2026-12-07T08:10:00Z","room":"Living Room","temp":22.8}
```

Each line is a standalone JSON document. Clients can read one line, parse it into an object, process or forward it to another system, and free the object before reading the next line. InfluxData recommends JSONL for query responses because it streams results and scales well for large datasets.

JSONL has no enclosing array brackets around the entire output. Never feed a JSONL response into a JSON parser expecting a single JSON array; parse each line independently.

### 6.3. CSV: Convenient for Tabular Exchange

Example:

```csv
time,room,temp
2026-12-07T08:00:00Z,Kitchen,23.1
2026-12-07T08:05:00Z,Kitchen,23.4
2026-12-07T08:10:00Z,Living Room,22.8
```

CSV provides a header row to map columns. However, string values can contain commas, double quotes, or newlines; clients must use a standards-compliant CSV parser rather than splitting on commas. For Unicode data, verify UTF-8 encoding.

### 6.4. Pretty: Meant for Human Readers

`pretty` formats aligned columns readable in a terminal. It is handy for quick manual checks or demos. Do not use `pretty` for service-to-service exchange because applications would have to parse a display layout instead of a stable data format.

### 6.5. Parquet: Columnar Binary Data

Parquet suits transferring result sets to analytics systems or saving files for offline processing. It is a binary format, not text. HTTP clients should write the response to a file or pass bytes to a Parquet reader.

Example saving the response:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Accept: application/vnd.apache.parquet" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 hour'" \
  --data-urlencode "format=parquet" \
  --output cpu-last-hour.parquet
```

Do not print Parquet bytes to a terminal or open them in a text editor. Inspect the file using a Parquet reader such as DuckDB, PyArrow, or a compatible analytics engine.

## 7. The format Parameter and Accept Header

These two serve related roles and should not be confused:

- `format` is a query API parameter using short names like `jsonl` or `parquet`.
- `Accept` is an HTTP request header specifying the MIME type the client accepts.

JSONL example:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Accept: application/jsonl" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu LIMIT 20" \
  --data-urlencode "format=jsonl"
```

CSV example:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Accept: text/csv" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu LIMIT 20" \
  --data-urlencode "format=csv"
```

In integrations, keep `format` and `Accept` aligned. If a client expects JSONL while the server returns CSV, the parser will fail even though the SQL query succeeded. For Parquet, use the binary MIME type documented by the API and save the response to a file.

## 8. Streaming Large Results

### 8.1. Why Streaming Reduces Memory Pressure

Suppose a query returns several million CPU points. If an application downloads the entire JSON response and parses it into one array, memory must hold both the raw text and all parsed objects. With JSONL instead:

1. The client receives a slice of the response.
2. Splits complete JSON lines.
3. Parses one line into a record.
4. Writes the record to a file, queue, or accumulator.
5. Releases the record and continues reading.

Application memory stays near the size of a few buffers and the active batch rather than scaling linearly with the entire result set.

### 8.2. JSONL Streaming with curl

Use `--no-buffer` (alias `-N`) so curl does not buffer stdout output:

```bash
curl --no-buffer --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-urlencode "db=plant_ops" \
  --data-urlencode "q=SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 day'" \
  --data-urlencode "format=jsonl"
```

Each JSON object prints on its own line. This is a simple way to observe the server streaming data; in production, applications should parse and process records rather than just printing to a terminal.

HTTP transport can split bytes into arbitrary network chunks. One network chunk does not necessarily align with one JSON line or data row. Clients must handle lines split across multiple chunks or multiple lines arriving in a single chunk.

### 8.3. Reading JSONL Line by Line in Python

Example using the `requests` library:

```python
import json
import os
import requests

url = os.environ.get(
    "INFLUX_QUERY_URL",
    "http://localhost:8181/api/v3/query_sql",
)
token = os.environ["INFLUX_TOKEN"]

payload = {
    "db": "plant_ops",
    "q": """
        SELECT time, host, usage_idle
        FROM cpu
        WHERE time >= now() - INTERVAL '1 day'
        ORDER BY time DESC
    """,
    "format": "jsonl",
}

with requests.post(
    url,
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/jsonl",
    },
    json=payload,
    stream=True,
    timeout=(5, 120),
) as response:
    response.raise_for_status()
    response.encoding = "utf-8"

    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue

        row = json.loads(line)
        # Process one record then move on to the next.
        process_row(row)
```

`process_row` is an application-defined function, e.g., writing to a file, updating statistics, or pushing onto a queue. The example uses `stream=True` and `iter_lines()` to avoid loading the entire response before starting work.

In production:

- Configure connect/read timeouts matching query SLAs.
- Call `raise_for_status()` before parsing the body to catch HTTP errors.
- Handle JSON decode errors, timeouts, and dropped connections.
- Do not accumulate all records into a list when streaming.
- Close the response when finished or aborted; the context manager in the example handles this.

### 8.4. Streaming CSV

CSV requires a stateful parser because a field can contain escaped commas, quotes, or newlines. Never split lines manually on commas:

```python
# Unsafe: a CSV field may contain commas.
columns = line.split(",")
```

Instead, use the `csv` module:

```python
import csv
import os
import requests

url = os.environ.get(
    "INFLUX_QUERY_URL",
    "http://localhost:8181/api/v3/query_sql",
)
token = os.environ["INFLUX_TOKEN"]

payload = {
    "db": "plant_ops",
    "q": "SELECT time, host, usage_idle FROM cpu LIMIT 100000",
    "format": "csv",
}

with requests.post(
    url,
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "text/csv",
    },
    json=payload,
    stream=True,
    timeout=(5, 120),
) as response:
    response.raise_for_status()

    response.encoding = "utf-8"

    def csv_lines():
        for line in response.iter_lines(decode_unicode=True):
            if line is not None:
                yield line + "\n"

    reader = csv.DictReader(csv_lines())

    for row in reader:
        process_row(row)
```

`csv.DictReader` uses the header row to map column names to values. `newline=""` lets the csv module handle newlines per its rules. When streaming, avoid accessing `response.text` or `response.content`, as both load the entire body into memory.

### 8.5. Reading JSON Array vs. JSONL

When format is `json`, the body is typically a JSON array. Simple clients can parse the whole document and iterate over rows. This is convenient, though it generally requires parsing the entire payload before processing. For large result sets, choose JSONL and a line-by-line parser. Changing format does not alter SQL semantics; it changes how clients receive and decode results.

### 8.6. Parquet Is Not Read as a Text Stream

For Parquet, save response bytes to a file and open with a Parquet reader. Applications can persist the file to storage or process it with Arrow/DuckDB. Do not use a line reader or JSON parser on Parquet. For incremental processing, use Parquet tooling supporting row-group/batch reads and manage temporary file lifecycles.

## 9. Distinguishing Streaming from the Chunked InfluxQL API

InfluxDB 3 includes the v1-compatible `/query` endpoint for InfluxQL. This endpoint provides `chunked` and `chunk_size` parameters to split responses into record chunks; default `chunk_size` is 10,000 when chunking is enabled.

Do not carry those parameters over to the SQL `/api/v3/query_sql` endpoint:

| Endpoint | Language | How Large Output Is Handled |
|---|---|---|
| `/api/v3/query_sql` | SQL | Choose `format=jsonl` to stream JSON records; CSV/Parquet also available per consumer |
| `/api/v3/query_influxql` | InfluxQL v3 API | Use formats supported by the endpoint; consult endpoint docs |
| `/query` | InfluxQL v1-compatible | Supports `chunked=true` and `chunk_size` |

`chunked` is not a universal parameter to enable streaming on the SQL query API. For SQL 3.x, pick the right format, bound queries properly, and stream the response on the client.

## 10. Reading Responses and Handling Errors

### 10.1. Common HTTP Status Codes

| Status | Meaning at HTTP Level | What to Check |
|---|---|---|
| `200 OK` | Request accepted and returning results | Read body to completion, parse matching format, verify completeness |
| `400 Bad Request` | Invalid request or query | Check JSON, db, q, format, params, and SQL syntax |
| `401 Unauthorized` | Missing or invalid credentials | Check Authorization header and token |
| `403 Forbidden` | Token lacks permission for resource | Verify database read permissions |
| `404 Not Found` | Database or endpoint does not exist | Check database name, host, and path |
| `405 Method Not Allowed` | HTTP method not supported by endpoint | Use GET or POST per API spec |
| `422 Unprocessable Entity` | Well-formed request cannot be processed semantically | Inspect error body, parameter types, and query |

These status codes reflect the API documentation; exact error messages and behaviors may vary by version/edition. Never check only SQL syntax while ignoring HTTP status codes.

### 10.2. HTTP 200 Does Not Guarantee All Data Was Read

For streaming responses, applications should verify:

- Initial HTTP status.
- Actual Content-Type/format.
- That every record parses cleanly.
- That the stream reached EOF normally.
- That final row count or checkpoint matches expectations.

Some InfluxDB 3 versions note cases where a query exceeds a memory limit after streaming has already begun; the client may receive partial results before the stream terminates prematurely. Therefore, never treat the first few JSONL lines as proof of complete output. For large queries, monitor server errors, query telemetry/logs, and narrow time ranges or columns if needed.

### 10.3. Retries Must Be Deliberate

Read queries can generally be retried on transient connection failures, though infinite retry loops must be avoided. Use backoff, cap retry attempts, and log query/database/format (never tokens). If a stream drops partway through, decide whether to resume or re-run by time window/checkpoint; never blindly append a new response onto partial old output because rows could be duplicated.

## 11. Selecting Format by Consumer

| Consumer | Suggested Format | Reason |
|---|---|---|
| Dashboard/API backend returning few rows | JSON | Easy to parse into objects |
| Pipeline reading millions of rows | JSONL | Processes records line by line |
| Spreadsheets or ETL tools | CSV | Widely supported, easy exchange |
| Operator quick inspection | Pretty | Easy to read visually |
| Data lake / columnar analytics | Parquet | Columnar binary suited to analytics engines |
| Python/Arrow analytics | Parquet or Flight Arrow | Reduces conversion if downstream supports it |

No single format is best for every case. Choose based on result size, parser, streaming needs, type preservation, and downstream target.

## 12. CLI and Flight: Other Ways to Receive Results

### 12.1. The influxdb3 CLI

The `influxdb3 query` CLI supports format options similar to the HTTP API:

```bash
influxdb3 query \
  --database plant_ops \
  --format jsonl \
  "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 hour'"
```

Common formats are `pretty`, `json`, `jsonl`, `csv`, and `parquet`. When exporting Parquet via CLI, specify the output path:

```bash
influxdb3 query \
  --database plant_ops \
  --format parquet \
  --output cpu-last-hour.parquet \
  "SELECT time, host, usage_idle FROM cpu WHERE time >= now() - INTERVAL '1 hour'"
```

The CLI fits operators and scripts running in environments with configured tokens/hosts. For web apps or services, the HTTP API is usually easier to integrate.

### 12.2. Flight RPC Returning Arrow

InfluxDB 3 also supports querying via Flight/gRPC. Flight clients receive Arrow record batches, ideal for analytical apps built on Arrow-native APIs. This is a different transport protocol from HTTP JSON/CSV/Parquet; clients require product-specific Flight endpoints, gRPC, and credentials.

When using a native Flight RPC client supporting parameterized queries, parameters are passed in the Flight ticket. Not all Flight clients support this. InfluxDB does not currently support parameterized queries or DataFusion prepared statements over Flight SQL/Flight SQL clients. When parameterized SQL is needed, check the specific client and protocol; HTTP `/api/v3/query_sql` is the documented option covered in this lesson.

## 13. Security and Operations

- Use tokens scoped to read permission on the required database; never give dashboards admin tokens.
- Send tokens via `Authorization: Bearer`, never in URLs, query strings, or SQL.
- Use HTTPS on untrusted networks and verify certificates.
- Use parameterized queries for user-supplied values in WHERE.
- For dynamic tables/columns, validate identifiers against an allowlist before picking a query template.
- Never log tokens, Authorization headers, or sensitive payloads.
- Set time ranges and result limits appropriate to needs; streaming reduces client memory but does not automatically make queries scan less data.
- Configure timeouts, concurrency limits, and retry policies aligned with SLAs.
- Read to EOF and verify complete responses; truncated streams must not be treated as complete exports.
- Store Parquet files in access-controlled locations and clean up temporary data per retention policy.

## 14. Hands-On Exercise: Parameterized Query and Reading JSONL

### 14.1. Setup

Assume database `plant_ops` contains table `environment` with columns `time`, `site`, `device_id`, and `temp_c`. Store your token in environment variable `INFLUX_TOKEN`. Substitute endpoint, database, and table names for your actual lab.

### 14.2. Send a Parameterized Query

```bash
curl --no-buffer --request POST \
  "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/jsonl" \
  --data '{
    "db": "plant_ops",
    "q": "SELECT time, site, device_id, temp_c FROM environment WHERE time >= $start_time AND site = $site AND temp_c >= $threshold ORDER BY time DESC",
    "params": {
      "start_time": "2026-12-07T00:00:00Z",
      "site": "hn_plant",
      "threshold": 28.0
    },
    "format": "jsonl"
  }'
```

Expected: response consists of line-delimited JSON objects, each representing one row with time, site, device_id, and temp_c. Actual data depends on points in the database.

### 14.3. Process Each Record

Use Python `requests` with `stream=True` and `iter_lines()` as shown in Section 8.3. Inside your handler:

- Validate `site` and `device_id` values.
- Write each record to a file or queue.
- Count rows and track the last checkpoint.
- Release the record after processing.
- Raise an error if the response drops prematurely or a JSON line is malformed.

Do not accumulate all records into a list if the goal is processing large datasets.

### 14.4. Experiment with Formats

Run the same SQL across formats:

1. `json` to parse as a JSON array.
2. `jsonl` to process line by line.
3. `csv` to open in spreadsheets or ETL.
4. `pretty` for quick visual inspection.
5. `parquet` to save a file and read with DuckDB/PyArrow.

Compare response size, time to first record, total duration, peak client memory, and consumer ergonomics. Do not fabricate metrics; results depend on the query, data, version, and network.

## 15. Exercises and Solutions

### Exercise 1 — Choosing GET or POST

A short SQL query only needs a database and simple SELECT. You want to test it quickly with curl.

**Answer:** GET with `--data-urlencode` is suitable. If the query is long or includes `params`, POST JSON is easier to read and less error-prone to encode.

### Exercise 2 — Preventing SQL Injection

A user enters a site name to filter. The application currently concatenates the input directly into the SQL string.

**Answer:** use placeholder `$site` in WHERE and pass `params: {"site":"..."}`. Never concatenate input directly into SQL. If users can select table/column names, validate against an allowlist because parameters do not replace identifiers.

### Exercise 3 — Picking Format for Large Result Sets

A pipeline must continuously process hundreds of thousands of rows and forward each row to another system.

**Answer:** prefer JSONL to parse line by line and release records after processing. If downstream supports Parquet/Arrow and needs columnar analytics, consider Parquet or Flight.

### Exercise 4 — Why Does the JSONL Parser Fail?

An app receives a JSONL response but passes the whole body to a parser once as if it were a JSON array.

**Answer:** JSONL is multiple independent JSON documents, one per line. Use a line reader and parse each line individually; do not expect square brackets wrapping the response.

### Exercise 5 — Why Does chunked=true Have No Effect on the SQL API?

An app sends `chunked=true` to `/api/v3/query_sql` expecting the server to split responses by `chunk_size`.

**Answer:** `chunked`/`chunk_size` belong to the v1-compatible InfluxQL `/query` endpoint. For the v3 SQL API, specify `format=jsonl` and read the response as a stream.

### Exercise 6 — Parameterizing a Table Name

An app tries `SELECT * FROM $table` and receives an error.

**Answer:** parameters are supported only in WHERE predicates, not for replacing table names, column names, or SQL structure. Pick tables from an allowlist and use vetted query templates.

### Exercise 7 — Stream Terminates Early

An app receives HTTP 200 and several thousand JSONL lines before the connection closes prior to finishing the export.

**Answer:** do not treat a partial response as successful. Check server errors/query telemetry and memory limits; verify stream completion, then re-run using smaller time windows/checkpoints. Never blindly append a new response onto partial old data.

### Self-Check Questions

1. **What is InfluxDB 3 Core's SQL HTTP endpoint?** `/api/v3/query_sql`.
2. **How do GET and POST differ?** GET sends parameters in the URL query string; POST sends a JSON body.
3. **Are db and q required?** Yes, for the SQL query API.
4. **What is the default format?** JSON.
5. **How does JSONL differ from a JSON array?** Each row is a JSON object on its own line, with no enclosing array.
6. **Which format is recommended for row-by-row streaming?** JSONL.
7. **What parser does CSV require?** A standard CSV parser, not comma-splitting.
8. **Is Parquet text?** No, it is a binary columnar format.
9. **How are parameter placeholders written?** Using `$parameter_name` in WHERE expressions.
10. **Which parameter types are supported?** Null, boolean, uint64, int64, float64, and string.
11. **Can a table name be parameterized?** No.
12. **Do parameterized queries imply prepared statements or query caching?** No.
13. **Can params be used across every Flight client?** No; verify client support. Flight SQL does not currently support parameterized queries per documentation.
14. **Which endpoint do chunked/chunk_size apply to?** InfluxQL v1-compatible `/query`, not SQL `/api/v3/query_sql`.
15. **Why doesn't an HTTP chunk correspond to one record?** Transport splits bytes by buffers/network packets; clients must parse formats properly and buffer incomplete records.
16. **Does HTTP 200 guarantee the entire stream was read?** No; clients must still verify body completeness and handle stream errors.

## 16. Official Reference Documentation

- [InfluxDB 3 Core — Use the InfluxDB v3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/).
- [InfluxDB 3 Core — Query data API reference](https://docs.influxdata.com/influxdb3/core/api/query-data/).
- [InfluxDB 3 Core — Use parameterized queries with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/).
- [InfluxDB 3 Core — Headers and parameters](https://docs.influxdata.com/influxdb3/core/api/headers-and-parameters/).
- [InfluxDB 3 Core — Execute queries](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/).
- [InfluxDB 3 Core — Query with the influxdb3 CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/query/).
- [InfluxDB 3 Core — Use the v1 HTTP query API and InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).

**Remember:** with SQL on InfluxDB 3 Core, `/api/v3/query_sql` accepts `db` and `q` via GET query string or POST JSON; `params` passes values safely to WHERE predicates. Choose `jsonl` for streaming row-by-row processing, CSV for tabular exchange, Parquet for columnar analytics, and JSON for typical small responses. Parse responses using a parser matching the format, verify stream completion, and never confuse `chunked` from the v1-compatible InfluxQL API with the SQL query API.
