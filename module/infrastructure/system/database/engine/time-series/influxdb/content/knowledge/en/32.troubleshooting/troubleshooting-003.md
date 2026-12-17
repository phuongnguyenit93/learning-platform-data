# Invalid Line Protocol, Type Conflicts, and Partially Rejected Batches

> **Chapter:** Troubleshooting  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Diagnosing write errors caused by invalid Line Protocol, field type conflicts, and partial writes on InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core. Examples use official HTTP APIs; always verify the running endpoint and version before replaying data.

## 1. Identify the Three Error Categories

When a Line Protocol batch is rejected, answer three questions:

1. **Can the data be parsed into points?** If not, check syntax, escaping, whitespace, timestamps, and literal types.
2. **Do the points match the existing schema?** If not, check field type conflicts, column types, retention, or schema limits.
3. **Which lines did the server write before returning the error?** An error response may mean the entire batch was rejected or only part of it was rejected.

| Category | Example | Indicators | Resolution |
|---|---|---|---|
| Syntax error | Missing field, wrong comma, misplaced space, unclosed string quote, malformed timestamp | HTTP 400, parse error, bad timestamp | Fix payload and retest |
| Field type conflict | Field `temperature` was previously float, but producer sends string | field type conflict, invalid column type, 422 or 400 depending on version/API | Standardize type or create a new field |
| Partial batch rejection | Batch contains both valid and invalid lines | partial write, dropped=n, rejected_points, original_line | Identify written and rejected lines before replaying |

Do not use the HTTP status code alone to conclude whether a batch was written. The same status code can have different meanings across InfluxDB generations and across InfluxDB 3 Core endpoints.

## 2. Read Line Protocol Structure Correctly

### 2.1. Basic Syntax

Line Protocol is a text format where each line represents one point:

~~~text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

In InfluxDB 3 Core, a measurement is called a table; the tag, field, and timestamp structure remains similar.

Valid example:

~~~text
room,site=west,sensor_id=s-17 temperature=21.5,humidity=42.0,door_open=false 1733548800000000000
~~~

- `room` is the measurement/table.
- `site` and `sensor_id` are tag key/values.
- `temperature`, `humidity`, and `door_open` are fields.
- The trailing number is a Unix nanosecond timestamp in this example.
- The first unescaped space separates the measurement/tag set from the field set.
- The second unescaped space separates the field set from the timestamp.
- Commas separate tags or fields within their respective sections.

A point must have a measurement/table and at least one field. The tag set and timestamp can be omitted; if the timestamp is omitted, the server uses the receipt time according to the host's UTC clock.

### 2.2. Tags and Fields Are Not Arbitrarily Interchangeable

Tag keys/values are strings. Field values have data types. Moving a value from a tag to a field or vice versa alters the schema and affects queries.

~~~text
temperature,site=west,sensor=s-17 value=21.5,quality="good" 1733548800000000000
~~~

In this example, `site` and `sensor` are tags; `value` is a float; `quality` is a string field. Empty tag values are invalid. When a tag value is absent, omit that tag rather than sending `site=`.

Quotes around tag values do not behave like JSON. Sending `site="west"` can make the quotes part of the value. To represent a tag containing spaces, use escaping:

~~~text
weather,site=west\ wing temperature=21.5
~~~

### 2.3. Whitespace Has Syntactic Meaning

Line Protocol is not CSV. Spaces separate sections; commas separate tags or fields.

Wrong:

~~~text
weather location=plant-2 temperature=82
~~~

Correct:

~~~text
weather,location=plant-2 temperature=82
~~~

Wrong:

~~~text
weather,location=plant-2 temperature=82 humidity=41
~~~

Correct:

~~~text
weather,location=plant-2 temperature=82,humidity=41
~~~

Do not insert spaces around equals signs, commas, or tag/field delimiters. A misplaced space can cause the parser to treat a field as a timestamp and report `bad timestamp`.

### 2.4. Escaping Special Characters

| Component | Characters requiring backslash escaping |
|---|---|
| Measurement/table | Comma and space |
| Tag key | Comma, equals sign, and space |
| Tag value | Comma, equals sign, and space |
| Field key | Comma, equals sign, and space |
| String field value | Double quote and backslash |

Example:

~~~text
weather\ station,site\ name=west\ wing temperature=21.5,note="sensor said \"warm\"" 1733548800000000000
~~~

Do not parse manually by splitting on commas or spaces without handling escaping and quotes. Preserve the raw request body to reproduce errors.

### 2.5. Quotes and Field Types

| Intended value | Syntax | Type |
|---|---|---|
| Floating point | `temperature=21.5` | 64-bit Float |
| Signed integer | `sample_count=21i` | 64-bit Signed integer |
| Unsigned integer | `bytes_total=21u` | 64-bit Unsigned integer, if supported by version |
| String | `state="running"` | String |
| Boolean | `online=true` | Boolean |

Notes:

- `temperature="21.5"` is a string, not a float.
- `sample_count=21` is normally parsed as a float; append the `i` suffix if you want an integer.
- `online="true"` is a string; remove quotes if you want a Boolean.
- String field values must use double quotes; escape internal double quotes.
- Do not use single quotes to wrap string field values.

### 2.6. Timestamps and Precision

Timestamps in Line Protocol are Unix timestamps, not RFC3339 strings. If omitted, InfluxDB uses receipt time. If the request precision does not match the timestamp value, points can land far in the past or future.

Millisecond timestamp example:

~~~text
weather temperature=21.5 1733548800000
~~~

If the server interprets this value as nanoseconds, the time falls near 1970 instead of 2024. Specify the right precision:

- InfluxDB 1.x `/write`: `n`, `u`, `ms`, `s`, `m`, or `h`.
- InfluxDB OSS 2.x `/api/v2/write`: `ns`, `us`, `ms`, `s`, `m`, or `h` per API/version.
- InfluxDB 3 Core `/api/v3/write_lp`: `auto`, `nanosecond`, `microsecond`, `millisecond`, or `second`.

In critical pipelines, pass precision explicitly. Do not rely on `auto` when timestamps could fall near inference thresholds.

## 3. Common Syntax Errors and Fixes

| Invalid payload | Cause | Fixed payload |
|---|---|---|
| `weather location=west temperature=21` | Space instead of comma between measurement and tag | `weather,location=west temperature=21` |
| `weather,location=west temperature=21 humidity=40` | Space between two fields | `weather,location=west temperature=21,humidity=40` |
| `weather,location=west` | Missing field set | `weather,location=west temperature=21` |
| `weather temperature="warm` | Unclosed string quote | `weather temperature="warm"` |
| `weather temperature=21 "2024-12-07T00:00:00Z"` | Quoted/RFC3339 timestamp | Use Unix integer and specify precision |
| `weather temperature=21,` | Trailing comma at end of field set | `weather temperature=21` |
| `weather,site= temperature=21` | Empty tag value | Omit tag or provide a valid value |
| Millisecond timestamp with `precision=ns` | Wrong timestamp unit | Use `precision=ms` or convert to ns |
| `temperature=21i` when float expected | `i` suffix forces integer | Use `temperature=21.0` or `21` |

### 3.1. Quotes Do Not Replace Escaping

Example:

~~~text
weather,site="west wing" temperature=21.5
~~~

Do not assume `site="west wing"` is a valid tag value with a space. Use:

~~~text
weather,site=west\ wing temperature=21.5
~~~

Do not wrap measurements or field keys in quotes out of SQL habit. Use proper Line Protocol escaping.

### 3.2. Comments, Newlines, and Reserved Names

A line starting with `#` is treated as a comment. Newlines separate points; do not embed raw newlines inside tag values or field values.

Namespaces starting with an underscore are reserved for InfluxDB in TSM generations. Avoid creating new measurements, tag keys, or field keys starting with an underscore if they conflict with system names like `_measurement`, `_field`, or `time`.

## 4. Field Type Conflicts: Causes and Scope

### 4.1. Why a Field Cannot Arbitrarily Change Types

Field type is part of the schema. Once a field is written as a float, subsequent writes sending a string or Boolean into the same schema scope can be rejected.

Producer A:

~~~text
sensor,site=west temperature=21.5 1733548800000000000
~~~

Producer B:

~~~text
sensor,site=west temperature="offline" 1733548810000000000
~~~

If `temperature` is a numeric measurement, `offline` is not a temperature. Do not use one field for both measured values and status.

Proper design:

~~~text
sensor,site=west temperature=21.5,sensor_state="online" 1733548800000000000
sensor,site=west sensor_state="offline" 1733548810000000000
~~~

In practice, keep `sensor_state` as a separate field and keep `temperature` numeric only. When the sensor is offline, omit the temperature field from the point.

### 4.2. Default Numeric Types

Numbers without the `i` suffix are typically interpreted as floats. Producers can cause conflicts when serialization changes:

~~~text
counter,host=edge-1 value=100 1733548800000000000
counter,host=edge-1 value=101i 1733548810000000000
~~~

The first line is a float; the second is an integer. If the field is typed as float in the same shard/schema scope, the second line may be rejected.

Choose a consistent type:

~~~text
counter,host=edge-1 value=100i 1733548800000000000
counter,host=edge-1 value=101i 1733548810000000000
~~~

Or if floats are needed:

~~~text
counter,host=edge-1 value=100.0 1733548800000000000
counter,host=edge-1 value=101.0 1733548810000000000
~~~

The serializer must emit the exact Line Protocol literal rather than relying on numbers looking similar in JSON or application code.

### 4.3. InfluxDB OSS 1.x

In InfluxDB 1.x, a field's type within a measurement cannot differ within the same shard; types can differ across shards.

- A float `temperature` field in the current shard cannot accept a string or a differently typed integer in that same shard.
- A different type may be accepted if the timestamp falls into a different shard.
- This is not a recommended schema migration strategy. Queries spanning multiple shards can encounter type discrepancies and unexpected cast/display results.

Check field types and shards:

~~~sql
SHOW FIELD KEYS FROM "sensor";
SHOW SHARDS;
~~~

When querying shards with inconsistent types, InfluxQL may cast some numeric types; `SELECT *` may not display all values as expected. Do not exploit shard boundaries to change types without a query and migration plan.

Resolution:

1. Keep the legacy field type and fix the producer.
2. If the data semantics changed, write to a new field such as `temperature_text` or `temperature_v2`.
3. If historical standardization is needed, export/transform/import into a new measurement or database after testing.
4. Only consider shard boundaries as a controlled compatibility measure.

### 4.4. InfluxDB OSS 2.x

InfluxDB OSS 2.x still uses the TSM engine and buckets. Troubleshooting docs describe schema conflicts when a batch contains a point in the same series with a different field type, or when the bucket already holds a point in that series with a different field type.

~~~text
sensor,site=west temperature=21.5 1733548800000000000
sensor,site=west temperature="offline" 1733548810000000000
~~~

The first point is valid per the float schema; the second is rejected because it is a string. Semantic rejections typically return `422 Unprocessable Entity`; non-rejected points are still ingested and queryable.

Read rejected points in the response body. OSS 2.x also provides the `rejected_points` measurement in the `_monitoring` bucket when monitoring data is written. Use that data to identify the field, measurement, reason, and count of rejected points.

### 4.5. InfluxDB 3 Core

InfluxDB 3 Core uses table and column schemas. Once a column has a type, writing data under the same column name with a different type can be rejected. The response typically specifies the column name, expected type, and actual type.

~~~text
invalid column type for column 'temperature',
expected iox::column_type::field::float,
got iox::column_type::field::string
~~~

This is a schema error, not a network error. Resending the same line cannot resolve the conflict.

Core can write partial batches via `/api/v3/write_lp`; behavior is controlled by `accept_partial`.

### 4.6. Rename the Field or Fix the Source Data?

| Scenario | Resolution |
|---|---|
| Producer accidentally sends `"21.5"` instead of `21.5` | Fix serializer to emit float |
| Counter changed from float to integer due to new code | Pick a canonical type or write a versioned field |
| Numeric field occasionally contains `"offline"` | Separate status field from measurement field |
| Unit changed from Celsius to Fahrenheit | Rename field or include explicit unit |
| Historical data has mixed types from an import | Normalize via a staging pipeline then write to a clean target schema |
| Core explicit schema rejects undeclared field | Update schema via supported API/configuration |

Never change a field type just to silence errors without checking semantics. Switching `temperature` from float to string can break `mean()` queries or numeric alerts.

## 5. Partial Writes: How Much of the Batch Was Written?

Partial writes occur when a request contains multiple points and only a subset is accepted. The server may write the valid lines and reject the invalid ones, then return an error response.

Example:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
sensor,site=west temperature="offline" 1733548810000000000
sensor,site=east temperature=19.2,humidity=45.0 1733548820000000000
~~~

The second line conflicts in type with float `temperature` in the same series. The first and third lines may be written; the second is rejected. Exact outcomes depend on the version and endpoint.

**Operational rule:** Upon receiving an error response, read the body and identify written points before resending. Blindly retrying the entire batch can duplicate or overwrite points that already succeeded.

## 6. HTTP Write Responses by Version

### 6.1. InfluxDB OSS 1.x — /write

Endpoint:

~~~text
POST /write?db=<database>&precision=<precision>
~~~

| Status | Practical meaning | Action |
|---|---|---|
| 204 No Content | Batch written successfully | Record success |
| 400 Bad Request | Syntax error or field type conflict; may be a partial write | Read body, look for `partial write`, `field type conflict`, `dropped=n` |
| 401 Unauthorized | Missing or invalid authentication | Check username/password or auth config |
| 404 Not Found | Database does not exist | Check `db` |
| 413 Request Entity Too Large | Payload exceeds server limit | Split into smaller batches |
| 500 Internal Server Error | Server error; e.g., retention policy does not exist | Read logs and check RP |

In 1.x, 400 does not automatically mean nothing in the batch was written. A field type error may return:

~~~json
{
  "error": "partial write: field type conflict: input field \"temperature\" on measurement \"sensor\" is type string, already exists as type float dropped=1"
}
~~~

`dropped=1` indicates one point was dropped in this example. Reconcile the number of sent lines against queryable data to determine what was written.

### 6.2. InfluxDB OSS 2.x — /api/v2/write

Endpoint:

~~~text
POST /api/v2/write?org=<org>&bucket=<bucket>&precision=<precision>
~~~

| Status | Meaning | Batch behavior |
|---|---|---|
| 204 No Content | All points written and queryable | Entire batch succeeded |
| 400 Bad Request | Malformed Line Protocol; response points out first failing line | Entire request data rejected |
| 401 Unauthorized | Missing/wrong token or missing bucket write permission | Nothing written |
| 404 Not Found | Organization or bucket does not exist | Nothing written |
| 413 Request Entity Too Large | Payload rejected | Nothing written |
| 422 Unprocessable Entity | Semantic error such as field type conflict or retention violation | Valid points written; rejected points described in body |
| 503 Service Unavailable | Server temporarily not accepting writes | Read `Retry-After` and retry in a controlled manner |

Key points:

- 400 due to malformed Line Protocol: entire request data is rejected.
- 422 due to semantic rejection: some or all points may be rejected; remaining valid points are still queryable.
- Response body includes a message explaining the error and rejected points.
- In OSS 2.x, writes are synchronous; once the response returns, accepted data is queryable.

Example 422 response:

~~~json
{
  "code": "unprocessable entity",
  "message": "failure writing points: partial write: field type conflict ... dropped=1"
}
~~~

This is an abbreviated example. Real responses may include database, retention policy, point, and timestamp details. Preserve the full body in incident logs.

### 6.3. InfluxDB 3 Core — /api/v3/write_lp

Endpoint:

~~~text
POST /api/v3/write_lp?db=<database>&precision=<precision>&accept_partial=<boolean>
~~~

| Parameter | Default | Behavior |
|---|---|---|
| `accept_partial=true` | Yes | Writes valid lines, returns 400 with list of rejected lines |
| `accept_partial=false` | No | If any line has an error, rejects the entire batch |
| `precision=auto` | Yes | Infers precision from timestamp magnitude |
| `no_sync=false` | Yes | Only acknowledges after WAL persistence completes |

Example response with `accept_partial=true`:

~~~json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "sensor,site=west temperature=offline 1733548810000000000",
      "line_number": 2,
      "error_message": "invalid column type for column 'temperature', expected iox::column_type::field::float, got iox::column_type::field::string"
    }
  ]
}
~~~

Meaning:

- HTTP 400 does not mean every line was rejected.
- Line 2 was rejected; other valid lines were written.
- The response body is the source of truth for rejected lines.
- With `accept_partial=false`, a single bad line causes the entire batch to be rejected.

Compatibility endpoints `/write` and `/api/v2/write` on Core do not share the same partial-write behavior as `/api/v3/write_lp`: if one line fails, the whole request is rejected; `accept_partial` is ignored on those legacy endpoints.

Core can return `422 Unprocessable Entity` when writes exceed schema limits such as the number of databases, tables, columns, tag columns, or fields. Partial writes with lines rejected due to schema limits may also return 422.

Other statuses:

| Status | Meaning |
|---|---|
| 204 | Entire batch ingested |
| 400 | Some or all lines rejected; read body |
| 401 | Missing/wrong Authorization or token lacks permission |
| 403 | Access denied |
| 404 | Database/resource does not exist |
| 413 | Request body too large |
| 422 | Schema limit exceeded |
| 503 | Server temporarily not accepting writes; read `Retry-After` |

By default `no_sync=false`: the write response returns only after WAL persistence finishes. `no_sync=true` acknowledges earlier but reduces durability guarantees; do not enable it to hide schema or storage errors.

### 6.4. Quick Comparison Table

| Question | OSS 1.x `/write` | OSS 2.x `/api/v2/write` | Core `/api/v3/write_lp` |
|---|---|---|---|
| Syntax error | 400 | 400, entire batch not written | 400, per `accept_partial` |
| Field type conflict | Typically 400, may be partial | 422, valid points written | 400, partial by default |
| Can reject entire batch? | Yes | Yes | Yes, set `accept_partial=false` |
| How to identify failing lines | Error text and `dropped=n` | Response body/message/rejected points | `original_line`, `line_number`, `error_message` |
| Synchronous write response? | Yes | Yes on OSS | Yes; waits for WAL persistence by default |
| Precision | `n`/`u`/`ms`/`s`/`m`/`h` | `ns`/`us`/`ms`/`s`/`m`/`h` per API | `auto`/`ns`/`us`/`ms`/`s` |
| Do legacy endpoints have partial mode? | No `accept_partial` flag | No `accept_partial` flag | `/write` and `/api/v2/write` reject the whole request if any line fails |

Do not apply InfluxDB Cloud TSM behavior to InfluxDB OSS. Cloud may handle async writes and schema enforcement differently.

## 7. Investigation Workflow for a Rejected Batch

### Step 1 — Preserve the Evidence

Collect the exact raw request body bytes sent, HTTP method, endpoint, query parameters, timestamp precision, `Content-Type`, `Content-Encoding`, HTTP status, response body, InfluxDB version, client/Telegraf version, database/bucket, retention policy, source/producer, and line count sent.

Do not log tokens, passwords, or secrets. You can redact the `Authorization` header while preserving the body and response for analysis.

### Step 2 — Identify Endpoint/Version

- InfluxDB 1.x: `/write`.
- InfluxDB 2.x: `/api/v2/write`.
- InfluxDB 3 Core: prefer `/api/v3/write_lp` if you want to control partial acceptance.

Record `precision`, `accept_partial`, `no_sync`, database/bucket, and org. The same payload sent to different endpoints can yield different results.

### Step 3 — Read the Response Body Before Replaying

| Keyword | Meaning |
|---|---|
| `unable to parse`, `bad timestamp` | Invalid syntax, whitespace, or timestamp |
| `field type conflict` | Field type differs from existing type |
| `invalid column type` | Core received a column type incompatible with schema |
| `partial write` | Part of the batch may have been written |
| `dropped=n` | `n` points were dropped per the message |
| `original_line` | Original rejected Line Protocol line |
| `line_number` | Line position in the request |
| `retention policy` | Point falls outside the retention window |
| `schema limit` | Exceeded database/table/column/tag/field limit |
| `Retry-After` | Time or delay before retrying |

If the body does not clearly state what was written, do not guess. Query by timestamp, tag set, and field before replaying.

### Step 4 — Reproduce with a Small Batch

1. Make a copy of the payload for testing; do not modify the only original file.
2. Split the batch by source or measurement/table group.
3. Send a single representative line.
4. If it succeeds, gradually add lines.
5. If it fails, isolate the offending line.
6. Compare the failing line with a succeeding line in the same measurement/series.
7. Record differences in tags, field types, timestamps, and precision.

Splitting isolates the failing line, but cannot fix a schema conflict if the same field is still serialized with the wrong type.

### Step 5 — Fix the Data Source

Fix at the producer, Telegraf processor/serializer, or transform layer:

- Standardize numeric types.
- Quote strings properly.
- Escape special characters properly.
- Omit empty tags.
- Keep Unix timestamps and precision consistent.
- Never reuse the same field for both measurements and statuses.
- Never switch tags to fields or vice versa outside schema plans.
- If a field's meaning changes, create a new field reflecting the version/unit.

Do not patch individual lines manually if the error originates in the serializer. The producer will keep emitting bad payloads in subsequent batches.

### Step 6 — Controlled Replay

- For OSS 2.x 422, valid points may already be written; replay only rejected points after fixing.
- For Core `/api/v3/write_lp?accept_partial=true`, valid lines are written; replay rejected lines.
- For Core `accept_partial=false`, the entire batch was rejected on a bad line; you can resend the whole batch after fixing, though still verify.
- For OSS 1.x 400, read the body and check `dropped=n`; do not assume the entire batch failed.
- For OSS 2.x 400 due to malformed payload, the entire batch was rejected so fix and resend.

Use the original timestamp and a stable tag set to preserve point identity. Do not invent new timestamps for replayed lines just to avoid conflicts; doing so creates distinct points and can double-count events.

## 8. Handling Duplicate Points During Retries

In InfluxDB TSM, a point is identified by measurement, tag set, and timestamp. When writing the same identity again:

- The new field set is merged with the old field set.
- If the same field key appears in both writes, the new value overwrites the old value.
- If a retry omits a field, the old field may remain due to the union operation.

First write example:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
~~~

Retry write:

~~~text
sensor,site=west temperature=22.0 1733548800000000000
~~~

The result can be a point retaining `humidity=40.0` and updating `temperature=22.0`. This is field-set merging, not full row replacement as in SQL.

Therefore, keep the original event timestamp across retries, keep tag identity stable, do not change timestamps to retry time, and do not replay batches without knowing what was already written. If you need each retry recorded as a separate event, use a distinct event ID or timestamp per your data design.

InfluxDB 3 Core must also be checked for table/tag/timestamp identity and write semantics of the running version. Do not assume retrying a request always replaces all data.

## 9. Hands-On Examples by Version

### 9.1. Create a Batch with One Conflicting Line

Create file `batch.lp`:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
sensor,site=west temperature="offline" 1733548810000000000
sensor,site=east temperature=19.2,humidity=45.0 1733548820000000000
~~~

Assume `temperature` is already a float for series `sensor,site=west`. The second line attempts to write a string into that field.

### 9.2. Send to InfluxDB OSS 1.x

~~~bash
curl --include --request POST \
  "http://localhost:8086/write?db=telemetry&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
~~~

Read the 400 response. If the body reports `partial write` and `dropped=1`, the two valid lines may have been written; the second line was dropped. Verify via query before replaying.

### 9.3. Send to InfluxDB OSS 2.x

~~~bash
curl --include --request POST \
  "http://localhost:8086/api/v2/write?org=operations&bucket=telemetry&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

With OSS 2.x, semantic field type conflicts typically return `422 Unprocessable Entity`. The response body indicates a partial write and the rejected point. Lines 1 and 3 may already be queryable; fix/replay line 2 per schema.

### 9.4. Send to InfluxDB 3 Core

~~~bash
curl --include --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond&accept_partial=true" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

With `accept_partial=true` (default), Core writes valid lines and returns 400 with rejected line details.

If you need to guarantee no lines are written when a batch has any error:

~~~bash
curl --include --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

One bad line causes the entire batch to be rejected. Use this mode when the application requires atomic batches in the sense of “all or nothing”; it is not a multi-request transaction.

### 9.5. Fix the Batch

If `offline` is a sensor status, move it to a separate field:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
sensor,site=west sensor_state="offline" 1733548810000000000
sensor,site=east temperature=19.2,humidity=45.0 1733548820000000000
~~~

If there is no temperature measurement while offline, omit the `temperature` field for that point.

If the value is genuinely a string such as an error code, use a dedicated field:

~~~text
sensor,site=west temperature=21.5,error_code="E_TEMP_SENSOR" 1733548800000000000
~~~

After fixing, resend the necessary lines and verify via query.

## 10. Verify Data After Fixing

### 10.1. InfluxDB 1.x — InfluxQL

Check field types:

~~~sql
SHOW FIELD KEYS FROM "sensor";
SHOW SHARDS;
~~~

Query the sent points:

~~~sql
SELECT "temperature", "humidity", "sensor_state"
FROM "telemetry"."autogen"."sensor"
WHERE time >= '2024-12-07T00:00:00Z'
  AND time < '2024-12-07T00:10:00Z'
ORDER BY time ASC;
~~~

Substitute the actual database, retention policy, and time range. If data spans multiple retention policies, use the exact fully-qualified measurement.

### 10.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "telemetry")
    |> range(start: 2024-12-07T00:00:00Z, stop: 2024-12-07T00:10:00Z)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        (r._field == "temperature" or
         r._field == "humidity" or
         r._field == "sensor_state")
    )
    |> filter(fn: (r) => r.site == "west" or r.site == "east")
    |> sort(columns: ["_time"])
~~~

If the write was partial, match each tag set and timestamp against the raw batch. When monitoring is enabled, inspect the `rejected_points` measurement in the `_monitoring` bucket to investigate rejection reasons.

### 10.3. InfluxDB 3 Core — SQL

~~~sql
SELECT
    time,
    site,
    temperature,
    humidity,
    sensor_state
FROM sensor
WHERE time >= TIMESTAMP '2024-12-07 00:00:00'
  AND time < TIMESTAMP '2024-12-07 00:10:00'
ORDER BY time;
~~~

Check table/schema via API or SQL metadata supported by your running Core version. If the response reports a column type conflict, querying cannot alter already stored data types; fix the payload/schema and resend only valid points.

## 11. Distinguish Syntax, Schema, and Operational Errors

| Status/signal | Possible cause | Resolution |
|---|---|---|
| 400 with `bad timestamp` | Wrong syntax or precision | Check timestamp and delimiters |
| 400 with `field type conflict` on 1.x | Mismatched field type | Standardize type or use a new field |
| 400 with `partial write` on Core v3 | Rejected lines present, valid ones written | Read `data`, `line_number`, fix, and replay |
| 422 on OSS 2.x | Semantic rejection, schema conflict, retention | Read message, rejected points |
| 422 on Core | Schema limit | Check database/table/column/tag/field limits |
| 401 | Wrong Token/Authorization or missing permission | Check token and scope |
| 403 on Core | Access denied | Check database permissions |
| 404 | Wrong database, bucket, or organization | Verify resource |
| 413 | Payload too large | Split batch, optimize payload size |
| 429 on rate-limited services or Core WAL limit by version | Quota/backpressure | Read response and retry policy |
| 503 | Server temporarily unavailable | Read `Retry-After`, retry with backoff |
| Timeout without response | Unknown whether server wrote data | Query to verify before replaying |

For timeouts, the client not receiving a response does not mean the server did not write. The request may have been processed while the response was lost in transit. Query by timestamp/tag set before resending.

## 12. Runbook for Handling Rejected Batches

### Step 1 — Controlled Stop of the Failing Source

If a producer keeps sending the same broken payload, throttle or pause that producer. Do not stop all ingestion if only one source is failing.

### Step 2 — Save Payload and Response

Save raw body, response, endpoint, precision, timestamp, version, and producer identity. Mask tokens/secrets before storing logs.

### Step 3 — Classify the Error

- Syntax: line cannot be parsed.
- Type: `field type conflict` or `invalid column type`.
- Partial: some lines written, others rejected.
- Operational: auth, resource, payload size, rate limit, server unavailable.

### Step 4 — Isolate Failing Lines

Split the batch, send small groups, preserve original timestamps. Find the first line causing the request to fail and verify which field/tag schema it depends on.

### Step 5 — Fix Producer/Schema

Normalize numbers, strings, Booleans, escaping, timestamp precision, and tag sets. If a field's meaning changed, add a new field and update queries/dashboards as planned.

### Step 6 — Verify What Was Written

Query by measurement/table, tag set, and timestamp. For 2.x, inspect rejected points. For Core, inspect the response `data` array. For 1.x, check `dropped=n` and query results.

### Step 7 — Replay Exactly the Missing Portion

- Replay only lines confirmed not written.
- Keep point identity if updating the same point.
- Avoid resending an entire partial batch without understanding duplicate semantics.
- Log the count of replayed lines and results.

### Step 8 — Post-Remediation Monitoring

Monitor write error rate, rejected points, producer retries, Telegraf buffers, latency, and data gaps. Only close the incident when errors do not recur within an agreed observation window.

## 13. Preventing Recurrence in Producers and Telegraf

### 13.1. Standardize Schema in the Producer

| Field | Canonical type | Example | Do not send |
|---|---|---|---|
| `temperature` | Float | `21.5` | `"offline"`, `21i` if schema is float |
| `humidity` | Float | `40.0` | `"40%"` |
| `sample_count` | Integer | `21i` | `21.0` if schema is integer |
| `online` | Boolean | `true` | `"true"` |
| `sensor_state` | String | `"offline"` | Boolean if schema is string |

Validate data types inside the producer before serializing. Never let the same field change type across code branches or sensor states.

### 13.2. Telegraf

If Telegraf is the writer:

- Check whether the input `data_format` parses JSON/CSV/Influx line protocol into the right types.
- Check whether processors convert field types or rename fields.
- Check whether templates/serializers add quotes around numbers or Booleans.
- Verify timestamp parser and precision.
- Inspect output plugin logs, response bodies, and rejected/dropped metric counts.
- Test against a staging bucket/database before rolling out config changes.

Converter processors are helpful when sources have inconsistent formats, but you must explicitly target specific fields and expected types. Do not apply broad conversions across all fields just to suppress a single error.

### 13.3. Pre-Production Contract Tests

Build a minimal test payload suite:

1. One point with float, integer, string, and Boolean fields.
2. One point with tag values containing escaped spaces and commas.
3. One point with a timestamp at the chosen precision.
4. One batch with an intentionally invalid line to verify partial-write behavior.
5. One replay with the same point identity to verify duplicate semantics.

Record expected responses and query results per InfluxDB version. When upgrading the server or client, re-run contract tests before switching endpoints.

## 14. Scenario Exercises and Solutions

### Exercise 1 — Space Instead of Comma

Payload `weather location=west temperature=21` returns `bad timestamp`. Why?

**Answer:** The tag set must belong to the measurement separated by a comma. Use `weather,location=west temperature=21`.

### Exercise 2 — Missing Field Set

Payload `weather,location=west` is rejected. How to fix?

**Answer:** Every point requires at least one field. Add a field like `temperature=21.0`.

### Exercise 3 — Integer Parsed as Float

Producer sends `sample_count=100`, while schema expects integer. How to fix?

**Answer:** Send `sample_count=100i`. Do not rely on the value looking like an integer.

### Exercise 4 — Boolean Stored as String

Producer sends `online="true"`. Result?

**Answer:** The value is interpreted as a string. Send `online=true` if the field is Boolean.

### Exercise 5 — Numeric Field Receiving Status

`temperature=21.5` already exists, and the producer sends `temperature="offline"`. Better design?

**Answer:** Keep `temperature` numeric and use a separate field `sensor_state="offline"`. When the sensor is offline, omit the temperature field.

### Exercise 6 — Timestamps Landing in 1970

Producer sends milliseconds while the request defaults to nanoseconds. Why?

**Answer:** Mismatched precision. Set `precision=ms` or convert timestamps to nanoseconds.

### Exercise 7 — InfluxDB 1.x Returns 400

Body reports `partial write: field type conflict ... dropped=1`. Can you conclude the entire batch was not written?

**Answer:** No. `dropped=1` shows one point was dropped; query to verify the remaining points.

### Exercise 8 — InfluxDB OSS 2.x Returns 400

Body indicates malformed line protocol. Are other points in the request written?

**Answer:** In OSS 2.x, malformed line protocol returns 400 and the entire request data is rejected.

### Exercise 9 — InfluxDB OSS 2.x Returns 422

A field type conflict causes the server to return 422. Are valid points written?

**Answer:** Possibly. OSS 2.x writes non-rejected points and describes rejected points in the response body. Do not blindly replay the whole batch.

### Exercise 10 — Core /api/v3/write_lp

Core returns 400 and `partial write of line protocol occurred`. What happened?

**Answer:** With default `accept_partial=true`, valid lines were written and invalid lines were rejected. Inspect `line_number` and `original_line`.

### Exercise 11 — Core accept_partial=false

Does one bad line in a batch allow valid lines to be written?

**Answer:** No. The `/api/v3/write_lp` endpoint rejects the entire batch when `accept_partial=false`.

### Exercise 12 — Legacy Endpoint on Core

Set `accept_partial=true` on Core `/api/v2/write`, yet one bad line fails the entire batch. Why?

**Answer:** Legacy endpoints `/api/v2/write` and `/write` do not support `/api/v3/write_lp` partial-write behavior; the parameter is ignored.

### Exercise 13 — Retry After Timeout

Client times out without a response. Should it immediately resend the entire batch?

**Answer:** No. The server may have already written the batch. Query by timestamp/tag set first, then replay only unwritten parts.

### Exercise 14 — Duplicate Point

Resending the same measurement/tag set/timestamp with only the `temperature` field. Does the old `humidity` field disappear?

**Answer:** Not necessarily. Duplicate points in TSM merge field sets; old fields can remain, while matching field names are overwritten by new values.

### Exercise 15 — Changing Field Type in InfluxDB 1.x

A float field in the current shard needs to become a string. Should you just change the producer and keep writing?

**Answer:** No. A different type in the same shard is rejected. Use a new field or design a migration; do not rely on shard boundaries as a default schema fix.

### Exercise 16 — Core Column Type Mismatch

Response says `expected field::float, got field::string`. Should you increase schema column limits or retry?

**Answer:** No. The column already exists with another type. Fix the payload to match the type or use a new column/field according to data semantics.

### Exercise 17 — Tag Value with Spaces

Tag `site=west wing` breaks the parser. How to fix?

**Answer:** Escape the space: `site=west\ wing`.

### Exercise 18 — String Containing Quotes

A string field contains `"warm"` inside. How to write it?

**Answer:** Escape quotes inside the string field, e.g., `note="sensor said \"warm\""`.

### Exercise 19 — Retention Rejection

A point older than the retention window is rejected. Is this a syntax error?

**Answer:** No. This is a semantic rejection due to retention. Check the retention policy/bucket and decide whether historical data belongs in a separate resource.

### Exercise 20 — Core Schema Limit

Core returns 422 due to exceeding column count. How to handle?

**Answer:** Check schema/table cardinality and database/table/column/tag/field limits. Do not retry the same batch; adjust the schema or limits per supported configuration/edition.

### Self-Check Questions

1. **How many main sections does Line Protocol have?** Measurement, tag set, field set, and optional timestamp.
2. **What does the first space separate?** Measurement/tag set from the field set.
3. **What does the second space separate?** Field set from the timestamp.
4. **What is the minimum required for a point?** A measurement/table and at least one field.
5. **What type are tag values?** String.
6. **What are the basic field value types?** Float, integer, unsigned integer, string, and Boolean depending on version.
7. **What is a number without an `i` suffix usually parsed as?** Float.
8. **What does the `i` suffix denote?** Signed integer.
9. **What does the `u` suffix denote?** Unsigned integer in supported versions.
10. **How must string field values be quoted?** Using double quotes.
11. **Should Boolean `true` be quoted?** No.
12. **Which characters must be escaped in measurements?** Commas and spaces.
13. **Which characters must be escaped in tag keys/values?** Commas, equals signs, and spaces.
14. **Which characters must be escaped in field keys?** Commas, equals signs, and spaces.
15. **Which characters must be escaped in string field values?** Double quotes and backslashes.
16. **What is the default timestamp precision in TSM usually?** Nanoseconds.
17. **Why must precision be declared?** So the server does not interpret timestamps in the wrong unit.
18. **Does InfluxDB 3 Core have `precision=auto`?** Yes; inferred from timestamp magnitude.
19. **What is a field type conflict?** A field sent with a type incompatible with the existing type in the schema scope.
20. **Can InfluxDB 1.x field types differ across shards?** Yes; within the same shard they cannot.
21. **What status does InfluxDB OSS 2.x usually return for semantic field conflicts?** 422.
22. **What status does OSS 2.x return for malformed line protocol?** 400, and the entire request data is rejected.
23. **What status can InfluxDB 1.x partial writes return?** 400, with a `partial write`/`dropped` message.
24. **What is Core `/api/v3/write_lp`'s default `accept_partial`?** `true`.
25. **What does Core `accept_partial=false` do?** Rejects the entire batch if any line fails.
26. **Does Core `/api/v2/write` have partial-write mode?** No; if one line fails, the whole request is rejected.
27. **How is response `line_number` useful?** Identifies the position of the rejected line in the request.
28. **How is `original_line` useful?** Preserves the exact rejected Line Protocol line.
29. **What does `dropped=n` mean?** The number of dropped points stated in the message.
30. **Where is `rejected_points` located in OSS 2.x?** A measurement in the `_monitoring` bucket when monitoring data is written.
31. **Does a partial write mean valid lines were not written?** No; valid lines may already be queryable.
32. **Should you retry the whole batch after a partial write?** Not before verifying what was written.
33. **How is a duplicate point identified in TSM?** Measurement, tag set, and timestamp.
34. **How are field sets of duplicate points handled?** Merged; matching field names take the new value.
35. **Why should you not change timestamps when replaying?** Because it creates a new point identity and can duplicate business data.
36. **Can a numeric field accept an `offline` status?** No; use a separate status field.
37. **What does Core `invalid column type` indicate?** The expected column type and actual type differ.
38. **Should 503 be retried?** Yes, following `Retry-After` and backoff.
39. **Does a timeout prove the server did not write?** No; query to verify.
40. **When should a partial write incident be closed?** Once rejected lines are resolved, data is reconciled, and errors do not recur.

## 15. Official Documentation References

- [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/).
- [InfluxDB OSS 1.x — Error messages](https://docs.influxdata.com/influxdb/v1/troubleshooting/errors/).
- [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — v3 write_lp API and partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
- [InfluxDB 3 Core — Troubleshoot rejected writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).

**Key takeaway:** Before retrying, determine which lines failed and which were written. Line Protocol depends strictly on commas, spaces, quotes, escaping, and timestamp precision. Maintain a consistent data type per field; separate status from numeric measurements. InfluxDB 1.x, OSS 2.x, and Core have different status codes and partial-write behaviors, so always read the response body and use the right endpoint for your version.
