# Wrong Timestamp Precision, Wrong Timezone, or Outside Query Range

## Objectives and Scope

A data point can be written successfully yet still appear at the wrong time, land in 1970, land far in the future, or fail to appear on a dashboard. Three common groups of causes are:

1. **Wrong precision:** the epoch value was generated in seconds, milliseconds, microseconds, or nanoseconds, but the API interpreted it in a different unit.
2. **Wrong timezone:** local time was treated as UTC, the offset was added/subtracted incorrectly, or day filters were computed in a different timezone than the viewer's.
3. **Wrong query range:** the point has a valid timestamp, yet falls outside `WHERE`, `range()`, the time picker, default bounds, or retention period.

This lesson walks through diagnosing from the source time value, through line protocol and the write API, to stored data and query filters. Scope includes InfluxDB 1.x, 2.x, and 3.x; be sure to note the exact product, version, and edition because precision/API rules differ.

## 1. Understand Timestamps Before Fixing Data

InfluxDB stores a point's time as a Unix epoch: the count of time units elapsed since 00:00:00 UTC on 1970-01-01. A timestamp in line protocol is an integer; its unit must match the precision expected by the write API.

| Unit | Common symbol | Per second | Typical current epoch length |
|---|---|---:|---:|
| Seconds | s | 1 | 10 digits |
| Milliseconds | ms | 1,000 | 13 digits |
| Microseconds | us or µs | 1,000,000 | 16 digits |
| Nanoseconds | ns | 1,000,000,000 | 19 digits |

Digit count is only a quick sanity check, not a reliable way to determine precision for all timestamps. Confirm from the data type and the sending application's contract.

For example, the same instant:

- 2024-01-01 02:00:00 UTC
- 2024-01-01 09:00:00 in Vietnam (UTC+07:00)
- Epoch seconds: `1704074400`
- Epoch milliseconds: `1704074400000`
- Epoch microseconds: `1704074400000000`
- Epoch nanoseconds: `1704074400000000000`

InfluxDB normalizes internal timestamp storage to nanoseconds. Sending a value at millisecond precision does not synthesize new nanosecond accuracy; it simply represents a millisecond-resolution point within a nanosecond-based storage system ([line protocol v2](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [write API v3](https://docs.influxdata.com/influxdb3/core/api/write-data/)).

### 1.1. Recognizing Unit Mismatch Errors

Suppose an application generates a millisecond timestamp `1704074400000` and sends it to an endpoint that defaults to nanoseconds. InfluxDB treats it as 1,704,074,400,000 nanoseconds—roughly 28 minutes after the Unix epoch, in 1970, instead of 2024-01-01.

If a millisecond value is instead interpreted as seconds, the timestamp can exceed the representable time range and be rejected or cause processing errors.

Common symptoms:

- Newly written points suddenly appear near 1970: usually milliseconds/microseconds interpreted as nanoseconds.
- Points appear far in the future or exceed timestamp limits: usually seconds interpreted as milliseconds/nanoseconds, or nanoseconds interpreted as milliseconds.
- Timestamps from the same source are sometimes right and sometimes wrong: producer changed data types, SDKs, or precision between versions; a batch mixes data from multiple sources.
- Timestamps lose fractional precision: the application rounded to seconds/milliseconds before sending; InfluxDB cannot recover lost precision.

With signed 64-bit nanosecond timestamps, the representable range is roughly from 1677-09-21 to 2262-04-11 UTC. If the converted result falls outside this range, check precision and overflow before investigating queries ([InfluxQL time syntax](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

## 2. Check Precision by Write API and InfluxDB Generation

There is no single default rule across every endpoint. Always check the exact path, `precision` parameter, and timestamp format in each request.

| Product/endpoint | Default precision | Common precision values |
|---|---|---|
| InfluxDB 1.x `POST /write` | Nanoseconds | `n`, `u`, `ms`, `s`, `m`, `h` |
| InfluxDB 2.x `POST /api/v2/write` | Nanoseconds | `ns`, `us`, `ms`, `s` |
| InfluxDB 3 `POST /api/v3/write_lp` | `auto` (inferred by magnitude) | `second`, `millisecond`, `microsecond`, `nanosecond` |
| InfluxDB 3 compatibility `/write` | Per v1 API, defaults to nanoseconds | Use v1 conventions |
| InfluxDB 3 compatibility `/api/v2/write` | Per v2 API, defaults to nanoseconds | Use v2 conventions |

InfluxDB 1.x and 2.x do not infer units from timestamp length: if precision is omitted, they assume nanoseconds. InfluxDB 3 Core has auto-detection on its native write endpoint; current documentation describes magnitude thresholds: under `5e9` is seconds, under `5e12` is milliseconds, under `5e15` is microseconds, and otherwise nanoseconds. For integrations requiring predictable results, pass precision explicitly rather than relying on auto-detection, especially when batches involve multiple producers or historical data ([v3 precision and auto-detection table](https://docs.influxdata.com/influxdb3/core/api/write-data/)).

### 2.1. Examples Writing Data with Correct Precision

The line protocol line below has a millisecond timestamp:

```text
temperature,site=hcmc value=29.5 1704074400000
```

InfluxDB 1.x:

```bash
curl --request POST \
  'http://localhost:8086/write?db=metrics&precision=ms' \
  --header 'Content-Type: text/plain' \
  --data-binary 'temperature,site=hcmc value=29.5 1704074400000'
```

InfluxDB 2.x:

```bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=ORG&bucket=metrics&precision=ms' \
  --header 'Authorization: Token <TOKEN>' \
  --header 'Content-Type: text/plain' \
  --data-binary 'temperature,site=hcmc value=29.5 1704074400000'
```

InfluxDB 3 Core native API:

```bash
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=metrics&precision=millisecond' \
  --header 'Authorization: Bearer <TOKEN>' \
  --header 'Content-Type: text/plain' \
  --data-binary 'temperature,site=hcmc value=29.5 1704074400000'
```

Examples use placeholder tokens; retrieve credentials from your test environment's secret store. With InfluxDB 3 compatibility endpoints, select the unit per the corresponding v1 or v2 contract. Do not change endpoints and forget to update the `precision` parameter.

### 2.2. Do Not Mix Precisions Within the Same Batch

A single `precision` parameter applies to the entire request/batch. Never send some lines in milliseconds and others in nanoseconds in the same payload expecting the server to infer per line. Normalize at the producer or split into separate requests with their own precision.

Also check:

- Timestamps are integers with no thousands separators, decimal points, or scientific notation.
- Do not pass date/time strings as if they were epochs.
- Do not multiply timestamps multiple times across adapter layers.
- Do not take a millisecond epoch and append `Z` without converting it to an actual RFC3339 string.
- Do not use query output precision settings to infer write request precision.

### 2.3. Notes on Generating Timestamps in Applications

Different runtimes return time in different units:

| Platform | Common API | Returned unit |
|---|---|---|
| JavaScript | `Date.now()`, `Date.getTime()` | Milliseconds |
| Python | `time.time()` | Floating-point seconds |
| Python | `time.time_ns()` | Integer nanoseconds |
| Go | `time.Now().UnixNano()` | Nanoseconds |
| Java | `Instant.toEpochMilli()` | Milliseconds |
| Java | `Instant.getEpochSecond()` and `getNano()` | Seconds and nanosecond fraction |

JavaScript `Number` cannot accurately represent all current nanosecond integers because nanosecond timestamps exceed the safe integer limit. Do not compute `Date.now() * 1_000_000` with `Number` and assume the trailing digits stay accurate. Use `BigInt` when you need to build a nanosecond epoch:

```javascript
const epochMs = BigInt(Date.now());
const epochNs = epochMs * 1_000_000n;
const line = `temperature,site=hcmc value=29.5 ${epochNs}`;
```

In Python, prefer `time.time_ns()` when nanoseconds are needed. Avoid taking `datetime.timestamp()` (float), multiplying by one billion, and expecting nanosecond accuracy; floating-point arithmetic rounds digits. If the source only has milliseconds, send milliseconds with `precision=ms` instead of padding zeros to fabricate precision.

## 3. Distinguish UTC from Local Time

InfluxDB operates on absolute timestamps in UTC. A timezone is a way of displaying an instant for humans or calendar rules, not an arbitrary addition/subtraction applied to stored data.

Same instant example:

```text
2024-01-01T02:00:00Z
2024-01-01T09:00:00+07:00
```

Both strings represent the same instant. When writing, send properly converted epoch timestamps or time strings with explicit offsets via a supporting application/SDK layer. Do not send `2024-01-01 09:00:00` assuming the server knows it is Vietnam time. Offsetless strings can be interpreted as UTC per API/query semantics; avoid ambiguous timestamps.

### 3.1. Double-Adding or Double-Subtracting Offsets

For Vietnam time UTC+07:00:

- Convert local time to UTC: subtract 7 hours.
- Convert UTC to local time: add 7 hours.

If a device sends `09:00+07:00` and the app subtracts 7 hours before attaching `+07:00`, the instant shifts by an extra 7 hours. If data is already UTC and the dashboard treats it as local time and converts again, viewers also see an offset error.

Log three values at the producer: source time, source offset/timezone, and converted UTC instant. Cross-check against the displayed time of a specific point rather than inferring from an overview dashboard screenshot.

### 3.2. Choose Timezones by IANA Name

For business logic aligned to local calendar days, use IANA timezone names such as `Asia/Ho_Chi_Minh`, `Europe/Berlin`, or `America/New_York`. A fixed offset like `-05:00` cannot represent regions with daylight saving time (DST), because the offset changes seasonally.

Vietnam currently uses UTC+07:00 year-round. However, systems serving users across multiple countries should still store business timezone names rather than hand-coding DST rules with fixed offsets.

## 4. Verify the Query Time Range

A properly written point may still not show up because the query selects a different window. During diagnosis, separate three values:

- **Event time:** when the event actually happened on the device/application.
- **Ingestion time:** when InfluxDB received the point.
- **Query time range:** the time window requested by the query or dashboard.

If data arrives 20 minutes late while keeping event time, a “last 15 minutes” query will not contain it. If the producer omits the timestamp, InfluxDB uses the host's UTC time at write time; ingestion time then replaces event time ([line protocol v1](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/), [line protocol v3](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)).

### 4.1. Half-Open Intervals Prevent Boundary Duplicates

For a window from `t0` to `t1`, the generally safe filter is:

```text
time >= t0 AND time < t1
```

Half-open intervals include the start time and exclude the end time. Adjacent windows will not double-count points on the boundary. If you use `<= t1` for the first window and `>= t1` for the second, a point right at `t1` can appear in both results.

Query languages have different rules:

| Language | How time is specified | Interval bounds |
|---|---|---|
| InfluxQL | `WHERE time >= ... AND time < ...` | Operators chosen by author |
| Flux | `range(start: ..., stop: ...)` | `start` inclusive, `stop` exclusive |
| InfluxDB 3 SQL | `WHERE time >= ... AND time < ...` | Operators chosen by author |

Notably, integers in Flux `range()` are interpreted as Unix timestamps in **seconds**; integer epochs in InfluxQL default to **nanoseconds**. Never copy an epoch integer from InfluxQL to Flux without converting units ([Flux range](https://docs.influxdata.com/flux/v0/stdlib/universe/range/), [InfluxQL time syntax](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

### 4.2. Example Queries Across Generations

InfluxQL:

```sql
SELECT "value"
FROM "temperature"
WHERE "site" = 'hcmc'
  AND time >= '2023-12-31T17:00:00Z'
  AND time <  '2024-01-01T17:00:00Z'
ORDER BY time ASC
```

Flux:

```flux
from(bucket: "metrics")
    |> range(
        start: 2023-12-31T17:00:00Z,
        stop: 2024-01-01T17:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and r.site == "hcmc"
    )
    |> keep(columns: ["_time", "_value", "site"])
```

SQL in InfluxDB 3:

```sql
SELECT time, value, site
FROM temperature
WHERE site = 'hcmc'
  AND time >= '2023-12-31T17:00:00Z'
  AND time <  '2024-01-01T17:00:00Z'
ORDER BY time
```

These queries select 2024-01-01 in Vietnam time, i.e., from 00:00 on Jan 1 to before 00:00 on Jan 2 UTC+07. Converted to UTC, that range is 17:00 on 2023-12-31 to before 17:00 on 2024-01-01. For local days in regions with DST, compute both bounds using a timezone/IANA library rather than assuming every day is exactly 24 hours long.

### 4.3. Query Defaults May Exclude Future Data

- In Flux, `range()` defaults `stop` to `now()`; points with future timestamps are not returned unless a greater `stop` is set.
- In InfluxQL, queries with `GROUP BY time()` default to an upper bound of `now()`; viewing future data requires specifying an explicit upper bound.
- In SQL, omitting time conditions altogether can scan huge volumes of data; when investigating, use a bounded range or an appropriate `LIMIT`.

Thus, if a point falls in the future because a producer's clock is running fast, default queries may miss it. Temporarily widen the query range to confirm, then fix the source clock; do not turn widened ranges into a permanent workaround for clock skew ([Flux range](https://docs.influxdata.com/flux/v0/stdlib/universe/range/), [InfluxQL time zone and query range v3](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

## 5. Timezones in Each Query Language

### 5.1. InfluxQL: `tz()` Alters Returned Timestamp Formatting

By default InfluxDB stores and returns timestamps in UTC. The `tz('Asia/Ho_Chi_Minh')` clause attaches the timezone offset to timestamps in the result. It does not convert timestamps in `WHERE time ...` from local time to UTC.

Example:

```sql
SELECT "value"
FROM "temperature"
WHERE time >= '2023-12-31T17:00:00Z'
  AND time <  '2024-01-01T17:00:00Z'
tz('Asia/Ho_Chi_Minh')
```

The filter still uses UTC instants. The `tz()` clause formats returned timestamps with the local offset. Changing `tz()` while keeping an already shifted filter still selects the wrong range ([InfluxQL time zone v1](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/), [InfluxQL time zone v3 Core](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

### 5.2. Flux: `location` Affects Window Boundaries

Flux stores `_time` values in UTC. The `location` option affects only window boundaries, particularly across DST transitions. It does not change timestamps in the `_time` column.

Example creating daily windows in Vietnam time:

```flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "metrics")
    |> range(start: -7d)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> aggregateWindow(every: 1d, fn: mean, createEmpty: false)
```

Verify the running Flux version before using newer packages/functions. `timezone.location()` exists since Flux 0.134.0. If a query uses `aggregateWindow` by day/month, decide whether business windows follow UTC or local time; the two choices yield different boundaries ([timezone.location](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/), [Flux options](https://docs.influxdata.com/flux/v0/spec/options/)).

### 5.3. InfluxDB 3 SQL: Adjust Filter Bounds Using `AT TIME ZONE`

The timestamp type in InfluxDB 3 SQL represents UTC. `AT TIME ZONE` can convert a local timestamp literal into an instant for use in `WHERE` clauses. It does not automatically convert values in the returned `time` column to the viewer's timezone; the display application must format for the required timezone.

```sql
SELECT time, value
FROM temperature
WHERE time >= '2024-01-01 00:00:00'::TIMESTAMP
                   AT TIME ZONE 'Asia/Ho_Chi_Minh'
  AND time <  '2024-01-02 00:00:00'::TIMESTAMP
                   AT TIME ZONE 'Asia/Ho_Chi_Minh'
ORDER BY time
```

Do not confuse `AT TIME ZONE` with fixing already-written data. If stored timestamps are wrong, identify and fix them at the source or execute a controlled backfill ([SQL basic query and timezone](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/), [SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/)).

## 6. Check Source Clocks and Write Latency

Even when precision and timezone are right, unsynchronized device or server clocks still produce skewed timestamps.

Check:

- Clocks on devices, Telegraf hosts, applications, InfluxDB hosts, and schedulers.
- Whether NTP/chrony or Windows Time is running; last sync time and current offset.
- Whether containers use the host clock; whether a resumed VM has clock drift.
- Devices losing connectivity, buffering, and backfilling old data; event time differs from ingestion time.
- Whether the application creates timestamps in the frontend/browser and sends them to a backend in a different timezone.
- Imported/backfilled data carrying historical timestamps while the dashboard queries only recent windows.

InfluxDB uses the host's UTC time to assign timestamps when line protocol omits them. InfluxData documentation recommends syncing hosts with NTP to avoid recording inaccurate times ([line protocol reference v1](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)).

Do not automatically overwrite event timestamps with ingestion time when clock skew is discovered. First determine which field is event time, which is ingest time, the magnitude of skew, and whether true times can be reconstructed from source logs.

## 7. End-to-End Diagnostic Workflow

Follow this order to avoid patching queries when the data itself was written incorrectly.

### Step 1: Pick a Traceable Reference Point

Select an event with a verifiable source time, such as a device log showing `2024-01-01T09:00:00+07:00`. Record:

- Device/host ID and measurement/table.
- Field value(s) to identify the point.
- Event time at source and source timezone/offset.
- Integer timestamp before serialization.
- Actual serialized line protocol.
- Endpoint, `precision` query parameter, and request timestamp.

Do not rely solely on an aggregated dashboard as evidence; take one raw point and trace it through every layer.

### Step 2: Independently Convert the Timestamp

Convert the source timestamp to UTC using a standard library, then compare with the RFC3339 string. Check the epoch length/magnitude to spot unit errors. If results differ by factors of roughly 1,000, 1,000,000, or 1,000,000,000, suspect precision.

For values outside the 1677–2262 nanosecond range, check for overflow and unit errors before fixing data.

### Step 3: Compare Payload and Write API

Inspect the actual request in application logs or traces:

- Is the path `/write`, `/api/v2/write`, or `/api/v3/write_lp`?
- Is `precision` passed explicitly?
- Are parameters stripped or overridden by a proxy/client?
- Does the SDK convert units before sending?
- Does a batch mix timestamps from multiple producers with different precisions?

Write a single test line into a test database/table using a known timestamp and explicit precision. Do not attempt bulk edits of production data just to validate a hypothesis.

### Step 4: Read Back the Stored Timestamp

Query the exact measurement/table, remove unnecessary tag filters, and use a broad but bounded UTC range. Compare the returned timestamp with the expected UTC instant. If possible, display in `RFC3339` or a human-readable format to avoid misreading nanosecond epochs.

- If the point lands in 1970 or an abnormal year: revisit precision and serialization.
- If the point has the right UTC instant but displays shifted by hours: inspect client/dashboard timezone settings.
- If the point has the right timestamp but the query does not return it: move to checking the query range.

### Step 5: Inspect Query and Dashboard

Temporarily use explicit UTC bounds instead of relying on a time picker:

- Set `start` and `stop` explicitly.
- Verify start/stop boundaries and inclusive/exclusive behavior.
- Compare against `now()` and the latest timestamp.
- Check whether the dashboard applies a relative range, timezone, variables, or custom macros.
- Check whether the query uses `GROUP BY time()`, `aggregateWindow`, `fill`, or offsets that alter bucketing.

If a broad query returns data while the dashboard does not, the fault lies in dashboard filters/display or query mismatch. If even a broad query yields no points, check retention, source data, and write responses.

### Step 6: Check Retention and Expired Data

InfluxDB 1.x uses retention policies; InfluxDB 2.x uses bucket retention; InfluxDB 3.x uses database retention periods depending on product/edition. Points older than retention may have been deleted, so widening the query range cannot recover them.

Compare event timestamps against retention, deletion policies, backups, and backfill schedules. Do not confuse expired data with data merely outside the time picker.

### Step 7: Verify the Fix with Control Data

After fixing the producer/query, test at least:

- A new event with a valid timestamp.
- An event with a different timezone offset or on a day boundary.
- An event with sub-second milli/micro/nanosecond components if required by the use case.
- A late-arriving or backfilled event.
- Adjacent query windows having neither gaps nor duplicates at boundaries.

Document precision, timezone, query ranges, and before/after results to prevent regressions during SDK, Telegraf, or InfluxDB upgrades.

## 8. Quick Symptom and Resolution Table

| Symptom | First cause to check | Verification step |
|---|---|---|
| New points appear in 1970 | ms/us interpreted as ns | Check magnitude and `precision` parameter |
| Points far in the future | s/ms/ns unit mismatch; multiplied twice | Convert epoch to RFC3339, check overflow |
| All points shifted by exactly 7 hours | Local time vs UTC confused; offset applied twice | Compare offset RFC3339 string against UTC instant |
| Wrong only on certain devices | Device clock skew or different firmware serialization | Compare NTP, payloads, and SDKs per device |
| Query has data, dashboard is blank | Different time picker, timezone, variable, or macro | Copy actual query, pin explicit UTC start/stop |
| Query misses only future data | Default `stop` is `now()` or upper bound too early | Add an upper bound greater than target timestamp |
| Local-day query misses several hours | Day bounds computed in UTC instead of local timezone | Convert local 00:00 to UTC on both ends |
| Backfilled data does not show up | Range only queries recent data or retention expired it | Check event time, retention, and query range |
| Timestamp lost fractional part | Producer rounded to seconds/milliseconds | Check timestamp generation API and numeric type |
| Flux results differ from InfluxQL | Epoch integer units or `range` stop semantics differ | Flux integers are seconds; `stop` is exclusive |
| Point lacked source timestamp | Server assigned UTC receipt time | Check whether line protocol included a timestamp |
| Partial batch error on v3 write | Bad precision/payload on some lines or different API semantics | Read response body and inspect individual lines |

## 9. Real-World Example: Device in Vietnam Recorded on Wrong Day

A sensor in Ho Chi Minh City records temperature at 09:00 on 2024-01-01. Firmware generates millisecond epoch `1704074400000`, but the application calls the v2 endpoint without adding `precision=ms`.

**Symptom:** the request may be accepted, yet queries find the point in 1970. An operator suspects a dashboard timezone bug and adds `tz('Asia/Ho_Chi_Minh')`; the result remains wrong because the timestamp was already stored inaccurately at write time.

**Resolution:**

1. Read the raw payload and confirm timestamps are in milliseconds.
2. Confirm `/api/v2/write` defaults to nanoseconds when precision is omitted.
3. Resend a test line with `precision=ms` to a test database; read back the RFC3339 timestamp and confirm `2024-01-01T02:00:00Z`.
4. Fix producer configuration to always pass the right precision; audit other batches and writers sharing the SDK.
5. If stored data must be repaired, define the affected point range, export backups, conversion rules, and a controlled delete/rewrite procedure. Do not backfill an entire measurement without proving scope and safe idempotency.
6. Query Jan 1 in Vietnam time using the UTC window from `2023-12-31T17:00:00Z` to before `2024-01-01T17:00:00Z`.
7. Confirm the dashboard uses the same UTC window and display timezone.

**Expected result:** new points are stored at the true UTC instant, the dashboard displays 09:00 Vietnam time, and local-day queries retrieve the full day's data.

## 10. Precautions When Repairing Misrecorded Historical Data

Fixing historical timestamps is a high-impact data operation. Before proceeding:

- Back up or export the affected data range.
- Establish the source of truth: device timestamps, application logs, or upstream systems.
- Determine whether the error is a constant offset (e.g., 7-hour shift) or varying precision across batches.
- Distinguish modifying timestamps from modifying display timezones. If the UTC instant is correct and only formatting is wrong, do not rewrite data.
- Check for potential point collisions after conversion. Multiple distinct points can collapse onto the same series/timestamp after rounding.
- Test on a copy; compare point counts, field values, tag sets, and time ranges before/after.
- Document rollback plans and monitor writers so new data does not keep getting written wrongly.

For historical data stored with wrong precision, the original timestamp cannot always be recovered. If original timestamps were rounded or digits were lost, upstream data is needed for recovery; do not pad zeros and treat them as real precision.

## 11. Preventive Operations Checklist

- [ ] Contract between producers and InfluxDB explicitly defines epoch unit and timezone.
- [ ] All writers use explicit precision; v3 auto-detection is evaluated per data source.
- [ ] Each batch uses only one precision.
- [ ] Timestamps are constructed with integer types of sufficient precision; JavaScript uses `BigInt` for nanosecond epochs.
- [ ] Data sources are NTP-synced; clock skew is monitored.
- [ ] Event time and ingest time are clearly distinguished.
- [ ] All date-time strings carry explicit offsets or timezones.
- [ ] Queries use explicit UTC instants; local-day ranges are converted via a timezone database.
- [ ] Flux integer ranges are understood as seconds; InfluxQL epoch integers default to nanoseconds.
- [ ] Queries specify an upper bound when inspecting future data.
- [ ] Dashboard timezone and time picker are verified independently of the query.
- [ ] Retention policy / bucket / database retention matches business query ranges.
- [ ] Tests cover day boundaries, window boundaries, and late-arriving data.

## Official References

- [InfluxDB 1.x: line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
- [InfluxDB 1.x: Write API and precision](https://docs.influxdata.com/influxdb/v1/api/write/)
- [InfluxDB 1.x: time syntax and timezone](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
- [InfluxDB 2.x: line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB 2.x: time and timezone queries](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/time-and-timezone/)
- [InfluxDB 3 Core: write API and precision by endpoint](https://docs.influxdata.com/influxdb3/core/api/write-data/)
- [InfluxDB 3 Core: line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [InfluxDB 3 Core: InfluxQL time syntax and timezone](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)
- [InfluxDB 3 Core: SQL query and AT TIME ZONE](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/)
- [InfluxDB 3 Core: SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/)
- [Flux: range()](https://docs.influxdata.com/flux/v0/stdlib/universe/range/)
- [Flux: timezone.location()](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/)
- [Flux: options and location](https://docs.influxdata.com/flux/v0/spec/options/)
