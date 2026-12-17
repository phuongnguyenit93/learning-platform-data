# Unix Timestamps, RFC3339, and How to Represent an Instant

> **Chapter:** Time-Series Foundations  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Learning Context:** Organizing and querying time-series data in InfluxDB for metrics, sensors, and events; understanding tags, fields, timestamps, InfluxDB generations, and their respective query languages. This lesson focuses deeply on an **instant**, the foundation for collecting with Telegraf and accurately configuring query ranges, retention, dashboards, and alerts.

## 1. Why Is a Timestamp the Most Important Data in a Time Series?

For a temperature measurement of **26.4°C**, the critical question is not just *how much*, but *when it was measured*. Two records with the same value spaced one second apart can indicate a very different heating trend than two records spaced one day apart. InfluxDB needs timestamps to place each point on the time axis, bound query ranges, group windows, identify the latest sample, and enforce retention.

After this lesson, you will be able to:

1. Distinguish **instant**, local date/time (wall-clock time), time zone, UTC offset, and duration.
2. Explain Unix epoch and convert among **seconds, milliseconds, microseconds, and nanoseconds** without confusing orders of magnitude.
3. Read, write, and compare **RFC3339 timestamps with Z or offsets**; recognize that strings lacking time zone info are insufficient to determine an instant.
4. Choose the right **timestamp precision** when sending line protocol to InfluxDB 1.x, 2.x, or 3 Core APIs.
5. Write time predicates in **InfluxQL (1.x), Flux (OSS 2.x), and SQL (3 Core)** for the same time range.
6. Explain common bugs: 7-hour timestamp shifts, shifted dates on display, milli/nano mix-ups, late-arriving data, query ranges missing boundary points, and alerts driven by wrong clocks.

A point consists of a measurement (or table in InfluxDB 3), tags, fields, and **time**. The timestamp determines *when the data point exists in time*, independent of how local users read a clock.

## 2. Instant, Local Time, Time Zone, and Duration

### 2.1. Five Concepts Commonly Confused

| Concept | Question It Answers | Example | Sufficient to Determine an Instant? |
| --- | --- | --- | --- |
| **Instant** | Where on the global timeline did the event occur? | 2025-01-01T00:00:00Z | Yes |
| **Local date-time / wall-clock** | What time and date does a wall clock show? | 07:00 on 2025-01-01 | **No**, lacks where the clock applies |
| **UTC offset** | How far is local time from UTC at that instant? | +07:00 | Combined with date/time, determines an instant |
| **Timezone (IANA)** | Region applying historical and future offset rules? | Asia/Ho_Chi_Minh, America/New_York | Can determine an instant when local time is valid and unambiguous |
| **Duration** | How long is the span between instants? | 10s, 5m, 24h | No; it is only an elapsed length of time |

**UTC** is the reference time scale commonly used to transmit and store system data. An **offset** only states the difference at a specific time (such as +07:00), whereas a **timezone** can include seasonal or historical offset rules. Two regions sharing +07:00 today do not necessarily share the same historical clock adjustments.

The same instant can appear in different textual forms:

~~~text
2025-01-01T00:00:00Z       (UTC)
2025-01-01T07:00:00+07:00  (Vietnam time)
2024-12-31T19:00:00-05:00  (a UTC-05:00 offset)
~~~

These three strings refer to **the exact same instant**: changing the clock numbers changes the *representation*, not the underlying event. By contrast, **2025-01-01T00:00:00+07:00** differs from **2025-01-01T00:00:00Z** by exactly **7 hours**.

### 2.2. Why Is "2025-01-01 07:00:00" Not Enough?

The string **2025-01-01 07:00:00** is a local date-time without an offset or time zone. A server in Vietnam, a server in London, and a host in the US can interpret it as different instants. Never silently assume a string lacking time-zone information is UTC or the host's local time.

The format **2025-01-01T07:00:00+07:00** makes the offset explicit inside the value. If a system needs local business schedules (such as an 08:00 AM factory shift), also store the **IANA timezone** in business configuration. The `+07:00` offset expresses the relationship to UTC for that *specific instant*; it does not define time-zone rules for all dates.

### 2.3. Instants vs. Elapsed Duration

Suppose a sensor writes at **10:00:00Z** and again at **10:00:10Z**: the spacing is **10 seconds**. A command to "fetch samples from the last 1 hour" uses a **duration of 1h** to compute the start boundary from the current time. Meanwhile, "fetch data for January 1 in Vietnam" is a **local calendar interval**, requiring conversion of *both day boundaries* into UTC.

Be careful: **1 calendar day** does not always equal **24 hours** in time zones with Daylight Saving Time (DST) transitions. A day can last 23 or 25 hours. Vietnam currently uses UTC+07:00 year-round, but multi-region applications must handle DST by time zone rather than hardcoding a fixed offset.

## 3. Unix Timestamp: Numeric Representation of an Instant

### 3.1. What Is the Unix Epoch?

The **Unix epoch** is **1970-01-01T00:00:00Z**. A Unix timestamp counts elapsed time since that epoch in a **specified unit**. Most common is **seconds** since epoch; InfluxDB line protocol allows much finer precision when the precision is explicitly specified.

A Unix timestamp is **a number** and carries no time-zone name. Negative timestamps represent instants before the epoch (for example, **-1 s = 1969-12-31T23:59:59Z**). It also carries no local calendar formatting.

Distinguish a **point in time (timestamp)** from a **time length (duration)**: 60 seconds is a duration; 60 seconds after the epoch is the instant **1970-01-01T00:01:00Z**.

### 3.2. One Instant, Four Precisions

Take the instant **2025-01-01T00:00:00Z**:

| Precision | Symbol | Unix Timestamp | Illustrative Digit Length | Relationship to Seconds |
| --- | --- | --- | --- | --- |
| Seconds | s | **1735689600** | 10 digits | base value |
| Milliseconds | ms | **1735689600000** | 13 digits | s × 1,000 |
| Microseconds | us or µs | **1735689600000000** | 16 digits | s × 1,000,000 |
| Nanoseconds | ns | **1735689600000000000** | 19 digits | s × 1,000,000,000 |

The digit counts in the table apply to **timestamps around 2025**, not as a universal rule to infer units. For dates near the epoch, negative numbers, or far-future timestamps, "counting digits to guess precision" is unreliable. Always maintain a **data contract that explicitly states the unit**.

If measured at **2025-01-01T00:00:00.123456789Z**, the exact timestamp in ns is:

~~~text
1735689600123456789 ns
= 1735689600 s + 123456789 ns
~~~

If the source only supports **ms** precision, it can retain **.123** but loses the trailing **.000456789** seconds. **Precision** (representation unit) is not **accuracy** (how true the clock is): a number with many digits can still be off by minutes if the sensor clock has drifted.

### 3.3. Integer Conversion Rules

~~~text
ns = s  × 1_000_000_000
ns = ms × 1_000_000
ns = us × 1_000

ms = s  × 1_000
us = s  × 1_000_000
~~~

When converting back from nanoseconds to seconds, you must decide whether to **round or truncate the fractional part**, especially for negative timestamps. Different libraries may apply different integer-division semantics. For temperature logged every 10 seconds, second precision is usually enough; for latency/request tracing, milliseconds or microseconds may be necessary. Do not increase precision merely to "look more accurate".

**Arithmetic limits:** a signed 64-bit integer holding nanosecond Unix timestamps spans roughly **1677-09-21 to 2262-04-11 UTC**. Exact supported bounds depend on the engine, version, and API. JavaScript **Number** only guarantees exact representation of integers up to **2^53 − 1**; modern Unix ns values far exceed this limit. When passing nanoseconds through JavaScript, use **BigInt**, an appropriate 64-bit integer type, or strings to avoid losing nanosecond digits.

## 4. RFC3339: Writing Instants for Humans and APIs

### 4.1. Basic Syntax

RFC 3339 defines an unambiguous profile of ISO 8601 for timestamps exchanged over the Internet. Common forms:

~~~text
YYYY-MM-DDTHH:mm:ss[.fractional](Z|+HH:MM|-HH:MM)

2025-01-01T00:00:00Z
2025-01-01T00:00:00.123Z
2025-01-01T00:00:00.123456789Z
2025-01-01T07:00:00.123+07:00
~~~

- **YYYY-MM-DD**: year-month-day in the Gregorian calendar.
- **T**: separator between date and time.
- **HH:mm:ss**: hour-minute-second in 24-hour format.
- **.fractional**: optional, one or more digits per the RFC grammar; the number of digits accepted by real software may be bounded.
- **Z**: UTC, equivalent to offset **+00:00** in normal cases.
- **+07:00**: local time **7 hours ahead of UTC**; subtract 7 hours to obtain UTC.
- **-05:00**: local time **5 hours behind UTC**; add 5 hours to obtain UTC.

**2025-01-01T07:00:00+07:00 = 2025-01-01T00:00:00Z**. However, **2025-01-01T07:00:00Z** is a different instant, 7 hours later.

Per RFC 3339, **-00:00** has a special meaning: it denotes a known UTC instant whose original local offset is unknown. Do not treat -00:00 as a location's time-zone identifier.

### 4.2. Easily Confused Strings

| String | Notes |
| --- | --- |
| **2025-01-01T07:00:00+07:00** | RFC3339 with offset, uniquely identifies an instant |
| **2025-01-01T00:00:00Z** | RFC3339 in UTC, same instant as above |
| **2025-01-01 07:00:00** | Missing offset; not a complete RFC3339 instant representation |
| **2025-01-01T07:00:00** | Missing offset; may be accepted by custom parsers but **lacks context** |
| **2025-01-01T07:00:00+0700** | Missing **:** in offset; do not use as a standard RFC3339 example |
| **2025-13-01T07:00:00Z** | Month 13 does not exist |
| **2025-01-01T24:00:00Z** | Not within 00–23 hours in this RFC3339 form |

RFC3339 allows representing **leap seconds** under certain conditions (second **:60**). Many parsers, libraries, and databases do not support that string consistently; do not assume InfluxDB or the OS can store/query a leap second as a distinct instant. Standard Unix/POSIX time does not encode a leap second as a separately identifiable second in a straightforward way.

### 4.3. Offset Is Not Timezone

For example, the **America/New_York** region has two distinct instants that both read "01:30 AM" on the DST fallback day:

~~~text
2024-11-03T01:30:00-04:00 = 2024-11-03T05:30:00Z
2024-11-03T01:30:00-05:00 = 2024-11-03T06:30:00Z
~~~

If you store only **2024-11-03 01:30:00** and the New York time zone name, the record remains **ambiguous** because that wall time occurs twice. Conversely, certain local times **do not exist** when clocks spring forward for DST. Therefore, metrics, sensors, and events should send **UTC instants or RFC3339 with offset** from the source; store the business time zone separately if local day/shift reporting is required.

## 5. Representing Time in InfluxDB Line Protocol

### 5.1. A Record with an Explicit Timestamp Unit

~~~text
environment,site=plant-a,device=s-17 temperature_c=26.4 1735689600123
~~~

This is a **line protocol** line containing:

| Component | Value | Meaning |
| --- | --- | --- |
| Measurement (1.x/2.x) or table (3 Core) | **environment** | Observation type |
| Tags | **site=plant-a**, **device=s-17** | Labels for filtering/grouping series |
| Field | **temperature_c=26.4** | Measured value |
| Timestamp | **1735689600123** | Unix timestamp in **ms**, if the request declares **precision=ms** |

When written with **precision=ms**, InfluxDB interprets this as **2025-01-01T00:00:00.123Z**. If the API defaults to **ns** and the client omits precision, the number is interpreted as **1735.689600123 seconds after epoch**, i.e., **1970-01-01T00:28:55.689600123Z**; the data can "vanish" from current display ranges or get purged by retention.

**Line protocol uses integer timestamps**, not raw RFC3339 strings in the trailing timestamp position. RFC3339 is suited for human interpretation, query range inputs, or values in other APIs. Convert RFC3339 into a Unix integer matching your precision before emitting line protocol.

### 5.2. What Happens If the Timestamp Is Omitted?

~~~text
environment,site=plant-a,device=s-17 temperature_c=26.4
~~~

When the timestamp is omitted, InfluxDB assigns the receiving server's current time (in UTC). This is convenient for real-time collection when the server clock is reliable, but not ideal for samples generated earlier and sent later.

Suppose a sensor measures at **10:00:00** and the network drops until **10:02:30**:

- **With reliable event timestamp:** charts place the point at **10:00:00**.
- **With omitted timestamp:** the server may place the point at **10:02:30**.
- **With timestamp but wrong offset:** the point shifts by hours, distorting shifts, daily rollups, and alerts.

Do not stamp the **retry** time in place of the original event time, or re-sent samples will appear as brand-new measurements. To detect delays, systems can track **received_at / ingest_at** separately without replacing the true measurement timestamp.

## 6. Timestamp Precision Across InfluxDB Generations

### 6.1. Write API Reference Table

| Product/Endpoint | Common Precision Values | Default When **Omitted** | Notes |
| --- | --- | --- | --- |
| **InfluxDB OSS 1.x** — **/write** | **s**, **ms**, **u** (micro), **ns**; also **m**, **h** if needed | **ns** | Database + retention policy, InfluxQL |
| **InfluxDB OSS 2.x** — **/api/v2/write** | **s**, **ms**, **us**, **ns** | **ns** | Organization + bucket; Flux |
| **InfluxDB 3 Core** native — **/api/v3/write_lp** | **second**, **millisecond**, **microsecond**, **nanosecond**, **auto** | **auto**, inferred from magnitude | Database + SQL/InfluxQL |
| **InfluxDB 3 Core** **v2**-compatible endpoint | v2 API precision syntax | **ns** | The compatibility `bucket` parameter maps to a v3 database |

The table distinguishes **input numeric unit** from **internal storage precision**. InfluxDB 3 Core normalizes timestamps to nanoseconds for internal processing/storage. Writing at second precision does not fabricate sub-second information.

**InfluxDB 3 Core auto precision** infers unit from numeric magnitude (e.g., numbers near **1.7 × 10^9** are typically interpreted as seconds; near **1.7 × 10^12** as milliseconds). Guessing can surprise you on historical data near the epoch, unusual data, or malformed inputs. For production pipelines, **declare precision explicitly** even when the API supports auto.

### 6.2. Write Example for InfluxDB OSS 2.x

Assume bucket **time_lab** has been created with retention allowing 2025 test timestamps, organization **plant-ops**, and environment variable **INFLUX_TOKEN** holds a write token. Example in **Bash**:

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=time_lab&precision=ms' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-binary 'environment,site=plant-a,device=s-17 temperature_c=26.4 1735689600123'
~~~

The **precision=ms** parameter ensures **1735689600123** is read as **2025-01-01T00:00:00.123Z**. If you change it to **precision=ns**, you must also change the payload timestamp to **1735689600123000000**. Never change the URL parameter without transforming the number at the end of line protocol.

### 6.3. Write Example for InfluxDB 3 Core Native

Assume database **time_lab** exists, InfluxDB 3 Core listens on port **8181**, and **INFLUXDB3_AUTH_TOKEN** holds a write token:

~~~bash
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=time_lab&precision=millisecond' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-binary 'environment,site=plant-a,device=s-17 temperature_c=26.4 1735689600123'
~~~

Same point, yet the **native v3 API** uses the precision name **millisecond**, differing from **ms** in the v2 endpoint. When using the **influxdb3 CLI**, the **--precision ms** flag still uses the short form; do not assume URL parameter values and CLI flags are identical.

These examples use fixed timestamps to teach conversion; if a bucket/database has short retention or historical timestamps fall outside retention, queries will not return the point. That alone does not prove the write API failed.

## 7. Querying by Time: InfluxQL, Flux, and SQL

Common scenario: retrieve **environment** data from **2025-01-01T00:00:00Z** (inclusive) to **2025-01-01T00:01:00Z** (**exclusive**), filtered by site **plant-a**. The **[start, stop)** convention lets adjacent windows connect without double-counting boundary points.

### 7.1. InfluxDB OSS 1.x — InfluxQL

~~~sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
  AND "site" = 'plant-a';
~~~

InfluxQL accepts **RFC3339** time strings in single quotes. If using epochs inside expressions, integer literals are **typically treated as nanoseconds by default** in InfluxQL, or written with an appropriate duration literal such as **1735689600s**. When using the InfluxDB 1.x **/query API**, timestamps default to **RFC3339** and you can pass **epoch=ms** to receive numbers; the **InfluxQL shell** has different display defaults and lets you change precision with a command.

### 7.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "time_lab")
  |> range(
    start: time(v: "2025-01-01T00:00:00Z"),
    stop: time(v: "2025-01-01T00:01:00Z"),
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "plant-a"
  )
~~~

**Flux range() includes start and excludes stop.** Returned rows contain a **_time** column of type time, along with **_start** and **_stop** from the range. Distinguish two easily confused cases:

~~~flux
// An int argument to time(v:) is interpreted as Unix NANOS.
t0 = time(v: 1735689600000000000)

// However, an integer passed directly to range(start:) is Unix SECONDS.
from(bucket: "time_lab")
  |> range(start: 1735689600, stop: 1735689660)
~~~

Therefore, do not pass a 19-digit nanosecond integer directly into **range(start: ...)** expecting it to behave like **time(v:)**. You can extract nanoseconds from a time column with **int(v: r._time)** when conversion is needed; prefer time literals/types in practical queries.

### 7.3. InfluxDB 3 Core — SQL

~~~sql
SELECT time, device, temperature_c
FROM environment
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
  AND site = 'plant-a'
ORDER BY time;
~~~

In **InfluxDB 3 Core**, **time** is the timestamp column and can be filtered with valid RFC3339 strings or explicit timestamp casts. SQL is powered by Apache Arrow DataFusion; **Flux is not used** in 3 Core. The query above assumes database **time_lab** is selected on connection.

To inspect nanosecond integers and convert integers back to an instant:

~~~sql
SELECT
  time,
  CAST(time AS BIGINT) AS epoch_ns,
  to_timestamp_nanos(1735689600123000000) AS sample_instant
FROM environment
WHERE site = 'plant-a'
ORDER BY time
LIMIT 5;
~~~

**CAST(time AS BIGINT)** in InfluxDB 3 SQL returns Unix nanoseconds. **to_timestamp_nanos()** converts Unix nanoseconds into a readable timestamp. Note that other SQL engines may handle epoch casts differently; this example is **specific to InfluxDB 3 Core**.

### 7.4. Same Instant, Multiple Boundary Forms

~~~text
Start: 2025-01-01T00:00:00Z
End:   2025-01-01T00:01:00Z (exclusive)

Equivalent in Vietnam:
Start: 2025-01-01T07:00:00+07:00
End:   2025-01-01T07:01:00+07:00 (exclusive)
~~~

If you query with UTC bounds while a dashboard renders in Asia/Ho_Chi_Minh, the time-axis labels will show **07:00–07:01**. The underlying instants are unchanged. Check both **dashboard timezone settings** and query syntax before suspecting InfluxDB altered the data.

## 8. Calendar Days, Time Windows, and Dashboard Timezones

### 8.1. Where Does "January 1 Data in Vietnam" Start in UTC?

The interval for **2025-01-01 in Asia/Ho_Chi_Minh**:

~~~text
Start local: 2025-01-01T00:00:00+07:00
Stop  local: 2025-01-02T00:00:00+07:00

Start UTC:   2024-12-31T17:00:00Z
Stop  UTC:   2025-01-01T17:00:00Z
~~~

Querying from **2025-01-01T00:00:00Z** to **2025-01-02T00:00:00Z** instead fetches the *UTC day*, shifted from the Vietnamese business day. When analyzing shifts, convert **shift boundaries in the proper time zone** into instants before filtering; do not blindly add/subtract 7 hours across all countries and dates.

### 8.2. 5-Minute Windows Can Shift Labels When Rendered

Suppose samples occur at **2025-01-01T00:04:59Z** and **2025-01-01T00:05:00Z**. With standard **[00:00, 00:05)** and **[00:05, 00:10)** windows, they belong to **two different buckets**. On a time-series chart, a point plotted at **00:05** can represent either the **window end** or the **window start**, depending on the function and tool.

In **Flux OSS 2.x**, **aggregateWindow(every: 5m, fn: mean)** by default sets the output timestamp from the window's **_stop** boundary. To change labeling, adjust **timeSrc** per supported syntax. In **InfluxDB 3 SQL**, **DATE_BIN(INTERVAL '5 minutes', time)** returns the bin start; pick and document one convention clearly. When comparing Flux and SQL dashboards, do not glance at the time labels and assume both results used the same sample set.

### 8.3. Daylight Saving Time (DST) and Calendar Windows

For a dashboard showing "daily totals in New York", a DST transition day can be **23 or 25 hours** long. Splitting into **fixed 24-hour UTC windows** will not match "midnight to midnight in New York". Flux provides **timezone.location()** and a **location** parameter for calendar-aware window boundaries; InfluxDB 3 SQL has DataFusion timezone/windowing tools whose exact syntax and behavior must be verified per version.

Principles:

- Store source instants in reconcilable UTC.
- Specify business time zones when computing *days/weeks/shifts*, not only when labeling the X-axis.
- When computing **latency or uptime**, subtract **two instants** rather than subtracting wall-clock hours across DST.
- For multi-site systems, record the IANA time zone per site; never use the viewer's local computer time zone as the default business time zone.

## 9. Collection and Operations: Three Clocks in the Pipeline

A sensor system typically involves three timestamps:

| Field/Timestamp | Where Assigned | Meaning | Should It Replace Measurement Time? |
| --- | --- | --- | --- |
| **event_time** | Sensor or gateway measuring the event | When the measurement actually occurred | This is the primary value if reliable |
| **received_at** | Broker/gateway/Telegraf receiving the message | When the message entered the pipeline | No, used to diagnose latency |
| **stored_at / query_visible_at** | InfluxDB or observability instrumentation | When data was accepted/queryable | No, used to monitor ingestion |

Not every InfluxDB version stores all three automatically. They are **design concepts**: if latency auditing is required, apps/gateways can store extra metadata or a dedicated pipeline-monitoring measurement. Avoid turning timestamps into high-cardinality tags.

### 9.1. Telegraf Example and Late-Arriving Data

Telegraf can receive metrics via **inputs.mqtt_consumer**, **inputs.cpu**, **inputs.http**, or other plugins. When a line protocol payload already carries a timestamp and the parser uses **data_format = "influx"**, that timestamp is parsed according to the format rules rather than automatically becoming the message receipt time. If the payload lacks a timestamp, the agent/parser assigns current time per plugin behavior.

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/environment"]
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "env_raw"
~~~

This output targets **InfluxDB OSS 2.x**. For **InfluxDB 3 Core**, use the appropriate native output or compatibility API for your Telegraf version; do not merely change the port while leaving organization/bucket fields as if it were the native v3 API. The TOML snippet illustrates the time flow and requires a live MQTT broker, bucket, token, and Telegraf instance to run.

**Operational tip:** synchronize clocks with NTP, measure skew between sources and gateways, and bound acceptable data lateness. When troubleshooting an empty dashboard, check **time range** and **precision** before concluding MQTT, Telegraf, or the write API is broken.

### 9.2. Retention and Backfill

Retention applies to stored timestamps, not when an operator triggers "replay". Writing a 2025 point into a 7-day retention bucket in 2026 may be rejected or swiftly evicted depending on policy and engine behavior. Therefore, a **successful write** alone does not prove historical points remain queryable.

When backfilling:

1. Pick a bucket/database with appropriate retention.
2. Preserve the measurement's **event_time** with exact precision.
3. Batch by time and monitor write/late errors.
4. Query back using the matching historical range, not "last 15 minutes".
5. Verify duplicate-point handling on your target version before replaying multiple times.

### 9.3. Alerts Must Know the Last Sample Time

Suppose a sensor measures every **10 seconds**; the last seen point is at **10:00**, and it is now **10:05**. A dashboard might still display "latest temperature = 26.4°C" even though the sensor disconnected. Alert rules should track **latest sample age** and raise **no-data alerts** alongside **threshold alerts**.

Measured lag can be split into **delay = ingest_time − event_time** and **staleness = now − last_event_time**. If the sensor clock is wrong, both numbers can be wrong (delay can even be negative); always monitor clock skew and distinguish "stale because of network delay" from "wrong source clock".

## 10. Safe Time Conversions in Applications

### 10.1. Python: Use Timezone-Aware `datetime` and Integer Milliseconds

Example using **Python 3.9+**:

~~~python
from datetime import datetime, timezone

raw = "2025-01-01T07:00:00.123+07:00"
instant = datetime.fromisoformat(raw)  # offset-aware datetime
utc_dt = instant.astimezone(timezone.utc)

epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
delta = utc_dt - epoch
total_seconds = delta.days * 86400 + delta.seconds
epoch_ms = total_seconds * 1000 + delta.microseconds // 1000

print(utc_dt.isoformat())  # 2025-01-01T00:00:00.123000+00:00
print(epoch_ms)            # 1735689600123
~~~

This avoids using floating-point **datetime.timestamp()** when exact **nanosecond** precision is required. Python's standard **datetime** type only stores up to **microseconds**, so it cannot retain all **9 fractional digits** directly. If exact nanoseconds are needed, use a nanosecond-capable library/parser or keep the fractional part as integers/digits.

If given a naive **datetime** (no timezone), many functions assume the host's local time zone when converting to epoch. Require senders to supply offsets/time zones or enforce explicit validation rather than guessing.

### 10.2. JavaScript: Millisecond `Date`, `BigInt` for Nanoseconds

~~~javascript
const iso = "2025-01-01T07:00:00.123+07:00";
const epochMs = Date.parse(iso);
const epochNs = BigInt(epochMs) * 1_000_000n;

console.log(epochMs);          // 1735689600123
console.log(epochNs.toString()); // 1735689600123000000
console.log(new Date(epochMs).toISOString());
// 2025-01-01T00:00:00.123Z
~~~

Standard JavaScript **Date** has **millisecond** resolution. Multiplying with `BigInt` above only converts **units**; it cannot recover **micro/nanoseconds** that never existed in the input. Never parse a 19-digit nanosecond integer into a `Number` and write it back, as precision will be lost. In JSON, `BigInt` cannot be serialized directly by `JSON.stringify`: convert it to a **string**, or use a serializer matching your API contract.

## 11. Failure Modes and Diagnostics

| Symptom | Common Cause | Check and Fix |
| --- | --- | --- |
| 2025 data appears in 1970 | Sending **ms** to an endpoint expecting **ns** | Compare the trailing number in line protocol with URL/client **precision** |
| Points shifted by exactly 7 hours | Interpreting Vietnam time as UTC or vice versa | Verify RFC3339 **with offset**, normalize to `Z` |
| Jan 1 dashboard includes Dec 31 or Jan 2 samples | Filtering by UTC day instead of local day | Convert both start and stop boundaries in the business timezone |
| Day has doubled or missing hour in global reports | DST or ambiguous local wall time | Use IANA timezone, proper calendar boundaries, and UTC instants |
| InfluxDB write succeeds but no samples appear | Wrong range, retention, historical timestamp, or wrong host clock | Query a wide absolute range and inspect retention policy |
| New points appear but timestamps look old | Network congestion, queued backlog, replay | Compare **event_time** against **received_at/now** |
| Flux and SQL queries show different time labels | Different window-labeling conventions | Compare **[start, stop)** windows and where each function places labels |
| Nanosecond timestamps change last digits in JSON/JS | `Number` cannot hold int64 nanos accurately | Use `BigInt`/string and verify serializers |
| Sensor heartbeat/stale alert never fires | Rule only evaluates existing samples | Add missing-data / staleness checks |
| Data breaks only on DST transition day | Using fixed 24h instead of calendar day | Use timezone and calendar-aware windows |
| `.123456789` truncated to `.123` | Client only supports milliseconds | Choose data types and parsers preserving full precision |

**Quick troubleshooting checklist:** (1) capture raw payload; (2) note timestamp and **unit**; (3) convert to RFC3339 **Z**; (4) compare event time vs. server time; (5) check retention; (6) run a `[start, stop)` query in UTC; (7) finally inspect dashboard timezone and aggregation settings.

## 12. Self-Check Exercises

**Exercise 1 — One instant, two representations.** Do these two strings represent the same instant?

~~~text
A: 2025-01-01T07:00:00+07:00
B: 2025-01-01T00:00:00Z
~~~

**Answer:** Yes, both are **1735689600 seconds** since the Unix epoch.

**Exercise 2 — Spotting wrong precision.** A client writes **1735689600123** to **/api/v2/write** but forgets **precision=ms**. How is the timestamp interpreted?

**Answer:** API v2 defaults to **ns**, so the number is read as **1735689600123 nanoseconds** after epoch, i.e., **1970-01-01T00:28:55.689600123Z**. To represent **2025-01-01T00:00:00.123Z**, pass **precision=ms** or convert the timestamp to **1735689600123000000 ns**.

**Exercise 3 — Local day filter range.** You need statistics for 2025-01-01 in Vietnam. Which UTC range should you use?

**Answer:** **[2024-12-31T17:00:00Z, 2025-01-01T17:00:00Z)**. Lower bound inclusive; upper bound exclusive.

**Exercise 4 — Query boundary.** Does a point at exactly **2025-01-01T00:01:00Z** belong to the window **[00:00:00Z, 00:01:00Z)**?

**Answer:** No. That point belongs to the next window starting at **00:01:00Z**.

**Exercise 5 — Late-arriving data.** A sensor measures at **10:00:00** and uploads at **10:02:30**. What timestamp should the point carry and what operational metrics should be tracked?

**Answer:** The point should carry **event time = 10:00:00** with an explicit timezone/offset; the system should also track **ingest lag (~150 seconds)** and latest sample age. If the source timestamp is lost, document that data carries **ingest time** and do not misinterpret it as sensor measurement time.

## 13. Key Takeaways and Official Documentation

- **An instant can have multiple RFC3339 representations; Unix timestamps count from the epoch and contain no time zone.**
- **RFC3339 with offset or Z** eliminates ambiguity when exchanging timestamps across systems.
- **Precision is an API contract**, never guess from digit count; v1/v2 default to **ns**, native v3 Core defaults to **auto** but should still be declared explicitly.
- **Keep clean event time** in raw data; choose business time zones when aggregating days/shifts, while dashboard time zones should only control display.
- **Match the query language to your version:** InfluxQL in 1.x, Flux in OSS 2.x, SQL/InfluxQL in 3 Core; pay attention to boundary rules and epoch units in each function.

Reference documentation:

1. [RFC 3339 – Date and Time on the Internet: Timestamps (IETF)](https://datatracker.ietf.org/doc/html/rfc3339).
2. [InfluxDB OSS 2.x – Unix timestamp, precision, RFC3339 (glossary)](https://docs.influxdata.com/influxdb/v2/reference/glossary/).
3. [InfluxDB OSS 2.x – Write data with API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
4. [InfluxDB 3 Core – Write API and precision by endpoint](https://docs.influxdata.com/influxdb3/core/api/write-data/).
5. [InfluxDB 3 Core – Line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
6. [Flux – time()](https://docs.influxdata.com/flux/v0/stdlib/universe/time/), [Flux – range()](https://docs.influxdata.com/flux/v0/stdlib/universe/range/), [Flux – int()](https://docs.influxdata.com/flux/v0/stdlib/universe/int/).
7. [InfluxDB OSS 1.x – Query API and epoch](https://docs.influxdata.com/influxdb/v1/api/query/), [InfluxQL time and timezones](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).
8. [InfluxDB 3 Core – SQL CAST for timestamps](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/), [Time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
9. [Flux timezone.location() and impact on windows](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/).

> **Operational Principle:** Before asking "Where is my data?", verify **timestamp unit**, **offset/timezone**, **when the event occurred**, **query boundaries**, and **retention policy**. Those five facts usually pinpoint the root cause of seemingly missing or corrupted time-series data.