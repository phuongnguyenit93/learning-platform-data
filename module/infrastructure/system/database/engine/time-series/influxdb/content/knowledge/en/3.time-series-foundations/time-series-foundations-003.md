# Second, Millisecond, Microsecond, and Nanosecond Precision in InfluxDB

> **Chapter:** Time-Series Foundations. **Practical Scope:** InfluxDB 3 Core, along with essential differences in InfluxDB 1.x and 2.x APIs. Exercises use line protocol, CLI, and HTTP APIs against a test server at `http://localhost:8181`. Limits and API flags must be verified against the **exact version and edition** deployed.

In server monitoring, industrial sensor systems, or event logs, the timestamp determines **when** a data sample occurred. Two points with the same temperature separated by 1 millisecond can be two distinct measurements; conversely, sending the wrong timestamp unit can push an entire batch of metrics back to 1970 or cause the server to reject writes. Therefore, distinguishing **seconds (s)**, **milliseconds (ms)**, **microseconds (µs/us)**, and **nanoseconds (ns)** is the first requirement for accurately ingesting into and querying InfluxDB.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Unix timestamps, time zones, **timestamp resolution/precision**, clock accuracy, and sampling intervals.
2. Convert reliably among `s`, `ms`, `µs`, and `ns` without losing fractional time or overflowing integers.
3. Read timestamps accurately in **line protocol** and specify `precision` when writing data to InfluxDB 1.x, 2.x, or 3 Core.
4. Explain how InfluxDB 3 Core auto-detects units from timestamp magnitude and when **explicitly specifying the unit is mandatory**.
5. Query, inspect, and remediate mis-timestamped data; choose appropriate resolution for metrics, sensors, and high-frequency events.

## 2. A Timestamp Is an Instant; the Unit Is Just a Representation

### 2.1. Unix Epoch and UTC

The **Unix epoch** is **1970-01-01T00:00:00Z**. A Unix timestamp is the amount of time elapsed since that epoch, expressed as an integer in an agreed-upon unit. The same instant can have four different integer values depending on the chosen unit.

For example, the fixed instant **2025-01-01T00:00:00Z** corresponds to:

| Unit | Symbol | One Unit Equals | Unix Timestamp of the Same Instant | Typical Digit Count Around 2025 |
| --- | --- | --- | --- | --- |
| Second | `s` | `1 s` | `1735689600` | 10 |
| Millisecond | `ms` | `10⁻³ s` = 1/1,000 second | `1735689600000` | 13 |
| Microsecond | `µs` or `us` | `10⁻⁶ s` = 1/1,000,000 second | `1735689600000000` | 16 |
| Nanosecond | `ns` | `10⁻⁹ s` = 1/1,000,000,000 second | `1735689600000000000` | 19 |

Note: digit count is merely a **heuristic for modern dates**, not the definition of a unit. Timestamps near 1970, in the far future, or before the Unix epoch do not follow this 10/13/16/19-digit table.

Between two consecutive units:

~~~text
1 second (s)         = 1,000 milliseconds (ms)
1 millisecond (ms)   = 1,000 microseconds (µs)
1 microsecond (µs)   = 1,000 nanoseconds (ns)

1 second             = 1,000,000,000 nanoseconds
~~~

**Time zones do not change the Unix timestamp of an instant.** Both notations below represent the same instant:

~~~text
2025-01-01T00:00:00Z       # UTC
2025-01-01T07:00:00+07:00  # Vietnam, UTC+07:00

Unix seconds: 1735689600  # identical
~~~

`Z` stands for UTC. If data arrives from a device reporting "2025-01-01 07:00:00" **without a time zone**, you must know whether the device uses UTC or local time before converting to epoch; blindly appending `Z` can introduce a 7-hour shift. When storing logs, emitting events, or synchronizing across sites, normalize instants to UTC and convert time zones only in the presentation layer.

### 2.2. Resolution, Accuracy, and Sampling Frequency Are Three Different Things

| Term | Question It Answers | Example |
| --- | --- | --- |
| **Timestamp precision/resolution** | How small a time step can be represented? | 1 s, 1 ms, 1 µs, 1 ns |
| **Clock accuracy** | How close is the recorded time to true real time? | Sensor clock drifts ±50 ms from true time |
| **Sampling interval / frequency** | How often is a value captured? | Every 10 s or 100 samples/second |
| **Ingestion latency** | How much later than measurement time does the sample reach InfluxDB? | Sent over network 300 ms later |

A sensor sampling every 10 seconds does not "become accurate to the nanosecond" simply by appending nine decimal digits `.000000000`. Conversely, an application emitting 500 events/second can lose ordering information if it assigns whole-second timestamps to every event.

InfluxDB 3 can **store timestamps at nanosecond resolution**, but actual accuracy still depends on the measurement source, clock quality, timestamp generation, and time synchronization. Representational precision is no substitute for NTP/PTP synchronization when cross-host comparisons require high accuracy.

## 3. Converting Between s, ms, µs, and ns

### 3.1. Conversion Formulas

Let `T_ns` be nanoseconds since the Unix epoch:

~~~text
T_ns = T_us × 1,000
T_ns = T_ms × 1,000,000
T_ns = T_s  × 1,000,000,000
~~~

When converting from **coarser to finer** units (s → ms → µs → ns), multiply by 1,000 per step. When converting from **finer to coarser** units, divide by 1,000 per step and explicitly decide whether to **round, truncate, or take the floor**.

Example instant with fractional seconds:

~~~text
2025-01-01T00:00:00.123456789Z
~~~

| Representation | Timestamp | Retained Fractional Time |
| --- | --- | --- |
| Integer seconds | `1735689600` | `.000000000` |
| Integer milliseconds | `1735689600123` | `.123000000` |
| Integer microseconds | `1735689600123456` | `.123456000` |
| Integer nanoseconds | `1735689600123456789` | `.123456789` |

The table illustrates **truncating sub-target precision**; it does not claim every SDK truncates identically. Some libraries round to the nearest unit. If your application requires determinism and reproducibility, define the conversion rule in the pipeline and test boundary cases.

If two devices report `00:00:00.123400000Z` and `00:00:00.123900000Z`:

- Expressed as **integer milliseconds via truncation**, both become `00:00:00.123Z`.
- Expressed as **microseconds**, they are `00:00:00.123400Z` and `00:00:00.123900Z`, respectively.
- Within the same table, if both points share the **same tag set** after time quantization, their point identities can collide. Thus, choosing an overly coarse unit has data-integrity consequences, not just cosmetic ones.

### 3.2. Do Not Use Floating-Point Numbers to Transport Nanoseconds

Modern nanosecond timestamps are around `1.7 × 10¹⁸`. That is a 64-bit integer and exceeds the maximum safe integer of JavaScript's `Number` type (`2^53 - 1 = 9007199254740991`). Silent rounding can erase a 1 ns gap between two events.

Example in JavaScript/Node.js:

~~~javascript
// Date.now(): milliseconds, Number type; suitable when the system only needs ms.
const epochMs = Date.now();

// If receiving nanosecond epochs, store as string or BigInt.
const epochNs = BigInt("1735689600123456789");
const epochMsFromNs = epochNs / 1_000_000n; // 1735689600123n

// JSON does not automatically serialize BigInt. Convert to string for API transport.
const payload = JSON.stringify({ timestamp_ns: epochNs.toString() });
~~~

In Python, `time.time_ns()` returns an integer number of nanoseconds, convenient for preserving time values when reading from the OS clock:

~~~python
import time

observed_at_ns = time.time_ns()
observed_at_ms = observed_at_ns // 1_000_000
print(observed_at_ns, observed_at_ms)
~~~

Note that `time.time_ns()` provides an integer ns representation; actual clock precision still depends on the OS and hardware. Python's standard `datetime` represents fractional seconds up to **microseconds**; do not rely on it alone to format 9 nanosecond digits without extra logic.

### 3.3. Value Range Limits

InfluxDB 3 timestamp columns rely on nanosecond representation bounded by 64-bit signed integers. The typical usable range spans roughly **1677-09-21 to 2262-04-11**. Historical dates prior to this range or dates beyond it cannot be encoded as Unix nanosecond timestamps in the `time` column; model such dates differently if required.

For pre-1970 timestamps, Unix values can be **negative**. Dividing negative integers for time bucketing requires an explicit convention (floor vs. truncate toward zero). In particular, never rely on unit auto-detection when sending negative timestamps or unusual magnitudes: always specify `precision` explicitly.

## 4. Timestamps in InfluxDB Line Protocol

Line protocol is the text format for writing points. In InfluxDB 3, legacy measurement names are referred to as **tables**; line protocol retains the structure:

~~~text
<table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<unix_timestamp>]
~~~

A sensor point:

~~~text
environment,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0 1735689600123456789
~~~

| Component | Value | Meaning |
| --- | --- | --- |
| Table | `environment` | Table storing data samples |
| Tags | `site=plant-a,device=s01` | Region and sender metadata |
| Fields | `temp_c=25.3,humidity_pct=62.0` | Two measured values |
| Timestamp | `1735689600123456789` | `2025-01-01T00:00:00.123456789Z`, **if** unit is ns |

**Line protocol timestamps are integers**; do not place RFC3339 strings directly in the timestamp slot. A timestamp in a different unit must be accompanied by the matching `precision` in the **write API** or client configuration. Distinguish the trailing numeric timestamp from integer field values (integer fields carry an `i` suffix, e.g., `sample_count=7i`).

If you omit the trailing timestamp:

~~~text
environment,site=plant-a,device=s01 temp_c=25.3
~~~

InfluxDB assigns the **server's clock time at write/ingestion**. This is reasonable for metrics that do not need source-time preservation, but distorts timelines for delayed events, historical batches, or replayed messages. For sensor telemetry, send the *actual measurement time* whenever the source clock is trustworthy.

## 5. Timestamp Units by API and InfluxDB Generation

A particularly dangerous pitfall when migrating from InfluxDB 1.x/2.x to 3 Core is assuming every API parses timestamp units the same way.

| Write API | Default When `precision` Is Omitted | Seconds | Milliseconds | Microseconds | Nanoseconds |
| --- | --- | --- | --- | --- | --- |
| **v1 compatible:** `POST /write` | `ns` | `precision=s` | `precision=ms` | `precision=u` or `µ` | `precision=ns` |
| **v2 compatible:** `POST /api/v2/write` | `ns` | `precision=s` | `precision=ms` | `precision=us` | `precision=ns` |
| **InfluxDB 3 Core v3:** `POST /api/v3/write_lp` | `auto` | `precision=second` | `precision=millisecond` | `precision=microsecond` | `precision=nanosecond` |

The table describes **endpoints exposed by InfluxDB 3 Core** for legacy compatibility. Native InfluxDB 1.x and native InfluxDB 2.x also default to ns on their respective write endpoints. SDKs or agents such as Telegraf may set their own defaults and convert units before calling the API; always check client configuration.

Note two common gotchas:

- `precision=u` on v1 endpoints and `precision=us` on v2 denote **microseconds**; the v3 API uses the full word `microsecond`. Do not confuse `m` (minutes in some v1 APIs) with `ms` (milliseconds).
- Core's own `influxdb3 write` CLI uses short flags `--precision s`, `ms`, `us`, `ns`, **unlike** the full-word query parameters in HTTP v3.

### 5.1. Auto Precision in InfluxDB 3 Core

On `/api/v3/write_lp`, when `precision` is omitted or set to `precision=auto`, InfluxDB 3 Core infers the unit from **the numeric magnitude of the timestamp**. Official documentation specifies these thresholds:

| Timestamp Numeric Value | Auto-Detection Inference | Multiplier to Convert to ns |
| --- | --- | --- |
| `timestamp < 5 × 10⁹` | Seconds | × 1,000,000,000 |
| `5 × 10⁹ ≤ timestamp < 5 × 10¹²` | Milliseconds | × 1,000,000 |
| `5 × 10¹² ≤ timestamp < 5 × 10¹⁵` | Microseconds | × 1,000 |
| `timestamp ≥ 5 × 10¹⁵` | Nanoseconds | × 1 |

These thresholds correctly classify common **modern positive epoch numbers**. However, they are not infallible: very old or far-future epochs, negative timestamps, or small test values can be misinterpreted. **Recommendation for serious pipelines: specify precision explicitly rather than relying on digit-count heuristics.**

Example with the exact same number `1735689600000`:

- Sent to `/api/v3/write_lp` with default `auto` → inferred as **ms** → `2025-01-01T00:00:00Z`.
- Sent to `/api/v2/write` **without** `precision` → interpreted as **ns** → `1970-01-01T00:28:55.689600Z`.

This discrepancy is not a SQL query bug: the data was stamped with a **different instant** at write time. Reformatting query output cannot recover the right timestamp; you must reconstruct points from source timestamps and rewrite with the right unit.

### 5.2. Preventing Unit Mismatches in API Design

Every data producer should document an explicit *timestamp contract*, for example:

~~~text
field/event_time_ns: Unix epoch integer, nanosecond, UTC
HTTP write endpoint: /api/v3/write_lp
precision query parameter: nanosecond
Clock source: synchronized UTC clock at sensor gateway
Policy: preserve event_time_ns on retries and batch resend
~~~

Name variables explicitly, such as `epoch_ms`, `event_time_us`, and `observed_at_ns`, and embed units in schemas/contracts. If a batch mixes sources with different units, **normalize to a single unit before writing** or split batches/requests accordingly; never mix units arbitrarily and hope `auto` sorts them out.

## 6. InfluxDB 3 Core Lab: Writing Four Units, Verifying One Instant

The lab below uses **Bash**, `curl`, the `influxdb3` CLI, a running InfluxDB 3 Core server at `http://localhost:8181`, and a token authorized to create databases, write, and query. Each request writes **one point**. The test database is `precision_lab`; if your Core instance has reached its database limit or the name already exists, choose an appropriate test database you control without deleting anyone else's data.

### Step 1. Create the Test Database

~~~bash
# INFLUX_TOKEN is supplied securely via your environment variables.
influxdb3 create database \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  precision_lab
~~~

InfluxDB 3 Core creates tables automatically upon line protocol ingestion (`implicit` schema). The lab uses a **fixed 2025-01-01** instant to compare epoch integers, so the test database must retain historical data. Do not set a short retention for this lab; when retention is omitted during database creation in Core, data does not expire by default. If your Core instance enforces a different retention policy, pick a recent timestamp and recompute its epoch.

### Step 2. Write Four Values Corresponding to the Same UTC Second

~~~bash
# 1. SECONDS: 10 digits
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=second" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=s temperature_c=25.0 1735689600'

# 2. MILLISECONDS: 13 digits
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=millisecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=ms temperature_c=25.1 1735689600000'

# 3. MICROSECONDS: 16 digits
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=microsecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=us temperature_c=25.2 1735689600000000'

# 4. NANOSECONDS: 19 digits
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=ns temperature_c=25.3 1735689600000000000'
~~~

**Four separate requests** are required because each request specifies one `precision` parameter. The `unit` tag is intentionally distinct so the four points have unique identities within the same table despite identical timestamps. In real applications, tags reflect business attributes; you do not need a `unit` tag if the pipeline already normalizes timestamps and has no analytical need for it.

### Step 3. Query with SQL to Verify Results

~~~bash
influxdb3 query \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database precision_lab \
  "SELECT unit, time, temperature_c
   FROM precision_demo
   WHERE time >= '2025-01-01T00:00:00Z'
     AND time <  '2025-01-01T00:00:01Z'
   ORDER BY unit"
~~~

**Expected semantic result** (timestamp print formatting may vary by CLI format):

| unit | time UTC | temperature_c |
| --- | --- | --- |
| `ms` | `2025-01-01T00:00:00Z` | 25.1 |
| `ns` | `2025-01-01T00:00:00Z` | 25.3 |
| `s` | `2025-01-01T00:00:00Z` | 25.0 |
| `us` | `2025-01-01T00:00:00Z` | 25.2 |

All four share **the exact same instant**, despite differing epoch digit lengths. This confirms the API normalized all inputs into the internal timestamp unit before storage.

With **InfluxQL** on InfluxDB 3 Core, the same time window can be queried with:

~~~sql
SELECT "temperature_c"
FROM "precision_demo"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:00:01Z'
ORDER BY time ASC;
~~~

When running via CLI, add `--language influxql`. This sample query uses RFC3339 timestamps in `WHERE`; if you use **epoch integers** in InfluxQL expressions, understand InfluxQL literal rules (bare integers represent nanoseconds; duration literals can also be used in InfluxQL syntax). Do not copy a second-precision epoch from a write call straight into InfluxQL while ignoring its unit.

### Step 4. Verify Using Unit-Specific SQL Functions

InfluxDB 3 Core's DataFusion SQL functions convert integer epochs by explicit unit into timestamps, eliminating guesswork:

~~~sql
SELECT
  to_timestamp_seconds(1735689600) AS from_seconds,
  to_timestamp_millis(1735689600000) AS from_millis,
  to_timestamp_micros(1735689600000000) AS from_micros,
  to_timestamp_nanos(1735689600000000000) AS from_nanos;
~~~

All four expressions must evaluate to **2025-01-01T00:00:00Z**. Plain `to_timestamp` interprets integer inputs as **nanoseconds** in InfluxDB 3 Core; whenever seconds or milliseconds are intended, use the unit-suffixed function so code is self-documenting.

## 7. Querying Time: Boundary Filtering, Window Grouping, and Output Formatting

### 7.1. Use Half-Open Intervals `[start, end)`

For dashboards, batch processing, and time-based pagination, write:

~~~sql
SELECT time, unit, temperature_c
FROM precision_demo
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
ORDER BY time;
~~~

An **inclusive-start, exclusive-end** range lets the next window `[00:01:00, 00:02:00)` align cleanly without double-counting points at 00:01:00. With nanosecond timestamps, never define the end as `23:59:59` plus `.999...`, or you risk dropping fractional-second points; use the next interval's start boundary instead.

### 7.2. Grouping Does Not Alter Raw Data

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 second', time) AS second_start,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(*) AS sample_count
FROM precision_demo
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
GROUP BY 1
ORDER BY second_start;
~~~

`DATE_BIN(INTERVAL '1 second', time)` groups timestamps into 1-second buckets **in the query output**. It does not coarsen or strip stored nanoseconds from the raw points. Retaining long-term aggregated data requires a dedicated downsampling pipeline; it does not happen merely from running the `SELECT` above.

### 7.3. "Epoch Output" Is Not "Write Precision"

In the v1-compatible InfluxQL query API (`/query`), parameters `epoch=s`, `epoch=ms`, `epoch=u`, and `epoch=ns` return **timestamps as integers** in the requested unit instead of RFC3339 strings. This is an **output formatting option**; it does not modify stored timestamps and is unrelated to the write endpoint's `precision` parameter.

When receiving JSON/CSV results, document the returned timestamp timezone and unit. If delivering nanosecond epochs to JavaScript, prevent JSON parsers from silently converting them to imprecise `Number` values; emit integer strings or RFC3339 at the system boundary.

## 8. Choosing the Right Resolution for Metrics, Sensors, and Events

| Workload | Typical Resolution to Consider | Rationale and Conditions |
| --- | --- | --- |
| CPU/RAM metrics every 10–60 seconds | `s` or `ms` | Sparse samples; prefer the coarsest unit that still separates points |
| Temperature/humidity every second | `s` or `ms` | If a device may record multiple readings within one second, use ms or finer |
| Machine telemetry at 100–1,000 samples/sec | `ms` or `µs` | Preserves inter-sample spacing; 1,000 samples/sec has a nominal 1 ms step |
| Transactions, spans, very short events | `µs` or `ns` | Choose only when clocks, SDKs, and pipelines can truly distinguish them |
| App logs from JavaScript `Date.now()` | `ms` | `Date.now()` returns millis; multiplying by 1,000,000 does not create real nanosecond data |
| Buffered events sent hours later | Resolution of the **original event_time** | Record when the event occurred, do not replace with batch receipt time |

Selection rule: **use the coarsest resolution that still preserves all required information**. InfluxData also recommends choosing the coarsest appropriate precision to optimize ingestion. However, never coarsen so far that distinct writes in the same series collide on timestamp.

In InfluxDB 3 Core, a point is identified by **table + tag set + timestamp**. If two writes share that identity and write overlapping fields, which field value wins **is not guaranteed**. This is why you must avoid overly coarse quantization, constant timestamps across multiple events, or relying on overwrites for state updates. When distinct events from one source can share the same nanosecond, include an event identifier in the schema/tags as appropriate or ensure uniqueness according to business requirements.

### Connecting to Telegraf and Real Pipelines

Telegraf collects metrics via input plugins and emits them through version-appropriate output plugins; timestamp precision configuration can depend on **the Telegraf plugin and version**. During integration, verify:

1. Are samples timestamped by the app/sensor, Telegraf, or InfluxDB?
2. Which timestamp unit does Telegraf emit, and which `precision` does the InfluxDB endpoint expect?
3. During retries/buffering, are original measurement timestamps preserved or replaced with retry timestamps?
4. Are agent and sensor clocks synchronized with UTC/NTP?

Verify these four questions using **a single sample with a known epoch** before enabling high volume. For alerts like "temperature above threshold for 30 consecutive seconds", wrong timestamp units or skewed clocks can corrupt the evaluation window even when temperature values are completely accurate.

## 9. Troubleshooting When Timestamps Appear Wrong

| Symptom | Common Cause | Verification and Fix |
| --- | --- | --- |
| Data appears around the year **1970** | `ms` or `s` epochs interpreted as `ns` | Check write URL, `precision`, and raw epoch value; rewrite with the right unit |
| Data pushed far into the future or rejected | `ns` epochs interpreted as `s`/`ms`; timestamp range overflow | Inspect original values and units before multiplying/dividing |
| Dashboard missing recent data | Timestamp outside `WHERE time ...`, wrong timezone, or delayed arrival | Query a narrow window around known **event time**; compare UTC against source clock |
| Multiple events "disappear" when rounded to s | Same table/tags/timestamp → identity collision | Choose finer precision or add schema-appropriate disambiguating attributes |
| Two sources are out of alignment on the time axis | Clock drift, wrong timezone, missing NTP/PTP sync | Compare `event_time` vs. `received_at`, fix clocks, normalize to UTC |
| Last digits of ns timestamps change in JSON/JS | 19-digit integer parsed as `Number` | Keep as string/`BigInt`; never pass through float |
| Switched `epoch=ms` yet data still shows the "wrong year" | `epoch` only changes **output format** | Fix `precision` at write time and re-ingest corrupted points |

**Short diagnostic procedure:**

~~~text
1. Confirm true event time as ISO 8601 + timezone.
2. Capture the exact epoch integer sent by device/SDK without changing numeric type.
3. Identify the exact endpoint and precision parameter on the write request.
4. Independently convert the epoch to UTC using the declared unit.
5. Query the database with [start, end) around the expected instant.
6. Check tag set, timestamp, and point counts when multiple events share a time.
7. To repair stored data: re-ingest from normalized source data;
   never expect read-time formatting options to fix write-time timestamps.
~~~

In InfluxDB 3 Core, queries spanning wide time ranges may also hit a **query time-range limit of roughly 72 hours** (including historical queries). This is an **edition-level query-span limit in Core**, completely separate from `s/ms/µs/ns` timestamp units and retention. When verifying historical data, use narrow windows (such as 1 minute in the lab) so you do not mistake an edition limit for a precision bug.

## 10. Self-Check Exercises and Answers

### Exercise 1. Reading an Epoch Value

Given `1735689600123`, assuming the sender confirms the unit is `ms`, convert it to UTC and to epoch `ns`.

**Answer:** `2025-01-01T00:00:00.123Z`; `1735689600123000000` ns. To convert accurately, multiply by **1,000,000**; do not take that value and multiply by 1,000,000,000.

### Exercise 2. Identifying a Unit Mismatch

An InfluxDB 3 Core writer posts to `/api/v2/write` with timestamp `1735689600000` and omits `precision`. Which unit is used to parse it, and how do you fix it?

**Answer:** The v2 endpoint defaults to **nanoseconds**. Since the input was **milliseconds**, the stored time falls in 1970. Add `precision=ms` to the request, or normalize to epoch ns before writing with `precision=ns`. Any mis-written points must be re-ingested from the source.

### Exercise 3. Designing for 2,000 Samples/Second

Each sensor emits 2,000 samples per second; the device supplies measurement timestamps at microsecond resolution. Between `s`, `ms`, and `µs`, which should you pick?

**Suggested answer:** `µs`. Average spacing between samples is 500 µs; `ms` would cause multiple samples with the same tag set to collide on timestamp. Even with `µs`, verify jitter, clock behavior, and collision risk if samples arrive closer together than source resolution.

### Exercise 4. Querying Windows Without Boundary Overlap

Write SQL queries to fetch data from 00:00:00.000 to just before 00:00:01.000 on 2025-01-01 UTC, followed by the immediately adjacent window.

~~~sql
-- First window [00:00:00, 00:00:01)
SELECT time, unit, temperature_c
FROM precision_demo
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:00:01Z';

-- Next window [00:00:01, 00:00:02)
SELECT time, unit, temperature_c
FROM precision_demo
WHERE time >= '2025-01-01T00:00:01Z'
  AND time <  '2025-01-01T00:00:02Z';
~~~

A point at exactly `00:00:01.000Z` belongs solely to the second window. This holds even for timestamps with fractional nanoseconds.

## 11. Key Takeaways

- **s ↔ ms ↔ µs ↔ ns:** each step differs by a factor of **1,000**. An epoch integer must always travel with a **declared unit**.
- **A timestamp is a UTC instant**; `Z` and a valid local offset can denote the same instant. Precision is representational resolution, **not** clock accuracy.
- In **InfluxDB 3 Core**, `/api/v3/write_lp` defaults to `precision=auto`, while `/write` and `/api/v2/write` default to `ns`. Always declare units explicitly in production.
- Overly coarse units cause **timestamp collisions** for the same table and tag set; never rely on overwrites to preserve distinct events.
- Keep ns epochs as **exact integers**; avoid passing them through floating-point or JavaScript `Number`.
- Half-open `[start, end)` filters, clock synchronization, and UTC verification keep dashboards, alerts, and time-series pipelines reliable.

## Official Reference Documentation

1. [InfluxDB 3 Core — Write data: precision matrix for v1, v2, and v3 write APIs](https://docs.influxdata.com/influxdb3/core/write-data/)
2. [InfluxDB 3 Core — v3 write_lp API, precision=auto, and detection thresholds](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/)
3. [InfluxDB 3 Core — Line protocol: timestamps, syntax, and valid ranges](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
4. [InfluxDB 3 Core — influxdb3 write CLI and --precision](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/)
5. [InfluxDB 3 Core — SQL time/date functions: to_timestamp_seconds/millis/micros/nanos](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)
6. [InfluxDB 3 Core — Time and time zones in InfluxQL](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)
7. [InfluxDB 3 Core — Creating databases and retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
8. [InfluxDB 3 Core — Best practices for optimizing write precision](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/)

*Practical examples target InfluxDB 3 Core; verify endpoints, permissions, retention settings, and limits for your exact version and edition before applying to production.*