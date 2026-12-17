# Common Schema Anti-Patterns and Verification with Sample Data

> **Chapter:** Schema Design. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson progresses from InfluxDB data modeling mistakes for metrics, sensors, and events to a workflow for **proving a schema works using sample fixtures**. Key topics include measurements/tables, tags, fields, timestamps, cardinality, data types, duplicate-point bugs, Telegraf, and operational checks. Examples are separated for InfluxDB **1.x/InfluxQL**, **OSS 2.x/Flux**, and **3 Core/SQL**.

## 1. Objectives and Assessment Approach

After studying this lesson, learners can:

1. Read a schema contract to identify measurement/table, tag keys/values, field keys/types/units, and timestamp/precision.
2. Spot common mistakes: embedding source metadata into measurement/key names, swapping tag/field roles, high cardinality on TSM, key collisions, type conflicts, and wrong time precision.
3. Distinguish **InfluxDB 3 Core** traits: overly wide/sparse tables, first-write column order, and duplicate writes lacking last-write-wins guarantees.
4. Build small fixtures with precomputed expectations, run write/readback tests, and compare **expected results** against raw/aggregate queries.
5. Use Telegraf to validate data contracts directly in the pipeline and enforce quality gates before promoting schemas to production.

A sound schema must **answer business questions with simple queries**, preserve units and time semantics, and operate reliably under real load. Workflow:

~~~mermaid
flowchart TD
  A["Dashboard, metric, and alert questions"] --> B["Schema contract: table, tags, fields, time"]
  B --> C["Fixtures and precomputed answers"]
  C --> D["Write to test database/bucket"]
  D --> E["Raw + aggregate readback"]
  E --> F{"Correct counts, values, and semantics?"}
  F -- "No" --> G["Analyze schema/ingest/query errors"]
  G --> B
  F -- "Yes" --> H["Check cardinality, latency, retention"]
  H --> I["Approve schema and monitor"]
~~~

## 2. Concept and Version Map

Illustrative line protocol point:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=61.0,healthy=true 1704067200000000000
~~~

| Part | Role | Verification Question |
| --- | --- | --- |
| **weather** | Measurement in 1.x/2.x, equivalent to table in 3 Core | Does it group measurements of the same semantics? |
| **site, sensor** | Identity/context tags, string values | Frequently filtered/grouped? Reasonable combinations? |
| **temperature_c, humidity_pct, healthy** | Fields: float, float, boolean | Consistent types/units? Are mean/max operations valid? |
| **1704067200000000000** | Timestamp ns = 2024-01-01T00:00:00Z | Is event time valid UTC with declared precision? |

The 2024 timestamp only illustrates syntax. In short-retention labs, generate timestamps close to the current execution time.

| Characteristic | InfluxDB 1.x (OSS/Enterprise) | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Data layout | Database + retention policy | Organization + bucket/retention | Database + table/retention |
| Query used here | **InfluxQL** | **Flux**, plus InfluxQL compatibility via DBRP mapping | **SQL** or InfluxQL; **no Flux support** |
| Primary engine | TSM | TSM | Arrow/DataFusion, Parquet/object storage |
| Tags/fields | Tags indexed; field values not equivalently indexed | Similar to 1.x TSM | Different columnar engine; handles high tag cardinality significantly better |
| Notable schema risks | Series cardinality, intra-shard type conflicts | Series cardinality, field/key changes | Wide/sparse tables, column count, type conflicts, point keys |
| Duplicate points | Union fields; overlapping fields use TSM newer-write semantics | Union fields; similar to TSM | Union fields; overlapping fields have **no last-write-wins guarantee** |

Cloud and Enterprise editions can differ in APIs, quotas, retention, and features. Never infer version solely from port 8086/8181, as ports can be customized or fronted by compatibility APIs.

## 3. Catalog of 13 Common Anti-Patterns

| Code | Anti-Pattern | Consequence | Data-Driven Check |
| --- | --- | --- | --- |
| **S01** | Measurement/table name contains sensor/site | Many tables/measurements, hard aggregate queries | Does adding a new sensor force query edits? |
| **S02** | Field/tag key contains source values | Field explosion, wide schema | Can you average `temperature_c` using one field name? |
| **S03** | Measurements as tags; filterable metadata as fields | Wrong type, awkward queries | Try filtering a sensor and running `AVG(temperature)`. |
| **S04** | Random per-request `request_id`/UUID tag | High cardinality on 1.x/2.x | Estimate combinations and monitor index/series. |
| **S05** | Mixing completely different schemas into one table | Wide/sparse tables, many NULLs on 3.x | Count columns and NULL ratios. |
| **S06** | Changing field types on write | Write errors, inconsistent queries | Test float vs. string in an isolated test table. |
| **S07** | Mixing units or inconsistent tag/key casing | Wrong means, split groups | Compare converted values and canonical names. |
| **S08** | Wrong timestamp/precision/timezone | Data lands at wrong time or outside retention | Query raw time and compare against event time. |
| **S09** | Two events share timestamp + tag set | Key collision/overwrites | Write two points and read them back. |
| **S10** | Same name used for tag key and field key | Ambiguous queries; 3 Core raises column conflict | Check key uniqueness before writing. |
| **S11** | Replacing missing data with 0 or stale values | Corrupted dashboards and alerts | Compare raw, `COUNT`, freshness, and `fill`. |
| **S12** | Ignoring retention, points/s, and downsampling | Storage/cost overruns or missing history | Size volume and test historical queries. |
| **S13** | Testing only one happy-path sample without negative fixtures | Breaks on new sources or dirty data | Test bad types, missing fields, duplicates, late arrivals. |

Multiple mistakes often appear together. Separate **correctness bugs** (°C/°F mix-ups, collisions, lost points) from **operability issues** (cardinality, wide tables, query latency). Fixing performance must never alter measurement semantics.

## 4. Reference Schema Contract

Context: two sensors **th-07** and **th-08** at site **hn-01** measuring temperature and humidity every **10 seconds**. Dashboards must filter by sensor, calculate mean/max temperature, and detect silent sensors.

| Attribute | Type | Rule |
| --- | --- | --- |
| measurement/table **schema_lab_weather** | Fixed name | Groups only environmental readings of the same kind. |
| **site** | String tag | Canonical lowercase code, e.g., `hn-01`. |
| **sensor** | String tag | Stable source identifier used in `GROUP BY`/filters. |
| **temperature_c** | Float field, °C | Never switch to string or °F across samples. |
| **humidity_pct** | Float field, % | Range-validated to fit device specs. |
| **healthy** | Boolean field | `false` is a real status observation, not missing data. |
| **time** | Unix UTC, explicit precision | Measurement timestamp; track ingest lag separately. |

This is an **application contract**; InfluxDB does not automatically enforce rules like plausible temperatures or inventory membership. Those checks belong in the producer, Telegraf, or pipeline.

Naming comparison:

~~~text
# Avoid: measurement varies per sensor
weather_hn01_th07 temperature_c=25.0
weather_hn01_th08 temperature_c=28.0

# Prefer: stable measurement, source in tag
weather,site=hn-01,sensor=th-07 temperature_c=25.0
weather,site=hn-01,sensor=th-08 temperature_c=28.0
~~~

Comment lines starting with **#** are explanatory only; never send them in line protocol payloads.

## 5. Standard Fixture: Six Points and Precomputed Answers

Sample data has two sensors across three timestamps **T0 = now − 30s**, **T1 = now − 20s**, **T2 = now − 10s**:

| Timestamp | Sensor | temperature_c | humidity_pct | healthy |
| --- | --- | ---: | ---: | --- |
| T0 | th-07 | 24.0 | 60.0 | true |
| T1 | th-07 | 26.0 | 61.0 | true |
| T2 | th-07 | 25.0 | 62.0 | true |
| T0 | th-08 | 27.0 | 65.0 | true |
| T1 | th-08 | 29.0 | 66.0 | true |
| T2 | th-08 | 28.0 | 67.0 | false |

**Exact expected results:** total **6 points**, **2 sensors**, **3 points** per sensor; `th-07` mean = **25.0 °C**, `th-08` mean = **28.0 °C**, overall mean = **26.5 °C**. Min = **24.0 °C**, max = **29.0 °C**; exactly **one `healthy=false`**. Having three fields on a point does not mean three separate time observations.

Practice only in a **dedicated database/bucket named `schema_lab`** and a new measurement/table **`schema_lab_weather`**. Re-running multiple times within 10 minutes pushes `COUNT` above 6. Use a fresh test environment per run or narrow the time filter; never touch production data.

### 5.1. Generating Payloads with Recent Timestamps

The commands below use **Bash/POSIX shell**; PowerShell requires corresponding Unix time math and variables. Precision is **seconds**, declared explicitly on write:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30))
T1=$((NOW - 20))
T2=$((NOW - 10))

cat <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

Giving each reading a distinct timestamp avoids accidental point-key collisions. If you **omit timestamps**, servers typically assign ingestion time, and you cannot reliably infer sample order from line order in a batch.

## 6. Writing the Fixture to the Right Version

Pick **one** branch; do not run Flux on 3 Core or 3 Core SQL on 1.x TSM. The lab database/bucket must already exist with retention covering recent timestamps.

### 6.1. InfluxDB 1.x — v1 API

Assume database **schema_lab** exists, 1.x server on port 8086, and appropriate auth config. Bash command:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30)); T1=$((NOW - 20)); T2=$((NOW - 10))
curl -sS -i -X POST \
  "http://localhost:8086/write?db=schema_lab&precision=s" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

If the server enforces authentication, supply credentials via your setup's standard mechanism; never commit passwords to a repository.

### 6.2. InfluxDB OSS 2.x — `/api/v2/write` API

Assume **organization `training`**, **bucket `schema_lab`**, environment variable **`INFLUX_TOKEN`** with write permission, and 2.x server on 8086:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30)); T1=$((NOW - 20)); T2=$((NOW - 10))
curl -sS -i -X POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=schema_lab&precision=s" \
  -H "Authorization: Token $INFLUX_TOKEN" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

HTTP **204** usually signals accepted write success. Always verify with a raw query afterward; token, org/bucket, or timestamp errors can still make dashboards look empty.

### 6.3. InfluxDB 3 Core — CLI

Assume InfluxDB 3 Core on 8181, database `schema_lab` created, and **`INFLUXDB3_TOKEN`** authorized to write:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30)); T1=$((NOW - 20)); T2=$((NOW - 10))
influxdb3 write --database schema_lab \
  --host http://localhost:8181 \
  --token "$INFLUXDB3_TOKEN" \
  --precision s <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

The 3 Core CLI supports **`--precision s`**. Table/column limits and existing schemas can affect writes. Never send malformed-schema experiments into a standard table.

## 7. Readback Queries and Verifiable Answers

### 7.1. InfluxDB 1.x — InfluxQL

Read raw data from database **schema_lab**:

~~~sql
SELECT "temperature_c", "humidity_pct", "healthy"
FROM "schema_lab_weather"
WHERE time >= now() - 10m
  AND "site" = 'hn-01'
~~~

Query point count and mean per sensor:

~~~sql
SELECT COUNT("temperature_c") AS "n",
       MEAN("temperature_c") AS "mean_c"
FROM "schema_lab_weather"
WHERE time >= now() - 10m
  AND "site" = 'hn-01'
GROUP BY "sensor"
~~~

Expected result for **a single fixture write**: `th-07` has **n = 3**, **mean_c = 25.0**; `th-08` has **n = 3**, **mean_c = 28.0**. InfluxQL returns results per series/tag group, not necessarily as a single SQL table with `sensor` as a column.

### 7.2. InfluxDB OSS 2.x — Flux

Query average temperature field:

~~~flux
from(bucket: "schema_lab")
  |> range(start: -10m)
  |> filter(fn: (r) =>
    r._measurement == "schema_lab_weather" and
    r._field == "temperature_c" and
    r.site == "hn-01"
  )
  |> group(columns: ["sensor"])
  |> mean()
  |> keep(columns: ["sensor", "_value"])
~~~

Count samples:

~~~flux
from(bucket: "schema_lab")
  |> range(start: -10m)
  |> filter(fn: (r) =>
    r._measurement == "schema_lab_weather" and
    r._field == "temperature_c"
  )
  |> group(columns: ["sensor"])
  |> count(column: "_value")
~~~

Expected: **two means = 25.0 and 28.0**, **count = 3 per sensor**. If you omit the `_field` filter, a point with three fields produces **three Flux rows**; counting across a multi-field stream and calling it sensor submission count is wrong.

### 7.3. InfluxDB 3 Core — SQL

~~~sql
SELECT
  sensor,
  COUNT(*) AS row_count,
  COUNT(temperature_c) AS temp_count,
  AVG(temperature_c) AS mean_c,
  MIN(temperature_c) AS min_c,
  MAX(temperature_c) AS max_c
FROM schema_lab_weather
WHERE time >= now() - INTERVAL '10 minutes'
  AND site = 'hn-01'
GROUP BY sensor
ORDER BY sensor;
~~~

Run with CLI **`influxdb3 query --database schema_lab`** or the matching query API. Expected table:

| Sensor | row_count | temp_count | mean_c | min_c | max_c |
| --- | ---: | ---: | ---: | ---: | ---: |
| th-07 | 3 | 3 | 25.0 | 24.0 | 26.0 |
| th-08 | 3 | 3 | 28.0 | 27.0 | 29.0 |

SQL **`COUNT(*)`** counts rows; **`COUNT(temperature_c)`** counts non-NULL temperatures. Both numbers match on the clean fixture because every row has `temperature_c`, yet they can diverge in sparse tables. **`DATE_BIN`** and `GROUP BY` can generate windowed reports once raw readback passes.

### 7.4. When Does a Verification Check Fail?

| Observation | Specific Investigation |
| --- | --- |
| Query returns empty | Check write status, endpoint, token, org/bucket/database, retention, timestamp/precision, query range. |
| Only one sensor appears | Missing/wrong `sensor` tag, wrong query filter, or two sources sharing one identity. |
| One sensor has 2 points | Dropped data, partial write failure, timestamp/tag-set collision, absent field. |
| More than 3 points per sensor | Fixture run multiple times or `-10m` window captured older test data. |
| Wrong mean | Mixed unrelated data, wrong unit, wrong field type, or overwritten points. |
| Flux returns 18 values | Likely viewing three fields across six points; filter `_field` before counting. |
| SQL shows many NULLs | Table mixes unrelated source types; parser dropped fields; sparse data. |

**Gate criterion:** explain query output directly from **exact source points**, never stop at "the write API returned 204."

## 8. S01–S03: Wrong Measurement Splitting, Key Naming, and Tag/Field Choices

### 8.1. S01 — Measurement/Table Name Holds Source Data

~~~text
# Anti-pattern
weather_hn01_th07 temperature_c=25.0
weather_hn01_th08 temperature_c=28.0

# Recommended schema
weather,site=hn-01,sensor=th-07 temperature_c=25.0
weather,site=hn-01,sensor=th-08 temperature_c=28.0
~~~

Consequence of the bad schema: measurement/table names grow with sensor count; "mean across all sensors at a site" requires unioning or regexing across measurements and becomes hard to maintain. **Verification test:** add sensor `th-09`; with the right schema, queries stay unchanged and only a new tag value appears. With the broken schema, a new source spawns a new measurement/table and breaks query logic.

### 8.2. S02 — Embedding Device IDs into Field or Tag Keys

~~~text
# Anti-pattern: field name embeds part of the data
weather temperature_th07=25.0,temperature_th08=28.0

# Separate attribute and value
weather,sensor=th-07 temperature_c=25.0
weather,sensor=th-08 temperature_c=28.0
~~~

Consequence: field key count grows, writing a single-field query across sensors becomes hard, and InfluxDB 3 ends up with a wide/sparse table. **Verification test:** write one query computing mean temperature across all sensors on a single field; if you need one expression per device, the schema encodes data inside column names.

### 8.3. S03 — Measurement as Tag, Filterable Identity as Field

~~~text
# Anti-pattern: temperature_c is a string tag; sensor is a string field
weather,temperature_c=25.0 sensor="th-07"

# Better fit for this workload
weather,sensor=th-07 temperature_c=25.0
~~~

Tag values are **string**-only and unsuitable for computing **`MEAN` temperature**. Making `sensor` a field makes per-device filtering awkward on TSM because fields are not indexed like tags. Still, **there is no rule that every ID must be a tag**: IDs changing per request must be weighed against cardinality.

**Verification:** compare simplicity and cost of `AVG(temperature_c) GROUP BY sensor` and filtering `th-07` over the same time window. Numeric aggregations must work without parsing temperature strings.

## 9. S04 — High Tag Cardinality and HTTP Metrics Design

In the **1.x/2.x TSM** engine, series cardinality is affected by measurement, tag set, and field key. If every HTTP request spawns a new `request_id` tag, series counts scale with requests, straining indexes, memory, and queries.

~~~text
# Anti-pattern for high-volume metrics
http_requests,service=api,request_id=req-000001 latency_ms=12.5
http_requests,service=api,request_id=req-000002 latency_ms=18.2

# Prefer bounded labels relevant to queries
http_requests,service=api,route=/orders,status_code=200 latency_ms=12.5
http_requests,service=api,route=/orders,status_code=500 latency_ms=18.2
~~~

The **`route`** label must be a **route template** like `/orders/{id}`, not a path holding concrete order IDs or user IDs. If individual `request_id` lookup is genuinely required, consider tracing/log systems; put it in a field only with a clear goal or evaluate a dedicated store for event-level queries.

Estimation example:

~~~text
2,000 sensors × 3 states × 4 measurement groups = up to 24,000 hypothetical combinations
~~~

This is the cross-product **assuming all combinations exist**, not necessarily the true series count. Field keys, correlations across tags, and actual ingested data determine the real number. Never blindly multiply value sets and claim an exact series count.

**3 Core difference:** the v3 engine handles high tag cardinality very differently from TSM; large numbers of tag values do not trigger the same 1.x/2.x index cost. Still, overly wide tables, too many tags in the primary key, scan volumes, storage, and query costs must be measured. Notably in **3 Core**, column order is set by **the first write to the table**; prioritize frequently filtered tags before creating the table to aid query efficiency.

## 10. S05–S07: Heterogeneous Tables, Data Types, and Units

### 10.1. S05 — One Table Mixing Too Many Record Types

~~~text
# Lines for anti-pattern analysis only; do not send to a standard table
telemetry,source=thermometer temperature_c=25.0
telemetry,source=router bytes_rx=12345i,packets_drop=3i
telemetry,source=app error_text="timeout",http_status=503i
~~~

The single `telemetry` measurement/table holds largely disjoint field sets. On **InfluxDB 3 Core**, many NULL columns produce a **sparse schema**; more field/tag keys push toward a **wide table** or configured column limits. On 1.x/2.x TSM, mixed semantics complicate queries/retention and can grow series.

**Fix:** split into homogeneous groups such as **`temperature`**, **`network`**, and **`application_errors`** when data types, lifecycles, and queries differ—without creating one table per sensor. **Verification:** on 3 Core, compare per-column NULL percentages over 1,000 sample rows, tag/field column counts, table count, and `SELECT` cost.

### 10.2. S06 — Field Types Changing Erratically

~~~text
# Float field
weather,sensor=th-07 temperature_c=25.0

# Anti-pattern: same field name switched to string
weather,sensor=th-07 temperature_c="25.0"

# Integer type requires suffix i
weather,sensor=th-07 retry_count=12i
~~~

On 1.x/2.x (TSM), type conflicts are rejected **within the same shard group**, though differing types across shard groups can still accumulate and complicate queries. On 3 Core, table columns hold strict consistent types; conflicting writes fail. **Never test malformed lines in a production measurement**: use a separate test table/measurement.

**Fix:** convert and validate types in the producer/Telegraf before writing. When temperature cannot be measured, omit `temperature_c` and emit a separate quality field (`healthy=false, error_code=17i`), never `temperature_c="N/A"`.

### 10.3. S07 — Inconsistent Units and Canonicalization

~~~text
# Anti-pattern: field name temperature lacks unit; sources mix C and F
weather,sensor=th-07 temperature=25.0
weather,sensor=th-08 temperature=77.0

# Same physical condition normalized to Celsius
weather,sensor=th-07 temperature_c=25.0
weather,sensor=th-08 temperature_c=25.0
~~~

**25 °C = 77 °F.** Averaging 25 and 77 as if they shared units is wrong. Field names should encode units (`temperature_c`) or enforce mandatory conversion before aggregation. Likewise, **`site=HN-01`** vs. **`site=hn-01`**, or **`sensor=TH-07`** vs. **`sensor=th-07`**, split into separate groups.

**Verification:** push the same physical reading in °C and °F through your parser and assert identical normalized `temperature_c`; audit unexpected/uppercase tag values and synonymous keys like `temp`, `temperature`, `temperature_c`.

## 11. S08 — Timestamps and Late-Arriving Data

The same instant UTC 2024-01-01T00:00:00Z:

| Precision | Unix Timestamp |
| --- | --- |
| s | 1704067200 |
| ms | 1704067200000 |
| us | 1704067200000000 |
| ns | 1704067200000000000 |

Sending **seconds** to an API expecting **nanoseconds** places points near 1970 or outside retention/time ranges. Sending nanoseconds with `precision=s` can overflow supported time bounds and get rejected. Native v3 APIs can auto-detect precision, yet in labs always **specify precision explicitly** to avoid ambiguity.

**Three times to keep distinct:** event time (when measured), ingest time (when server receives/writes), and query time (when analyzed). A sensor measuring at 10:00:00 whose link recovers at 10:00:40 produces late-arriving data; omitting the timestamp lets the server stamp 10:00:40, erasing true event time from history. Store in UTC and convert timezones only at display time.

**Verification:** points written with T0/T1/T2 must appear inside the `-10m` window on readback. If missing, check raw time, precision, timezone, clock drift, retention, and tag filters. Monitor **freshness**, **ingest lag**, and **coverage** separately. Returning a result from `LAST` does not prove a sensor is still online, as `LAST` can return an old sample.

## 12. S09 — Duplicate Point Identity and Merged Events

Typical point identity is **measurement/table + tag set + timestamp**; field keys **do not** create new identities.

~~~text
# Two lines with the same identity; NOT guaranteed to remain two independent events
device_status,device=th-07 state="online" 1704067200000000000
device_status,device=th-07 state="offline" 1704067200000000000
~~~

**1.x/2.x TSM** unions field sets and, for conflicting fields, typically keeps the newer write per TSM semantics. **InfluxDB 3 Core** also unions field sets yet **does not guarantee the later-written field value wins** on duplicate identity: flush/compaction can yield non-deterministic results. Hence, **never rely on same-time point overwrites as reliable `UPDATE`s** on 3 Core.

**Sound design:** metrics need sufficiently granular real timestamps and source-identifying tag sets; event logs need event-identification mechanisms compatible with load and lookup needs. If two events truly occur simultaneously, a unique ID may be needed—weigh high-cardinality cost on TSM, or use a dedicated event/tracing store. Never increment timestamps artificially to fake event times and dodge collisions without documenting a convention.

**Safe negative fixture:** write the two lines above to a **new lab table** and read back. The verification takeaway is confirming they are not counted as two independent events—and on 3 Core, **never** depend on the second line winning.

## 13. S10 and S11 — Colliding Key Names, Missing Values, and False Alerts

### 13.1. S10 — Tag Key and Field Key Share the Same Name

~~~text
# Anti-pattern: status appears in both tags and fields
device_status,device=th-07,status=ok status="healthy"
~~~

In **InfluxDB 3 Core**, tags and fields become table columns; matching names cause a **column conflict** and failed writes. In 1.x/2.x, this causes query ambiguity and should also be avoided. Name keys by true meaning: e.g., **`health_code`** as field and **`source_type`** as tag if they represent two separate attributes.

**Verification:** diff the schema's tag keys and field keys to ensure zero overlap before sending the first request. An intentional single-line error test in an isolated lab table should demonstrate the **exact version's behavior**; never use 3 Core's error text to interpret 1.x behavior.

### 13.2. S11 — 0, false, Missing Fields, and Absent Points

~~~text
# Real point with temperature equal to 0 °C
weather,sensor=th-07 temperature_c=0.0

# Point with another field, yet lacking temperature_c
weather,sensor=th-07 healthy=false,error_code=17i

# No line sent: no point at expected time
~~~

These are three distinct states:

- **`temperature_c=0.0`:** valid numeric measurement, included in `COUNT` and mean.
- **`healthy=false` without `temperature_c`:** evidence of sensor status exists, yet no temperature reading exists.
- **No point:** possible disconnect, ingest failure, stopped sensor, expired retention, late arrival, or overly strict query filter.

InfluxDB line protocol **has no literal `NULL`** for writing fields. After a Flux `pivot` or in 3 Core SQL, omitted fields appear as **`NULL`**. Never substitute **0** for NULL or missing readings, which drags down means, hides gaps, and can silence alerts.

**Version-specific verification:** 3 Core SQL uses **`COUNT(*)`** and **`COUNT(temperature_c)`**; 2.x Flux filters **`_field == "temperature_c"`** before counting; 1.x InfluxQL uses **`COUNT("temperature_c")`**. To detect a sensor that has sent **zero points at all**, compare against an expected inventory/heartbeat list rather than just `GROUP BY` over existing series.

### 13.3. What Happens When Data Is Filled?

A 1-minute window has **6 expected slots** yet receives only **4 temperature samples**. The mean of those 4 samples is 25 °C. If a pipeline fills 0 into the two missing slots and recomputes the mean, the result becomes **`(25 × 4 + 0 × 2) / 6 = 16.67 °C`**, no longer representing what the sensor measured.

**Best practice:** store **`observed_count`**, **`expected_count`**, **`coverage`**, **`mean_observed`**, **`min`**, **`max`**, and an **`estimated`** label if interpolated. No-data/low-coverage alerts must examine actual measurements and pipeline health. **Flux `fill()`** only replaces NULLs in existing rows; **InfluxQL `fill()`** and **SQL `DATE_BIN_GAPFILL`** cannot automatically identify a silent sensor without an expected-source list.

## 14. S12 — Write Rate, Retention, and Downsampling

Before finalizing a schema, size by **points and fields**, not dashboard count. Example: **1,200 sensors**, each sending **1 point with 3 fields every 15 seconds**:

~~~text
Points/second = 1,200 / 15         = 80 points/s
Points/day    = 80 × 86,400        = 6,912,000 points/day
14 days raw                        = 96,768,000 points
~~~

That is the count of **logical points**, not 3× points just because each point has three fields. Disk footprint also depends on tag count, cardinality, compression, storage engine layout, retention, and replication; measure under real workloads.

Proposed lifecycle matching application needs:

| Tier | Data | Cadence | Example Retention | Purpose |
| --- | --- | --- | --- | --- |
| raw | temperature_c, humidity_pct, healthy | 15 seconds | 14 days | Detailed sample diagnostics. |
| summary_5m | min/max/mean/sum/count, quality | 5 minutes | 90 days | Daily dashboards and trend detection. |
| summary_1h | min/max/sum/count | 1 hour | 12 months | Long-term reporting. |

**AVG of AVGs** is not accurate when groups have differing sample counts; retain **sum/count** for weighted averages. On 3 Core, distinguish retention from the **edition's** historical query span limits. On 2.x, retention attaches to buckets; on 1.x, retention policies attach to databases. **Retention does not replace backups.**

## 15. S13 — Testing Schemas Through Telegraf, Not Just the API

Telegraf runs **inputs**, **processors/aggregators**, and **outputs**. A mistyped field or unexpected tag can be introduced by a parser, processor, or plugin before hitting InfluxDB.

Workflow:

1. Run **`telegraf --config telegraf.conf --test`** to print one collection cycle to stdout. Per Telegraf docs, test mode runs collection/transforms **without sending to outputs**; push-style inputs may need extra wait time.
2. Check measurement, tag keys/values, field keys, types, units, and timestamps against the contract. If `hostname` varies across runs, watch for unstable labels.
3. Run **`telegraf --config telegraf.conf --once`**: executes one full cycle **and sends to outputs**. Query raw data afterward to verify correctness.
4. If input looks right yet output fails, check URL, token, org/bucket/database, schema errors, retry/buffer behavior, and precision. Temporarily add a file/stdout output in a **test environment** to inspect pre-send metrics.
5. Change one processor at a time, rerun fixtures, and diff results; never let parsers silently turn floats into strings or fields into tags.

Example **InfluxDB OSS 2.x** config to inspect CPU schema from Telegraf:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "training"
  bucket = "schema_lab"
~~~

This emits **`cpu`**, not the six **`schema_lab_weather`** points from the earlier lab. For 3 Core on a Telegraf build supporting native output, use:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUXDB3_TOKEN"
  database = "schema_lab"
~~~

On InfluxDB 1.x, select **`influxdb`** output; on OSS 2.x, **`influxdb_v2`**; on 3 Core, prefer **`influxdb_v3`** where supported or compatible APIs per product docs. Never adapt a 2.x config to 3 Core solely by changing the URL without aligning organization/bucket/database.

### 15.1. Minimal Boundary Test Suite

| Case | Input | Expected Result |
| --- | --- | --- |
| B01 | One sensor, three distinct timestamps | Three points, accurate per-sensor mean. |
| B02 | Two sensors at the same timestamp | Two distinct identities via `sensor` tag. |
| B03 | `temperature_c=0.0` | Counted as a real measurement, not missing. |
| B04 | `healthy=false` | Real boolean, not string `"false"`. |
| B05 | Point with `healthy` but missing `temperature_c` | Lower field completeness; row count differs from field count. |
| B06 | Source sends `temp_c` instead of `temperature_c` | Unexpected field detected and canonical field missing. |
| B07 | `site=HN-01` mixed with `site=hn-01` | Splits groups; requires canonicalization. |
| B08 | Seconds timestamp interpreted as ns | Readback time wrong; verify precision. |
| B09 | Same identity written with two states | Not two independent events; 3 Core does not guarantee latest overwrite. |
| B10 | Random `request_id` tag | Steep workload-driven cardinality growth on 1.x/2.x TSM. |
| B11 | Sensor stops sending entirely | Alert triggers via inventory/heartbeat, not fake NULL/0 values. |
| B12 | Numeric field sent as string | Caught on write/validation without polluting production schema. |

Run **negative fixtures** in a separate measurement/table (e.g., `schema_lab_bad_type`) or disposable database/bucket; never write broken payloads into production tables expecting to clean them up manually.

## 16. Pre-Approval Schema Quality Gate

| Level | Verification Method | PASS Criteria |
| --- | --- | --- |
| **Contract** | Audit key names, types, units, timestamps, retention, queries. | No tag/field key collisions, no data embedded in measurement/key names. |
| **Data correctness** | Write six standard fixture points and read back. | `COUNT` 3/3; `MEAN` 25/28; exact 2 sensors; timestamps near current time. |
| **Anomalies** | Test missing fields, 0, false, type mismatch, duplicates. | States classified accurately without silent coercion. |
| **Queries** | Filter per sensor, per site, time ranges, aggregates. | Accurate results and queries stay intact when adding new sensors. |
| **Operations** | Ramp points/s cleanly; measure p95 query, ingest errors, RAM, disk. | Meets explicit SLOs without abnormal cost spikes. |
| **Retention** | Test retention and downsampling; simulate missing data. | Raw lasts long enough, summaries stay semantically sound, no-data alerts fire. |
| **Recovery** | Test backup/restore per edition. | Data, schema, and queryability restored within target RTO/RPO. |

**A `SELECT *` query succeeding does not prove a schema is good.** Results must match precomputed fixtures first, then sustain performance across production-like data distributions. Floating-point rounding tolerance is acceptable, whereas unit mix-ups or sensor misattribution are not.

## 17. Fixing a Broken Schema When Historical Data Already Exists

Suppose production has a **`temperature`** field mixing °C and °F; applying one global multiplier on a dashboard fails because you need to know which unit each source emitted. Remediation workflow:

1. **Isolate:** identify affected measurements, tags, fields, producer versions, time ranges, and offending sources via raw queries/ingest logs.
2. **Lock the new schema:** **`temperature_c`** contracted as float, °C, event-time timestamp, and canonical tags; verify with fixtures.
3. **Fix producers/Telegraf:** emit the clean new schema first, canary on a few sensors, and verify readback. Never blindly change an existing field's type in the same table.
4. **Decide on old data:** retain with a legacy label, or transform/backfill to another bucket/database per edition capabilities. Never rely on 3 Core same-identity overwrites to repair history.
5. **Reconcile:** compare sample counts per sensor/day, min/max/mean, missingness rate, tag/column counts, p95 query latency, and storage before/after.
6. **Switch queries/alerts:** during transition, avoid averaging across schemas with differing units; define a cutover date and rollback plan.
7. **Prevent recurrence:** add schema contract tests to pipelines and alert on unexpected field keys, type conflicts, cardinality spikes, and late data.

Migrating from **1.x/2.x TSM to 3 Core** involves more than swapping endpoints: query languages, Flux availability, retention, table schemas, and duplicate semantics all change. Validate every query and data fixture in the target environment.

## 18. Capstone Exercise: Investigating a Broken Schema

An operations team has **1,200 sensors**, each sending one point every **15 seconds**. Below are illustrative lines to analyze (**do not send all of these to production**):

~~~text
weather_hn01_th07,request_id=ef3a temperature=77.0 1704067200
weather_hn01_th07,request_id=b74c temperature="25" 1704067215
weather_hn01_th08,request_id=a91f temperature=81.0 1704067200
device,host=th07,host_status=online host_status="ok" 1704067200
weather_hn01_th07,request_id=ef3a temperature=0.0 1704067200
~~~

### 18.1. Tasks

1. Identify at least **six issues**: sensor name in measurement, `request_id` tag inflating cardinality, string instead of numeric, unclear unit, unspecified precision, duplicate identity, and colliding tag/field key.
2. Separate **definite errors** from conditions requiring **contract verification**. For instance, `temperature=77` is only a unit error if the contract specifies °C while the source sent °F.
3. Redesign using measurement **`weather`**, tags **`site`/`sensor`**, fields **`temperature_c`/`healthy`**, and UTC timestamps; explain how to store `request_id` if business rules require per-event tracing.
4. Use the six-point fixture in Section 5 and **one** version-accurate query to reproduce the precomputed `COUNT`/`AVG`.
5. Estimate load: `1,200 / 15` = **80 points/s**; `80 × 86,400` = **6,912,000 points/day** assuming full delivery.
6. Propose raw retention, 5-minute summaries, no-data alerts, Telegraf checks, and ways to measure cardinality/table width/latency tailored to your real engine.

### 18.2. Suggested Answer

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=25.0,healthy=true
weather,site=hn-01,sensor=th-08 temperature_c=27.2,healthy=true
~~~

Over the complete fixture, `th-07` has **3 points, mean 25.0 °C**, and `th-08` has **3 points, mean 28.0 °C**. When a sensor stops reporting, `GROUP BY` queries see only reporting sources; compare against an inventory/heartbeat source to detect silent sensors. Operational thresholds must monitor sample completeness, freshness, and write errors—never mask missing data with zeros.

## 19. Review Checklist and References

- [ ] Documented real query questions before choosing tags and fields.
- [ ] Measurement/table names contain no IDs; field/key names contain no source values.
- [ ] Checked tag cardinality for 1.x/2.x, width/sparsity and first-write tag order for 3 Core.
- [ ] Field types, units, canonicalization, time precision, and event time are consistent.
- [ ] Avoided tag/field key collisions, type-conflicting writes, and duplicate-point collisions.
- [ ] Created fixtures for **0, false, missing field, wrong type, unexpected tag, and wrong timestamp**.
- [ ] Verified raw and aggregate readback, proving `COUNT`/`MEAN` match fixture math.
- [ ] Validated `telegraf --test` and `--once` against the exact target product.
- [ ] Defined retention, downsampling, backup/restore, and no-data alerting.
- [ ] Put a pre-release quality gate and legacy-schema migration plan in place.

### Official Documentation by Version

- [InfluxDB OSS 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/): query-driven design and TSM cardinality management.
- [InfluxDB OSS 2.x — Handle duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/): identity keys and unioning field sets.
- [InfluxDB 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): integers, duplicate points, and 1.x behavior.
- [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): table design, wide/sparse schemas, and tag/column order.
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point-key principles and non-deterministic overwrites.
- [InfluxDB 3 Core — influxdb3 write CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): stdin writes, precision, and CLI syntax.
- [Telegraf — Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): `--test`, `--once`, and inspecting output.

**Lesson takeaway:** a schema is only accepted when **sample data reads back accurately**, queries express true semantics, and throughput, retention, and alerting work operationally. Catching schema flaws with six clearly computed points is far cheaper than fixing billions of corrupted historical points.
