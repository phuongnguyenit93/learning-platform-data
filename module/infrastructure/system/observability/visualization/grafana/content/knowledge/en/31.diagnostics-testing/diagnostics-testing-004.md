# Checking Time, Timezones, and Units When Metrics Display Incorrectly

## 1. Goal: Determine Whether the Error Is in Timestamp, Measurement, or Presentation

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning** to analyze system incidents. Within the **Diagnostics and Testing** chapter, this lesson guides you through **checking time, timezones, and units when metrics display incorrectly**, to distinguish source-data errors from query, dashboard, or formatter errors.

An on-call responder opens the Checkout dashboard and sees a 5xx spike at 02:00 while logs show 09:00; p95 shows 250 ms in one panel and 0.25 s in another; error ratio is 0.03 yet the dashboard displays 0.03% instead of 3%; memory displays 8.5 GB in one panel and 8.5 Gb in another. A trace might appear to start several minutes before its log for the exact same request. An SQL event might have occurred yesterday yet fail to appear when the dashboard filters for Today.

Those symptoms can arise from very different causes:
1. **Wrong timestamp** directly at the application/collector or ingest pipeline.
2. **Misinterpreted timezone** during storage, querying, or display.
3. **Clock skew** across hosts.
4. **Inconsistent measurement units** across metric, query, and panel.
5. **Field overrides/transformations** altering presentation or scaling.
6. **Time range/step/window** causing viewers to misread the data window.

After this lesson, you will be able to:
- Distinguish event time, ingestion time, query evaluation time, and display time.
- Understand UTC, Unix epoch, browser/dashboard timezones, and the impact of Daylight Saving Time (DST).
- Diagnose timestamps across Prometheus, Loki, Tempo, and SQL datasources.
- Verify seconds, milliseconds, microseconds, nanoseconds, and bytes/bits/percent/rate units.
- Distinguish unit formatters from real value conversions in queries.
- Use Explore, Query Inspector, Inspect Data, field overrides, and raw values to spot discrepancies.
- Inspect clock synchronization and timestamp parsing in pipelines.
- Build a testing workflow with known timestamps and values.

> **Scope:** Field names, macros, menus, and unit types vary by datasource, plugin, and Grafana version. Metric names and SQL tables below are illustrative examples. Before editing a dashboard, verify the actual schema and a few sample records with known timestamps and values.

## 2. Four Timestamps to Distinguish

When observing an event in Grafana, at least four time concepts exist:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred per the source clock | Checkout logs HTTP 500 at 10:15:03 UTC |
| **Ingestion/received time** | When the collector/backend received the data | Loki ingests the log at 10:15:05 UTC |
| **Query/evaluation time** | Timestamp at which the query engine evaluates an expression | Prometheus range query evaluates at each step |
| **Display time** | Timestamp formatted for display on an axis or tooltip | Browser displays 17:15:03 GMT+7 |

A log arriving 2 minutes late can have an event time of 10:15 and an ingestion time of 10:17. A panel displaying 17:15 in a GMT+7 browser can be completely accurate if the underlying data is 10:15 UTC. Never "fix the timezone" merely because two displayed timestamps differ without checking which time concept each represents.

### 2.1. Time Flow from Application to Dashboard

```mermaid
flowchart LR
    A["Application event"] --> B["Timestamp at producer"]
    B --> C["Collector / parser"]
    C --> D["Backend stores event time"]
    D --> E["Grafana query range"]
    E --> F["Timezone + unit formatter"]
    F --> G["Browser axis / tooltip"]
```

Discrepancies can enter at each step: the producer uses a skewed clock or local timezone without an offset; the collector parses a timestamp string using the wrong default timezone; the backend uses ingestion time instead of event time; the query filters the wrong timestamp column; the Grafana dashboard selects an unexpected timezone; or the panel formats epoch seconds as milliseconds or misapplies a unit.

**Dashboard timezone never fixes timestamps recorded inaccurately at the source.** It only controls how timestamps are interpreted and displayed in Grafana where applicable.

## 3. UTC, Unix Epoch, and Timezones

### 3.1. UTC Is the Standard for Storage and Interchange

UTC (Coordinated Universal Time) is the unified reference clock. Systems typically store or transmit timestamps as:
- ISO 8601 with trailing Z: `2026-12-08T03:15:00Z`.
- ISO 8601 with offset: `2026-12-08T10:15:00+07:00`.
- Unix epoch: count of time units elapsed since `1970-01-01T00:00:00Z`.

The two strings below denote the exact same instant when offsets are interpreted properly:

```text
2026-12-08T03:15:00Z
2026-12-08T10:15:00+07:00
```

They differ in representation, not in instant. Never manually add 7 hours to a timestamp that already carries `Z` or `+07:00`.

### 3.2. Epoch Seconds, Milliseconds, Microseconds, and Nanoseconds

A timestamp can be represented at different scales:

```text
Unix seconds       1,700,000,000
Unix milliseconds  1,700,000,000,000
Unix microseconds  1,700,000,000,000,000
Unix nanoseconds   1,700,000,000,000,000,000
```

These values illustrate scale, not today's timestamp. If a milliseconds field is read as seconds, timestamps jump far into the future. If seconds are read as milliseconds, timestamps collapse back to 1970. When logs appear in 1970 or far in the future, check **epoch scale** before touching timezones.

No single scale applies across every protocol:
- Grafana time ranges and many HTTP APIs use epoch milliseconds or ISO timestamps, depending on the API.
- Prometheus sample timestamps and APIs follow their own conventions; never guess scale solely from a displayed number.
- Loki stores timestamps at high resolution; APIs/clients may represent times in varying formats.
- Tempo trace timestamps typically carry high precision; UI/query layers convert per backend/protocol.

Check datasource documentation and **Query Inspector request/response** whenever confirming exact units.

## 4. Browser and Dashboard Timezones

Grafana can display time according to:
- **Browser time:** timezone of the viewer's browser/OS.
- **UTC:** displayed in UTC.
- **Named timezone:** timezone selected in dashboard/settings if supported by your version, e.g., `Asia/Ho_Chi_Minh` or `Europe/Berlin`.

Menu names vary across versions. Typically you inspect dashboard time settings or dashboard options.

### 4.1. When to Use Browser, UTC, or Named Timezone

| Mode | Best For | Risks |
| --- | --- | --- |
| **Browser** | Personal dashboards or viewers needing local wall-clock time | Two viewers in different timezones see different X-axes |
| **UTC** | Cross-region on-call, incident timelines, logs/traces correlation | Local responders must convert to local operational hours |
| **Named timezone** | Single-region ops teams needing shared business hours | DST and timezone rules must be clearly understood |

A dashboard shared across regions typically selects UTC or a clearly documented fixed timezone. If Browser time is used, the title/description should remind viewers that displayed times depend on the viewer's machine when sharing screenshots.

### 4.2. Timezone Is Not Time Range

The time range `Last 1 hour` represents a relative duration; timezone primarily affects how timestamps are rendered. A bare string `2026-12-08 10:00` without an offset is **ambiguous** unless its timezone is known. Only with `Z` or `+07:00` does it specify an unambiguous instant.

When comparing two dashboards:
1. Use the same absolute time range if possible.
2. Record each dashboard's timezone.
3. Inspect `from`/`to` in Query Inspector.
4. Compare raw timestamps in the datasource.
5. Do not compare solely by reading X-axis labels on screenshots.

## 5. Daylight Saving Time (DST) and Repeated or Skipped Hours

Some regions shift clocks seasonally:
- When DST begins, a local hour window can **fail to exist**.
- When DST ends, a local hour window can **occur twice** with two distinct UTC offsets.

Conceptual example in a DST-observing timezone:

```text
01:30 before offset shift -> 00:30 UTC
01:30 after offset shift  -> 01:30 UTC
```

Two `01:30` labels do not necessarily represent the same instant. If logs store only `01:30` without a timezone/offset or distinguishing metadata, the data cannot be uniquely reconstructed.

Recommendations:
- Store timestamps in UTC or ISO 8601 with explicit offset.
- Store business timezone separately if local-time reporting is needed.
- Never use offset-free local timestamp strings as time keys.
- When aggregating hourly, specify whether buckets follow UTC or local business timezone.
- Test DST transition days when dashboards report by calendar day or hour.

Vietnam does not currently observe DST; however, multi-region systems, viewers in other countries, or datasources hosted in other timezones can still encounter DST issues.

## 6. Checking Dashboard Timezone in Grafana

Workflow:
1. Open the dashboard and record its current timezone.
2. Check whether the time picker uses a relative or absolute range.
3. Switch to UTC in a sandbox or dashboard copy.
4. Compare the same event across tooltips, annotations, and logs.
5. Switch to Browser or named timezone to verify the difference is purely presentation.
6. Open the same dashboard in two browsers with different timezones if Browser mode is active.
7. Check whether the dashboard title/description states the timezone.
8. Reload and confirm the setting persisted if you have edit rights.

If an event instant is `03:15Z`, a UTC+7 browser displays 10:15 while a UTC browser displays 03:15. Both can be completely accurate. Never add or subtract 7 hours in queries just to make two screenshots match.

### 6.1. Annotation and Alert Timestamps

Annotations and alert events can originate from datasources or inside Grafana. When comparing against logs:
- Check the annotation's raw timestamp.
- Check the dashboard timezone.
- Check both alert evaluation time and event time if present.
- Check Alertmanager/application clocks.
- Never assume notification timestamps share the timezone of the browser viewing the dashboard.

## 7. Prometheus: Sample Time, Evaluation Time, and Scrape Interval

Prometheus collects samples on a scrape interval. Samples typically carry a timestamp assigned by Prometheus at scrape time, or a timestamp from the exporter when target timestamps are enabled.

In PromQL:
- Instant queries evaluate the expression at a single timestamp.
- Range queries evaluate repeatedly at timestamps spaced by `step`.
- Range selectors like `[5m]` gather samples over a lookback window.
- `step` is neither scrape interval nor timezone.
- `time()` returns the evaluation timestamp in Unix seconds.

Example checking the query engine's current evaluation time:

```promql
time()
```

Example hypothetical metric storing a Unix timestamp in seconds:

```promql
app_last_success_timestamp_seconds
```

If a panel displays this value as a **duration**, the unit is semantically wrong: it is an absolute epoch timestamp, not how many seconds a job ran. To compute data age:

```promql
time() - app_last_success_timestamp_seconds
```

This second result is **age/duration in seconds**. It can be displayed using seconds or an appropriate duration unit. If an exporter metric actually uses milliseconds, scale appropriately before subtracting.

### 7.1. Scrape Interval and Display Resolution

If the scrape interval is 30 seconds, a dashboard step of 1 second does not conjure 29 real samples between scrapes. PromQL evaluates repeatedly using lookback/staleness semantics, yet underlying observations remain bounded by collection cadence.

If a panel shows gaps:
- Inspect target scrape status and sample timestamps.
- Check scrape interval, scrape timeout, and missed scrapes.
- Check staleness/lookback and query range.
- Check timezones only after verifying sample timestamps are accurate.
- Never fill gaps with zero if the meaning is **no sample**.

### 7.2. Counters, Gauges, and Rates Have Different Units

| Metric | Raw Data | Query / Meaning | Recommended Unit |
| --- | --- | --- | --- |
| `http_requests_total` | Request counter | `rate(...[5m])` | requests/s |
| `process_cpu_seconds_total` | CPU time counter | `rate(...[5m])` | CPU-seconds/s, often interpreted as cores |
| `process_resident_memory_bytes` | Memory gauge | Direct value | bytes |
| `http_request_duration_seconds_sum` | Cumulative latency counter | `rate(sum)/rate(count)` | seconds/request |
| `app_last_success_timestamp_seconds` | Epoch timestamp | `time() - metric` | seconds ago |

A common mistake is assigning unit `requests` to `rate(http_requests_total[5m])`, even though the result is requests/second. Panel titles and units must reflect **the queried quantity**, not merely the raw metric name.

## 8. Loki: Log Line Timestamp vs. Ingestion Time

Logs typically involve at least:
- Timestamp written by the application inside the message/structured field.
- Timestamp assigned to the log entry by the collector/parser.
- Timestamp when the backend receives and stores the entry.
- Timestamp displayed in Logs panel / Explore.

If a pipeline fails to parse the log's timestamp cleanly, the system may fall back to ingestion/received time per configuration. When logs arrive delayed, dashboards may plot events at ingestion time rather than when the event actually occurred.

### 8.1. Example Log Timestamp with Explicit Timezone

```json
{
  "timestamp": "2026-12-08T03:15:00.125Z",
  "level": "error",
  "service": "checkout",
  "message": "payment dependency timeout"
}
```

The ISO string above is UTC. If a log writes `2026-12-08 10:15:00` without an offset, the pipeline must enforce an **explicit convention** stating which timezone that string represents. Never let different collectors assume their host's local timezone.

### 8.2. Diagnosing Shifted Log Times

1. Pick a log entry with a known occurrence time.
2. Read the raw timestamp inside the log body.
3. Check which field the pipeline stage/parser extracts as the timestamp.
4. Check the timezone/format declared in the parser.
5. Compare the timestamp Loki stored/returned against ingestion time.
6. Check the Grafana display timezone.
7. Verify the same log via API/Explore where permitted.

If the raw body holds accurate UTC while Loki's entry timestamp is shifted by 7 hours, the fault likely lies in the parser/collector or timestamp convention. If the backend timestamp is accurate while Grafana's axis differs by 7 hours, inspect display timezone first.

### 8.3. LogQL Ranges and Rates Do Not Fix Data Timezones

```logql
sum by (service_name) (
  rate({environment="prod", service_name="checkout"} |= "timeout" [5m])
)
```

This query computes log lines/second over a 5-minute window. It neither shifts event timezones nor converts log lines into HTTP request rates. If log timestamps were parsed wrong, adjusting the rate window will not fix the root cause.

## 9. Tempo: Trace Start Time, Span Duration, and Clock Skew

A trace contains:
- **Trace start time:** when the trace began.
- **Span start time:** when an operation began.
- **Span duration:** how long the operation lasted.
- **Parent/child relationship:** causal hierarchy in the trace tree.
- **Ingestion time:** when the backend received the span/trace.

If two services have unsynchronized clocks, a child span may appear to start before its parent span or fall outside expected bounds. Inconsistent instrumentation timestamps, exporter buffering, or broken trace context propagation can also cause anomalies.

### 9.1. Timestamp and Duration Are Distinct Quantities

Trace start time is an instant. Span duration is an elapsed interval. Never assign them the same unit/format:
- Start time: datetime/timezone.
- Duration: milliseconds, microseconds, or seconds matching raw values and panel config.
- Trace ID: identifier, not a time number.
- Span count: count, not duration.

If raw duration is 0.025 seconds, displaying 25 ms requires appropriate scaling/formatting. If raw is already 25 milliseconds and you multiply by 1,000, it becomes an erroneous 25,000 ms.

### 9.2. Correlating Metrics, Logs, and Traces

When one incident surfaces across:
- Prometheus metric spike.
- Loki error logs.
- Tempo trace latency.

Compare them over the same **absolute time range**, align display timezones, and compare actual event timestamps. If everything shifts uniformly by 7 hours, suspect timezone parsing/display. If shifts are a few seconds and vary by host, suspect clock skew. If log timestamps match while traces arrive late, distinguish event time from ingestion time.

## 10. Clock Skew: Right Timezone, Wrong Host Clock

Timezone only governs local-time formatting. **Clock skew** means a host's system clock genuinely runs fast or slow relative to reference time.

Sources of skew:
- Host/VM/container node lacking NTP sync.
- VM suspend/resume or unstable clock source.
- Collector and application running on different clocks.
- Instrumentation generating timestamps from an unsuitable wall clock.
- Network/exporter buffering separating ingestion time from event time.

How to check:
1. Compare host clocks against an organization-trusted NTP/chrony source.
2. Inspect `chronyc tracking`, `timedatectl`, or equivalent admin tools **on authorized hosts**.
3. Check clock offset metrics if infrastructure exports them under verified metric names.
4. Compare a single trace-propagated request across multiple services.
5. Compare log event timestamps against collector receive times.
6. Determine whether skew is constant or drifting over time.

Never place host clock-adjustment commands in dashboard runbooks for Viewers. Modifying system clocks is an infrastructure administration task handled by the platform team's workflow.

### 10.1. Distinguishing Symptoms

| Symptom | Most Likely Cause |
| --- | --- |
| All panels shifted by exact integer hours; raw UTC accurate | Display timezone |
| Only one service's logs shifted by 7 hours | Service's producer/parser timezone |
| One host shifted by minutes relative to other hosts | Host clock skew |
| Log event time accurate, ingestion delayed | Buffering/transport/ingest lag |
| Child trace starts seconds before parent | Clock skew or instrumentation/context issue |
| SQL rows wrong only under Today | SQL query timezone/session/boundary |

## 11. Seconds, Milliseconds, Microseconds, and Nanoseconds

This is the most common unit/time error when combining multiple sources.

| Quantity | Raw Example | Meaning |
| --- | ---: | --- |
| 1 second | 1 | One second |
| 1 millisecond | 1 | One millisecond; 1/1,000 second |
| 1 microsecond | 1 | One microsecond; 1/1,000,000 second |
| 1 nanosecond | 1 | One nanosecond; 1/1,000,000,000 second |

The raw numbers in the table look identical while their units differ. You cannot deduce a unit from a bare number alone.

Examples:
- 0.25 seconds = 250 milliseconds.
- 25 milliseconds = 0.025 seconds.
- 25,000 microseconds = 25 milliseconds.
- 120,000,000 nanoseconds = 120 milliseconds.

Conversion formulas:

```text
milliseconds = seconds × 1,000
microseconds = seconds × 1,000,000
nanoseconds  = seconds × 1,000,000,000

seconds = milliseconds / 1,000
seconds = microseconds / 1,000,000
seconds = nanoseconds / 1,000,000,000
```

### 11.1. P95 Latency: Verify from the Underlying Metric

If a histogram metric is `_seconds_bucket`, `histogram_quantile` returns seconds. Example:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

To display milliseconds in a panel, there are two clear approaches:
- Keep raw seconds and pick a seconds unit/formatter so viewers read 0.25 s.
- Multiply by 1,000 in the query and pick milliseconds unit so raw values are 250.

Never multiply by 1,000 in PromQL while also applying a formatter/config that scales by another convention without checking. Verify both **raw value** and **formatted value**.

### 11.2. Duration Counters Are Not Timestamps

`process_cpu_seconds_total` is a cumulative CPU time counter; `rate(...[5m])` has units of CPU-seconds/second, not a wall-clock time. `app_last_success_timestamp_seconds` is a Unix timestamp; `time() - metric` yields age. Both names contain `_seconds` yet carry completely different semantics.

## 12. Percent: 0–1 Differs from 0–100

Suppose error ratio is:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

A raw result of 0.03 equals 3%. Two common conventions exist:
- Fraction: 0.03 represents 3%.
- Percent points: 3 represents 3%.

Grafana provides matching percent units, such as **Percent (0.0–1.0)** and **Percent (0–100)** depending on version. Match the unit to the raw range:
- Raw 0.03 → percent formatter expecting a fraction.
- Raw 3 → percent formatter expecting 0–100 values.

If the query already multiplies by 100:

```promql
100 *
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

then do not apply a fraction formatter that multiplies again. A dashboard displaying 300% often suffers from double ×100 scaling; displaying 0.03% when raw is 0.03 comes from choosing 0–100 for fractional data.

**Never use a percent unit to mask a broken ratio formula.** Numerator and denominator must still share scope and time window and handle No data cleanly.

## 13. Bytes, Bits, Bytes/s, and Bits/s

Easily confused units:
- **Byte (B):** typically 8 bits.
- **bit (b):** data transmission unit.
- **bytes/s:** byte rate per second.
- **bits/s:** bit rate per second.
- **KiB/MiB/GiB:** binary multiples (1 KiB = 1,024 bytes).
- **KB/MB/GB:** decimal multiples (1 kB = 1,000 bytes), depending on formatter/convention.

Examples:
- `process_resident_memory_bytes` is bytes, not bits.
- `rate(network_receive_bytes_total[5m])` is bytes/second.
- To get Mbps from bytes/s: multiply by 8 for bits/s, then divide by 1,000,000 for decimal megabits/s.

```promql
rate(network_receive_bytes_total[5m]) * 8
```

If a panel selects unit `bits/sec`, the raw value must be bits/s. If the query outputs bytes/s and the panel selects `bits/s` without multiplying by 8, displayed throughput is 8× too small. Conversely, multiplying by 8 while leaving unit at `bytes/s` inflates values 8×.

Never confuse MB with MiB when reconciling dashboards against billing or network systems.

## 14. Rate, Count, Ratio, and Average: Units Must Reflect the Final Query

| Query / Metric | Quantity | Appropriate Unit / Label |
| --- | --- | --- |
| `http_requests_total` | Cumulative total requests | requests |
| `rate(http_requests_total[5m])` | Request rate | requests/s |
| `increase(http_requests_total[5m])` | Request increase in window | requests in window |
| `rate(errors_total[5m])` | Error rate | errors/s |
| `errors / requests` | Fraction | percent 0–1 or ratio |
| `100 * errors / requests` | Percent points | percent 0–100 |
| `avg latency seconds` | Mean duration | seconds or ms after conversion |
| `histogram_quantile(...)` on `_seconds_bucket` | Quantile latency | seconds |
| `rate(bytes_total[5m])` | Throughput | bytes/s |

Never copy the unit from the base metric name onto a transformed query. Every operation can alter dimensionality:
- Counter → rate: count becomes count/time.
- Byte counter → rate: bytes/time.
- Duration sum / request count: time/request.
- Error count / total count: ratio.
- Timestamp minus timestamp: duration.

### 14.1. Dimensional Analysis Before Assigning Units

A quick check:
1. Write down each input's unit.
2. Track units through addition, subtraction, multiplication, and division.
3. Verify the denominator is unitless or cancels properly.
4. Confirm whether the query returns per-second, per-request, or total.
5. Choose the field unit from the **final output**.

Example average latency:

```promql
sum(rate(http_request_duration_seconds_sum[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
```

The numerator has seconds/second, and the denominator has requests/second; the result is seconds/request. It is neither seconds/second nor a request rate.

## 15. Field Units, Standard Options, and Overrides in Grafana

In the panel editor, **Standard options** and **Field overrides** control:
- Unit.
- Decimals.
- Min/Max.
- Display name.
- Thresholds.
- Color/field display.

These settings can make one field display differently from another despite identical raw values. When a panel looks wrong:
1. Open Edit panel.
2. Inspect the query and Inspect Data for raw values.
3. Check Unit under Standard options.
4. Check whether Overrides apply specifically to a field or series.
5. Check whether Transformations multiply, divide, rename, or Reduce.
6. Check whether the panel has multiple fields with differing units.
7. Compare against another panel using the same query and raw value.
8. Fix the right layer, then Save.

### 15.1. Unit Formatters Do Not Replace Intentional Conversion

For a raw value of 0.25 seconds:
- To display 0.25 s, use unit `seconds`.
- To make raw/output 250 ms, multiply by 1,000 in the query/transform and use unit `milliseconds`.
- Never merely rename the field to `ms` while keeping raw seconds and claiming data changed.

Some formatters automatically choose SI prefixes/scales for display; that remains **formatting** built on the base unit. Verify raw values to avoid double conversion.

### 15.2. Panels with Multiple Units

Never plot RPS, p95 seconds, and memory bytes on the same Y-axis as though they share one unit. Split panels or use visualizations supporting clearly labeled multiple axes. Dual axes can work in justified cases, though they easily mislead viewers into comparing unrelated slopes; label units on both axes and in titles.

## 16. SQL Datasources: `timestamp with time zone` vs. `timestamp without time zone`

In PostgreSQL, two common column types exist:
- `timestamp with time zone` (`timestamptz`): represents an unambiguous instant; PostgreSQL normalizes and displays it per session/client timezone.
- `timestamp without time zone`: bare date/time fields carrying no offset/timezone. Meaning relies on application convention.

If an application writes UTC into `timestamp without time zone`, operations must document that convention clearly. A query or connection interpreting that column in local session timezone will shift filter boundaries.

### 16.1. Recommendations

- Prefer instant-aware types (such as `timestamptz`) where schema design permits.
- If legacy schemas use naive timestamps, verify the timezone convention and normalize during ingestion or querying.
- Check PostgreSQL session timezone and datasource configuration.
- Use Grafana macros such as `$__timeFilter(event_time)` and `$__timeGroupAlias(event_time, '5m')` per your datasource/plugin.
- Inspect the rendered SQL in Query Inspector; never assume macros expand in your preferred timezone.
- When using `AT TIME ZONE`, understand PostgreSQL's input/output types to avoid double conversion.

Example query on a `timestamptz` column:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  service,
  COUNT(*) AS requests
FROM http_request_events
WHERE $__timeFilter(event_time)
GROUP BY 1, service
ORDER BY 1, service;
```

Example checking session timezone (PostgreSQL):

```sql
SHOW TIME ZONE;
```

Do not blindly apply `AT TIME ZONE 'UTC'` identically to `timestamptz` and `timestamp without time zone`; their semantics differ. Test with a known instant, verify types and output before editing production queries.

### 16.2. Midnight Boundary Bugs

A dashboard set to "Today" in Browser timezone while SQL filters on UTC day boundaries will return different row counts. For instance, a GMT+7 local day begins at 17:00 UTC on the previous calendar day. If business reporting follows local days, explicitly define the **business timezone** and build exact boundaries rather than relying on a "Today" label without checking `from`/`to`.

## 17. Date Picker, Absolute Range, and Query Macros

When two panels disagree:
- Check the dashboard time picker.
- Check panel time overrides / relative time.
- Check time shift.
- Check queries using `$__timeFilter`, `$__range`, `$__from`, `$__to`, or datasource-specific macros.
- Open Query Inspector to read `from`, `to`, `interval`, `intervalMs`/step, and the interpolated query.
- Check whether the panel uses caching, time shifts, or query offsets.
- Compare over an identical absolute range rather than two relative ranges opened at different times.

For instance, one panel uses Last 15m while another overrides Last 1h; both sit on the same dashboard yet cover different windows. Totals cannot match.

### 17.1. Both SQL and Browser Timezones Can Participate

An event might:
1. Be stored as a UTC instant in PostgreSQL.
2. Be filtered by Grafana's epoch `from/to` bounds.
3. Have timestamps formatted by the database session's timezone.
4. Be received by Grafana and formatted per dashboard/browser timezone.

If both database and Grafana convert manually, offsets can be added or subtracted twice. Clarify whether each layer returns an **instant or local wall-clock text**.

## 18. Checking Units in Prometheus, Loki, and Tempo

### 18.1. Prometheus

- Read HELP/TYPE metadata and metric naming conventions where available.
- Inspect raw samples in Explore.
- Check whether queries use `rate`, `increase`, `histogram_quantile`, or scaling arithmetic.
- Inspect field units/overrides and raw data.
- Verify scrape interval and histogram schema.

### 18.2. Loki

- Log entry timestamps follow pipeline/backend event timestamps; log bodies may contain other timestamps.
- `rate(log selector [5m])` represents log entries per second.
- `count_over_time` represents log entry count within the range.
- Never label those values as HTTP requests/s or error rates automatically.
- If parsing a JSON `duration` field, verify that field's unit before calculating or formatting.

### 18.3. Tempo

- Trace/span start timestamps are instants.
- Span duration is an elapsed time interval.
- Sampling can leave fewer traces than request counters.
- TraceQL duration filters need matching units/semantics.
- Data links must pass accurate trace IDs and time context where needed.

A well-designed dashboard can show the same incident via:
- Prometheus: 5xx requests/s.
- Loki: error log lines/s.
- Tempo: a trace with 250 ms duration.

These three numbers need not equal each other because they measure **three distinct event types**. Correlate via service, time, and trace ID—never force them into the same unit.

## 19. Integrated Diagnostic Workflow

```mermaid
flowchart TD
    A["Metrics displayed incorrectly"] --> B{"Time axis shifted?"}
    B -->|Yes| C["Compare raw timestamp, epoch scale, event/ingest time"]
    C --> D["Check browser/dashboard timezone and DST"]
    D --> E["Check producer/collector clocks"]
    B -->|No| F{"Wrong magnitude or unit?"}
    F -->|Yes| G["Read raw value and metric unit"]
    G --> H["Trace query/transform arithmetic"]
    H --> I["Check field unit/override/format"]
    F -->|No| J["Check time range, step, filters, and data shape"]
    E --> K["Compare the same event in source and Grafana"]
    I --> K
    J --> K
```

Recommended order:
1. Pick an event/sample with a known value and timestamp.
2. Identify the source and schema.
3. Read raw value + raw timestamp.
4. Check query expression, time range, and operation units.
5. Check transformations and field overrides.
6. Check display timezone.
7. Check clock sync/parsers if discrepancy remains.
8. Fix at the right layer and retest with the same sample.

## 20. Checking Transformations and Field Overrides in Order

A panel can display inaccurately even when the datasource returns valid data. For example, the query returns 0.25 seconds, a transformation multiplies by 1,000, yet a field override applies unit `seconds` and Display name `p95 ms`. The output ends up wrong in both number and label.

Diagnostic workflow:
1. Open panel menu and select Inspect → Data.
2. Identify which frame/field holds the raw query result.
3. Open Query Inspector to inspect the interpolated query and response.
4. Disable transformations one by one in a dashboard copy to pinpoint the culprit.
5. Inspect Standard options and Field overrides per field.
6. Check whether Reduce/Join/Calculate field alters scale or grain.
7. Compare raw value, transformed value, and formatted value.
8. Edit only one layer at a time and save before/after evidence.

### 20.1. Never Use Display Name to Fix Units

Renaming a field from `latency_seconds` to `latency_ms` does not turn seconds into milliseconds. Similarly, renaming `requests` to `requests/s` does not compute a rate. Field names, descriptions, and units must match the actual calculation.

### 20.2. Thresholds Also Require Matching Scale

If raw error ratio is 0.03 (3%) while a threshold is set to 5 on a 0–100 scale, the visual warning may never trigger. If raw is already multiplied by 100, a threshold of 0.05 means 0.05%, not 5%.

Set thresholds on the same scale as the raw/output field. Document the scale in the panel description or alert rule description whenever ambiguity is possible.

## 21. Comparing a Single Event Across Metrics, Logs, and Traces

When testing correlation:
1. Pick an event with an unambiguous timestamp.
2. Record both UTC instant and local display time.
3. Identify service, environment, and trace ID if available.
4. Inspect metrics over the same time range.
5. Open Loki logs with a matching selector.
6. Open the Tempo trace by trace ID.
7. Compare event time, ingestion time, and span duration.

Hypothetical request example:
- Request begins at 03:15:00.000 UTC.
- Prometheus records the counter at the next scrape at 03:15:00.800 UTC.
- Application log records event time 03:15:00.100 UTC, while Loki ingests it at 03:15:02 UTC.
- Trace span duration is 250 ms.

These timestamps do not need to match identically: Prometheus scrapes on a cadence, logs incur transport delay, and traces record span timing. Compare matching time types and expected tolerances rather than forcing every panel onto an identical timestamp.

### 21.1. Data Links and Time Context

A data link from metrics to Loki/Tempo should pass:
- Selected service/environment.
- A time range tightly framing the event.
- Trace ID if the metric/log holds a valid link.
- Target dashboard UID matching the environment.

If a link passes local wall-clock text while the target expects UTC, timestamps will shift. Prefer explicit-instant time parameters (epoch or ISO with offset) matching the target dashboard's supported syntax. Test actual generated URLs before promoting to production.

## 22. Testing Workflow with Known Timestamps and Units

A solid test requires **test vectors**: sample data with pre-known timestamps, values, and units. Never conclude accuracy merely by eyeballing charts.

### 22.1. Time Test Vector

Use a sandbox event with an explicit ISO timestamp:

```text
Event ID:       diag-001
Event time:     2026-12-08T03:15:00Z
Local GMT+7:    2026-12-08T10:15:00+07:00
Ingestion time: 2026-12-08T03:15:02Z
Expected delay: 2 seconds
```

Under UTC dashboard mode, the event must appear at 03:15. Under GMT+7 Browser time, it must appear at 10:15. A 2-second ingestion delay should not lose event time when the pipeline parses and stores timestamps accurately.

### 22.2. Unit Test Vectors

```text
latency raw:         0.25 seconds
expected display:    250 ms

error ratio raw:     0.03
expected display:    3%

memory raw:          8,589,934,592 bytes
expected display:    8 GiB (binary unit) or equivalent per formatter

network raw:         1,000,000 bytes/second
expected throughput: 8,000,000 bits/second = 8 Mbit/s
```

Expected values must match the chosen unit formatter. For instance, memory can display in binary or decimal units; panels must document the convention when reconciling against billing or capacity.

### 22.3. Testing with Synthetic Metrics

In a Prometheus sandbox, you can emit test metrics via a managed exporter or test fixture. Never inject fake samples into production. Example illustrative query once a fixture metric exists:

```promql
diagnostics_latency_seconds
```

Read raw samples in Explore, then configure panel units in seconds and milliseconds using two controlled approaches. Verify that only one conversion occurs along each path.

## 23. Case Study: Checkout p95 and Logs Shifted by 7 Hours

### 23.1. Symptoms

A Checkout dashboard shows:
- P95 latency spiking at 02:00.
- Loki Logs showing payment timeout errors at 09:00.
- Tempo trace showing span duration around 250 ms.
- P95 panel displaying 0.25 ms, whereas trace shows 250 ms.

The on-call responder suspects an observability pipeline failure and considers shifting the entire dashboard timezone.

### 23.2. Layer-by-Layer Inspection

| Check | Assumed Finding | Conclusion |
| --- | --- | --- |
| Dashboard timezone | UTC | Does not explain +7h logs by itself |
| Browser timezone | Asia/Ho_Chi_Minh | 02:00 UTC equals 09:00 local |
| Raw Prometheus query | 0.25 seconds | Query returns seconds |
| P95 field unit | milliseconds without ×1,000 in query | Formatter renders wrong 0.25 ms |
| Raw Loki timestamp | `2026-12-08T02:00:10Z` | Backend timestamp is valid UTC |
| Log body timestamp | Has trailing `Z` | Not an ambiguous local string |
| Tempo span duration | 250 ms | Matches 0.25 seconds |
| Clock offset | Within operational bounds | No evidence of clock skew |

### 23.3. Fixing Two Separate Issues Cleanly

**Time issue:** dashboard in UTC shows 02:00; browser in GMT+7 shows 09:00. These represent the exact same instant—do not add or subtract 7 hours in PromQL or LogQL.

**Latency issue:** raw Prometheus p95 is 0.25 seconds. Either choose unit `seconds` to display 0.25 s, or multiply by 1,000 in the query and choose `milliseconds` to display 250 ms. Do not do both.

### 23.4. Post-Fix Verification

- Use the exact same absolute time range.
- Open Inspect Data and verify raw p95.
- Compare tooltips/axes under UTC and Browser timezone.
- Open Loki logs at the same instant.
- Open the Tempo trace and verify span duration.
- Confirm panel titles/descriptions state timezone and unit.
- Reload the dashboard as a Viewer.

**Lesson:** a dashboard can exhibit a completely valid timezone difference alongside a genuine unit bug at the same time. Never try to fix both with a single timezone tweak.

## 24. Lab: Diagnosing Time and Units in a Sandbox

Execute in a Grafana sandbox or a dashboard copy where you have edit rights. Never alter system timestamps or production pipelines solely for testing.

### Step 1 — Pick a Panel with Timestamps

Select a Time series or Logs panel containing a known test event. Record time range, dashboard timezone, browser timezone, and raw timestamp if available.

### Step 2 — Compare UTC and Browser Time

Switch the dashboard copy to UTC. Record displayed timestamp. Switch to GMT+7 Browser time or another test timezone. Confirm the difference reflects presentation of the same instant.

### Step 3 — Inspect Query Inspector

Record parameters:
- `from`/`to`.
- `interval`/`step`.
- Interpolated query.
- Timestamps/values in response.
- Errors or warnings.

Do not share requests containing credentials or internal identifiers outside approved channels.

### Step 4 — Verify Prometheus Timestamp Semantics

Run `time()` in Explore. Compare an epoch-seconds timestamp metric against `time() - metric` to distinguish absolute timestamps from age/duration. If a real metric uses milliseconds, document the scaling before subtraction.

### Step 5 — Verify Latency Units

Use a seconds histogram metric in the sandbox. Compare:
- Raw p95 = seconds.
- Panel unit `seconds`.
- Query × 1,000 and panel unit `milliseconds`.

Both panels must yield equivalent values, e.g., 0.25 s and 250 ms. Only one conversion may occur per path.

### Step 6 — Verify Percent Scale

Build a raw error ratio of 0.03. Compare unit `Percent (0.0–1.0)` against output multiplied by 100 with unit `Percent (0–100)`. Confirm both represent 3%, not 0.03% or 300%.

### Step 7 — Verify Bytes and Throughput

Use a memory/network fixture with known raw units. Compare bytes against bits/s. Document the ×8 conversion and distinguish MB/GB from MiB/GiB.

### Step 8 — Verify SQL Timestamps

If a PostgreSQL sandbox is available, run `SHOW TIME ZONE`, check the `event_time` column type, and test a row with a known instant. Compare against the Grafana time picker under UTC and local timezone. Never alter production schemas.

### Step 9 — Verify Loki Timestamp Parsing

Pick a test JSON log containing an ISO timestamp with trailing `Z`. Compare raw body timestamp, Loki entry timestamp, and browser display time. If they diverge, inspect parser stages and ingestion delay.

### Step 10 — Verify Tempo Traces

Open the test event's trace ID. Record trace start time, span start time, and duration. Compare duration against panel units and log event times. Check sampling/retention if the trace cannot be found.

### Step 11 — Verify Transformations and Overrides

Open Inspect Data and compare raw/transformed/formatted values. Disable transformations one by one in the copy to pinpoint any step distorting scale. Verify thresholds match the raw value scale.

### Step 12 — Write the Report

Include:
- Dashboard UID and panel.
- Browser/dashboard timezone.
- Raw event timestamp, ingestion timestamp, and expected display time.
- Raw value/unit, query expression, and formatted value/unit.
- Query Inspector evidence.
- Layer-by-layer root cause.
- Tested changes and outcomes.
- Regression checks across Viewer, Logs, and Traces.

## 25. Common Error Diagnosis Table

| Symptom | Likely Cause | Diagnostic Direction |
| --- | --- | --- |
| Logs appear in year 1970 | Epoch milliseconds treated as seconds or vice versa | Inspect timestamp scale |
| Events shifted by exact 7 hours | Browser/dashboard timezone or local-time parser | Compare raw UTC vs display timezone |
| Only one service shifted | Service's producer/parser | Check log format and collector |
| Child trace starts before parent | Clock skew or instrumentation | Compare host clocks and span timestamps |
| SQL Today missing data | Browser local day differs from UTC day boundary | Check `from`/`to` and session timezone |
| p95 0.25 displays as 0.25 ms | Raw seconds with milliseconds unit | Choose seconds or multiply by 1,000 |
| p95 becomes 250,000 ms | ×1,000 conversion applied twice | Check query and transformations |
| Error ratio 0.03% instead of 3% | Selected percent 0–100 for raw fraction | Choose fraction unit |
| Error ratio 300% | Raw multiplied by 100 and formatter multiplies again | Check raw value and unit |
| Memory 8× too small | Bytes treated as bits or vice versa | Check B/b units and conversion |
| Network throughput off by 8× | Missing or extra ×8 multiplication | Check bytes/s vs bits/s |
| Metric timestamp shown as duration | Plotting epoch timestamp directly | Subtract from `time()` for age |
| Rate shown as requests instead of requests/s | Unit copied from base counter | Check rate query |
| Two panels show shifted times | Different timezones or time overrides | Compare dashboard timezone and absolute range |
| Tooltip accurate, X-axis unexpected | Browser time or named timezone | Check dashboard timezone |
| Log body time accurate, Logs panel wrong | Parser selects different field/timezone | Check timestamp pipeline stage |
| Log arrives late, event time accurate | Ingestion delay | Compare event time vs received time |
| No data after changing timezone | Query range/boundary or SQL timezone conversion | Inspect `from`/`to` and query |
| Percent threshold never triggers | Threshold scale differs from raw field scale | Align threshold to raw scale |
| Unit accurate, number still wrong | Query semantics or transformation bug | Read raw value and query |
| Datasource returns valid data, panel wrong | Field override/transform/display config | Inspect Data and overrides |
| Screenshots differ across users | Different Browser timezones | Standardize on UTC or fixed named timezone |

## 26. Pre-Release Dashboard Checklist

- [ ] Distinguished event time, ingestion time, evaluation time, and display time.
- [ ] Timestamps stored/transmitted with explicit UTC or offset.
- [ ] Verified whether epoch fields use seconds, milliseconds, microseconds, or nanoseconds.
- [ ] Dashboard timezone (Browser/UTC/named) defined and documented where needed.
- [ ] Time ranges and panel overrides verified using an absolute range.
- [ ] Considered DST if dashboards report in DST-observing timezones.
- [ ] Host/collector clock synchronization checked when clock skew is suspected.
- [ ] Log parsers extract the right timestamp field and timezone.
- [ ] SQL timestamp column types and session timezones verified.
- [ ] Distinguished absolute timestamps from duration/age.
- [ ] Counters, rates, increases, ratios, and quantiles carry semantically accurate units.
- [ ] P95 seconds are not formatted as ms without conversion.
- [ ] Percent fractions (0–1) and percent points (0–100) are not confused.
- [ ] Bytes/bits and bytes/s/bits/s are clearly distinguished.
- [ ] MB/GB and MiB/GiB conventions documented accurately.
- [ ] Field units, Standard options, and overrides verified.
- [ ] Transformations do not erroneously scale or alter fields.
- [ ] Thresholds match raw value scale.
- [ ] Prometheus, Loki, and Tempo compared over identical absolute time ranges.
- [ ] Logs/metrics/traces not forced into identical event counts.
- [ ] Data links preserve accurate instant/time context and service/trace IDs.
- [ ] Query Inspector / Inspect Data used to verify raw values and timestamps.
- [ ] Tested with known synthetic events and values.
- [ ] Tested as Viewer and after dashboard reload.
- [ ] Descriptions clearly state timezone, units, and data sources for on-call responders.

## 27. Self-Assessment Questions and Guidance Answers

**Question 1 — Timezone:** An event has timestamp `03:15Z`. Why does a GMT+7 browser show `10:15` without it being a data error?

**Question 2 — Event vs. Ingestion:** Loki receives a log at 10:17 while the log body states event time 10:15. What do those two timestamps mean?

**Question 3 — Epoch:** Why does treating epoch milliseconds as seconds push timestamps far into the future?

**Question 4 — DST:** Why can a local time like `01:30` occur twice on the day DST ends?

**Question 5 — Prometheus:** Is `app_last_success_timestamp_seconds` a timestamp or a duration? How do you compute data age?

**Question 6 — Latency:** A `_seconds_bucket` histogram gives raw p95 = 0.25. What must you do to display 250 ms?

**Question 7 — Percent:** What does raw ratio 0.03 mean? When do you use percent 0–1 vs. percent 0–100?

**Question 8 — Bytes/Bits:** How many bits/s equal 1,000,000 bytes/s in decimal units?

**Question 9 — SQL:** Why can `timestamp without time zone` cause discrepancies when session timezones change?

**Question 10 — Traces:** How do trace span duration and trace start time differ?

**Question 11 — Field Overrides:** Does renaming Display name from `latency_seconds` to `latency_ms` convert the numbers?

**Question 12 — Diagnostics:** Dashboard metrics and logs differ by 7 hours, yet both raw timestamps are UTC. Which layer should you inspect first?

### 27.1. Reference Answers

1. `03:15 UTC` and `10:15 GMT+7` represent the exact same instant; the dashboard/browser is simply formatting in a different timezone.
2. Event time is when the event occurred; ingestion time is when the backend received it. A 2-minute gap can result from buffering/transport.
3. Milliseconds values are 1,000× larger than seconds; misreading the scale projects the epoch far past the actual timeframe.
4. When clocks fall back one hour, that local hour repeats under two distinct UTC offsets.
5. It is a Unix timestamp in seconds. Data age is `time() - timestamp`, yielding a duration in seconds.
6. Either keep raw seconds and use unit `seconds` to show 0.25 s, or multiply by 1,000 and use unit `milliseconds` to show 250 ms.
7. 0.03 is a fraction equal to 3%. Use a fraction formatter for 0–1 raw values; use percent 0–100 when the query multiplies by 100.
8. Multiply by 8: 8,000,000 bits/s = 8 Mbit/s.
9. Naive timestamps carry no timezone; databases/sessions may interpret them under varying local timezones. An explicit convention or offset-aware instant is required.
10. Start time is an instant; duration is the elapsed interval between start and end.
11. No. Display name only changes the label; conversion requires arithmetic and matching units.
12. Check dashboard/browser timezone and display formatters first. If raw backend timestamps are accurate UTC, never add/subtract 7 hours in queries.

## 28. Summary: Fix the Right Layer and Keep One Unified Timeline

When Grafana metrics display inaccurately, trace data from source to panel:
- **Time:** distinguish event, ingestion, evaluation, and display time; store instants in UTC/offset; check timezones and DST.
- **Clocks:** check NTP/clock skew when host timestamps genuinely diverge.
- **Metrics:** understand scrape time, query step, counters/gauges, and timestamp metrics.
- **Logs:** verify timestamp parsers and separate event time from ingestion time.
- **Traces:** separate span start time from duration and check clock skew across services.
- **Units:** track dimensions through queries; separate seconds/ms, fraction/percent, bytes/bits, and count/rate.
- **Grafana panels:** inspect raw values, field units, overrides, transformations, and thresholds.
- **Testing:** use known events/values, identical absolute ranges, Query Inspector, and positive evidence.

**Remember:** **timezone governs how an instant is displayed; unit governs how a value is interpreted; query governs what quantity is computed.** Only edit the right layer after inspecting raw timestamps, raw values, and transformations. A trustworthy dashboard enables two engineers in different timezones to understand the exact same event and read the exact same unit without guessing.
