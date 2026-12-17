# InfluxDB 2.x /api/v2/write and /api/v2/query APIs

> **Chapter:** HTTP API  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Target Version:** InfluxDB OSS **2.x**, HTTP API v2. This lesson focuses on the request/response contract of two data endpoints: writing line protocol via `POST /api/v2/write` and querying with Flux via `POST /api/v2/query`.

## 1. Two Endpoints, Two Data Directions

A factory monitoring application needs to send sensor temperature readings to InfluxDB, and a dashboard then queries the latest points by site and device. HTTP API v2 provides two separate data endpoints:

- `/api/v2/write` accepts **line protocol** and writes into a bucket.
- `/api/v2/query` accepts a **Flux query** and returns results as **annotated CSV**.

Both use HTTP POST, but their bodies and headers differ. Confusing `Content-Type`, bucket/org, or body format is a common cause of rejected requests.

```mermaid
flowchart TD
    A["Application / Telegraf"] --> W["POST /api/v2/write"]
    W --> WH["Authorization: Token + org + bucket"]
    WH --> LP["Body: line protocol"]
    LP --> B["InfluxDB OSS 2.x bucket"]
    B --> F["Flux query"]
    F --> Q["POST /api/v2/query"]
    Q --> QH["Authorization: Token + org"]
    QH --> CSV["Response: annotated CSV"]
    CSV --> D["Dashboard / analytics application"]
```

| Component | Write API | Query API |
|---|---|---|
| Endpoint | `POST /api/v2/write` | `POST /api/v2/query` |
| Purpose | Write time series | Read and analyze time series |
| Body | Text line protocol | Flux text or JSON envelope containing Flux |
| Content-Type | `text/plain; charset=utf-8` | `application/vnd.flux` or `application/json` |
| Accept | `application/json` for errors | `application/csv` |
| Selected resource | Org and bucket | Org; bucket is selected in Flux `from()` |
| Required token | Bucket write permission | Bucket read permission |
| Typical success on OSS 2.x | `204 No Content` | `200 OK` with CSV |

This lesson uses the default lab URL `http://127.0.0.1:8086`. In production, replace it with the real HTTPS URL, hostname, port, or base path provided by your reverse proxy. Never place tokens in the query string; the v2 API uses the `Authorization` header.

## 2. Preparing URL, Org, Bucket, and Token

Before sending requests, you need:

- A configured and running InfluxDB OSS 2.x instance.
- A created organization, e.g., `factory-ops`.
- A created bucket, e.g., `telemetry_raw`.
- A **write** token with permission to write to that bucket.
- A **read** token with permission to read from that bucket.

Issue separate tokens for each direction. Ingestion applications do not need query permissions; dashboards do not need write permissions. In OSS 2.x, API permissions are typically `write-bucket BUCKET_ID` or `write-buckets` for writes, and `read-bucket BUCKET_ID` or `read-buckets` for reads. Bucket name and bucket ID are different values; bucket-scoped permissions usually reference the **ID**.

### 2.1. Declaring Environment Variables for Bash

Example:

```bash
export INFLUX_URL='http://127.0.0.1:8086'
export INFLUX_ORG='factory-ops'
export INFLUX_BUCKET='telemetry_raw'

# Load tokens from a secret manager or secure environment mechanism.
# Do not commit tokens to source code and do not echo their values to the terminal.
test -n "$INFLUX_WRITE_TOKEN"
test -n "$INFLUX_READ_TOKEN"
```

`INFLUX_WRITE_TOKEN` and `INFLUX_READ_TOKEN` must be pre-loaded from a secret manager, CI secret, or protected environment. Do not put real tokens into Markdown examples, and do not share tokens in logs or issues. In systems using HTTPS, verify the CA/certificate; do not disable TLS verification to work around certificate errors.

### 2.2. Where Do Org and Bucket Go in the URL?

For **InfluxDB OSS 2.x**, `org` or `orgID` is a required parameter for both endpoints. Either the org name or ID can be used; if both are passed, they must match a valid org.

- Write: requires `org`/`orgID` and `bucket`. Bucket can be a name or ID.
- Query: requires `org`/`orgID`; Flux selects the bucket inside `from(bucket: "...")`. You do not need to repeat `bucket` in the URL for queries to work.

The example names `factory-ops` and `telemetry_raw` contain no spaces, so they can be placed directly in the URL. For names containing special characters, URL-encode query parameter values or use the corresponding IDs. Never arbitrarily concatenate URL strings from untrusted data.

**Cloud difference:** InfluxDB Cloud TSM typically infers the org from the API token and does not require `org`/`orgID` parameters the way OSS 2.x does. This lesson targets **OSS 2.x**, so always pass `org` or `orgID` to avoid missing-parameter errors.

## 3. Writing Data with POST /api/v2/write

### 3.1. Request Contract

The Write API accepts line protocol in the HTTP request body. Key components:

| Component | Value | Rule |
|---|---|---|
| Method/path | `POST /api/v2/write` | Do not use GET |
| `Authorization` | `Token <API_TOKEN>` | Token needs bucket write permission |
| `Content-Type` | `text/plain; charset=utf-8` | Body is line protocol |
| `Accept` | `application/json` | Format of error body |
| `org` or `orgID` | Org name or ID | OSS 2.x requires one of the two |
| `bucket` | Bucket name or ID | Target bucket for the entire batch |
| `precision` | `ns`, `us`, `ms`, or `s` | Unix timestamp unit in body; defaults to `ns` |
| Body | One or more lines of line protocol | Each point on its own line |

One request writes **the entire batch into the same bucket**. You cannot specify a different bucket per line protocol row within the same request. If you need to write to another bucket, send a separate request with the corresponding `bucket` parameter.

### 3.2. Example Writing a Batch

Create `batch.lp`:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2
environment,site=dn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3
```

These lines have no timestamps, so InfluxDB uses the server's receive time. This works for quick tests; backfilled sensor data or data requiring event-time preservation must include original timestamps and the right precision.

Send the file:

```bash
test -n "$INFLUX_WRITE_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_WRITE_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary @batch.lp
```

`--data-binary` preserves the file contents verbatim, including newlines between points. For large payloads, a file or byte buffer provides clearer control over encoding and request contents than concatenating line protocol strings in the shell.

When sending explicit timestamps, `precision` must match the timestamp unit. Example:

```bash
# Unix timestamp in seconds, so precision=s.
curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=s" \
  --header "Authorization: Token $INFLUX_WRITE_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1760000000'
```

If the timestamp is in nanoseconds while the request declares `precision=s`, the data may be interpreted at a wildly incorrect time. If the `precision` parameter is omitted, the v2 API default is nanoseconds. Declare it explicitly when producers might emit different units.

### 3.3. Success Response

With InfluxDB OSS 2.x, writes are processed **synchronously**. If all points in the batch are written successfully, the server returns:

```http
HTTP/1.1 204 No Content
```

`204` has no response body. Therefore, do not expect a confirmation JSON body on success; check the HTTP status code. When testing with `curl`, `--include` displays the status line and headers.

For InfluxDB Cloud, a 2xx response may only confirm the data was validated and queued; the data might not be immediately queryable due to asynchronous processing. Do not assume Cloud's eventual consistency behavior applies to OSS 2.x.

### 3.4. The Write API Does Not Accept JSON Data

A common mistake is sending JSON such as:

```json
{
  "measurement": "environment",
  "temperature_c": 28.5
}
```

This is **not a line protocol body** for `/api/v2/write`. This endpoint requires text line protocol and does not automatically convert JSON objects into measurements/tags/fields. If an application holds JSON, serialize it to line protocol or use a client library that builds `Point` objects before calling the API.

### 3.5. Gzip Is an Optional HTTP Body Encoding

The Write API allows sending compressed bodies with `Content-Encoding: gzip`; in that case, the body must actually be a gzip byte stream. `Content-Type` still describes the line protocol after decompression. If you only add the gzip header while sending plain text, the server cannot decompress it properly. Batch/gzip strategies and performance tuning are covered in a dedicated write-path optimization lesson; here you only need to master the HTTP contract.

## 4. Precision: Avoiding Writing at the Wrong Timestamp

The `precision` parameter only affects **numeric Unix timestamps** in line protocol; it does not alter field units like `temperature_c` or `bytes_received`.

| Value | Timestamp Unit | Example One Second After Unix Epoch |
|---|---|---:|
| `s` | Seconds | `1` |
| `ms` | Milliseconds | `1000` |
| `us` | Microseconds | `1000000` |
| `ns` | Nanoseconds | `1000000000` |

Example of a numeric timestamp `1760000000`:

- With `precision=s`: 1760000000 seconds since Unix epoch.
- With `precision=ms`: 1760000000 milliseconds.
- With `precision=ns`: 1760000000 nanoseconds.

These three cases represent completely different points in time. Precision errors usually do not fail the HTTP request; data may still be written, only appearing far away in time so queries over the current window fail to find it.

**Checklist before sending:**

1. Does the producer generate timestamps in seconds, milliseconds, microseconds, or nanoseconds?
2. Does the `precision` query parameter match that unit?
3. Was the timestamp converted to a float or truncated during serialization?
4. If omitting timestamps, the server uses receive time; is that acceptable for the business logic?
5. Does the post-write query use a time range that covers the actual timestamp?

## 5. Querying with POST /api/v2/query

### 5.1. Request Contract

The v2 Query API accepts a **Flux query** and returns results as annotated CSV. For InfluxDB OSS 2.x:

| Component | Value |
|---|---|
| Method/path | `POST /api/v2/query` |
| `Authorization` | `Token <API_TOKEN>` |
| `org` or `orgID` | Organization name or ID |
| `Content-Type` (raw Flux) | `application/vnd.flux` |
| `Accept` | `application/csv` |
| Request body | Flux query text |
| Response | Annotated CSV |

Unlike the write endpoint, the query URL does not require a `bucket` parameter; Flux selects the bucket in `from(bucket: "telemetry_raw")`. The token must have read permission for the bucket accessed by the query.

### 5.2. Sending Raw Flux Text

Create `query.flux`:

```flux
from(bucket: "telemetry_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant"
  )
  |> last()
```

Send the query:

```bash
test -n "$INFLUX_READ_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/query?org=$INFLUX_ORG" \
  --header "Authorization: Token $INFLUX_READ_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary @query.flux
```

Here:

- `range(start: -15m)` selects the last 15 minutes according to server time.
- `_measurement` filters the `environment` measurement.
- `_field` selects the numeric field `temperature_c`.
- `site` is a tag used to filter by site.
- `last()` takes the last record in each Flux table per group key.

If you just wrote data with an old timestamp, `range(start: -15m)` may return no results. Use a time range covering the written timestamps or generate fresh lab data without timestamps so the server assigns the current time.

### 5.3. JSON Body Instead of Raw Flux

The API also accepts `Content-Type: application/json` with a body describing the query. This is useful when passing a `dialect` to customize CSV output:

Create `query.json`:

```json
{
  "query": "from(bucket: \"telemetry_raw\") |> range(start: -15m) |> filter(fn: (r) => r._measurement == \"environment\" and r._field == \"temperature_c\") |> last()",
  "type": "flux",
  "dialect": {
    "annotations": ["datatype", "group", "default"],
    "header": true,
    "delimiter": ",",
    "dateTimeFormat": "RFC3339"
  }
}
```

Send the JSON body:

```bash
curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/query?org=$INFLUX_ORG" \
  --header "Authorization: Token $INFLUX_READ_TOKEN" \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/csv' \
  --data-binary @query.json
```

In the JSON envelope:

- `query` is the Flux script.
- `type` must be `flux`.
- `dialect` customizes tabular output formatting.
- `annotations` can include `datatype`, `group`, and `default`.
- `header` controls the header line; defaults to true.
- `dateTimeFormat` defaults to RFC3339; RFC3339Nano can be used when nanosecond timestamp display is needed.

Choose only **one body type per request**: raw Flux with `application/vnd.flux` or JSON envelope with `application/json`. Do not send a JSON body while declaring `Content-Type` as Flux.

## 6. Reading Annotated CSV Results

### 6.1. Why Do Results Have Lines Starting with #?

`/api/v2/query` returns **annotated CSV** by default. Alongside the header line and records, the response may contain annotations describing column data types, group keys, and default values:

```csv
#datatype,string,long,dateTime:RFC3339,double,string,string,string
#group,false,false,true,false,true,true,true
#default,_result,,,,,,
,result,table,_time,_value,_field,_measurement,site
,,0,2026-12-07T09:00:00Z,28.5,temperature_c,environment,hn_plant
,,0,2026-12-07T09:00:10Z,28.7,temperature_c,environment,hn_plant
```

This is an illustrative structural example; the timestamps and measurements are not data captured from your machine.

| Line | Meaning |
|---|---|
| `#datatype` | Data type of each column: string, long, dateTime, double… |
| `#group` | Which columns belong to the Flux table's group key |
| `#default` | Default value when a data cell is empty |
| Header | Column names such as `_time`, `_value`, `_field`, `_measurement`, tag keys |
| Record | One query result row |
| `result`/`table` columns | Distinguishes results and Flux tables within the response |

A single response can contain **multiple Flux tables**. When schema or group key changes, the response may repeat annotations and headers for the next table, separated by blank lines. Therefore, avoid naive logic like "skip the first three lines and read the rest" across all queries.

### 6.2. Parsing CSV with a CSV Library

Do not split lines manually on commas because string fields can contain commas or CSV-escaped double quotes. Use a standard CSV parser and handle annotation rows per the contract:

1. Identify annotation rows starting with `#`.
2. Read `#datatype` to learn column types.
3. Read `#group` if the application needs to preserve group keys.
4. Read the header row to map column names.
5. Read record rows; handle empty rows and repeated headers/annotations if there are multiple tables.
6. Check for an `error` column in case the query failed mid-stream.

If an application only wants a flat table, dialect can be configured to omit annotations; in return, the client loses type and group key metadata. Do not assume all values are strings or convert all numbers to floats if integer precision must be preserved.

### 6.3. A Response Can Be HTTP 200 Yet Fail After Streaming Starts

If a query fails **before** the server returns any data, the HTTP status reflects the error (e.g., 400). If the server has already started streaming results and encounters an error afterward, the error may be encoded as an error table inside the annotated CSV while the HTTP status remains 200. Therefore, clients handling long queries must read the entire response body and check error structures rather than relying solely on the status code.

## 7. Distinguishing /api/v2/query from InfluxQL and SQL

An API path name does not mean every query language is accepted.

| Query Language | Suitable Endpoint in InfluxDB OSS 2.x | Notes |
|---|---|---|
| **Flux** | `POST /api/v2/query` | Native v2 endpoint, raw Flux or JSON envelope body |
| **InfluxQL** | `GET/POST /query` (v1-compatible API) | Requires DBRP mapping from database/retention policy to bucket |
| **SQL** | Not a query language of `/api/v2/query` in OSS 2.x | SQL is an option in InfluxDB 3 per corresponding API/product |

For example, `SELECT * FROM ...` is InfluxQL and cannot be placed directly into the `/api/v2/query` body expecting the Flux parser to understand it. For InfluxQL on OSS 2.x, use v1-compatible `/query` with proper DBRP mappings. If studying the v2 API in this lesson, use Flux.

**Do not confuse with InfluxDB 3 Core:** 3 Core provides v3 APIs and supports SQL/InfluxQL depending on the product; do not infer that OSS 2.x's `/api/v2/query` Flux endpoint is the primary query API of 3 Core.

## 8. Analyzing Status Codes and Error Handling

### 8.1. Write API

| HTTP Status | Meaning on OSS 2.x | Action |
|---|---|---|
| `204 No Content` | All points in the batch written successfully | Record success |
| `400 Bad Request` | Line protocol syntax error; entire batch rejected | Read body, identify invalid line, fix payload |
| `401 Unauthorized` | Missing/invalid token or token lacks write permission | Check `Authorization` header and bucket write permissions |
| `404 Not Found` | Org or bucket not found | Check names/IDs, bucket's owning org, and URL |
| `413 Request Entity Too Large` | Request body exceeds processing limit | Reduce payload or check server/proxy limits |
| `422 Unprocessable Entity` | Syntactically valid data but part or all points rejected due to semantic/schema/retention errors | Read body, rejected point count, and cause |
| `500 Internal Server Error` | Server-side failure | Check server logs, storage, and service state |
| `503 Service Unavailable` | Server temporarily not accepting writes | Honor `Retry-After` if present, retry with backoff |

Distinguishing `400` and `422` is critical:

- **400:** malformed line protocol data; OSS 2.x documentation states the entire request is rejected.
- **422:** the request was parsed, but points were rejected due to semantic errors such as schema conflicts or retention; there may be both written points and rejected points within the same batch.

When encountering 422, do not blindly retry the whole batch. Read `message`, rejected/accepted counts, and error details; if only some lines were rejected, resending everything may duplicate already-succeeded points. Check the `rejected_points` measurement in the `_monitoring` bucket if the instance's monitoring mechanism is active and applicable to your version.

### 8.2. Query API

| HTTP Status | Common Cause | Action |
|---|---|---|
| `200 OK` | Query ran and produced CSV response | Parse the entire body, including any error table if stream errored |
| `400 Bad Request` | Invalid Flux syntax/JSON envelope/parameters or invalid org | Check Flux, Content-Type, `org`/`orgID`, and body |
| `401 Unauthorized` | Missing/invalid token or lacks read permission | Use a token with `read-bucket` permission |
| `404 Not Found` | Org or referenced resource does not exist | Check `org` and bucket in `from()` |
| `500 Internal Server Error` | Internal error while processing query | Check server logs and narrow query scope to isolate |

If a query returns 200 but CSV contains no records, it is not necessarily an HTTP error. The bucket may be empty, the time range may not match, filters may reference the wrong measurement/field/tag, or retention may have expired the data. Check Flux step by step: `from()`, `range()`, then add filters/aggregations.

### 8.3. Inspecting Requests at the HTTP Level

When debugging, collect non-sensitive information:

- Endpoint method and path.
- HTTP status code and response content type.
- Redacted or non-sensitive org/bucket name or ID.
- Request timestamp, line count, and payload size.
- Error code/message and line number if provided by the server.

Do not log API tokens, passwords, or bodies containing personal data. If sharing traces, redact the `Authorization` header and sensitive data.

## 9. Token Permissions: Write Ability Does Not Imply Query Ability

API tokens are bound to specific permission sets. A write-only token can successfully post to `/api/v2/write` yet be rejected when calling `/api/v2/query`. Conversely, a read-only token can query but cannot write.

| Actor | Minimum Required Permission |
|---|---|
| Sensor gateway / Telegraf output | Write to target bucket |
| Dashboard / read API | Read queried buckets |
| App reading and writing same bucket | Read + write that bucket |
| Pipeline reading raw, writing aggregate | Read raw + write aggregate bucket |
| Admin operator | Only when tasks require instance-wide privileges |

Verify tokens in both directions:

1. Use the write-only token to send a write request; expect 204 if body is valid.
2. Use the read-only token to query the bucket; expect 200.
3. Try querying with the write-only token; expect rejection due to missing read permission.
4. Try writing with the read-only token; expect rejection due to missing write permission.

Run negative tests in a lab environment. Do not replace an application token with an operator token merely to make a request "stop failing"; grant the proper permissions instead.

## 10. Complete Integration Example

Suppose bucket `telemetry_raw` holds measurement `environment`. An application needs to write two sensors and read the latest temperature for the Hanoi plant.

### 10.1. Create the Line Protocol File

```bash
cat > environment.lp <<'EOF'
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2
EOF
```

### 10.2. Write Data

```bash
test -n "$INFLUX_WRITE_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_WRITE_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary @environment.lp
```

Verify the status is 204. If 400/422, read the response body and fix the payload before querying.

### 10.3. Create the Flux Query

```bash
cat > latest-temperature.flux <<'EOF'
from(bucket: "telemetry_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant"
  )
  |> group(columns: ["device_id"])
  |> last()
EOF
```

### 10.4. Query and Receive CSV

```bash
test -n "$INFLUX_READ_TOKEN"

curl --include --silent --show-error \
  --request POST \
  "$INFLUX_URL/api/v2/query?org=$INFLUX_ORG" \
  --header "Authorization: Token $INFLUX_READ_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary @latest-temperature.flux
```

The output may consist of multiple tables, each corresponding to a group key or device group. If you want a single table, design `group()`/Flux query accordingly; do not assume every query returns only one table.

### 10.5. Comparing Both Requests

| Check | Write | Query |
|---|---|---|
| URL | `/api/v2/write?org=...&bucket=...&precision=ns` | `/api/v2/query?org=...` |
| Token | `INFLUX_WRITE_TOKEN` | `INFLUX_READ_TOKEN` |
| Content-Type | `text/plain; charset=utf-8` | `application/vnd.flux` |
| Accept | `application/json` | `application/csv` |
| Body file | `environment.lp` | `latest-temperature.flux` |
| Result | `204` | `200` + annotated CSV |

## 11. Automation and Application Integration

### 11.1. When to Call the API Directly?

Calling the HTTP API directly fits when:

- The application already produces line protocol or Flux and needs simple integration.
- You need to test requests independently of client libraries for diagnostics.
- You want explicit control over headers, org, bucket, precision, and response formatting.
- Using an intermediary service to aggregate or query on demand.

For long-lived applications, official client libraries generally simplify connection management, serialization, batching, and error handling. Even when using a library, understanding the HTTP endpoints helps diagnose real requests.

### 11.2. Does the Telegraf Output Plugin Use the Same API?

Telegraf's `outputs.influxdb_v2` sends metrics to InfluxDB 2.x using the v2 API mechanism. Instead of crafting curl per flush, Telegraf manages input plugins, serializers, and outputs. Endpoint/org/bucket/token configuration must match the server:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_WRITE_TOKEN"
  organization = "factory-ops"
  bucket = "telemetry_raw"
```

Telegraf running as a service might not inherit environment variables exported in an interactive terminal; secrets must be declared through the service's environment configuration. To verify output, run the actual agent or `--once` and inspect logs; `--test` only verifies inputs/processors/aggregators and does not prove write requests reached the server.

### 11.3. Distinguishing API and CLI

| Method | Example | When Used |
|---|---|---|
| HTTP API write | `POST /api/v2/write` | Application integration, scripts, agents |
| HTTP API query | `POST /api/v2/query` | Applications needing Flux results as CSV |
| CLI write | `influx write` | Labs, manual administration, scripts with CLI installed |
| CLI query | `influx query` | Interactive analysis or CLI-based automation |

The CLI is a client that calls the API and helps operators manage configs/tokens. It does not change endpoint semantics; API-layer HTTP errors can still occur when running through the CLI.

## 12. Request Security and Reliability

- **Use HTTPS** over untrusted networks; never send plaintext tokens over public HTTP.
- **Use least-privilege tokens**: write-only for ingest, read-only for query; scoped by bucket.
- **Do not place tokens in URLs** because URLs often appear in proxy/access logs and shell history.
- **Do not log `Authorization` headers** or sensitive payloads. If logging errors, redact tokens and identifying data.
- **Restrict network access** to the API port; allow only necessary services to connect.
- **Check timestamp precision** and producer clocks; data written with wrong timestamps can still return 204.
- **Handle 422** per rejected point; do not blindly retry the whole batch.
- **Treat timeouts** as uncertain outcomes: a client missing a response does not prove the server did not write.
- **Read the full query response** and parse annotated CSV; HTTP 200 does not rule out an error table if streaming failed after returning partial results.

These principles apply to applications, Telegraf, and scripts calling the API. Avoid issuing operator tokens to collectors or dashboards.

## 13. Solved Practice Exercises

### Exercise 1 — Request Written with Wrong Content-Type

You send line protocol to `/api/v2/write` but use:

```http
Content-Type: application/json
```

The server returns a parse error.

**Solution:** Change to `Content-Type: text/plain; charset=utf-8`. The write API body is text line protocol; JSON objects are not automatically converted into points.

### Exercise 2 — Timestamp Off by Years

The payload contains Unix timestamps in **seconds**, yet the URL specifies `precision=ns`. The server returns 204, but a `range(start: -1h)` query finds no data.

**Solution:** Use `precision=s` or convert timestamps properly to nanoseconds. HTTP 204 only confirms the server wrote successfully using the specified timestamp interpretation; it does not confirm the producer chose the right time unit.

### Exercise 3 — Query API Returns 401

The write token works for `/api/v2/write`, but queries get 401.

**Solution:** The token may only have write permission. Use a token with `read-bucket` for the corresponding bucket. Do not give an operator token to the dashboard to bypass permission issues.

### Exercise 4 — Query API Returns 400

You send `SELECT * FROM environment` in the `/api/v2/query` body.

**Solution:** InfluxDB OSS 2.x's `/api/v2/query` endpoint uses Flux. Write a Flux query, e.g., `from(bucket: "telemetry_raw") |> range(start: -1h)`. If InfluxQL is strictly required, use v1-compatible `/query` with a matching DBRP mapping.

### Exercise 5 — Write Batch Returns 422

Some points have a field type conflict while other points are valid.

**Solution:** Read the error body to determine the rejected point count and cause. In OSS 2.x, 422 can be a partial write: valid points were written and are queryable. Fix the failing lines and resend only what is needed, avoiding duplicate writes of the entire batch.

### Self-Check Questions

1. **Which method does `/api/v2/write` use?** POST.
2. **Is the write API body JSON?** No, it is text line protocol.
3. **Where is the bucket chosen in a write request?** Query parameter `bucket`, by name or ID.
4. **What is the default `precision`?** Nanoseconds (`ns`).
5. **Does HTTP 204 have a JSON response?** No, No Content.
6. **Which language does `/api/v2/query` use?** Flux.
7. **Where is the bucket selected for a query?** Inside Flux `from(bucket: "...")`.
8. **What format does the Query API return by default?** Annotated CSV with headers and annotations.
9. **Can a write-only token query?** No, unless it has read permission.
10. **How do `400` and `422` differ in the write API?** `400` is a line protocol syntax error and the entire batch is rejected; `422` is a semantic error where only part of the points may be rejected.
11. **Can InfluxQL be used in `/api/v2/query`?** No; use the v1-compatible `/query` endpoint.
12. **Does InfluxDB OSS 2.x process writes synchronously or asynchronously?** Synchronously; 204 indicates the whole batch was written. Cloud may queue writes and exhibit eventual consistency.

## 14. Official InfluxData API Documentation

- [InfluxDB OSS 2.x — HTTP API overview](https://docs.influxdata.com/influxdb/v2/api/).
- [InfluxDB OSS 2.x — POST /api/v2/write](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Write data with the API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
- [InfluxDB OSS 2.x — POST /api/v2/query](https://docs.influxdata.com/influxdb/v2/api/query/).
- [InfluxDB OSS 2.x — Query with the InfluxDB API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
- [InfluxDB OSS 2.x — Annotated CSV reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/).
- [InfluxDB OSS 2.x — Troubleshoot write failures and rejected points](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB OSS 2.x — Common API parameters: org, bucket, precision](https://docs.influxdata.com/influxdb/v2/api/common-parameters/).

**Key Takeaway:** `POST /api/v2/write` takes **line protocol**, needs the right `org`, `bucket`, `precision`, and a token with write permission; `POST /api/v2/query` takes **Flux**, needs `org` and a token with read permission, and returns **annotated CSV**. Read status codes alongside response bodies, distinguish 400 syntax errors from 422 semantic rejections, and always verify timestamps/buckets/filters before concluding data loss.
