# JSON, CSV, Annotated CSV, and Streamed Responses

> **Chapter:** HTTP API  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; understanding tags, fields, timestamps, InfluxDB generations, Telegraf ingestion, retention, alerting, and operational tuning.

## 1. Why Can the Same Query Return Multiple Formats?

A dashboard queries room temperatures over 24 hours. A backend service wants to parse each record into an object; a report wants to open data in Excel; an alerting service needs to process results as soon as groups of points arrive; an analytics job needs to store large datasets for downstream processing. The query is the same, yet consumption needs vary:

- **JSON:** clear structure, easy to deserialize into application objects.
- **CSV:** each row is a record, easy to open in spreadsheets or load into tabular tools.
- **Annotated CSV:** CSV enriched with metadata about data types, table grouping, and defaults — important for Flux results.
- **JSONL (JSON Lines):** each line is an independent JSON object; suited for reading record by record as the server streams data.
- **Chunked/streamed response:** splits large results into parts instead of waiting for the entire result to be built.

Important to remember: **response formats are not write data formats**. Line Protocol is the format for writing points; JSON/CSV/annotated CSV/JSONL in this lesson are how **the API returns query results**. This lesson focuses on reading, parsing, and handling responses; it does not repeat Line Protocol syntax or full authentication/endpoint setups.

```mermaid
flowchart LR
    A["Query (InfluxQL / Flux / SQL)"] --> B["HTTP API"]
    B --> C{"Engine / endpoint"}
    C --> D["InfluxDB 1.x: JSON, chunked JSON"]
    C --> E["InfluxDB 2.x: annotated CSV"]
    C --> F["InfluxDB 3: JSON / JSONL / CSV / Parquet"]
    D --> G["Client parser"]
    E --> G
    F --> G
    G --> H["Objects / rows / stream / file"]
```

## 2. Response Matrix by InfluxDB Generation

There is no single default format shared across all APIs. Identify the exact endpoint and engine before writing a parser.

| Product / Query API | Default Format | Notable Options / Mechanisms | Returned Data |
| --- | --- | --- | --- |
| InfluxDB 1.x `GET /query` (InfluxQL) | JSON | `pretty=true` for readability; `epoch` changes timestamps; `chunked=true` for batch streaming | JSON envelope with `results`, `series`, `columns`, `values` |
| InfluxDB 1.8 `POST /api/v2/query` (Flux compatibility) | CSV (Flux tabular) | Dialect and annotations per compatible Flux API | Flux table-structured CSV; may contain annotation rows |
| InfluxDB 2.x `POST /api/v2/query` (Flux) | **Annotated CSV** | Dialect controls headers, delimiter, datetime format, annotations | One or more CSV tables with metadata/group keys |
| InfluxDB 3 Core/Enterprise `/api/v3/query_sql` or `/api/v3/query_influxql` | JSON | `jsonl`, `csv`, `pretty`, `parquet`; JSONL suits streaming | JSON envelope, per-record JSONL, CSV, or Parquet |
| InfluxDB 3 Core `GET /query` (v1-compatible InfluxQL) | JSON | `Accept: application/csv`; `chunked=true` and `chunk_size` | JSON or CSV, optionally chunked |

**Annotated CSV and plain CSV are not synonymous.** Annotated CSV may include lines starting with `#datatype`, `#group`, `#default`; these lines are metadata rather than sensor data. Conversely, JSONL is not a single JSON array: every line is an independent JSON object. <sup>[1]–[6]</sup>

## 3. InfluxDB 1.x JSON Response: Envelope, Series, and Values

InfluxDB 1.x uses `/query` with InfluxQL. Results typically have an outer object containing a `results` array. Each element represents a statement in the query; inside is `series` when data exists.

Example query:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "q=SELECT temperature_c, humidity_pct FROM environment WHERE time >= now() - 1h GROUP BY site, room"
```

Abbreviated example response:

```json
{
  "results": [
    {
      "statement_id": 0,
      "series": [
        {
          "name": "environment",
          "columns": [
            "time",
            "temperature_c",
            "humidity_pct"
          ],
          "tags": {
            "site": "hn",
            "room": "A"
          },
          "values": [
            [
              "2025-01-01T00:00:00Z",
              24.5,
              61.0
            ],
            [
              "2025-01-01T00:01:00Z",
              24.7,
              60.5
            ]
          ]
        }
      ]
    }
  ]
}
```

Reading the response by structure:

- `results`: results per statement; a single request can contain multiple statements.
- `statement_id`: sequence index of the statement in the request.
- `series`: result groups, typically partitioned by measurement and tag set.
- `name`: measurement name.
- `columns`: ordered column names for the rows.
- `tags`: tag set associated with the series, if returned.
- `values`: two-dimensional array; each row's positions correspond to `columns`.

**Do not assume a fixed column always sits at index 0 or index 2.** Parsers must inspect `columns`, build a column-name → index map, and then read `values`. Adding a field or changing projections alters column order.

### 3.1. Empty Results and Errors Are Different

When a query is valid yet no points exist in the time range, `results` may still exist without `series`. This is a **valid empty result**, not a connection failure. Conversely:

| HTTP Status | Common Meaning | How to Handle |
| --- | --- | --- |
| 200 | Query executed; check whether `series` has data | Parse body and inspect every statement |
| 400 | Invalid query syntax or parameters | Read `error`, fix query/URL encoding |
| 401 | Unauthenticated or invalid credentials | Check authentication and read permissions |

A multi-statement query can have an error inside individual `results` elements; do not check only HTTP status and assume every statement succeeded.

### 3.2. Timestamps in JSON

By default, InfluxDB 1.x returns timestamps in RFC3339 UTC. The `epoch` parameter requests Unix epoch integers at a specific precision:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "epoch=ms" \
  --data-urlencode "q=SELECT temperature_c FROM environment WHERE time > now() - 5m"
```

Setting `epoch=ms` makes the `time` column an integer in milliseconds. Choices include `ns`, `u`/`µ`, `ms`, `s`, `m`, `h`. If a parser always expects an RFC3339 string without accounting for `epoch`, it will fail upon receiving integers. <sup>[1]</sup>

### 3.3. `pretty=true` Is Only for Debugging

`pretty=true` adds indentation and newlines to JSON so humans can inspect it easily. It increases transmitted bytes and is unnecessary for applications. In production, use default compact JSON; JSON parsers read both equally well.

## 4. Plain CSV: Rows, Columns, and Parsing Rules

CSV (Comma-Separated Values) represents tables using:

1. A header row containing column names.
2. Each subsequent row containing values in exact header order.
3. Comma as the default delimiter; values containing commas/quotes/newlines must be quoted per CSV rules.

Simple CSV example:

```csv
time,site,room,temperature_c,humidity_pct
2025-01-01T00:00:00Z,hn,A,24.5,61.0
2025-01-01T00:01:00Z,hn,A,24.7,60.5
```

CSV fits:

- Exporting reports or opening in Excel/LibreOffice.
- Loading into pandas, R, or tabular processing tools.
- Streaming record by record with a CSV parser.

However, plain CSV **lacks sufficient metadata about types and group keys**. Reading every cell as a string and guessing types risks turning `"0012"` into the number 12, misreading timestamps as plain strings, or treating empty cells as 0.

**Do not parse CSV with `split(",")`.** Valid values can contain commas or quotes, such as `"sensor A, floor 2"`. Use a standard CSV parser handling headers and escaping per RFC 4180/CSV dialect.

## 5. Annotated CSV in InfluxDB 2.x: CSV with Metadata

The InfluxDB 2.x Flux query API returns results in **annotated CSV**. Besides headers and record rows, responses can include annotation rows describing each table's schema.

Example:

```csv
#group,false,false,true,true,false,false,true,true,true
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,,0,2024-12-31T23:00:00Z,2025-01-01T00:00:00Z,2025-01-01T00:00:00Z,24.5,temperature_c,environment,hn
,,0,2024-12-31T23:00:00Z,2025-01-01T00:00:00Z,2025-01-01T00:01:00Z,24.7,temperature_c,environment,hn
```

### 5.1. Three Important Annotation Rows

| Annotation | Meaning | How to Use |
| --- | --- | --- |
| `#datatype` | Data type of each column | Parse booleans, integers, floats, strings, datetimes accurately |
| `#group` | Which columns belong to the Flux table's group key | Identify data groups; do not merge two tables merely because headers look alike |
| `#default` | Default value for empty cells in that column | Apply default value when present; an empty cell does not automatically mean 0 |

For example, `#datatype` can contain `dateTime:RFC3339`, `double`, `long`, `boolean`, and `string`. Annotation rows begin with `#`; the first column is the annotation name. As a result, the header row starts with an empty first column:

```text
,result,table,_time,_value,_field,_measurement,site
```

That empty first column is the **annotation column**, not a data column with a missing name. Next come `result` and `table`, followed by the query result columns.

### 5.2. `result` and `table` Are Not Measurements or Fields

- `result` identifies the query result name.
- `table` is the unique table ID within the result; it distinguishes multiple Flux tables in the same response.
- `_measurement`, `_field`, `_time`, `_value` are standard data columns seen in Flux output.
- Tag keys appear as separate columns, such as `site`, `host`, `region`.

Do not treat `table` as a measurement name. A single Flux query can return multiple tables for different group keys; tables may share identical schemas while belonging to different tag groups.

### 5.3. Multiple Tables in a Single Response

An annotated CSV response can concatenate multiple tables sequentially. When schema changes or a new table begins, the response may contain a blank line followed by new annotation rows and headers:

```csv
#group,false,false,true,false,true,true
#datatype,string,long,string,double,string,string
#default,_result,,,,,
,result,table,site,_value,_field,_measurement
,,0,hn,24.5,temperature_c,environment
,,0,hn,24.7,temperature_c,environment

#group,false,false,true,false,true,true
#datatype,string,long,string,double,string,string
#default,_result,,,,,
,result,table,site,_value,_field,_measurement
,,1,hcm,27.1,temperature_c,environment
,,1,hcm,27.3,temperature_c,environment
```

In this illustrative example, the first table belongs to site `hn` and the second to `hcm`. The blank line marks a table boundary; parsers must re-read annotations/headers for the new table instead of reusing stale metadata.

**Do not strip blank lines before parsing.** Removing blank lines or merging all records into one table can erase boundaries between Flux tables, especially when schemas or group keys differ. <sup>[2], [3]</sup>

### 5.4. Controlling Dialect via Request

InfluxDB 2.x allows sending `dialect` in the JSON body:

```json
{
  "query": "from(bucket: \"building\") |> range(start: -1h)",
  "type": "flux",
  "dialect": {
    "header": true,
    "delimiter": ",",
    "annotations": ["datatype", "group", "default"],
    "commentPrefix": "#",
    "dateTimeFormat": "RFC3339Nano"
  }
}
```

| Option | Effect |
| --- | --- |
| `header` | Include/exclude header row |
| `delimiter` | Column separator character |
| `annotations` | Select `datatype`, `group`, `default` annotations |
| `commentPrefix` | Prefix identifying annotation/comment rows, defaults to `#` |
| `dateTimeFormat` | `RFC3339` or `RFC3339Nano` |

If annotations are omitted, the client must infer types/grouping from external schema knowledge. When exchanging general data across services, keeping `datatype` and `group` spares the parser from guessing.

### 5.5. Errors Can Appear Inside the CSV Stream

If a query fails before the server sends data, the HTTP status reflects the error. However, if Flux has already emitted partial results before encountering an error, the server cannot change the already-sent HTTP status; instead, the response may contain an error table with `error` and `reference` columns while HTTP status remains **200 OK**.

Therefore:

- Check HTTP status.
- Parse the entire stream until EOF.
- Detect error tables or `error` columns.
- Never mark a query successful solely because HTTP 200 headers arrived.

This is a critical distinction for long Flux queries: receiving some records does not prove the whole query succeeded. <sup>[3]</sup>

## 6. InfluxDB 3: JSON, JSONL, CSV, pretty, and Parquet

InfluxDB 3 Core/Enterprise provides dedicated HTTP query APIs for SQL and InfluxQL:

- `/api/v3/query_sql`: query with SQL.
- `/api/v3/query_influxql`: query with InfluxQL.

Both endpoints accept the `format` parameter with these options:

| Format | Characteristics | When to Use |
| --- | --- | --- |
| `json` | Structured JSON, default | Applications needing objects/envelopes |
| `jsonl` | Each record is a JSON object on one line; streamable | Large results, record-by-record processing |
| `csv` | CSV table | Spreadsheets or tabular pipelines |
| `pretty` | Human-readable display | Manual debugging |
| `parquet` | Binary columnar format | Large analytics/interchange with Parquet-capable tools |

Example GET returning JSONL:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=jsonl" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment ORDER BY time LIMIT 100"
```

Abbreviated JSONL response:

```jsonl
{"time":"2025-01-01T00:00:00Z","site":"hn","temperature_c":24.5}
{"time":"2025-01-01T00:01:00Z","site":"hn","temperature_c":24.7}
{"time":"2025-01-01T00:02:00Z","site":"hcm","temperature_c":27.1}
```

Each line can be parsed independently by a JSON parser. Clients read until EOF without waiting for the entire result to be wrapped in `[ ... ]` like a JSON array.

### 6.1. Default JSON in InfluxDB 3

When `format=json` is selected, the response uses a series-style compatibility envelope:

```json
{
  "results": [
    {
      "series": [
        {
          "name": "environment",
          "columns": ["time", "site", "temperature_c"],
          "values": [
            ["2025-01-01T00:00:00Z", "hn", 24.5],
            ["2025-01-01T00:01:00Z", "hn", 24.7]
          ]
        }
      ]
    }
  ]
}
```

To convert into objects, map `columns` to each array in `values`. Never assume all SQL/InfluxQL queries will return the same column names or column ordering.

### 6.2. Selecting Format via Query Parameter or Accept

Example using `format=csv`:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=csv" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment LIMIT 10"
```

With POST, the JSON body can specify `db`, `q`, `format`, `params`; `Content-Type: application/json` describes the **request body**, whereas `Accept` expresses the response format desired by the client. Do not confuse these two headers.

### 6.3. InfluxDB 3 JSONL and CSV Are Not Flux Annotated CSV

InfluxDB 3 SQL/InfluxQL APIs provide `csv`, yet parsers must not assume Flux annotations (`#datatype`, `#group`, `#default`) will appear. Annotated CSV belongs to the 2.x Flux API stream; v3 API CSV is tabular output per the format published by the v3 endpoint.

If an application needs exact data types, consult the SQL schema/table metadata or use JSON/Parquet rather than inferring types from CSV. For record-by-record streaming on the v3 API, prefer JSONL. <sup>[4]–[6]</sup>

## 7. Chunked Responses and Streaming: Handling Large Datasets

**Streaming** means a client can receive and process data as the server transmits it, instead of loading the entire response into RAM first. A **chunked response** is a way of splitting results into parts/batches. The two concepts are related, not identical format names.

### 7.1. InfluxDB 1.x: `chunked=true`

InfluxDB 1.x `/query` supports the `chunked` parameter:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "chunked=true" \
  --data-urlencode "q=SELECT temperature_c FROM environment WHERE time > now() - 30d"
```

When `chunked=true`, the server returns results in batches, typically by series or every 10,000 points, whichever occurs first. v1 documentation also allows setting chunk size via a numeric value in `chunked`; some newer v1-compatible APIs use a separate `chunk_size` parameter.

For large queries:

- Clients read responses chunk by chunk.
- Process the current chunk and release memory before advancing.
- Do not attempt to parse the entire stream as a single JSON document when the server returns multiple JSON chunks.
- When time stability is needed, pin the time range and sort order in the query.

In InfluxDB 3 Core's v1-compatible `/query`, the parameters are `chunked=true` and `chunk_size` (default 10,000 records). This is an InfluxDB 3 compatibility endpoint; do not assume `chunk_size` exists on every InfluxDB 1.x release without checking the version. <sup>[1], [7]</sup>

### 7.2. InfluxDB 2.x: Annotated CSV Is a Multi-Table Stream

Flux returns results as annotated CSV. Clients can read line by line while maintaining state:

1. Receive annotation rows and build metadata for the current table.
2. Receive header row and map column names.
3. Parse record rows according to `#datatype`.
4. Upon encountering a blank line or new header, close the current table and open the next table.
5. If an error table appears, record `error`/`reference` and stop treating the run as successful.

Avoid buffering the entire body into one massive string when queries span millions of points. Use an HTTP streaming reader and an incremental CSV parser. Never strip annotation rows before the parser consumes them.

### 7.3. InfluxDB 3: Using JSONL for Record-by-Record Processing

InfluxDB 3 recommends `format=jsonl` for streaming responses. Unlike a JSON array, each line is an independent object:

```text
{"time":"...","host":"app01","cpu":18.2}
{"time":"...","host":"app02","cpu":22.7}
{"time":"...","host":"app03","cpu":17.4}
```

The client can:

- Read one complete line.
- Parse one JSON object.
- Forward the object downstream or to a queue.
- Release the object and advance to the next line.

If downstream is slower than the HTTP stream, apply backpressure or a bounded queue. Never create an unbounded queue and call it streaming; memory can still grow until the process hits OOM.

Python example using HTTP streaming to parse JSONL:

```python
import json
import os
import requests

url = "http://localhost:8181/api/v3/query_sql"
headers = {
    "Authorization": f"Bearer {os.environ['INFLUX_TOKEN']}"
}
params = {
    "db": "building",
    "format": "jsonl",
    "q": "SELECT time, site, temperature_c FROM environment ORDER BY time"
}

with requests.get(
    url, headers=headers, params=params, stream=True, timeout=(5, 120)
) as response:
    response.raise_for_status()
    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue
        record = json.loads(line)
        consume(record)
```

`consume` represents the application's downstream handler. In production, enforce read timeouts, handle mid-stream exceptions, and avoid accumulating all records into a list when the goal is continuous processing.

### 7.4. Streaming Does Not Permit Clients to Ignore Trailing Errors

With streams, partial data can arrive before an error occurs. Distinguish:

- **HTTP status before body begins:** auth failure, query syntax error, missing database, quota.
- **Error inside body/stream:** some Flux APIs can emit an error table after partial data.
- **Normal completion:** stream closes cleanly and the parser finds no error records.
- **Client-aborted connection:** truncated results; must not be treated as complete.

Critical applications should track clear outcome states: `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`. Signal completion only after reading the entire response and checking for trailing errors.

## 8. Example of the Same Request Across APIs

Suppose you need `time`, `site`, and `temperature_c` from table/measurement `environment` over the last 15 minutes.

### InfluxDB 1.x — Default JSON

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "q=SELECT temperature_c FROM environment WHERE time > now() - 15m GROUP BY site"
```

The parser processes `results[].series[].columns` and `values`.

### InfluxDB 2.x — Flux Annotated CSV

```bash
curl --request POST "http://localhost:8086/api/v2/query?org=ops" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "query": "from(bucket: \"building\") |> range(start: -15m) |> filter(fn: (r) => r._measurement == \"environment\") |> filter(fn: (r) => r._field == \"temperature_c\")"
  }'
```

The parser processes annotation rows, headers, group keys, and record rows. Do not expect a JSON response from this Flux endpoint.

### InfluxDB 3 Core — SQL JSONL

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=jsonl" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment WHERE time > NOW() - INTERVAL '15 minutes' ORDER BY time"
```

The parser reads individual JSON lines without waiting for a complete JSON array.

### InfluxDB 3 Core — CSV for Reporting Export

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=csv" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment WHERE time > NOW() - INTERVAL '15 minutes'"
```

CSV fits saving to a file or feeding tabular tools. Use a standard CSV parser and query schema/metadata to determine data types.

## 9. Selecting Formats by Consumption Goal

| Goal | Recommended Format | Reason |
| --- | --- | --- |
| Backend needing objects, moderate record count | JSON | Clear envelope structure, easy to map to objects |
| Service receiving millions of records, row-by-row | JSONL (InfluxDB 3) | Independent lines; no need to hold large arrays in RAM |
| Flux queries on InfluxDB 2.x | Annotated CSV | API returns Flux tables plus metadata/grouping |
| Spreadsheet/report export | CSV | Easy to open in spreadsheet tools |
| Large columnar analytics in data ecosystems | Parquet (InfluxDB 3) | Columnar format, preserves schema, optimized for analytics tools |
| Terminal debugging | Pretty JSON or `pretty` | Human-readable, though suboptimal for network transfer |
| Very large InfluxQL queries in 1.x | Chunked JSON | Splits results into batches to reduce memory pressure |

Do not choose a format based purely on payload length:

- JSON is convenient, yet a huge array may require buffering everything before parsing.
- CSV is compact, yet does not self-describe full types and group semantics.
- Annotated CSV is metadata-rich, yet parsers must understand Flux tables and annotation rows.
- JSONL is great for streaming, yet each line is isolated with no top-level header stating total record count.
- Parquet excels at analytics, yet requires library support and appropriate file/stream handling.

## 10. Common Response Parsing Mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| JSON parser reports trailing data | Receiving multiple JSON chunks or body is not a single JSON document | Check `chunked`; read per stream/chunk |
| CSV parser treats `#datatype` as header | Parser does not understand annotated CSV | Recognize annotation rows before the header |
| Numbers parsed as strings | Ignoring `#datatype` or missing schema metadata | Read annotations/schema; do not infer types solely from the first cell |
| Tables after the first are dropped | Parser stops at the first blank line | Treat blank lines as boundaries; parse new annotations/headers |
| Two tag groups merged accidentally | Ignoring `#group` or `table` | Preserve group keys and table IDs in the data model |
| HTTP 200 yet query errored | Flux sent partial results then an error table mid-stream | Read full body, check `error`/`reference` |
| Timestamp precision mismatch | `epoch` or `dateTimeFormat` differs from expectation | Check precision and timezone settings |
| CSV columns shift on values with commas | Using `split(",")` instead of a CSV parser | Use a standard CSV parser with quote handling |
| JSONL parser fails on final line | Stream terminated mid-record or client read incomplete bytes | Check EOF, newlines, status, and transport errors |
| 3 Core returns JSON while app expects CSV | Missing `format=csv`/`Accept` in request | Specify desired response format in request |

## 11. Practice Exercises with Answers

Given a Flux query returning:

```csv
#group,false,false,false,false,true,true
#datatype,string,long,dateTime:RFC3339,double,string,string
#default,_result,,,,,
,result,table,_time,_value,_field,_measurement
,,0,2025-01-01T00:00:00Z,24.5,temperature_c,environment
,,0,2025-01-01T00:01:00Z,24.7,temperature_c,environment

#group,false,false,false,false,true,true
#datatype,string,long,dateTime:RFC3339,double,string,string
#default,_result,,,,,
,result,table,_time,_value,_field,_measurement
,,1,2025-01-01T00:00:00Z,61.0,humidity_pct,environment
```

**Question 1.** What does `#datatype` describe?  
**Answer:** The type of each column; for example `dateTime:RFC3339`, `double`, and `string`.

**Question 2.** Why do the two groups have `table=0` and `table=1` despite sharing the same measurement?  
**Answer:** Flux splits results into separate tables by group key/field. Table ID distinguishes the two tables; do not merge them solely because `_measurement` is identical.

**Question 3.** Can the blank line between the two tables be deleted?  
**Answer:** No if the parser relies on it to detect table boundaries and new headers/annotations. The blank line signals the start of the next table where delimiters are needed.

**Question 4.** InfluxDB 2.x API returns annotated CSV; can a JSON parser be used?  
**Answer:** No. You need a CSV parser that understands annotation rows or a Flux client library supporting annotated CSV.

**Question 5.** An InfluxDB 3 query returns JSONL. What does each line represent?  
**Answer:** An independent JSON object for one record; the client reads line by line and processes sequentially.

**Question 6.** InfluxDB 1.x `/query` has `chunked=true`. Does that mean the server switches format to CSV?  
**Answer:** No. `chunked` splits the JSON response into batches; it does not convert JSON into CSV.

**Question 7.** Why is HTTP 200 insufficient proof that a Flux query fully succeeded?  
**Answer:** Errors can occur after the server has already sent partial data; an error table is appended inside the CSV stream while the HTTP status remains 200.

## 12. Response Parser Implementation Checklist

- [ ] Identified product and query endpoint: InfluxDB 1.x `/query`, 2.x `/api/v2/query`, 3.x `/api/v3/query_sql`, or `/api/v3/query_influxql`.
- [ ] Selected the right format without confusing **request `Content-Type`** with **response `Accept`/`format`**.
- [ ] For JSON, read `results`, `series`, `columns`, `values` dynamically by column name.
- [ ] For plain CSV, use a standard CSV parser handling quotes, delimiters, and encoding.
- [ ] For annotated CSV, parse `#datatype`, `#group`, `#default`, `result`, `table`, and blank lines.
- [ ] For JSONL/chunked responses, process incrementally without unbounded buffering.
- [ ] Read the entire stream and check for trailing errors even when HTTP status is 200.
- [ ] Verify timestamp timezone and precision; do not assume all APIs return the same time type.
- [ ] Enforce backpressure/bounded queues when downstream processing is slow.
- [ ] Test empty results, multiple tables, schema changes, mid-stream errors, and truncated responses.

### Official References

1. [InfluxDB 1 OSS — Query API](https://docs.influxdata.com/influxdb/v1/api/query/): JSON response, `epoch`, `pretty`, and chunked results.
2. [InfluxDB 2 OSS — Query API](https://docs.influxdata.com/influxdb/v2/api/query/): Flux requests, default annotated CSV, dialect, and datetime format.
3. [InfluxDB 2 OSS — Annotated CSV](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/): annotation rows, multiple tables, group keys, data types, and error tables.
4. [InfluxDB 3 Core — HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/): SQL/InfluxQL, JSON, JSONL, CSV, pretty, Parquet, and streaming.
5. [InfluxDB 3 Core — Query API reference](https://docs.influxdata.com/influxdb3/core/api/query-data/): response content types, JSON/JSONL/CSV, and GET/POST requests.
6. [InfluxDB 3 Core — v1-compatible query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/): JSON/CSV, Accept header, epoch, and `chunked`/`chunk_size`.
7. [Flux — CSV specification](https://github.com/influxdata/flux/blob/master/docs/SPEC.md): stream/table serialization, annotations, and inter-table delimiters.

**Key Takeaway:** InfluxDB 1.x JSON uses a `results/series/columns/values` envelope; 2.x Flux API returns annotated CSV with metadata and multiple tables; InfluxDB 3 supports JSON, JSONL, CSV, pretty, and Parquet, with JSONL suited for streaming. Choose parsers according to **actual API responses**, read streams to completion, and inspect bodies for errors before confirming completion.
