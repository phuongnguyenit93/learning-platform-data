# Using State Timeline for Continuous State Intervals

A Grafana dashboard shows **error rate increasing at 10:12**, yet the on-call engineer also needs to know: **when did the service start degrading, how long did it remain in that state, did it genuinely recover, and what states are related services in?** Time series lines are very useful for continuous quantities like latency and request rate. When the question focuses on **discrete states lasting over a time interval**, **State timeline** usually expresses it much more clearly.

For example, the `checkout` service transitions through `UP` from 10:00 to 10:05, `DEGRADED` from 10:05 to 10:12, and `DOWN` from 10:12 to 10:15. State timeline turns each interval into a **colored horizontal band over time**: the band's length represents how long the state lasted, not the magnitude of a numeric metric.

This lesson belongs to the **Distributions and Status** chapter in the **OBSERVABILITY_VISUALIZATION_GRAFANA** module: designing dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to investigate system incidents. This lesson focuses on the **data and semantics of continuous state intervals**, not just renaming a visualization.

> **Core principle:** A 10-minute band labeled `UP` only means “your data and classification rule describe this interval as UP”. It **does not automatically prove** that the application was checked continuously every millisecond, nor does it guarantee end users could always reach the service.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Explain the structure of a **state interval**: entity, state, start time, end time, and corroborating evidence.
2. Distinguish **State timeline** from **Status history**, **Time series**, **Heatmap**, and **Trace view** by operational question.
3. Prepare Grafana data with **one timestamp column** or **two start/end columns** carrying string, numeric, or boolean states.
4. Use **Merge equal consecutive values, Show values, Row height, Connect null values, value mappings, and thresholds** without hiding missing-data gaps.
5. Turn Prometheus `up` or rule-based metrics into state bands while stating the limitations of scrapes, staleness, and sampling.
6. Use Loki event logs or Tempo traces as supporting evidence without equating **isolated events** with **continuous state**.
7. Verify queries, data frames, transformations, time range, and state colors via **Explore and Inspect**.
8. Write acceptance criteria so dashboards do not report false “healthy” states when observability data is missing.

## 2. What Does State Timeline Represent?

**State timeline** is a visualization showing **state changes over time** for one or more entities. Each entity can occupy a row; across that row, horizontal segments represent states along the time axis.

```text
Time:             10:00       10:05       10:12    10:15       10:20
                  |-----------|-----------|--------|-----------|
checkout          [   UP    ][ DEGRADED ][ DOWN ][   NO DATA  ]
payment           [           UP               ][ WARNING   ]
inventory         [      UP       ][ DOWN  ][       UP        ]

Logic illustration: horizontal segment length corresponds to time duration;
the label inside a segment is a state, not a continuous measurement unit.
```

In ordered event data:

\[
(t_0,s_0),(t_1,s_1),\ldots,(t_n,s_n)
\]

if each record means **“the new state started at this timestamp”**, a common interpretation is:

\[
\text{state}(t)=s_i,\qquad t_i \le t < t_{i+1}.
\]

Half-open interval notation `[t_i, t_{i+1})` avoids double-counting two states at the exact same boundary. However, **the rule of holding a state until the next change is trustworthy only if the source genuinely records state-transition events without dropping transitions**. For periodic measurements, freshness limits and missing-sample policies must be added.

### 2.1. Which Fields Does a State Interval Need?

| Field or concept | Role | Example |
|---|---|---|
| **Entity/series** | Subject being tracked | `checkout-prod`, `payment-prod` |
| **Start time** | Timestamp when the state began | `2026-12-08T03:05:00Z` |
| **End time** | Timestamp when the state ended, if available | `2026-12-08T03:12:00Z` |
| **State** | Discrete value: string, number, or boolean | `UP`, `DEGRADED`, `DOWN` |
| **Observation source** | Which signal produced the state | Prometheus scrape, event log, or state store |
| **Classification rule** | How the state is assigned and its operational meaning | “DOWN when readiness check fails” |
| **Data freshness** | How long without a sample before the state must be treated as unknown | Based on actual collection cadence |

Viewers see entities, colors, and time bands, yet designers must also understand the **source and rule** so colors are not over-interpreted.

### 2.2. When Is State Timeline Useful?

- Tracking **service status** across components: `UP`, `DEGRADED`, `DOWN`, `UNKNOWN`.
- Tracking **rollout/deployment**: `PENDING`, `ROLLING_OUT`, `COMPLETE`, `FAILED`.
- Observing **leader/standby**, queue worker states, or an instrumented state machine.
- Viewing **maintenance windows** or operational modes with clear start/end timestamps.
- Correlating state transition timestamps with metric errors, log events, or traces from the same incident.

Use State timeline when **“which state, when did it start, when did it end, and how long did it last?”** is the focus. If the question is **“how much did RPS increase?”** or **“what is p95 latency in ms?”**, Time series or Stat remains more appropriate.

## 3. Differences Among State Timeline, Status History, and Other Visualizations

The easiest pair to confuse is **State timeline** and **Status history**, because both draw colored bands/cells over time.

| Visualization | Primary question | Key difference to remember |
|---|---|---|
| **State timeline** | During **which interval** did a state persist? | Can **merge adjacent equal states** into a continuous band |
| **Status history** | What was the value at **each observation/timestamp**? | Draws **separate cells for each value**; does not merge adjacent equal values like State timeline |
| **Time series** | How does a numeric value **rise and fall continuously**? | Lines/points on a numeric Y-axis, suited for rate/latency/CPU |
| **Stat/Gauge** | What is the **current** state or metric? | Typically summarizes a single value, without transition history |
| **Heatmap** | How does the **distribution of values/buckets** shift over time? | Color represents density/frequency, not automatically a state |
| **Trace view** | Which spans did a request pass through and where was it slow? | Displays causal structure of **one trace**, not service-wide health history |
| **Table** | What are the exact records and timestamps? | Easy to audit raw data, but less intuitive for duration |

For instance, a health check sampled every 30 seconds: State timeline can merge 20 consecutive samples of value 1 into **one 10-minute “UP” band**. Status history preserves 20 separate cells, making **observation density** easy to spot. When continuity of source data matters, check sample interval/freshness; a long band does not automatically mean “20 successful checks” if some samples were lost.

### 3.1. Do Not Confuse Color with Meaning

A `true` state on a safety sensor might mean **alarm triggered**, not “healthy”. Similarly, Prometheus `up = 1` means **scrape succeeded**, not that the entire user request path is healthy.

Therefore configure **value mappings**, labels, and colors according to the source definition. Do not color every `true` green before knowing what the field means.

## 4. First Data Format: One Timestamp per Change

Grafana State timeline supports tables with a time column and per-entity state fields. Data can be strings, numbers, or booleans.

Example **state table by timestamp**:

| Time (UTC) | checkout | payment |
|---|---|---|
| 10:00 | UP | UP |
| 10:05 | DEGRADED | UP |
| 10:12 | DOWN | UP |
| 10:15 | null | UP |
| 10:20 | UP | WARNING |
| 10:27 | UP | UP |

If values mean **new state starting at timestamp**, the `checkout` row can be read as:

- 10:00–10:05: `UP`.
- 10:05–10:12: `DEGRADED`.
- 10:12–10:15: `DOWN`.
- 10:15–10:20: **no confirmed state**, because of `null`.
- From 10:20: `UP` recorded, though the **end time** depends on the next record or a verified time bound.

In the sample table, `payment` stays `UP` from 10:00 to 10:20 under the state-change rule and switches to `WARNING` from 10:20 to 10:27.

**Important:** When data consists of **periodic measurement samples** rather than guaranteed state-transition events, two consecutive timestamps do not prove the state was continuously observed at every moment between them. You must design sample age limits and gap policies.

### 4.1. Data Frame Structure

A corresponding data frame can contain:

- Field `Time`, type **time**.
- Field `checkout`, type **string**, containing `UP/DEGRADED/DOWN/null`.
- Field `payment`, type **string**, containing matching states.
- Each field has the same row count and timestamp order.

A data source can return **multiple frames**, or a long-format table may need to be reshaped into wide/series-per-entity via queries or appropriate transformations. Do not assume a `service` column and a `state` column automatically become one timeline row per service in every plugin/version.

### 4.2. Null Differs from State UNKNOWN

| Value | Suggested interpretation | When to use |
|---|---|---|
| `UP` | Evidence exists per the “operational” rule | Confirmed state |
| `DOWN` | Evidence exists per the “unavailable” rule | Confirmed state |
| `DEGRADED` | Service still serves traffic but below defined quality standards | Confirmed state |
| `UNKNOWN` | An explicit **classification of indeterminate** exists | When the pipeline emits a meaningful unknown state |
| `null` / missing sample | No state value at that position | Used to surface gaps needing investigation |

You can emit an **explicit `UNKNOWN` state** in a health monitoring system, provided there is a documented rule and verified timestamp. Do not turn every null into `DOWN` or `UP` with a blanket value mapping; missing data is a distinct kind of evidence.

## 5. Second Data Format: Start Time and End Time Columns

When a system already stores **intervals with start and end** (e.g., maintenance windows or workflow states), you can use a table with **two time columns**.

| Start time (UTC) | End time (UTC) | checkout |
|---|---|---|
| 10:00 | 10:05 | UP |
| 10:05 | 10:12 | DEGRADED |
| 10:12 | 10:15 | DOWN |
| 10:20 | 10:35 | UP |
| 10:35 | 10:40 | MAINTENANCE |

Here, **10:15–10:20 has no record**, so it should appear as a **missing gap** rather than stretching `DOWN` to 10:20. With end-time data, each state's duration is directly defined:

\[
d_i = t_{\text{end},i} - t_{\text{start},i}.
\]

Total `DOWN` duration in the table is 3 minutes; total `DEGRADED` duration is 7 minutes. Yet before calling that “total downtime for the whole day”, check whether the table covers the **entire day** and clips intervals at day boundaries.

### 5.1. Inspecting Interval Data Before Plotting

- **Start < End** for every positive-length interval; no end earlier than start.
- No **conflicting overlapping intervals** for the same entity if the system can only be in one state at a time.
- Clear rule when two adjacent intervals share the same state: allowed to merge, or kept separate because they represent two distinct operational sessions?
- Timestamps have consistent timezone or standard format.
- Intervals crossing the edges of the **dashboard time range** are clipped and displayed properly rather than inflating totals beyond the report window.
- A final interval with unknown end time is **not automatically assumed** to persist until now unless governed by a verified rule.

If a workflow permits **multiple concurrent states**, do not force them into one mutually exclusive row without defining precedence. You may need one row per state stream or separate layers/series.

### 5.2. Long-Format Event Tables May Need Conversion

Suppose the source is:

| entity | event_time | new_state |
|---|---|---|
| checkout | 10:00 | UP |
| payment | 10:00 | UP |
| checkout | 10:05 | DEGRADED |
| checkout | 10:12 | DOWN |
| payment | 10:20 | WARNING |

This is an **event log**, not a two-column start–end table. To build proper intervals, **sort by entity/time and fetch the timestamp of the next transition** (e.g., SQL window function `LEAD()`) or use a stateful pipeline.

If the data source returns a long table, check whether Grafana needs **pivot/partition/transformations** to produce one field per entity. Do not assume `Join by field` on timestamp will align properly when entities change state at different timestamps.

## 6. SQL Example: From State-Transition Events to Intervals

The example below is **illustrative PostgreSQL SQL, independent of production tables**, so you can inspect `LEAD()`. All timestamps are UTC. This is simulated single-entity data, not a live telemetry source.

```sql
WITH state_changes AS (
  SELECT *
  FROM (
    VALUES
      (TIMESTAMPTZ '2026-12-08 03:00:00+00', 'UP'),
      (TIMESTAMPTZ '2026-12-08 03:05:00+00', 'DEGRADED'),
      (TIMESTAMPTZ '2026-12-08 03:12:00+00', 'DOWN'),
      (TIMESTAMPTZ '2026-12-08 03:15:00+00', 'UNKNOWN'),
      (TIMESTAMPTZ '2026-12-08 03:20:00+00', 'UP')
  ) AS t(changed_at, state)
),
intervals AS (
  SELECT
    changed_at AS start_time,
    LEAD(changed_at) OVER (ORDER BY changed_at) AS end_time,
    state
  FROM state_changes
)
SELECT
  start_time AS "Start time",
  end_time AS "End time",
  state AS "checkout"
FROM intervals
WHERE end_time IS NOT NULL
ORDER BY start_time;
```

The output consists of four intervals with defined start and end:

| Start | End | checkout |
|---|---|---|
| 03:00 | 03:05 | UP |
| 03:05 | 03:12 | DEGRADED |
| 03:12 | 03:15 | DOWN |
| 03:15 | 03:20 | UNKNOWN |

The interval starting at 03:20 **is excluded** because its end time is unknown; dropping it is a transparent choice in this example, not a mandatory requirement of State timeline. In real operations, you can handle the final state under a policy like **“valid until the most recent confirmed checkpoint”**, provided you know whether the source guarantees no dropped transitions.

### 6.1. Multi-Entity Data: Using PARTITION BY and Stable Tie-Breakers

For a real table `service_state_changes(entity_id, changed_at, state)`, the logic to compute end time is:

```sql
SELECT
  entity_id,
  changed_at AS start_time,
  LEAD(changed_at) OVER (
    PARTITION BY entity_id
    ORDER BY changed_at
  ) AS end_time,
  state
FROM service_state_changes;
```

Add range filters, timezone handling, and reshaping into suitable fields/frames. If two events for the **same entity** share the exact same timestamp, include a secondary tie-breaker key (e.g., event sequence) or conflict resolution rule; `ORDER BY changed_at` alone does not guarantee transition order on equal timestamps.

**Time-range filter trap:** if you filter out all events before the dashboard start time before running `LEAD()`, the state active at the start of the window can be lost. Usually you must fetch the **last transition before the left boundary**, include transitions inside the window, and clip intervals to the display window. Exact querying depends on database, scale, and data policy.

### 6.2. Distinguishing State Events from Periodic Snapshots

- **State event:** “at 03:05 transitioned to DEGRADED” → reasonable to hold until the next transition if the event log is reliable.
- **Snapshot:** “at 03:05 observed DEGRADED” → confirmed only at that timestamp; holding it until the next snapshot is **an assumption**.
- **Heartbeat/health probe:** “at 03:05 probe succeeded” → does not guarantee all user paths work; when probes are missing, separate **UNKNOWN/NO DATA**.

Responsible State timeline design explicitly discloses the underlying data type and state-extension rule.

## 7. Using Prometheus to Display Observable States

Prometheus fits especially well when status is instrumented as a **numeric gauge** or can be classified via a clear expression. However, it is a **polling/sampling** system, not a comprehensive state-change event log.

### 7.1. Basic Example with `up`

In Grafana Explore, select Prometheus and try a **Range** query:

```promql
up{job="checkout"}
```

Under normal scraping:

- `1`: target scrape **succeeded**.
- `0`: target scrape **failed**, though the target is still monitored.
- **No series**: the target may have disappeared from service discovery, label filters do not match, or no data exists in the time range.

State timeline configuration can use **value mappings**:

| Field value | Display label | Illustrative color | Exact meaning |
|---:|---|---|---|
| 1 | SCRAPE OK | Green | Prometheus successfully scraped the target |
| 0 | SCRAPE FAILED | Red | Prometheus failed to scrape the target |
| null/no data | NO DATA or gap | Neutral/distinct | No corresponding scrape evidence |

The label **SCRAPE OK** is safer than **HEALTHY**, because a successful scrape does not guarantee user transactions succeed. A service can return HTTP 500 on requests while its `/metrics` endpoint still scrapes normally.

### 7.2. Viewing Multiple Targets on One Timeline

An `up{job="checkout"}` query often returns multiple series differing by `instance` or other labels. State timeline can display **each series/target as one row**, depending on data frame shape and display names.

To keep it readable for on-call engineers:

1. Preserve labels distinguishing the targets to track, such as `instance` or `pod`.
2. Use **Display name/field overrides** to name rows from real labels.
3. Do not use `sum(up)` and call it per-target status; a sum hides a failing target while other targets stay up.
4. For **service-wide** status, explicitly define “at least one target up”, “all targets up”, or “enough ready replicas”; these are different criteria.
5. Check the policy when a target disappears from queries—never automatically treat **absence** as 1.

### 7.3. Resolution Can Hide a Brief State Transition

Suppose Prometheus scrapes every 15 seconds, yet a 7-day panel chooses a step of several minutes. State timeline may **miss a short DOWN interval** between evaluation timestamps, depending on the expression and backend response. Conversely, a `1` state can stretch visually due to lookback/staleness or how points are connected.

Check:

- **Scrape interval** of the source.
- **Query step / Min step / Max data points** of the panel.
- **Dashboard time range** and zoom region.
- **Lookback/staleness**, missing-sample gaps, and vanished series.
- **Merge equal consecutive values** and **Connect null values** options.
- Actual data in **Explore** and **Inspect → Data**.

**A stretched band is not a certificate of continuous monitoring.** It is a visual rendering of points/states returned by the query and merge/connect settings.

### 7.4. Deriving State from a Numeric Metric

Suppose a service has a **5xx error rate** metric computed in Prometheus:

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

This query returns **error percentage**, not a native state. If the dashboard needs discrete states, you can define *illustrative* thresholds:

- **OK** when 5xx rate is below **0.5%**.
- **DEGRADED** when from **0.5% to under 2%**.
- **CRITICAL** when **2%** or higher.

In State timeline, when receiving a **numeric time series**, Grafana can use **thresholds** and coloring modes to render discrete state regions. However, to show **clear state labels**, check value mappings/field options and how your version renders values.

**Do not use this query to claim “OK” when the denominator is missing:** zero traffic, missing 5xx series, or missing data can produce empty/undefined responses. If production criteria require health states across multiple SLIs, compute state in a monitoring layer with well-defined rules and explicit missing-data handling.

### 7.5. Incident State Timeline Differs from Alert State Timeline

A CRITICAL band colored by thresholds **does not automatically create an alert rule**. Grafana Alerting has its own evaluation, No Data/Error states, pending periods, notification policies, and permissions. Alert state history records can be displayed in a State timeline when backed by an appropriate data source, but use **real alert state history**—never assume changing a panel color means an alert fired.

## 8. Loki: Turning Transition Logs into State History

Loki stores **timestamped, labeled log lines**. If an application emits a log every time a state machine changes state, that is a very useful source for building a timeline. However, ordinary logs like “request timeout” are **not necessarily service-wide state transitions**.

### 8.1. Structured Event Example

Suppose the application emits JSON lines:

```json
{"event":"state_transition","service":"checkout","from":"UP","to":"DEGRADED","time":"2026-12-08T03:05:00Z"}
{"event":"state_transition","service":"checkout","from":"DEGRADED","to":"DOWN","time":"2026-12-08T03:12:00Z"}
{"event":"state_transition","service":"checkout","from":"DOWN","to":"UP","time":"2026-12-08T03:20:00Z"}
```

In Loki Explore, an **illustrative** query can locate recorded events:

```logql
{service_name="checkout"} | json | event="state_transition"
```

Note: label `service_name`, JSON field `event`, and schema `to` are valid only if the pipeline actually ingested them that way. The LogQL above **finds event lines**; it does not automatically calculate end times, pivot multiple services, or transform a log stream into the interval table required by State timeline.

### 8.2. Proper Pipeline to Build Timelines from Events

```mermaid
flowchart LR
    A["Application emits state_transition"] --> B["Collector / Loki"]
    B --> C["LogQL: match events by entity & time"]
    C --> D["Parse timestamp, entity, new_state"]
    D --> E["Sort + determine next event / end time"]
    E --> F["Valid interval table/frames"]
    F --> G["Grafana State timeline"]
    G --> H["Data link: view logs & traces around transition"]
```

The **events → intervals** step can happen in another query backend, in a normalization pipeline, or via transformations when your version/plugin actually supports it. Do not assume any raw LogQL query suffices to build continuous intervals from an event log.

**Traps to address:**

- **Missing the transition prior to the left boundary** leaves the initial state in the window unknown.
- **Late or out-of-order events** cause negative or overlapping intervals.
- Duplicate events emitted by collectors create 0-second or redundant transitions.
- Differences between **event time** in JSON and the timestamp stored by Loki.
- A dropped log event stretches the previous state erroneously until a later transition.
- No guarantee that a single request error puts the entire service into `DOWN`.

### 8.3. Do Not Infer Continuity from “No Error Logs”

The query:

```logql
{service_name="checkout"} |= "error"
```

returns only **log lines matching the keyword**, not proof that the service stayed UP between two error lines. Lack of error logs can be normal, or it can mean the collector disconnected or logs exceeded retention.

If the goal is **error log occurrence rate**, use a LogQL metric query like `rate()` or `count_over_time()` with a **Time series**. Classify into continuous states only with explicit window, condition, and confidence rules.

## 9. Tempo: Traces and Spans Are Not Automatically Continuous Service States

Tempo stores individual request traces; spans have start/end times, duration, name, and attributes. Temporally, each span is also **an interval**. However, **the meaning of a span interval differs from a service state interval**.

Example:

```text
Trace 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout POST /pay     [---------------- 420 ms ----------------]
  inventory reserve      [--- 45 ms ---]
  payment authorize            [----------- 260 ms -----------]
    db query                         [-- 35 ms --]
```

If the goal is **“where was this request slow?”**, **Trace view** preserves parent–child relationships and span context. Plotting those spans on a State timeline as a service `UP` state is unfounded.

Reasons:

- Traces may be **sampled**, not covering every request.
- One request spans multiple operations and services; there is no concept of a single global system state per millisecond.
- A span status `ERROR` does not mean the service is DOWN for all concurrent requests.
- Retention/tenant and instrumentation differences create gaps completely unrelated to outages.

If you need a **State timeline of rollouts, deployments, or trace-derived health**, produce/collect a **well-defined metric or state event** from a compatible pipeline, state sampling and limits, and verify completeness. Linking from a `DEGRADED` band to **Loki logs and Tempo traces** to inspect concrete requests is usually far more useful than forcing spans into service states.

## 10. Key State Timeline Options in Grafana

In the panel editor, select **State timeline** and check the options supported by your running version. Menu names and capabilities can differ across versions, data sources, and plugins.

### 10.1. Merge Equal Consecutive Values

When **Merge equal consecutive values** is enabled, identical consecutive states can be merged into one continuous band. Example:

| Time | checkout |
|---|---|
| 10:00 | UP |
| 10:01 | UP |
| 10:02 | UP |
| 10:03 | DOWN |

Expected output:

- 10:00–10:03: one **UP** region.
- From 10:03: **DOWN** region until a known boundary.

**Benefit:** compact timeline, easy to read state durations.

**Risk:** viewers lose direct visibility into how many samples/heartbeats corroborated that UP region. When check count matters, add **Status history, Table, sample-count metrics, or a data quality panel**. Merging equal values is a display option, not a substitute for verifying backend continuity.

### 10.2. Show Values and Readability

**Show values** usually offers options like Auto/Always/Never:

- **Auto:** displays labels when regions are wide enough.
- **Always:** attempts to show labels inside every region, which can clutter or clip during frequent transitions.
- **Never:** hides text inside bands; relies on clear legend, tooltips, and mappings.

When investigating a few-second error on a multi-day timeline, text inside the band may disappear because the region is too narrow. Use **time-range zoom and hover tooltips** to inspect—never treat unlabeled bands as stateless.

### 10.3. Row Height, Page Size, and Entity Ordering

- **Row height:** adjusts band thickness relative to row height.
- **Page size/pagination:** may limit how many series/rows render per page.
- **Display name:** makes entity names readable, e.g., `checkout / prod / pod-a`.
- **Field overrides:** applies colors/labels to specific fields or series groups.
- **Legend/tooltip:** presents state labels, colors, and raw values per UI capabilities.

A panel with 300 pods quickly becomes unreadable. Group/filter by service, cluster, namespace, owner, or use **drill-down**. Note: when pagination is active, **one page does not contain all entities**; never conclude “no pod is DOWN” simply because DOWN rows sit on another page or were filtered out.

### 10.4. Connect Null Values and Disconnect Values

**Connect null values** may allow never connecting, always connecting, or connecting gaps shorter than a threshold; **Disconnect values** may break bands based on time-gap rules, depending on version.

This group of settings has **major impact on timeline trustworthiness**:

| Setting | Visual result | Risk |
|---|---|---|
| **Do not connect null** | Missing intervals remain visible | Easy to spot lost data, requires explaining why |
| **Always connect null** | A band stretches across missing intervals | Can create the illusion of continuously verified state |
| **Connect null with time threshold** | Fills only short gaps per rule | Must justify why short gaps may be ignored |
| **Disconnect by time interval** | Breaks the band when interruption exceeds limit | Useful for periodic polling, requires verifying threshold |

**Operational recommendation:** for health/availability, **keep missing intervals visible** or enforce a strict freshness/TTL policy. Never pick “Always connect” just to make a panel look neat, as it can hide telemetry pipeline outages.

### 10.5. Value Mappings, Thresholds, and Color Scheme

States can be **strings, numbers, or booleans**:

- String `UP` → display “Operational”, green.
- String `DEGRADED` → “Degraded”, orange.
- String `DOWN` → “Unavailable”, red.
- Number `1`/`0` → “Scrape OK”/“Scrape failed” for Prometheus `up`.
- Boolean `true`/`false` → map according to **actual field semantics**, never assuming true means healthy.

Configuration mechanisms:

1. **Value mappings:** map exact values, ranges, regex, or special values to labels/colors where supported by the UI.
2. **Thresholds:** turn numeric value ranges into distinct colored bands/levels.
3. **Color scheme:** defines how the panel derives colors (from mappings, palettes, or thresholds per version).
4. **Field overrides:** customize specific entities/series when states carry different meanings.

**Never rely on color alone.** Include labels, tooltips, or legends, and use consistent colors for each state across the entire dashboard. When using thresholds to derive `OK/DEGRADED/CRITICAL` from numeric metrics, document thresholds, calculation windows, and No Data behavior.

### 10.6. Example Health State Mapping

| Raw state | Display text | Illustrative color | Condition |
|---|---|---|---|
| `UP` | Operational | Green | Confirmed by state event/metric |
| `DEGRADED` | Degraded | Orange | Per defined quality criteria |
| `DOWN` | Unavailable | Red | Per explicit health/availability check |
| `MAINTENANCE` | Maintenance | Blue or purple | Per official maintenance schedule/process |
| `UNKNOWN` | Unknown | Gray | Insufficient evidence to conclude |
| `null` | Missing interval | Gap/distinct style | Never auto-mapped to UP |

Colors above are **illustrative conventions**; follow your organization's existing design/color standards. A state turning red in a panel **does not automatically send alerts**; Alerting is configured separately.

## 11. Data Errors That Produce Plausible-Looking Wrong Timelines

### 11.1. Confusing Two Samples with a Guaranteed Interval

If Prometheus scrapes at 10:00 and 10:10 both return `up=1` yet **all scrapes between them failed/dropped**, connecting them into a 10-minute green band hides an unobserved gap.

**Check:** scrape interval, series count, timestamp spacing, staleness, Connect null values, and dashboard variables. Never report “continuously UP for 10 minutes” when only two samples were confirmed.

### 11.2. Missing Initial State at Window Start

When viewing 10:00–11:00, the last transition before the left edge may have occurred at 09:45. If the query fetches only transitions with timestamps **after 10:00**, the timeline may appear blank from 10:00–10:20 even though a state was already active.

**Solution:** for event-sourced states, retrieve the **latest transition before the left boundary** cleanly and clip intervals to the time range; never extend an old event indefinitely without evidence it still holds.

### 11.3. Late, Duplicate, or Out-of-Order Events

- **Out of order:** ingest time differs from event time; sort by event time and tie-breaker key.
- **Duplicate events:** one transition recorded twice creates 0-second segments or extra bands.
- **Overlapping intervals:** two conflicting states on the same entity require precedence rules.
- **Missing transition:** the prior band extends too long, invisible by color alone.
- **Clock skew:** hosts recording skewed timestamps misalign service and deployment states.

Avoid using `Join by field` to merge two asynchronous series and filling `null` with stale states without a verified rule.

### 11.4. One Entity Having Multiple Status Definitions

A service may have:

- Kubernetes pod readiness.
- Prometheus scrape status.
- External synthetic HTTP probe.
- Real-request error ratio.
- Circuit breaker state.

These signals are not interchangeable. If a row named `checkout health` is built from `up`, label it **“scrape status”**; if built from a real SLI, document formula and scope. Mixing sources without priority rules yields unexplainable states.

### 11.5. Clipping Intervals at Time Range Boundaries

A `DOWN` interval that began before the dashboard window may display only the portion intersecting the viewed window. **Band length on the panel** then equals duration **within the window**, not necessarily the **entire incident duration**.

To report MTTR/downtime, inspect exact event/interval timestamps, measurement scope, maintenance policy, completeness, and clipping rules. Do not eyeball exact minutes from pixel widths when raw timestamps exist.

## 12. Verifying with Explore and Inspect When State Timeline Misbehaves

A debugging workflow should trace from query output to rendering behavior.

### Step 1 — Confirm the Question and State Definition

Before opening the editor, write down:

- **Which entity** is being tracked?
- What does each state mean and who/what determines it?
- Are these **transition events** or **periodic snapshots/probes**?
- How should missing data appear?
- Do on-call engineers need **continuous duration**, transition count, or state distribution?

Without these answers, the same chart can produce conflicting interpretations.

### Step 2 — Check the Raw Query in Explore

For Prometheus, start with:

```promql
up{job="checkout"}
```

Select a range query and a time range with data. For Loki, query event logs with structured fields; for Tempo, inspect a specific trace only as corroborating evidence, never as a health log.

Check:

- Does the query error? Are data source and tenant right?
- Are timestamps and entity labels real?
- Are there null points or missing samples?
- Is the window wide enough to observe a transition?

### Step 3 — Inspect → Query / Query Inspector

In the panel, open **Inspect → Query** or your version's equivalent and compare with Explore:

- Ref IDs, data source UID, query text.
- Post-interpolation macros/variables (if shown), e.g., `$service`.
- Time range, query mode, step/interval, and max data points.
- Response, errors, execution time.
- Series count or labels filtered out.

A Range query over 1 hour differs from a current Instant query. If the dashboard uses a `$service` variable while Explore uses a hardcoded label, they are not equivalent tests.

### Step 4 — Inspect → Data and Check Transformations

Inspect the **actual data frames passed to the visualization**:

1. Is there a valid **time** field?
2. Is there a **state value** of type string/number/boolean?
3. Is there an **End time** column; are start/end valid?
4. Which rows/fields are null?
5. Are entities split cleanly into series/rows?
6. Are timestamps sorted and in the same timezone?
7. Did transformations drop fields or duplicate rows?

If the source returns a long table with `entity, timestamp, state`, check **Partition by values / pivot** transformations or compatible reshaping; never assume table data sources generate timelines automatically.

### Step 5 — Compare the Chart Against an Interval Table

Use **Table** or raw query output to build a check table:

| Entity | Start | End | State | Expected duration |
|---|---|---|---|---|
| checkout | 10:00 | 10:05 | UP | 5 minutes |
| checkout | 10:05 | 10:12 | DEGRADED | 7 minutes |
| checkout | 10:12 | 10:15 | DOWN | 3 minutes |

Compare boundaries and colored bands against the table. If a `DOWN` band extends to 10:20 even though the table ends at 10:15, inspect End time fields, null handling, and Connect null values.

### Step 6 — Test Display Options Methodically

- Toggle **Merge equal consecutive values** to see what the panel merges.
- Change **Connect null values** to check whether gaps were hidden; set it per policy.
- Widen the time range or zoom into a brief transition.
- Inspect **value mappings**, thresholds, and color scheme.
- Read tooltips at start/end boundaries rather than relying on color alone.
- Test switching between absolute and relative time ranges.

Change only one configuration group at a time to isolate effects.

## 13. Example Checkout Incident Investigation Dashboard

Suppose between 10:00 and 10:40 the following occurred:

- `checkout` transitioned `UP → DEGRADED` at 10:05, `DEGRADED → DOWN` at 10:12, and returned `UP` at 10:20.
- `payment` stayed `UP` until 10:14, then switched to `WARNING`.
- Prometheus showed 5xx error ratio rising during the same period.
- Loki recorded `payment gateway timeout` at 10:11 with a `trace_id`.
- Tempo retained an error trace for that request.

Suggested layout:

```mermaid
flowchart TB
    D["Dashboard: Checkout incident"] --> S["State timeline:\nservice state by interval"]
    D --> M["Time series:\nRPS, error ratio, p95 latency"]
    D --> T["Table:\ntransitions and duration"]
    S --> L["Loki Explore:\nlogs around transition"]
    M --> L
    L --> R["Tempo Trace:\nspecific request"]
```

How to read:

1. **State timeline** shows the service was classified DOWN from 10:12 to 10:20 (when corroborated by state event data).
2. **Time series** measures error ratio and latency rather than inferring error severity from state name/color.
3. **Table** verifies event time, end time, and the 8-minute DOWN interval duration when data is complete.
4. **Loki/Tempo** locates related traces/logs without assuming one timeout log or one error trace is the sole cause.
5. During missing-telemetry gaps, State timeline must show **UNKNOWN/gap** per policy instead of drawing a green bridge across it.

### 13.1. Data Links and Variables

- Pass `service`, `environment`, `namespace`, and time range to Explore/Loki using real label names.
- Prometheus may use `service` while Loki uses `service_name` and Tempo uses `resource.service.name`; **map explicitly** rather than expecting Grafana to guess.
- Links to a trace ID work only while the trace remains within retention and the user holds permissions.
- When linking from a state band, narrow the time range around the transition/interval with reasonable padding to capture logs before and after.
- Never embed tokens/credentials in link URLs or dashboard JSON.

### 13.2. Access Permissions and Provisioning

State timeline config is part of the dashboard/panel. When deploying to operations:

- Verify folder/dashboard permissions, data source query permissions, and tenants.
- If dashboards are managed via **provisioning/GitOps**, store queries, transformations, value mappings, thresholds, color schemes, UIDs, and panel links in the authoritative config source.
- Re-test after deployment: did entity names change due to new labels? Is the data source UID valid? Were mappings or null policies lost?
- Document state definitions and rule owners. If state semantics change, review with target users rather than just changing colors.
- A red `DOWN` band **does not create an alert rule**; if notifications are required, configure Grafana Alerting separately with explicit No Data/Error policies.

## 14. Lab Exercise: Building a State Timeline and Verifying State Intervals

### Prerequisites

Grafana and at least one valid data source. Part A can use a state table from a compatible SQL source or a test source producing time + string state data frames; Part B uses Prometheus; Part C uses Loki/Tempo if available. Never alter production data to stage incidents.

### Part A — Building a Timeline from Known State Events

1. Prepare a table of state transitions for `checkout`: 10:00 UP, 10:05 DEGRADED, 10:12 DOWN, 10:15 UNKNOWN, 10:20 UP.
2. Format it as a table with **Time and state**, or **Start time/End time and state**, per State timeline's supported input.
3. In **Explore**, run the source query and inspect the table and field types.
4. Create a **State timeline** panel titled “Checkout service state — observed transitions”.
5. Configure value mappings, colors, and Show values; verify 10:05–10:12 spans **7 minutes** and 10:12–10:15 spans **3 minutes**.
6. Toggle **Merge equal consecutive values** by adding consecutive UP records in test data; observe how band count changes.
7. Introduce a null interval or explicit gap from 10:15–10:20; verify Connect null values settings and explain why that interval cannot automatically be labeled UP or DOWN.
8. Open **Inspect → Data**, cross-check against the source table, and verify start/end and labels.

**Note:** if using the SQL query from section 6, the final interval without an end time was excluded in the example, so either supply a **justified** end time or state the unobserved portion explicitly. Never fill `NOW()` blindly and label it verified downtime.

### Part B — Using Prometheus to Check Scrape Status

1. In Explore, choose Prometheus and run `up{job="checkout"}` after adjusting `job` for your real environment.
2. Build a State timeline for the series/instances, mapping **1 = SCRAPE OK**, **0 = SCRAPE FAILED**.
3. Record scrape interval and query step. Observe continuous regions and 1/0 transitions.
4. Test a time range with sparse data or a vanished target (if present in lab); compare Inspect/Data output with how the panel renders.
5. Explain why `SCRAPE OK` does not guarantee low HTTP 5xx rates, and why losing a series is not `UP`.
6. If service metrics and permissions allow, test threshold-based states on error ratio using an illustrative definition; test zero traffic / No Data behavior.

### Part C — From Loki Events to State, Using Tempo to Investigate

1. If an app logs `state_transition` events, search Loki with matching LogQL and check timestamps/fields.
2. Document requirements for ordering and computing end time, noting why the transition prior to the left boundary must be fetched.
3. If an existing pipeline/table returns intervals, plot it in State timeline and compare against log events.
4. If logs contain a valid trace ID, open the trace in Tempo to inspect the request.
5. Explain why trace spans are not service-wide health intervals, especially under sampling.

### Part D — On-Call Testing and Saving the Dashboard

1. Place **two or three entities** in the same panel, confirming rows and colors are not mixed up.
2. Switch service/environment variables and verify row names, time range, and transformations.
3. Compare **State timeline** with **Status history** on the exact same data when supported; describe the difference between merging consecutive values and per-sample cells.
4. Configure a data link/drill-down from State timeline to Explore/logs/traces per granted permissions.
5. **Save** the dashboard and reload; verify queries, mappings, null policy, field overrides, and data links persisted.
6. If provisioning is used, confirm deployed config preserves behavior and target users can view it.

### Acceptance Worksheet

| Code | Passing criterion |
|---|---|
| **AC-01** | Distinguishes State timeline (duration bands) from Status history (individual samples/cells) |
| **AC-02** | Recognizes both Time + states and Start/End + states formats with valid field types |
| **AC-03** | Reads exact boundaries and durations of at least two intervals with defined end times |
| **AC-04** | Explains when Merge equal consecutive values helps and when it hides sample density |
| **AC-05** | Verifies null, unknown, missing series, and query errors are not turned into false “UP” |
| **AC-06** | Value mappings and colors match real state definitions, without assuming true/1 always means healthy |
| **AC-07** | When using Prometheus `up`, states accurately that it is scrape status rather than user availability |
| **AC-08** | When using Loki/Tempo, separates event logs and spans from proven state intervals |
| **AC-09** | Verifies Query inspector, Inspect → Data, time range, labels, and transformations |
| **AC-10** | After Save/readback, dashboard retains mappings, gaps, overrides, links, and proper viewer permissions |

## 15. Pre-Handoff State Timeline Checklist

- [ ] Each row represents **one entity/subject** with a clear name.
- [ ] Each state's definition and **state source** are documented in panel description or runbook.
- [ ] Verified whether data consists of **transition events** or **periodic snapshots/probes**.
- [ ] Table contains real timestamps, explicit timezone, and valid state field types.
- [ ] For intervals, every Start/End is ordered properly without conflicting overlaps, and time-range boundaries are clipped sensibly.
- [ ] Policies exist for **initial window state, open-ended final state, and UNKNOWN state**.
- [ ] **null/No Data** is distinguished from UP/DOWN; missing samples are not bridged indefinitely.
- [ ] **Merge equal consecutive values** is enabled intentionally; long bands are not cited as proof of probe count.
- [ ] Tested **Connect null values/Disconnect values** against actual cadence and data.
- [ ] **Value mappings/thresholds/colors** are clear, consistent, and never rely on color alone.
- [ ] Short bands remain inspectable via **zoom and tooltips**, without Show values cluttering text.
- [ ] When many entities exist, verified **pagination/filters** do not hide critical rows.
- [ ] Cross-checked at least one transition with **Explore, Query inspector, Inspect → Data**.
- [ ] With Loki/Tempo, log lines/spans are not labeled as continuous service states unless explicitly modeled.
- [ ] Links to metrics/logs/traces preserve service/time range and leak no secrets.
- [ ] Saved dashboard, reloaded, and verified **permissions, data source UIDs, and provisioning**.

## 16. Self-Check Questions

1. What does band length on a State timeline represent? Is it metric magnitude?
2. Why does State timeline suit `UP → DEGRADED → DOWN` better than Time series when the goal is state persistence duration?
3. How do Start time and End time columns differ from a table with only state-change timestamps?
4. When the final event in a range has no subsequent event, can we assert that state lasted until now?
5. Why do you need the transition **prior to the left boundary** when querying an event log over a time range?
6. What is the difference between an explicit `UNKNOWN` value and a `null` field?
7. Does Merge equal consecutive values alter raw data or only how state regions are displayed?
8. When does Status history reveal sampling density better than State timeline?
9. Why should Prometheus `up=1` be labeled “scrape OK” rather than defaulting to “service healthy”?
10. If a target disappears from service discovery, is missing `up` equivalent to `up=0`?
11. When Loki logs contain `state_transition` events, what step is needed to convert events into intervals with end times?
12. Why isn't a Tempo span with start/end automatically a service health state?
13. What happens when Connect null values is always enabled across a prolonged telemetry collection outage?
14. When two events for the same entity share a timestamp, what extra condition is needed to determine which state takes effect?
15. Why might an 8-minute DOWN band in the current window not equal the downtime of the entire incident?
16. Does a red band in State timeline automatically create a Grafana Alerting rule?
17. If a dashboard uses variables and provisioning, which properties must be read back after deployment?

## Key Takeaways

**State timeline excels when data represents discrete states lasting over time**, with clear entities, start/end intervals, or state-transition timestamp sequences. Grafana can merge adjacent equal states to render a continuous band; that helps visualize **persistence intervals**, yet **does not automatically prove source data is continuous and complete**.

Verify end to end: **state source → query → data frames/intervals → transformations → value mappings/thresholds → State timeline**. Keep boundaries, nulls, and UNKNOWN transparent; cross-check **Prometheus metrics, Loki events, and Tempo traces** during investigations. A strong timeline tells on-call engineers **which state, from when, until when, and backed by what evidence**—not just a strip of color.

## References

- [Grafana Docs — State timeline](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/state-timeline/): single/two-time-column data formats; merging, null handling, labels, thresholds, and panel configuration.
- [Grafana Labs — Read states over time](https://grafana.com/docs/learning-paths/explore-distribution-and-status-over-time/read-states-over-time/): distinguishing how to read State timeline and Status history.
