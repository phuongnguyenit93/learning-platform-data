# Parameterized Queries, Resource Allowlists, and Input Limits

> **Chapter:** Security. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how to build safe queries when an application accepts filters from users or devices: keeping the query structure fixed, binding values when the API supports it, using allowlists for identifiers and structural choices, validating input limits, and restricting access permissions at the database/bucket level. Parameterization behavior differs significantly across InfluxDB 1.x, 2.x, and 3.x.

## 1. Objectives and Scope

A dashboard may let operators choose a host, measurement, field, time range, grouping, and sort order. If the backend concatenates those strings directly into InfluxQL, Flux, or SQL, user input can alter the query structure. The consequence is not merely a syntax error: the query may read outside the intended scope, consume excessive resources, or execute unintended statements if the endpoint and account permit it.

After this lesson, learners will be able to:

1. Distinguish query parameters from query values and identifiers.
2. Choose the right parameterization mechanism for InfluxDB 1.x InfluxQL, InfluxDB 2.x Flux, and InfluxDB 3 SQL/InfluxQL.
3. Use allowlists for databases, buckets, measurements, fields, tag keys, aggregate functions, and sort directions.
4. Validate types, lengths, time ranges, filter counts, and result limits.
5. Design application APIs that accept structured filters rather than raw queries.
6. Combine parameterization with authorization, tenant isolation, and least privilege.
7. Recognize regex filters, wildcards, unbounded queries, and multi-statements as surfaces requiring control.
8. Test query builders against malicious payloads and boundary inputs.

**Version scope:** InfluxQL 1.x examples use HTTP `/query`; Flux 2.x uses `/api/v2/query`; SQL/InfluxQL 3.x uses `/api/v3/query_sql` or `/api/v3/query_influxql` and the `influxdb3-java` Java client. Do not assume relational database JDBC `PreparedStatement` automatically applies to every InfluxDB API.

## 2. Why Is Query String Concatenation Dangerous?

Suppose an application has a fixed query:

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE "host" = 'api-01'
  AND time >= now() - 1h
~~~

If the backend directly concatenates the `host` value:

~~~java
String query =
    "SELECT mean(\"usage_idle\") FROM \"cpu\" " +
    "WHERE \"host\" = '" + request.getHost() + "' " +
    "AND time >= now() - 1h";
~~~

The application has allowed user data to become part of the query syntax. A value containing quotes, operators, comments, or statement separators can alter conditions or inject extra syntax. The problem is not solved merely by switching GET to POST or URL-encoding the string.

Example payload intended to break out of the literal:

~~~text
api-01' OR '1'='1
~~~

Or attempting to inject a statement:

~~~text
api-01'; DROP DATABASE metrics; --
~~~

Exact execution capability depends on query language, endpoint, user privileges, and parser. However, the design principle stays constant: clients send only filter values; the backend retains full control over query structure.

### 2.1. Separating Three Layers

| Layer | Examples | Control |
| --- | --- | --- |
| Query structure | `SELECT`, `FROM`, `WHERE`, `GROUP BY` | Templates owned by the application |
| Data values | `host`, `room`, temperature threshold, timestamp | Bind parameters when supported; otherwise validate by dialect rules and allowlists |
| Identifiers/dynamic structure | database, bucket, measurement, field, tag key, sort direction | Map public choices to application constants/allowlists |

Parameter binding protects data values from becoming syntax. It does not by itself grant access permissions and usually cannot substitute table names, column names, or query keywords.

## 3. Choosing Mechanisms by InfluxDB Generation

| Version | Common Query Language | Parameterization | Key Security Rules |
| --- | --- | --- | --- |
| InfluxDB 1.x | InfluxQL via `/query` | Standard HTTP API accepts query string `q`; no equivalent `params` binding object in the v1 API | Keep fixed templates; allowlist identifiers and finite-domain filter values; never accept raw InfluxQL |
| InfluxDB 2.x | Flux via `/api/v2/query`; InfluxQL via compatibility `/query` | Flux API supports a `params` object in request body; InfluxQL compatibility lacks Flux's `params` mechanism | Use Flux `params` record for values; allowlist bucket/measurement/field and structural options |
| InfluxDB 3.x | SQL or InfluxQL via `/api/v3/query_sql`, `/api/v3/query_influxql` | Named parameters `$name`, supported only inside `WHERE` predicates | Bind values in `WHERE`; allowlist identifiers, `SELECT`, `GROUP BY`, functions, and durations |

Never infer that because a client supports query parameters on one version, the exact same syntax works on another. Verify the exact server version, endpoint, and client version in your project.

## 4. InfluxDB 1.x: InfluxQL and HTTP `/query`

### 4.1. API Accepts an InfluxQL String

InfluxDB 1.x executes InfluxQL through the HTTP `/query` endpoint. Requests include `db` and `q`; `q` is query text. The v1 API does not define a separate `params` object to bind values like Flux v2 or SQL/InfluxQL v3.

Example read request:

~~~bash
curl --get "http://influxdb:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT mean(\"usage_idle\") FROM \"cpu\" WHERE time > now() - 1h"
~~~

`--data-urlencode` protects how the string is transmitted over a URL. It does not separate query syntax from input data. If `q` was built by concatenating untrusted data, URL encoding does not prevent injection.

### 4.2. GET and POST Do Not Replace Parameterization

In InfluxDB 1.x:

- `GET` is for read queries such as `SELECT` and `SHOW`, excluding `SELECT INTO`.
- `POST` is used for write operations or administrative statements such as `CREATE`, `DROP`, `ALTER`.
- The API accepts `q` as a query string; a `POST` form body only changes where the string is sent.

Therefore, application endpoints for dashboards should construct permitted `SELECT` queries themselves. Never accept a verbatim `q` from the browser and forward it to `/query`.

### 4.3. Allowlists for Identifiers

InfluxQL distinguishes identifiers from string literals:

- Identifiers such as database, retention policy, measurement, tag key, and field key are double-quoted when needed.
- String values such as tag values are single-quoted.
- Regexes can appear in measurements, field/tag keys, and string values in certain positions.

You cannot use a bound value as a measurement or field name. Map public selections to fixed identifiers:

~~~java
enum MetricView {
    CPU("cpu", "usage_idle"),
    MEMORY("mem", "used_percent");

    private final String measurement;
    private final String field;

    MetricView(String measurement, String field) {
        this.measurement = measurement;
        this.field = field;
    }

    String measurement() { return measurement; }
    String field() { return field; }
}
~~~

Clients send only codes such as `CPU` or `MEMORY`. The backend converts that code into a `MetricView`; never accept arbitrary measurement or field names.

### 4.4. Allowlisting Tag Values in InfluxDB 1.x

Because the v1 API lacks bind parameters, a dashboard application should select tag values from a known set or a list sourced from an application-controlled catalog. For example, allowing only specific hosts:

~~~java
static String resolveHost(String requestedHost) {
    switch (requestedHost) {
        case "api-01":
            return "api-01";
        case "api-02":
            return "api-02";
        case "worker-01":
            return "worker-01";
        default:
            throw new IllegalArgumentException("Unsupported host");
    }
}
~~~

After resolving, the query builder consumes only the canonical value returned by the application:

~~~java
MetricView metric = MetricView.CPU;
String host = resolveHost(request.getHost());

String query =
    "SELECT mean(\"" + metric.field() + "\") " +
    "FROM \"" + metric.measurement() + "\" " +
    "WHERE \"host\" = '" + host + "' " +
    "AND time > now() - 1h";
~~~

This concatenation is safe only under the assumption that measurement/field come from an in-code enum and `host` has been resolved to an allowlisted value with fixed character form. Never replace `resolveHost()` with a function returning the raw request string.

If business logic strictly requires querying free-form string tags with no finite allowlist, InfluxDB 1.x forces the application to handle literals according to exact InfluxQL escaping rules and test against the parser/server version. That approach is more error-prone than parameter binding; consider moving read endpoints to Flux v2 or query API v3 with parameter support.

## 5. InfluxDB 2.x: Flux `params` via `/api/v2/query`

### 5.1. `params` Is a Flux Record

InfluxDB 2.x `/api/v2/query` accepts a JSON body containing:

- `query`: the Flux program owned by the application.
- `type`: `flux`.
- `params`: an object of key/value pairs.

The server injects the `params` object into Flux as a record named `params`. The query references fields via `params.bucket`, `params.host`, or bracket notation. This is a typed variable-passing mechanism into Flux, not client-side query string concatenation.

### 5.2. Parameterized Flux Example

Query template:

~~~flux
from(bucket: params.bucket)
    |> range(start: duration(v: params.range))
    |> filter(fn: (r) => r._measurement == params.measurement)
    |> filter(fn: (r) => r.host == params.host)
    |> filter(fn: (r) => r._field == "usage_idle")
~~~

Request body:

~~~json
{
  "type": "flux",
  "query": "from(bucket: params.bucket) |> range(start: duration(v: params.range)) |> filter(fn: (r) => r._measurement == params.measurement) |> filter(fn: (r) => r.host == params.host) |> filter(fn: (r) => r._field == \"usage_idle\")",
  "params": {
    "bucket": "metrics-prod",
    "range": "-1h",
    "measurement": "cpu",
    "host": "api-01"
  }
}
~~~

HTTP:

~~~bash
curl --request POST "http://influxdb:8086/api/v2/query?org=platform" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/csv" \
  --data-binary @query.json
~~~

In this example, `bucket`, `measurement`, and `host` are data passed via `params`. However, the application must still allowlist `bucket`/`measurement` and validate `host` against the permitted user/tenant. Parameterization prevents variable values from becoming Flux syntax; it does not determine whether the caller is allowed to see that bucket or host.

### 5.3. Limitations of Flux `params`

- When using `params`, the request cannot simultaneously use `extern`.
- The Flux query must reference variables in the `params` record; never concatenate values into the query text.
- Data types and conversions must match Flux functions. For instance, duration strings must be converted via `duration(v: params.range)` before passing to `range()`.
- Do not use `params` to substitute function names, operators, keywords, or Flux code fragments.
- If using InfluxDB 2.x's InfluxQL compatibility endpoint, Flux `params` syntax does not apply; those are two distinct query APIs.

## 6. InfluxDB 3.x: SQL and InfluxQL Parameterized Queries

### 6.1. Named Parameters in `WHERE`

InfluxDB 3 supports named parameters with `$name` syntax inside `WHERE` predicate expressions. The server receives the query text and parameter object separately, then parses the query using values of supported types.

Example:

~~~sql
SELECT time, room, temp
FROM home
WHERE time >= $min_time
  AND room = $room
  AND temp >= $min_temp
~~~

Parameters object:

~~~json
{
  "min_time": "2026-12-07T00:00:00Z",
  "room": "Kitchen",
  "min_temp": 22.0
}
~~~

Parameter types documented for InfluxDB 3 include:

| Type | Example | Notes |
| --- | --- | --- |
| Null | `null` | Absent/null value per query semantics |
| Boolean | `true`, `false` | Do not pass string `"true"` if predicate expects boolean |
| Signed integer | `-12` | Int64 |
| Unsigned integer | `1234` | UInt64 |
| Double | `22.5` | Float64 |
| String | `"Kitchen"` | Used for tag/string predicates |

To parameterize a time bound, pass the timestamp literal as a string in a time format accepted by the server.

### 6.2. Sending Queries via HTTP API

InfluxDB 3 Core has `/api/v3/query_sql` and `/api/v3/query_influxql` endpoints. The SQL request body can include `db`, `q`, and `params`:

~~~bash
curl --request POST "http://influxdb3:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary '{
    "db": "sensors",
    "q": "SELECT time, room, temp FROM home WHERE time >= $min_time AND room = $room AND temp >= $min_temp",
    "params": {
      "min_time": "2026-12-07T00:00:00Z",
      "room": "Kitchen",
      "min_temp": 22.0
    }
  }'
~~~

The request uses a Bearer token and specific database. In real applications, serialize JSON with a JSON library; never assemble request bodies by string concatenation.

### 6.3. InfluxDB 3 Java Client

The `influxdb3-java` Java client supports query overloads accepting a parameter map. The example below uses Java 17+:

~~~java
import java.util.Map;
import java.util.stream.Stream;

import com.influxdb.v3.client.InfluxDBClient;

String sql =
    "SELECT time, room, temp " +
    "FROM home " +
    "WHERE room = $room AND temp >= $min_temp";

try (InfluxDBClient client =
         InfluxDBClient.getInstance(host, token.toCharArray(), "sensors")) {
    try (Stream<Object[]> rows = client.query(
        sql,
        Map.of("room", "Kitchen", "min_temp", 22.0)
    )) {
        rows.forEach(row -> {
            // Process the returned row.
        });
    }
}
~~~

Keep the SQL template fixed; pass `room` and `min_temp` separately. Parameter support in `influxdb3-java` does not mean every client using Flight SQL/JDBC supports the same feature.

### 6.4. Where Parameters Are Not Supported

InfluxDB 3 supports parameters only in `WHERE` predicate expressions. Do not use parameters to substitute:

- Database, table/measurement, field, or tag key names.
- Column lists in `SELECT`.
- Identifiers in `GROUP BY`.
- Function names or function arguments such as `avg($temp)`.
- Duration literals such as `INTERVAL $minutes`.
- Keywords or sort directions `ASC`/`DESC`.

Invalid intent example:

~~~sql
SELECT $field
FROM $measurement
WHERE time > now() - INTERVAL $duration
GROUP BY $tag_key
~~~

Instead, use an allowlist to select one of the application-defined query templates. InfluxDB 3 documentation also states that parameterized queries are not yet supported in Flight SQL or Flight SQL clients; do not assume every client can bind parameters.

## 7. Allowlists for Resources and Identifiers

### 7.1. What Should Be Allowlisted

The following values directly affect query structure or resource scope:

- Database or bucket.
- Measurement/table.
- Field keys and tag keys.
- Aggregate/selector functions such as `mean`, `max`, `min`, `count`.
- Group-by dimensions.
- Sort direction.
- Visualization type or query mode.
- Application-defined set of regex patterns, if regex is genuinely required.

Never let clients submit identifier strings and splice them straight into queries. Use stable API codes—such as `cpu`, `memory`, `temperature`—and map them to internal identifiers.

### 7.2. Enum and Map Allowlists

~~~java
enum MetricDefinition {
    CPU_IDLE("cpu", "usage_idle"),
    CPU_USER("cpu", "usage_user"),
    MEMORY_USED("mem", "used_percent"),
    TEMPERATURE("environment", "temperature");

    final String measurement;
    final String field;

    MetricDefinition(String measurement, String field) {
        this.measurement = measurement;
        this.field = field;
    }
}

enum SortOrder {
    ASC("ASC"),
    DESC("DESC");

    final String sql;

    SortOrder(String sql) {
        this.sql = sql;
    }
}
~~~

The backend parses enum codes; if a code does not exist, return HTTP 400. Never fall back to the raw request value.

### 7.3. Resource Allowlists Still Need Authorization

Allowlists answer "does the application support this type of resource?". Authorization answers "does the current user have permission to access this resource?".

Examples:

- `cpu` is an allowed measurement in the application.
- `api-01` is an existing host.
- Yet a user in tenant A must not query a host belonging to tenant B.

Obtain tenant identity from the authenticated session/JWT, verify membership on the backend, and bind tenant/host into the query. Never trust a `tenant_id` sent by the browser merely because it passes an allowlist.

## 8. Input Limits by Data Type

Parameter binding protects syntax, yet a valid value can still produce a very expensive query or return excessive data. Every filter needs both type validation and business limits.

### 8.1. Time Range

- Parse timestamps with a date/time library; never concatenate date strings manually.
- Verify `start < stop`.
- Limit maximum lookback per report type.
- Disallow end timestamps beyond current time outside a defined small clock skew.
- Select time range presets via enum if the UI only needs standard windows.

Example policy for an operations dashboard (numbers represent application policy, not InfluxDB default limits):

| Mode | Allowed Window |
| --- | --- |
| Live | Last 15 minutes |
| Short | Up to 6 hours |
| Daily | Up to 24 hours |
| Historical | Up to 30 days, only for appropriate roles |

### 8.2. Limit and Pagination

- Parse `limit` as an integer.
- Enforce minimum and maximum bounds, e.g., 1–1,000 rows.
- Reject `LIMIT -1`, negative numbers, or overflow values.
- Do not let clients control `SLIMIT`, `SOFFSET`, or unbounded wildcards unless required.
- Prefer pagination/cursors or time-window segmentation suited to the query engine.

### 8.3. Numeric Thresholds

- Parse into the right numeric type (`long`, `double`, `BigDecimal` depending on field).
- Reject `NaN` and `Infinity`.
- Check domain min/max bounds, e.g., sensor temperatures, CPU percentages, or byte counts.
- Never accept operators like `>`, `<`, `OR` from requests; pick fixed comparators per API action.

### 8.4. Filter Lists

- Cap the number of host/room/device IDs in one request.
- Deduplicate and validate every element.
- Reject empty lists if they could drop a filter from the query.
- Never expand an arbitrary-length list into a huge `IN (...)` clause or large regex.

### 8.5. Regex and Wildcards

InfluxQL supports regexes in certain positions such as measurements, field/tag keys, and string values. Regexes are flexible yet can be much costlier than equality filters. For typical dashboards:

- Prefer `host = 'api-01'` over regexes.
- Never accept raw user regexes without an explicit product requirement.
- If patterns are needed, provide backend-defined presets.
- Cap pattern length and pattern count.
- Never allow users to expand `FROM /.../` or `SELECT /.../` arbitrarily.

## 9. Application API Design: Accept Filters, Not Raw Queries

### 9.1. Structured Request DTO

A dashboard API should accept typed payloads:

~~~json
{
  "metric": "CPU_IDLE",
  "host": "api-01",
  "range": "LAST_1_HOUR",
  "aggregation": "MEAN",
  "interval": "30_SECONDS",
  "sort": "DESC",
  "limit": 500
}
~~~

The backend maps each code to enums/configuration:

- `metric` → allowlisted measurement + field.
- `host` → host the user is permitted to access.
- `range` → allowed time window.
- `aggregation` → a fixed aggregate function.
- `interval` → duration preset.
- `sort` → `ASC` or `DESC` from enum.
- `limit` → clamped integer.

The client never submits `query`, `whereClause`, `groupBy`, or free-form Flux/InfluxQL fragments.

### 9.2. Backend Processing Flow

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Parse typed DTO]
    B --> C[Validate type, length, range]
    C --> D[Resolve metric and dimensions from allowlist]
    D --> E[Authorize tenant and resource access]
    E --> F[Select fixed query template]
    F --> G[Bind supported values]
    G --> H[Execute with read-only credentials]
    H --> I[Apply result/timeout limits]
    I --> J[Return normalized response]
    C -->|invalid| X[400 Bad Request]
    E -->|denied| Y[403 Forbidden]
~~~

Each step has a distinct responsibility. Never skip authorization merely because DTO validation succeeded.

## 10. Safe Query Builder for InfluxDB 1.x

Because InfluxQL v1 has no equivalent bind-parameter API, the query builder must rely on fixed templates and strict allowlists. Example:

~~~java
enum Window {
    FIFTEEN_MINUTES("15m"),
    ONE_HOUR("1h"),
    SIX_HOURS("6h");

    final String influxDuration;

    Window(String influxDuration) {
        this.influxDuration = influxDuration;
    }
}

String buildCpuQuery(
    MetricView metric,
    String requestedHost,
    Window window
) {
    String host = resolveHost(requestedHost);

    return "SELECT mean(\"" + metric.field() + "\") " +
        "FROM \"" + metric.measurement() + "\" " +
        "WHERE \"host\" = '" + host + "' " +
        "AND time > now() - " + window.influxDuration +
        " GROUP BY time(30s), \"host\" fill(null)";
}
~~~

Safety conditions of this builder:

1. `MetricView` can only be instantiated from an in-code enum.
2. `resolveHost()` returns only one of the canonical allowlisted values with fixed character form.
3. `Window` returns only fixed duration literals—never `Duration.toString()` or raw request strings.
4. `time(30s)` is application configuration, never taken from arbitrary strings.
5. Queries are strictly `SELECT`, never accepting statements from clients.

If more intervals are needed, add enum values like `TEN_SECONDS`, `THIRTY_SECONDS`, `FIVE_MINUTES`; never splice unvalidated duration strings into queries.

## 11. Safe Query Builder for Flux 2.x

With Flux `params`, the query template remains fixed:

~~~flux
from(bucket: params.bucket)
    |> range(start: duration(v: params.range))
    |> filter(fn: (r) => r._measurement == params.measurement)
    |> filter(fn: (r) => r.host == params.host)
    |> filter(fn: (r) => r._field == params.field)
    |> aggregateWindow(every: duration(v: params.window), fn: mean, createEmpty: false)
~~~

Backend:

1. Resolve `bucket` from allowlist and authorization.
2. Resolve `measurement`/`field` from enum.
3. Validate `host` against tenant.
4. Pick `range`/`window` from enum or a bounded duration parser.
5. Serialize `params` to JSON.
6. Send the fixed query template to `/api/v2/query`.

Never build Flux source strings from `request.getBucket()` or `request.getMeasurement()`. Even though Flux `params` allows dynamic values, resource lists and access permissions remain backend-controlled.

## 12. Safe Query Builder for InfluxDB 3

### 12.1. Binding Values in `WHERE`

SQL example:

~~~sql
SELECT time, room, temp
FROM home
WHERE time >= $start_time
  AND time < $stop_time
  AND room = $room
  AND temp >= $min_temp
ORDER BY time DESC
LIMIT 500
~~~

In the example:

- `start_time`, `stop_time`, `room`, `min_temp` are parameter values.
- `home`, `time`, `room`, `temp`, `DESC`, and `500` belong to query structure controlled by the backend.
- To choose a different table, select from separate templates/allowlists.
- To choose sort direction, map an enum to `ASC`/`DESC` literals; never bind or concatenate raw requests.

### 12.2. Parameterization Does Not Replace Query Authorization

A parameterized query can still return sensitive data if a user can invoke queries against a broad database and the backend binds `room`/`tenant` unchecked from the request. Extract tenant/resource scope from the authenticated principal and enforce authorization before executing.

## 13. Authorization and Least Privilege

### 13.1. InfluxDB 1.x

When HTTP authentication is enabled, non-admin users can be granted `READ`, `WRITE`, or `ALL` per database. An application that only reads metrics should use a `READ`-only account:

~~~sql
CREATE USER "dashboard_reader" WITH PASSWORD 'LOAD_FROM_SECRET'
GRANT READ ON "metrics" TO "dashboard_reader"
SHOW GRANTS FOR "dashboard_reader"
~~~

Never use an admin user for a dashboard API. Ensure authentication is enabled; if authentication is off, permissions are not enforced.

### 13.2. InfluxDB 2.x

Issue a token with read permission only on the exact buckets the application needs. Never use an All Access token just to read dashboards. Separate tokens by service and environment; revoke tokens when services no longer need access.

### 13.3. InfluxDB 3.x

InfluxDB 3 Core uses token authorization and ABAC to decide whether a token can perform an action on a specific resource. Use database-scoped tokens with required query permissions rather than admin/operator tokens for applications.

### 13.4. Application-Layer Tenant Protection

Database/bucket permissions are typically broader than a single tenant or specific host. When multiple tenants share one measurement:

- Determine tenant from the authenticated identity.
- Verify tenant membership on the backend.
- Bind tenant ID into query values.
- Prevent clients from omitting the tenant filter or switching tag keys to another dimension.
- Include tests proving tenant A cannot read tenant B's data.

## 14. Resource Limits and Protecting Query Services

Parameterization does not stop a valid yet overly broad query. Limit:

| Risk | Mitigation |
| --- | --- |
| Excessively long time range | Max lookback per role and use case |
| Unnecessary `SELECT *` | Explicit field projections |
| Too many series | Allowlist group-by dimensions; cap tag filter count |
| Broad regexes/wildcards | Equality filters; preset patterns |
| Large result sets | `LIMIT`, streaming/pagination, and response size caps |
| Slow queries | Timeouts, concurrency caps, rate limits per user/service |
| Repeated requests | Request rate limiting and appropriate dashboard caching |
| Query injection via raw queries | Never accept raw InfluxQL/Flux/SQL from clients |
| Information disclosure via errors | Return generic errors to clients; log correlation ID and internal error codes |

Set concrete thresholds based on real workloads. For instance, a dashboard might cap lookback at 24 hours and 1,000 rows, while a historical reporting endpoint has a distinct role and quota.

### 14.1. Disallowing Administrative Statements

Dashboard endpoints should execute read queries only. Never let clients control:

- `CREATE`, `DROP`, `ALTER`, `GRANT`, `REVOKE`.
- `SELECT ... INTO` if the API is not meant to write data.
- Multiple semicolon-separated statements.
- Raw `DELETE` or administrative operations.

Read-only database accounts provide defense in depth if a query builder contains a bug.

### 14.2. Response and Time Limits

- Set HTTP client connect/read timeouts.
- Cap response payload sizes.
- Use streaming if queries return many points.
- Never materialize entire histories on heap just to plot a chart.
- Cancel or abort queries when clients disconnect if supported by the API/client.
- Log query duration and row counts to detect endpoint abuse.

## 15. Common Implementation Mistakes

| Incorrect Practice | Why Unsafe | Fix |
| --- | --- | --- |
| Concatenating `request.host` into InfluxQL | Value can alter syntax | v1 uses allowlists; v2/v3 bind parameters |
| Concatenating `request.measurement` into `FROM` | Identifiers are not parameter values | Map metric codes to fixed identifiers |
| Using `?` JDBC placeholders in InfluxQL | InfluxDB APIs do not understand JDBC placeholders natively | Use each API/version's native mechanism |
| Using `$host` in InfluxQL v1 | v1 `/query` provides no bind map for this syntax | Allowlist or switch query API |
| Using `$measurement` in InfluxDB 3 | Parameters cannot substitute identifiers | Pick a query template from an allowlist |
| Binding `$duration` into `INTERVAL` | InfluxDB 3 does not support parameters in duration literals | Pick a duration preset and embed in template |
| Only URL-encoding queries | Encoding does not separate data from query syntax | Parameter binding or templates/allowlists |
| Accepting user-entered regexes | Patterns can be overly broad and resource-heavy | Equality filters or preset patterns |
| Checking only that strings lack quotes | Fails to cover all syntax/identifiers and encodings | Use binding/allowlists, type checks, and length bounds |
| Using an admin token for dashboards | Query injection has a much wider blast radius | Read-only token/user with narrow scope |
| Trusting `tenant_id` from browser | Users can tamper with tenant values | Take tenant from identity and authorize on backend |
| Allowing raw queries in the API | Clients control the entire query structure | Accept structured filter DTOs |

## 16. Query Security Testing

### 16.1. Payloads to Test

| Category | Example | Expected Outcome |
| --- | --- | --- |
| Single quote | `api-01'` | v1 rejects unless allowlisted; v2/v3 binds as data |
| Tautology | `' OR '1'='1` | Does not alter query structure |
| Statement separator | `api-01; DROP DATABASE metrics` | Rejected/bound as literal; no second statement executes |
| Unknown identifier | `cpu;DROP` | Allowlist rejects |
| Sort injection | `DESC; DROP ...` | Enum parser rejects |
| Broad regex | `.*` | Rejected unless regex is an allowed feature |
| Oversized string | Tens of KB | Blocked before querying |
| Newlines/control chars | Values with CR/LF/NUL | Rejected by validation |
| Inverted time range | `start > stop` | HTTP 400 |
| Oversized time range | Lookback exceeds policy | HTTP 400 or 403 per policy |
| Numeric overflow | Value exceeds field type/domain | Rejected |
| Another tenant | Host owned by another tenant | HTTP 403 or empty result per policy |

### 16.2. Unit Tests for Allowlists

~~~java
@Test
void rejectsUnknownMeasurement() {
    assertThrows(
        IllegalArgumentException.class,
        () -> MetricView.valueOf("CPU; DROP DATABASE metrics")
    );
}

@Test
void rejectsUnknownHost() {
    assertThrows(
        IllegalArgumentException.class,
        () -> resolveHost("api-01' OR '1'='1")
    );
}
~~~

Tests should not merely assert exceptions. Verify that the query executor is never invoked when validation or authorization fails.

### 16.3. Integration Testing

- InfluxDB 1.x: execute queries with a reader user; verify `DROP`/`DELETE` cannot run and non-allowlisted host values are rejected.
- InfluxDB 2.x: send Flux `params` containing quotes; verify the string is compared as a literal value without altering the query.
- InfluxDB 3.x: bind string/numeric/timestamp values in `WHERE`; verify identifier parameters fail and query templates stay fixed.
- All versions: verify tokens/users cannot access beyond intended databases/buckets.

### 16.4. Logging and Monitoring

Log:

- Request/correlation ID.
- Authenticated principal/service identity and tenant.
- Metric/query template code.
- Time range, limit, and execution duration.
- Validation/authorization outcomes and error codes.

Never log tokens, passwords, `Authorization` headers, or sensitive raw payloads. If logging queries for debugging, log template IDs and redacted parameter metadata rather than private values.

## 17. Lab: Building a Secure Metrics Dashboard API

### Step 1. Define the Contract

Create a request DTO with `metric`, `host`, `range`, `aggregation`, `interval`, and `limit`. Include no `query` or `whereClause` fields.

### Step 2. Create Allowlists

Define enums for measurement/field, range, aggregation, interval, and sort order. Build the per-tenant allowed host list.

### Step 3. Validate Inputs

Reject unknown metrics, out-of-tenant hosts, excessive ranges, negative limits, unlisted intervals, and out-of-domain numeric values.

### Step 4. Choose the Query Strategy

- If using InfluxDB 1.x, build queries from fixed templates and allowlists.
- If using InfluxDB 2.x, keep the Flux script fixed and pass values via `params`.
- If using InfluxDB 3.x, use `$parameters` in `WHERE` and allowlist identifiers.

### Step 5. Grant Read-Only Permissions

Create a dedicated user/token for the dashboard with read access only on the target database/bucket. Never use administrative credentials.

### Step 6. Test Attack Payloads

Test strings with quotes, semicolons, regexes, unknown identifiers, overly long time ranges, and foreign tenant IDs. Verify requests are rejected or values are bound verbatim.

### Step 7. Measure Operational Limits

Run queries across the maximum permitted time range; measure duration, row counts, and response sizes. Set appropriate timeouts/rate limits.

### Completion Criteria

- Never accept raw queries from clients.
- Identifiers originate solely from allowlists.
- Values use parameter binding where supported by the API.
- InfluxDB 1.x fallback uses only fixed templates and allowlisted values.
- Inputs enforce type, length, time range, and result count limits.
- Tenant authorization is checked server-side.
- Database credentials hold minimum read permissions.
- Test suite proves injection payloads cannot alter query structure.

## 18. Pre-Production Checklist

- [ ] Identified the exact InfluxDB version and query endpoint.
- [ ] InfluxDB 1.x does not assume bind parameters exist in `/query`.
- [ ] InfluxDB 2.x Flux uses the `params` record rather than string concatenation.
- [ ] InfluxDB 3.x uses `$parameters` only inside `WHERE` predicates.
- [ ] Parameters are never used to replace database/table/measurement/field/tag keys.
- [ ] Identifiers and sort directions come from allowlists.
- [ ] Raw InfluxQL, Flux, or SQL is never accepted from browsers.
- [ ] Time ranges, intervals, limits, and numeric values are bounded.
- [ ] Regexes/wildcards are disabled or use controlled presets only.
- [ ] Tenant identity is derived from the authenticated principal.
- [ ] Authorization checks resource access before executing queries.
- [ ] Using a read-only user/token scoped to the minimum database/bucket.
- [ ] Authentication is enabled on InfluxDB 1.x.
- [ ] Tokens/secrets never appear in source code or logs.
- [ ] Queries enforce timeouts, concurrency caps, and response size limits.
- [ ] Unit tests cover allowlists and integration tests cover each server version.
- [ ] Tested quote, semicolon, regex, identifier injection, and tenant escape payloads.
- [ ] Log redacted query template IDs/metadata, never secrets/raw private values.

## 19. Self-Check Questions

1. **What does parameterization solve?** Separates data values from query syntax so inputs cannot become executable query code.
2. **Does parameterization replace authorization?** No; users can still query resources permitted to the token if the backend skips permission checks.
3. **Does InfluxDB 1.x `/query` have a standard `params` object?** No; the API takes a query string `q`.
4. **Does URL-encoding `q` prevent injection?** No; it only encodes HTTP transport.
5. **How does InfluxDB 2.x Flux pass `params`?** Sends a `params` object in the `/api/v2/query` body; Flux accesses it via the `params` record.
6. **Can `extern` be used simultaneously with Flux `params`?** No.
7. **What placeholder syntax does InfluxDB 3 use?** Named parameters of the form `$name`.
8. **Where does InfluxDB 3 allow parameters?** Inside `WHERE` predicate expressions.
9. **Why shouldn't measurements or fields be passed via parameters?** They are identifiers/query structure, not data values.
10. **Why must sort direction be allowlisted?** `ASC`/`DESC` is query syntax, not a data value.
11. **What risks do regexes pose?** They can make queries much more expensive and widen matching scope unexpectedly.
12. **Why shouldn't dashboard users rely on an admin token?** Query builder bugs would have wider data/administrative impact.
13. **Where should tenant ID come from?** From the authenticated identity/session after checking permissions.
14. **If input passes validation, is string concatenation safe?** Validation complements binding/allowlists; it does not replace them.
15. **Does InfluxDB 3 Flight SQL support parameterized queries?** Current documentation states Flight SQL clients do not support this feature; verify per specific client/API.

## 20. Official References

- [InfluxDB 1.x — Query API](https://docs.influxdata.com/influxdb/v1/api/query/): `/query` endpoint, `db` and `q` parameters, GET/POST behavior.
- [InfluxDB 1.x — InfluxQL specification](https://docs.influxdata.com/influxdb/v1/query_language/spec/): identifiers, string literals, regexes, and grammar.
- [InfluxDB 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): single-quote/double-quote rules for values and identifiers.
- [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/): `READ`/`WRITE`/`ALL` per database.
- [InfluxDB OSS 2.x — Query API](https://docs.influxdata.com/influxdb/v2/api/query/): Flux query `params` object, record access, and `extern` limitation.
- [InfluxDB 2.x — Query with the API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/): request format for `/api/v2/query`.
- [InfluxDB 3 Core — Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): `$parameter`, data types, `WHERE`-only scope, and client limitations.
- [InfluxDB 3 Core — Parameterized InfluxQL queries](https://docs.influxdata.com/influxdb3/core/query-data/influxql/parameterized-queries/): parameterized InfluxQL and unsupported positions.
- [InfluxDB 3 Core — Query data API](https://docs.influxdata.com/influxdb3/core/api/query-data/): `/api/v3/query_sql`, `/api/v3/query_influxql`, and `params`.
- [InfluxDB 3 Java client](https://github.com/InfluxCommunity/influxdb3-java): query overloads accepting parameter maps.
- [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/): ABAC, token subjects, actions, and resources.
- [InfluxDB 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/security/tokens/): per-bucket token read/write scope.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries, identifier allowlists, and input validation.

**Key takeaway:** Safe queries begin with application-controlled templates. Bind all values on APIs that support binding; for identifiers and dynamic structures, use allowlists; enforce bounds on time, size, and complexity; and finally apply authorization and least privilege. InfluxDB 1.x, 2.x, and 3.x have distinct parameterization mechanisms, so always choose based on the exact query endpoint and client version.
