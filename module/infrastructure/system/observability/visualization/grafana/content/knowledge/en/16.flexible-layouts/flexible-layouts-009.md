# Keeping Time Controls and Filters Easy to Recognize

## 1. Objective: Viewers Must Know Which Data They Are Looking At

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible datasources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents. In the **Flexible Layouts** chapter, this lesson tackles a seemingly small visual detail with massive impact on reliability: **can users immediately see and understand the active time range and filters?**

Imagine a checkout dashboard displaying `5xx error rate = 0.2%`. The on-call responder concludes production has recovered, yet in reality:
- The `environment` filter is still set to `staging`.
- The time picker is on **Yesterday**, not **Last 15 minutes**.
- One individual panel has a **Last 24 hours** time override.
- Another panel’s query hardcodes `service="catalog"`, even though the top selector reads `service=checkout`.

Every panel may return valid data; **the overall conclusion is still wrong** because the viewer does not know the real scope. Good design answers three questions clearly right where reading starts:

1. **When?** Time range, timezone, freshness.
2. **Where / which entity?** Environment, cluster, namespace, service, region, route, or tenant depending on system.
3. **Same scope?** Which panels obey shared filters, and which panels have explained exceptions?

After this lesson, you can arrange the time picker, refresh, and dashboard variables visibly; design cascading filters; verify filters actually affect queries; preserve context on drilldown; and avoid mistakes from defaults, hidden filters, `All`, multi-select, or panel time overrides.

> **Note:** Control bar placement, variable types, URL behavior, refresh options, and matchers can differ across Grafana versions or datasource plugins. Examples describe general principles and common configs; verify on your running Grafana version before applying to production dashboards.

## 2. Three Context Layers Viewers Need to See

Dashboard filters are more than a row of dropdowns. Context must suffice for viewers to interpret every measurement:

| Context Layer | Content | Display Example | Why It Matters |
| --- | --- | --- | --- |
| **Time** | From/To, relative/absolute, timezone, refresh | `Last 30 minutes · UTC+7 · Refresh 30s` | Avoid reading stale data as current or misaligning timestamps |
| **Entity scope** | Environment, cluster, service, region, route | `prod / payments-cluster / checkout / All routes` | Avoid mixing staging, production, and multiple services |
| **Exceptions & completeness** | Panel time overrides, hardcoded query filters, pipeline lag, No data | `Latency uses last 1h`, `Logs ingest 1–2m late` | Avoid assuming all panels share one timeframe and sample set |

Viewers usually scan from dashboard title to variables/time picker, then down to the first KPIs and Time series. **Keep context near decisions**: the time picker and overview filters must stay visible or quick to reach; exceptions must be labeled directly on the panel using them rather than buried in the editor.

A sensible starting layout:

```text
CHECKOUT — Production observability
[Environment: prod] [Cluster: payments] [Service: checkout] [Route: All]
                                              [Last 30 minutes] [Refresh: 30s]

CURRENT SITUATION
[5xx rate (%)]  [p95 latency (ms)]  [Requests/s]  [Sample age (s)]

SCOPING
[Errors by route]     [Latency by instance/version]

EVIDENCE
[Explore related logs]     [Open trace details]
```

This is a **conceptual diagram**, not a guarantee every Grafana version places controls on one line in exact pixel order. When the UI reflows on narrow screens, keep **clear labels, short access paths, and easily verifiable context**.

## 3. Distinguishing Time Range, Refresh, and Calculation Windows

These three concepts frequently appear together in the editor and are easy to mix up:

| Control / Setting | What It Controls | Example | What It Does NOT Mean |
| --- | --- | --- | --- |
| **Dashboard time range** | Time span panels query unless overridden | `Last 30 minutes` | `rate()` window is always 30 minutes |
| **Auto-refresh** | Interval between dashboard data reload requests while open | `30s` | Backend gets new samples every 30 seconds |
| **PromQL range window** | Historical samples used to compute one point | `rate(http_requests_total[5m])` | Refresh = 5 minutes |
| **Query step/interval** | Evaluation step/resolution of points in a range query | `1m` | Scrape interval is definitely 1 minute |
| **Panel time override** | Panel intentionally using a different span than the dashboard | `Last 24h` for baseline | All panels display 24 hours |
| **Ingestion lag / Now delay** | Backend ingestion delay or display window intentionally ending early | `now-2m` | Data ingests faster by changing the UI |

For example, a dashboard picks `Last 30 minutes`, sets `Refresh = 30s`, and runs Prometheus `rate(...[5m])`. Each refresh requests a series over the last 30 minutes where **each rate point** uses a 5-minute window. Viewers must never call that “30-minute error count” when the query actually returns **requests/second**.

### 3.1. Relative Time vs. Absolute Time

- **Relative time** such as `Last 15 minutes` or `now-30m to now` fits on-call monitoring because the window slides with current time.
- **Absolute time** such as `2026-12-08 14:00` to `2026-12-08 14:30` fits investigating a past incident and sharing evidence. Always note **timezone** so others do not misread timestamps.
- To view **30 minutes of settled data ending 2 minutes ago**, use `From: now-32m`, `To: now-2m`. Changing only To while leaving `From: now-30m` shrinks the window to 28 minutes.

Do not treat these example offsets as fixed system latency specs; pick offsets based on observed datasource freshness.

## 4. Placing Time Picker and Filters Where Easily Recognized

### 4.1. Position and Priority Order

At the top of the dashboard, prioritize controls governing **overall viewing scope**: environment, service, and time range. Granular filters like route, pod, instance, or trace ID should appear only when genuinely used—avoid greeting users with a wall of 15 hard-to-read dropdowns.

Suggested layout:

1. **Dashboard title** stating the subject/scope clearly, e.g., `Checkout service · metrics/logs/traces`.
2. **Broad-impact variables** like `Environment`, `Cluster`, `Service`, `Region` in a prominent variables bar.
3. **Time picker and auto-refresh** reachable at the top of the dashboard; never tuck time-range changes behind an unrelated panel.
4. **Brief description** noting scope exceptions, data limits, or runbook links.
5. **Top panels** reflecting current selections; any panel intentionally ignoring global filters must label its exception.

Not every Grafana configuration lets you **drag the time picker** anywhere. When native control placement cannot be customized, keep context readable via **variable names, panel titles, and descriptions** instead of assuming every UI chrome piece is movable.

### 4.2. Variable Labels for Users, Not Only Query Authors

| Cryptic Technical Name | Suggested Label | Example Values |
| --- | --- | --- |
| `env` | **Environment** | `prod`, `staging` |
| `svc` | **Service** | `checkout`, `catalog` |
| `ns` | **Namespace** | `payments` |
| `loc` | **Serving region** | `ap-southeast-1` |
| `path` | **HTTP route** | `/payment`, `/checkout` |
| `tenant` | **Tenant / Account scope** (if permitted) | An authorized query ID |

Variable names in queries can stay short (`$env`), while display labels should tell newcomers **what is being filtered**. Never label a variable `Region` if values are **cluster cloud regions** when viewers might mistake them for customer geographic locations.

### 4.3. Do Not Make Filters “Invisible”

A completely hidden variable can still alter queries if referenced. That works for fixed internal technical constants, but **is inappropriate** when on-call responders must know whether the dashboard filters `staging` instead of `prod`.

If a hidden variable is unavoidable:

- Have a clear reason, such as an internal technical default.
- Never hide a condition that changes SLO meaning or affected user count.
- Display the effective scope in a **title, description, or field** when needed.
- Check viewer permissions and how variables pass when opening dashboards via links.

## 5. Designing Dashboard Variables: Which Type for What?

Grafana offers several variable types; exact types and options depend on version/datasource. Common ones include:

| Variable Type | Example | When Appropriate | Caution |
| --- | --- | --- | --- |
| **Query variable** | `service` list from label values/SQL | Entity catalog evolves with data | Options query must use right datasource, time scope, and permissions |
| **Custom variable** | `prod, staging` | Small, fairly static set | Does not auto-update when new environments appear |
| **Constant variable** | Fixed region/query convention code | Avoid repeating technical strings | Should not hide critical scope viewers need to see |
| **Text box variable** | User-entered Request ID or search string | Investigating a specific target | Validate/escape syntax; avoid overly broad inputs |
| **Data source variable** | Pick a compatible datasource | Dashboard spans equivalent backends | Does not guarantee identical metrics/labels across datasources |
| **Interval variable** | 1m, 5m, 15m | Users need to tune buckets/windows deliberately | Do not confuse interval with time picker or refresh |
| **Ad hoc filters** (when supported) | `cluster=prod-a` | Flexible key/value filtering on supported datasources | Does not auto-apply to every plugin; never hide from UI |

**Crucial point:** creating a variable does not mean **every query automatically uses it**. Each panel must reference the variable properly, or the datasource must support clear filtering semantics. Filtering inside the query often differs from merely hiding fields post-query with transformations.

## 6. Ordering Variables by Dependency Relationships

A dashboard may define:

```text
Environment → Cluster → Namespace → Service → Route
                    ↘ Region (if meaningful separately)
```

This is only an example: in one architecture, a service runs across clusters while routes belong to a service; in another, relationships differ. **Filter order must reflect the real model** rather than a rigid template.

### 6.1. Cascading Filters

If `Service` is meaningful only within `Environment` and `Cluster`, the `service` variable query should reference current parent values when supported by the datasource. This prevents picking `environment=prod` while the service dropdown still lists staging-only services.

Diagram:

```mermaid
flowchart TD
    A["Environment = prod"] --> B["Cluster: clusters in prod"]
    B --> C["Service: services in selected cluster"]
    C --> D["Route: routes of service"]
    D --> E["Panel queries with consistent filters"]
    A --> E
    B --> E
    C --> E
```

**Mandatory check:** change parent `Environment` and watch whether child variables reload options and keep **still-valid** values. If `Service` retains a staging-only value, panels can return `No data` and mislead viewers into thinking production has zero traffic.

### 6.2. Variable Refresh Config Differs from Dashboard Auto-Refresh

Query variables can be configured to **Refresh** on dashboard load or time range change, depending on version. That **does not mean** dropdowns fully reload on every dashboard auto-refresh. If a newly deployed service is missing, check **variable refresh timing**, options query, and datasource—lowering dashboard refresh from 1m to 5s will not fix every case.

### 6.3. Invalidated Values

When a service or route disappears after a change:

- Viewers should be able to tell **which value is currently selected**.
- Child variable option queries should reflect currently valid values where appropriate.
- A **No data** state should be checked alongside label lists and time range, never auto-interpreted as “0 errors”.
- If a dashboard deep link passes a deleted service, handle it clearly by re-selecting or indicating the scope is unavailable.

## 7. Single, Multi-Value, and “All”: What Do They Mean?

Recognizable filters make clear whether **one value**, **multiple values**, or **all values within a scope** are active.

| Situation | Easy Misunderstanding | How to Clarify |
| --- | --- | --- |
| `Service = checkout` | Assumed to mean all services | Clearly show label/value `checkout` |
| `Service = checkout + catalog` | Assumed to be one service | Show multi-select indicator and check queries |
| `Service = All` | Assumed to span every environment/tenant | Label “All services **in selected environment**” |
| `Region = All` while panel hardcodes `region="ap"` | Assumed panel filtered all regions | Check queries and document exception |
| `Route = All` while variable fetches only first 100 routes | Assumed full system coverage | Verify options query and limits |
| No value selected / empty value | Assumed to mean All | Define empty selection clearly and inspect generated query |

### 7.1. Multi-Value and PromQL Matchers

In Prometheus, **exact match** selectors fit single values:

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
```

When `$service` allows **Multi-value** or **All**, regex matchers are commonly used:

```promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

This syntax **depends on how Grafana interpolates variables for Prometheus**, special `All` values, and label conventions. Check the final query in Inspector/Explore. Do not convert every selector to regex blindly; an overly broad `All` can spawn huge series counts or pull data outside the viewer’s intended scope.

### 7.2. Custom All Value Does Not Always Mean “All Data”

Some versions allow defining a **Custom all value**. Setting `.*` on a regex matcher may match many label values, yet does not guarantee all series, tenants, or unlabeled data are covered. In SQL, `All` may need a dedicated query branch or interpolation mode rather than passing a literal string `'All'`.

**Before saving:** test queries across **single value, two values, All, and an invalid value**. Inspect series/row counts and actual scope.

## 8. A Visible Filter Is Not Automatically Used by Every Query

Grafana allows one panel to reference `$service` while another hardcodes `service="catalog"`. If the viewer picks checkout without knowing the exception, the dashboard blends two different systems onto one screen.

### 8.1. Prometheus Example Using Variables

Assume metrics have labels `environment`, `service`, and `status`, with dashboard variables `$environment` and `$service`:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

Error-rate panel sharing the same scope:

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[5m])
)
```

**Conditions for valid reading:** numerator/denominator share label set and window, traffic exists, and 5xx series are instrumented or No data is handled properly. With multi-select `service`, `by (service)` returns **per-service rates**—do not assume it shows an aggregate rate across all selected services. For an aggregate rate, compute **sum of numerators / sum of denominators** over the selection.

### 8.2. Loki Example with Shared Context but Different Labels

If Loki uses `service_name` instead of `service`:

```logql
{environment=~"$environment", service_name=~"$service"} |= "timeout"
```

This filters **log lines** containing `timeout`, not direct counts of failed HTTP responses. If Loki lacks an `environment` label, the query may return empty; rely on actual labels and tenant rules rather than assuming Prometheus and Loki share identical label names.

### 8.3. SQL Using Variable-Appropriate Interpolation

Hypothetical PostgreSQL example with table `http_request_events` and columns `event_time`, `environment`, `service`, `status_code`:

```sql
SELECT
  service,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND environment IN (${environment:sqlstring})
  AND service IN (${service:sqlstring})
GROUP BY service
ORDER BY errors_5xx DESC, service ASC;
```

`${environment:sqlstring}` and `${service:sqlstring}` are **illustrative Grafana variable interpolation**. The variable and datasource/plugin must support `sqlstring` formatting; verify `All`, empty selection, and escaping before use. Never inject free-form user input directly into SQL without understanding interpolation/escaping, and never rely on dashboard variables as a tenant security boundary.

Across all datasources, **identical variable names do not guarantee identical interpolation**. Inspect executed queries, not just top-bar dropdowns.

## 9. Aligning Time Across Panels Without Hiding Exceptions

By default, panels on a dashboard share the **dashboard time picker**. Still, there are valid reasons for a panel to use a different window:

- A `24h baseline` panel to compare against `Last 15 minutes`.
- A `Yesterday same hour` panel for daily cycles.
- A panel for slow-ingesting data intentionally **ending at `now-2m`** instead of `now`.
- A summary panel `Top errors in selected 30m` alongside a 2-hour trend Time series.

### 9.1. Labeling Rule for Exceptions

| Panel | Dashboard Time Picker | Panel Time Override | Clearer Title |
| --- | --- | --- | --- |
| Live 5xx rate | Last 30m | No | `Checkout 5xx rate (%) — last 30m` |
| Historical baseline | Last 30m | Relative 24h | `Checkout 5xx baseline — last 24h` |
| Top routes | Last 30m | No; counts over selected range | `Top routes by 5xx count — selected range` |
| Settled data view | Last 30m | Intentionally shifted end if configured | `Error count — data through T−2m` |

Do not force every panel into lockstep blindly; instead, **let viewers see clearly which panels differ and why**. If a title says `Last 30m` while the panel actually overrides to 24 hours, the title supplies false evidence.

### 9.2. Comparative Time Series Must Share the Same Time Axis

When viewing errors, latency, and traffic on one row, confirm:
- Their time ranges match when comparing point-by-point correlation.
- Timezones align; log/trace timestamps may arrive in UTC yet render in viewer timezone.
- Steps/query windows are sensible: `rate(...[5m])` vs. `rate(...[30m])` smooth differently even over the same range.
- No data is not turned into zero just to keep curves continuous.

In Grafana, dashboard time picker, panel query options, and time overrides interact but are not a single switch. **Inspect → Query** and **Explore** confirm actual queried ranges.

## 10. Timezones: Whose 14:10 Is It?

An incident at **14:10** Vietnam time may be recorded in telemetry sources as **UTC**. Users in other timezones or dashboards set to UTC see a different hour on the X-axis for **the exact same event**.

To avoid miscomparison:

1. Check whether the dashboard renders in **Browser local time**, **UTC**, or a version-supported chosen timezone.
2. When sharing an **absolute time range**, state the timezone explicitly: e.g., `2026-12-08 14:00–14:30 Asia/Ho_Chi_Minh`.
3. Keep links to Explore and logs/traces anchored to the **matching event timeframe**, avoiding copying local-time strings without timezone.
4. Check for **clock skew** on apps/collectors if logs and traces differ strangely by minutes; changing timezone does not fix skewed timestamps.
5. When reporting across teams in different timezones, include ISO 8601 timestamps with offsets or UTC in tickets alongside dashboard screenshots.

Do not think of timezone as a metric filter: it mainly affects **how timestamps are displayed**; depending on query macros, grouping by local day/hour can also depend on timezone and must be verified for shift/daily reports.

## 11. Refresh and Real Freshness: Controls Must Tell the Truth

If Prometheus scrapes every 30 seconds and remote-write pipeline takes another 60 seconds before data becomes queryable, setting dashboard refresh to 5 seconds triggers repeated queries with no new samples. For Loki/Tempo, log/trace queries also depend on batching, sampling, indexing, and retention.

An approximate model:

```text
Delay before user sees an event
  ≈ Data generation / scrape / ingest lag
  + Wait until next dashboard refresh
  + Query and render duration
```

`Refresh = 30s` is **the UI polling schedule while the dashboard is open**, not a promise of “30-second real-time data”. Keeping refresh near the time picker helps, provided you avoid:
- Hiding refresh so viewers cannot tell if the dashboard is static or auto-updating.
- Setting overly aggressive refresh across 20 heavy panels and many concurrent viewers.
- Assuming all datasources share identical freshness.
- Showing a `Last updated now` tile if it only records when the query ran rather than the newest sample’s timestamp.

A **sample age (s)** panel or **expected ingest lag** note near KPIs helps viewers distinguish **seeing fresh samples** from **merely re-querying the datasource**.

### 11.1. Dashboard Schedule Differs from Alert Evaluation

**Grafana-managed alert rules** evaluate on the backend on their own schedule; setting a 5s dashboard refresh does not make alerts evaluate every 5s. For SLO responsiveness, configure dedicated alert rules and **No Data/Error** policies. Dashboards are human observation interfaces.

## 12. With All and Multi-Level Filters, What Are Viewers Actually Comparing?

Example selection:
- `Environment = prod`.
- `Service = All`.
- `Region = ap-southeast-1`.
- `Time = Last 30 minutes`.

A service ranking table returns **errors within the selected region**, not across all of production. If a viewer sees `catalog` at the top and reports “catalog has the most errors in all of production”, that statement **drops the region filter**.

Context summaries should be repeated where needed, especially when:
- Taking screenshots **that exclude variables/time picker**.
- Exporting an image/CSV of a single panel.
- Opening a **panel link** that does not forward variables.
- Using kiosk/TV mode where native controls may be hidden.
- Embedding the dashboard inside another UI.

Use panel descriptions like **“5xx count by service, prod / selected region, last selected range”**, or interpolate variable names in titles/descriptions where supported by your Grafana version and syntax. Never hardcode `prod` in text when the dropdown can actually select `staging`.

### 12.1. Aggregate SLI vs. Per-Group SLI Are Two Questions

PromQL with `sum by (service)` returns **multiple per-service ratios**. With `Service=All`, that does not mean the chart shows **one combined error rate**. To compute an aggregate ratio across the selected set, calculate:

```text
total_error_rate_pct =
  100 × sum(5xx_request_rate across selected services)
        / sum(all_request_rate across selected services)
```

Never take a simple average of error rates from services with vastly different traffic. Panel titles and legends should specify **“by service”** vs. **“overall”** so viewers do not misread `All`-filtered outputs.

## 13. Ad Hoc Filters and Regular Variables: Visibility Boundaries

Some Grafana datasources support **ad hoc filters**, letting users add `key/operator/value` conditions without pre-creating dedicated dropdowns. This is handy for investigation, but clarify its boundaries:

- Not every datasource/plugin supports or executes ad hoc filters identically.
- A filter may affect **queries targeting its matching datasource**, not automatically Loki, Tempo, SQL, and Prometheus at once.
- An ad hoc filter **does not necessarily replace** the `Service` variable at the top of the dashboard; two filter layers can stack.
- If a user adds `instance=pod-a` and forgets to remove it, the entire dashboard may show only a sliver of data.

**Recognizable design:** enable ad hoc filters only when flexible slicing genuinely helps; label, position, and describe them so viewers notice **active extra conditions**. Before sharing conclusions, inspect both dashboard variables and active ad hoc filters.

## 14. On Drilldown, Carry Over Both Time Range and Entity

A good dashboard guides viewers from a **rising error rate** symptom to root cause via Explore, Loki, and Tempo. If navigation drops the time range or service variable, users easily inspect **a completely different dataset**.

```mermaid
flowchart TD
    A["Dashboard: prod / checkout / 14:05–14:20"]
    B["Panel: 5xx spikes at 14:10"]
    C["Drilldown: route=/payment, preserve time range"]
    D["Explore Loki: filter logs by real labels"]
    E["Tempo: open matching trace ID"]
    F["Correlate spans, error rate, and timestamps"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

**Minimum context to carry** when investigating a spike:
- `from`/`to` or equivalent time span.
- `environment`, `service`, `cluster`/`namespace` if part of scope.
- `region`, `route`, `instance` once the user narrowed the incident.
- Authorized datasource/tenant and valid labels.
- For Tempo, a reliable **trace ID** from logs/exemplars/trace search; never guess a trace ID from time and service alone.

Not every link passes all variables automatically. Check **Dashboard links**, **Panel links**, **Data links**, or Explore launch behavior on your Grafana version.

## 15. Example: Passing Context via URL and Grafana Variables

Some Grafana versions pass time range via **from/to** and dashboard variables via **`var-<variable-name>`** parameters. An illustrative link (not a ready-to-use URL for every system):

```text
https://grafana.example/d/checkout-detail/checkout-detail
  ?from=1700000000000
  &to=1700001800000
  &var-environment=prod
  &var-service=checkout
```

In real dashboards, **never hardcode old timestamps**. Where supported, built-in variables like `${__url_time_range}` help forward the current time span; check final URL syntax and URL encoding in the editor.

Conceptual **idea** for a data link:

```text
/d/checkout-detail/checkout-detail
  ?${__url_time_range}
  &var-environment=${environment}
  &var-service=${service}
```

**Verify before using:** target dashboard path/UID, variable interpolation/encoding, multi-value selections, access permissions, and actual time range on target panels. Link parameters must **match your Grafana version and datasource**—never paste straight into production untested.

### 15.1. When the Target Uses a Different Variable Name

Overview uses `service` while Details uses `app`. Passing `var-service` does not automatically update `app` on the target dashboard. Explicitly map **`var-app=<current service value>`** if appropriate, or standardize variable names across dashboards.

### 15.2. Multi-Select Needs Careful Testing

A dashboard may select `Service = checkout, catalog`. Depending on version and target syntax, URLs may require repeated parameters or specific encoding. A URL containing only `var-service=checkout` **drops catalog**. Test all three cases: one service, multiple services, and `All`.

### 15.3. Sharing a Link Is Not Sharing Permissions

A valid link may point to a dashboard/datasource the recipient **lacks permission to view**. Never weaken permissions or embed tokens in URLs to “fix” this. Respect RBAC, datasource permissions, tenant isolation, and org sharing policies.

## 16. Linking to Loki and Tempo: Keep Scope Without Assuming Identical Labels

### 16.1. From Metrics to Loki

Suppose Prometheus uses `service` while Loki uses `service_name`; jumping from the dashboard to Explore Loki requires choosing the right datasource and writing LogQL with **labels that actually exist**:

```logql
{environment="prod", service_name="checkout"} |= "timeout"
```

Never mechanically copy PromQL selector `service=...` into LogQL if Loki lacks that label. If data links use derived fields or correlation actions, verify **route/trace ID/time range**.

“No logs found” can mean **no matching events**, or bad filters, retention, ingest lag, or pipeline loss. Never treat empty logs as proof HTTP errors fell to 0%.

### 16.2. From Logs to Tempo

When logs include `trace_id`, you can open the trace in Tempo via configured derived fields/data links—provided the ID exists and tenant/datasource match. Missing traces can reflect **sampling, ingest/search lag, retention**, or permissions, not proof the request never happened.

Example TraceQL query searching traces by service when supported by Tempo:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

This searches **matching traces/spans**, not system-wide error counts. During drilldown, **preserve time range and service** for correlation while clearly distinguishing the signal type being viewed.

## 17. First Viewport, Rows, and Keeping Controls Accessible When Scrolling

On long dashboards, users scroll past many Rows. Time picker and variables in shared chrome may remain accessible, yet **are not always pinned on screen** (depending on layout/viewport/version). Do not assume custom sticky controls exist if your version lacks them.

Guidelines:

1. **Group key variables where easy to find** and give them descriptive labels right from the top.
2. **Keep scope in panel/row headers** so partial screenshots still convey units and dataset.
3. If a Row uses a time override or distinct condition, **state it directly in the Row/panel name**.
4. Avoid duplicating dropdowns just to fake per-Row filter bars; multiple controls can **drift out of sync** and confuse users.
5. In kiosk/embed modes where controls may hide, add **descriptive context** or supported display options so viewers still know active filters and time range.
6. On narrow screens, check which dropdowns require extra clicks, which labels clip, and whether **selected values** stay legible.

**Responsible design:** operators must know **where to click to adjust time/scope**, and screenshot readers must see at least the **applied scope** behind any decision.

## 18. Safe Defaults, Initial State, and Bookmarks

Dashboards save with initial selections. Links from teammates or URL parameters can also override time range and variables. Designers must define **sensible defaults** and help viewers recognize when they are looking at non-default state.

### 18.1. Choosing Defaults

For production dashboards:

- Pick a **default environment** matching purpose and permissions, avoiding a prod dashboard opening on staging data.
- Pick a time range short enough for current triage, e.g., `Last 30 minutes`; avoid defaulting to `Last 90 days` causing needlessly heavy queries.
- Set refresh to match **data availability cadence**, not the shortest tick by reflex.
- Default `service` to one focal service if helpful; avoid overly broad `All` causing heavy load.
- For query/list variables, ensure the default value actually still exists in the datasource.
- For historical reporting dashboards, set a **fixed time range or save a shared link** so everyone views the same window.

Do not assume `Save dashboard` saves filter/time-picker state identically across every version. Distinguish **saved dashboard defaults**, **viewer session state**, and **URL query parameters**; test by reloading and opening via a clean link.

### 18.2. When Sharing or Bookmarking

Before sharing an investigation link:

1. Select the right `environment` and `service`.
2. Narrow the time range to the incident window; note timezone in the ticket.
3. Confirm the URL or share feature preserves needed variables.
4. Reopen the link in another session with matching permissions.
5. Ensure the URL exposes no secrets, user identifiers, or unnecessary raw log messages.

A bookmark saved today with `Last 15 minutes` always shows **the 15 minutes before opening**, not today’s incident forever. For permanent evidence, use **absolute from/to** with timezone or an org-approved snapshot sharing method.

## 19. Case Study: Panels “All Green” Due to a Stale Variable and Time Override

An SRE team opened `Payments overview` at 14:30 right as production hit payment failures. On the top row, the 5xx rate Stat showed a green `0.1%`; the on-call engineer nearly closed the incident. Yet a Time series lower down showed far more errors.

Upon inspection, they discovered:

| Component | Active Setting | Consequence |
| --- | --- | --- |
| `Environment` variable | `staging` from an old bookmark | Stat was measuring staging |
| `Service` variable | `checkout` | Right service, wrong environment |
| Time picker | `Yesterday 14:00–15:00` | Not measuring current incident |
| Panel time override | One chart used `Last 15m` | Chart looked at a different window |
| Error count query | Hardcoded `environment="prod"` | Looked at production despite dropdown showing staging |
| Deep link to Loki | Dropped time range and service | Explore opened unrelated data |

**What went wrong?** Every panel returned data, yet the dashboard mixed **three time spans and two environments** on one page without alerting the user.

Remediation:

1. Reset **Environment = prod**, `Service = checkout`, and incident time range; verify timestamps/timezone.
2. Check **Query Inspector** across all main KPIs: are scoped variables actually used?
3. Clearly label panels with intentional **time overrides** and remove pointless exceptions.
4. Redesign the header: dashboard title names production checkout, key variables are prominent, time picker/refresh are clear.
5. Fix drilldown links to pass `environment`, `service`, and time range; map differing label names for Loki.
6. Add **sample age/freshness**; stop treating green tiles or No data as healthy.
7. Reopen via saved link and test staging, prod, absolute time, and relative time.

**Lesson:** wrong scope can produce false reports **without a single query error**. Time pickers and filters are part of **data reliability**, not mere UI polish.

## 20. Configuration and Testing Workflow in Grafana

Work on a practice dashboard or editable copy; never alter provisioning/production sources without authorization.

### Step 1 — Define the “Context Contract”

State who the dashboard serves and what questions it answers: e.g., “checkout prod on-call, needs last 30m status by cluster and route”. Identify **required** variables, **optional** variables, and which panels have time-range exceptions.

### Step 2 — Create Readable Variables

In dashboard variable settings (menu name varies by version), add `environment`, `cluster`, `service`, `route` if helpful. Use clear display labels. Set sensible defaults and access rules. For query variables, verify real datasources/labels and parent filtering.

### Step 3 — Configure the Time Picker

Pick a fitting window like `Last 30 minutes`, expected timezone, and justified refresh. Switch to an **absolute time** range for a simulated incident to confirm Time series, annotations, and links stay anchored. If the system has ingest lag, document it instead of silently shifting the whole dashboard unexplained.

### Step 4 — Wire Variables into Real Queries

For Prometheus and Loki, use selectors supporting single/multi-value; for SQL, use datasource-appropriate interpolation. Open Explore/Inspect to confirm interpolated queries and scope match intent. Never show an `env` dropdown while hardcoding `environment="prod"` if users can pick staging.

### Step 5 — Test One, Many, and All

Select sequentially:
- Environment = prod, Service = checkout.
- Environment = prod, Service = checkout + catalog.
- Environment = staging, Service = checkout (if present).
- Service = All within one environment.
- A retired/nonexistent service or route.

Record series/row counts and panel meanings. Check that **missing data from non-matching filters** differs from **numeric 0**.

### Step 6 — Verify All Panels Share Intended Scope

Pick two different `environment` values. If a panel stays unchanged, check whether it:
- Intentionally uses a different scope and is labeled;
- Uses another variable or hardcoded literal;
- Returns cached results or unchanged underlying data;
- Has a hidden transformation/limit altering output.

Never assume a panel is broken just because values did not change: a metric can genuinely match across two scopes; inspect **queries and labels**.

### Step 7 — Add Investigation Links

Configure links from `5xx rate` or Table routes to detail dashboards and Explore Loki/Tempo if available. Test single/multi-select, absolute/relative ranges, and differing user roles. Goal: **open the exact service in the exact timeframe**.

### Step 8 — Check UI on Narrow Screens

Verify dropdowns and time picker stay easy to locate, variable labels do not clip, and active selections stay readable. If users scroll deep, do panel titles/descriptions retain enough scope? In kiosk mode, does the header still show what data is displayed?

### Step 9 — Save and Re-Verify

Save dashboard per permissions. If managed via **provisioning/Git**, update the source via workflow or use a practice copy. Reload and open from a fresh URL, confirming time range, refresh, selected variables, panel exceptions, data links, and top-of-page context remain clear.

## 21. Common Mistakes and Resolution Table

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| Dashboard says `Production` yet panels show staging data | Stale variable/URL or hardcoded query | Check selected value; inspect selector and query |
| Changing Service dropdown leaves one panel unchanged | Query ignores variable or uses different scope | Check interpolated query; label exception |
| Changing Environment leaves Service on an invalid value | Cascading variable didn’t refresh/filter by parent | Fix variable query and refresh policy |
| `All` returns huge data, slowing dashboard | Overly broad Custom All regex, high cardinality | Bound scope and check selectors/queries |
| `All` returns no data in SQL | Treating literal `'All'` as a real value or bad interpolation | Design SQL All logic; inspect generated query |
| Multi-select Service shows only one result | Exact matcher or URL passes only one value | Check regex interpolation and link parameters |
| Error rate panel shows 0% when traffic disappears | Zero-filling missing data, stale sample, or zero denominator | Add traffic/freshness; inspect No data |
| One chart starts 24 hours ago while KPI shows 15m | Panel time override | Label clearly or align ranges |
| Two panels show different timestamps for 14:10 | Timezone mismatch or clock skew | Check timezone, UTC, and source timestamps |
| 5s refresh yet numbers update only once per minute | Scrape/ingest/cache slower than refresh | Measure sample age and query cost |
| Explore link opens Last 1h instead of incident | Forgot to pass from/to | Check link time range and final URL |
| Loki link returns No logs | Wrong service label, tenant, window, or ingest lag | Match real Loki labels and query |
| New query shows No data after switching Service | Non-matching selector or stale child variable | Test minimal query and label list |
| Screenshot hides which service was selected | Controls cropped out or hidden in kiosk | Include context in descriptions, titles, and reports |
| Dashboards mix variable names `service` and `app` | Deep link fails to map variable | Standardize names or pass target parameter explicitly |
| User can open link but cannot view datasource | Missing permissions/Grafana RBAC/tenant isolation | Fix permissions properly; never put tokens in URLs |
| Default filters reset after Save/reload | URL/session state differs from saved defaults or provisioning overwrites | Check managed source, defaults, and links |

## 22. Hands-On Exercise: Preserving Context Through a Checkout Incident

**Hypothetical context:** `checkout` in `prod` experiences rising error rates around 14:10. The dashboard uses Prometheus for metrics, Loki for logs, and Tempo for traces; if your lab lacks all three datasources, complete the available parts and note limitations.

### Task A — Design Controls

Create recognizable controls with:
- `Environment`: prod/staging.
- `Service`: checkout/catalog.
- `Route`: All or a specific route.
- Time picker: `Last 30 minutes`, plus a refresh rate suited to real data cadence.
- A note on timezone and expected data lag if needed.

Explain why hiding a dropdown named `ns` can mislead users about scope if namespace genuinely governs the dataset.

### Task B — Verify in Explore

Run at least one PromQL query using variables. Test `Service=checkout`, then `Service=All`. Record whether the query returns **one aggregate series or multiple `by(service)` series**, along with labels and error-rate denominators.

### Task C — Test Time Exceptions

Set one baseline panel to `Last 24h` if supported by your version while the dashboard uses `Last 30m`. Rename the panel to state **24h baseline** explicitly. Ensure when comparing the 14:10 spike, viewers know the two panels use different windows.

### Task D — Drilldown

Select a route with 5xx errors and link to a detail dashboard/Explore. Test whether `environment`, `service`, `route`, and the absolute time range remain accurate after opening the link. For Loki, map label matchers to real structure; for Tempo, open an instrumented trace ID if available.

### Task E — Test a Bad Hypothesis

Intentionally hardcode `service="catalog"` in one practice panel while selecting `Service=checkout`. Use Query Inspector to prove the discrepancy, then fix the query or label the intentional exception. Never introduce wrong scope on a production dashboard.

### Task F — User Testing

Give the dashboard to someone uninvolved in designing it and ask:
1. Which environment, service, and time range are currently selected?
2. What refresh schedule is active, and are numbers actually fresh?
3. Which panel uses a time override?
4. `Service=All` means All within what scope?
5. Where to click to view logs/traces for the 14:10 incident?
6. If a panel uses a different scope silently, how would they catch it?

If they cannot answer quickly from the UI/Inspect, refine **labels, placement, descriptions, or links** before adding more panels.

## 23. Pre-Sharing Dashboard Checklist

- [ ] Dashboard title clearly states **purpose and monitored target**.
- [ ] Time picker, timezone, and auto-refresh are **easy to spot and unambiguous**.
- [ ] Key variables have **clear labels and visible selected values**.
- [ ] Variable order reflects real dependencies; changing parent variables does not leave invalid child values silently.
- [ ] Tested **single-value, multi-value, All, empty, and stale values**.
- [ ] Every query actually uses required variables; no unexpected hardcoded scopes.
- [ ] Panels meant for comparison share matching time ranges, timezones, labels, rate windows/units.
- [ ] Panels with **time overrides** or separate query scopes are clearly labeled.
- [ ] Distinguished **dashboard refresh, query step/window, and ingestion lag**.
- [ ] **No data**, stale timestamps, and zero traffic are never colored green as “healthy”.
- [ ] Clarified what `All` covers, including whether it spans all tenants/regions.
- [ ] Active ad hoc filters (if any) are **noticeable to viewers**.
- [ ] Links preserve **time range, service, environment, region/route** in context.
- [ ] Differing Prometheus, Loki, and Tempo labels map explicitly during drilldown.
- [ ] On narrow screens, kiosks, or screenshots, viewers can still tell **which data they are viewing**.
- [ ] Tested Save/reload and opening links in another session to verify defaults/permissions.
- [ ] Dashboard or provisioning source updated following **proper permissions and workflow**.

**Question 1:** Time picker is `Last 1 hour`, query uses `rate(...[5m])`, and dashboard refresh is 30 seconds. What different aspects do these three values control? Why can we not conclude the datasource produces new samples every 30 seconds?

**Question 2:** A user selects `Environment=prod, Service=All`, and `Region=ap-southeast-1`. The Top services table ranks `catalog` first. Write a **properly scoped** conclusion statement and explain why saying “catalog has the most errors across all of production” can be wrong.

**Question 3:** A dashboard selects `Service=checkout`; the RPS panel uses `service=~"$service"`, while the p95 panel uses `service="catalog"`. How would you detect, document, and fix this?

**Question 4:** One Loki link keeps `service` but drops time range; another keeps time range but uses label `service` while Loki only has `service_name`. What skew does each link cause, and how would you test it?

**Question 5:** After selecting `Environment=staging`, the Service dropdown remains on a prod-only service and the dashboard reports No data. Check cascading variables, variable refresh schedules, Query Inspector, and backend in the right order.

**Key Takeaway:** in Grafana, **time controls and filters are the first part of the answer**. A dashboard can plot accurately yet mislead operators if viewers cannot see **the active timeframe, scope, and exceptions**. Keep controls unmistakable, scopes consistent, links context-preserving, and always verify real queries before making decisions.
