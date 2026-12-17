# Role of the time field and data ordering

## 1. Why is time part of the Grafana data model?

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners can use Explore, panels, variables, transformations, and signal linking to find incident root causes. Yet a chart with the right metric and a log with the right message can still lead to wrong conclusions when **timestamps are wrong**, **time units are misunderstood**, or **data rows are not sorted in the right order**.

Imagine a dashboard showing error rate rising at 10:01, Loki listing an error log at 10:00:58, and a trace opened from that log starting at 10:00:57. This sequence can be completely reasonable: the system logged the error before Prometheus scraped and before the chart computed a point over an interval. Conversely, if one server has a 7-minute clock drift, the same incident can look like unrelated events.

The **time field** answers “which instant does this value or event belong to?”. **Data ordering** answers “what rule organizes the records/points?”. These are related but distinct concepts:

- A dataset can have accurate timestamps while returned rows are out of order.
- A list sorted ascending is still wrong if timestamps were assigned the wrong unit or timezone.
- A table might be sorted by largest value, whereas a time chart needs ordering along the X-axis.
- Signals can have valid timestamps carrying **different temporal meanings**, e.g., span start time differs from when Prometheus scrapes a counter.

After this lesson, learners can:

1. Recognize the role, data type, precision, and timezone of the time field.
2. Distinguish event time, collection/scrape time, ingestion time, and query/evaluation time in observability.
3. Explain the required ordering for time series, logs, traces, and tabular data.
4. Use Grafana queries and transformations to verify and adjust sorting appropriately.
5. Build an incident investigation timeline without inferring false causal relationships across metrics, logs, and traces.

## 2. Four common notions of “time”

A real data pipeline can involve multiple timestamps. Depending on the source, field names and precision differ, but at least the four meanings below must be distinguished.

| Concept | Meaning | Example | Questions to verify |
| --- | --- | --- | --- |
| **Event time** | When the event actually occurred according to the emitter | App logs error at `10:00:04.120Z` | Is the app's clock accurate? Is the timestamp in log content or metadata? |
| **Collection/scrape time** | When an agent/Prometheus collects a measurement | Prometheus scrapes at `10:00:15Z` | Does the sample represent an instantaneous value or cumulative total at scrape time? |
| **Ingestion time** | When the backend receives/writes the data | Loki receives log at `10:00:08Z` | Are there queues, retries, or late-arriving data? |
| **Query/evaluation time** | Point at which a query computes output or range being viewed | PromQL at `10:01:00Z` with `[5m]` window | Is the table/chart viewing evaluated results or raw samples? |

The same event can follow this sequence:

~~~text
10:00:04.120Z  Application triggers error (event time)
10:00:04.130Z  Application writes log, creates trace/span
10:00:08.000Z  Loki receives log via agent/collector (ingestion time)
10:00:15.000Z  Prometheus scrapes error counter (scrape time)
10:01:00.000Z  User runs query in Explore (query time)
~~~

**Do not infer** that the error “happened at 10:00:15” solely because the counter first incremented at the 10:00:15 scrape. A counter metric generally does not record the exact timestamp of each request; it reflects the cumulative total observed at scrape time. Logs and traces can provide finer-grained timestamps, though still dependent on emitter clocks, transport, and instrumentation.

### 2.1. Event time differs from ingestion time

Suppose an offline application generates a log at **10:00**, but the agent only ships it to Loki at **10:08**. If the log is assigned a timestamp from the event, it sits at **10:00** on the timeline even though stored later. If the agent ignores the record's timestamp and uses file-read time, it may land at **10:08**, distorting investigation order.

In logging systems, know where the pipeline extracts timestamps: a JSON `timestamp` field, container metadata, log parser format, or collector clock. Loki has rules for accepting out-of-order logs; **not all old logs are accepted unconditionally**. Limits depend on version and storage/ingester configuration.

### 2.2. Trace time spans an interval

A span usually has a **start time** and **end time**; duration is derived from the interval length (requiring compatible clocks). A trace contains nested or parallel spans, so it cannot be fully represented simply by sorting each span by one “time” number without preserving parent–child relationships and intervals.

~~~text
UTC         10:00:00       10:00:01       10:00:02       10:00:03
            |--------------|--------------|--------------|
HTTP server    [------------------------------]
DB query                  [--------]
Cache lookup                     [----]
~~~

The example above only illustrates time overlap; bracket sizes are not a quantitative chart. A span starting earlier did not necessarily “cause” a span appearing later; **parent–child relationships, span attributes, and request context** explain business execution order.

## 3. Data type, precision, timezone, and missing values

### 3.1. The Time field must be recognized as time

A value shaped like a date/time is not automatically recognized by Grafana as type **Time**. Example table from CSV/SQL/API:

| Source value | Source type | Risk |
| --- | --- | --- |
| `2026-12-08T03:00:00Z` | ISO 8601 string | May remain string if connector does not parse; `Z` denotes UTC. |
| `2026-12-08 10:00:00` | String without offset | Ambiguous whether UTC or Vietnam time without convention. |
| `1700000000` | Unix epoch **seconds** | May be misread as milliseconds if given wrong type/unit. |
| `1700000000000` | Unix epoch **milliseconds** | Off by 1,000x if decoded as seconds. |
| `1700000000000000000` | Unix epoch **nanoseconds** | May need conversion; regular JS numbers cannot preserve full nanosecond precision. |
| `null` or empty string | Missing data | Cannot place point on timeline at a definite instant. |

For the epoch examples in the table: **1700000000 seconds = 2023-11-14T22:13:20Z**; longer numbers express the exact same instant in smaller units. Conversion rules:

~~~text
epoch_milliseconds = epoch_seconds * 1000
epoch_nanoseconds  = epoch_seconds * 1_000_000_000

time_ms = time_ns / 1_000_000
~~~

Use sufficiently wide integer types when retaining nanoseconds to avoid precision loss. In real systems, always check the **data contract** of the plugin/source before converting units: some APIs already use milliseconds, while others expect seconds or RFC3339.

If returned data is string, the **Convert field type** transformation can help convert to Time when formats match. Still, display-type conversion cannot restore the true instant if the source value already had the wrong unit, wrong timezone, or truncated precision.

### 3.2. Store UTC, display by timezone

The same absolute instant:

~~~text
UTC:                 2026-12-08T03:00:00Z
Asia/Ho_Chi_Minh:    2026-12-08T10:00:00+07:00
~~~

Both notations denote **the exact same instant**, differing only in representation. Grafana lets you choose timezone per dashboard or via user/organization/browser settings depending on version. Changing display timezone **does not** shift source data to another instant.

Common mistakes:

- Sending local time `10:00` as if it were UTC `10:00Z` → 7 hours off for Vietnam.
- Mixing timestamps with offsets and naive timestamps while treating all as UTC.
- Comparing screenshots from two users in different timezones without normalizing.
- Filtering `now-1h` correctly yet data timestamps fall outside the current hour due to emitter clock skew.
- Concluding two records with identical timestamps were strictly simultaneous even when one source only has one-second resolution.

During investigations, record absolute instants with **offset or `Z`**, and note the dashboard timezone. To compare data across sources, align them onto a shared timeline first.

### 3.3. Clock skew, resolution, and duplicate timestamps

If two services A and B have ± a few seconds of clock skew, a log from B may look like it happened before A's request. Clock synchronization via sound operational mechanisms is important, though network delay and buffering must still be accounted for.

Two events sharing the same timestamp are not necessarily duplicate records. For stable ordering in an event table, add `event_id`, `sequence`, or an identifier field as a **tie-breaker**. For metrics, two samples at the exact same timestamp for the same series may conflict or be handled per storage rules; do not arbitrarily merge or keep one at random without checking the data source.

## 4. Row ordering: arriving first does not mean occurring first

Consider four records delivered by an application in **arrival** order:

| Arrival order | `event_time` (UTC) | `event_id` | Message |
| ---: | --- | --- | --- |
| 1 | 10:00:12 | E-104 | HTTP 500 returned |
| 2 | 10:00:03 | E-101 | Request started |
| 3 | 10:00:07 | E-103 | DB timeout |
| 4 | 10:00:05 | E-102 | DB query started |

When building an **event** timeline, sort ascending by `event_time`:

~~~text
10:00:03  E-101  Request started
10:00:05  E-102  DB query started
10:00:07  E-103  DB timeout
10:00:12  E-104  HTTP 500 returned
~~~

Showing arrival order 1, 2, 3, 4 could mislead learners into thinking HTTP 500 happened **before** the request started.

**Ascending time order** is generally required for time series. **Descending order** is often helpful for reading newest logs first. **Ordering by severity**, value, or duration works for ranking tables, yet is no longer chronological order. No single sort order fits every context.

| Goal | Preferred sort field | Common sort direction |
| --- | --- | --- |
| Plot a series over time | Time | Ascending from oldest to newest |
| View newest logs to spot an incident | Log timestamp | Descending from newest to oldest |
| Build a cause–effect timeline | Normalized event time, plus ID tie-breaker | Ascending |
| “Slowest requests” table | Duration | Descending |
| Span list inside a trace | Start time combined with parent–child hierarchy | Per trace viewer timeline |
| Top services with most errors | Error count/rate | Descending by value, not by Time |

Note: **changing display order does not fix timestamps**, does not create missing data, and does not alter the order in which events actually occurred.

## 5. How does Grafana represent time-based data?

### 5.1. Data frames and the Time field

Grafana uses the **data frame** model to pass data from queries to panels and transformations. Each frame has fields, e.g., `Time`, `Value`, and metadata/labels. For time series, the time field must have a recognized type; the value field is typically numeric.

Example:

| Time (UTC) | Value | Labels |
| --- | ---: | --- |
| 10:00:00 | 120 | `service=api` |
| 10:00:15 | 124 | `service=api` |
| 10:00:30 | 130 | `service=api` |

If a plugin returns a `created_at` column strictly as string, a Time series panel may fail to find the X-axis or report a missing time field. For SQL datasources such as PostgreSQL, **Time series** format expects a column named `time` with an appropriate timestamp or epoch-seconds type, and results should use **ORDER BY time ASC** to render properly.

### 5.2. Wide and long time series

The same data from two services can take two shapes:

**Long format:**

| Time | service | latency_ms |
| --- | --- | ---: |
| 10:00:00 | api | 100 |
| 10:00:00 | worker | 80 |
| 10:00:15 | api | 110 |
| 10:00:15 | worker | 90 |

**Wide format:**

| Time | api | worker |
| --- | ---: | ---: |
| 10:00:00 | 100 | 80 |
| 10:00:15 | 110 | 90 |

Wide format has **one shared Time field** and multiple value fields. Long format typically uses a label field to split series. Grafana's **Prepare time series** transformation can convert shapes where supported.

Points to remember:

- When joining series by time, timestamps must be compatible; a point at `10:00:01` and a point at `10:00:00` **do not naturally fall into the same bucket**.
- Pivoting to wide may require handling duplicate records sharing the same time/series key first.
- Missing intervals may show `null`, gaps, or filled/interpolated values depending on query, transformations, and panel settings.
- Connecting points visually does not prove the service had intermediate values at every instant between two samples.

### 5.3. Query first, transformations next, panel display last

~~~mermaid
flowchart LR
    A[Backend / Data source] --> B[Query filters time, selects fields]
    B --> C[Data frame Time + Values + Labels]
    C --> D[Transformations: sort / convert / join / group]
    D --> E[Panel: Time series / Table / Logs]
    E --> F[Viewer analyzes]
~~~

This sequence helps target fixes at the right layer:

- **Wrong timestamp from source:** fix parser, clock, pipeline, or SQL conversion.
- **Query result lacks Time field:** fix query or format configuration.
- **Returned rows out of order:** prefer fixing ordering in the query; **Sort by** transformation can be used on suitable frames.
- **Illogical column order:** use **Organize fields by name**; this orders **columns**, not **rows by time**.
- **Data is right but panel is hard to read:** check time range, timezone, field types, panel type, and display options.

Grafana also has interactive sorting in Table visualization. Clicking the Time column header to toggle sort direction is a table presentation action; it does not mean the backend changed ingestion order.

## 6. Metrics from Prometheus: sampling timestamps and calculation windows

### 6.1. Every metric point carries a timestamp

Prometheus stores samples in time series identified by **metric name + labels**. Example request counter:

| Timestamp UTC | `http_requests_total{job="api"}` |
| --- | ---: |
| 10:00:00 | 120 |
| 10:00:15 | 124 |
| 10:00:30 | 130 |

In this example, the counter increased by **4** between the first two scrapes, yet we do not know **exactly** when those four requests happened inside that interval. The line connecting points visualizes samples, not a transaction log.

Queries to observe:

~~~promql
# Value at each query evaluation timestamp
http_requests_total{job="api"}

# Average per-second rate over a 5-minute window
rate(http_requests_total{job="api"}[5m])

# Estimated counter increase over a 5-minute window
increase(http_requests_total{job="api"}[5m])

# Timestamp of the selected sample (epoch seconds)
timestamp(http_requests_total{job="api"})
~~~

The `#` annotations here are comments in illustrative PromQL; depending on input UI, run each expression individually for clarity.

An **Instant query** evaluates an expression at a single timestamp. A **Range query** evaluates an expression repeatedly across a sequence of timestamps using a defined **step**. The `[5m]` range in `rate()` is the sample window used **at each evaluation**, distinct from the dashboard time range selected by the user.

### 6.2. Why can results differ from “manual counting”?

- `rate()` and `increase()` use samples in the window and can extrapolate, so estimated outputs are not necessarily integers.
- Counters can reset on process restart; `rate()` is designed to handle resets properly, whereas subtracting two raw counter values can produce negative, misleading results.
- Missed scrapes lengthen intervals between samples. A dashboard line cannot confirm every request was observed at millisecond precision.
- Changing dashboard time range or `step` affects returned point resolution and visibility of brief spikes.
- Series without samples in the view window may disappear or be empty due to staleness, different labels, stopped targets, or data source/query errors.

When investigating a spike, start from **time range**, **scrape interval**, **query step**, and metric type (counter/gauge/histogram) before inferring matching events in logs/traces.

### 6.3. Ordering in metrics

For a specific time series, evolution over time must be read from older to newer samples. However, **series ordering** in legends, tooltips, or vector results is not chronological order and must not be used to infer causal chains. To rank services by error level, sort by **value** (e.g., `sort_desc` in PromQL), while the chart X-axis remains timestamp-based.

## 7. Logs from Loki: timestamps per line and result order

### 7.1. Log lines have timestamps, labels, and content

A Loki log stream is identified by a label set, e.g., `{service_name="checkout",environment="staging"}`. Each entry has a timestamp and a message line; JSON logs may also contain `trace_id`, `level`, and `message`.

~~~json
{
  "time": "2026-12-08T03:00:04.120Z",
  "level": "error",
  "service_name": "checkout",
  "trace_id": "e9c1bb125bf645a38d2b96f1c9408e22",
  "message": "payment gateway timeout"
}
~~~

In the example, the `time` field sits inside the **JSON payload**. It is **not guaranteed** to be the timestamp Loki indexes for the log entry. The collection pipeline must parse and assign the timestamp appropriately; otherwise, Loki may use the timestamp attached by the agent/collector. Learners must distinguish **time fields inside messages** from **log entry timestamp metadata**.

### 7.2. Querying logs in Explore

~~~logql
{service_name="checkout", environment="staging"}

{service_name="checkout", environment="staging"} | json | level="error"

{service_name="checkout", environment="staging"} |= "payment gateway timeout"
~~~

In Explore, you can adjust time range and log sort direction (oldest → newest or newest → oldest, depending on version and view). The queries above **do not automatically prove** the first displayed log happened first. To build a timeline, pick ascending order and inspect timestamps.

Loki supports **out-of-order** log ingestion within configured bounds. Per documentation for several versions, the acceptance window for late logs depends on `max_chunk_age` and ingester limits; logs too old relative to the stream's newest entry may be rejected. Do not assume one hard limit across all Loki clusters: check the **actual version and configuration**.

### 7.3. Two logs with identical timestamps and tie-breaking order

Suppose two logs both have `10:00:04.120Z` because the logger only stores millisecond precision. Even sorted by timestamp, **their absolute order relative to each other remains undetermined**. To infer processing order, look further at:

- `trace_id` and `span_id` to correlate requests/spans.
- `sequence_number` or monotonically increasing transaction IDs if guaranteed by the system.
- Start/end instants from tracing.
- Business logic relationships; do not treat query row order as absolute proof.

Avoid using high-cardinality labels like a per-request `trace_id` as a Loki stream label in production systems. Trace IDs generally belong in **log content or structured metadata** for searching and linking, depending on the pipeline.

## 8. Traces from Tempo: start time, end time, and span ordering

A trace contains spans representing units of work with start/end times, parent–child links, and attributes. With Tempo, Grafana can display trace timelines, run TraceQL queries, and link to logs or metrics when configured.

Example query in Explore (when data exists and Tempo version supports it):

~~~traceql
{ resource.service.name = "checkout" }
~~~

Consider:

1. **Trace start:** request start time or first observed span.
2. **Span start and end:** show the interval during which work ran.
3. **Duration:** span length, not occurrence instant.
4. **Parent–child relationships:** service call hierarchy provides context that start-time ordering alone cannot.
5. **Sampling and missing spans:** an absent span does not prove work never occurred.
6. **Clock skew across hosts:** a child span may look like it started before its parent when clocks are out of sync; check clocks and instrumentation.

Example:

| Span | Start (UTC) | End (UTC) | Duration | Relationship |
| --- | --- | --- | ---: | --- |
| `POST /checkout` | 10:00:01.000 | 10:00:01.800 | 800 ms | Parent |
| `db SELECT order` | 10:00:01.100 | 10:00:01.300 | 200 ms | Child |
| `payment API` | 10:00:01.350 | 10:00:01.750 | 400 ms | Child |

If sorted descending by duration, `POST /checkout` ranks first. That **does not** mean the parent itself is the sole bottleneck; it includes child durations. Inspect parallel spans, critical path, and self time when provided by the tool.

## 9. SQL or custom sources: specify Time and ORDER BY explicitly

When Grafana connects to PostgreSQL or a compatible SQL source, a Time series query needs a properly typed `time` column and chronologically ordered rows. Suppose table `request_events` has:

~~~sql
-- Illustrative schema in PostgreSQL
CREATE TABLE request_events (
    event_id     BIGINT PRIMARY KEY,
    occurred_at  TIMESTAMPTZ NOT NULL,
    service      TEXT NOT NULL,
    latency_ms   DOUBLE PRECISION NOT NULL
);
~~~

To view latency per event over time in the Grafana PostgreSQL data source:

~~~sql
SELECT
    $__time(occurred_at),
    latency_ms,
    service
FROM request_events
WHERE $__timeFilter(occurred_at)
ORDER BY "time" ASC, service ASC;
~~~

In code mode of the PostgreSQL plugin:

- `$__time(occurred_at)` returns the time column aliased as `time`.
- `$__timeFilter(occurred_at)` filters by the dashboard/Explore time range.
- `ORDER BY "time" ASC` orders points from oldest to newest.
- The `service` field separates series if result format and plugin version recognize it appropriately.

If you only need a table of slowest requests, the query differs:

~~~sql
SELECT
    event_id,
    occurred_at,
    service,
    latency_ms
FROM request_events
WHERE $__timeFilter(occurred_at)
ORDER BY latency_ms DESC, event_id ASC
LIMIT 20;
~~~

This query intentionally **sorts by latency**, suited for a Table. Do not use this row ordering to build a chronological timeline.

### 9.1. Bucketing must preserve time semantics

Example bucketing events per minute (PostgreSQL-specific):

~~~sql
SELECT
    $__timeGroupAlias(occurred_at, '1m'),
    COUNT(*)::DOUBLE PRECISION AS requests,
    service
FROM request_events
WHERE $__timeFilter(occurred_at)
GROUP BY 1, 3
ORDER BY 1 ASC, 3 ASC;
~~~

A bucket at `10:00:00` can contain all requests in that corresponding minute, not meaning **every request happened at exactly 10:00:00**. When combining with Prometheus metrics, check bucket width, alignment, timezone, and interpolation of each source.

### 9.2. API/CSV data: establish schema before plotting

An API might return:

~~~json
[
  {"ts": "2026-12-08T03:00:10Z", "value": 27.0},
  {"ts": "2026-12-08T03:00:00Z", "value": 25.0},
  {"ts": "2026-12-08T03:00:05Z", "value": 26.0}
]
~~~

To display a valid time series, the source or plugin needs `ts` typed as Time, `value` as number, and rows sorted by timestamp **00 → 05 → 10**. If upstream cannot be changed, consider `Convert field type` and `Sort by` transformations (where supported by version and frame shape), then re-inspect data in Table/Query inspector.

## 10. Sort, convert, join, and transformations: where should each happen?

### 10.1. Sort by time in query vs. transformation?

| Case | Preference | Reason |
| --- | --- | --- |
| SQL Time series | `ORDER BY time ASC` directly in query | Returns stable data matching datasource time series requirements. |
| Raw API/CSV with shuffled rows | Fix order upstream/plugin; use **Sort by** if needed | Avoid relying entirely on panel input-order handling. |
| Table showing newest logs first | Sort descending by timestamp in query/Table/Logs view | Suits reading latest events first. |
| Top errors by service table | Sort by error count or error rate | Goal is ranking by value, not a timeline. |
| Time field is currently string | Fix type/parsing first; sort afterward | Lexicographic string sort does not guarantee time order if formats vary. |
| Multiple frames/series to join | Normalize time types, intervals, labels, and join rule | Sorting individual frames does not make misaligned timestamps match. |

In Grafana, the **Sort by** transformation sorts **each frame** by the selected field; reverse toggles ascending ↔ descending. **Organize fields** renames/hides/reorders **columns**, not chronological **rows**. Before adjusting, open the data table or Query inspector to see how many frames exist and what type the Time field actually has.

### 10.2. Joining by time is not pairing by row position

Suppose Prometheus returns:

| Time | RPS |
| --- | ---: |
| 10:00:00 | 30 |
| 10:00:15 | 45 |
| 10:00:30 | 20 |

An SQL source returns:

| Time | DB latency |
| --- | ---: |
| 10:00:02 | 90 |
| 10:00:17 | 120 |
| 10:00:32 | 70 |

Joining on **exact timestamp equality** produces zero matches even though the two sets are close. Pairing **1-to-1 by row index** might look plausible yet lacks proof of simultaneity.

Solutions depend on the analysis question:

- Define a **shared bucket** (e.g., 15 seconds) and a rule for assigning events to buckets.
- Use an appropriate join/outer join to expose unpaired points instead of silently dropping data.
- Query sources over matching time ranges and suitable resolutions.
- When using resampling/interpolation, clearly note it as an **estimate** and verify it does not create false precision.
- For logs/traces, prefer **trace_id** or business IDs when linking events from the same request; timestamps only bound the search window.

### 10.3. Missing, null, zero, and duplicate values

| Observation | Correct interpretation | Common mistake |
| --- | --- | --- |
| `null` | No value at that timestamp in the result | Automatically treating it as 0. |
| `0` | Valid measured value of 0 per source/query | Treating it as “missing data”. |
| Two rows same timestamp, different labels | May be two distinct series | Deleting one thinking it is a duplicate. |
| Two rows same timestamp and same key | May be duplicate ingest or two real events; must verify | Keeping one row arbitrarily without a rule. |
| Gap in chart | Possible missed sample, target down, or unsuitable range | Connecting lines by default and concluding system stability. |

Choosing whether to fill missing values with `0`, keep `null`, or interpolate depends on **metric semantics**. Missing CPU data does not mean CPU = 0%; however, bucketed request counts might be filled with 0 **if you are certain the bucket was fully observed**.

## 11. Combining metrics, logs, and traces into an incident timeline

When designing links from Prometheus → Loki → Tempo, preserve two conditions: **correct signal identity** and **correct time scope**. Time is a filter that narrows investigation; it should not fully replace IDs.

### Example: failed checkout request

Suppose:

| Signal | Timestamp (UTC) | Evidence |
| --- | --- | --- |
| Trace (Tempo) | Start `10:00:57.200`, End `10:00:58.400` | `trace_id=abc...`, `payment API` span errored |
| Log (Loki) | `10:00:58.120` | `level=error`, same `trace_id` |
| Metric (Prometheus) | Scrape `10:01:00` | `checkout_errors_total` incremented |
| Grafana query | `10:03:00` | Panel `rate(...[5m])` shows increase |

A plausible narrative is that the failed request was traced/logged around 10:00:58, and the counter was scraped at 10:01. Yet **from this table alone you cannot assert** every increment in the counter came from that exact request without supporting labels/IDs and matching data volume.

Investigation workflow:

1. On the dashboard, select a time range covering the error spike; note the active timezone.
2. In Prometheus Explore, inspect the metric and `scrape_interval`; determine the rise window instead of assuming a precise event timestamp.
3. In Loki Explore, filter `service_name`, a widened time window around the incident, and `level=error`, then sort ascending if reconstructing sequence.
4. Open the trace via `trace_id` from the log line (derived field or configured correlation); compare span start/end with log time.
5. If the trace is missing, check sampling, ingest delay, retention, permissions, clock skew, data source UID, and query range.
6. State findings with proper precision: “error was logged at 10:00:58 and the counter increased at the 10:01:00 scrape sample”, rather than writing “Prometheus proves the request failed at exactly 10:01:00”.

### Signal linking requires handling time ranges

- **Logs → traces:** extract trace ID, target the right Tempo datasource, and verify the trace exists.
- **Traces → logs:** pass service, labels/fields, and a time range around the span; add a sensible buffer if agent log timestamps differ from span start/end.
- **Metrics → traces:** if using exemplars or trace IDs on samples, check exporter, data source, exemplar storage, and link mapping.
- **Dashboard → Explore:** preserve `from`/`to` and appropriate timezone; dashboard variables and data source permissions must be propagated/enforced per configuration.

A link that opens yet shows “No data” at the target can stem from **too narrow a time range** or clock drift, not just broken link config.

## 12. Common errors and ordered troubleshooting

| Symptom in Grafana | Possible cause | First check |
| --- | --- | --- |
| Time series reports missing time field | Query returns string column or wrong alias/type | Inspect data frame, verify Time type; for SQL use alias `time`. |
| Graph jumps backward in time | Unsorted query data, wrong timestamp unit | Check raw records, `ORDER BY time ASC`, and epoch length. |
| Newest log appears “before” older log | Sort direction is descending by time | Check sort direction; switch to ascending to build a timeline. |
| Logs appear minutes late | Queue/retry, agent assigns ingest time instead of event time | Compare timestamp in message with metadata and backend arrival time. |
| No logs visible in Last 15 minutes | Timezone mismatch, clock skew, timestamp too old, ingest rejected | Try wider absolute UTC range, check clocks and ingest errors. |
| Metrics rise after trace finishes | Scrape occurred later than the event | Check `scrape_interval` and sample timestamp. |
| Two series fail to join | Differing buckets/time types/resolutions | Compare exact timestamps, normalize time, choose join rule. |
| Chart line has gaps | Null/missing/staleness | Check raw samples and panel fill/connect rules. |
| Trace child starts before parent | Host clock skew or bad instrumentation | Compare clocks, span IDs, and parent IDs, not just table order. |
| Linked logs/traces view is empty | Narrow range, wrong ID/labels, sampling/retention | Open ID directly, widen time range, check permissions/data source. |
| `rate()` differs from manual count | Window, step, counter reset, extrapolation | Compare raw counter, sample window, and actual scrapes. |

Diagnostic steps summarized:

~~~mermaid
flowchart TD
  A[Panel or Explore anomaly] --> B{Properly typed Time field?}
  B -- No --> B1[Check schema, parser, epoch unit]
  B -- Yes --> C{Timestamp instant/timezone right?}
  C -- No --> C1[Check UTC, clock skew, event/ingest time]
  C -- Yes --> D{Rows and frames properly ordered?}
  D -- No --> D1[Fix ORDER BY or Sort by]
  D -- Yes --> E{Time range, step, bucket, join right?}
  E -- No --> E1[Adjust query, range, interval, links]
  E -- Yes --> F[Interpret results per metrics/logs/traces semantics]
~~~

## 13. Hands-on lab: reconstructing an incident sequence

**Context:** you operate the `checkout` service. Data is collected asynchronously; a collector ships logs in batches while Prometheus scrapes every 15 seconds.

### 13.1. Inputs

Log table in **arrival order**:

| Arrival order | Event time UTC | Message | Trace ID |
| ---: | --- | --- | --- |
| 1 | 10:00:18.000 | HTTP 500 sent | `t-42` |
| 2 | 10:00:04.000 | request started | `t-42` |
| 3 | 10:00:12.000 | payment timeout | `t-42` |
| 4 | 10:00:06.000 | payment called | `t-42` |

Counter metrics table:

| Sample time UTC | `checkout_errors_total` |
| --- | ---: |
| 10:00:00 | 6 |
| 10:00:15 | 6 |
| 10:00:30 | 7 |

Trace `t-42` (abbreviated ID solely for illustration, **not a valid Tempo trace ID format**) has a root span starting at `10:00:04` and ending at `10:00:18`.

### 13.2. Tasks

1. Reorder the four logs by **ascending event time**. Write out the chronological business flow.
2. Explain why `checkout_errors_total` only increments at the `10:00:30` sample even though the error log says `10:00:12`.
3. Name at least **two things to verify** before asserting that `t-42` incremented the counter by exactly one.
4. If logs do not appear in Grafana's time range, explain how to check timezone, timestamp parser, ingest time, and whether Loki rejected the logs.
5. If an SQL source and Prometheus produce points at `10:00:14` and `10:00:15` respectively, explain why joining by **exact timestamp equality** fails to match and propose a bucket alignment approach.

### 13.3. Suggested answers

- Chronological order: **10:00:04 request started → 10:00:06 payment called → 10:00:12 payment timeout → 10:00:18 HTTP 500 sent**.
- The `10:00:15` scrape sample may have occurred before the request was finalized as failed or before the counter updated. By `10:00:30`, the counter had incremented and was observed. Check when instrumentation increments the counter and potential scrape timing; do not backdate the metric to the log timestamp.
- To tie a counter increment to a specific request, cross-check labels/identifiers, logs and traces for the same service, check if any other requests failed in that interval, and verify counter update policy.
- Try an **absolute UTC** time range covering the event; check dashboard timezone, timestamp metadata, message timestamp, clocks, and log ingestion/backend queries.
- Equality join between `10:00:14` and `10:00:15` yields no match; define a **shared bucketing rule**, e.g., 15-second buckets with identical boundaries, then aggregate/resample before joining. Do not force matches by row order.

### 13.4. Extended lab in a live Grafana environment

If your environment has Prometheus, Loki, and Tempo:

1. Open Explore and run a real counter metric, viewing the same expression in **Instant** and **Range** modes to observe differences.
2. Toggle dashboard timezone between UTC and Asia/Ho_Chi_Minh; pick an absolute timestamp and verify **the absolute instant does not change**.
3. In Loki, pick a log with a `trace_id`; toggle ascending/descending log ordering and open the corresponding trace.
4. In a Table with a Time field, apply **Sort by Time**, then compare with clicking the table column sort and an SQL query with `ORDER BY`.
5. Document the timestamp source of each signal, query interval, and any missing or uncertain data points.

**Passing criterion:** learners present a coherent timeline and accurately identify **which timestamp is event time**, **which is sample time**, and **which is query time**, without using ingest order as a substitute for causality.

## 14. Checklist when designing dashboards and linking data

Before finalizing a panel or incident timeline, answer:

- **Timestamp origin:** event, scrape, ingestion, or query? Who assigned the timestamp?
- **Schema:** is the Time field truly a time type or just a string? Which epoch unit?
- **Timezone:** UTC or which offset? Have timestamps been normalized?
- **Resolution:** nanoseconds, milliseconds, seconds, or per-minute buckets?
- **Ordering:** sorted ascending/descending by time, by value, or by arrival order?
- **Series/frame:** wide or long, single or multiple frames, with distinguishing fields/labels?
- **Duplicates/missing:** how are duplicate timestamps handled, and is `null` confused with 0?
- **Sampling/window:** are Prometheus scrape interval, query step, range selector, and Loki/Tempo retention/sampling appropriate?
- **Correlation:** do links pass accurate time range, trace ID, labels, data source UID, and permissions?
- **Evidence:** were query results checked in Explore/Inspector with specific timestamps recorded?

The time field gives data its **position on the time axis**; data ordering tells viewers **how to read points/records**. Only when both are properly established can Grafana help compare metrics, logs, and traces and construct an explainable, verifiable, reproducible incident timeline.

## 15. References

Consult official documentation matching your **deployed version**, as menus, transformations, and ingest limits may change:

- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/
- Grafana — Transform data (Sort by, Convert field type, Prepare time series): https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/
- Grafana — PostgreSQL query editor (Time series, time macros, ORDER BY): https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/
- Grafana — Dashboard time ranges/timezones: https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/
- Prometheus — Querying basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Loki — Troubleshoot log ingestion and out-of-order timestamps: https://grafana.com/docs/loki/latest/operations/troubleshooting/troubleshoot-ingest/
- Tempo — Traces and TraceQL: https://grafana.com/docs/tempo/latest/traceql/

Documentation on the `latest` branch serves as a **reference**, not a guarantee that features or syntax are identical across every version of Grafana, Prometheus, Loki, or Tempo.
