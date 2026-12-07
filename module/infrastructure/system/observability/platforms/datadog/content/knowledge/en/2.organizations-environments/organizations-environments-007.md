# UI navigation, global search, and the time picker

A valid query can still return unexpected results if you are in the wrong organization, using the wrong search box, or choosing the wrong time range. Therefore, using Datadog effectively starts with orienting yourself in the UI and understanding the scope of each action.

This lesson guides you on finding the right workspace area, distinguishing global search from telemetry queries, and using the time picker when investigating metrics, logs, and APM traces. Positions or labels of certain controls may change depending on the UI, permissions, and products used; identify them by function rather than memorizing button coordinates.

## 1. Three questions before acting

Before concluding "Datadog has no data," confirm:

1. **Which scope am I working in?** Site, organization, and account permissions.
2. **Which type of object am I looking for?** Feature page, dashboard, monitor, log, trace, or metric.
3. **Which time am I viewing?** Time range, time zone, and update state.

These three questions help avoid editing collection configurations when the problem actually lies in the viewing scope.

For example, someone types a service name into global search and sees no log lines. That does not prove the service's logs are lost. They may need to open the log search area and query within the right time range.

## 2. Identify functional areas in the UI

The UI can be viewed across four areas of responsibility:

| Functional area | What is it used for? | What to watch out for |
|---|---|---|
| Product and page navigation | Open infrastructure, APM, logs, dashboards, or monitors areas | Visible items depend on permissions and enabled capabilities |
| Account and organization scope | Confirm organization, user, and related settings | Switching organizations changes working scope |
| Search or query | Find resources or select data to analyze | Global search box differs from an explorer's query box |
| Time and presentation | Select time range, live updates, and aggregation level | May have page-level or component-level controls |

Not every page has all four areas. A resource list page differs from a data explorer; a monitor configuration page also differs from a monitor's historical graph.

### 2.1. Choose a page by question

| Current question | Appropriate starting point |
|---|---|
| Which service is slow? | APM area or service dashboard |
| Which host or node lacks resources? | Infrastructure area or resource dashboard |
| Where does an error message appear? | Logs Explorer or log search area |
| Which steps make up a slow request? | Trace search and viewer area |
| Which alerts are active? | Monitor list and detail pages |
| Need an overview for an on-call shift | A dashboard designed for that goal |

No single page fits every question. When the goal shifts, switch to the data type capable of answering directly.

### 2.2. Navigate by object identity

Once you know a service, dashboard, or monitor name, you can use global search to jump to supported resources. Once the right area is open, continue using filters and queries there.

This approach separates two tasks:

- Finding the workspace.
- Finding data inside that workspace.

## 3. Global search and data queries

### 3.1. Global search is a navigation tool

Global search helps find feature pages and resources supported by that feature, within the scope the user has access to.

For example, you may want to open a dashboard whose name you know or go to an analysis area without browsing the entire menu.

Do not assume global search is a unified query across every log line, every span, and every metric point. A term not appearing in navigation results does not indicate whether it exists in telemetry.

### 3.2. Explorers are where specific data types are queried

An explorer works with a single data type along with its corresponding attributes and operations.

| Search location | Main target | Example goal |
|---|---|---|
| Global search | Pages or supported resources | Open the team's dashboard |
| Logs Explorer | Log events within search scope | Find errors for learning-api |
| Trace search area | Searchable traces or spans per configuration | Find high-latency requests |
| Metrics explorer | Metric series and aggregations | View CPU by host |
| Monitor list | Monitor configurations and statuses | Find monitors for a service |

Query syntax and attribute semantics can differ across data types. Do not copy a query from logs to metrics and assume it has the same meaning.

### 3.3. Example log query

In a consistently tagged log source, the following query illustrates narrowing scope:

```text
service:learning-api env:production
```

If you need logs with error status and the data has appropriate status classification, you can add:

```text
service:learning-api env:production status:error
```

A query is only useful when the data source actually carries the expected attributes. If logs are tagged with the wrong service name or environment, a syntactically valid query may still fail to find them.

This is an example for log search. A metric query also requires a metric name and appropriate aggregation; it is not merely a filter string.

### 3.4. Search from broad to narrow

A practical workflow:

1. Select the data type.
2. Select a sufficiently broad time range.
3. Filter by environment.
4. Filter by service.
5. Add conditions for errors, version, or resources.
6. Open a specific result to inspect context.

Adding every condition from the start can make it hard to tell which condition is filtering out all data.

If there are no results, deliberately remove one condition and observe the change. Do not clear all filters and draw conclusions from a completely different dataset without noting the scope change.

## 4. The time picker determines the evidence you see

Telemetry carries timestamps. Queries require a range to determine which data is examined.

Suppose an incident occurred at 09:10, yet you open the page at 10:00 with the range "last 15 minutes." The viewing range only covers the period after the incident. A normal graph in that range does not prove the incident did not exist.

Choose time based on the question:

- Monitor current status: relative range near the present.
- Investigate a past incident: absolute range surrounding the incident.
- Compare before and after a change: range wide enough to see both sides of the change mark.
- View trends: appropriately long range, accompanied by understanding of aggregation level.

## 5. Relative range and absolute range

### 5.1. Relative range

A relative range describes time relative to the present, such as "last 30 minutes."

When the page updates with current time, this scope shifts. Two people opening the same relative selection one hour apart may look at two different datasets.

Relative ranges suit:

- On-call shifts monitoring recent activity.
- Verifying newly sent data.
- Observing progress during remediation.
- Detecting whether the system has returned to a stable state.

### 5.2. Absolute range

An absolute range has a specific start and end timestamp.

Example:

```text
Start: 2026-11-29 09:00:00 UTC+07:00
End: 2026-11-29 09:20:00 UTC+07:00
```

This range fits collaborative investigation and report writing. Readers can reproduce the exact same scope instead of guessing when "last 30 minutes" was evaluated.

### 5.3. Choose the right one for each phase

An investigation journey typically uses both:

1. Start with a relative range to notice an ongoing problem.
2. Switch to an absolute range once the incident timestamp is identified.
3. Expand to include pre-incident data as a baseline.
4. After remediation, use a near-present range to check recent developments.

When switching phases, watch whether the page is updating live or holding a historical window.

## 6. Time zones and timestamp notation

### 6.1. The same point in time has multiple representations

09:10 in UTC+07:00 corresponds to 02:10 UTC on the same day.

Example investigation range:

| Display format | Start | End |
|---|---|---|
| UTC+07:00 | 2026-11-29 09:00 | 2026-11-29 09:20 |
| UTC | 2026-11-29 02:00 | 2026-11-29 02:20 |

Both rows describe the exact same real interval. If someone enters 09:00 under UTC, they have selected a different point in time.

### 6.2. The date can also change

00:15 on 29/11 in UTC+07:00 corresponds to 17:15 on 28/11 UTC. Thus, searching by date without stating a time zone can easily shift the investigation by an entire day.

When communicating an important timestamp, record the date, time, and time zone offset, or use a time format with explicit time zone information.

Example:

```text
2026-11-29T09:10:00+07:00
2026-11-29T02:10:00Z
```

Both representations describe the same point in time.

### 6.3. Check how the UI displays time

Do not infer the UI's time zone solely from the user's geographic location. Check the setting or time indicator currently used on the page.

Also distinguish timestamps inside log message content from the timestamp the system uses to sort and search events. One message may contain multiple timestamps serving different purposes.

## 7. Event time and arrival time

A log may be generated at 09:10 yet arrive at the analysis system later due to buffering, network, or forwarding pipelines. The timestamp used for querying depends on how the source and pipeline handle event time.

If you are looking for new data and cannot find it, examine:

- Is the source emitting the right timestamp?
- Is the source's clock reasonable?
- Is there latency along the collection path?
- Is the timestamp field being parsed properly?
- Does the query window cover the relevant timestamp?

Do not simply stretch the time range infinitely wide. Expanding is a diagnostic step; if the source records wrong timestamps, identify and fix the cause.

Similarly, when data arrives late into a historical window, the graph for that window may change after you first viewed it. Record the query time and data status when investigating cases involving collection latency.

## 8. Page level, widget level, and evaluation windows

The following time concepts may appear together yet carry different meanings.

| Concept | Meaning |
|---|---|
| Page time range | Data range used by the page for components that follow it |
| Widget-specific range or option | A component may have its own configured time view |
| Chart time bucket/rollup | Data grouped into smaller intervals for display |
| Monitor evaluation window | Data range used when evaluating alert conditions |
| Comparison range | Another range placed alongside the primary range for comparison |

### 8.1. Changing the viewing range does not automatically modify a monitor

If you open monitor history for one hour, that does not mean the monitor switches to evaluating over one hour. The evaluation window resides in the monitor's configuration.

The viewing range helps read evidence; the evaluation configuration determines how status is computed.

### 8.2. Do not assume all widgets behave the same

When two widgets show results differing from expectations, check queries, filters, custom time ranges, and aggregations. Some components may be designed to show current status or a separate range.

Do not conclude a widget is broken just because it does not change the way you predicted when changing page-level time.

### 8.3. Long ranges can hide short spikes

A one-minute error burst may be very clear when viewing 15 minutes, yet harder to see on a multi-day graph with heavy aggregation.

When investigating:

1. Use a broad range to locate.
2. Narrow around the anomalous timestamp.
3. Check units and aggregations.
4. Cross-check with logs or traces from the same interval.

Do not use a heavily aggregated long-term chart to dismiss a brief user-reported issue.

## 9. Auto-refresh and preserving investigation snapshots

Pages tracking current time can shift while you analyze. That is useful for live monitoring, yet can cause the investigated timestamp to fall out of the window.

When reproducibility is needed:

- Select an absolute range.
- Record the filters in use.
- Confirm the page is no longer shifting with current time unintentionally.
- If using a shared link, reopen it to check that time and filters are preserved accurately.
- Separately note key details if the link does not preserve sufficient scope.

A link does not automatically grant permissions to recipients. Recipients still need access to the right organization and data.

Screenshots capture a displayed state, yet are usually insufficient to reproduce a query. If an image is used in a report, include the data name, time range, time zone, and main filters.

## 10. A navigation workflow during an incident

Suppose the team receives a report: "Course enrollment slow since around 09:10."

### Step 1: Confirm account scope

Open the right site and organization. Check sufficient permissions to view required data. Do not start by searching for the service name in another organization.

### Step 2: Set the investigation window

Select 09:00–09:20 with a clear time zone. This window includes data before and after the reported mark.

If the time provided by the reporter lacks a clear time zone, note the assumption and cross-check with known markers such as deployment events or controlled test timestamps.

### Step 3: Open the service view

Use navigation or global search to reach the appropriate APM area or dashboard. Select `learning-api` and production.

Check latency, errors, and traffic. Note exact anomaly timestamps rather than only recording a single aggregate number.

### Step 4: Pivot to traces

Find slow requests within the same scope. Open a trace to identify the step consuming time.

When switching pages, reconfirm the time range and filters; do not assume all conditions carry over automatically.

### Step 5: Pivot to logs

Find logs related to the service, time, and trace context if available. An overly narrow query may miss logs from downstream steps or logs emitted outside request context.

Broaden intentionally when needed, while clearly noting the changed scope.

### Step 6: Correlate infrastructure

Inspect related resources within the same interval. Check whether the latency spike coincides with resource changes or infrastructure events.

Time coincidence is a clue; more evidence is needed before concluding cause.

### Step 7: Share reproducible scope

Send enough information for others to reproduce:

```text
Organization: assigned scope
Service: learning-api
Environment: production
Window: 2026-11-29 09:00–09:20 UTC+07:00
Symptom: latency increased around 09:10
Data inspected: metrics, related trace, corresponding logs
```

Do not put secrets or unnecessary sensitive data into shared descriptions.

## 11. Common UI operation mistakes

| Symptom | Causes to check | How to handle |
|---|---|---|
| Page or resource not visible | Wrong organization, missing permissions, or searching wrong object type | Confirm scope and use appropriate navigation |
| Searching error name in global search finds no logs | Using navigation tool instead of explorer | Open logs area and query there |
| Graph looks normal despite recent incident | Viewing range does not surround incident | Switch to absolute range |
| Colleague sees a different spike | Different time zone, time range, or filters | State timestamps clearly and compare scopes |
| One widget disagrees with another | Different query, aggregation, or custom time | Check each component's configuration |
| Data flickers while viewing | Relative window shifting or data ingestion latency | Lock appropriate range and check collection pipeline |
| Old logs visible but no new logs | New source has not arrived, wrong time, or wrong filters | Check emission, timestamps, and filters |
| Monitor alerts yet graph looks low | Different viewing time or evaluation method | Inspect monitor history and window config |

The goal is to identify concrete differences, not randomly toggle controls and lose track of the initial scope.

## 12. Verifiable hands-on exercise

### Context

You are provided a lab environment containing the service `learning-api`, a dashboard, logs, and traces. Only use assigned resources.

### Requirement 1: Distinguish two types of search

Use global search to open the dashboard whose name is known. Then open Logs Explorer and search for logs of the service in the lab environment.

Record:

- The target searched in each place.
- Which filters were used.
- Why the two operations do not replace each other.

### Requirement 2: Test a relative range

Select a near-present range. Record the start and end timestamps it covers. After the page refreshes, observe whether the range shifts.

The goal is to recognize that data can change even when you do not edit the query.

### Requirement 3: Switch to an absolute range

Select a fixed range containing known test activity. Record date, time, and time zone.

Reopen that scope using an appropriate action or link, and confirm it does not accidentally revert to "near present."

### Requirement 4: Correlate three signals

Inspect metrics, logs, and traces within the same scope. On each page transition, confirm:

1. Organization.
2. Service and environment.
3. Time range.
4. Time zone.
5. Additional filters.

If one signal type is missing, record evidence of the checked scope before concluding the collection path is broken.

### Requirement 5: Create a reproduction note

Write a short note containing the absolute time range, query or filters, resource name, and observed symptom. Have someone with appropriate permissions or use an authorized verification session to confirm the exact scope can be reopened.

Do not use actions that modify monitors or collection configurations to complete navigation exercises.

## 13. Knowledge self-check

1. How does global search differ from Logs Explorer in purpose?
2. Why is seeing no search results insufficient to conclude there is no data?
3. When should you use a relative range, and when an absolute range?
4. What time in UTC corresponds to 09:10 UTC+07:00?
5. Why must a timestamp near midnight record both date and time zone?
6. Does changing the history viewing time alter a monitor's evaluation window?
7. Why might two widgets on the same dashboard display differently?
8. How does a long time range affect viewing a short spike?
9. When pivoting from traces to logs, which scopes need to be reconfirmed?
10. What should be checked on a shared link to ensure it supports reproduction?

Good UI navigation means keeping the investigation question and data scope consistent throughout the investigation. When you know where you are, what you are looking for, and which time you are viewing, you can use Datadog more consistently and share evidence others can verify.
