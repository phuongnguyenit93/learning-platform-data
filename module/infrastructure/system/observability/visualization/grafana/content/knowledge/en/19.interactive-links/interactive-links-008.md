# Going from a Panel to Explore or External Investigation Tools in Grafana

## 1. From a Signal on a Panel to Evidence That Needs Verification

A monitoring dashboard may show the **HTTP 5xx ratio** of service `checkout` jumping from 0.3% to 4.2% over 15 minutes. A Stat turning red alerts the on-call engineer to an issue, yet the Stat itself cannot answer: which route failed, were metric samples dropped, which log records timeouts, which trace reveals a slow dependency, and did a deployment occur around the same time?

The on-call engineer needs to move from the **viewed panel** to a place that supports **active investigation**:

- **Grafana Explore:** view and edit queries, change time range, adjust selectors, and compare metrics/logs/traces results when supported by integrated data sources.
- **External tools:** runbooks, incident/ticketing systems, log search, APM/tracing, deployment boards, or the organization's inventory system.
- **Links to a specific trace:** from a label, a data point, `trace_id` in a log, or an exemplar to a page carrying matching context.

This lesson belongs to the **Interactive Links** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners can:

1. Decide whether to **open Explore**, use a **Panel link/Data link**, or jump to an **external system** for each investigative question.
2. Open a panel's query in Explore using actually supported features; verify whether **data source, query, variables, and time range** are preserved properly.
3. Build Data links using **series labels**, **point values**, **same-row Table fields**, and **dashboard variables**, instead of hard-coding the wrong target.
4. Design URLs carrying **service, environment, route, pod, time range, and trace ID** when needed; distinguish URL encoding from regex/string escaping.
5. Build a **Prometheus metric → Explore Loki logs → Tempo trace** flow and link to runbooks/tickets without confusing metrics/logs/traces semantics.
6. Check **safety, permissions, sensitive data, No data, version compatibility, and provisioning** before using links in operations.

> **Principle:** Useful investigation links must carry **enough evidence and context for verification**. An “Explore” button opening the wrong data source, or a ticket link holding only the service name while losing the incident timestamp, easily leads to false conclusions.

## 2. Four Paths from the Same Panel

Suppose a panel named **“Checkout HTTP 5xx ratio – 15m”** displays a Time series from Prometheus. The on-call engineer spots an anomaly at 10:12.

| Immediate goal after clicking | Appropriate destination | What must be preserved? | What must not be inferred |
|---|---|---|---|
| Inspect PromQL and adjust selectors/rate window | **Grafana Explore with Prometheus** | Query, data source, service/environment, time | One chart point equals one specific request |
| Find timeout logs in the same period | **Explore with Loki** | Service/environment, time window, actual log labels | Every timeout log equals an HTTP 5xx request |
| Open a request with a specific trace ID | **Tempo Trace view** or external tracing tool | **Valid Trace ID**, source/tenant, and permissions | A p95 spike automatically tells you which trace ID caused it |
| Follow error-handling procedure | **Runbook, ticket, incident tool** | Incident type/service, environment, timestamps, links to evidence | URL/ticket proves root cause or grants permissions |

```mermaid
flowchart TD
    P[5xx ratio panel shows spike]
    E[Explore Prometheus<br/>verify query/labels/rate]
    L[Explore Loki<br/>find logs in same time]
    T[Tempo Trace view<br/>open real trace_id]
    R[Runbook / ticket / incident<br/>external tools]
    P -->|Open Explore/existing query| E
    P -->|Data/Panel link with filters| L
    E -->|Investigate further| L
    L -->|Log has trace_id| T
    P -->|External link| R
    E -->|Attach query/evidence| R
    T -->|Attach trace URL| R
```

**Explore is not an incident tracking system.** It is a workspace for interactive data querying. Tickets or runbooks record timelines, owners, and response steps. A good investigation flow lets you **cross sources** and **return to the dashboard** without losing the target or time range.

## 3. Distinguishing Opening Explore from Panel Link and Data Link

### 3.1. Opening Explore from a Panel

On supported versions, visualizations, and data sources, a panel's menu may offer an action like **Explore** or **Open in Explore**. This is usually the most convenient path to **bring the existing query into an exploratory workspace**, rather than manually building a URL containing Explore state.

However, **actually verify** what gets carried over:

- Did the panel's data source and query open properly in Explore?
- Were dashboard variables like `service` interpolated, or does Explore contain an unresolved `$service` expression?
- Did it keep the **dashboard time range**, panel relative time override, or time shift?
- If the panel has multiple queries (A, B, C), does Explore open one or multiple queries?
- Were transformations and field overrides preserved? **Do not assume** they appear in Explore; Explore generally focuses on raw data/queries.

**Do not guess** behavior solely from the action label. Some data sources/plugins or visualization modes lack this option; in those cases, use supported linking mechanisms and inspect the result.

### 3.2. Panel Link

A **Panel link** is configured for the **entire panel**, e.g., “Open checkout Logs” or “HTTP 5xx Runbook”. It makes sense when the action does not depend on **one specific data point**, or when dashboard variables already carry sufficient context.

For example, an overview panel dedicated to `service=checkout` can have a link opening a log search tool using dashboard variables directly. However, if a panel holds multiple series (`checkout`, `catalog`, `payment`), a generic Panel link **cannot automatically know which series the on-call engineer wants**.

### 3.3. Data Link

A **Data link** is attached to interactive fields, rows, or points/series depending on the visualization. Data links fit when:

- The engineer clicks the **`service=payment` row** in a Table and needs to open `payment` specifically.
- The engineer clicks a Time series point and wants to capture **series label/timestamp**.
- The engineer clicks a `trace_id` in a logs table to open a **specific trace**.

Each panel type handles clicks differently: clicking a field name, cell value, line point, tooltip/menu, or a `One click` target if supported by the version. **Do not assume clicking anywhere on a panel yields identical context.**

### 3.4. How Does a Dashboard Link Differ?

**Dashboard links** primarily handle dashboard-level navigation, often with options to transfer the current time range/variables. This lesson focuses on **panel → Explore/external tools**: a link tied to a specific value requires a Data link, while a panel-wide action requires a Panel link or built-in Explore action.

| Mechanism | Natural input | Ability to select exact point/row | Notes |
|---|---|---|---|
| **Explore** menu | Query defining the panel | Not necessarily | Verify query/time/datasource upon opening |
| **Panel link** | Dashboard/panel context | Usually does not auto-capture single point context | Suits runbooks or variable-filtered tools |
| **Data link** | Field/row/series/point context | Yes, depending on visualization | Verify actual available context variables |
| **Dashboard link** | Global dashboard variables/time | Not the primary choice for single points | Suits switching dashboards |

## 4. Define the Investigation Contract Before Writing Links

Each destination needs a minimum set of information. Write it down as a **navigation contract**:

| Information | Role | Where captured | Check at destination |
|---|---|---|---|
| `service` | Select workload | Dashboard variable, series label, Table field | Exact **value** understood by destination source |
| `environment` | Avoid mixing prod/staging | Variable, field, controlled context | Not dropped from filter or crossing tenants |
| `cluster` / `namespace` | Narrow system scope | Labels, variables | Actually exists in destination source |
| `route` | Investigate endpoint | Route template label or log field | Not confused with raw paths containing unique IDs |
| `pod` | Inspect specific instance | Series label/field | Destination source also knows that pod |
| `from` / `to` | Incident window | Dashboard time range or window around point | Exact same absolute timestamps, right units |
| `trace_id` | Identify trace | Real ID from log/exemplar | Valid string, still within retention |
| `datasource/tenant` | Source and permission boundary | Config, backend permissions | Do not use URL params instead of real authz |

**Not every link needs every field.** A general runbook may only need incident type and service; a trace link needs `trace_id`. However, when investigating yesterday's spike, an **absolute time range** usually matters more than keeping a “Last 1h” dropdown.

### 4.1. Technical Values Differ from Display Labels

A dropdown may display **“Checkout API”** while the query value is `checkout`. Passing display text instead of value can cause Loki/Prometheus to return No data. Similarly, Tempo's `resource.service.name` is an attribute name, not automatically a `service` label like in Prometheus.

### 4.2. Clicking a Table vs Clicking a Chart Has Different Context Sources

In a Table, `service` usually sits in a **same-row column**. In a Time series, `service` may live in **field labels**. In a Stat, the displayed value may be `0.042` while `service` comes from a **variable/label**, not from the number `0.042`.

When configuring, explicitly note “which field holds the identifier” instead of testing only one case where values happened to coincide.

## 5. Step 1: Open the Panel's Original Query in Explore

### 5.1. Practical Workflow

1. Open the dashboard containing the panel to investigate.
2. Select the right **service/environment** and narrow the **time range** around the anomaly.
3. Open the panel menu and look for **Explore / Open in Explore** if provided by your version's UI.
4. In Explore, verify the right **data source** is selected, e.g., production Prometheus.
5. Inspect the transferred **query expression**, especially selectors, variables, step, and rate window.
6. Verify **From/To** timestamps; watch out for panel time overrides/time shifts.
7. Re-run the query, try **Table view**, or inspect raw series/labels to confirm the exact service and source.
8. Create an exploratory copy of the query (edit selectors, expand a label, adjust step) to isolate the cause; never edit the production dashboard immediately.
9. To return, use existing navigation paths, a link back to the original dashboard, or browser history appropriately.

**Note:** Not every panel exposes an Explore button; not every version copies full panel state, especially transformations/field overrides. If you check why “the panel shows 4.2%” while Explore raw returns `0.042`, that is likely just Unit Percent (0.0–1.0), not mismatched data.

### 5.2. PromQL Example: HTTP 5xx Ratio

Suppose the application emits counter `http_requests_total` with labels `service`, `environment`, and `status`. These names are **learning assumptions** and must be verified in Explore.

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

In Explore:

- `0.042` is a **0–1 ratio**, displayed in the panel under Unit Percent (0.0–1.0) as **4.2%**.
- Verify matching populations between **numerator** (5xx) and **denominator** (all requests).
- Change `service` or `status` only when the engineer knows those labels are properly instrumented.
- Check for **zero/missing denominators** rather than treating No data as 0% errors.
- If the goal is per-route errors, switch grouping to `route` **when the label actually exists**, while keeping identical scope and window.

**Opening Explore lets you interrogate the data question itself**, not just stare at a red panel.

### 5.3. Explore and Grafana Transformations

A panel may apply **Calculate field, Reduce, Join, Filter** before rendering. When opening Explore, the data source query may **not** carry the panel's transformation outputs.

Example:

- Query A returns 5xx count; Query B returns request count.
- A panel transformation calculates `error_ratio = A/B`.
- Explore shows only Queries A and B separately or raw series, **not necessarily the `error_ratio` field**.

To reproduce precisely, record **query results, transformation order, and visualization Value options/Calculation**. Use Panel inspector/Inspect data as supported by your version to distinguish raw frames from post-transformation outputs.

## 6. Step 2: Dig Into Metrics in Explore Before Switching Sources

When a Time series shows a spike, verify whether it is a **real anomaly** or an **artifact of the query/sampling**.

### 6.1. Metric Verification Questions

| Symptom on panel | Check in Explore |
|---|---|
| 5xx ratio rises | Numerator/denominator separately, denominator traffic, region/route/pod, data freshness |
| p95 rises | Histogram buckets, range window, distribution, request count, and aggregation |
| Throughput drops suddenly | Counter resets, scrape gaps, pods losing scrape, real traffic change |
| Queue grows deeper | Actual gauge values, capacity changes, backlog over time |
| CPU “90%” | Raw CPU cores, quota/capacity denominator, whether Unit was set wrongly |
| Stat red while chart ends green | Whether Stat uses Max vs Last, Instant vs Range, time overrides |

Suppose a panel uses:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

When moved to Explore, verify that **dashboard variables interpolated properly**. If Explore lacks the same variable context, use the **interpolated query or valid fixed selectors for diagnosis**; do not assume `${service:regex}` works everywhere/across all versions.

### 6.2. Query Type Determines Which Numbers You See

- **Range query:** series across multiple timestamps, suited for finding spike timing and trends.
- **Instant query:** result at one evaluation timestamp, suited for snapshots.
- **`rate(counter[5m])`:** requests/s calculated over a 5-minute window at each evaluation time.
- **`increase(counter[20m])`:** estimated increase over a 20-minute window, not a per-second rate.
- **`max_over_time(gauge[20m])`:** peak gauge samples within the window, distinct from `max(gauge)` across series at a single timestamp.

Switching a Range chart to an Instant query or changing a rate window alters **the data question asked**, not merely presentation. Keep the original query as a baseline before editing.

## 7. Going from a Metrics Panel to Loki Explore

When 5xx ratio climbs, a logical next step is viewing **logs for the same service and time window**. Two practical paths exist:

1. **Existing Logs panel/link:** click “View checkout logs” from the metrics panel, or use Grafana/plugin drilldown features if supported.
2. **No automatic link:** open Explore, pick the Loki data source, and apply filters using actual labels; then build a tested Panel link/Data link for next time.

### 7.1. Illustrative LogQL

Suppose Loki has stream labels `environment` and `service`:

```logql
{environment="prod", service="checkout"} |= "timeout"
```

Filter `|= "timeout"` finds **log lines containing the literal string**. Use Logs mode/visualization to read timestamps and messages. To count **log lines containing timeout over a 15-minute window**:

```logql
sum by (service) (
  count_over_time(
    {environment="prod", service="checkout"} |= "timeout" [15m]
  )
)
```

The output of `count_over_time` is **log lines/15m** evaluated at a point in time, **not automatically HTTP 5xx request count**. One request can emit multiple logs or zero logs; choosing Loki vs metrics depends on the investigative question.

### 7.2. A Link Carrying Selectors to Loki Differs from Opening a Prometheus Query

Opening Explore from a **Prometheus panel** helps inspect **PromQL**. It does not mean Grafana automatically converts:

```text
Prometheus service="checkout"
        ↓ automatic?
Loki {service="checkout"}
```

into a valid LogQL query. Moving to Loki requires a **configured correlation/link mechanism** or the engineer actively picking Loki and writing a query. Label names can differ too, e.g., Prometheus uses `service` while Loki uses `app`.

### 7.3. Opening Logs from an Anomalous Point

If the on-call engineer clicks the 10:12 point on a Time series:

- You need that series's **service/environment**.
- You need the **time range around 10:12** or the locked incident window; avoid defaulting to current “Last 1h”.
- You need a valid, sufficiently narrow LogQL selector.
- The link should clearly state it opens **Logs**, not promise that a metric point resolves to one single log line.

When data links lack click-relative windowing, keep the **dashboard absolute time range** and let the engineer zoom in Explore. Never insert unsupported math expressions into URLs.

## 8. From Loki Log to Tempo Trace or External APM

A log may contain `trace_id` and `span_id` emitted via distributed tracing context.

Illustrative JSON data:

```json
{
  "timestamp": "2026-12-08T03:12:41Z",
  "service": "checkout",
  "level": "error",
  "message": "payment dependency timeout",
  "trace_id": "4a7d1c9be60f4ab2bf627e931eab17d0",
  "span_id": "9cfd1208a35b61a4"
}
```

This Trace ID is **hypothetical**. If logs lack a trace ID, you cannot deduce **one unique trace** solely from `service=checkout` and a timestamp.

### 8.1. Derived Fields and Correlation

With Loki data sources, supported versions/configurations can define **derived fields** to extract `trace_id` from logs and create links to **Tempo** or another tracing source. If logs are JSON, check whether the plugin extracts from parsed fields, regex over log lines, or another mechanism.

Conceptual workflow:

1. Instrument services so logs contain a **real trace ID** belonging to the trace exported to Tempo/APM.
2. In the Loki data source, configure field extraction matching the **actual log format**.
3. Attach an internal link to the **Tempo data source** if supported by UI/plugin, or an external URL per the tracing system's contract.
4. Open a log with a trace ID, click the link, and confirm it opens the **exact trace**.
5. Test cases where logs **lack a trace ID**, have malformed IDs, trace retention expired, or viewers lack permissions.

**Derived fields do not create telemetry:** if Tempo never ingested the trace due to sampling, ingestion failure, or retention, the link may open without finding a trace.

### 8.2. Metric Exemplars

Prometheus/OpenMetrics can carry **exemplars** holding correlation info like trace IDs, if instrumentation, collectors, storage, and Grafana support it. An exemplar point on a Time series can link to the trace it represents.

**Not every metric sample has an exemplar**; nor does an exemplar automatically represent the request causing an entire spike. To investigate a specific request, cross-check timestamps, labels, and actual traces.

### 8.3. TraceQL Differs from Opening a Trace ID Directly

A TraceQL expression:

```traceql
{ resource.service.name = "checkout" }
```

searches for traces related to a service (subject to search capabilities, version, sampling/retention). It **does not directly open** a specific trace ID. Linking with `trace_id` must use the **Trace view/trace ID** route supported by Tempo or the destination APM tool. Prefer official plugin-generated links/navigation when available rather than guessing internal Trace view URLs.

## 9. Going Out to External Investigation Tools: Three Usage Patterns

Not every investigation finishes inside Grafana. Many organizations maintain separate runbooks, incident/ticketing tools, and APM/log searches.

| External system | Question resolved | Info to pass | Risks |
|---|---|---|---|
| **Runbook** | What to do when 5xx rises? | Incident type, service, environment when appropriate | Outdated runbook version or stale link |
| **Incident/ticket** | Who owns it, timeline, evidence? | Service, confirmed severity, From/To, dashboard/Explore links | URL exposes sensitive data; duplicate tickets |
| **APM/Tracing** | Which request or dependency is slow? | Trace ID/time/tenant per tool API | Wrong trace, sampling/retention loss |
| **External log search** | Which log line explains the error? | Service, env, query/time window, permissions | Incompatible query syntax |
| **Deploy/release tool** | Did a release coincide with the error timestamp? | Service, env, time, and version if available | Coincidence in time does not prove causation |
| **Inventory/on-call** | Who is the service owner/on-call? | Service ID or ownership key | Service name mismatch, stale owner data |

### 9.1. Runbook Link

Runbook URLs typically **require little dynamic data**:

```text
https://runbooks.example.invalid/services/checkout/http-5xx
```

This is an **illustrative URL**, not a real address. If multiple services have separate runbooks, maintain a **governed `service → URL` mapping**. Never let arbitrary log values control the link's domain.

### 9.2. Link to an External Tool's Search Page

An external system may accept `service` and `environment` via query parameters:

```text
https://investigate.example.invalid/search?service=checkout&environment=prod
```

**There is no universal standard** for parameter names, time formats, or query syntax across APM, ticketing, and log search tools. For links to work reliably, read the **destination tool's URL contract** per org guidelines and test with verified data.

### 9.3. Ticket-Creation Links Should Not Infer Severity Automatically

A red Stat only proves a **display threshold** was crossed per panel configuration; it does **not** prove a P1 incident or that Grafana Alerting fired. If a ticket form link includes a `severity` field, let the on-call/triage engineer confirm it or read from an authoritative severity source rather than assigning severity by panel color.

## 10. What Data Can Be Used When Building Links?

### 10.1. Dashboard Variables

Expressions like `${service}`, `${environment}` typically represent **dashboard variable values**. In URLs, escape for **URL**, not regex:

```text
https://investigate.example.invalid/search?service=${service:percentencode}&env=${environment:percentencode}
```

This is a **conceptual pattern**; verify `:percentencode`, interpolation, and the real URL on your running version/link type. A Multi-value `service` variable requires passing **multiple values** in whatever format the external tool supports; do not assume `checkout,catalog` acts as two parameters.

### 10.2. Data Link Variables by Point/Field/Row

In Data links, Grafana provides common context variables:

| Illustrative expression | Context provided | What to verify |
|---|---|---|
| `${__value.raw}` | Raw value of clicked cell/point | `0.042` is a ratio, **not a service** |
| `${__value.time}` | Timestamp attached to a point, if supported | Unit/format and existence |
| `${__field.name}` | Name of clicked field | Is it a metric name or just an alias? |
| `${__field.labels.service}` | `service` label if field carries that metadata | Does label truly exist in this frame/series? |
| `${__data.fields["service"]}` | Value of `service` column in same row, if panel type supports | Are Table field name/type accurate? |
| `${__data.fields["trace_id"]}` | Row's `trace_id` field, when present | Valid format, non-empty |
| `${__series.name}` | Series name, if visualization supports | Display name may not be service ID |

**Do not pick an expression arbitrarily and assume every visualization populates it.** Data link variables depend on panel type, field, and version. In Tables, row fields are usually handy; in Time series, series labels or timestamps are often more natural.

### 10.3. Example Error from Using the Wrong Value

Table:

| service | env | error_ratio |
|---|---|---:|
| checkout | prod | 0.042 |
| catalog | prod | 0.003 |

If a link is attached to `error_ratio` and uses:

```text
https://investigate.example.invalid/search?service=${__value.raw}
```

clicking checkout **can send `service=0.042`**, completely wrong. When same-row fields are supported, replace with `service` context:

```text
https://investigate.example.invalid/search?service=${__data.fields["service"]}
```

**Inspect the generated URL**, especially escaping, post-transformation field names, and permissions. If `environment` is also in the row, consider pulling `env` from the row too instead of assuming the dashboard is always `prod`.

### 10.4. Field Aliases and Transformations Affect Data Links

A Table may use **Organize fields** to rename `service` to “Service”. Depending on transformation/field context, an expression referencing `__data.fields["service"]` may fail to locate the field.

Safe workflow:

1. Determine the **actual field name in the output frame**.
2. Choose link variables from **existing fields**, not solely initial query column names.
3. Test the link on **two different rows**.
4. Whenever modifying schemas/transformations, re-run Data link tests.

## 11. Passing Time Ranges: The Most Critical Investigation Context

### 11.1. Relative vs Absolute Time

A “Last 15m” dashboard suits continuous live monitoring, yet a link to an external tool clicked **two hours after a spike** cannot rely on “Last 15m” to reproduce the event.

- **Live monitoring:** relative time range works if the goal is always latest data.
- **Investigating a past incident:** lock **absolute From/To** before opening the link, or build a window around the event using supported mechanisms.
- **Postmortem/tickets:** store timestamps with explicit timezone/format.

Hypothetical incident example: **December 8, 2026, 10:05–10:20 in Asia/Ho_Chi_Minh (UTC+07:00)**. The corresponding UTC span is **03:05–03:20Z**. External tools' URLs may expect epoch milliseconds, epoch seconds, or ISO 8601 — **never guess units without checking the contract**.

### 11.2. Grafana URL/Time Variables

In Grafana versions/data link contexts that support them:

```text
${__url_time_range}
${__all_variables}
${__from}
${__to}
```

- `__url_time_range` provides **time range parameters formatted for URLs** (which may already include a leading `?`).
- `__all_variables` provides current `var-...` parameters.
- `__from` / `__to` typically represent internal timestamps; verify format and unit in the active feature.

For **linking to another Grafana dashboard**, UI options **Keep time range / Include current template variables** can be used when available. For **external tools**, do not assume they understand Grafana's `from`, `to`, or `var-service`; translate to their specific URL contracts.

### 11.3. URL Separators and Encoding

If `__url_time_range` already generates `?from=...`, adding another `?` yields invalid `??from=...`. If the URL already has a query string, join with `&` rather than opening another `?`.

An illustrative pattern when Grafana supports the relevant variables:

```text
/d/<uid>/<slug>${__url_time_range}&${__all_variables}
```

This pattern **is not universal**: adjust if variables are empty or interpolation differs. For external links, prefer the UI link editor and inspect the final URL; never paste unencoded raw strings just because they worked for `checkout`.

### 11.4. Panel Time Overrides and Point Timestamp

A panel may have its own **Relative time override** or **Time shift**. A link reading the **dashboard time range** may not match the panel's actual query window. Point-based Data links can provide the clicked point's timestamp if supported, yet passing a single timestamp does not automatically generate a ±5 minute window.

When opening the exact event is needed:

1. Note the **point timestamp** or zoomed panel window.
2. Verify what the link's supported time variables actually emit.
3. Use corresponding absolute bounds in Explore/destination tools.
4. When the link editor lacks an official window calculation feature, **do not invent URL arithmetic syntax**; let the on-call engineer adjust the range in Explore.

## 12. Multi-Value, All, and URL Escaping

### 12.1. Three Different Types of Escaping

| Context | Example | Meaning |
|---|---|---|
| **Regex** in PromQL/LogQL | `service=~"${service:regex}"` | Escapes regex metacharacters; handles multiple values per context |
| **SQL string literal** | `service IN (${service:sqlstring})` | Quotes/escapes strings per SQL |
| **URL query value** | `service=${service:percentencode}` | Encodes values so `&`, spaces do not break URLs |
| **Grafana dashboard query params** | `${service:queryparam}` | Generates `var-service=...` parameters per supported feature |

Do not use `:regex` instead of URL encoding, or `:raw` merely to “make the link work”. Values like `api.v2`, `checkout & payment`, or routes with `/` and `?` must be handled according to destination context, not display appearance.

### 12.2. Multi-Value

When `service` selects `checkout` and `catalog`, Grafana dashboards can use repeated parameters:

```text
?var-service=checkout&var-service=catalog
```

The `${service:queryparam}` formatter in supported contexts can generate those `var-` key/value pairs directly, so **do not wrap `var-service=` in front of it**. However, an external APM tool may expect `services=checkout,catalog` or a JSON filter in a single query string — follow its contract rather than copying Grafana syntax across.

### 12.3. Include All

`All` may expand to a value set, a custom all value, or a plugin/variable-defined wildcard. A link to an external tool must know **what `All` means**. Passing literal `All` as a service name may return No data or query out of bounds. When linking from **a Table row**, prefer passing that row's specific service rather than a dashboard variable stuck at `All`.

### 12.4. URL Length and Large Data

If Multi-value picks hundreds of pods, long query strings can exceed browser/proxy/tool limits or trigger massive queries. Limit selected values, target a specific object, or use the external tool's official saved-search/server-side filter mechanism if available. Never cram full log contents or stack traces into URLs solely for convenience.

## 13. Creating a Panel Link to a Runbook and a Data Link to an Investigation Page

### 13.1. Panel Link: HTTP 5xx Runbook

**Goal:** upon seeing the “HTTP 5xx ratio” panel, the on-call engineer has a clear path to response procedures.

Workflow:

1. Verify the real org-managed runbook URL, owner, and document version.
2. Open the Panel editor/links menu per your running version's UI.
3. Add a **Panel link** with a clear title such as “Runbook – HTTP 5xx”.
4. Pass `service`/`environment` if the runbook accepts parameters.
5. Open in a new tab only when on-call UX benefits from keeping the dashboard visible.
6. Test the link with a viewer account across staging/prod environments.

A runbook link **must not silently call state-mutating APIs**; if a URL points to a state-changing action, treat it as fundamentally distinct from read-only navigation and enforce proper controls/confirmations on the target tool.

### 13.2. Data Link: Table Service → External Log Search

Suppose a Table has:

| service | environment | errors_5xx |
|---|---|---:|
| checkout | prod | 57 |
| catalog | prod | 3 |

Design link using row context (illustrative):

```text
https://logs.example.invalid/search?service=${__data.fields["service"]}&env=${__data.fields["environment"]}
```

This is an **interpolation syntax sketch**, not a guarantee of automatic URL encoding across every version/plugin. A link is only verified after:

- Clicking `checkout` → URL carries `checkout`/`prod`.
- Clicking `catalog` → URL carries `catalog`/`prod`.
- Values containing spaces or `&` retain their **exact meaning after decoding**.
- The external tool accepts parameter names and time formats per contract.
- Viewer accounts hold valid permissions for those logs.

If the panel link editor provides a verified **data field formatter** to URL-encode values, use it. Otherwise, prefer the destination tool's official integrations/links rather than injecting unvalidated strings.

### 13.3. Data Link: Trace ID → APM

If a Table has a `trace_id` field, a link can carry the ID to APM:

```text
https://traces.example.invalid/trace/<trace-id>
```

However, the real path must follow the **destination APM's router/API and ID format**. If the Tempo plugin provides **internal links**, prefer them to avoid hard-coding UIDs/paths. Trace IDs **are not secrets by default**, yet may still be sensitive business data per policy; avoid broadcasting them unnecessarily.

## 14. Avoiding Syntactically Safe Links That Are Semantically Wrong

### 14.1. Valid URL, Wrong Target

A Stat has raw `0.042`, yet the data link passes `service=0.042` due to misusing `__value.raw`. The link opens, yet log queries return empty. Fix by pulling `service` from an actual label/field/variable.

### 14.2. Right Service, Wrong Environment

Overview shows `prod`, yet the external link defaults to `staging`. The on-call engineer sees “zero errors” and thinks the system recovered. Pass `environment` explicitly and verify tenant/source.

### 14.3. Right Service, Wrong Time

Overview frames yesterday's spike; the external tool opens “Last 15m”. Pass absolute From/To per contract and matching timezone.

### 14.4. Right Metric, Wrong Unit

Panel displays `4.2%` from raw `0.042`, while the external page receives `0.042` and reads it as `0.042%`. If passing numeric values into tickets/thresholds, document the **raw domain and unit** explicitly instead of inferring units from formatted text.

### 14.5. Right Trace ID, Missing Permissions or Expired Retention

The link may open the right Tempo/APM screen yet show no trace. That **does not prove the ID did not exist during the incident**: sampling, retention, ingest delay, tenant mismatch, and permissions can all be causes.

## 15. Safety, Permissions, and Data Control When Leaving Grafana

### 15.1. A Link Grants No Additional Permissions

- Dashboard/folder permissions determine who views/edits dashboards.
- Datasource permissions and backend tenant isolation determine who can query metrics/logs/traces.
- External tools maintain **their own accounts, SSO, or RBAC**.
- Passing `service=prod` or `tenant=x` in a URL **does not** bypass backend policies.

Do not merely hide a Panel link from unauthorized users and treat that as security. Navigation links and data access permissions are two independent layers.

### 15.2. Never Put Secrets/PII in URLs

URLs enter **browser history, access logs, proxies, analytics systems, referrer headers**, or get shared in tickets/chat. Restrict:

- API keys, access tokens, passwords, session tokens.
- Email addresses, phone numbers, sensitive log content.
- Raw SQL/queries holding unapproved data.
- Trace URLs carrying sensitive tenant/context if the external tool is unapproved.

When large or sensitive data must be passed, use authenticated workflows/tools per policy; never base64-encode or URL-encode data and pretend it is secured. **Encoding is not encryption.**

### 15.3. Prevent Open Redirects and Untrusted Links

If a field/log can contain user-supplied URLs, **never automatically use that raw value as the destination host**. Allow only approved domains/routes, enforce HTTPS, avoid unwanted schemes, and prevent data links from opening malicious pages.

If a data link leads to a tool supporting write/delete/edit actions, navigation must never silently trigger risky mutations from clicking a single data point; the destination tool must enforce permissions and explicit confirmation.

### 15.4. Share Minimal Context

A runbook link only needs `service` and error class; do not send all variables if they include `customer_id` or `tenant_secret`. A Tempo link only needs a valid trace ID/tenant; do not stuff the entire log message in.

**Minimization rule:** pass only fields required for the next action, to approved domains, under proper permissions.

## 16. Performance and Reproducibility When Opening External Tools

A link from an overview panel to Loki or an external log search can inadvertently open a tenant-wide 30-day scan. This is both slow and costly.

Design with:

1. Sufficiently narrow `service`/`environment`/`namespace`.
2. From/To around the suspected window, optionally adding a modest buffer for ingestion delay.
3. Filters on indexed fields or proper stream labels, avoiding overly broad regexes.
4. Backend result limits/pagination; **UI LIMIT alone** does not automatically reduce backend scanning.
5. Explicit timezone/units if the external tool uses a different timezone.
6. Links to **verified dashboards/queries** stored in tickets, rather than screenshots lacking labels/time.

**Reproducibility:** links with absolute time ranges suit postmortems better than “Last 1 hour”. Still, data can expire past retention; for major incidents, preserve evidence under your organization's data retention workflow rather than trusting URLs forever.

## 17. Diagnosing When Clicking a Link Fails to Find Evidence

| Symptom | Possible cause | Check step |
|---|---|---|
| No “Explore” menu item in panel | Visualization/plugin/version/permissions do not support it there | Check actual UI, use Explore manually or supported links |
| Explore opens wrong data source | Incomplete state transfer or different panel source | Select right datasource, compare query ID/selector |
| Explore returns different results than panel | Transformations, Value options, Unit, time override | Compare raw frames/queries vs post-transformations |
| Clicking Table `checkout` searches `catalog` | Hardcoded link or wrong row field reference | Inspect post-click URL and actual field name |
| Link carries `service=0.042` | `__value.raw` is error ratio, not service | Pull label/service column or proper variable |
| External query returns No data | Wrong env, time, label, retention, auth, or actually missing data | Check layer by layer; never treat No data as 0 |
| URL receives only half of a service with `&` | URL value unencoded | Use appropriate formatter/link builder |
| Multi-value turns into literal string `All` | Misunderstood variable interpolation | Inspect real URL and destination tool contract |
| Trace link opens with no trace | Invalid ID, sampling, retention, tenant, or permissions | Check log ID, plugin, source, and policy |
| Log timestamps differ from Metrics | Timezone, event time/ingest time, overrides | Compare absolute timestamps and delay |
| External URL too long | Too many values selected or long query/log stuffed in | Reduce context or use official saved search |
| Viewer access denied | Backend RBAC/SSO | Verify proper permissions; do not bypass |

### 17.1. Layer-by-Layer Debugging Flow

```mermaid
flowchart TD
    A[Click from panel does not lead<br/>to expected evidence]
    B{Did destination/URL open properly?}
    C[Check link type, UID/path,<br/>domain, encoding, permissions]
    D{Right service / environment<br/>and field context?}
    E[Check variable vs row/labels,<br/>__value.raw, multi/All]
    F{Time range and<br/>timezone accurate?}
    G[Check From/To, overrides,<br/>point/ingest timestamps]
    H{Query and datasource<br/>at destination accurate?}
    I[Check selector, query mode,<br/>plugin, labels, permissions]
    J[Check missing telemetry,<br/>sampling, retention, No data]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

## 18. Pre-Deployment Testing Matrix

Do not test only a single link with one simple service name. Test behavior across multiple states.

| Scenario | Action | Result to verify |
|---|---|---|
| Prometheus panel | Open Explore from 5xx panel | Query, datasource, time range match or differences noted |
| Table row `checkout` | Click link to log search | Exact `checkout`/`prod`, not hardcoded `catalog` |
| Table row `catalog` | Click another row | Exact `catalog`, does not repeat `checkout` |
| Multi-service Time series | Click a `checkout` point | Link captures right series and timestamp per panel feature |
| Service `api.v2` | Click with dot | Does not corrupt regex or URL |
| Service containing `&` | Click with URL special char | Value is not split into another parameter |
| Multi-value | Select `checkout`, `catalog` | Destination tool receives multiple values properly if supported |
| Include All | Select `All` | Does not interpret `"All"` as a literal service |
| Historical incident | Set yesterday's absolute range | Explore/external tool shows exact period |
| Loki log with trace ID | Click trace link | Opens exact ID/tenant, not service search |
| Loki log lacking trace ID | Click/observe | Does not produce empty or bogus trace ID URL |
| Tempo lacks trace due to sampling | Open trace link | Shows reasonable No data, does not claim no request occurred |
| Viewer without permission | Open link to restricted source | Properly blocked by destination tool |
| Grafana/plugin upgrade | Open all links after import/provision | Data link variables and UI still work |
| Hidden/renamed field via transformation | Click Table link | `__data.fields[...]` still points to right field |

## 19. Provisioning and Managing Links as Part of the System

With dashboard-as-code or provisioning, links must also be version-controlled, not just panel queries:

1. **Save link configuration** matching the target Grafana schema/version; never fabricate JSON for Explore state or data links.
2. **Use clear titles** for every link; distinguish Explore, Runbook, Logs, Trace, and Incident ticket.
3. **Manage external domains per environment** (dev/staging/prod), preventing staging links from jumping to production unexpectedly.
4. **Never hard-code secrets or PII** in dashboard JSON.
5. **Maintain variable/field name contracts**: changing `service` to `app` or `trace_id` to `traceId` can break links.
6. **Check exports/imports and plugin capabilities** after upgrades; Explore URLs may use different state schemas across versions.
7. **Test with actual viewer accounts**, not just admin accounts.
8. **Keep return links to the source dashboard** or clear breadcrumbs/paths when jumping to Explore or external tools.

### 19.1. Why Not Hard-Code Explore State URLs?

Explore can encode **queries, data sources, panels/panes, and time** in structures that change across versions, modes, or plugins. A URL copied from an older environment may open wrongly or fail in a newer one.

When the goal is opening a panel's query **within the same Grafana**, prefer the **UI-supported Explore command**. When sharing a configured Explore search, use the **Share/Copy link** generated by that version, then verify on the target instance/permissions. Never invent an `/explore?query=...` pattern assuming every plugin understands it.

### 19.2. Distinguishing Native Features from Extensions

Grafana, plugins, and external tools may support **correlations**, **derived fields**, **exemplar links**, or dedicated investigative workflows. Use them only when:

- The running version **includes the feature**;
- The plugin is installed and properly configured;
- Required fields/labels **actually exist**;
- Viewers hold **permissions** at source and destination;
- Clicking generates the **exact query/trace** with matching time context.

If any condition is missing, a clear Panel link or instructions for manual Explore investigation is far more reliable than an unverified “smart” link.

## 20. Lab Exercise: From 5xx Spike to Logs, Traces, and Runbook

**Hypothetical scenario:** Dashboard `Checkout Observability` has Prometheus and Loki; Tempo is integrated for a subset of requests. The simulated incident took place **December 8, 2026, from 10:05 to 10:20 in Asia/Ho_Chi_Minh**. The organization maintains a runbook and an external log search tool; real URLs are provided in the lab environment.

### Part A — Inspecting from Panel to Explore

1. Prepare an **HTTP 5xx ratio** Time series from Prometheus using real counters/labels in your test environment.
2. Select `environment=prod`, `service=checkout`, and an **absolute time range** spanning 10:05–10:20.
3. Open the panel menu and test **Explore/Open in Explore** if available.
4. Record: data source, interpolated PromQL, From/To, step/rate window, and series count; compare with the original panel.
5. Run separate queries for the 5xx numerator and requests denominator; explain why raw ratio `0.042` displays as `4.2%`.
6. If Explore drops panel transformations, compare raw data in Explore against post-transformation frames via Inspect.

### Part B — Creating Two Link Types on Panels

7. Add **Panel link “Runbook – HTTP 5xx”** pointing to an approved test runbook without passing tokens or log messages.
8. Create a Table with `service`, `environment`, and `error_ratio` columns for at least two services.
9. Add **Data link “Find logs for this service”** to the Table, capturing **the row's** service/environment when supported by the panel.
10. Click two different rows and compare actual URLs; verify `__value.raw` of `error_ratio` is not used as service.
11. Test service names containing `.` or `&`; confirm escaping/encoding preserves meaning.

### Part C — Loki and Tempo Drilldown

12. Open Loki Explore with the incident's service/environment and absolute range, searching `timeout` via LogQL.
13. Compare the log query with LogQL metric query `count_over_time`; state clearly why **log lines** differ from HTTP error request counts.
14. If logs contain `trace_id`, use the configured derived field/link to open the corresponding trace in Tempo.
15. If no trace is found, list possibilities: sampling, retention, wrong ID, missing permissions, or ingest delay; never conclude “no request occurred”.
16. If metrics carry exemplars with trace IDs, test the exemplar → trace link and compare timestamp/label context.

### Part D — External Tools, Security, and Operations

17. Create a link to the external log search tool per its real contract; pass service/environment/time range in the **exact units it accepts**.
18. Test a link without passing time and observe why the tool opens Last 1h, missing the incident; fix using an absolute range.
19. Test with a low-privilege viewer account; ensure the link never bypasses RBAC/tenant rules.
20. Verify the link contains no secrets/PII and never derives arbitrary domains from log data.
21. Put link config into your dashboard save/provisioning workflow and retest after reload or import into a test instance.
22. Write a short summary stating the **detecting panel, Explore query, evidence logs/traces, relevant runbook, and data limitations**.

### Pass Criteria

| Competency | Evidence to present |
|---|---|
| Panel → Explore | Accurate data source/query/time, able to spot unpreserved context |
| Right link type | Distinguishes Explore menu, Panel link, and Data link |
| Point/row context | Service, environment, timestamp/trace ID taken from real sources |
| Escaping/encoding | URL intact with `&`, regex does not misinterpret `.` |
| Time semantics | Preserves absolute From/To and understands timezone/epoch units |
| Metrics → Logs | Locates Loki logs with right service/time; does not equate log count with HTTP count |
| Logs → Traces | Opens real trace ID via supported link, handles missing traces properly |
| External investigation | Runbook/log search links match contract and approved domain |
| Security | No leaked secrets; backend RBAC still enforced |
| Governance | Links tested after provisioning/upgrade with clear return path |

## 21. Knowledge Self-Check

1. When should you use **Open in Explore** rather than manually building an Explore URL link?
2. Why might a panel with queries A/B and Calculate field display a different number than what opens in Explore?
3. How do Panel links and Data links differ on a Table with three service rows?
4. When clicking cell `error_ratio=0.042`, what is `__value.raw` usually? May it be used as a service ID?
5. Why does a Prometheus metric point not automatically point to a specific log or trace?
6. When moving from Prometheus to Loki, why can you not assume both share a `service` label?
7. What conditions must a `trace_id` in a log meet to open Tempo Trace view?
8. How do `__url_time_range` and `__all_variables` differ in purpose?
9. When an external link opens “Last 1h” instead of yesterday's spike window, which layer needs fixing?
10. Why does `checkout & payment` need URL encoding while `api.v2` in a regex needs different escaping?
11. Is Grafana Multi-value automatically compatible with an external APM tool's filters?
12. Does merely hiding a Panel link to production protect production data?
13. Why must access tokens never be placed in URL query strings even when percent-encoded?
14. When Tempo cannot find a trace for an ID from a log, can we conclude that request never happened?
15. Why must a link from a panel with a time shift/relative time override be verified separately?
16. When upgrading Grafana/plugins, which components along the panel → Explore/external tool path can be affected?

**Hints:** (1) when transferring an existing query via native mechanisms; (2) transformations/field display may not carry over; (3) Data links carry row/point context; (4) `0.042`, no; (5) metrics are aggregates, requiring exemplars/log trace context; (6) different instrumentation; (7) valid ID, trace exported/within retention, permissions; (8) time vs variable set; (9) URL From/To per destination contract; (10) URL encoding differs from regex escaping; (11) no; (12) no, backend RBAC protects it; (13) URLs can be logged/shared, encoding is not security; (14) no; (15) panel query time may differ from dashboard; (16) query state, plugins, variable interpolation, field names, URL contracts, and permissions.

## 22. Key Takeaways

**Going from a panel to Explore or external investigation tools** is the step from visual signals to **verifiable queries, evidence, and investigative actions**. Use Grafana-supported **Explore** features to open a panel's query when suitable; use **Panel links** for general actions like runbooks, **Data links** when capturing the exact row/series/point is required, and **derived fields/exemplars** when a real `trace_id` links Loki–Tempo. Always verify **service, environment, data source, raw units, timestamps, From/To, and encoding**, especially when crossing from Prometheus to LogQL/TraceQL or external systems. Links do not replace backend permissions, do not guarantee data remains within retention, and do not alter metric statistics. A link is only complete when it opens the right target, returns the right **incident context**, and moves on-call engineers closer to root cause rather than merely opening a webpage.
