# Sending Parameterized Queries and Avoiding String Concatenation from User Input

> **Chapter: HTTP API — InfluxDB.** This lesson belongs to module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, helping organize and query time-series data for metrics, sensors, and events. This lesson focuses on how to send parameterized HTTP queries, how to pass input data safely, and how to prevent users from turning search values into part of the query syntax. The core goal is distinguishing **HTTP parameters**, **query parameters (parameter binding)**, and **query language content**, then applying them across InfluxDB 1.x, 2.x OSS, and 3 Core.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish HTTP request parameters such as `db`, `org`, `bucket`, `q`, `format` from parameter variables substituted with data by the query engine.
2. Explain why URL encoding or JSON encoding does not by itself prevent InfluxQL/Flux/SQL injection.
3. Identify parameterization capabilities by version: InfluxDB 1.x InfluxQL API, InfluxDB 2.x OSS Flux API, and InfluxDB 3 Core SQL/InfluxQL API.
4. Use the `params` field in the 2.x Flux API and `$name` placeholders in 3 Core SQL/InfluxQL queries.
5. Understand parameter boundaries: data inside `WHERE` predicates can be bound; table names, column names, functions, `GROUP BY` expressions, or unsupported syntax must come from allowlists or fixed templates.
6. Handle InfluxDB 1.x clients lacking bind parameters using fixed query templates, type/range validation, and allowlists; never accept raw query strings from users.
7. Send requests via GET/POST, properly encode query strings/bodies, keep tokens in headers, and bound query scope.
8. Test special values, failing queries, access permissions, and real results before deployment.

## 2. Three Commonly Confused Concepts

### 2.1. HTTP Query Parameters

These parameters route or control the HTTP request and commonly appear in the URL:

```text
GET /query?db=telemetry&q=SELECT%20mean(value)%20FROM%20cpu
GET /api/v2/query?org=factory-org
GET /api/v3/query_sql?db=sensors&format=jsonl
```

Examples:

| HTTP Parameter | Typical Role |
|---|---|
| `db` | Selects the database on applicable endpoints. |
| `org`, `orgID` | Selects the organization in OSS v2 API. |
| `bucket` | Selects the bucket for v2 write API; Flux queries usually specify the bucket inside the query. |
| `q` | InfluxQL or SQL string on corresponding endpoints. |
| `format` | Selects the result format on some v3 APIs. |
| `epoch`, `pretty`, `chunked` | Controls result formatting on v1 InfluxQL API. |

HTTP parameters are just part of the transport protocol. When `q` contains InfluxQL/SQL, the server still parses that string as a query language.

### 2.2. Query Parameter Binding

Parameter binding separates **fixed query structure** from **variable data values**.

Example query with placeholders:

```sql
SELECT time, site, temperature_c
FROM sensor_environment
WHERE site = $site
  AND temperature_c >= $min_temp
```

Values are sent separately:

```json
{
  "site": "hcm",
  "min_temp": 30.0
}
```

The query engine treats `$site` and `$min_temp` as data slots, rather than interpreting user string content as query syntax. Prefer this mechanism whenever the product and endpoint support it.

### 2.3. URL Encoding / JSON Encoding

Encoding only protects **transport boundaries**:

- URL encoding converts characters like spaces, `&`, `=`, `#` into a form safe inside URLs.
- JSON encoding ensures double quotes, backslashes, and control characters are validly represented inside a JSON body.

Encoding **does not** make a query string safe. For instance, `--data-urlencode "q=..."` still sends an InfluxQL string that the parser will execute according to InfluxQL grammar. If the application concatenated user input into `q` before encoding, injection can still happen.

**Remember the distinction:** URL encoding protects HTTP structure; JSON encoding protects JSON structure; parameter binding protects the boundary between query syntax and input data.

## 3. Why Concatenating User Input Is Dangerous

Suppose a dashboard lets users pick a `site` and minimum temperature. The application builds the query via string concatenation:

```python
# UNSAFE: user_site is concatenated directly into InfluxQL syntax.
user_site = request.args["site"]
query = (
    'SELECT mean("temperature_c") '
    'FROM "sensor_environment" '
    f"WHERE site = '{user_site}'"
)
```

If the input contains a single quote or InfluxQL syntax fragments, it can break out of the string literal the application intended to construct. Consequences can include:

- Altered filter conditions, allowing users to read data outside their intended scope.
- Queries returning far more data, exposing metrics of other sites/tenants.
- Injecting extra conditions or statements unintended by the application if permitted by the endpoint/parser.
- Producing resource-intensive queries scanning excessive time ranges or causing overload.
- Breaking dashboards and logs via invalid Unicode strings, quotes, newlines, or malformed regexes.

Not only tag values are dangerous. The following positions can also become injection points if given raw input:

| Dynamic Position | Example | How to Control |
|---|---|---|
| String literal | `site = '... '` | Parameter binding; if unsupported, allowlist or grammar-accurate escaping. |
| Numeric literal | `temperature > ...` | Parse into numeric type, validate finite/range before use. |
| Timestamp | `time >= '... '` | Parse datetime, require timezone, normalize to UTC, and bound the range. |
| Identifier | `FROM <measurement>`, field name | Allowlist mapping from user choice to fixed identifier. |
| Operator / sort / group | `ORDER BY <...>`, `GROUP BY <...>` | Select only from an allowed syntax list; cannot bind as ordinary values. |
| Entire query | `q = request["query"]` | Never allow end users to submit arbitrary queries; if an admin tool, isolate permissions and environments. |

## 4. Parameterization Capabilities by InfluxDB Generation

| Version / Endpoint | Query Language | Dedicated Query Params? | Notes |
|---|---|---|---|
| **InfluxDB 1.x OSS** `GET/POST /query` | InfluxQL | No `params` bind object in documented API | `q` is an InfluxQL string; requires fixed templates, allowlists, and grammar-safe validation/escaping. |
| **InfluxDB 2.x OSS** `POST /api/v2/query` | Flux | Has `params` object in JSON body | Query references `params.site`, `params.bucket`, etc.; do not combine `params` with `extern`. |
| **InfluxDB 2.x OSS** v1-compatible `/query` | InfluxQL | No `params` binding like Flux API | Compatibility path for InfluxQL clients; do not assume Flux parameterization exists here. |
| **InfluxDB 3 Core** `POST /api/v3/query_sql` | SQL | Has `params` object | Uses `$name` placeholders; supports predicates in `WHERE` only. |
| **InfluxDB 3 Core** `POST /api/v3/query_influxql` | InfluxQL | Has `params` object | Same placeholder rule in `WHERE`; verify limits for your running Core version. |
| **InfluxDB 3 Core** v1-compatible `/query` | InfluxQL | Do not assume bind params exist | Use the native v3 endpoint if parameterized InfluxQL is needed. |

**Version awareness is mandatory:** do not copy a 2.x Flux `params` body into a v1 InfluxQL endpoint; likewise do not use Flux's `params.site` syntax in 3 Core SQL. Each endpoint has its own request contract and placeholder syntax.

## 5. InfluxDB 1.x OSS: Querying InfluxQL over HTTP Without Bind Parameters

### 5.1. `/query` API Structure

InfluxDB 1.x endpoint:

```text
GET /query?db=<database>&q=<InfluxQL>
```

Common query parameters:

- `db`: target database.
- `q`: required InfluxQL statement.
- `epoch`: returned timestamp format.
- `pretty`: human-readable JSON, not recommended for production.
- `chunked`, `chunk_size`: split results into chunks for large queries.
- `u`, `p`: authentication per v1 API; prefer secure deployed auth mechanisms and avoid putting secrets in URLs.

`GET` fits read-only queries like `SELECT` (without `INTO`) and `SHOW`. Administrative commands, `SELECT INTO`, and state-changing operations use `POST` per API rules. Choosing `POST` does not automatically turn a query into a parameterized query.

### 5.2. URL-Encoding Queries Properly

Example fixed query:

```sql
SELECT mean("temperature_c")
FROM "sensor_environment"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-02T00:00:00Z'
  AND "site" = 'hcm'
```

Send using `curl --get --data-urlencode`:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT mean(\"temperature_c\") FROM \"sensor_environment\" WHERE time >= '2026-12-01T00:00:00Z' AND time < '2026-12-02T00:00:00Z' AND \"site\" = 'hcm'"
```

The client encodes spaces, quotes, commas, and URL-reserved characters. The server decodes `q` and parses InfluxQL. **If `q` was concatenated from untrusted input, URL encoding does not prevent query injection.**

For long queries, the v1 API accepts `POST /query` with an `application/x-www-form-urlencoded` form body. Use an HTTP client that encodes form bodies instead of building query strings manually. Switching GET to POST eases body and length handling; it does not replace input validation.

### 5.3. Safe Patterns Without Bind Parameters

In applications using InfluxDB 1.x, prioritize these three layers:

1. **Fixed query templates:** `SELECT/FROM/WHERE` statements owned by the server; never accept raw query fragments from browsers.
2. **Allowlists:** measurements, fields, tag keys, aggregate functions, sort orders, and databases mapped from valid selections to fixed names.
3. **Value validation:** numbers parsed as numeric types with bounded ranges; times parsed as timezone-aware datetimes; strings accepted only via allowlists/rules or tested InfluxQL escaping.

Example allowlist for `site`:

```python
# Literal values owned by the application; never taken verbatim from users.
SITE_LITERAL = {
    "hcm": "'hcm'",
    "hanoi": "'hanoi'",
    "danang": "'danang'",
}

requested_site = request.args.get("site", "")
site_literal = SITE_LITERAL.get(requested_site.lower())

if site_literal is None:
    raise ValueError("Unsupported site")

query = (
    'SELECT mean("temperature_c") '
    'FROM "sensor_environment" '
    f"WHERE \"site\" = {site_literal} "
    "AND time >= '2026-12-01T00:00:00Z' "
    "AND time < '2026-12-02T00:00:00Z'"
)
```

Here the f-string only inserts a literal from a **server-controlled constant map**; users cannot inject additional query syntax. If a system must accept arbitrary string values, use a tested library/escaping function following exact InfluxQL grammar rather than writing a naive escape helper. InfluxQL uses single quotes for string literals; single quotes inside strings must be escaped per InfluxQL syntax. Identifiers use double quotes and follow separate rules.

### 5.4. Do Not Let Users Supply Identifiers via Direct Concatenation

Unsafe example:

```python
# UNSAFE: measurement sent directly by client.
measurement = request.args["measurement"]
query = f'SELECT * FROM "{measurement}" LIMIT 100'
```

Replace with a mapping:

```python
MEASUREMENTS = {
    "cpu": '"host_cpu"',
    "memory": '"host_memory"',
    "temperature": '"sensor_environment"',
}

choice = request.args.get("measurement", "")
measurement_literal = MEASUREMENTS.get(choice)

if measurement_literal is None:
    raise ValueError("Invalid measurement")

query = f"SELECT * FROM {measurement_literal} LIMIT 100"
```

The same rule applies to fields, tag keys, `GROUP BY`, `ORDER BY`, functions, and durations. These positions represent query structure/identifiers, not free-form string values to bind.

## 6. InfluxDB 2.x OSS: Parameterized Flux via `/api/v2/query`

### 6.1. Request Structure

InfluxDB 2.x OSS uses the endpoint:

```text
POST /api/v2/query?org=<organization>
Authorization: Token <API_TOKEN>
Content-Type: application/json
```

The JSON body has `query` containing the Flux script and `params` containing key/value pairs:

```json
{
  "query": "from(bucket: params.bucket) |> range(start: params.start) |> filter(fn: (r) => r._measurement == params.measurement and r.site == params.site)",
  "params": {
    "bucket": "sensors",
    "start": "-24h",
    "measurement": "sensor_temperature",
    "site": "hcm"
  }
}
```

Inside Flux, access values with `params.bucket`, `params.start`, `params.site`, or bracket notation. Values are transmitted separately in JSON; there is no need to concatenate `site` into the query string.

### 6.2. Complete Example with curl

```bash
curl --request POST \
  "http://localhost:8086/api/v2/query?org=factory-org" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: application/json" \
  --header "Accept: application/csv" \
  --data-raw '{
    "query": "from(bucket: params.bucket) |> range(start: params.start) |> filter(fn: (r) => r._measurement == params.measurement and r._field == \"temperature_c\" and r.site == params.site)",
    "params": {
      "bucket": "sensors",
      "start": "-24h",
      "measurement": "sensor_temperature",
      "site": "hcm"
    }
  }'
```

In this example:

- The query structure is fixed inside the application.
- `bucket`, `start`, `measurement`, and `site` are data sent separately.
- `_field == "temperature_c"` is a server-owned constant; if users can choose fields, map their choice against an allowed field list.
- `org` is an HTTP query parameter of the endpoint; it is not a Flux placeholder.

The token needs read permission on the queried bucket. Do not use an admin token merely to serve a dashboard.

### 6.3. Example Using Python requests

```python
import os
import requests

url = "http://localhost:8086/api/v2/query"
headers = {
    "Authorization": f"Token {os.environ['INFLUX_TOKEN']}",
    "Accept": "application/csv",
    "Content-Type": "application/json",
}

payload = {
    "query": (
        "from(bucket: params.bucket) "
        "|> range(start: params.start) "
        "|> filter(fn: (r) => "
        'r._measurement == params.measurement and '
        'r._field == "temperature_c" and '
        "r.site == params.site)"
    ),
    "params": {
        "bucket": "sensors",
        "start": "-24h",
        "measurement": "sensor_temperature",
        "site": "hcm",
    },
}

response = requests.post(
    url,
    params={"org": "factory-org"},
    headers=headers,
    json=payload,
    timeout=(3.05, 30),
)
response.raise_for_status()
print(response.text)
```

Use `json=payload` so the library serializes JSON; never build JSON strings manually from user input. `params={"org": ...}` in `requests.post` is the **HTTP query string**; the `"params"` field inside `payload` is **Flux query parameters**. Two keys share the same name at different layers.

### 6.4. Limitations of Flux params

- When using `params`, do not also use `extern` in the same query request per current API rules.
- Passed values must match how Flux uses them. For instance, `range(start: ...)` requires a time/duration value accepted by Flux.
- Never accept a raw Flux script from a browser and pass it through; `params` does not turn an arbitrary query into a permission-restricted query.
- Keep buckets/measurements/fields in allowlists if users should not choose freely.
- Enforce maximum time ranges, output limits, and timeouts at the application layer.

## 7. InfluxDB 3 Core: Parameterized SQL and InfluxQL

### 7.1. Native v3 API

InfluxDB 3 Core has the SQL endpoint:

```text
POST /api/v3/query_sql
```

and the InfluxQL endpoint:

```text
POST /api/v3/query_influxql
```

The JSON body contains:

- `db`: database to query.
- `q`: SQL or InfluxQL query.
- `params`: object containing values for `$name` placeholders.

### 7.2. Parameterized SQL

Fixed query:

```sql
SELECT time, site, temperature_c
FROM sensor_environment
WHERE time >= $start_time
  AND time < $stop_time
  AND site = $site
  AND temperature_c >= $min_temp
ORDER BY time
```

Send request:

```bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "sensors",
    "q": "SELECT time, site, temperature_c FROM sensor_environment WHERE time >= $start_time AND time < $stop_time AND site = $site AND temperature_c >= $min_temp ORDER BY time",
    "params": {
      "start_time": "2026-12-01T00:00:00Z",
      "stop_time": "2026-12-02T00:00:00Z",
      "site": "hcm",
      "min_temp": 30.0
    }
  }'
```

Values are sent separately. A string like `hcm' OR 1=1` is treated as a string parameter, not as SQL/InfluxQL operators.

### 7.3. Parameterized InfluxQL on Core

InfluxDB 3 Core also offers `/api/v3/query_influxql` with `db`, `q`, and `params`:

```bash
curl --request POST "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "sensors",
    "q": "SELECT * FROM home WHERE time >= $start_time AND temp >= $min_temp AND room = $room",
    "params": {
      "start_time": "2026-12-01T00:00:00Z",
      "min_temp": 22.0,
      "room": "Kitchen"
    }
  }'
```

This is **3 Core's native parameterized InfluxQL API**. Do not assume the InfluxDB 1.x `/query` endpoint or Core's compatibility `/query` endpoint shares this request contract.

### 7.4. Critical Limitation: `WHERE` Predicates Only

Current InfluxDB 3 Core documentation supports parameters inside `WHERE` filter expressions. Do not place placeholders arbitrarily everywhere.

| Position | Parameter Binding? | How to Handle |
|---|---|---|
| `WHERE site = $site` | Yes | Pass `site` in `params`. |
| `WHERE temperature_c >= $min_temp` | Yes | Pass numeric value of the right type. |
| `WHERE time >= $start_time` | Yes | Pass valid timestamp string. |
| `FROM $table` | No | Allowlist table/measurement. |
| `SELECT $field` | No | Allowlist projection/field. |
| `GROUP BY $tag` | No | Map selection to fixed query template. |
| `avg($field)` | No | Function/identifier must be server-determined. |
| `INTERVAL $minutes` | No | Parse integer, bound range, then pick a valid interval template. |
| `LIMIT $limit` | Do not assume supported | Validate integer and cap at application layer; insert parsed integer into fixed template if needed. |

Supported parameter types include `null`, `boolean`, `unsigned integer`, `integer`, `double`, and `string`. For timestamps, pass strings in a documented time format. If a placeholder lacks a corresponding value, the query returns an error.

**Do not treat Core parameters as general-purpose prepared statements.** They separate data from query syntax and mitigate injection in `WHERE`; current documentation does not promise query caching or performance gains from parameterization.

## 8. Allowlists for Identifiers and Query Structure

Parameter binding solves values, yet users may still need to select among a few measurements, fields, aggregations, or sort orders. Those choices must be mapped on the server.

Example:

```python
MEASUREMENT_MAP = {
    "temperature": "sensor_environment",
    "cpu": "host_cpu",
    "memory": "host_memory",
}

FIELD_MAP = {
    "temperature": "temperature_c",
    "cpu": "usage_idle",
    "memory": "used_percent",
}

AGGREGATION_MAP = {
    "average": "AVG",
    "minimum": "MIN",
    "maximum": "MAX",
}

measurement = MEASUREMENT_MAP.get(request.args.get("source"))
field = FIELD_MAP.get(request.args.get("metric"))
aggregation = AGGREGATION_MAP.get(request.args.get("aggregation"))

if not all([measurement, field, aggregation]):
    raise ValueError("Invalid query selection")

# Identifiers and functions all come from server constant maps.
# Filter values for site/time should be passed via params on supported APIs.
query = (
    f"SELECT {aggregation}({field}) "
    f"FROM {measurement} "
    "WHERE site = $site AND time >= $start_time"
)
```

In this example, `measurement`, `field`, and `aggregation` are not taken directly from the user; they come from fixed dictionaries. `site` and `start_time` are data values and use parameter binding where the endpoint supports it.

If a query engine does not support parameter binding at a given position, **do not turn it into an arbitrary user string**. Restrict options to a small, reviewed set of templates.

## 9. Query Limits and Resource Protection

Preventing injection is necessary but insufficient. A valid query can still be too heavy if a user selects a multi-year time range or requests millions of series.

Recommended application-layer limits:

- **Time range:** enforce `start < stop`, explicit timezone, and a maximum span, e.g., dashboards typically cap at 30 days.
- **Limit:** positive integer within an allowed range, e.g., 1–10,000; never accept raw strings like `LIMIT 100; DROP...`.
- **Measurement/field:** select only from role-based allowlists.
- **Aggregation:** select `mean`, `min`, `max` from a supported list; never accept arbitrary function text.
- **Concurrency/timeout:** cap concurrent queries, connection timeouts, and read timeouts.
- **Response size:** use chunked/JSONL/CSV per API, cap row count or duration, avoid buffering unbounded data in RAM.
- **Tenant scope:** derive org/database/bucket from the authenticated session and server permissions, never trust an organization sent by the browser.
- **Rate limiting:** limit requests per user/tenant to prevent abuse.
- **Read-only:** dashboard tokens must hold read permissions only on the required buckets/databases.

Never put tokens in `q`, URL query strings, or logs. Use the `Authorization` header, TLS over networks, and secret stores for credentials.

## 10. Complete Application Example: Endpoint Looking Up Temperature by Site

Suppose a backend API exposes:

```text
GET /api/temperature?site=hcm&from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z
```

Clients send only **data values**: site and time range. The backend selects the query template and configured database/bucket.

### 10.1. Input Validation

Pseudo-code:

```python
from datetime import datetime, timezone

ALLOWED_SITES = {"hcm", "hanoi", "danang"}
MAX_RANGE_SECONDS = 7 * 24 * 60 * 60

def parse_utc(value: str) -> datetime:
    # Require ISO-8601 with timezone/offset.
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")
    return parsed.astimezone(timezone.utc)

site = request.args.get("site", "").lower()
if site not in ALLOWED_SITES:
    raise ValueError("Unsupported site")

start = parse_utc(request.args["from"])
stop = parse_utc(request.args["to"])

if not start < stop:
    raise ValueError("Invalid time range")

if (stop - start).total_seconds() > MAX_RANGE_SECONDS:
    raise ValueError("Query range exceeds limit")
```

This is application-layer validation. Never inject raw `from` or `to` into a query before parsing.

### 10.2. If Target Is InfluxDB 2.x OSS

Fixed Flux query template:

```flux
from(bucket: params.bucket)
  |> range(start: params.start, stop: params.stop)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c" and
    r.site == params.site
  )
```

Body payload:

```json
{
  "query": "from(bucket: params.bucket) |> range(start: params.start, stop: params.stop) |> filter(fn: (r) => r._measurement == \"sensor_environment\" and r._field == \"temperature_c\" and r.site == params.site)",
  "params": {
    "bucket": "sensors",
    "start": "2026-12-01T00:00:00Z",
    "stop": "2026-12-02T00:00:00Z",
    "site": "hcm"
  }
}
```

### 10.3. If Target Is InfluxDB 3 Core

Fixed SQL query:

```sql
SELECT time, site, temperature_c
FROM sensor_environment
WHERE time >= $start_time
  AND time < $stop_time
  AND site = $site
ORDER BY time
```

JSON body:

```json
{
  "db": "sensors",
  "q": "SELECT time, site, temperature_c FROM sensor_environment WHERE time >= $start_time AND time < $stop_time AND site = $site ORDER BY time",
  "params": {
    "start_time": "2026-12-01T00:00:00Z",
    "stop_time": "2026-12-02T00:00:00Z",
    "site": "hcm"
  }
}
```

In both cases, the backend validated `site` and the timestamps. The query structure is fixed in code; values are transmitted separately per API parameterization.

### 10.4. If InfluxDB 1.x Must Be Supported

InfluxDB 1.x has no `params` bind object in its documented `/query` API. For legacy endpoints, keep a fixed template and insert only literals from validated allowlists:

```python
SITE_LITERALS = {
    "hcm": "'hcm'",
    "hanoi": "'hanoi'",
    "danang": "'danang'",
}

site_literal = SITE_LITERALS.get(site)
if site_literal is None:
    raise ValueError("Unsupported site")

query = (
    'SELECT "value_c" FROM "sensor_temperature" '
    f"WHERE \"site\" = {site_literal} "
    f"AND time >= '{start.strftime('%Y-%m-%dT%H:%M:%SZ')}' "
    f"AND time < '{stop.strftime('%Y-%m-%dT%H:%M:%SZ')}'"
)
```

`site_literal` is a fixed literal produced by the application from an allowlist; timestamps are parsed and reformatted, never copied verbatim from input strings. If ad-hoc querying across arbitrary un-allowlistable strings is needed, consider migrating the workload to an API/engine supporting parameterization instead of writing a custom general-purpose escaper.

## 11. GET or POST? Choosing by Endpoint and Purpose

| Scenario | Typical Method | Notes |
|---|---|---|
| InfluxDB 1.x read `SELECT`/`SHOW` | GET `/query` | Encode `q`; use safe query templates only. |
| InfluxDB 1.x `SELECT INTO` or admin commands | POST `/query` | POST is not parameter binding; permissions should be restricted. |
| InfluxDB 2.x Flux query | POST `/api/v2/query` | JSON body containing `query` and `params`. |
| InfluxDB 3 Core parameterized SQL/InfluxQL | POST `/api/v3/query_sql` or `/api/v3/query_influxql` | JSON body containing `db`, `q`, `params`. |
| Simple queries on v3 API | GET can be used | Use URL encoding; POST handles long queries and `params` bodies more cleanly. |

Do not pick GET or POST thinking one method is inherently secure. GET URLs can appear in access logs, proxy logs, and browser history and face URL length limits; POST is generally better suited for long queries and JSON bodies. Both still require input controls and permissions.

## 12. Common Errors and Diagnostics

| Symptom | Cause | How to Fix |
|---|---|---|
| Query returns syntax error on spaces/Unicode | `q` not URL-encoded or invalid JSON | Use `--data-urlencode` or a JSON serializer. |
| Query runs but filter conditions widen | Raw input concatenated into string literal/regex | Use parameter binding or allowlists; test payloads containing quotes. |
| Flux reports `params.site` not found | Body missing key or placeholder name differs from JSON key | Match exact names, types, and structure of `params`. |
| Flux query fails using both `params` and `extern` | API does not support combining both mechanisms | Choose one mechanism per request. |
| Core SQL/InfluxQL fails to substitute `FROM $table` | Identifiers are not supported parameter positions | Use allowlists/table mapping. |
| Core reports invalid parameter type | Wrong JSON value type or malformed timestamp string | Send supported boolean/numeric/string types. |
| Core placeholder in `GROUP BY` does not work | Parameters only support `WHERE` predicates | Maintain fixed query templates per allowed grouping. |
| V1 rejects `params` | v1 InfluxQL API has no bind object | Use fixed templates, allowlists, and validation. |
| HTTP 400 | Invalid query syntax, body, or parameters | Read response body; log query template and parameter names, never secrets/sensitive raw data. |
| HTTP 401/403 | Missing token or token lacks read permission | Grant least-privilege permissions on the right bucket/database. |
| HTTP 404 | Wrong endpoint, database, org, or bucket | Verify base URL and resources for your version. |
| Query too slow despite parameterization | Wide time range, high series count, or huge output | Bound time ranges, filter tags/fields properly, limit results, and profile queries. |

### 12.1. Testing Injection and Encoding

Create a test suite in staging:

| Input | Expected Behavior |
|---|---|
| `hcm` | Returns `hcm` site data. |
| `HCM` | Normalized per application rules or rejected; does not create a new query. |
| `hcm & site=other` | Encoded as a single value or rejected; does not inject a new HTTP parameter. |
| `hcm' OR '1'='1` | Parameter binding treats it as a string literal; v1 allowlist rejects it. |
| Unicode / double-quote strings | Body/URL validly encoded; query structure unchanged. |
| `site` not in allowed list | Returns validation error before contacting InfluxDB. |
| Duration exceeding policy | Rejected in backend; query not sent. |
| Arbitrary measurement name | Rejected or mapped via allowlist. |

During testing, verify the **query template remains invariant** across calls; only the `params` object changes. This is a straightforward way to confirm inputs travel as data rather than being spliced into query syntax.

## 13. Security Principles for Deployment

1. **Query templates belong to the server:** browsers send filter values, never whole InfluxQL/Flux/SQL queries.
2. **Parameterize values where supported:** Flux `params` in 2.x; SQL/InfluxQL `params` inside `WHERE` in 3 Core.
3. **Allowlist identifiers and syntax:** tables, measurements, fields, functions, sorts, groups, intervals, and operators.
4. **Validate types and ranges:** numbers must parse as numeric; times must include timezones; limits and spans must be upper-bounded.
5. **Encode at the right layer:** URL encoding for query strings, JSON serializers for bodies; never concatenate JSON manually.
6. **Least-privilege tokens:** read-only for dashboards; ingestion tokens cannot query; never use admin tokens in web apps.
7. **Protect credentials:** Authorization headers, TLS, secret stores; avoid query logs exposing tokens or sensitive values.
8. **Resource limits:** timeouts, concurrency caps, maximum time ranges, row/byte limits, rate limits, and pagination/chunking.
9. **Safe error messages:** clients get generic messages; internal logs store request IDs and sanitized details.
10. **Track versions:** verify APIs, placeholders, and parameterization limits against the deployed InfluxDB version.

## 14. Solved Practice Exercises

### Exercise 1 — HTTP Parameter or Query Parameter?

In the request:

```text
POST /api/v2/query?org=factory-org
Body:
{
  "query": "from(bucket: params.bucket) |> range(start: params.start)",
  "params": {
    "bucket": "sensors",
    "start": "-24h"
  }
}
```

**Question:** Which layer do `org`, `params.bucket`, and `params.start` belong to?

**Answer:**

- `org` is an HTTP query parameter selecting the organization.
- `params.bucket` and `params.start` are Flux query parameter values passed in the JSON body.
- `query` is the fixed-structure Flux script.

### Exercise 2 — Why Doesn't URL Encoding Prevent Injection?

An app concatenates user `site` into `q`, then invokes `curl --data-urlencode`.

**Answer:** URL encoding only encodes the query string for valid HTTP transit. After decoding, InfluxDB still parses `q` as InfluxQL. If user input altered query syntax before encoding, injection remains. Parameter binding or allowlists/validation at the query-language layer are required.

### Exercise 3 — Can InfluxDB 1.x Use a `params` Object?

**Answer:** InfluxDB 1.x OSS's `/query` API accepts `db`, `q`, and response/auth options; it does not have a bind `params` object like 2.x Flux API or native 3 Core. Keep query templates fixed, allowlist identifiers/categorical values, validate numbers and times, and never accept raw user queries.

### Exercise 4 — Can a Parameter Substitute a Table Name in Core SQL?

Query:

```sql
SELECT * FROM $table WHERE site = $site
```

**Answer:** `$site` can be a value inside the `WHERE` predicate, but `$table` is not a supported parameter slot for identifiers. Table names must come from an allowlist and be placed into a fixed query template.

### Exercise 5 — Choosing the Right Approach

| Requirement | Approach |
|---|---|
| User selects a site | Parameter binding for the `site` value. |
| User enters a temperature threshold | Parse as number, validate range, then pass as parameter. |
| User selects a measurement | Allowlist mapping. |
| User picks `AVG` or `MAX` | Allowlist function/template. |
| User enters start/end date | Parse timezone-aware datetimes, cap range, pass as parameters if endpoint supports them. |
| User submits an entire query | Reject in ordinary app APIs; provide a separate admin console only if truly needed. |

### Exercise 6 — Debugging an Error in v3 Core

A SQL query uses `WHERE site = $site GROUP BY $tag`, and the request includes both `site` and `tag` in `params`. Why does only one placeholder work properly?

**Answer:** Core parameterization currently supports predicates in `WHERE` only. `GROUP BY` expects an identifier/structure and cannot be substituted with a data parameter. Use allowlist mapping to fixed templates such as `GROUP BY site` or `GROUP BY device_id`.

## 15. Pre-Production Checklist for Query APIs

- [ ] Identified exact InfluxDB version and endpoint.
- [ ] Distinguished HTTP parameters from query-language parameters.
- [ ] Query templates are server-owned; clients do not send raw queries.
- [ ] InfluxDB 1.x uses allowlists/validation because the v1 InfluxQL API lacks bind params.
- [ ] InfluxDB 2.x Flux API uses `params` in JSON body when appropriate.
- [ ] InfluxDB 3 Core binds parameters only inside `WHERE` predicates.
- [ ] Tables/measurements/fields/functions/sorts/groups/intervals come from allowlists.
- [ ] String/numeric/time inputs undergo type, range, and timezone validation.
- [ ] URL encoding and JSON serialization use standard libraries.
- [ ] Token is in the `Authorization` header with least-privilege read scope.
- [ ] Time range, result size, concurrency, and timeouts are bounded.
- [ ] Tested quotes, Unicode, URL special characters, missing keys, and injection payloads.
- [ ] Query template remains unchanged when only parameter values change.
- [ ] Error responses are handled and logs do not leak tokens or sensitive data.
- [ ] Verified behavior on the exact deployed InfluxDB release.

## 16. Conclusion

An HTTP request having parameters does not mean the query itself is parameterized. `db`, `org`, `bucket`, and `q` are HTTP parameters; `params` in 2.x Flux or `$name` placeholders in 3 Core are the actual mechanisms separating values from query syntax where supported by the engine. URL encoding and JSON encoding only ensure data traverses HTTP cleanly and do not prevent injection on their own.

Implementation depends on version: InfluxDB 1.x needs fixed query templates with allowlists/validation; InfluxDB 2.x OSS can pass `params` in the Flux API; InfluxDB 3 Core can parameterize SQL/InfluxQL within `WHERE` predicates, while identifiers and structural clauses must still be controlled. **Never accept raw queries from end users, never concatenate arbitrary identifiers, and always bound query scope.**

## Official References

1. InfluxDB 1.x OSS — *Query HTTP API*, GET/POST and HTTP query parameters: https://docs.influxdata.com/influxdb/v1/api/query/
2. InfluxDB 1.x OSS — *InfluxQL reference*, identifier and string literal escaping: https://docs.influxdata.com/influxdb/v1/query_language/spec/
3. InfluxDB 1.x OSS — *Frequently asked questions*, identifier and string value quoting rules: https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/
4. InfluxDB 2.x OSS — *Query API*, Flux `params` body and `extern` limit: https://docs.influxdata.com/influxdb/v2/api/query/
5. InfluxDB 3 Core — *Use parameterized queries with SQL*: https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/
6. InfluxDB 3 Core — *Use parameterized queries with InfluxQL*, HTTP API and `WHERE` predicates: https://docs.influxdata.com/influxdb3/core/query-data/influxql/parameterized-queries/
7. InfluxDB 3 Core — *Use the HTTP query API*, GET/POST, `q`, `db`, `params`, and response formats: https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/
8. OWASP — *SQL Injection Prevention Cheat Sheet*, principles of parameterized queries and allowlisting: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
