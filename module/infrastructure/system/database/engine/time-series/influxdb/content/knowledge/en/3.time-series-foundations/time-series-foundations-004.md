# Storing in UTC and Displaying in the User's Time Zone

> **Chapter:** Time-Series Foundations  
> **Scope:** InfluxDB for metrics, sensors, and events; applies time principles across line protocol, InfluxQL/Flux/SQL queries, Telegraf, dashboards, and alerts.  
> **Core Principle:** The instant an event occurs is unique on the global timeline. Store and exchange that instant as UTC or a Unix timestamp; convert to a specific time zone only when users view it, or when business logic defines an interval by **local calendar**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **absolute instant (instant)**, **local wall time**, **UTC offset**, and **IANA time zone**.
2. Explain why InfluxDB should receive timestamps with offsets/UTC or unit-qualified Unix epochs rather than timezone-less date-time strings.
3. Accurately calculate query bounds for "January 1 in Ho Chi Minh City" from local date to UTC range; never confuse a local day with 24 hours starting at 00:00 UTC.
4. Handle repeated or nonexistent wall-clock times during Daylight Saving Time (DST) transitions, unifying sensor telemetry and display across multiple countries.
5. Apply these rules cleanly in InfluxDB 1.x (InfluxQL), 2.x (Flux), and InfluxDB 3 (SQL/InfluxQL), Telegraf, APIs, and dashboards.
6. Catch common errors: 7-hour offsets, wrong `s/ms/ns` scaling, future timestamps, double time-zone shifts, and grouping data into the wrong day.

## 2. Four Easily Confused Concepts

Suppose a gateway in Ho Chi Minh City records a temperature at **07:00 on 2025-01-01 local time**:

| Representation | Value | Meaning |
|---|---|---|
| Local wall time | `2025-01-01 07:00:00` | Cannot determine an instant without a time zone or offset |
| Local time with offset | `2025-01-01T07:00:00+07:00` | Unambiguous instant; local time is seven hours ahead of UTC |
| RFC 3339 UTC | `2025-01-01T00:00:00Z` | Same instant; `Z` means UTC / `+00:00` offset |
| Unix timestamp (seconds) | `1735689600` | Seconds since `1970-01-01T00:00:00Z` |
| Unix timestamp (milliseconds) | `1735689600000` | Same instant in milliseconds |
| Unix timestamp (nanoseconds) | `1735689600000000000` | Same instant in nanoseconds |

An **instant** is a single point on the timeline. Local wall time is how a clock at a particular place displays that instant. From bare local wall time alone, you **cannot** reliably deduce the instant.

A **UTC offset** like `+07:00` states how far a clock is from UTC **at that moment**. An **IANA time zone** such as `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, `Europe/Berlin`, or `America/New_York` is a full set of historical and future rules (including DST where applicable). A fixed offset cannot replace an IANA time zone across all dates.

Another Ho Chi Minh City example:

~~~text
2025-01-01T00:00:00+07:00
  = 2024-12-31T17:00:00Z
  = 1735664400 seconds since Unix epoch
~~~

Both strings describe **the same event**, even though the calendar date differs. If you take the local string `00:00` and append `Z` without converting, you shift the event by **7 hours**.

### 2.1. What Does "Store UTC" Actually Mean?

In InfluxDB, a point's timestamp represents an **instant**, typically ingested as a Unix epoch at the precision configured on the write API. A Unix timestamp itself contains no region name like `Asia/Ho_Chi_Minh`. The exact same stored point can be rendered in any time zone without modifying underlying data.

"Store UTC" means:

- Normalize incoming data to an **accurate instant** before writing, requiring explicit offsets when accepting date-time strings.
- When writing line protocol, convert timestamps to **epoch integers matching the request precision**.
- When APIs or apps serialize timestamps as text, prefer RFC 3339 with `Z` or a full offset; never emit "naive" timestamp strings.
- Store the **IANA time zone associated with a user, site, or device** in metadata when business rules require local calendar days or schedules. That metadata is separate from the per-point instant.

You neither need nor want separate "Vietnam timezone" and "US timezone" databases solely to serve dashboards.

### 2.2. Three Kinds of Time in a Pipeline

| Type | Example | Usage |
|---|---|---|
| **Event time** | Sensor measures at `2025-01-01T00:00:00Z` | Primary timestamp of the point used for time-series analytics |
| **Ingest time** | Server receives data at `2025-01-01T00:00:04Z` | Measures transport lag and pipeline health; can be stored as separate metadata |
| **Processing/alert time** | Rule runs at `2025-01-01T00:00:10Z` | Measures alert latency and job execution |

In IoT, a gateway may lose connectivity for 30 minutes and then backfill. If the server stamps receipt time instead of event time, the temperature chart will show a "cluster" of points at the wrong time. Whenever reliable measurement time is available, **send the actual measurement timestamp**. When a device lacks an accurate clock, document the timestamp's reliability and latency before using it in reports.

## 3. Journey of a Point: From Device to Chart

~~~mermaid
flowchart LR
    A["Sensor/gateway<br/>Event instant + local offset"] --> B["Normalize<br/>UTC/epoch + precision"]
    B --> C["Telegraf / Write API<br/>line protocol"]
    C --> D["InfluxDB<br/>absolute timestamp"]
    D --> E["Query<br/>filter UTC range"]
    E --> F["API / Dashboard<br/>convert to IANA timezone"]
    G["Metadata<br/>site/user timezone"] --> F
    G --> H["Compute local<br/>day boundaries"]
    H --> E
~~~

The pipeline has two distinct flows:

1. **Observation data:** event time → UTC/epoch → storage → query.
2. **Presentation context:** user or plant time zone → compute local day boundaries / chart labels.

The golden rule is **never convert time zones twice**. The server does not "add 7 hours to a Unix timestamp so Vietnamese users see the right time"; the server stores the instant, and the UI converts its presentation.

## 4. UTC, RFC 3339, and Timestamp Precision in InfluxDB

InfluxDB line protocol has the format:

~~~text
measurement,tag_key=tag_value field_key=field_value[,field_key=field_value] timestamp
~~~

Example reading at 07:00 in Ho Chi Minh City (= 00:00 UTC):

~~~text
factory_sensor,site=hcm,device=s17 temperature=28.6,humidity=62.1,online=true 1735689600000000000
~~~

- `factory_sensor` is the measurement (queried as a table in InfluxDB 3).
- `site` and `device` are **tags** used for classifying, filtering, and grouping.
- `temperature`, `humidity`, and `online` are **fields** holding measured values.
- `1735689600000000000` is **epoch nanoseconds**, representing `2025-01-01T00:00:00Z`.

### 4.1. Precision Is Part of the API Contract

| Precision | Abbreviation | Timestamp for Example Instant |
|---|---|---|
| Seconds | `s` | `1735689600` |
| Milliseconds | `ms` | `1735689600000` |
| Microseconds | `us` or `µs` depending on API | `1735689600000000` |
| Nanoseconds | `ns` | `1735689600000000000` |

**Wrong precision produces wrong dates or rejected writes**. For instance, sending `1735689600` (seconds) to an endpoint expecting `ns` places the point near 1970 rather than 2025-01-01. Some engines/APIs reject timestamps outside supported ranges; never assume the server guesses your unit automatically.

In InfluxDB 1.x, `/write` accepts `precision`; in InfluxDB 2.x, `/api/v2/write` also accepts `precision`; InfluxDB 3 Core/Enterprise provide product-specific line protocol endpoints supporting precision configuration. When omitted, **check the exact default of the endpoint/client you are using**, rather than guessing from digit count.

Example request for **InfluxDB 2.x** (using matching v2 host, bucket, organization, and token):

~~~http
POST /api/v2/write?org=plant-team&bucket=metrics_30d&precision=ns HTTP/1.1
Host: influxdb.example.internal:8086
Authorization: Token <ACCESS_TOKEN>
Content-Type: text/plain

factory_sensor,site=hcm,device=s17 temperature=28.6 1735689600000000000
~~~

This is a **v2 protocol example**; do not blindly apply `org/bucket` to InfluxDB 3 Core's native API or every Cloud v3 service. InfluxDB 3 provides compatibility write APIs, but database/bucket names and authentication must be verified against the exact product and version.

### 4.2. Avoiding Precision Loss on Numeric Timestamps in JavaScript

An `ns` timestamp like `1735689600000000000` **exceeds** JavaScript's `Number.MAX_SAFE_INTEGER`. Do not parse it from JSON as a regular number expecting to keep every nanosecond:

~~~javascript
// Keep nanoseconds as a string or BigInt.
const nsText = "1735689600000000000";
const ns = BigInt(nsText);
const ms = Number(ns / 1_000_000n); // Date only holds milliseconds

const utcDate = new Date(ms);
console.log(utcDate.toISOString()); // 2025-01-01T00:00:00.000Z
~~~

If returning JSON, convert `BigInt` to a **string**, because `JSON.stringify()` cannot serialize `BigInt` directly. If your app only renders charts at millisecond precision, use `ms` epochs or RFC 3339; if sub-millisecond precision is required, store and exchange the nanosecond component separately or in a type that preserves it.

### 4.3. When May the Timestamp Be Omitted?

If you omit the trailing timestamp in line protocol, the server normally assigns the **receive/write** time. This is acceptable for real-time metrics lacking a reliable event time; it is inappropriate when collecting delayed records, backfilling from gateways, or re-ingesting history where measurement time must be preserved.

## 5. Querying a "Local Day" Properly

Suppose a user asks: **"Show all data from the HCM plant on 2025-01-01, Vietnam time."**

Ho Chi Minh City uses `Asia/Ho_Chi_Minh` (UTC+07 in this example). A local day starts at 00:00 and ends at 00:00 the next day:

~~~text
2025-01-01 in Asia/Ho_Chi_Minh:
  start_local = 2025-01-01T00:00:00+07:00
  end_local   = 2025-01-02T00:00:00+07:00

Converted to UTC:
  start_utc   = 2024-12-31T17:00:00Z
  end_utc     = 2025-01-01T17:00:00Z

Filter: start_utc <= time < end_utc
~~~

The **half-open interval** `[start, end)` ensures a point at exactly 00:00 of the next day belongs solely to the next day, preventing double-counting across multi-day reports. Never use `<= end` or tricks like subtracting "1 millisecond", because data may have nanosecond precision.

### 5.1. InfluxDB 3 Core/Enterprise: SQL

~~~sql
-- InfluxDB 3: SQL, table factory_sensor.
-- UTC interval matching 2025-01-01 in Ho Chi Minh City.
SELECT time, site, device, temperature
FROM factory_sensor
WHERE time >= '2024-12-31T17:00:00Z'
  AND time <  '2025-01-01T17:00:00Z'
  AND site = 'hcm'
ORDER BY time;
~~~

SQL here filters **instants in UTC**. SQL does not need to "convert the time column to Vietnam time" before filtering. The API/UI layer formats returned timestamps for the viewer's region. Timezone conversion or calendar-bucketing functions in SQL engines can vary across InfluxDB 3 products and releases; prefer computing explicit UTC bounds before issuing the query.

### 5.2. InfluxDB OSS 2.x: Flux

~~~flux
// Flux for InfluxDB 2.x and legacy systems supporting Flux.
from(bucket: "metrics_30d")
  |> range(
    start: 2024-12-31T17:00:00Z,
    stop: 2025-01-01T17:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature" and
    r.site == "hcm"
  )
~~~

Flux `range(start:, stop:)` includes `start` and excludes `stop`. **InfluxDB 3 does not officially support Flux queries**; on InfluxDB 3, use SQL or InfluxQL instead, even if the backend accepts v2-compatible writes.

### 5.3. InfluxDB 1.x: InfluxQL

~~~sql
-- InfluxQL: InfluxDB 1.x / compatible InfluxQL endpoints.
SELECT "temperature"
FROM "factory_sensor"
WHERE time >= '2024-12-31T17:00:00Z'
  AND time <  '2025-01-01T17:00:00Z'
  AND "site" = 'hcm'
TZ('Asia/Ho_Chi_Minh')
~~~

In InfluxQL v1, `TZ('Asia/Ho_Chi_Minh')` adjusts **the returned timestamp representation** to the named time zone. It does **not** alter stored instants. Do not confuse `TZ` with adding offsets to timestamps. For `GROUP BY time()` and InfluxQL time-zone handling on specific v3 backends, verify documentation and test before building daily reports.

### 5.4. Computing UTC Bounds in Python Instead of Manually Adding/Subtracting 7 Hours

Example in Python 3.9+ using the standard `zoneinfo` module and IANA time zones:

~~~python
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

def utc_bounds(local_day: date, zone_name: str):
    tz = ZoneInfo(zone_name)
    start_local = datetime.combine(local_day, time.min, tzinfo=tz)
    end_local = datetime.combine(
        local_day + timedelta(days=1), time.min, tzinfo=tz
    )
    return (
        start_local.astimezone(timezone.utc),
        end_local.astimezone(timezone.utc),
    )

start_utc, end_utc = utc_bounds(
    date(2025, 1, 1), "Asia/Ho_Chi_Minh"
)
print(start_utc.isoformat())  # 2024-12-31T17:00:00+00:00
print(end_utc.isoformat())    # 2025-01-01T17:00:00+00:00

# Use these 2 instants as start (inclusive) and end (exclusive).
~~~

`zoneinfo` relies on IANA time-zone data; on some Windows/container environments you must install the `tzdata` package if the OS lacks a timezone database. Never use the server's local time zone as a stand-in for user time zones in multi-country reporting.

## 6. Converting UTC to the User's Display Time

When an API returns an instant as `2025-01-01T00:00:00Z`, different viewers see the same point:

| Viewer | IANA Timezone | Displayed Time |
|---|---|---|
| Engineer in Vietnam | `Asia/Ho_Chi_Minh` | `01/01/2025 07:00:00` |
| Operations team in Tokyo | `Asia/Tokyo` | `01/01/2025 09:00:00` |
| Team in New York | `America/New_York` | `31/12/2024 19:00:00` (EST, UTC−05) |

None of the underlying records differ: all three viewers are looking at **the exact same instant**.

### 6.1. JavaScript: Format at Render Time, Never Mutate the Epoch

~~~javascript
const eventTimeUtc = "2025-01-01T00:00:00Z";
const instant = new Date(eventTimeUtc);

function formatForZone(date, zone) {
  return new Intl.DateTimeFormat("vi-VN", {
    timeZone: zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
    timeZoneName: "short",
  }).format(date);
}

console.log(formatForZone(instant, "Asia/Ho_Chi_Minh"));
console.log(formatForZone(instant, "America/New_York"));

// The instant remains UTC:
console.log(instant.toISOString()); // 2025-01-01T00:00:00.000Z
~~~

`Intl.DateTimeFormat` uses the runtime's time-zone database. For global charts, set the zone from user/site configuration, or expose an explicit `UTC / Browser / Fixed Timezone` selector with clear labels.

**Avoid two JavaScript bugs:**

- `new Date("2025-01-01T07:00:00")` has no `Z` or offset and is typically parsed in **the runtime's local time zone**; two machines can resolve it to different instants.
- Never do `new Date(eventTime.getTime() + 7 * 3600_000)` and then format with `Asia/Ho_Chi_Minh`; that creates a **double shift** and displays another 7 hours ahead.

### 6.2. Python: Display or CSV Export

~~~python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

utc_time = datetime.fromisoformat("2025-01-01T00:00:00+00:00")
local_time = utc_time.astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))

print(local_time.isoformat())  # 2025-01-01T07:00:00+07:00
print(utc_time.isoformat())    # 2025-01-01T00:00:00+00:00
~~~

When exporting CSV, name columns clearly such as `event_time_utc` or format values as ISO 8601/RFC 3339 with offsets, and include `timezone` in metadata if providing local-time columns. A CSV containing bare `01/01/2025 07:00` is easily misinterpreted upon re-import.

## 7. Why Does DST Make a Day 23 or 25 Hours Long?

Vietnam does not currently observe Daylight Saving Time, but data from other countries often involves DST. `America/New_York` in 2024 illustrates both transitions:

| Event | UTC Instant | Local Time |
|---|---|---|
| Before spring-forward to DST | `2024-03-10T06:30:00Z` | `2024-03-10 01:30 EST` |
| After spring-forward to DST | `2024-03-10T07:30:00Z` | `2024-03-10 03:30 EDT` |
| Before fall-back to standard time | `2024-11-03T05:30:00Z` | `2024-11-03 01:30 EDT` |
| After fall-back to standard time | `2024-11-03T06:30:00Z` | `2024-11-03 01:30 EST` |

On **2024-03-10** in New York, the day has **23 hours**: 02:00–02:59 never appears on local clocks. On **2024-11-03**, the day has **25 hours**: 01:00–01:59 occurs twice. Both `01:30` points on November 3 are **two distinct instants**, one real hour apart.

Consequently, all of the following assumptions fail:

- "Every local day is always 86,400 seconds."
- "Compute daily report end time by adding 24 hours to UTC start."
- "Grouping by `date_bin(INTERVAL '1 day', time)` in UTC automatically produces local calendar days."
- "Dropping the offset and storing `2024-11-03 01:30` is sufficient."

### 7.1. DST Day Boundaries in Python

~~~python
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

def day_length_hours(day, zone):
    tz = ZoneInfo(zone)
    begin = datetime.combine(day, time.min, tzinfo=tz)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
    # Subtract *two UTC instants* rather than subtracting two datetimes
    # with the same tzinfo (same-tz subtraction can compute wall-time differences).
    delta = end.astimezone(timezone.utc) - begin.astimezone(timezone.utc)
    return delta.total_seconds() / 3600

print(day_length_hours(date(2024, 3, 10), "America/New_York"))  # 23.0
print(day_length_hours(date(2024, 11, 3), "America/New_York"))  # 25.0
print(day_length_hours(date(2025, 1, 1), "Asia/Ho_Chi_Minh"))   # 24.0
~~~

When parsing a repeated local wall time (`01:30`), Python's `zoneinfo` supports `fold=0` and `fold=1` to distinguish the first and second occurrence:

~~~python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ny = ZoneInfo("America/New_York")
first = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=0)
second = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=1)

print(first.astimezone(timezone.utc).isoformat())   # 2024-11-03T05:30:00+00:00
print(second.astimezone(timezone.utc).isoformat())  # 2024-11-03T06:30:00+00:00
~~~

**In business APIs:** if a user enters a nonexistent or ambiguous local time, enforce an explicit validation/disambiguation policy. Avoid silently guessing an instant and writing it to InfluxDB.

## 8. Grouping Data by Hour/Day: "Last 24 Hours" vs. "Today"

The questions below have different meanings:

| Request | Exact Interval | Example |
|---|---|---|
| "Last 24 hours" | Sliding window `[now−24h, now)` by instant | Exactly 24 hours of elapsed time |
| "Today in HCMC" | From 00:00 of the current date in `Asia/Ho_Chi_Minh` until now | Length depends on when you view it |
| "2024-03-10 in New York" | Local midnight to next local midnight, converted to UTC | Only 23 hours long |
| "2024-11-03 in New York" | Two local midnights enclosing that date | 25 hours long |

When analyzing **daily metrics** or events by user calendar day, the application must **compute calendar windows in the business time zone** and convert bounds to UTC. When measuring durations (uptime, latency), subtract **instants** on the UTC timeline.

### 8.1. InfluxDB 2 Flux: Grouping by Local Calendar

In Flux, several windowing functions accept a `location` argument using an IANA time zone. Example aggregating daily temperatures at the HCM plant (for **Flux v2**):

~~~flux
import "timezone"

from(bucket: "metrics_30d")
  |> range(start: -30d)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature" and
    r.site == "hcm"
  )
  |> aggregateWindow(
    every: 1d,
    fn: mean,
    createEmpty: false,
    location: timezone.location(name: "Asia/Ho_Chi_Minh")
  )
~~~

Note: the meaning of `_time` after `aggregateWindow` depends on parameters such as `timeSrc` (commonly defaulting to window end), so do not assume it represents **start of day**. When labeling "January 1", derive labels from the computed **local calendar boundaries** and verify how the client renders returned timestamps.

### 8.2. InfluxDB 3 SQL: Do Not Mistake Daily UTC Bins for Local Days

~~~sql
-- Fixed 1-day windows along the timestamp axis.
-- Does NOT automatically match America/New_York or Asia/Ho_Chi_Minh calendar days.
SELECT date_bin(INTERVAL '1 day', time) AS window_utc,
       AVG(temperature) AS avg_temp
FROM factory_sensor
WHERE time >= now() - INTERVAL '7 days'
GROUP BY 1
ORDER BY 1;
~~~

`date_bin` creates fixed-length intervals anchored on the timeline; if the requirement is **by local day**, establish the time zone and calendar rules first. A safe, auditable approach for a small set of days is for the application to compute `[start_utc, end_utc)` for **each local day** and run per-interval aggregations (or use timezone/calendar window features verified for your exact SQL dialect and version).

**Additional nuance:** If a sensor sends points unevenly, `AVG(temperature)` is a **sample-weighted mean**, not automatically a time-weighted mean. Correcting time zones does not fix sampling bias; if an SLA requires "time-weighted average temperature", address sampling intervals, gaps, and time weighting explicitly.

## 9. Telegraf, Sensors, and Late-Arriving Data

Telegraf collects metrics from input plugins and forwards them via output plugins into InfluxDB. **Telegraf is not the place to "add 7 hours" to a timestamp**. It should receive accurate instants and forward them with the right precision.

Example device flow:

~~~text
Device (site=hcm):
  measured_at = 2025-01-01T07:00:00+07:00
  temperature = 28.6

Gateway:
  parse RFC3339 => 2025-01-01T00:00:00Z
  epoch_ns      => 1735689600000000000

Telegraf / API:
  factory_sensor,site=hcm,device=s17 temperature=28.6 1735689600000000000

InfluxDB:
  time => accurate UTC instant

Dashboard:
  user timezone Asia/Ho_Chi_Minh => "01/01/2025 07:00"
  user timezone America/New_York => "31/12/2024 19:00"
~~~

**Checklist when configuring Telegraf:**

1. Does the input plugin extract timestamps from the payload, or default to collection time?
2. If parsing JSON/CSV/MQTT, do timestamp strings include an offset? Does the parser specify the exact format and time zone?
3. Which output plugin is configured? `outputs.influxdb` targets v1 APIs, `outputs.influxdb_v2` targets v2/compatibility APIs, and `outputs.influxdb_v3` targets native v3 where supported; **do not guess plugin names from Cloud engine generations**.
4. Does the outgoing precision match the API configuration? Are servers, gateways, and devices synced via NTP or an equivalent mechanism?
5. Does the device buffer/retry during outages? During replay, are original timestamps preserved?
6. Might backfilled data be older than retention or exceed product/plan ingest limits?

A valid-looking Telegraf config is no substitute for testing with **one point having a known timestamp** and reading it back from InfluxDB. String fields like `last_seen_local` may assist auditing, but never replace standard timestamps for time-series charting.

### 9.1. Alerts from Device Clocks

If NTP drifts, a device may emit "points from the future" or the distant past. Dashboards may appear blank even when ingestion succeeds because they default to `now() - 1h`. Monitor:

- `ingest_time - event_time`: indicates transport/buffering delay, but is trustworthy only when clocks are synchronized.
- Percentage of records dropped because timestamps fall outside backend limits.
- Anomalous future-dated points; alert when clock skew exceeds operational thresholds.
- Data loss rates and precision/parsing errors.

When measuring **duration** on a single host, prefer the runtime's monotonic clock; wall clocks can jump due to NTP adjustments. Emit the resulting duration as a metric, while storing the event timestamp as a UTC instant.

## 10. Retention, Dashboards, and Alerting Across Time Zones

### 10.1. Retention Evaluates Timestamp Age, Not Local Date Labels

Across InfluxDB editions, retention policies, bucket retention, and database retention enforce **data lifespan** per product mechanics. Do not interpret "retain 30 days" as "retain 30 complete local calendar days in every time zone". Data near local midnight can age out by timestamp while a daily report still needs all points; include safety margin in retention for latency, backfills, and reporting delays.

**Version note:** InfluxDB 1 uses retention policies; InfluxDB 2 uses buckets; InfluxDB 3 Core/Enterprise use database retention, with differing features and limits across Core, Enterprise, and Cloud tiers. This lesson focuses on **time semantics**, not unifying administrative APIs across generations.

### 10.2. Multi-Region Dashboards

A well-designed dashboard offers a choice between **UTC / browser timezone / fixed site timezone**. When viewing multiple plants on one dashboard, decide intentionally whether to compare **the same instant** (UTC works well) or **the same local operating hour** (split by site/timezone).

Chart labels should be explicit: `09:00 JST`, `07:00 ICT`, or at minimum show `Asia/Tokyo`/`Asia/Ho_Chi_Minh`. During DST, two points can both display "01:30"; include offset/timezone abbreviations or UTC tooltips so users can tell them apart.

In Grafana, dashboard and browser timezone settings affect X-axis labels. Queries with accurate UTC bounds still display in local time zones **without modifying timestamps in InfluxDB**.

### 10.3. Alerts and Operating Schedules

- Alert "CPU > 90% for 5 minutes": evaluate **elapsed duration** over UTC/instants; time zones only affect timestamp formatting in notifications.
- Alert "no data for 10 minutes": compare `now` against the latest timestamp, while checking whether the pipeline is buffering.
- Alert "operating outside 08:00–17:00 on business days in Berlin": use **IANA `Europe/Berlin` and the local calendar**, accounting for DST and business holidays. Never hardcode "Berlin = UTC+1" year-round.
- Shift reports covering 22:00–06:00: a shift can **span two calendar dates**, and on DST transition nights can be longer or shorter than eight hours. Resolve shift bounds in the local time zone and convert to UTC before querying.

InfluxDB 2 Flux tasks/checks, v1 Kapacitor/TICK, and v3 Processing Engine/Grafana Alerting have different scheduling mechanisms. When migrating versions, re-verify cron/timezone settings, DST behavior, and alert states—not just the query text.

## 11. API and Schema Design to Prevent Time Shifts

| Area | Do | Avoid |
|---|---|---|
| Write payloads | Epoch with declared precision, or RFC 3339 with `Z`/offset converted to epoch | Bare `YYYY-MM-DD HH:mm:ss` without timezone |
| API field names | `event_time_utc` or `event_time` with documented contract | `time_local` as the sole timestamp of a record |
| Site/user timezone | Store IANA timezone in site/user metadata | Using `+07:00` as a universal timezone identifier for all places/dates |
| Queries | Convert local ranges to `[start_utc,end_utc)` before filtering | Extracting `date(time)` in UTC and assuming it matches local date |
| UI formatting | `Intl.DateTimeFormat(..., {timeZone: ...})` | Manually adding hours and formatting again |
| Sensor writes | Preserve event time on delayed delivery; sync clocks | Stamping current server time onto historical data |
| Precision | Specify and verify `s/ms/us/ns` end-to-end | Guessing units from digit length |
| DST overlap | Disambiguate via offset/instant; clear input rules | Storing only "01:30" and losing first vs. second occurrence |

**Subtle design point:** Sometimes you need both the **UTC instant** and **local wall time + zone** for compliance or scheduling records (for instance, a train scheduled for "08:00 daily Berlin time" or field-audit logs tied to a local clock). In such cases, local wall time serves as supplementary **business context**, never as a replacement key for the point's UTC event timestamp.

## 12. Testing and Troubleshooting Procedure

When a dashboard shows a "7-hour offset" or "missing start-of-day data", inspect in this order:

1. **Read the raw timestamp** of a known point: does it carry `Z`/offset or is it a Unix epoch? What is its precision? Compare against device measurement time.
2. **Convert to UTC with a reliable tool** and confirm one unique instant; cross-check `2025-01-01T07:00:00+07:00 = 2025-01-01T00:00:00Z`.
3. **Inspect the UTC query range**: local days need adjusted UTC start/end bounds; avoid 00:00 UTC mistakes and avoid `<= end`.
4. **Inspect raw query output** without chart rendering; compare returned times with raw points, and check whether server/CLI formats output as UTC or local time.
5. **Check browser/dashboard timezone**, verifying whether an API layer already formatted local time before the UI converted it a second time.
6. **Check NTP, buffers, future/past timestamps**, DST schedules, and retention limits if points are missing.
7. **Check aggregation windows**: are daily buckets aligned to UTC, user timezone, or site timezone? Are boundary points double-counted?

### Minimum Test Suite

| Test Case | Input | Pass Criterion |
|---|---|---|
| One instant, two regions | `2025-01-01T00:00:00Z` | HCMC shows 07:00; New York shows 19:00 previous day |
| Start of day in HCMC | `2025-01-01T00:00:00+07:00` | Exact UTC is `2024-12-31T17:00:00Z` |
| Precision | `1735689600000000000` with `ns` | Read back yields `2025-01-01T00:00:00Z` |
| Day boundary | Point at exact `2025-01-01T17:00:00Z` | Excluded from 2025-01-01 in HCMC |
| DST spring-forward day | `2024-03-10` in New York | Day window spans 23 hours |
| DST fall-back day | `2024-11-03` in New York | Day window spans 25 hours; both 01:30 points distinguished |
| Replay after outage | Gateway sends valid older points | Queries place points at **event time**, not bunched at replay time |

## 13. Applied Exercises and Suggested Answers

### Exercise 1 — Evaluating an Engineer's Claim

"A measurement taken at 08:00 in Ho Chi Minh City must have 7 hours added to its Unix timestamp before writing to InfluxDB so charts in Vietnam display the right time."

**Answer:** False. From `08:00+07:00`, you **subtract the offset to get UTC** when parsing into an instant, then write the true epoch. At display time, the UI converts UTC to `Asia/Ho_Chi_Minh`. Adding 7 hours to the epoch alters when the event occurred.

### Exercise 2 — Converting a Local Day to a UTC Interval

Choose the InfluxDB query interval for **2025-01-02** in Ho Chi Minh City.

**Answer:**

~~~text
start_local = 2025-01-02T00:00:00+07:00
end_local   = 2025-01-03T00:00:00+07:00
start_utc   = 2025-01-01T17:00:00Z
end_utc     = 2025-01-02T17:00:00Z

WHERE time >= '2025-01-01T17:00:00Z'
  AND time < '2025-01-02T17:00:00Z'
~~~

### Exercise 3 — Ambiguous Time During DST Transition

A New York plant sends log timestamp `2024-11-03 01:30:00` without an offset. Why can't the exact instant be determined?

**Answer:** DST ends on that date; `01:30` occurs twice: `05:30Z` (EDT) and `06:30Z` (EST). You need an offset, a timezone with `fold`/occurrence selection policy, or a UTC timestamp from the device to disambiguate.

### Exercise 4 — Writing System Requirements

An executive dashboard displays metrics from three sites—HCMC, Berlin, and New York—each by "local business day". Describe the querying strategy.

**Suggested answer:** Site metadata stores the IANA time zone; filters pick dates in each site's local calendar; compute dedicated UTC `[start, end)` bounds per site accounting for DST, filtering with `[start,end)`; aggregate by each site's calendar; UI displays explicit timezone labels and makes an intentional choice between comparing simultaneous instants vs. aligned local operating hours.

## 14. Key Takeaways and Reference Documentation

**Three rules to uphold in system design:**

1. **Store accurate instants:** event timestamps are UTC/epoch with explicit precision; the host machine's timezone must never dictate event timezone.
2. **Filter accurate intervals:** **local calendar** queries convert both day boundaries to UTC and use `[start,end)`, especially across DST.
3. **Display in proper context:** let the UI convert instants to the viewer's or site's IANA time zone; label time zones explicitly and avoid double conversion.

Version-specific reference documentation:

- [InfluxDB line protocol (v2): timestamps and precision](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB 3 Core: line protocol](https://docs.influxdata.com/influxdb3/core/reference/syntax/line-protocol/)
- [InfluxDB 3 Core: SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/)
- [InfluxDB 1: querying InfluxQL and `TZ()`](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
- [Flux: `aggregateWindow`, `location` parameter](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/)
- [RFC 3339: date and time format with offsets](https://www.rfc-editor.org/rfc/rfc3339)
- [IANA Time Zone Database](https://www.iana.org/time-zones)
- [Python: `zoneinfo`](https://docs.python.org/3/library/zoneinfo.html)
- [MDN: `Intl.DateTimeFormat` and time zones](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/DateTimeFormat)

When upgrading InfluxDB 1/2 to generation 3, re-test APIs, SQL/Flux, and windowing strategies; **the rules of UTC instants and local day boundaries remain unchanged**, even as query execution engines change.