# Limiting Line Counts and Choosing Refresh or Live Tail

## Lesson Objectives

An on-call engineer opens Explore to investigate errors in `checkout-api`. Loki returns a huge volume of log lines over 30 minutes, yet the UI shows only a subset. The user raises **Line limit** from 1,000 to 10,000, enables refresh every 5 seconds, and still cannot be sure they are seeing enough data. Next, they turn on **Live tail** and watch new logs stream continuously, yet lines emitted before they started tailing never appear.

Those three controls solve three different problems:

- **Line limit / Max lines:** caps how many log entries are returned or displayed in a single query.
- **Refresh:** re-runs the query over the current time range to update results.
- **Live tail:** receives newly ingested log entries in real time or near real time, when supported by the data source and Grafana.

They do not substitute for each other. Raising line limit does not extend retention; fast refresh does not guarantee a lightweight query; Live tail does not automatically reload all history.

This lesson belongs to the **Logs Visualization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module teaches designing Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Distinguish **line limit, time range, query direction, refresh interval, retention, and ingestion**.
2. Explain why a query may return fewer lines than actually exist within the time range.
3. Choose **backward/newest first** or **forward/oldest first** ordering based on investigation goals.
4. Use sensible Line limits in Grafana Explore and Logs panels, per Grafana version/data source capabilities.
5. Distinguish **manual refresh, dashboard auto-refresh, and Live tail**.
6. Use Live tail to monitor incoming logs, understand late-start limitations, pause/resume, and switch back to historical queries.
7. Optimize LogQL with label selectors and line filters before more expensive parsers.
8. Evaluate how time range, line count, log line size, stream count, and cardinality affect performance.
9. Diagnose query truncation in Grafana, Loki/backend, proxies, or tenant permissions.
10. Design readable log dashboards with appropriate freshness, accurate filters, and drill-down paths to metrics/traces.

> **Principle:** Decide whether you need **how much history**, **how many lines per response**, or **newly arriving logs**. Pick the right mechanism before raising limits or shrinking refresh intervals.

---

## 1. Four Concepts to Keep Separate

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Time range** | Which time interval to search logs in? | Last 15 minutes |
| **Line limit** | At most how many log entries should one query return? | 2,000 lines |
| **Direction/order** | Prioritize older logs first or newer logs first? | Backward/newest first |
| **Refresh** | When to re-run the query over the selected range? | Every 30 seconds |
| **Live tail** | Can new logs be received as soon as they are ingested? | Stream incoming logs in Explore |
| **Retention** | How long does the backend retain historical logs? | 14 days |
| **Ingestion** | How are logs collected and written to the backend? | Agent → Loki |
| **Query timeout/limits** | How far do backend/proxies allow queries to run and return data? | Timeout or max entries per query |

### 1.1. Example

A Loki query in a dashboard has:

```text
Time range:  Last 1 hour
Line limit:  2,000
Direction:   Backward
Refresh:     Every 30 seconds
```

This means Grafana requests data over one hour, caps the query result at the configured limit, prioritizes newer logs, and re-runs the query on the refresh cadence. It **does not mean** Loki only stores 2,000 lines, nor does it mean the query continuously streams logs.

If there are 50,000 log lines in one hour, a user cannot conclude the remaining 48,000 lines do not exist just because the UI shows 2,000 lines.

### 1.2. Historical Query and Live Tail Flow Diagram

```mermaid
flowchart TD
  A["Application / Agent / Collector"] --> B["Loki ingestion and storage"]
  B --> C["Query range<br/>time range + LogQL + direction + limit"]
  C --> D["Grafana Explore / Logs panel"]
  D --> E["User views, filters, opens log details"]
  B --> F["Live tail endpoint / stream"]
  F --> G["Grafana Explore Live tail"]
  G --> H["New logs pushed to the UI"]
  I["Dashboard refresh"] --> C
  J["Line limit"] --> C
  K["Retention"] --> B
```

**Refresh** repeats the query range path; **Live tail** uses the streaming path when supported. Both still depend on logs being ingested and the user having access permissions.

---

## 2. What Does Line Limit Restrict?

In Grafana, query editors for some data sources provide **Line limit**, **Max lines**, or an equivalent cap. With Loki, the query range API also takes a limit parameter for returned entries. Exact option names and locations may vary across Grafana versions/plugins.

Line limit is a **query result cap**, not:

- A limit on how many logs the application writes.
- A limit on how many lines the Agent collects.
- A retention limit.
- A filter by severity or service.
- A guarantee that the query only scans the limited number of lines.
- A way to ensure no logs are missed across the entire time range.

### 2.1. Line Limit Can Truncate Results

Suppose a service emits 30,000 log entries in 10 minutes and the query uses limit 1,000. The UI displays at most the entries allowed in that request, according to direction and backend semantics.

Users may see a limit/truncation indicator depending on the UI, yet **you should not rely solely on UI notices**. Inspect query options/requests and test a smaller window.

### 2.2. A Low Limit Does Not Automatically Optimize Scanning

If the query:

```logql
{environment="prod"} |= "timeout"
```

must search across huge numbers of streams and a long time interval, lowering the limit may shrink the returned payload and rendered DOM, yet **it does not guarantee a proportional drop in scan/index/backend cost**. Cost also depends on selectors, index, chunks, filters, parallelism, and Loki configuration.

To truly lower cost:

1. Choose specific label selectors.
2. Narrow the time range.
3. Use line filters to drop content early when appropriate.
4. Parse JSON/regex only when needed.
5. Avoid querying large numbers of unrelated streams.
6. Measure via Query inspector and backend metrics.

### 2.3. Excessively High Limits Also Have Costs

Raising line limit from 1,000 to 100,000 can:

- Inflate response payload/network traffic.
- Increase browser memory usage.
- Slow down UI rendering.
- Make filtering, expanding log details, and scrolling sluggish.
- Increase backend query pressure.
- Still fail to cover all data if the server/proxy enforces a lower cap.

Choose limits based on **goal and readability**, not a mindset of “higher is more complete”.

### 2.4. Multiple Layers Can Cap Results

A query can be constrained by:

- Line limit in the Grafana query editor.
- Maximum limits per tenant/data source.
- Max entries per query in Loki.
- Query frontend/querier limits.
- Reverse proxy/API gateway.
- Execution timeout or response size caps.
- Pagination/streaming mechanisms if supported by version and API.

Which limit triggers first depends on the request path. **Raising the limit in Grafana cannot bypass a server limit**; raising server limits should also wait until queries are optimized and resources are evaluated.

---

## 3. Line Limit, Line Count, and Log Stream Count

Loki organizes logs into **streams**, typically identified by label sets. A single query can select many streams and merge entries by timestamp/direction.

Example:

```text
{environment="prod", service="checkout-api"}
  ├── pod=checkout-7d9a
  ├── pod=checkout-9f2c
  └── pod=checkout-a13e
```

Three pods can emit thousands of entries in the same window. Line limit applies per query/backend semantics, and should not be assumed to grant each pod an equal fixed quota.

### 3.1. Do Not Confuse Stream Count with Line Count

- **Stream:** a sequence of logs sharing the same label set.
- **Entry/line:** a single log record inside a stream.
- **Log line text:** the line content.
- **Structured metadata/parsed fields:** metadata or fields extracted from content.

A query selecting 100 streams does not mean it returns only 100 lines. Each stream can hold many entries.

### 3.2. Label Cardinality Can Make Queries Heavy

Do not create Loki index labels out of every unique value such as `request_id`, `trace_id`, or URL paths containing IDs. High cardinality can dramatically inflate the index and stream count.

Typically, suitable labels are dimensions with bounded value sets such as:

```text
environment
cluster
namespace
service
container
region
level (if standardized)
```

High-cardinality identifiers may fit better in **structured metadata** or log content, depending on Loki architecture and version. When searching for a trace ID, parse/lookup at query time rather than turning every trace ID into an index label.

### 3.3. Specific Selectors Before Text Filtering

Broad query:

```logql
{} |= "timeout"
```

Query with selector:

```logql
{environment="prod", service="checkout-api"} |= "timeout"
```

If label names/values exist as shown, the second selector generally narrows streams directly from the index. Do not copy assumed label names; inspect real labels in Explore.

---

## 4. Choosing Backward or Forward

For Loki range queries, direction controls how log entries are prioritized:

- **Backward:** prioritizes newer entries first (newest first).
- **Forward:** prioritizes older entries first (oldest first).

Display names in Grafana may be **Backward/Forward**, **Descending/Ascending**, or **Sort order** depending on UI and version. Verify the setting in the query editor/Logs panel.

### 4.1. When to Use Backward

Suitable when:

- Investigating a failure that just occurred.
- Wanting to see the latest logs immediately.
- Viewing Last 15 minutes.
- Checking what the service is logging right now.
- Line limit is likely to truncate results and newer data should be prioritized.

Example: an alert just fired and you need the latest 500 lines from `checkout-api`.

### 4.2. When to Use Forward

Suitable when:

- Reconstructing a sequence of events chronologically.
- Investigating a deployment from before to after.
- Reading a transaction's logs along a timeline.
- Inspecting the initial error followed by retries/recovery.
- Using a historical absolute time range and wanting to start from the earliest moment.

Example: pick 13:55–14:15 and read deployment, startup, health checks, initial error, and rollback in order.

### 4.3. Direction and Sorting in the UI

Differences can exist between:

- Direction sent to the data source.
- Query result order.
- How the Logs panel sorts/displays entries.

If switching to Forward still leaves the newest at the top in the UI, inspect panel sort order, query options, and the data frame. Do not conclude the backend ignored direction merely from scroll position.

### 4.4. Limit Combined with Direction

When results exceed the limit, direction determines **which end of the window is prioritized** per backend semantics. For example, backward prioritizes newer entries; forward prioritizes older entries.

Thus, the same query/time range/limit with a flipped direction can display two completely different entry sets. This behavior must be anticipated during investigations.

### 4.5. Do Not Use Direction to Change the Time Range

Backward does not mean “only fetch the last 5 minutes”; forward does not mean “search from day one of retention”. Both remain bounded by the selected time range.

---

## 5. Narrow the Time Range Before Raising the Limit

### 5.1. Scoping by Goal

| Goal | Suggested Initial Time Range | Reading Strategy |
| --- | --- | --- |
| Check a brand-new error | Last 5–15 minutes | Backward, moderate line limit |
| Investigate an alert spike | Window around the alert time | Forward to build a timeline |
| Monitor a deployment | From pre-deploy to post-deploy | Forward, filter service/version |
| Compare multiple failures | Last 6–24 hours or absolute window | Split by event |
| Inspect a historical incident | Absolute range within retention | Scope query by service/labels |
| Watch incoming logs | Live tail | Stream new entries, does not replace history |

These intervals are only starting points. Choose a time range matching system latency and retention.

### 5.2. Relative and Absolute Time Ranges

A **Relative range** like Last 15 minutes slides forward with the current time. When the dashboard refreshes, the window shifts forward as well.

An **Absolute range** like 13:55–14:15 on 2026-12-08 keeps both endpoints fixed. On refresh, the query re-runs over the exact same interval; late-ingested data can appear, but the window itself does not slide.

### 5.3. Timezone and Event Timestamp

A log with timestamp:

```text
2026-12-08T06:58:00Z
```

displays as 13:58 in UTC+07. If an on-call engineer picks an absolute range in local time but accidentally enters UTC, the query may return empty or be shifted by seven hours.

Verify:

- Original log timestamp.
- Dashboard/user timezone.
- Which instant the time picker represents.
- Whether the Loki entry timestamp is event time or ingest time.
- Whether the collector parses timestamps properly.

### 5.4. Retention Differs from the Time Picker

If Loki retains data for only 14 days, choosing Last 30 days cannot recover expired logs. A larger line limit will not help either.

Check retention in backend/object storage and tenant policy. Do not infer retention simply from a dashboard returning 1,000 lines.

---

## 6. Manual and Automatic Dashboard Refresh

### 6.1. Manual Refresh

Clicking **Refresh** on a dashboard re-runs queries with the current time range and variables. This is appropriate when:

- Updates are needed only after changing filters.
- Continuous polling is unnecessary.
- Inspecting a fixed historical interval.
- Controlling query load during an investigation.

### 6.2. Dashboard Auto-Refresh

Dashboards can be configured with a refresh interval, such as:

```text
5s, 10s, 30s, 1m, 5m
```

Available intervals depend on Grafana configuration and dashboard settings. Very short intervals can trigger many concurrent queries, especially on dashboards with numerous panels and long time ranges.

For example, a dashboard has 12 panels refreshing every 5 seconds. If each panel sends one or more queries, the backend receives high repeated request load. Total load must be calculated from actual query counts, concurrent users, caching, and query concurrency—not by looking at a single panel.

### 6.3. Refresh Interval Is Not Ingest Latency

The application writes a log at 14:00, the collector sends at 14:00:03, Loki ingests at 14:00:05, and the dashboard refreshes at 14:00:10. The log appears after the next refresh.

If the collector lags by 2 minutes, refreshing every 5 seconds will not make logs arrive earlier. Measure the pipeline:

```text
event creation
  → collector read
  → network/batch
  → Loki ingest
  → query visibility
  → Grafana refresh
```

### 6.4. Refresh with an Absolute Time Range

A dashboard is viewing absolute 13:00–13:30. Clicking refresh re-runs the same range. To see new logs at 14:00, change the time range or switch to an appropriate relative range.

### 6.5. Refresh with Variables

When a user changes `service` or `environment`, queries may re-run for the new variable depending on dashboard refresh settings. If one variable depends on another, check update ordering and query options to avoid briefly seeing stale results during transitions.

### 6.6. Do Not Auto-Refresh Every Dashboard Continuously

- Historical/management dashboards may not need refreshing every few seconds.
- On-call dashboards may require more frequent updates.
- High-volume log dashboards may need slower refresh and tighter queries.
- Dashboards with heavy queries should use sensible cadences to avoid bursts.

---

## 7. Live Tail in Grafana Explore

**Live tail** is a mode that watches new log entries pushed to the UI in near real time by the data source, when supported by the plugin/backend. With Loki, Grafana Explore can provide a Live tail experience.

### 7.1. When Is Live Tail Useful?

- Watching startup right after a deployment.
- Observing an error being reproduced right now.
- Monitoring new logs during a configuration change.
- Confirming a service is actively emitting logs.
- Watching a rollback or recovery unfold.
- Debugging a fresh request flow with a narrow selector.

Live tail is handy when wanting to see **what is arriving right now**, without repeatedly running wide range queries.

### 7.2. Starting Live Tail

General workflow (button labels vary by Grafana version):

1. Open **Explore**.
2. Select the Loki data source or a source supporting live streaming.
3. Enter a sufficiently narrow LogQL selector.
4. Run a historical query first if needed to confirm the selector.
5. Select **Live** mode or the Live tail button in Explore.
6. Observe newly ingested entries.
7. Pause when needing to read/compare.
8. Resume to continue watching.
9. Stop Live tail when finished to free connections/resources.
10. Switch back to range queries to review history or check before live started.

### 7.3. Live Tail Is Not a Historical Query

If you turn on Live at 14:05, entries ingested at 14:00 **do not automatically appear** just because they belong to the same service. To inspect the past:

- Run a range query with the time picker.
- Pick an absolute range.
- Adjust direction/line limit.
- Only then turn on Live to watch subsequent events.

### 7.4. Live Tail Does Not Guarantee Zero Log Loss

Live visibility depends on:

- Is the collector reading logs?
- Is the pipeline dropping/filtering/rate-limiting?
- Did Loki receive the entry?
- Are tenant/permissions accurate?
- Is the Live endpoint/WebSocket connected?
- Are networks/proxies blocking streaming?
- Does the backend cap tail clients or throughput?

Seeing no new lines in Live tail does not prove the application stopped logging. Check the collector and historical queries independently.

### 7.5. Pause and Resume

Pausing Live tail freezes the UI to read and inspect received logs. Buffering behavior while paused depends on version/implementation; **do not assume all entries emitted during pause are buffered indefinitely**.

To guarantee no time gap is missed, note the time range and run a historical query afterward. Live tail does not replace storage.

### 7.6. Live Tail and Line Limits

Line limits in range queries and streaming behavior in Live tail are two separate mechanisms. Do not assume range-query limits apply identically to the live buffer, or that live streams have zero caps. Check configuration/version and actual UI behavior.

### 7.7. Live Tail Typically Suits Explore

Dashboard Logs panels primarily render query results per dashboard refresh/time range. Live tail is normally provided in **Explore**; do not assume every Logs panel turns into a live stream simply by setting a tiny refresh interval.

---

## 8. Optimize LogQL Before Raising Limits

### 8.1. Start with Label Selectors

Broad example:

```logql
{environment="prod"}
```

Narrower example:

```logql
{environment="prod", service="checkout-api", region="ap-southeast-1"}
```

Use actual labels present on the stream. Specific selectors usually help Loki pick streams from the index more efficiently.

### 8.2. Use Line Filters Before Parsers When Possible

```logql
{environment="prod", service="checkout-api"}
|= "timeout"
| json
| status_code >= 500
```

Meaning:

1. Select streams by labels.
2. Filter text containing `timeout`.
3. Parse JSON for remaining lines.
4. Filter status code numerically.

Line filters can reduce the lines needing parsing. Actual performance still depends on chunk/stream layout and query execution plans.

### 8.3. Avoid Parsing Every Line Unnecessarily

The query:

```logql
{service="checkout-api"}
| json
```

parses fields on every line in scope. If the goal is just finding `"connection reset"`, use a line filter first or parse only when fields are needed.

### 8.4. Use Regex Intentionally

```logql
{service="checkout-api"} |~ "(?i)timeout|deadline exceeded"
```

Regex is flexible but can cost more than a simple line filter. Use `|=` for literal substrings when suitable; use regex when a real pattern is required.

### 8.5. Do Not Make Every Field an Index Label

Do not add `trace_id`, `request_id`, or `user_id` to stream labels just to query faster. High cardinality can make Loki hard to operate. Consider structured metadata, parsers, or trace correlation under supported models.

### 8.6. Filter the Right Tenant/Environment

A query with selector:

```logql
{service="checkout-api"}
```

can return both staging and prod if labels permit. Add environment when needed:

```logql
{environment="prod", service="checkout-api"}
```

Line limit does not substitute for filter scope. Never use a truncated result to conclude no logs exist from another environment.

---

## 9. Choosing Limits by Investigation Task

No single line limit is optimal for every scenario. Start with a moderate limit, then tune time range/selectors before raising line counts sharply.

| Task | Starting Approach | Direction | Notes |
| --- | --- | --- | --- |
| View newest errors | Short time range, moderate limit | Backward | Prioritizes recent errors |
| Build deployment timeline | Absolute range, service filter | Forward | Reads in chronological order |
| Inspect a single request | Narrow selector, trace/request context | Goal-dependent | May only need a few lines |
| Find rare errors over a day | Split time range into chunks | Forward or backward | Do not raise limit infinitely |
| View overall log volume | Use metrics/count queries | N/A for line-by-line reading | Count logs rather than fetching all lines |
| Watch a newly reproduced bug | Explore Live tail | New stream | Run historical query afterward if needed |
| Compare pre/post release | Two absolute windows | Forward | Keep filters and timezone identical |

### 9.1. If You Hit the Limit

1. Record the current line limit.
2. Confirm direction.
3. Narrow the time range.
4. Narrow label selectors.
5. Add line filters.
6. Query across smaller slices.
7. Raise the limit only if the task genuinely requires more entries and backend/browser can handle it.
8. Check server/tenant limits with the responsible admin if returns remain capped.
9. Use metric/count queries to quantify volume instead of loading all text.

### 9.2. If You Need Total Log Entry Counts

Reading visible line counts is not reliable for counting total logs when queries are capped. With Loki, use appropriate LogQL metric queries such as `count_over_time`, aggregated by labels.

Example counting timeout log lines in 5 minutes:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

This is **matching log entries** in the window, not necessarily timed-out requests. One request can write multiple log lines, logs can be sampled/dropped, and ingest can arrive late.

### 9.3. Splitting the Time Range Can Be Better

If 24 hours contain millions of entries, querying 15-minute slices can:

- Pinpoint which interval spiked.
- Shrink response sizes per query.
- Support timeline inspection.
- Prevent rendering excessive rows.

In return, track the checked intervals so no gap in the middle is overlooked.

---

## 10. Logs Panel and Explore Serve Different Roles

### 10.1. Explore for Interactive Investigation

Explore suits:

- Testing LogQL.
- Switching labels/time ranges.
- Opening Live tail.
- Comparing queries.
- Inspecting log details.
- Pivoting from logs to traces/metrics when linked.

### 10.2. Logs Panel for Dashboard Context

The Logs panel suits:

- Showing recent logs for a service.
- Supporting metric panels.
- Filtering views via environment/region variables.
- Providing context in on-call dashboards.
- Attaching data links/runbook links.

### 10.3. Query Options May Differ

A Logs panel inherits dashboard time range/refresh, whereas Explore has its own query editor and options. Line limit/Direction labels, placement, and behavior vary across data sources/versions.

When diagnosing:

- Inspect the data source's own query editor.
- Inspect panel JSON/config if needed.
- Use Query inspector to verify request parameters.
- Compare with the query in Explore under identical time range/variables.

### 10.4. Do Not Turn Dashboards into Log Terminals

An overview dashboard should not display 50,000 log lines. Use:

- Stat/Time series to summarize volume/error trends.
- A sensibly capped Logs panel for recent examples.
- Links to Explore for deep investigation.
- Dashboard variables to maintain service/environment context.

Viewers need **trends and paths to evidence**, not an endless wall of text on an overview page.

---

## 11. Dashboard Refresh: Picking the Right Cadence

### 11.1. On-Call Monitoring

An on-call dashboard might use a relative range and 15–30 second refresh if near-real-time updates are needed and the backend handles the load. This is an example, not a universal default.

### 11.2. Historical Investigation

When reviewing a past incident:

- Use an absolute range.
- Disable auto-refresh if unnecessary.
- Pick forward to construct a timeline.
- Limit logs.
- Save a dashboard link with the exact time range.

Continuous auto-refresh on an absolute range just repeats the same query and creates load without adding meaningful new information.

### 11.3. Multiple Panels Refreshing Together

A dashboard with 8 panels, 2 queries each, 20 viewers, refreshing every 10 seconds generates far higher load than a single query. Check:

- Actual query count.
- Query caching.
- Concurrent users.
- Backend limits.
- Dashboard variables causing query fan-out.
- Whether every panel needs the same refresh cadence.

### 11.4. Auto-Refresh and Query Timeouts

If a query takes 20 seconds while the dashboard refreshes every 5 seconds, overlapping requests or query pressure can build up depending on frontend/backend handling. Pick a refresh interval comfortably larger than processing time and monitor concurrency.

### 11.5. Refresh Is Not Line-by-Line Incremental Polling

Each refresh may re-query the entire time range. If the time range is Last 1 hour, Grafana may re-request one full hour of data rather than fetching only a delta since the previous tick. Caching/query frontends may optimize it, but never assume incremental streaming.

---

## 12. Live Tail: Operation and Limits

### 12.1. Watching a Specific Service

Start with a narrow selector:

```logql
{environment="prod", service="checkout-api"}
```

Once new entries appear, add filters:

```logql
{environment="prod", service="checkout-api"} |= "timeout"
```

Do not open live tail for an entire tenant when only one service needs watching, unless justified and within backend capacity.

### 12.2. Post-Deployment Monitoring

A practical sequence:

1. Select service and environment.
2. Run a historical query covering 5–10 minutes pre-deploy.
3. Note the deployment timestamp.
4. Enable Live tail before or during rollout.
5. Watch startup, readiness, errors, and retries.
6. Pause when spotting a pattern to analyze.
7. Run a range query around the event time to gather full context.
8. Open corresponding metrics and traces.
9. Stop Live when finished.

Live tail shows fresh responses, while historical queries reconcile events that happened before streaming began.

### 12.3. Pause Is Not a Bookmark

Pause should not be treated as long-term storage. Record:

- Time range.
- Query text.
- Service/environment.
- Event timestamp.
- Trace/request ID if permitted.
- Dashboard/Explore link.

Then run a range query to reproduce the data.

### 12.4. Live Tail Does Not Replace Alerting

Live tail requires a human watching Explore. If nobody is looking, Grafana does not automatically raise alerts. Alert rules/notifications are a separate system; Live tail serves live observation.

### 12.5. Permissions and Supportability

A user might view a dashboard yet lack permission to query the datasource or use live tail. If Live does not work, check:

- Datasource access.
- Tenant scope.
- Backend tail support.
- WebSocket/proxy.
- Network policy.
- Server limits.
- Grafana/datasource version.

Do not resolve this by widening tenant permissions or disabling authentication without approval.

---

## 13. Ingestion Lag and Log Timestamps

### 13.1. Event Time and Ingest Time

An application emits an event at 14:00:00, the agent batches and ships at 14:00:30, and Loki ingests at 14:00:32. A range query run at 14:00:10 cannot yet see that entry even though its range includes 14:00.

### 13.2. Fast Refresh Cannot Fix a Slow Pipeline

If ingestion lags by 30 seconds, refreshing every 2 seconds just repeats the query and returns identical data. Measure:

```text
event_time → collector timestamp → send time → Loki ingest/visibility → Grafana query
```

### 13.3. Wrong Timestamps Can Place Logs Outside the Window

The collector may parse timestamps with the wrong timezone or assign ingest time instead of event time. Queries over the real event window will then miss logs where operators expect them.

Check:

- Timestamp parser.
- Timezone/offset.
- Timestamp unit.
- Clock synchronization.
- Out-of-order entries.
- Loki acceptance/rejection policies per version/config.

### 13.4. Late-Arriving Logs in an Absolute Range

If querying absolute 13:55–14:15 and an event with event time 14:00 is ingested at 14:20, the next refresh over that same absolute range may reveal the entry if the backend accepts it and index/query visibility catches up. The window did not slide, yet results changed due to late arrival.

---

## 14. Optimizing the Log-Reading Experience

### 14.1. Avoid Too Much Text in One Panel

A Logs panel should have:

- A narrow query by service/environment.
- An appropriately sized time range.
- A task-appropriate line limit.
- Intentional sort direction.
- Wrap/prettify JSON when helpful.
- Essential fields like timestamp, level, service.
- Data links to traces or runbooks.

### 14.2. Choose Structured Content

Example JSON:

```json
{
  "timestamp": "2026-12-08T07:00:02Z",
  "level": "error",
  "service": "checkout-api",
  "environment": "prod",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Structured fields aid filtering and inspecting details. Yet not every field belongs as a Loki index label.

### 14.3. Choose Log Levels

- DEBUG: developer detail, potentially huge volume.
- INFO: normal operational flow.
- WARN: unusual condition worth watching.
- ERROR: failed operation/component.
- FATAL/CRITICAL: if your system uses conventions, standardize them clearly.

Do not assume every application spells `level` the same way, or that all logs carry a severity field.

### 14.4. Dedup and Grouping

Some visualizations provide deduplication or similar grouping. Dedup cuts visual repetition, yet **never removes original logs from Loki** and does not replace occurrence counting.

To measure error counts, run an appropriate counting query; do not count remaining UI rows after dedup.

### 14.5. Expand Log Details

Opening a log entry reveals labels, parsed fields, or metadata depending on the datasource. Use details to locate `trace_id`, `request_id`, or exception fields, then follow corresponding links if authorized.

---

## 15. Query Inspector and Checking Actual Limits

When the UI returns few lines, do not raise limits immediately. Inspect the request.

### 15.1. Details to Inspect

- Data source UID/tenant.
- Query text after variable interpolation.
- Start/end timestamps.
- Direction.
- Limit.
- Query type/range.
- Response count.
- Status/errors.
- Query duration.
- Any truncation/limit indicator?
- Does the backend/proxy enforce a response cap?

### 15.2. Distinguish Three Outcomes

**A. Query returns fewer lines than the limit**

The interval may genuinely have few matching entries.

**B. Query returns exactly the limit**

Results were likely truncated; split the time range/selector to see if more entries exist.

**C. Query errors or times out**

Not an empty result. Resolve backend/query/permission issues before concluding no logs exist.

### 15.3. Check Using Smaller Time Ranges

Split a 1-hour interval into four 15-minute intervals and run the same selector. If each slice returns below the limit, you can piece together the timeline within limit constraints.

Avoid gaps or overlaps at bucket boundaries; timestamps have resolution and specific query semantics. Use contiguous ranges with explicit start/end points, checking boundary entries to avoid dropping or double-counting.

### 15.4. Compare Count vs. Lines

Use a metric query to see matching log entry counts, then run a raw line query to read content. If count shows 20,000 while the UI shows 1,000, that reflects the difference between **total volume** and **returned/displayed lines**. Verify identical selector/time windows and account for ingest delay or query evaluation semantics.

---

## 16. Security, Permissions, and Sensitive Information

Logs may contain:

- Emails, IPs, customer IDs.
- Request/response payloads.
- Session identifiers or access tokens.
- Internal hostnames and service topology.
- Stack traces containing secrets.
- Trace IDs that can link to sensitive data.

A low line limit does not replace access control. A user permitted to query logs can still view sensitive data within the returned lines.

Best practices:

1. Apply redaction at the source/pipeline.
2. Assign datasource/tenant/folder permissions properly.
3. Never pass raw log lines or secrets in URL data links.
4. Restrict Live tail to users with legitimate need and permissions.
5. Never store tokens in dashboard variables.
6. Check audit logs if supported by the platform.
7. Use selectors scoped to the right environment/tenant.
8. Do not share Explore links containing sensitive details outside the organization.

---

## 17. Lab Procedure A — Viewing Latest Errors with Line Limit

**Goal:** Use line limit and backward direction to locate recent logs.

**Setup:** Test Loki datasource, logs with service/environment labels, Explore permissions.

**Steps:**

1. Open Explore and select Loki.
2. Choose Last 15 minutes.
3. Enter a narrow selector for the prod service.
4. Run the query and record entry count.
5. Set a moderate Line limit, e.g., 500.
6. Choose Backward/newest first if supported by the UI.
7. Add line filter `|= "timeout"`.
8. Check response count and query duration.
9. Raise/lower the limit intentionally and observe payload/UI impact.
10. Do not infer total log counts from displayed lines.

**Pass criteria:** Explain the independent roles of time range, limit, and direction.

---

## 18. Lab Procedure B — Building a Historical Timeline with Forward

**Goal:** Read the sequence of events before and after a deployment.

**Steps:**

1. Select an absolute range from 5 minutes pre-deploy to 10 minutes post-deploy.
2. Filter environment/service/version.
3. Select Forward/oldest first if supported by the query editor.
4. Set a line limit adequate for the slice under inspection.
5. Read startup, readiness, errors, retries, and rollback chronologically.
6. If hitting the limit, split the time range into smaller slices.
7. Record timestamps and event IDs at boundaries.
8. Cross-check annotations and metrics.

**Pass criteria:** Do not use backward and misread timeline order; do not skip intervals when splitting queries.

---

## 19. Lab Procedure C — Dashboard Auto-Refresh

**Goal:** Choose an appropriate refresh interval for a Logs panel.

**Steps:**

1. Create a test dashboard with a Logs panel.
2. Use a relative time range.
3. Pick a narrow query selector.
4. Test manual refresh.
5. Enable auto-refresh at a sensible cadence, e.g., 30 seconds.
6. Observe new logs arriving and how the relative range slides.
7. Switch to an absolute range; refresh and observe the window stays fixed.
8. Disable refresh during historical investigation.
9. Open Query inspector to inspect request counts/query duration.
10. Test multiple panels or concurrent viewers in staging if assessing load.

**Pass criteria:** Distinguish dashboard polling from Live tail and understand query load impact.

---

## 20. Lab Procedure D — Live Tail After Deployment

**Goal:** Watch new logs during service startup/rollout.

**Steps:**

1. Open Explore and select Loki.
2. Use a selector by service/environment.
3. Confirm a historical query returns the expected streams.
4. Enable Live tail.
5. Observe incoming logs for a controlled period.
6. Pause to read an error.
7. Record timestamp and trace ID if present.
8. Resume watching.
9. Stop Live tail.
10. Run a historical range query to confirm logs over the observed interval.
11. Cross-check metrics/Tempo traces.

**Pass criteria:** State that Live tail only watches newly arriving entries and does not retroactively load logs ingested before starting.

---

## 21. Lab Procedure E — Diagnosing a Capped Query

**Goal:** Find why results are missing without blindly raising limits.

**Steps:**

1. Record query text, time range, direction, and limit.
2. Inspect Query inspector/request/response.
3. Check whether the response hit the limit.
4. Narrow the service/environment selector.
5. Add line filters before parsers.
6. Split the time range.
7. Compare against a count query.
8. If still capped, check tenant/backend/proxy limits with responsible admins.
9. Pick a new limit after evaluating response size and backend capacity.
10. Document how to reproduce the result.

**Pass criteria:** Distinguish UI limits, server limits, timeouts, and zero matching logs.

---

## 22. Case Study 1 — Older Logs Missing Even Though Errors Occurred

### Context

A service emitted 40,000 log entries in 15 minutes. Explore displays only the 1,000 newest lines.

### Possible Causes

- Line limit 1,000.
- Backward direction prioritizes newer entries.
- Broad selector.
- Backend/tenant max entries per query cap.
- Query range too wide and response truncated.

### Resolution

1. Check limit/direction in query editor and Query inspector.
2. Split the time range into smaller intervals.
3. Use specific service/environment selectors.
4. Filter errors with line filters.
5. If all logs are genuinely required, evaluate backend/API limits and authorized export procedures.
6. Do not conclude older lines were purged from retention.

---

## 23. Case Study 2 — Raising Limit Slows Down the Dashboard

### Context

A user raises Line limit from 1,000 to 100,000 to “see all logs”. The dashboard has 8 panels refreshing every 5 seconds.

### Symptoms

- Response payload balloons.
- Browser renders slowly.
- Backend query concurrency climbs.
- Users struggle to read and scroll.
- Dashboard may time out.

### Remediation

- Revert to a sensible limit.
- Narrow the time range.
- Filter service/level first.
- Use count/time series panels to inspect volume.
- Use Explore when deep multi-line investigation is needed.
- Choose an appropriate refresh cadence.
- Re-measure Query inspector/backend metrics.

**Lesson:** Excessively high limits can degrade investigation quality rather than improving useful completeness.

---

## 24. Case Study 3 — Refreshing Every Second Yet Logs Still Arrive Late

### Context

A dashboard refreshes every second, yet logs appear roughly 45 seconds late.

### Cause

Collector batching, network, and Loki ingestion introduce delay. Refresh only re-runs queries; it cannot force the collector to flush earlier.

### Investigation

1. Compare event timestamp with entry timestamp.
2. Inspect collector batch/queue/retry settings.
3. Check ingest visibility.
4. Measure query duration.
5. Compare when logs appear in range queries vs. Live tail.

### Lesson

**Refresh frequency does not equal ingestion latency.**

---

## 25. Case Study 4 — Live Tail Is Empty Even Though Historical Queries Have Logs

### Context

Explore range queries show logs in the last 10 minutes, yet Live tail shows no new lines.

### Possibilities

- No new logs are being generated.
- Collector has not shipped new entries yet.
- Live endpoint/WebSocket is blocked.
- Datasource/plugin lacks support or live tail is misconfigured.
- Query selector is too narrow.
- Different tenant/permissions.
- Service is writing logs to different stream labels.

### Resolution

- Re-run the selector in a range query.
- Confirm the service is actually emitting new logs.
- Check collector and Loki ingestion.
- Check live streaming/proxy connectivity.
- Check labels and permissions.
- Do not loosen permissions or bypass authentication as a quick test.

---

## 26. Case Study 5 — Newer Logs Appear First, History Missing Due to Forward/Backward

### Context

There are 20,000 log entries in an hour, limit 2,000. An investigator wants the first error, yet is using Backward.

### Cause

Backward prioritizes newer entries per query semantics, so the earliest entries on the timeline fall outside the capped response.

### Fix

- Use Forward to prioritize older entries in the window when looking for the initial error.
- Or split the time range.
- Compare against a count query.
- Track inspected intervals so nothing is missed.

---

## 27. Case Study 6 — Dashboard Refresh Fails to Update Due to Absolute Range

### Context

A dashboard views fixed 13:00–13:30. The user enables 10-second refresh expecting to see 14:00 logs.

### Cause

Absolute ranges do not slide over time. Refresh re-runs the exact same past window.

### Fix

- Switch to a relative range like Last 15 minutes when a sliding window is desired.
- Or set a new absolute range.
- Use Live tail if the goal is watching incoming entries.
- Distinguish historical queries from streaming.

---

## 28. Case Study 7 — Count Query Exceeds Panel Line Count

### Context

A `count_over_time` metric query reports 15,000 matching entries, yet the Logs panel shows only 1,000.

### Explanation

The count query aggregates entries in the window, while the Logs panel is capped in returned/displayed lines. The two results do not contradict each other given identical selectors/time windows and count semantics.

### Things to Verify

- Are selector/time range identical?
- Does the count query share the same parsers/filters?
- Is the range query hitting a line limit?
- Are logs arriving late or out of order?
- Is UI deduplication active in the visualization?

Never use remaining rows after UI dedup as the total log count.

---

## 29. Case Study 8 — Searching One Trace ID with an Overly Broad Query

### Context

A user searches for a trace ID across the whole tenant, cranks the line limit very high, and runs regex across many streams.

### Risk

Expensive query, returns lots of irrelevant data, and exposes information beyond what is needed.

### Improvement

- Scope by service/environment/time range.
- Use appropriate structured metadata/parsers.
- Search for the trace ID inside a narrow window.
- Keep trace ID as a string rather than arbitrarily creating high-cardinality index labels.
- Open Tempo from the matching row when authorized.

---

## 30. Self-Check Questions

### Question 1 — Line limit

Does a line limit of 1,000 mean Loki stores only 1,000 log entries?

### Question 2 — Time range

How do Time range Last 1 hour and Line limit 2,000 differ?

### Question 3 — Backward

Which entries does Backward usually prioritize?

### Question 4 — Forward

When reconstructing a timeline from deploy to rollback, which direction is usually easier to read?

### Question 5 — Hitting the limit

A query returns the exact limit. Can you conclude there were only that many logs in the interval?

### Question 6 — Retention

Does raising the line limit recover logs past retention?

### Question 7 — Server limits

You raise Line limit in Grafana, yet returned entries do not increase. Which layers might be capping it?

### Question 8 — Refresh

Does a 5-second dashboard refresh mean the collector ships logs every 5 seconds?

### Question 9 — Relative range

A Last 15 minutes dashboard auto-refreshes. Does the window slide with current time?

### Question 10 — Absolute range

An absolute 13:00–13:30 dashboard auto-refreshes. Does the window automatically become 13:30–14:00?

### Question 11 — Live tail

Does turning on Live tail at 14:05 automatically reload logs ingested at 14:00?

### Question 12 — Pause

Should pausing Live tail be treated as reliable storage for all logs arriving during the pause?

### Question 13 — Live vs. refresh

What is the main difference between Live tail and dashboard auto-refresh?

### Question 14 — Explore

Why is Live tail typically used in Explore instead of assuming every Logs panel supports it?

### Question 15 — Query filter

Why use specific label selectors before a JSON parser?

### Question 16 — Line filter

When searching only for the literal substring `timeout`, should you prefer `|=` or a complex regex?

### Question 17 — Cardinality

Why should every `trace_id`/`request_id` not be turned into a Loki index label?

### Question 18 — Count

Does `count_over_time` counting log entries equal counting HTTP requests?

### Question 19 — UI dedup

The Logs panel deduplicates identical lines. Does the original log count in Loki shrink?

### Question 20 — Ingestion lag

Refreshing constantly still shows logs 30 seconds late. Which pipeline parts should be checked?

### Question 21 — Query error

Is a query timeout equivalent to zero matching logs?

### Question 22 — Logs panel

Should an overview dashboard display 100,000 log lines?

### Question 23 — Direction and limit

Can keeping the same query/time range/limit while switching backward to forward return different entries?

### Question 24 — Timezone

A log has timestamp `2026-12-08T06:58:00Z` and displays as 13:58 UTC+07. Are these two different instants?

### Question 25 — Selector

Is `{service="checkout-api"}` guaranteed to fetch only production?

### Question 26 — Query inspector

When results are missing, which request parameters should be inspected?

### Question 27 — Relative and absolute

When should an absolute range be chosen over a relative range?

### Question 28 — Empty Live tail

Range queries show logs while Live tail is empty. What could cause this?

### Question 29 — Backend limit

Should server max entries per query be raised immediately whenever a panel hits the limit?

### Question 30 — Security

Does a low line limit replace log redaction and access controls?

---

## 31. Reference Answers

1. No. It caps entries returned/displayed by the query; retention is a separate storage policy.
2. Time range defines the time window searched; line limit caps returned entries in a single query.
3. Newer entries (newest first) within the query range.
4. Forward/oldest first to read the timeline in ascending chronological order.
5. No. More entries may exist beyond the cap; split the time range and inspect request/response.
6. No. Once retention deletes data, raising line limit cannot restore it.
7. Grafana query options, tenant/data source limits, Loki querier/query frontend, proxy/API gateway, and timeout/response caps.
8. No. Refresh only re-runs the query; ingestion cadence/latency depends on collector and backend.
9. Yes. Relative ranges shift forward with refresh time.
10. No. Absolute ranges keep both endpoints fixed.
11. No. Live tail receives new logs; run a range query to inspect history prior to 14:05.
12. No. Pause buffering varies by version; run a historical query to reliably inspect that interval.
13. Auto-refresh repeats range queries; Live tail receives new entries via streaming when supported.
14. Explore provides interactive query/streaming workflows; not every Logs panel/datasource shares identical Live tail support.
15. Selectors narrow streams from the index before parsers inspect line content, usually reducing data scanned.
16. `|=` for literal substrings when appropriate; reserve regex for true patterns.
17. High cardinality inflates streams/index and operational cost.
18. No. One request can emit multiple lines; logs can also be sampled/dropped.
19. No. UI dedup only changes display, never deleting entries in Loki.
20. Collector, batching, queue/retries, network, Loki ingest/visibility, and timestamp parsing.
21. No. A timeout is a query error; you cannot conclude the result set is empty.
22. Usually no. Use summary panels and link to Explore for deep investigation.
23. Yes. Direction determines which end is prioritized when results exceed the limit.
24. No. Both represent the same instant in two timezones.
25. No. Add an environment selector if streams include both prod and staging.
26. Interpolated query, start/end, direction, limit, datasource/tenant, response count, status/errors, duration.
27. When reproducing an incident, comparing before/after an event, or inspecting a fixed historical window.
28. No new logs emitted, collector hasn't shipped yet, wrong selector, WebSocket/proxy issue, permissions, or datasource lacks live support.
29. No. Optimize queries and identify which layer caps first; adjust server config only after capacity assessment.
30. No. Redaction, authentication, authorization, and tenant isolation are still required independently.

---

## 32. Quick Troubleshooting Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Only newest logs visible | Backward + line limit | Switch to Forward or split time range |
| Older logs missing | Results hit limit | Check request limit, split time |
| Raising limit adds nothing | Server/tenant/proxy cap | Query inspector, backend limits |
| No historical logs | Wrong time range or expired retention | Check absolute range and retention |
| Dashboard misses new logs | Fixed absolute range | Switch to relative or update range |
| Frequent refresh still misses updates | Ingestion lag or fixed query range | Measure pipeline and time picker |
| Logs panel is slow | Broad query/high limit/too-fast refresh | Narrow selector, lower lines, measure query |
| Browser consumes high RAM | Large response payload | Lower line limit, use Explore in slices |
| Live tail shows no entries | No new ingest or broken stream | Range query, collector, WebSocket |
| Live tail started late | Receives only incoming entries | Run historical query |
| Logs missing after pause | Buffer not guaranteed complete | Range query by timestamps |
| Wrong log order | Differing direction/sort order | Check query options and panel sorting |
| Count exceeds visible lines | Line limit or UI dedup | Compare count query and raw response |
| Query timeout | Broad scan, overloaded backend | Narrow selector/time, optimize pipeline |
| Only staging appears | Selector missing environment | Add environment label |
| Missing logs for one pod | Labels changed or target/ingestion lost | Check streams and collector |
| JSON parser is slow | Parsing too many lines | Line filter before parser |
| Searching trace ID is heavy | Broad query, high cardinality | Narrow service/time; use metadata/parser |
| Logs appear time-shifted | Wrong timestamp/timezone | Compare event time and Loki entry time |
| Cannot query datasource | Permission/tenant/UID | Check access and datasource |
| Long lines truncated | Line size/response/rendering cap | Check backend, proxy, and UI |
| Auto-refresh causes high load | Many panels/users, short interval | Adjust cadence and query count |

---

## 33. Pre-Production Checklist for a Logs Panel

### Query and Scope

- [ ] Selected the right Loki/data source and tenant.
- [ ] Label selectors appropriately scope environment/service/namespace.
- [ ] LogQL places line filters before parsers where appropriate.
- [ ] No unnecessary broad JSON/regex parsing.
- [ ] Clarified whether the query returns log lines or metric aggregations.
- [ ] Log line count is not confused with request count.

### Line Limit and Direction

- [ ] Verified active Line limit/Max lines.
- [ ] Understood Grafana limits may differ from server/tenant limits.
- [ ] Selected Backward for newest logs or Forward for chronological timelines as needed.
- [ ] When hitting limits, narrowed time range/selectors before raising limits sharply.
- [ ] Total log volume is not inferred from displayed row count.
- [ ] Verified response count/limit via Query inspector.
- [ ] Evaluated response size and browser rendering impact.

### Time and Freshness

- [ ] Relative/absolute time range chosen according to goal.
- [ ] Timezone and timestamp source verified.
- [ ] Ingestion lag understood and measured when needed.
- [ ] Retention verified at the backend.
- [ ] Auto-refresh interval is not overly aggressive relative to query cost.
- [ ] Absolute dashboard range is not mistaken for a sliding window.
- [ ] Stale data/query errors are not treated as No logs.

### Live Tail

- [ ] Data source/version supports Live tail.
- [ ] Query selector is narrow and matches the right tenant.
- [ ] Users understand Live tail only receives new entries.
- [ ] Pause/resume is not treated as complete storage.
- [ ] Live tail is stopped when monitoring finishes.
- [ ] Range query procedure exists to reconstruct history.
- [ ] WebSocket/proxy/permissions verified if Live fails to run.

### Dashboard and Operations

- [ ] Logs panel displays data volume fitting its purpose.
- [ ] Link to Explore exists for deep investigation.
- [ ] Log details/trace IDs can be opened per permissions.
- [ ] UI dedup is not used to count errors.
- [ ] No secrets/PII placed in links or dashboard variables.
- [ ] Query performance measured with multiple panels/users if needed.
- [ ] Dashboard refresh and alerting understood as separate mechanisms.

---

## 34. Summary and References

To **limit line counts and choose refresh or live tail**, decide according to your goal:

- **Line limit** controls how many entries are returned/displayed per query. When hitting the limit, split the time range and narrow selectors before raising limits sharply.
- **Direction** decides whether older or newer logs are prioritized in results. Backward fits recent errors; Forward fits historical timelines.
- **Dashboard refresh** re-runs queries over the current time range. Relative ranges slide with time; absolute ranges stay fixed.
- **Live tail** streams newly ingested logs when supported. It does not reload historical logs emitted before starting.
- **Retention, ingestion, and query limits** are independent mechanisms. Do not raise line limit to solve expired retention, slow ingestion, or query timeouts.
- **Explore** is suited for testing LogQL and Live tail; **Logs panels** embed a controlled log view into dashboards.

An effective investigation workflow is:

**Select time range → scope selector → choose direction → set line limit → inspect results/Query inspector → use refresh or Live tail appropriately → open related logs/traces.**

Official documentation to cross-check for your deployed Grafana/Loki version:

- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana — Loki query editor](https://grafana.com/docs/grafana/latest/datasources/loki/query-editor/)
- [Grafana — Live tail in Explore](https://grafana.com/docs/grafana/latest/explore/logs-integration/)
- [Grafana — Dashboard time range controls](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/)
- [Grafana — Dashboard refresh](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Loki — Query API](https://grafana.com/docs/loki/latest/api/)
- [Grafana Loki — Limits configuration](https://grafana.com/docs/loki/latest/configure/)
- [Grafana Loki — Labels and cardinality](https://grafana.com/docs/loki/latest/get-started/labels/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
