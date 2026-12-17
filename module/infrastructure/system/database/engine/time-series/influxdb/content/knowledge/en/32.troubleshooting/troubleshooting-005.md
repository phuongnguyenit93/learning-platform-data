# Write Succeeded Yet Data Is Missing: Destination, Filters, and Visibility

> **Chapter:** Troubleshooting  
> **Scope:** Diagnosing cases where an application, client, or Telegraf reports a successful write, yet queries, Data Explorer, or dashboards display no points. This runbook applies to InfluxDB OSS/Enterprise 1.x, InfluxDB OSS 2.x, and InfluxDB 3 Core/Enterprise; generation-specific endpoints and rules are separated clearly.
>
> **Target outcomes:** Verify the right server and database/bucket; interpret HTTP responses; inspect timestamp precision, Line Protocol, schema, and duplicate points; run raw queries in the right language; eliminate filter, retention, and time range mismatches; check Telegraf output routing; identify which layer hides the data.

## 1. Understand What “Write Succeeded” Actually Means

When a system reports a write succeeded, it may only mean:
- The client sent the request without a connection error.
- The HTTP server returned a success code.
- Telegraf received the metric from an input plugin.
- The metric was placed into the output plugin's buffer.
- Some lines in the batch were written while others were rejected.
- Data was written to a different database/bucket than the one queried.
- Data was written, but its timestamp falls outside the dashboard's time range.

These states are not equivalent. You must identify the exact final step that has been verified.

### 1.1. Data Pipeline to Verify

~~~text
Application / Sensor / Telegraf input
                 |
                 v
       Metric + tags + fields
                 |
                 v
       Telegraf processors/filters
                 |
                 v
       Telegraf output buffer
                 |
                 v
        HTTP write endpoint
                 |
                 v
     Database / Bucket / RP
                 |
                 v
        Stored time-series data
                 |
                 v
       Query + time/filter logic
                 |
                 v
       Explorer / Dashboard / Panel
~~~

If querying the database directly returns points, the fault lies in the query or UI. If direct queries return no points, continue checking the write destination, response, timestamp, schema, and retention.

### 1.2. Isolation Order

1. Record host, port, version, endpoint, and request time.
2. Identify target database/bucket/organization/retention policy.
3. Read HTTP status and response body.
4. Check timestamp and precision.
5. Query raw data with a wide time range and minimal filters.
6. Narrow down one filter at a time.
7. Check retention, duplicate points, and field types.
8. Check Telegraf output routing/buffers.
9. Finally, check dashboard variables, time picker, refresh, and read permissions.

Do not change multiple components simultaneously. Test one hypothesis at a time so you know which condition makes points appear.

---

## 2. Confirm the Right Server and Right Destination

A request can be valid yet delivered to:
- A different host: dev, staging, or production.
- A different port behind a reverse proxy.
- A similarly named database or bucket.
- A different organization.
- A different retention policy.
- A v1/v2 compatibility endpoint on InfluxDB 3 where the client misunderstands parameter semantics.

### 2.1. Build a Source and Destination Table

| Attribute | Example | What to verify |
| --- | --- | --- |
| Server URL | `https://influx.example.internal:8086` | DNS, TLS, proxy, and port |
| Server version | InfluxDB OSS 2.x | Do not confuse v1/v2/v3 |
| Write endpoint | `/api/v2/write` | Right endpoint for target version? |
| Organization | `platform` | Right org authorized for the token? |
| Bucket/database | `telemetry` | Same one the dashboard reads? |
| Retention policy | `autogen` | Written to a different RP? |
| Measurement/table | `sensors` | Exact name and casing? |
| Timestamp precision | `s`, `ms`, `us`, `ns` | Matches payload? |
| Query language | Flux, InfluxQL, or SQL | Matches product and database? |

Do not rely on environment variable names or connection names. Record the final resolved URL after configuration resolution, including proxy, region, and path.

### 2.2. Destination Differences Across Generations

| Version | Destination concept | Common endpoint | Query data source |
| --- | --- | --- | --- |
| InfluxDB 1.x | Database + retention policy (RP) | `POST /write?db=...&rp=...` | Database/RP + measurement |
| InfluxDB 2.x | Organization + bucket | `POST /api/v2/write?org=...&bucket=...` | Bucket in Flux; InfluxQL uses DBRP mapping |
| InfluxDB 3 Core/Enterprise | Database + table | `POST /api/v3/write_lp?db=...` | Database + table in SQL/InfluxQL |
| InfluxDB 3 v1-compatible API | `db` is database; `rp` is for compatibility only | `POST /write?db=...` | Database + table |
| InfluxDB 3 v2-compatible API | `bucket` maps to database | `POST /api/v2/write?bucket=...` | Database + table |

On InfluxDB 3 Core, the `org` parameter of the v2-compatible API does not select a database; the `bucket` parameter is used as the database name. Thus, a legacy client may send `org=platform` and `bucket=telemetry`, and data is routed to database `telemetry`.

### 2.3. Inspect Target Resources

**InfluxDB 1.x**

~~~sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "metrics";
SHOW MEASUREMENTS ON "metrics";
~~~

Confirm the database and RP the application writes to. If the `rp` parameter is omitted in the v1 API, InfluxDB uses the database's default RP.

**InfluxDB 2.x**

~~~bash
influx bucket list --org "platform"
~~~

Check bucket name, ID, and retention period. If two organizations both contain a bucket named `telemetry`, queries must use the right organization/token.

**InfluxDB 3 Core**

A database contains tables; a table corresponds to a measurement in earlier generations. Select the right database when running `influxdb3 query` or API queries. Verify table names via catalog queries or Explorer appropriate for the running version.

### 2.4. Write Tokens and Read Tokens Are Separate

A write token does not necessarily have read permissions. Cases where writes succeed while dashboards show no data can happen because:
- The writer app uses token A.
- The dashboard reader uses token B.
- Token B lacks read permission on the bucket/database.
- The data source points to a different instance.
- The query API returns an auth error while the dashboard just renders an empty panel.

With InfluxDB 2.x, check read/write permissions per organization and bucket. With InfluxDB 3, check token permissions on the database. Do not use a broad admin token just to mask permission misconfigurations.

---

## 3. Read the HTTP Response: 204 Is Not 400, 422, or Timeout

Always log status codes, response bodies, request IDs if present, and request timestamps. Never log only a generic `write ok`.

### 3.1. InfluxDB 1.x and InfluxDB 2.x

| HTTP status | Common meaning | Action |
| --- | --- | --- |
| 204 No Content | Batch written successfully | Run raw query, check destination and timestamp |
| 400 Bad Request | Syntax error in Line Protocol; batch rejected | Read failing line, check escaping and field syntax |
| 401 Unauthorized | Missing/wrong token or insufficient token permissions | Check `Authorization` header and scope |
| 404 Not Found | Organization/bucket/database or resource does not exist | Verify endpoint and resource name |
| 413 Request Entity Too Large | Payload exceeds limit | Reduce batch size |
| 422 Unprocessable Entity | Batch contains rejected points due to semantic, schema, or retention errors; may be partially written | Read response body; do not assume entire batch failed |
| 500 Internal Server Error | Server-side error | Check server logs |
| 503 Service Unavailable | Server temporarily not accepting writes | Honor `Retry-After`, retry with backoff |

In InfluxDB OSS 2.x, 204 means all request data was ingested and is queryable. 422 can mean some points were written while others were rejected. The response body contains rejected point details.

Upon getting 422, save the response body and split the batch to identify which lines were rejected. If the app only logs `HTTP request failed`, it may miss the subset of data that succeeded.

### 3.2. InfluxDB 3 Core Native Write API

For endpoint `POST /api/v3/write_lp`:

| HTTP status | Meaning |
| --- | --- |
| 204 No Content | All data in the batch was written and is queryable |
| 400 Bad Request | Some or all lines rejected; default `accept_partial=true` means valid lines were still written |
| 401 Unauthorized | Missing, wrong, or insufficient header/token |
| 403 Forbidden | Access permission denied |
| 413 Request Entity Too Large | Payload too large |
| 422 Unprocessable Entity | Schema limits exceeded, e.g., count of databases/tables/columns/tag columns/fields |

Common confusion: 400 from native v3 `/api/v3/write_lp` defaults to a partial write. The response body contains rejected line details. If `accept_partial=false` is set, the server rejects the whole batch whenever any line is invalid.

### 3.3. InfluxDB 3 with v1/v2 Compatibility APIs

On InfluxDB 3 Core:
- `POST /api/v2/write` uses `bucket` as the database name and does not support partial writes. If any line fails, the entire batch is rejected; `accept_partial` is ignored.
- `POST /write` uses `db` as the database name and also does not support partial writes.
- If partial writes are needed, use native `/api/v3/write_lp` and read `accept_partial` along with the response body.

Do not apply a single 400 handling rule across all v3 endpoints. Before changing retry logic, confirm whether the request calls `/api/v3/write_lp`, `/api/v2/write`, or `/write`.

### 3.4. A Timeout Does Not Prove the Request Was Not Written

If the client times out or disconnects after sending a request:
- The server may not have received the request.
- The server may still be processing it.
- The server may have written the data while the response failed to reach the client.
- A proxy/load balancer may have timed out while the backend continued.

With InfluxDB 3 Clustered, gateway timeouts can occur after some or all data has already been ingested. Before replaying a batch, query by timestamp and tag identity to determine whether the previous request left data behind.

Retries must use backoff and jitter. If replaying with the same timestamp and tag set, understand the target version's duplicate-point semantics before assuming a rewrite will overwrite old values.

---

## 4. Check Timestamp and Precision

InfluxDB stores timestamps in UTC. Timestamps in Line Protocol are Unix epochs; the API must know the unit of that number.

For example, the same instant can be represented as:

| Precision | Example for the same instant |
| --- | --- |
| Seconds (s) | `1765101600` |
| Milliseconds (ms) | `1765101600000` |
| Microseconds (us) | `1765101600000000` |
| Nanoseconds (ns) | `1765101600000000000` |

These numbers are valid only when the request declares the matching precision.

### 4.1. Payload Precision Mismatch

Suppose a client sends:

~~~text
sensors,site=factory-a temperature=25.5 1765101600
~~~

If the request specifies `precision=ns`, the server interprets `1765101600` as nanoseconds since the Unix epoch, placing the data near 1970. The request can still be valid and written, yet dashboards viewing current time will show no points.

Conversely, sending nanoseconds while declaring `precision=s` causes the timestamp to be interpreted as seconds, which may exceed timestamp limits or land at an unintended time.

### 4.2. Default Rules by API

| API | Default precision | Supported precisions |
| --- | --- | --- |
| InfluxDB 1.x `/write` | Nanosecond (ns) | `n`, `u`, `µ`, `ms`, `s`, `m`, `h` |
| InfluxDB 2.x `/api/v2/write` | Nanosecond (ns) | `ns`, `us`, `ms`, `s` |
| InfluxDB 3 `/api/v3/write_lp` | `auto` by timestamp magnitude | `nanosecond`, `microsecond`, `millisecond`, `second`, `auto` |
| InfluxDB 3 v1/v2 compatibility APIs | Nanosecond if unspecified | Use explicit precision matching the API |

On the native v3 endpoint, auto-detection relies on timestamp magnitude. Even so, production integrations should declare precision explicitly to prevent one source sending seconds and another sending milliseconds undetected.

### 4.3. Example v2 Write with Second Precision

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=platform&bucket=telemetry&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61 1765101600'
~~~

The data point is assigned timestamp `2025-12-07T10:00:00Z`. Omitting `precision=s` causes the v2 API to assume nanoseconds by default.

### 4.4. Example v3 Write with Second Precision

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=second" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61 1765101600'
~~~

The native v3 API can also use `precision=auto`, but this example intentionally declares `second` so the request is self-describing.

### 4.5. Check Clocks and Timezones

If Line Protocol omits a timestamp, InfluxDB uses the server host's UTC time. In Telegraf, the v3 output plugin has `omit_timestamp`; when enabled, the server assigns ingestion time instead of the metric's observation timestamp.

Check:
- NTP on sensors, Telegraf hosts, and servers.
- Clock drift across machines.
- Whether timestamps were converted from local time to UTC twice.
- Whether timestamps were parsed as milliseconds but sent as seconds.
- Whether Telegraf preserves original timestamps or strips them to use ingest time.

Data is normally stored in UTC. UIs may render in the browser's timezone; an hour shift on charts does not necessarily mean wrong data.

---

## 5. Check Line Protocol and Schema

A request can reach the right server while some lines are invalid due to syntax or data type errors.

### 5.1. Structure of a Point

Line Protocol has the form:

~~~text
measurement,tag_key=tag_value field_key=field_value timestamp
~~~

In InfluxDB 3, `measurement` is called `table`; the identifying role is equivalent.

Valid example:

~~~text
sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61i,online=true 1765101600
~~~

Check:
- Is the measurement/table name exact?
- Does the tag set have the right keys/values?
- Does the field set have at least one field?
- Are string field values wrapped in double quotes?
- Do integers use the `i` suffix when integer type must be preserved?
- Are Booleans mistakenly wrapped in quotes as strings?
- Are commas, spaces, and `=` signs in names/tags escaped?
- Is the timestamp positioned properly after the field set?

### 5.2. Distinguish Tags and Fields When Querying

Given the line protocol:

~~~text
sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61i 1765101600
~~~

- `site` and `sensor_id` are tags.
- `temperature` and `humidity` are fields.
- `time` is the timestamp.
- `sensors` is the measurement/table.

If a dashboard filters `sensor_id` as a field in Flux or InfluxQL, the query may return no results. Filtering `temperature` as a tag is likewise wrong.

### 5.3. Case Sensitivity and Column Names

Measurement/table names, tag keys/values, and field keys can be case-sensitive, especially in InfluxDB 3. These names are not necessarily identical:
- `sensor_id`
- `Sensor_ID`
- `sensorId`

Compare the exact written names against the queried names. If whitespace or special characters exist, check escaping in Line Protocol and quoting in the query language.

### 5.4. Field Type Conflicts

A field can be written with conflicting types:
- Initially `temperature=25.5` is a float.
- Later the application sends `temperature="25.5"` as a string.
- Or Telegraf changes serializers/types after an upgrade.

InfluxDB 1.x/2.x enforces field types per shard; type conflicts can cause points to be rejected within shards holding the old type. InfluxDB 3 also checks data types/schemas and can reject incompatible fields.

To verify:
1. Read the response body of the failed batch.
2. Check the field key and actual data types.
3. Compare with previously written data.
4. Do not alter field types directly in production without evaluating schema migration.
5. If a new type is needed, consider a new field key or a new measurement/table per your data plan.

### 5.5. Duplicate Points Can Make New Data Appear Missing

Point identity is based on measurement/table, tag set, and timestamp. The field set does not give a point a separate identity.

Example two writes:

~~~text
sensors,site=factory-a,sensor_id=s-01 temperature=25.5 1765101600
sensors,site=factory-a,sensor_id=s-01 temperature=26.0 1765101600
~~~

In InfluxDB 1.x/2.x, field sets merge; when the same field is written again, the newly written value wins under TSM duplicate point rules.

In InfluxDB 3 Core, duplicate points also merge field sets, but when the same field is written multiple times, the retained value is not guaranteed by request order. Do not rely on the same `(table, tags, timestamp)` to overwrite current state; use unique timestamps per event/observation or an append-only pattern.

If a sensor keeps sending a fixed timestamp, `last()` queries may not show the new state as expected. Check timestamps and tag sets before concluding data was lost.

---

## 6. Run Raw Queries First, Then Apply Filters

A dashboard can show an empty panel even though data is inside the database because the query filters incorrectly:
- Wrong bucket/database.
- Wrong measurement/table.
- Wrong field.
- Wrong tag key/value.
- Wrong time range.
- Wrong grouping/aggregation.
- Wrong retention policy or DBRP mapping.
- Wrong timezone or timestamp sitting in the future/past.

### 6.1. Safe Broad Query Rule

Start with a query that:
- Selects the right data source.
- Selects the right measurement/table.
- Uses a time range wide enough to cover the expected timestamp.
- Omits tag/field filters initially.
- Limits row count to avoid oversized scans.

Once points appear, add each condition one by one and notice which condition causes the results to vanish.

### 6.2. InfluxDB 1.x: InfluxQL

Raw data check example:

~~~sql
SELECT *
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

If data exists, narrow by tags:

~~~sql
SELECT "temperature", "humidity"
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
  AND "site" = 'factory-a'
  AND "sensor_id" = 's-01'
LIMIT 20;
~~~

Tag values in InfluxQL must use single quotes. Use double quotes for identifiers/field keys. A tag filter with wrong quote styles can return zero results without producing an obvious syntax error.

Check RP:

~~~sql
SHOW RETENTION POLICIES ON "metrics";
SELECT * FROM "metrics"."autogen"."sensors"
WHERE time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

If a query omits RP, InfluxQL uses the database context's default RP. Data may have been written to a different RP.

### 6.3. InfluxDB 2.x: Flux

Start with bucket and time range:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "sensors")
    |> limit(n: 20)
~~~

Once data appears, add field and tag filters:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a" and
        r.sensor_id == "s-01",
    )
    |> keep(columns: ["_time", "_value", "site", "sensor_id"])
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

In Flux:
- `from(bucket:)` chooses the bucket.
- `range()` is required to define the time window.
- `_measurement` is the measurement.
- `_field` is the field key.
- `_value` is the value of the queried field.
- Tag columns such as `site` and `sensor_id` are filtered by tag values.

If the first query returns results while the second is empty, remove `_field`, `site`, and `sensor_id` one by one to find the mismatched condition.

### 6.4. InfluxDB 2.x: InfluxQL via DBRP Mapping

If an application or dashboard still uses InfluxQL, verify the DBRP mapping points to the right bucket. Database and retention policy names in InfluxQL do not automatically map to every bucket with a similar name.

~~~sql
SELECT *
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

If InfluxQL finds nothing while Flux against the bucket finds data, inspect DBRP mappings and database/RP context before modifying the write path.

### 6.5. InfluxDB 3 Core/Enterprise: SQL

Query the right database, table, and time:

~~~sql
SELECT *
FROM sensors
WHERE
    time >= '2025-12-07T09:00:00Z'
    AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

Then add tag filters:

~~~sql
SELECT time, site, sensor_id, temperature, humidity
FROM sensors
WHERE
    time >= '2025-12-07T09:00:00Z'
    AND time < '2025-12-07T11:00:00Z'
    AND site = 'factory-a'
    AND sensor_id = 's-01'
ORDER BY time
LIMIT 20;
~~~

In InfluxDB 3:
- The database is chosen via connection, CLI, or API.
- `FROM sensors` selects the table.
- Legacy measurements correspond to tables.
- Tags and fields are columns.
- Timestamps live in the `time` column.

Queries without a time predicate may scan huge volumes of data or hit product limits. Always use time bounds during diagnosis.

### 6.6. InfluxDB 3 Core/Enterprise: InfluxQL

InfluxDB 3 supports InfluxQL for compatible workloads, though you must verify the right database and feature support.

~~~sql
SELECT "temperature"
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
  AND "site" = 'factory-a'
LIMIT 20;
~~~

If SQL returns data while InfluxQL does not, check database/RP naming conventions and InfluxQL feature limitations on the target edition/version.

---

## 7. Check Time Range, Timezone, and Dashboard

A point can exist yet fall outside the dashboard's time picker.

### 7.1. Relative Time Ranges Can Exclude Valid Data

For instance, the dashboard shows `Last 15 minutes`, while the point was written with a timestamp:
- From yesterday.
- From a week ago.
- In the future due to wrong precision.
- In local time but interpreted as UTC.
- Using an event timestamp older than ingestion time.

Queries like `range(start: -15m)` or `time >= now() - 15m` will not return that point.

Test an absolute time range bracketing the known timestamp before using relative ranges.

### 7.2. InfluxQL Has Its Own Default Time Ranges

In InfluxQL, many `SELECT` queries without a time condition span a very wide range. However, `SELECT` with `GROUP BY time()` defaults to an upper bound of `now()`. If points lie in the future, aggregate queries will not return them until server time catches up to their timestamps.

To inspect future data, specify explicit lower and upper bounds in `WHERE`. Do not use `now()` as the upper bound when investigating future timestamps.

### 7.3. UTC and Display Timezones

InfluxDB stores timestamps in UTC. Dashboards can render them in local timezones:
- Data at 10:00 UTC displays as 17:00 in UTC+7.
- If the client already added 7 hours before sending and the dashboard converts timezones again, users see a 7-hour shift.
- Without `Z` or an explicit offset, an application parser may interpret timestamps in the local timezone.

Use RFC3339 with `Z` or an explicit offset when specifying absolute timestamps. Compare epoch values in query results rather than relying solely on browser hour labels.

### 7.4. Dashboard and Panel Filters

If raw queries return data while a panel is blank, check:
- Data source URL, organization, bucket/database.
- Dashboard time picker and timezone.
- Whether the panel query adds `site`, `host`, `environment`, or template variables.
- Whether variables hold stale or empty selections.
- Whether the panel filters a different measurement/table or field.
- Whether transformations drop rows or nulls.
- Whether the query imposes `LIMIT`, top-N, or pagination.
- Dashboard refresh interval and caching.

Open the query inspector or inspect the actual request sent by the dashboard. Do not rely solely on looking at the query editor because template variables expand dynamically at runtime.

---

## 8. Check Retention and When Data Expires

Retention can make older data unqueryable even when the original write succeeded.

### 8.1. InfluxDB 1.x

Each database has retention policies. Writes without an explicit RP use the default RP. If the RP is too short or queries target the wrong RP, points may no longer appear.

~~~sql
SHOW RETENTION POLICIES ON "metrics";
~~~

Check the default RP, duration, shard group duration, and whether measurements are written into the expected RP.

### 8.2. InfluxDB 2.x

Buckets have retention periods. The retention enforcement service periodically checks and deletes expired shard groups. Data older than the retention period can remain queryable until its shard group is deleted; do not build queries relying on data not yet being physically deleted.

~~~bash
influx bucket list --org "platform"
~~~

Compare the bucket's actual retention period against the point's timestamp.

### 8.3. InfluxDB 3 Core

Database retention is enforced at query time: points with timestamps older than the retention period are filtered from query results, even if data still exists in storage awaiting deletion.

A critical difference:
- InfluxDB 1.x/2.x: retention `0d` means infinite retention.
- InfluxDB 3 Core: retention `0d` marks data as immediately expired at query time; use `none` for infinite retention.

When migrating from v2 to v3, never copy `0d` settings blindly without checking semantics. Retention in InfluxDB 3 Core is set at database creation and cannot be changed afterward; verify the target database before migrating data.

### 8.4. Points Written with Old Timestamps

Retention is evaluated against the point's timestamp, not when the client sent the request. A request sent today carrying a two-year-old timestamp can still be treated as expired if the database/bucket retention does not allow it.

This commonly occurs when replaying historical data or importing old files.

---

## 9. Check Telegraf: Did Input Collect and Did Output Write to the Right Place?

Telegraf may collect metrics successfully while the output plugin:
- Writes to a different URL.
- Writes to a different bucket/database.
- Filters out the metric.
- Holds metrics in its buffer because writes are failing.
- Fills its buffer and drops old metrics.
- Sends to multiple outputs with separate filters.

### 9.1. Identify Output Plugin by Version

| Target | Telegraf output plugin | Key destination settings |
| --- | --- | --- |
| InfluxDB 1.x | `outputs.influxdb` | `urls`, `database`, `retention_policy`, credentials |
| InfluxDB 2.x | `outputs.influxdb_v2` | `urls`, `token`, `organization`, `bucket` |
| InfluxDB 3.x | `outputs.influxdb_v3` | `urls`, `token`, `database` |

The `outputs.influxdb_v3` plugin was introduced in Telegraf 1.38.0. On older Telegraf versions, do not assume this plugin is available.

### 9.2. Check v2 Configuration

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "LOAD_FROM_SECRET_STORE"
  organization = "platform"
  bucket = "telemetry"

  # If bucket_tag is used, that tag's value can determine the bucket.
  # bucket_tag = "destination_bucket"
~~~

If `bucket_tag` is set, metrics containing that tag are routed to the corresponding bucket instead of the default bucket. When some measurements appear while others vanish, check per-metric bucket routing.

### 9.3. Check v3 Configuration

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "LOAD_FROM_SECRET_STORE"
  database = "telemetry"

  # If database_tag is enabled, this tag chooses the database.
  # database_tag = "destination_database"

  # Keep the metric's observation timestamp.
  omit_timestamp = false

  # Sync WAL before acknowledging write.
  sync = true
~~~

If `database_tag` is configured, the metric's database can be selected from that tag. If `omit_timestamp=true`, the server assigns ingest time; semantics change from observation time to receipt time.

`sync=false` lowers latency but increases data-loss risk because Telegraf does not wait for synchronous WAL persistence to complete. Do not use it during critical data-loss troubleshooting just to make write logs appear faster.

### 9.4. Check Output Filters and Processors

Look for options:
- `namepass` / `namedrop`.
- `tagpass` / `tagdrop`.
- `fieldpass` / `fielddrop`.
- `tagexclude` / `taginclude`.
- Processors: `rename`, `regex`, `enum`, `converter`, `override`.
- `name_override`, `name_prefix`, `name_suffix`.
- Multiple output plugins active at once, each with separate filters.

A processor can rename measurements, tags, or fields. Dashboards continue querying the old name, leaving panels blank even though Telegraf wrote data under the new name.

### 9.5. Buffers and Retries

Each Telegraf output plugin has its own buffer. When a write fails, batches remain in the buffer and retry on subsequent flushes. If the buffer fills up, Telegraf can drop old metrics to make room for new ones.

Check:
- Output plugin logs.
- `metric_batch_size`.
- `flush_interval`.
- `metric_buffer_limit`.
- `buffer_strategy` if persisting buffers to disk is needed.
- Timeouts, TLS, token, and HTTP response errors.
- Whether Telegraf actually initialized the output plugin.

Successful input collection does not prove the output sent metrics to InfluxDB.

### 9.6. Run a Single Real Test Pass

In a test environment, run Telegraf with the exact config in once-mode to observe the output flush:

~~~bash
telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

Check output plugin logs and query the right database/bucket afterward. If using a secret store, ensure the Telegraf service account has permission to read the secret.

---

## 10. Distinguish “Ingested” from “Visible in Queries”

### 10.1. InfluxDB 2.x Writes Are Synchronous

In InfluxDB OSS 2.x, the response status reflects the final outcome of the write request; successfully ingested data is immediately queryable. If you receive 204 and queries still show nothing, prioritize checking:
- Wrong org/bucket.
- Timestamp precision.
- Time range.
- Measurement/field/tag filters.
- Retention.
- Duplicate point identity.

Do not wait around for several minutes assuming data simply has not flushed yet before investigating routing/query causes.

### 10.2. InfluxDB 3 Core Writes and WAL Sync

With the native v3 API, default `no_sync=false` waits for WAL synchronization before returning success. If `no_sync=true` is set, the server may respond earlier without the same durability guarantee; syntax or type conflicts can be masked.

If the CLI uses `--no-sync` or Telegraf v3 output sets `sync=false`, verify that configuration before treating a fast response as proof data is durably protected.

### 10.3. Do Not Substitute Client Logs for Verification Queries

The strongest evidence that a point is visible is:
1. Proper HTTP response from the right endpoint.
2. Direct query against the exact database/bucket.
3. Time range covering the point's timestamp.
4. Minimal filters returning the expected measurement/tag/field.
5. Querying with the same read token as the dashboard data source also returns data.

---

## 11. Duplicate Points, Retries, and Write Ordering

When a request times out, an application may retry. If the retry sends the same measurement/table, tag set, and timestamp, the server receives a point with duplicate identity.

### 11.1. InfluxDB 1.x/2.x

In TSM, duplicate points share the same measurement, tag set, and timestamp. Field sets merge; if the same field is written again, the newly written value wins under duplicate point rules.

If two clients write the same identity:
- Client A's field can be overwritten by client B's field.
- Two retried batches can produce a final value inconsistent with business event order.
- A different added field can appear on the same point, leading readers to think both events were stored separately.

### 11.2. InfluxDB 3 Core

In InfluxDB 3 Core, the same table, tag set, and timestamp still form a duplicate point. Field sets merge, yet if the same field is written multiple times, which value is retained is not guaranteed by request order. Do not rely on waiting a few seconds and rewriting the same timestamp to force the new value to win.

If state change history is needed:
- Write each event with a unique timestamp.
- Use an event ID/sequence as a tag if it is an appropriate query dimension.
- Query the latest record by time.
- Do not add a version field expecting it to alter point identity; fields are not part of identity.

### 11.3. Safe Retries

- Keep a stable timestamp for the same event across retries.
- Record event ID/sequence at the application layer for reconciliation.
- Avoid generating two distinct events with identical timestamps and tags.
- On InfluxDB 3, use an append-only pattern when every change must be preserved.
- Query existing data before replaying a batch after a timeout.
- Design idempotency at the producer layer rather than relying on overwrite semantics.

---

## 12. Common Symptom and Cause Table

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| HTTP 204 yet empty query | Wrong database/bucket or time range | Query exact target with absolute time bounds |
| HTTP 422 on v2 | Partial write or field/schema/retention violation | Read response body, isolate rejected lines |
| HTTP 400 on v3 `/api/v3/write_lp` | Partial write or whole batch rejected | Check `accept_partial` and rejected lines |
| HTTP 400 on v3 `/api/v2/write` | Whole batch rejected | Check every line; endpoint does not partial write |
| Point appears in 1970 | Sent epoch seconds while precision is ns | Check timestamp magnitude and precision |
| Point lies in the future | Sent ns while declaring seconds or wrong timezone | Read raw timestamp and convert to UTC |
| Raw query has data, panel does not | Dashboard filter/variable/time picker | Inspect actual query and panel inspector |
| Some sensors present, others missing | Tag filter or bucket/database tag routing | Query without filters; inspect each tag |
| Data vanishes after a few days | Retention/RP/bucket policy | Check retention and point timestamps |
| Newly written data shows old value | Duplicate identity or same timestamp | Compare measurement/table + tags + time |
| Field does not appear | Wrong field key, type conflict, or filter | Query `SELECT *` or Flux without `_field` filter |
| Telegraf input has metrics, DB lacks them | Output filter, buffer, or wrong output URL | Debug output, inspect buffer and endpoint |
| Only one measurement missing | `namepass`, `namedrop`, `rename`/processor | Check output filters and measurement name |
| Data source API returns empty, CLI query works | Different token, org, bucket, or database | Use identical endpoint/token and query |
| Aggregate query empty, raw query works | `GROUP BY time()`, `fill`, or upper bound | Run raw query, inspect time buckets |
| Replaying after timeout alters data unpredictably | Retry duplicated timestamp, especially on v3 | Check duplicate semantics and event IDs |
| InfluxDB 3 returns 404 | Wrong database/resource name | Check `db`/`bucket` mapping |
| Telegraf drops metrics during server outage | Output buffer full | Check buffer limit, retries, and disk buffer |
| Data only shows after refresh | Dashboard cache/refresh interval | Query directly and check panel refresh |

---

## 13. Step-by-Step Diagnostic Runbook

Perform this against one known representative point: measurement/table, tag set, field key, value, timestamp, and precision.

### Step 1 — Record the Request

Save:
- Final resolved URL.
- HTTP method and endpoint.
- Query parameters.
- Organization/bucket/database/RP.
- Timestamp and precision.
- HTTP status and response body.
- Request timestamp and client host.

Never log real tokens. Substitute secret names or token fingerprints.

### Step 2 — Confirm Target Resource

- InfluxDB 1.x: database and RP.
- InfluxDB 2.x: organization and bucket.
- InfluxDB 3: database and table.
- Telegraf: output plugin and routing tag if any.

If the resource is wrong, fix the write destination or fix the query to read the right resource; do not hastily create duplicate databases/buckets.

### Step 3 — Read Status and Rejected Lines

- 204: whole batch acknowledged per endpoint.
- 422 v2: check rejected points.
- 400 v3 native: read `accept_partial` and rejected lines.
- 400 v3 compatibility: whole batch rejected.
- 401/403: check token and permissions.
- 404: check resource and route.
- 503: check retry/backoff.
- Timeout: query to verify before replaying.

### Step 4 — Check Timestamp

Convert the timestamp to UTC to confirm where the point lands. Check precision and clock source. If points land in 1970 or the future, fix precision/clocks before changing dashboards.

### Step 5 — Query Raw Data

Use a query with:
- Right database/bucket.
- Right table/measurement.
- Absolute time range bracketing the point.
- No tag/field filters initially.
- Row limit.

If the raw query returns data, proceed to Step 6. If the raw query returns nothing, continue checking destination, timestamps, retention, rejected lines, and duplicate identity.

### Step 6 — Add Filters One by One

Add sequentially:
1. Field.
2. Tag.
3. Measurement/table.
4. Aggregation.
5. Dashboard variables.

Whichever condition causes the point to disappear is where to investigate next. Match casing and data types exactly.

### Step 7 — Check Retention

Compare the point's timestamp against database/bucket/RP retention. On InfluxDB 3 Core, remember expired data is filtered from queries even if storage cleanup has not completed yet.

### Step 8 — Check Telegraf

Confirm:
- Input plugin collects metrics.
- Processors do not rename/drop metrics.
- Output filters do not drop metrics.
- URL, token, and bucket/database are right.
- Output buffer is not full.
- `omit_timestamp` or `sync=false` are not enabled unintentionally.

### Step 9 — Check Dashboard

Use the exact data source, time range, and read token. Disable filters/variables one at a time. Inspect caching, refresh, and transformations.

### Step 10 — Document Findings

Every incident should record:
- Root cause.
- Evidence (response/query/logs).
- Scope of affected data.
- Missing data window.
- Recovery/backfill steps if any.
- Preventive changes.
- Verification showing the dashboard displays data again.

---

## 14. Practice Lab: Write Returns 204 Yet Grafana Shows No Points

Assume:
- InfluxDB OSS 2.x at `http://localhost:8086`.
- Organization `platform`.
- Bucket `telemetry`.
- Measurement `sensors`.
- Tags `site=factory-a`, `sensor_id=s-01`.
- Field `temperature`.
- Timestamp `1765101600` (seconds).

### Step 1 — Write Point with Exact Precision

~~~bash
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=platform&bucket=telemetry&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensors,site=factory-a,sensor_id=s-01 temperature=25.5 1765101600'
~~~

Expect `204 No Content`. Record response and execution time.

### Step 2 — Broad Flux Query

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "sensors")
    |> limit(n: 20)
~~~

If points appear, the timestamp is in the right range and the write path works.

### Step 3 — Add Field/Tag Filters

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a" and
        r.sensor_id == "s-01",
    )
~~~

If Step 2 returned data while Step 3 does not, compare field names and tag values.

### Step 4 — Inspect Grafana

- Data source must use the same InfluxDB URL.
- Organization is `platform`.
- Bucket is `telemetry`.
- Time picker must cover 2025-12-07.
- Panel query must not filter `site` or `sensor_id` to another value.
- Query inspector must show the request used the right time range.

### Step 5 — Test Wrong Precision Hypothesis

If a prior request sent the same timestamp without `precision=s`, the v2 API defaulted to interpreting it as nanoseconds. Querying a 2025 range will miss the point sitting near the Unix epoch. Write a new test point with the right precision; never try to fix old data by only shifting the time picker.

---

## 15. Practice Lab: Telegraf Collects Metrics Yet Output Has No Data

Suppose Telegraf runs its input plugin and metrics appear in debug logs, yet the bucket lacks the expected measurement.

### Step 1 — Check Output Plugin

For InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "LOAD_FROM_SECRET_STORE"
  organization = "platform"
  bucket = "telemetry"
  timeout = "5s"
~~~

For InfluxDB 3.x (Telegraf 1.38.0+):

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "LOAD_FROM_SECRET_STORE"
  database = "telemetry"
  omit_timestamp = false
  sync = true
~~~

Do not enable both plugins simultaneously unless intentionally sending metrics to two destinations.

### Step 2 — Check Filters

Look for `namepass`, `namedrop`, `tagpass`, `tagdrop`, `fieldpass`, `fielddrop`, and `rename` processors. Temporarily remove filters in a test environment to identify which layer drops the metric.

### Step 3 — Check Output Buffer

Inspect retry logs, buffer limits, and server unreachable duration. If the buffer filled up, old metrics may have been dropped. Increase buffer size or configure disk buffers to survive longer outages; then re-query by the metrics' actual timestamps.

### Step 4 — Check Routing Tags

If `bucket_tag` or `database_tag` is used, query the exact bucket/database to which metrics are routed. A routing tag can send metrics to another database even while the output plugin writes cleanly.

### Step 5 — Check Timestamps

If metrics are written with old event timestamps, query the event's time range. If `omit_timestamp=true`, query ingestion time. Ensure dashboards share the same time assumption.

---

## 16. Production Checklist to Prevent Recurrence

### Write Path

- [ ] Log host, endpoint, and target resource.
- [ ] Log HTTP status and response body on error.
- [ ] Include request/batch IDs for reconciliation.
- [ ] Declare precision explicitly.
- [ ] Verify timestamps and NTP.
- [ ] Validate Line Protocol before sending.
- [ ] Keep field types stable.
- [ ] Retries use backoff/jitter.
- [ ] Treat timeouts as indeterminate state, not assumed unwritten.
- [ ] Understand target version's duplicate point semantics.

### Destination and Permissions

- [ ] Correct database/bucket/org/RP.
- [ ] Write token has exact scope.
- [ ] Dashboard read token has corresponding permissions.
- [ ] Telegraf output URL does not point to the wrong environment.
- [ ] No unintended `bucket`/`database` tag routing.
- [ ] Correct DBRP mapping if using InfluxQL with v2.

### Query and Visibility

- [ ] Have a raw query to inspect points.
- [ ] Time range covers the timestamps.
- [ ] Field/tag filters match types and casing.
- [ ] Aggregations/grouping do not drop buckets.
- [ ] Retention matches timestamps.
- [ ] Dashboard data source uses the right URL/org/bucket/database.
- [ ] Dashboard variables and refresh verified.
- [ ] Verification query run after every configuration change.

### Telegraf

- [ ] Input plugin works.
- [ ] Output plugin matches server generation.
- [ ] Processors do not unintentionally rename/drop metrics.
- [ ] Output filters reviewed.
- [ ] Buffer limit and disk buffer sized for outages.
- [ ] Output routing tags verified.
- [ ] `omit_timestamp` and `sync` set intentionally.
- [ ] Alerts configured when buffers fill or output retries persist.

**Key takeaway:** When writes report success yet data is missing, do not start by tweaking the dashboard. Confirm the exact host and resource, read responses per endpoint/version, verify timestamp precision, run a raw query with an absolute time range, and only then add filters and inspect the UI. Specifically, distinguish InfluxDB 2.x 422 partial writes, native v3 `/api/v3/write_lp` default 400 partial writes, and v1/v2 compatibility 400 whole-batch rejections on InfluxDB 3. With Telegraf, input collection does not guarantee output delivery; routing tags, filters, and buffers can all keep metrics away from where the dashboard reads.

## Official References

1. [Troubleshoot issues writing data — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — status codes, partial writes, rejected points, and precision.
2. [Troubleshoot issues writing data — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — statuses, rejected lines, precision, and write errors.
3. [Write data — InfluxDB 3 Core API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — native `/api/v3/write_lp`, v1/v2 compatibility APIs, precision, and partial-write behavior.
4. [Write data to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/) — choosing endpoints and Telegraf output plugins by version.
5. [Line protocol reference — InfluxDB 1 OSS](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — measurement, tags, fields, timestamps, precision, and NTP.
6. [Line protocol reference — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — table/tag/field/timestamp, escaping, and duplicate points.
7. [Quick start — InfluxDB OSS v2 API](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — `/api/v2/write` endpoint, org, bucket, token, and 204.
8. [Query InfluxDB with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/) — `from`, `range`, and time-bound queries.
9. [Explore data using InfluxQL — InfluxDB 1 OSS](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — tag filters, time syntax, `GROUP BY time`, and timezone.
10. [Perform a basic SQL query — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — database/table, `SELECT`, and time predicates.
11. [Data retention — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention and shard-group enforcement.
12. [Data retention — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — query-time retention filtering and `0d`/`none` semantics.
13. [Telegraf InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — URL, token, organization, bucket, and bucket routing.
14. [Telegraf InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — database routing, timestamps, and WAL sync.
15. [Write data with Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/) — batching, buffering, retries, drop behavior, and output filters.
