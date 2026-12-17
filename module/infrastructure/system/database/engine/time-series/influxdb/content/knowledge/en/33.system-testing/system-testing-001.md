# Creating Sample Datasets with Independently Computed Expected Results

> **Chapter:** System Testing  
> **Scope:** Designing small, fixed, and reproducible test datasets for InfluxDB; computing expected results using an oracle independent of the database; using the same fixture to verify writes, queries, timestamps, aggregations, and edge cases across InfluxDB v1, v2, and v3.

## 1. Why an Independent Expected Result Is Needed

A test that only runs a query on InfluxDB and compares its output against another query on InfluxDB itself can miss common-mode bugs. If timestamps are written incorrectly, both queries can still return the same wrong result. If an aggregate formula is written incorrectly in both the production query and the test query, the test still passes even though the business logic is wrong.

An **independent expected result** is a result computed from the original fixture using a method that does not depend on the engine under test. The proper workflow is:

1. Define inputs with fixed timestamps and values.
2. Compute count, sum, average, min, max, and distribution directly from the inputs.
3. Record the expected output before loading any data.
4. Run queries against InfluxDB and compare them with the locked expected output.

Do not take the database output as the expected result and use it to validate the database itself. Doing so only checks internal consistency, not correctness.

## 2. Goals of a Golden Fixture

A good fixture should have the following characteristics:

- **Small:** few enough lines that a tester can calculate the values by hand.
- **Fixed:** no `now()`, random values, or runtime-generated timestamps.
- **Comprehensive coverage:** multiple tag sets, multiple fields, missing fields, negative numbers, zero, boundary values, and timestamps right at boundaries.
- **Independently computable:** the oracle does not call InfluxDB or the query under test.
- **Versioned:** changing the fixture or expected result must create a new revision.
- **Scoped:** specifies database/bucket, measurement/table, time range, precision, and mapping.
- **Reproducible:** loading the same fixture into a clean environment must produce the exact same result.

A golden fixture is reference data for functional testing. High-volume load data, long-running synthetic datasets, and performance benchmarks should be separate suites; do not make a golden fixture so large that its expected values can no longer be verified by hand.

## 3. Separating Fixture, Oracle, and Assertion

| Component | Question Answered | Example |
|---|---|---|
| Fixture | What input does the system receive? | 7 lines of line protocol with fixed timestamps |
| Oracle | If processed correctly, what must the result be? | 6 points in the window; average temperature 11.0 |
| Assertion | How do we prove the actual result matches expected? | Compare count, timestamp, field value, and aggregates by key |

A single fixture can be loaded into multiple InfluxDB versions. The oracle is computed upfront and shared across all targets; only the query adapter changes for InfluxQL, Flux, or SQL.

### 3.1. Do Not Use the Query Under Test to Build the Oracle

If the goal is to test `AVG(temp_c)`, do not run `SELECT AVG(temp_c)` on a source InfluxDB and treat that output as the expected value for the target InfluxDB. Compute the sum and element count from the source fixture:

\[
\operatorname{avg}(x)=\frac{\sum_{i=1}^{n}x_i}{n}
\]

Then verify that the query engine returns the right values, the right groups, and the right windows.

### 3.2. Storing Expected Results as Test Data

In a full project, fixtures and oracles can be stored as CSV/JSON or test resources under the same revision. This lesson presents the fixture and expected values directly in the documentation so learners can copy, verify, and integrate them into a test harness. There is no need to create extra files in the knowledge module.

## 4. Choosing a Schema for the Sensor Example

We define a `sensor_reading` measurement/table with the following schema:

| Component | Name | Type | Role |
|---|---|---|---|
| Measurement / table | `sensor_reading` | String | Observation group |
| Tag | `device_id` | String | Identifies the device |
| Tag | `site` | String | Identifies the site |
| Field | `temp_c` | Float | Temperature in Celsius |
| Field | `humidity_pct` | Float | Relative humidity percentage; one point intentionally omits this field |
| Field | `alarm` | Boolean | Alarm state |
| Field | `state` | String | Device state |
| Field | `sample_seq` | Signed integer | Sample sequence number |
| Timestamp | `time` | Unix time | UTC observation timestamp |

The two tags `device_id` and `site` are dimensions used for filtering and grouping. The measured values, statuses, and sequence numbers are fields. `humidity_pct` is omitted from one point to test sparse fields. Do not write `humidity_pct=0` in place of a missing field because zero is a valid value with a different meaning.

## 5. Fixed Sample Dataset

### 5.1. Choosing the Time Range

Use a fixed UTC date:

- `start = 2026-11-01T00:00:00Z`
- `stop = 2026-11-01T00:01:00Z`
- The test interval is half-open `[start, stop)`: inclusive of start, exclusive of stop.
- Line protocol timestamps are written in Unix nanoseconds.

The main points are spaced 10 seconds apart. One sentinel point lies exactly at `stop` to verify that the upper boundary is not mistakenly included in the window.

### 5.2. Line Protocol Fixture

~~~text
sensor_reading,device_id=dev-01,site=lab temp_c=20.0,humidity_pct=50.0,alarm=false,state="normal",sample_seq=1i 1793491200000000000
sensor_reading,device_id=dev-01,site=lab temp_c=22.0,humidity_pct=52.0,alarm=false,state="normal",sample_seq=2i 1793491210000000000
sensor_reading,device_id=dev-01,site=lab temp_c=24.0,alarm=true,state="warning",sample_seq=3i 1793491220000000000
sensor_reading,device_id=dev-02,site=warehouse temp_c=0.0,humidity_pct=40.0,alarm=false,state="normal",sample_seq=4i 1793491230000000000
sensor_reading,device_id=dev-02,site=warehouse temp_c=-2.0,humidity_pct=44.0,alarm=false,state="normal",sample_seq=5i 1793491240000000000
sensor_reading,device_id=dev-02,site=warehouse temp_c=2.0,humidity_pct=48.0,alarm=true,state="warning",sample_seq=6i 1793491250000000000
sensor_reading,device_id=dev-03,site=warehouse temp_c=99.0,humidity_pct=99.0,alarm=true,state="warning",sample_seq=7i 1793491260000000000
~~~

The first six lines belong to the test window. The seventh line is a sentinel at exact `stop`; querying `[start, stop)` must exclude this line. If the query also returns `dev-03`, the time predicate or boundary semantics are wrong.

### 5.3. Why the Fixture Uses These Values

- `20`, `22`, `24` form a group with an integer average and easy-to-verify min/max.
- `0`, `-2`, `2` test zero, negative numbers, and arithmetic around zero.
- `humidity_pct` is absent on the third point of `dev-01`, distinguishing missing from zero.
- `alarm` and `state` test boolean and string types.
- `sample_seq` tests integers and sequence summation.
- Two `device_id` values across two different `site` values test group-by across multiple tag dimensions.
- `dev-03` at the exact stop timestamp tests the half-open interval.
- Fixed timestamps ensure tests produce the same output across multiple runs.

### 5.4. Verifying Fixture Timestamps

| Point | UTC | Unix nanoseconds | In range? |
|---|---|---:|---|
| dev-01 / 1 | 00:00:00 | 1793491200000000000 | Yes |
| dev-01 / 2 | 00:00:10 | 1793491210000000000 | Yes |
| dev-01 / 3 | 00:00:20 | 1793491220000000000 | Yes |
| dev-02 / 4 | 00:00:30 | 1793491230000000000 | Yes |
| dev-02 / 5 | 00:00:40 | 1793491240000000000 | Yes |
| dev-02 / 6 | 00:00:50 | 1793491250000000000 | Yes |
| dev-03 / 7 | 00:01:00 | 1793491260000000000 | No, exact stop |

These values are in Unix nanoseconds. If writing the fixture with another precision, convert the timestamps to that unit or declare the matching precision; do not change these numbers while still declaring `ns`.

## 6. Computing Expected Results Independently by Hand

The oracle is computed directly from the six lines inside `[start, stop)`, before querying the database.

### 6.1. Point and Field Value Counts

| Scope | Points | `temp_c` | `humidity_pct` | `alarm` | `state` | `sample_seq` |
|---|---:|---:|---:|---:|---:|---:|
| Full fixture | 7 | 7 | 6 | 7 | 7 | 7 |
| Window `[start, stop)` | 6 | 6 | 5 | 6 | 6 | 6 |
| Sentinel at `stop` | 1 | 1 | 1 | 1 | 1 | 1 |

The `dev-01` point at `00:00:20` is still a point even though `humidity_pct` is missing. Therefore, the point count in the window is 6, while the humidity value count is 5.

### 6.2. Expected Temperature

Values in the window:

\[
[20,\ 22,\ 24,\ 0,\ -2,\ 2]
\]

Independent calculation:

\[
\text{sum}=20+22+24+0-2+2=66
\]

\[
\text{count}=6,\quad \text{mean}=66/6=11.0
\]

\[
\text{min}=-2.0,\quad \text{max}=24.0
\]

### 6.3. Expected Humidity

The `humidity_pct` field appears in only five points:

\[
[50,\ 52,\ 40,\ 44,\ 48]
\]

\[
\text{sum}=50+52+40+44+48=234
\]

\[
\text{count}=5,\quad \text{mean}=234/5=46.8
\]

\[
\text{min}=40.0,\quad \text{max}=52.0
\]

### 6.4. Expected Results by Device

| Device | Site | Point count | Temp count | Temp sum | Temp mean | Temp min | Temp max | Humidity count | Humidity mean |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| dev-01 | lab | 3 | 3 | 66 | 22.0 | 20.0 | 24.0 | 2 | 51.0 |
| dev-02 | warehouse | 3 | 3 | 0 | 0.0 | -2.0 | 2.0 | 3 | 44.0 |
| Total | — | 6 | 6 | 66 | 11.0 | -2.0 | 24.0 | 5 | 46.8 |

The overall mean must be calculated as the sum of values divided by the total sample count: `(66 + 0) / 6 = 11`. Do not take an unweighted average of the two device means: `(22 + 0) / 2 = 11` only happens to match because each device has three samples. If devices have different sample counts, the two methods will differ.

### 6.5. Expected Boolean, String, and Integer Distributions

Across the six points:

| Field | Value | Count |
|---|---|---:|
| `alarm` | `false` | 4 |
| `alarm` | `true` | 2 |
| `state` | `normal` | 4 |
| `state` | `warning` | 2 |
| `sample_seq` | Sum | 21 |
| `sample_seq` | Min / max | 1 / 6 |

This is an independent oracle that can be verified by directly counting the six fixture lines.

## 7. Independent Oracle Using a Pure Script

For fixtures larger than a few dozen lines, a small script can read the raw fixture and compute expected results without calling InfluxDB. The script must not read data from database query outputs; it only processes the canonical defined input records.

~~~python
from collections import defaultdict

START_NS = 1793491200000000000
STOP_NS = 1793491260000000000

rows = [
    ("dev-01", 1793491200000000000, 20.0, 50.0, False, "normal", 1),
    ("dev-01", 1793491210000000000, 22.0, 52.0, False, "normal", 2),
    ("dev-01", 1793491220000000000, 24.0, None, True, "warning", 3),
    ("dev-02", 1793491230000000000, 0.0, 40.0, False, "normal", 4),
    ("dev-02", 1793491240000000000, -2.0, 44.0, False, "normal", 5),
    ("dev-02", 1793491250000000000, 2.0, 48.0, True, "warning", 6),
    ("dev-03", 1793491260000000000, 99.0, 99.0, True, "warning", 7),
]

selected = [
    row for row in rows
    if START_NS <= row[1] < STOP_NS
]

by_device = defaultdict(list)
for row in selected:
    by_device[row[0]].append(row)

def stats(values):
    return {
        "count": len(values),
        "sum": sum(values),
        "mean": sum(values) / len(values),
        "min": min(values),
        "max": max(values),
    }

temps = [row[2] for row in selected if row[2] is not None]
humidity = [row[3] for row in selected if row[3] is not None]

assert len(selected) == 6
assert stats(temps) == {
    "count": 6, "sum": 66.0, "mean": 11.0,
    "min": -2.0, "max": 24.0
}
assert stats(humidity) == {
    "count": 5, "sum": 234.0, "mean": 46.8,
    "min": 40.0, "max": 52.0
}
assert len(by_device["dev-01"]) == 3
assert len(by_device["dev-02"]) == 3
assert "dev-03" not in by_device

print("Independent oracle: PASS")
~~~

The script above is an example of building an oracle from a fixture, not a migration tool or query client. In a real test harness, parse the single fixture file directly rather than maintaining two separate copies of the data (line protocol and a Python list) without synchronization checks. You can store the fixture in canonical CSV/JSON and generate both the line protocol and the oracle from the same source; the expected values must still be computed by code independent of InfluxDB.

## 8. Loading the Same Fixture into Each InfluxDB Generation

Before loading, create a dedicated test database/bucket named `system_test`. Do not use a production bucket. Grant the token read/write permissions only for the test resource; never put real tokens into fixture files or CI logs.

### 8.1. InfluxDB v1

OSS v1 example on localhost:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=system_test&rp=autogen&precision=ns" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @golden.lp
~~~

If authentication is enabled, use the v1 instance's auth mechanism and inject secrets from the environment. Verify that the database and retention policy already exist; do not let the server auto-assign timestamps because the fixture requires fixed timestamps.

### 8.2. InfluxDB v2

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=system_test&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @golden.lp
~~~

The token must have write permission to the `system_test` bucket. The v2 API defaults precision to `ns`, but in tests always declare it explicitly so the fixture does not rely on defaults.

### 8.3. InfluxDB 3 Core

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=system_test&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @golden.lp
~~~

The v3 endpoint accepts line protocol. For this fixture, declare `precision=nanosecond` so every timestamp value is interpreted accurately. If using the CLI, pass `--precision ns`; do not rely on auto-detection when testing timestamps.

### 8.4. Verifying That the Write Was Accepted

An HTTP success status only confirms that the request was processed according to endpoint semantics; inspect response bodies/headers, rejected lines, or partial-write details if the API can accept a batch partially. Record:

- Endpoint and product/version.
- Database/bucket and precision.
- Number of fixture lines sent.
- HTTP status and response body with sensitive information redacted.
- UTC timestamp, test run ID, and fixture revision.
- Read-back query results.

Do not use non-durable write options such as `--no-sync` in tests that verify durability or write acknowledgement. Such options can return a response before the WAL is synced, preventing the test from measuring the intended guarantee.

## 9. Queries and Expected Outputs by Generation

The goal of the queries below is to return results comparable against the oracle computed in Section 6. Use the same time range `[2026-11-01T00:00:00Z, 2026-11-01T00:01:00Z)` and the same tag grouping.

### 9.1. InfluxDB v1 — InfluxQL

Count, mean, min, and max of temperature by device:

~~~sql
SELECT
    COUNT("temp_c"),
    MEAN("temp_c"),
    MIN("temp_c"),
    MAX("temp_c")
FROM "autogen"."sensor_reading"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-01T00:01:00Z'
GROUP BY "device_id", "site";
~~~

Expected:

| device_id | site | count temp | mean temp | min | max |
|---|---|---:|---:|---:|---:|
| dev-01 | lab | 3 | 22.0 | 20.0 | 24.0 |
| dev-02 | warehouse | 3 | 0.0 | -2.0 | 2.0 |

Count humidity separately:

~~~sql
SELECT COUNT("humidity_pct")
FROM "autogen"."sensor_reading"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-01T00:01:00Z'
GROUP BY "device_id", "site";
~~~

Expected count is 2 for `dev-01` and 3 for `dev-02`. InfluxQL `COUNT(field)` counts non-null field values, making it suitable for testing sparse fields.

### 9.2. InfluxDB v2 — Flux

Count records and compute mean temperature by device:

~~~flux
from(bucket: "system_test")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-01T00:01:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temp_c"
    )
    |> group(columns: ["device_id", "site"])
    |> mean()
~~~

Expected `_value` is 22.0 for `dev-01` and 0.0 for `dev-02`. Change `mean()` to `count()` to get 3 records per device. For humidity, filter `_field == "humidity_pct"`; expected counts are 2 and 3.

Flux tables are partitioned by group key. If the query does not group by `device_id`, data from the two devices may be merged and the result will remain syntactically valid while violating the test intent.

### 9.3. InfluxDB 3 — SQL

Count rows and compute temperature aggregates:

~~~sql
SELECT
    device_id,
    site,
    COUNT(*) AS point_rows,
    AVG(temp_c) AS mean_temp,
    MIN(temp_c) AS min_temp,
    MAX(temp_c) AS max_temp,
    SUM(sample_seq) AS seq_sum
FROM sensor_reading
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-01T00:01:00Z'
GROUP BY device_id, site
ORDER BY device_id, site;
~~~

Expected:

| device_id | site | point_rows | mean_temp | min_temp | max_temp | seq_sum |
|---|---|---:|---:|---:|---:|---:|
| dev-01 | lab | 3 | 22.0 | 20.0 | 24.0 | 6 |
| dev-02 | warehouse | 3 | 0.0 | -2.0 | 2.0 | 15 |

Count non-null humidity values:

~~~sql
SELECT device_id, site, COUNT(*) AS humidity_count
FROM sensor_reading
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-01T00:01:00Z'
  AND humidity_pct IS NOT NULL
GROUP BY device_id, site
ORDER BY device_id, site;
~~~

Expected is 2 for `dev-01/lab` and 3 for `dev-02/warehouse`. The InfluxDB 3 SQL aggregate `COUNT(expression)` has engine-specific semantics and the documentation notes that counts include nulls; to count non-nulls, filter with `column IS NOT NULL` first. Do not assume SQL `COUNT(column)` in InfluxDB 3 behaves identically to other SQL engines.

### 9.4. Verifying the Stop Boundary

~~~sql
SELECT COUNT(*) AS boundary_rows
FROM sensor_reading
WHERE time = TIMESTAMP '2026-11-01T00:01:00Z';
~~~

Expected `boundary_rows = 1`. The main query using an exclusive stop must return 6 rows, not 7. This separate check catches bugs where `< stop` is replaced with `<= stop` or where the wrong time range is used.

## 10. Canonical Expected Output Table

This table is the canonical oracle for the test harness to read or for testers to cross-check. Values must not be updated from database output.

### 10.1. Overall Aggregates in the Time Range

| Metric | Expected |
|---|---:|
| Point count | 6 |
| Temperature count | 6 |
| Temperature sum | 66.0 |
| Temperature mean | 11.0 |
| Temperature min / max | -2.0 / 24.0 |
| Humidity non-null count | 5 |
| Humidity sum | 234.0 |
| Humidity mean | 46.8 |
| Humidity min / max | 40.0 / 52.0 |
| Alarm false / true | 4 / 2 |
| State normal / warning | 4 / 2 |
| Sample sequence sum | 21 |
| Point at exact stop boundary | 1, excluded from main range |

### 10.2. Computing the Overall Mean Correctly

Both devices have the same sample count in this fixture, so the mean of device means coincidentally equals the overall mean. In real fixtures with unequal sample counts, compute:

\[
\bar{x}_{all}=\frac{\sum_{d}\sum_{i=1}^{n_d}x_{d,i}}{\sum_d n_d}
\]

Do not take a simple average of device means if each device has a different sample count. This is a common mistake when testing group-by and rollup queries.

### 10.3. Expected State Checks

| Device | Alarm false | Alarm true | State normal | State warning |
|---|---:|---:|---:|---:|
| dev-01 | 2 | 1 | 2 | 1 |
| dev-02 | 2 | 1 | 2 | 1 |
| Total | 4 | 2 | 4 | 2 |

For booleans and strings, compare occurrence counts by value and tag group. Do not coerce booleans to strings in the test adapter and compare against native types if the schema test needs to confirm data types.

## 11. Edge Cases That Should Have Separate Fixtures

Do not make the main golden fixture hard to read by cramming every possible error into a single batch. Keep the base fixture small, then add dedicated fixtures for each risk group.

| Test ID | Additional Data | Expected / Assertion |
|---|---|---|
| T-BOUNDARY-01 | Points at exact `start` and exact `stop` | Start is included; stop is excluded for `[start, stop)` |
| T-SPARSE-01 | One point missing `humidity_pct` | Point still exists; humidity non-null count decreases by one |
| T-ZERO-01 | Field with value `0.0` | Zero remains a valid value, not treated as missing |
| T-NEGATIVE-01 | Field with negative values | Min and sum accurately reflect negative numbers |
| T-PRECISION-01 | Same instant expressed in s/ms/us/ns | After conversion, all resolve to the same UTC instant |
| T-TYPE-01 | Send string into an existing float field | Write rejected or schema conflict reported per version |
| T-TAG-01 | Two devices with identical field values | Grouping splits cleanly by tag |
| T-DUPLICATE-01 | Two writes with same table/measurement, tag set, and timestamp | Verify version duplicate semantics; do not expect deterministic overwrite on v3 |
| T-ORDER-01 | Write out-of-order events | Time query returns chronological order, not arrival order |
| T-LATE-01 | Write an older event after watermark | Event appears at its event time and is not assigned receive time |
| T-EMPTY-01 | Time window with no points | Query handles empty/missing according to business rules |
| T-BATCH-01 | Batch containing one malformed/type-error line | Record accepted/rejected/partial write per endpoint |

### 11.1. Duplicates Must Be Tested Separately

In InfluxDB 3, point identity is table, tag set, and timestamp. Duplicate writes can merge field sets; if two writes set the same field with different values, the overwrite outcome is not guaranteed deterministic. Therefore:

- Do not put conflicting lines into the main golden fixture and expect every run to yield the same result.
- Use a dedicated database for duplicate tests.
- Verify the behavior documented for the version rather than asserting “last write wins” when the engine makes no such guarantee.
- If a last-value view is required, use unique event timestamps or an append-only model.

### 11.2. Precision Is a Property of the Request, Not Just the Timestamp Number

An epoch integer does not self-describe whether it is seconds or nanoseconds. The fixture must record precision in both the manifest and the request. If a timestamp is in seconds but the API interprets it as nanoseconds, the event can land in 1970; if multiplied a second time, the event jumps to the wrong time.

## 12. Assertions and Tolerances

### 12.1. Layered Assertions

Run assertions in order from structure to semantics:

1. **Schema:** table/measurement, tag keys, field keys, and field types.
2. **Point set:** point count and set of keys `(measurement/table, sorted tags, timestamp)`.
3. **Timestamp:** min/max, boundaries, precision, and UTC instants.
4. **Exact field values:** integers, strings, and booleans.
5. **Numeric values:** floats, sum, mean, min, max, and percentiles.
6. **Query behavior:** group keys, window boundaries, empty windows, and sort order.
7. **Error behavior:** malformed input, type conflicts, auth failures, and partial writes.

If layer 2 assertions fail, do not rely solely on layer 5 aggregates; aggregates can match even when one point is missing and another extra point was added.

### 12.2. Float Tolerance

Do not compare floats via display strings or arbitrary rounding. Use both absolute and relative error bounds:

\[
|actual-expected|\leq
\max(\epsilon_{abs},\epsilon_{rel}\times|expected|)
\]

For example, this fixture has expected temperature mean 11.0 and humidity mean 46.8. For raw data copy tests, you can require a tiny tolerance or exact match per normalized representation. For aggregations whose evaluation order differs, the tolerance must be approved by the business owner.

Do not loosen tolerance after a test fails just to turn the pipeline green. If tolerance is changed, record the justification, unit of measurement, approver, and test revision.

### 12.3. Compare Key Sets Before Comparing Values

Normalize each row to a key:

`(table, sorted tag values, timestamp_ns)`

Compare three sets:

- `source_only`: keys present in the fixture but missing from query results.
- `target_only`: extra keys or keys outside the time range.
- `common`: keys present on both sides; compare field values.

Once the key sets match, compare field values and aggregates. This separates missing-point, extra-point, wrong-tag, and wrong-value bugs.

## 13. Environment Isolation and Test Cleanup

### 13.1. Give Each Run Its Own Namespace

Prefer creating a dedicated database/bucket per test run, such as `system_test_<run_id>`. If reusing a fixed name, delete prior data via API/test harness before loading and verify a clean environment. Never drop databases/buckets shared with other developers.

### 13.2. Tests Must Be Idempotent

Repeated test runs must produce identical results. However, writing the same line protocol again into the same database is not always equivalent to resetting the data:

- Points with the same identity may merge or overwrite fields depending on version semantics.
- Leftover data from an earlier run can inflate counts.
- Omitting a field in a new write does not automatically remove the old field from an existing point.

Thus, resetting the test database/bucket before each run is the easiest approach to control. If resetting is not possible, use the run ID as an intentional tag dimension and filter strictly on that run ID in every query.

### 13.3. Do Not Use Dynamic Data in Golden Tests

Avoid `now()`, `Date.now()` timestamps, unseeded random numbers, unpersisted random UUIDs, and dependencies on the CI host timezone. If dynamic data testing is needed, use a fixed seed and store the seed alongside the fixture revision; expected values must still be deterministically reproducible from that seed.

### 13.4. Test Durability Separately from Query Visibility

Write responses, WAL acknowledgement, flush/compaction, and query visibility are distinct milestones depending on engine and version. If a test targets durability, define the exact acknowledgement milestone being verified and use an appropriate write mode; do not run in fast/no-sync mode and conclude data is durable.

## 14. Organizing the Test Harness

The test harness should decouple canonical test data from database connectivity. That way the same fixture and oracle can run across multiple engines and versions without rewriting expected-value calculations.

### 14.1. Components

| Component | Responsibility | Must Not Do |
|---|---|---|
| Fixture loader | Loads fixture into test database/bucket | Generate random timestamps or alter expected values |
| Query adapter | Runs equivalent InfluxQL, Flux, or SQL query | Derive expected values from database output |
| Result normalizer | Normalizes row order, timestamps, numeric types, and nulls | Round values before assertions unless authorized |
| Independent oracle | Computes expected values from source fixture | Call InfluxDB or read query results |
| Assertion layer | Compares schema, point keys, values, and aggregates | Ignore mismatches without an approved waiver |
| Report writer | Records test ID, version, query, mismatches, and run ID | Log tokens or secrets |

### 14.2. Execution Flow

~~~mermaid
flowchart TD
    A[Fixture revision] --> B[Independent oracle]
    A --> C[Load into isolated InfluxDB]
    C --> D[Version-specific query adapter]
    D --> E[Normalize actual result]
    B --> F[Assertion layer]
    E --> F
    F --> G{All assertions pass?}
    G -->|Yes| H[Write test report PASS]
    G -->|No| I[Write mismatch report FAIL]
~~~

### 14.3. Sample Test Runner Pseudocode

~~~python
def test_sensor_reading(client, fixture, expected):
    database = create_isolated_database()
    try:
        write_fixture(client, database, fixture, precision="ns")
        actual_schema = inspect_schema(client, database)
        actual_rows = query_sensor_summary(client, database)

        assert_schema(actual_schema, expected["schema"])
        assert_rows(actual_rows, expected["by_device"])
        assert_boundary(client, database, expected["boundary"])
    finally:
        drop_isolated_database(database)
~~~

This is an illustrative structure. In a real implementation, `write_fixture` and `query_sensor_summary` are version-specific adapters; `expected` is independently computed from the fixture and version-controlled. Cleanup only deletes resources created by the current test run.

### 14.4. Normalizing Output Before Assertions

Query results may differ in row ordering or serialized numeric types. The normalizer should:

- Sort by tag keys and timestamp before comparing row sets.
- Normalize timestamps to UTC epoch ns.
- Normalize integer/unsigned/float values per defined types.
- Preserve distinctions among null, missing, zero, false, and empty string.
- Apply tolerance only to designated numeric fields.
- Keep query text and parameters in the test report for reproducibility.

Do not normalize by dropping tags, dropping timestamps, or rounding all fields; doing so can mask bugs the test is meant to catch.

## 15. System Test Matrix from the Golden Fixture

| Test Group | Input | Independent Expected | Main Assertion |
|---|---|---|---|
| Write API | 7 lines of line protocol | 7 points accepted per fixture | Status, accepted/rejected, read-back |
| Time range | 6 points + sentinel at stop | 6 points in `[start, stop)` | Exclusive stop |
| Tag grouping | dev-01, dev-02, dev-03 | 3 groups unfiltered; 2 groups in window | Devices not merged |
| Sparse field | One point omitting `humidity_pct` | Point exists; humidity non-null count minus one | Missing distinct from zero |
| Numeric aggregate | Temperatures with negative/zero/positive | Sum 66, mean 11, min -2, max 24 | Numeric values |
| Boolean/string | alarm and state | false/true 4/2; normal/warning 4/2 | Types and distributions |
| Integer | sample_seq 1..6 | Sum 21 | Exact integer |
| Precision | Same instant in s/ms/us/ns | Equal UTC instants | Precision mapping |
| Duplicate | Two writes with same table/measurement, tag set, and timestamp | Per version duplicate semantics | No deterministic overwrite assumption on v3 |
| Type conflict | Write wrong type to field | Error or version-specific schema behavior | Error response |
| Empty window | Interval with no points | No rows or fill per business rules | Missing-window semantics |
| Retry | Resend batch | Matches idempotency/duplicate design | No unexpected duplicate data |

### 15.1. Functional Tests and Performance Tests Have Different Criteria

The golden fixture verifies correctness. To test throughput and latency, create a separate workload with point counts, cardinality, batch sizes, concurrency, and retention representative of production. Do not use a 7-line fixture to conclude InfluxDB can sustain millions of points per second.

### 15.2. Negative Tests and Malformed Input

Create dedicated error fixtures, such as:

- Line protocol missing a field set.
- Timestamp with wrong precision or out of valid range.
- Field type conflicting with existing schema.
- Tags/fields containing special characters left unescaped.
- A batch with one invalid line among valid lines.
- A token lacking write permission for the database/bucket.

The expected outcome is not merely “request failed.” Record the exact HTTP status, response body/error class, accepted/rejected line counts, and post-request data state. Partial-write semantics vary by endpoint and version, so check against the exact API documentation.

## 16. Lab Exercise: Creating a Test Case with an Independent Oracle

**Task:** Test the `sensor_reading` measurement/table on any InfluxDB version using the fixture from Section 5.

### Step 1 — Lock the Test Manifest

Record product/version, database/bucket, fixture revision, timestamp precision `ns`, time range `[start, stop)`, query language, and test run ID.

### Step 2 — Compute the Oracle Before Loading

Record the key expected values:

- Point count in range: 6.
- Temperature sum/mean/min/max: 66 / 11.0 / -2 / 24.
- Humidity non-null count/mean: 5 / 46.8.
- Alarm false/true: 4 / 2.
- State normal/warning: 4 / 2.
- Boundary point at stop: 1, but outside the range.

If the tester cannot yet explain these numbers directly from the seven fixture lines, do not run assertions yet.

### Step 3 — Create an Isolated Environment

Create a new test database/bucket, verify there is no stale data, and use a token scoped strictly to the test resource.

### Step 4 — Load the Fixture

Send the line protocol with precision `ns`. Save the HTTP status, response, and number of lines sent. Do not enable partial-write mode if testing batch atomicity; if the endpoint only supports partial writes, parse the accepted/rejected result per documentation.

### Step 5 — Run the Query Adapter

Run the version-appropriate query: InfluxQL for v1, Flux for v2, SQL or InfluxQL for v3. Use the same time range and group keys.

### Step 6 — Compare Expected and Actual

Compare schema, point count, field counts, timestamps, values, and aggregates. On mismatch, record the specific key and time window; do not merely report “expected 6, actual 5.”

### Step 7 — Verify the Sentinel

Query specifically for timestamp `2026-11-01T00:01:00Z`. Expect one row. The main range query must exclude this row.

### Step 8 — Save the Report and Clean Up

Save the test report containing fixture revision, engine version, query text, expected, actual, mismatches, and UTC timestamp. Drop the run's isolated database/bucket after saving the report.

## 17. Reading Failed Results and Isolating Defects

| Symptom | Root Cause Group to Check |
|---|---|
| Point count is 5 instead of 6 | One line rejected, wrong time range, wrong database/bucket, or required field missing |
| Point count is 7 instead of 6 | Inclusive stop boundary, sentinel counted in range, or stale data not cleaned up |
| Temp count right but mean wrong | Wrong field value, wrong group key, unit conversion error, or duplicate conflict |
| Humidity count is 6 instead of 5 | Missing coerced to zero/default, bad fixture import, or query counting nulls unexpectedly |
| Only one device is wrong | Tag mapping, group key, or tag filter |
| Timestamps off by a factor of billions | Incorrect s/ms/us/ns precision declaration |
| Timestamps off by several hours | Local timezone/UTC conversion or event time replaced with receive time |
| Query returns one group instead of two | Missing group-by `device_id` or incorrect Flux group key |
| Results change across runs | Database not reset, duplicate conflict, dynamic data, or non-isolated test |
| HTTP success but missing points | Partial write, rejected line, batch parsing, or querying wrong resource |

Every test fix must preserve the old failure report and record a new revision. Do not edit expected values to match actuals without proving the original fixture or oracle was wrong.

## 18. Golden Test Acceptance Checklist

- [ ] Fixture has a revision and fixed timestamps.
- [ ] Measurement/table, tags, fields, and data types are documented.
- [ ] Time range and boundary semantics are explicitly stated.
- [ ] Precision is explicitly declared at the write API/CLI.
- [ ] Expected counts are computed independently from the fixture.
- [ ] Expected sum/mean/min/max are verified by hand or an external oracle.
- [ ] Missing is distinct from zero; null is distinct from false/empty string.
- [ ] Expected values are broken down by tag group and time window.
- [ ] Query adapter matches the InfluxDB version and query language.
- [ ] Partial writes and duplicate semantics are handled per version.
- [ ] Test database/bucket is isolated and safely cleaned up.
- [ ] Report includes query, engine version, fixture revision, and mismatch details.
- [ ] Correctness golden test is not used as a substitute for performance benchmarks.

## 19. Self-Assessment Questions

1. Why should expected results not be taken from a query on a source InfluxDB?  
   **Answer:** A bug can exist in both source and target or in shared query logic; an independent oracle catches common-mode errors.

2. If the fixture has 7 lines but the range query returns 6 points, is that data loss?  
   **Answer:** No, if the seventh line sits right at the stop of the half-open interval `[start, stop)`.

3. Why is a point with `temp_c` but without `humidity_pct` still a point?  
   **Answer:** A point requires at least one field; other fields may be absent. Field count is not synonymous with point count.

4. What is the expected humidity count for the fixture?  
   **Answer:** 5, because one of the six points in range omits the humidity field.

5. Why should duplicate overwrites not be used in a v3 golden fixture?  
   **Answer:** When the same table/tag set/timestamp has conflicting field values, overwrite behavior is not deterministic.

6. Why must queries group by `device_id`?  
   **Answer:** Otherwise, metrics from both devices can be merged, masking grouping errors.

7. Why must precision be fixed in tests?  
   **Answer:** The same epoch number represents completely different instants if the API misinterprets the unit.

8. When should float tolerance be used?  
   **Answer:** When floating-point error is permitted by business requirements; tolerance must specify units and an approver.

9. Why does each test run need its own database?  
   **Answer:** To prevent stale data or parallel tests from skewing counts and to protect shared data.

10. Can a golden fixture prove production throughput?  
    **Answer:** No. It verifies correctness; throughput requires dedicated benchmark workloads.

## 20. Official References

1. [InfluxDB 3 Core line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
2. [InfluxDB 3 Core write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
3. [InfluxDB 3 Core write best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
4. [InfluxDB 3 Core SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/).
5. [InfluxDB 3 Core InfluxQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/).
6. [InfluxDB 3 Core SQL basic queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
7. [InfluxDB OSS v2 write data](https://docs.influxdata.com/influxdb/v2/get-started/write/).
8. [InfluxDB OSS v2 line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
9. [InfluxDB OSS v1 line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
10. [InfluxDB OSS v1 InfluxQL aggregate functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/).
11. [Flux count function](https://docs.influxdata.com/flux/v0/stdlib/universe/count/).

**Closing Principle:** A reliable golden test must have a fixed fixture, an independently computed oracle, clear assertions by point/tag/time/field, and reproducible results. When a query fails, fix the root cause or mapping with evidence; never modify expected values just to legitimize database output.
