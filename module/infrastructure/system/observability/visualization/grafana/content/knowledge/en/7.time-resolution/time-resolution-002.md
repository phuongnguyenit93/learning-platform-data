# Distinguishing Browser, Dashboard, and Source Data Timezones

## 1. Lesson Objectives

In the **Time and Resolution** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, every metrics, logs, and traces chart is anchored to a time axis. An event may appear as **10:15** on an engineer’s laptop in Vietnam but as **03:15 UTC** in logs or on a teammate’s screen. Confusing timezones leads investigators to search logs in the wrong window, misread event ordering, or wrongly conclude that Prometheus, Loki, and Tempo disagree.

After this lesson, learners can:

1. Distinguish **browser/viewer timezone**, **Grafana dashboard timezone**, and **source data timezone/timestamp conventions**.
2. Explain why the same instant can render as multiple local clock times while remaining the same event.
3. Read timestamps with `Z`, `+07:00` offsets, and Unix epochs; avoid guessing timezones when timestamps lack offsets.
4. Choose **Browser time**, **UTC**, or a fixed IANA timezone for team collaboration; understand the impact on `Last 1 hour` and `Today`.
5. Diagnose 7-hour shifts, daylight saving time (DST) anomalies, clock skew, millisecond/second confusion, and daily grouping issues in Prometheus, Loki, Tempo, or SQL.
6. Establish a time-verification workflow from data source through Explore, dashboard panels, and metrics–logs–traces links.

**Core principle:** A true point in time (*instant*) does not change when a viewer switches timezones. **How the time label is printed on the axis** can change. Conversely, if an ingestion pipeline **assigned the wrong timezone to a timestamp**, changing display settings in Grafana cannot fix the wrong instant already stored at the source.

## 2. Three Time Layers to Keep Separate

| Layer | Who controls it? | What it actually controls | Does it rewrite backend timestamps? |
|---|---|---|---|
| **Browser timezone** | OS/regional time settings of the device running the browser | The local clock time used when **Browser time** is selected | **No** |
| **Dashboard timezone** | Dashboard setting; may inherit user/instance defaults depending on version | X-axis labels, calendar range boundaries, and interpretation of certain entered timestamps | **No** |
| **Source data timestamp & timezone** | Application, agent, collector, backend, and storage column/data type | The **actual instant** recorded and returned by the backend for Grafana to plot | Can be wrong **before** reaching Grafana; fixing requires pipeline/source correction or proper semantic conversion |

### 2.1. Path of an Event

~~~mermaid
flowchart LR
    A[Application emits event<br/>event time] --> B[Agent / collector<br/>parses timestamp, attaches offset]
    B --> C[(Prometheus / Loki / Tempo<br/>or compatible backend)]
    C -->|Instants by timestamp| D[Grafana query<br/>Explore / panel]
    E[Dashboard timezone] --> F[Displayed clock time on chart]
    G[Browser timezone] -->|When Browser time is selected| E
    D --> F
~~~

Grafana primarily passes **query ranges** and receives timestamped results. Display timezone makes reading times convenient for viewers; it never turns a log ingested with a broken timestamp into a valid one.

**Example:** the `checkout` application logs an error at `2026-12-08T03:15:00Z`. That is **03:15 UTC**. A dashboard configured for `Asia/Ho_Chi_Minh` prints **10:15 on 2026-12-08**. If the dashboard is set to UTC, it prints **03:15 on 2026-12-08**. Both labels refer to **the same instant**.

## 3. Fundamentals: UTC, Offsets, IANA, and Unix Epoch

### 3.1. Reading ISO 8601 / RFC 3339 Timestamps

| Representation | Meaning | Time in UTC |
|---|---|---|
| `2026-12-08T03:15:00Z` | `Z` means UTC (offset `+00:00`) | 03:15 UTC |
| `2026-12-08T10:15:00+07:00` | 10:15 in a zone 7 hours ahead of UTC | 03:15 UTC |
| `2026-12-07T22:15:00-05:00` | 22:15 in a zone 5 hours behind UTC | 03:15 UTC on Dec 08 |
| `2026-12-08 10:15:00` | **No offset or timezone** | **Cannot be known for sure** without the emitting system’s convention |

The first three rows can represent **the exact same event**. The last row is **wall-clock time**, requiring knowledge of whether the application meant UTC, Vietnam time, or another host’s local clock.

Notes:

- **UTC** is the shared time standard; many backends exchange timestamps as Unix epochs or offset-qualified strings.
- **UTC+07:00** is an offset at a point in time; **Asia/Ho_Chi_Minh** is an IANA timezone name. Using IANA timezone names allows systems to apply historical rules and policy changes if any occur.
- **America/New_York** is sometimes UTC−05:00 and sometimes UTC−04:00 because of DST. Never replace a DST-observing timezone with a hard-coded fixed offset.
- Date formats like `08/12/2026` can also be misread across locales; when exchanging data between systems, prefer ISO 8601 with an explicit offset.

### 3.2. Unix Epoch Is an Instant, Not Tied to a Timezone

A **Unix timestamp** is the number of seconds (possibly fractional) elapsed since `1970-01-01T00:00:00Z`. The same instant has the same Unix timestamp regardless of whether a user lives in Vietnam, the US, or Europe.

APIs and tools often use **different units**:

| Where used | Common timestamp unit | What to watch out for |
|---|---|---|
| Prometheus/PromQL and Prometheus HTTP APIs | **Seconds** since Unix epoch (may include decimals) | Do not treat a seconds value as milliseconds |
| Grafana `$__from`, `$__to` variables | **Milliseconds** since Unix epoch in default numeric form | Divide by 1000 when the target API expects seconds; prefer supported formatters |
| Loki log entry API | **Nanosecond** precision timestamps in many payloads/APIs | Do not guess the unit solely by digit count without checking the API contract |
| OpenTelemetry spans / Tempo | **Nanosecond** precision timestamps or API-specific formats | Pay attention to collector/SDK conversions |
| SQL databases | Depends on column type: `timestamp`, `timestamptz`, epoch number, string | Check the **column’s** timezone semantics, not just display formatting |

Confusing seconds with milliseconds can make data appear in 1970 or far in the future. That is a **timestamp unit error**, not a dashboard timezone error.

## 4. Browser Timezone: Browser Time

When a dashboard uses **Browser time**, Grafana relies on the browser environment’s timezone to render timestamps. On a machine configured for `Asia/Ho_Chi_Minh`, data from 03:15 UTC normally displays as 10:15. Colleagues in London or New York see different clock labels.

### 4.1. Verifying the Browser’s Timezone

In browser DevTools → Console, run:

~~~javascript
Intl.DateTimeFormat().resolvedOptions().timeZone
// Example on a machine set to Vietnam time: "Asia/Ho_Chi_Minh"

const eventTime = new Date("2026-12-08T03:15:00Z");
eventTime.toISOString(); // "2026-12-08T03:15:00.000Z"
eventTime.toString();    // Displays in the JS runtime's local timezone
~~~

`toString()` depends on the host machine, so you cannot assume every learner sees `10:15`. `toISOString()` always outputs the UTC instant for valid input.

### 4.2. When Should Browser Time Be Used?

It fits **personal dashboards**, on-call shifts aligned to local working hours, or teams where each member prefers reading charts in their own local clock. The benefit is easy correlation with personal schedules; the drawback is that screenshots from two people in different regions show different hour labels.

**Shift-handoff problem:** an engineer in Vietnam notes “incident at 10:15” while a colleague viewing in UTC sees 03:15. Without recording **date, timezone, and range**, log searches can miss the window. In shared incident reports, prefer UTC/ISO 8601 timestamps or explicitly include the offset.

## 5. Dashboard Timezone: Browser, UTC, and Fixed Timezones

Grafana lets you set a dashboard timezone; menu placement and options vary slightly by version. Typically you can pick **Browser time**, **UTC**, or an IANA zone like `Asia/Ho_Chi_Minh`, plus a **Default** option that inherits user/org/instance settings when supported.

### 5.1. Changing the Dashboard Timezone in the UI

1. Open the target dashboard with edit permissions.
2. Open **Dashboard settings** (gear icon or settings menu).
3. Locate **Time options → Time zone** or equivalent.
4. Select **Browser time**, **UTC**, or a supported IANA timezone.
5. **Save dashboard** so other viewers use the saved configuration.
6. Reopen the dashboard and check panel time-axis labels, time range bounds, and a known event timestamp.

When a dashboard sets an explicit timezone, that setting can override user defaults or browser time. **Do not confuse “Default” with “Browser time”**: Default may inherit user, organization, or instance settings depending on Grafana version/configuration. For runbook consistency, choose UTC or an **explicit** IANA name and verify in your target environment.

### 5.2. Comparing the Modes

| Setting | Viewer in Vietnam | Viewer in New York in December | Best suited for |
|---|---|---|---|
| **Browser time** | Same instant shows as 10:15 | Same instant shows as 22:15 **previous day** | Personal dashboards, local-hours on-call |
| **UTC** | 03:15 | 03:15 | Incident reports, cross-region coordination, timestamp reconciliation |
| **Asia/Ho_Chi_Minh** | 10:15 | 10:15 | Business metrics needing Vietnam “business day” boundaries |

The example uses `2026-12-08T03:15:00Z`; New York shows **22:15 on 2026-12-07** because it is on UTC−05:00 then.

**Recommendation for observability teams:** choose **UTC** for shared incident-investigation dashboards and runbook timestamps when correlating Prometheus/Loki/Tempo; choose an explicit business timezone when KPIs, reporting periods, and shifts are defined by local calendar days. No single setting fits every dashboard.

### 5.3. Configuration in Dashboard JSON

A dashboard may store some time settings in JSON such as:

~~~json
{
  "title": "Checkout - Incident Review",
  "timezone": "utc",
  "time": {
    "from": "now-6h",
    "to": "now"
  }
}
~~~

This is an **illustrative snippet**, not a complete dashboard JSON. Field names and supported timezone values depend on the API/schema version or provisioning tooling. When managing dashboards as code, inspect JSON exported from **the exact Grafana version you run** and keep time settings consistent across environments.

## 6. Source Data Timezones and Timestamps

The most critical step when investigating time offsets is confirming **what instant the backend actually stored**.

### 6.1. Prometheus: Metric Samples Tied to Scrape Time

Prometheus stores time-series samples with timestamps anchored to instants; PromQL queries evaluate at the timestamp(s) requested by the API. For standard scraped metrics, Prometheus attaches timestamps at scrape time; some exporters or ingestion formats can provide explicit sample timestamps when accepted.

Example in Explore with a Prometheus data source:

~~~promql
up{job="prometheus"}
~~~

`up = 1` means the last scrape of the target succeeded; `up = 0` means it failed. Switching the chart axis from UTC to Browser time does not shift the `up` value or add 7 hours to Prometheus sample timestamps.

To view the PromQL evaluation time in epoch **seconds**:

~~~promql
time()
~~~

To view the timestamp of the latest selected sample:

~~~promql
timestamp(up{job="prometheus"})
~~~

These expressions help inspect time semantics; `timestamp(...)` returns a **numeric value in seconds**, not a timezone-formatted axis label. If `up` returns no series, verify target status, labels, and time range before assuming a timezone bug.

### 6.2. Loki: Distinguish Event Time from Ingest Time

A log line might look like:

~~~text
2026-12-08T03:15:00Z ERROR checkout payment timeout trace_id=abc123
~~~

If the agent/collector parses the `Z` timestamp properly and sends it to Loki, Grafana may render **10:15** under `Asia/Ho_Chi_Minh`, while the underlying instant is preserved.

Conversely, a source log like:

~~~text
2026-12-08 10:15:00 ERROR checkout payment timeout
~~~

**lacks enough information to determine timezone**. If the application actually emitted Vietnam local time but the pipeline parser assumed **UTC**, Loki stores the log at **10:15 UTC** instead of **03:15 UTC**. A viewer in Vietnam then sees **17:15**, shifted 7 hours late relative to the real event. **Switching Grafana to UTC does not fix this**: you must configure the parser/collector with the source’s true timezone, then handle already-ingested bad data according to system capabilities and policy.

Additionally, depending on the pipeline, logs can be stamped with **ingestion time** instead of **event time**, making them appear at receive time rather than application emission time. When comparing logs with traces, check timestamp parser config, receive time, queues, and ingestion delay.

Illustrative LogQL example:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

The query only returns results if Loki already received logs with label `service_name="checkout"` and matching text. `No data` can stem from wrong labels, missing ingestion, or a range containing no events—not necessarily timezone issues.

### 6.3. Tempo / OpenTelemetry: Span Timestamps and Host Clocks

A trace consists of spans with **start time** and **end time** defining the true instant and execution duration of an operation. OpenTelemetry/Tempo uses high-precision timestamps, typically exchanged as nanosecond epochs or API-appropriate formats. The trace viewer may display clock times using the dashboard/UI timezone.

If two services have **skewed host clocks**, you may see illogical span ordering or strange durations even when Grafana is set to UTC. Fix this via clock synchronization (e.g., NTP) and checking instrumentation, SDKs, and collectors; changing display timezone cannot fix clock skew.

Linking Loki → Tempo via trace ID requires **shared trace context**, the right Tempo data source, and access permissions. One instant can take different clock-string representations, but reliable links rely on normalized timestamps and IDs, not matching display strings on screen.

### 6.4. SQL Data Sources: Distinguish Timezone-Aware vs. Naive Columns

Grafana can also query PostgreSQL, MySQL, or compatible SQL backends. Common bugs reside not in Grafana, but in **column data types** and connection session timezones.

In PostgreSQL:

- `timestamp with time zone`, often written `timestamptz`, represents an instant. PostgreSQL normalizes it for storage/comparison and can format it according to the session timezone; it **does not store the original timezone name** inside the value.
- `timestamp without time zone` stores only calendar date/time wall-clock fields with **no timezone metadata**; you must know the application convention before interpreting it as an instant.

Example when column `observed_at` is `timestamptz`:

~~~sql
SELECT
  observed_at AS "time",
  latency_ms AS "value"
FROM request_samples
WHERE $__timeFilter(observed_at)
ORDER BY observed_at;
~~~

This example is for the **Grafana PostgreSQL query editor**, not standalone SQL outside Grafana, because `$__timeFilter` is a plugin macro. It also assumes the illustrative table and columns exist.

If column `local_time` has type `timestamp without time zone` **and is strictly defined to store Vietnam time**, a meaningful conversion in PostgreSQL is:

~~~sql
SELECT
  (local_time AT TIME ZONE 'Asia/Ho_Chi_Minh') AS "time",
  latency_ms AS "value"
FROM request_samples
WHERE (local_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
      >= $__timeFrom()
  AND (local_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
      < $__timeTo()
ORDER BY "time";
~~~

In PostgreSQL, `AT TIME ZONE` in the expression above **interprets** `local_time` as `Asia/Ho_Chi_Minh` to yield an instant (`timestamptz`). It does not blindly “add 7 hours” to the data. Macro syntax depends on the plugin/version; inspect **Generated SQL / Query inspector** when deploying. On large tables, per-row conversion can hurt filter performance; storing instants in a `timestamptz` column at ingest time is usually simpler and easier to index.

**Do not mechanically add 7 hours to every SQL column.** If the backend already stores proper UTC or `timestamptz`, adding an offset causes **double conversion** and introduces a new shift.

## 7. Time Range: Same “Last 1 Hour” vs. Different “Today”

Timezone affects more than axis labels. For **calendar-based time ranges** (day, week, month, or offset-less entered times), timezone can change the **UTC boundaries** of the queried range.

### 7.1. Relative Range: Last 1 Hour

Suppose “now” is `2026-12-08T03:15:00Z`. A **Last 1 hour** window in true instants is:

~~~text
From: 2026-12-08T02:15:00Z
To:   2026-12-08T03:15:00Z
~~~

In `Asia/Ho_Chi_Minh`, the labels are **09:15 → 10:15**; in UTC they are **02:15 → 03:15**. **The span is still 3,600 seconds** and the samples inside the range are identical if queried at the same instant with no other special configuration.

### 7.2. Calendar Range: Today

For **December 8, 2026**:

| Day interpreted in timezone | Corresponding UTC range (end bound exclusive) |
|---|---|
| **UTC**, 00:00–24:00 on 08/12 | `2026-12-08T00:00:00Z` → `2026-12-09T00:00:00Z` |
| **Asia/Ho_Chi_Minh**, 00:00–24:00 on 08/12 | `2026-12-07T17:00:00Z` → `2026-12-08T17:00:00Z` |

The two ranges are **not the same**, even though both are called “December 8.” That is why 5xx error counts, request totals, log counts, or “daily” KPI reports can differ when viewers use different timezones.

In Grafana, selections like `Today`, `now/d`, absolute hour inputs, or daily grouping can depend on the dashboard timezone and how the plugin/backend handles them. **Check the actual start/end bounds in Query inspector** instead of guessing from preset names.

### 7.3. DST: A Day Is Not Always 24 Hours Long

Some timezones observe **Daylight Saving Time (DST)**. For example, `America/New_York` in 2026:

- **2026-03-08** starts in UTC−05:00 and ends in UTC−04:00; the local calendar day has **23 hours** because clocks spring forward around 02:00 to 03:00.
- **2026-11-01** transitions from UTC−04:00 back to UTC−05:00; the local calendar day has **25 hours**, with the 01:00 hour occurring twice under two different offsets.

When summing metrics/logs per day, “one local calendar day” does not always equal `24h`. If a chart shows two `01:30` labels on a DST fallback day, inspect **offsets or UTC timestamps** to distinguish the two instants. Vietnam does not currently observe DST on a seasonal schedule, though viewers in other regions still encounter it.

### 7.4. Distinguishing Timezone from Resolution

**Timezone** answers “which region’s clock formats labels and calendar days?” **Query resolution** answers “how many points across time are retrieved?”, governed by **step**, **min interval**, `$__interval`, or bucket width.

Switching from UTC to Vietnam time **does not make Prometheus samples denser** and does not change a 15-second scrape interval. Conversely, changing buckets from 1 minute to 1 hour can make short spikes disappear—not because of a timezone mismatch.

When **grouping by day/week/month**, timezone can shift where calendar bucket edges sit, whereas fixed-duration steps may not align to local midnight 00:00. Always state clearly whether a report measures “rolling 24 hours” or “a regional calendar day.”

## 8. Practice: Three Views of the Same Event

### 8.1. Preparation

You need a Grafana instance with **at least one data source returning timestamped data**, such as Prometheus, Loki, Tempo, or TestData, plus permission to create a lab dashboard or edit a test dashboard (do not edit production dashboards). Our reference test instant is:

~~~text
UTC instant:       2026-12-08T03:15:00Z
Asia/Ho_Chi_Minh:  2026-12-08 10:15:00 +07:00
America/New_York: 2026-12-07 22:15:00 -05:00
~~~

These values are chosen as **illustrative anchors**, without assuming your live backend has an event at that exact timestamp.

### 8.2. Exercise A — Comparing UTC with Browser Time

1. Create a test dashboard `Timezone Lab` or use an existing lab dashboard with a Time series panel.
2. Set a time range wide enough to contain existing data, such as **Last 6 hours** if the backend has recent samples.
3. Go to **Dashboard settings → Time zone**, pick **UTC**, save, and note the displayed label of a data point at a known timestamp.
4. Switch to **Browser time**, save, and check the same point. If the browser is set to `Asia/Ho_Chi_Minh`, the hour label shifts by **+7 hours** relative to UTC.
5. Verify **sample values**, point order, and the true instant: they must remain unchanged if query range, step, and underlying data have not changed.

**Expected result:** only **the clock formatting** of the same instant differs. If points vanish after switching timezones, check whether the dashboard is using a calendar/absolute range whose effective bounds shifted.

### 8.3. Exercise B — Inspecting Day Boundaries

1. Set the dashboard to **UTC**, select an absolute range for December 8, 2026 from 00:00 to 24:00 UTC. Note the UTC bounds in Query inspector if available.
2. Set the dashboard to **Asia/Ho_Chi_Minh**, and select **calendar day 2026-12-08** (00:00 to 24:00 in that zone). Note the new UTC bounds.
3. Compare with the table in Section 7.2. The two ranges differ by 7 hours at both edges; daily log/request totals can differ.

Do not pick a range beyond actual retention and conclude “No data due to timezone.” If the backend no longer holds data for the example date, use **the time picker / Query inspector** to verify query bounds, or test against an available date with live data.

### 8.4. Exercise C — Correlating Metric, Log, and Trace

Suppose a dashboard reports an HTTP 5xx increase in service `checkout`:

1. From the Prometheus panel, record the **UTC instant of the error peak** or error window—do not just capture a “10:15” screenshot label.
2. Open **Explore → Loki**, select the range around that instant, and run LogQL using real labels, for example:

   ~~~logql
   {service_name="checkout"} |= "ERROR"
   ~~~

3. If logs contain `trace_id` and data links/correlations are configured, open the trace in **Tempo** and compare span start/end times with log and metric timestamps.
4. If logs are shifted by +7 hours, check **collector timestamp ingestion**. If trace spans have impossible durations or orderings, check **service host clocks**.
5. Switch the dashboard timezone to UTC when sharing bounds in reports; doing so **does not replace** verifying source timestamps.

Prometheus, Loki, and Tempo in the example must be connected and populated; LogQL/TraceQL cannot return results in a lab that only has Prometheus.

## 9. Diagnostic Tools When Suspect Time Shifts Occur

### 9.1. Browser and Dashboard

On your workstation, check:

~~~javascript
Intl.DateTimeFormat().resolvedOptions().timeZone
new Date("2026-12-08T03:15:00Z").toISOString()
new Date("2026-12-08T03:15:00Z").toString()
~~~

In Grafana, check the active dashboard timezone, time range, and timestamps of the same sample. If only one person sees a shift, compare their browser/OS and dashboard settings with a teammate’s.

### 9.2. Query Inspector / API

In a panel, open **Inspect → Query** or **Query inspector** depending on version. Inspect the fields provided by the plugin:

- **Start / end** of the request as epoch or ISO timestamps.
- **Step / interval** for Prometheus or data sampling step; avoid mistaking missing points from a large step for a timezone offset.
- **Query expression** and the actual data source being called.
- **Raw response** and offset-qualified timestamps, if supported by inspect.

Remember that some API fields use **seconds** while some Grafana variables use **milliseconds**. Confirm the unit before converting, especially when copying timestamps between tools.

### 9.3. Error Triage Table

| Symptom | Likely cause | How to confirm and fix |
|---|---|---|
| Two engineers see 03:15 and 10:15 for identical data | Different display timezones | Set dashboard to UTC or include offsets on timestamps |
| All logs trail traces by exactly 7 hours even under UTC | Parser treated local time as UTC | Inspect raw logs, agent config, ingest timestamps; fix pipeline and handle bad data per policy |
| “Today” chart differs for viewers in different regions | Different **day boundaries** per timezone | Compare UTC start/end; standardize business timezone |
| Hours repeat or go missing in early March or early November US data | DST | Use IANA zone names and check per-instant offsets |
| Samples appear in 1970 or far future | Confused seconds / milliseconds / nanoseconds | Check API docs and digit/unit convention; convert properly |
| Span end time precedes start time, negative duration | Clock skew / SDK instrumentation | Check host clock sync across services, exporters, collectors |
| Explore has data but panel misses points | Time range, filters, step, transformations, or downsampling | Compare query and UTC bounds; check step and transformations |
| `No data` on older dates | Outside retention or no ingestion | Verify backend retention and source data before changing timezones |
| SQL data shifted by fixed hours or DST | `timestamp` without timezone, session timezone, double conversion | Identify column type, app timezone, and how macros/filters expand |

## 10. Operational Conventions to Prevent Time Drift

### 10.1. Normalize Time at the Source

- Keep host and device clocks synchronized via an appropriate mechanism (typically NTP or managed time sources).
- Applications should emit logs/timestamps in **UTC with explicit offsets**, e.g. `2026-12-08T03:15:00.123Z`.
- If forced to ingest offset-less local times, **declare the IANA zone explicitly in the pipeline** before converting to an instant.
- Store SQL timestamps in instant-aware column types (e.g., PostgreSQL `timestamptz`) when querying across timezones.
- Account for delays between **event time**, **ingest time**, and **query time** when pipelines use buffers, queues, or sampling.

### 10.2. Conventions in Grafana

- Choose the dashboard timezone **deliberately**: UTC for shared incident investigation dashboards, a fixed IANA zone for business-day KPIs, Browser time for personal views.
- State the timezone in the dashboard title/notes when used for daily reporting or when sharing screenshots.
- Use full UTC **date + time + offset** in tickets, runbooks, and incident links.
- On SQL dashboards, inspect macro expansion and session/column timezones to avoid double-applying offsets.
- Test DST-observing zones and ranges crossing midnight when building calendar-based dashboards.
- Set a valid time range before relying on **Explore**, **data links**, **correlations**, **variables**, and **transformations**; transformations only reshape queried results and cannot repair wrong event times.

### 10.3. Example of a Clear Incident Record

**Unclear note:** “Checkout failed at 10:15, no logs found.”

**More useful note:**

~~~text
Service: checkout
Event: HTTP 5xx spike
Original instant (UTC): 2026-12-08T03:15:00Z
VN display time:        2026-12-08T10:15:00+07:00
UTC query range:        2026-12-08T03:10:00Z → 2026-12-08T03:20:00Z
Sources to inspect:     Prometheus metrics, Loki logs, Tempo traces
~~~

This is an **illustrative incident log**, not a live incident. Any recipient in any timezone can open Grafana with the specified UTC bounds without guessing where the author sits.

## 11. Self-Check Exercises

### Exercise A — Changing Clock Labels Without Changing the Instant

A trace was accurately recorded at `2026-12-08T03:15:00Z`. Write:

1. Displayed time in UTC.
2. Displayed time in `Asia/Ho_Chi_Minh`.
3. Displayed time in `America/New_York` on that date.
4. If the dashboard switches from UTC to Browser time, does the trace become a different event?

**Guided answers:** (1) 03:15 on 08/12; (2) 10:15 on 08/12; (3) 22:15 on 07/12; (4) no, the underlying timestamp/instant remains unchanged.

### Exercise B — Two Interpretations of “December 8”

The operations team counts errors for **2026-12-08**:

- Report A uses UTC.
- Report B uses `Asia/Ho_Chi_Minh`.

Write both **UTC start/end** pairs, explain why total error counts can differ, and state how to document the timezone on the dashboard.

**Guided answers:** A is `2026-12-08T00:00:00Z` → `2026-12-09T00:00:00Z`; B is `2026-12-07T17:00:00Z` → `2026-12-08T17:00:00Z`. The two ranges differ at their start and end boundaries.

### Exercise C — Finding the Cause of a 7-Hour Shift

An application logs `2026-12-08 10:15:00` without an offset. The agent defaults to treating the string as UTC. An operator in Vietnam sees the log at 17:15 while the trace correctly sits at 10:15.

**Question:** is this a browser timezone bug, a dashboard timezone bug, or a source/pipeline bug? Will switching the dashboard to UTC fix the stored records?

**Guided answer:** the parser/pipeline **misinterpreted the event time’s timezone**; fix timestamp parsing at the source, then handle bad records if needed/permitted. Changing the dashboard timezone only changes display labels.

### Exercise D — Identifying DST and Timestamp Units

1. Why is “2026-03-08 in New York” only 23 hours long?
2. If the Prometheus API returns Unix epoch in seconds, but a script passes that number to an interface expecting milliseconds, what can happen?
3. Why is a `Last 24 hours` chart not identical to a **local calendar day** on a DST transition date?

**Guided answers:** (1) DST spring-forward skips an hour; (2) the instant is misinterpreted by a factor of 1000, landing far in the past (1970); (3) 24 hours is a fixed duration, whereas a local calendar day can be 23 or 25 hours.

### Lesson Completion Checklist

- [ ] Read ISO 8601 with `Z` and `+07:00` correctly; recognize offset-less timestamps as ambiguous.
- [ ] Distinguish browser timezone, dashboard timezone, and source event timestamp.
- [ ] Explain why switching Browser time/UTC does not rewrite backend timestamps.
- [ ] Determine UTC start/end bounds for a calendar day in Vietnam time and in UTC.
- [ ] Know how to check time range, Query inspector, ingestion parser, and clock skew when logs/traces mismatch.
- [ ] Distinguish timezone changes from step/interval changes or seconds/milliseconds unit mistakes.
- [ ] Record incident bounds in ISO 8601 with timezone for metrics–logs–traces correlation.

## 12. Official References

- [Grafana — Manage dashboard time range](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/#set-dashboard-time-range).
- [Grafana — Dashboard settings and time options](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/modify-dashboard-settings/).
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/#query-inspector).
- [Grafana — Global variables, $__from, $__to, and $__interval](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/#global-variables).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [OpenTelemetry — Specification: timestamps](https://opentelemetry.io/docs/specs/otel/common/#timestamp).
- [IANA — Time Zone Database](https://www.iana.org/time-zones).

**Key takeaway:** **Browser timezone** determines a viewer’s local clock when Browser time is chosen; **dashboard timezone** controls how the dashboard displays times and resolves calendar bounds; **source timestamp** determines the instant recorded by the observed system. For accurate incident analysis, verify all three layers and always convert back to **unambiguous UTC instants**.
