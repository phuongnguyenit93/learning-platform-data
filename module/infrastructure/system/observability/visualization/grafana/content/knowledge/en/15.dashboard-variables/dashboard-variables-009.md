# Using Variables in Titles, Descriptions, Links, and Transformations

## Lesson Objectives

A Grafana dashboard defines `environment`, `service`, and `region`. An operator selects **prod → checkout-api → ap-southeast-1** to investigate an HTTP 5xx spike. Panels query the right environment, yet the title still reads *"Errors in staging"*; the detail link opens another service by default; the logs table lists all routes despite a single route being chosen. The dashboard still renders, yet viewers can draw wrong conclusions because **context is not propagated consistently**.

Dashboard variables (*template variables*) do more than filter PromQL, LogQL, or SQL. Where supported in each field, variables also help:

- **Titles** reflect the active service, environment, and region.
- **Descriptions** state the exact scope and how to interpret displayed metrics.
- **Dashboard links, panel links, and data links** preserve context when navigating to another dashboard or signal backend.
- **Certain transformations** filter fields or rows dynamically when those transformation input fields support variable interpolation.
- **Operational configurations** avoid duplicating dashboards manually while keeping query scope accurate.

This lesson belongs to the **Dashboard Variables** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources, using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents.

After this lesson, you can:

1. Distinguish **variable name, internal value, display text**, and multi-select/All values.
2. Use variables in **panel titles, dashboard titles, or interpolation-capable descriptions** without losing scope or meaning.
3. Pass variables and time ranges across **dashboard links, panel links, and data links** without malformed URLs or dropped filters.
4. Pick suitable formatters such as `:regex`, `:sqlstring`, `:text`, `:percentencode`, and `:queryparam` instead of using one format everywhere.
5. Distinguish **dashboard variables from data link context variables** like field, value, or timestamp.
6. Use variables in **supported transformations** while knowing when filtering belongs directly inside queries.
7. Verify correctness with **Explore, Query inspector, pre/post-transformation data, and URL previews**.
8. Prevent leaking sensitive values in URLs and never treat variables as access control.

> **Principle:** A variable selection should be reflected **consistently from query → panel title → description → link → transformation output**. Whenever a slot does not support variables, never assume Grafana interpolates it silently: test on your running version or move the logic to a supported layer.

---

## 1. What Are Dashboard Variables and Where Are They Created?

A variable is a named placeholder whose value is selected or computed for the dashboard. Operators use dropdowns to swap context without editing individual queries.

Examples:

| Variable name | Common type | Illustrative values | Meaning |
| --- | --- | --- | --- |
| `environment` | Custom/Query | `prod`, `staging` | Environment |
| `service` | Query | `checkout-api`, `payment-api` | Service |
| `region` | Query/Custom | `ap-southeast-1`, `eu-west-1` | Region |
| `route` | Query dependent on `service` | `/checkout`, `/payment` | Endpoint or route template |
| `datasource` | Data source | Per-tenant Prometheus | Target query source |
| `window` | Custom/Interval | `5m`, `15m`, `1h` | Controlled calculation window |

These values are illustrative; Query variables must rely on real labels/metadata in the data source.

### 1.1. Creation and Setup

In Grafana, the general flow is:

1. Open the dashboard and go to **Settings → Variables** or **Edit → Variables** depending on version.
2. Click **Add variable**.
3. Give it a stable name, such as `environment`.
4. Choose a type: **Query**, **Custom**, **Text box**, **Constant**, **Data source**, **Interval**, or another supported type.
5. Configure the query/option list, **Multi-value**, and **Include All** rules if needed.
6. Set when options refresh (e.g., on dashboard load or time range change, depending on type).
7. Save the variable and pick a sensible default value.
8. Verify panels actually reference the variable and handle missing/empty selections gracefully.

**Not every text input supports variable syntax**, and variable types differ in how they format values. Test every usage site after creating a variable.

### 1.2. Variable Name, Value, and Label

Custom and Query variables can separate the **text** users see from the **value** injected into queries.

Example:

| Display text | Actual value |
| --- | --- |
| Production | `prod` |
| Staging | `staging` |
| Southeast Asia | `ap-southeast-1` |

To show "Production" in a title while sending `prod` in the query, pick **the right formatter**. In Grafana, `${environment:text}` renders the display text where `:text` is supported, while `${environment}` uses the context's default value formatting.

Never hardcode "Production" in a title while viewers can switch to staging. Likewise, never send "Production" into PromQL when the real label is `prod`.

### 1.3. Chained Variables

Suppose `route` depends on `service`:

- Select `service=checkout-api`.
- Query fetches routes only for `checkout-api`.
- Select `route=/checkout`.
- Switch to `service=payment-api`.

When `service` changes, the prior `route` value may become invalid. Check **refresh, sort, current selection, and fallback behavior** on dependent variables. A panel title displaying an old route after switching services misleads incident responders.

### 1.4. Variables Are Not a Source of Truth for Permissions

`environment=prod` only controls **parameters** for queries and display. Users can inspect or edit URLs, or query data sources directly if authorized. Never rely on a dropdown to protect production data or isolate tenants. Enforce permissions via **backend, data source, folder/dashboard ACLs, and org policies**.

---

## 2. Variable Interpolation Syntax and When to Format

Common forms:

```text
$service
${service}
${service:regex}
${service:text}
${service:sqlstring}
${service:percentencode}
${service:queryparam}
```

Where:

- `$service` is convenient for simple placeholders in queries.
- `${service}` marks variable name boundaries clearly beside adjacent characters.
- `${service:regex}` targets **regular expression** contexts, useful for multi-selecting labels in Prometheus/Loki.
- `${service:sqlstring}` formats values as quoted/escaped SQL string literals where supported; still requires safe backend query policies.
- `${service:text}` retrieves **option display text** for readable headings.
- `${service:percentencode}` encodes values safely for URL components.
- `${service:queryparam}` emits `var-<name>=...` URL parameters, especially helpful for multi-select.

Supported format options vary by Grafana version and data source. Unrecognized formats may fall back or print literal text. **Verify the actual interpolated output** rather than trusting how the template looks in the editor.

### 2.1. Formatting Depends on Where It Is Used

| Usage site | Example | Key detail |
| --- | --- | --- |
| PromQL label matcher | `service=~"${service:regex}"` | Multi-select must produce valid regex matching the right label |
| Loki stream selector | `service=~"${service:regex}"` | Pick real stream labels; avoid overly broad matches |
| SQL `IN (...)` | `IN (${service:sqlstring})` | Proper quoting for string lists |
| Panel title | `HTTP 5xx — ${service:text}` | Human-friendly label rather than raw technical IDs |
| Link parameter | `var-service=${service:percentencode}` | Handle encoding and multi-select carefully |
| Multi-variable URL | `${service:queryparam}` | Inspect generated `var-service` params |
| Data link to a specific row/point | `${__data.fields["trace_id"]}` | Row/point context variable, **distinct from dashboard variables** |

Never insert `${service:raw}` into SQL, URLs, or regexes just to bypass escaping. `:raw` disables context formatting, breaking multi-select or creating syntax/injection risks.

### 2.2. Multi-Value and All Change Semantics

A `service` variable can select:

- Single value: `checkout-api`.
- Multiple values: `checkout-api` and `payment-api`.
- **All**: expands loaded options or uses a **Custom all value** per config.

PromQL with regex matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

With multiple services selected, `:regex` builds an appropriate regex pattern. By contrast, `service="${service}"` performs exact single-string equality and fails reliably under multi-select or All.

**Risk of All = `.*`:** It can widen queries across unintended services/tenants, burn backend resources, or flood panels with series. Pair with access controls, environment filters, and cardinality limits.

### 2.3. Query Variables Differ from Grafana Built-In Variables

Grafana also defines built-in variables and macros with distinct meanings:

- `$__from` and `$__to`: time range bounds (epoch milliseconds in many numeric interpolation contexts).
- `$__interval` and `$__rate_interval`: resolution/window helpers for compatible data sources, not user-created dashboard variables.
- `${__url_time_range}`: special built-in for **link contexts** to forward the active time window.
- `${__all_variables}`: forwards current variable selections in supported link contexts.
- `${__field.name}`, `${__value.raw}`, `${__value.time}`, `${__data.fields["trace_id"]}`: field/value/row context variables commonly used in **data links**.

These **are not interchangeable**. `${__value.raw}` reflects the clicked point or cell, not a dropdown variable. Conversely, `${service}` reflects the dropdown, which may be `All` rather than the specific series clicked.

---

## 3. Using Variables in Panel Titles

### 3.1. The Problem with Static Titles

A dashboard covers both production and staging, yet the panel title stays hardcoded:

```text
Checkout errors — production
```

When a user switches to `environment=staging`, the query updates to staging while the title still claims production. Any screenshot pasted into an incident report risks misinforming stakeholders.

Dynamic title:

```text
HTTP 5xx — ${service:text} / ${environment:text}
```

When `Production` and `checkout-api` are selected, the panel displays:

```text
HTTP 5xx — checkout-api / Production
```

**Important:** This works only where panel titles in your Grafana version interpolate that syntax. Always inspect the rendered panel after toggling dropdowns rather than checking only the editor box.

### 3.2. Writing Metric-Accurate Titles

Dynamic titles should state **quantity, grouping, and unit/window** wherever ambiguity could mislead readers.

| Weak title | Clearer title |
| --- | --- |
| `Errors` | `HTTP 5xx ratio — ${service:text}` |
| `Latency` | `p95 latency (rolling 5m) — ${service:text}` |
| `Requests` | `Requests/s — ${environment:text} / ${service:text}` |
| `Availability` | `Scrape success by instance — ${service:text}` |
| `Region` | `Top 10 error routes — ${region:text}` |

If the time picker uses an **absolute range**, titles claiming "latest" or "current" mislead viewers. Name the actual calculation instead of implying every chart is live right now.

### 3.3. Handling Multi-Value and All in Titles

With multi-select enabled, a title:

```text
HTTP 5xx — ${service:text}
```

can expand into:

```text
HTTP 5xx — checkout-api + payment-api
```

or a version-dependent formatted string.

Test five cases:

1. One service.
2. Two services.
3. All services.
4. A service with no data in the range.
5. Long names or 10+ selections overflowing horizontally.

**Never keep a single-service title like "checkout-api" on a panel aggregating multiple services.** If aggregated, say "selected services" or use an appropriate label rather than implying one service.

### 3.4. Panel Title vs. Series Display Name

Panel title describes **the whole panel**, while **Display name** (under Standard options / Field overrides) labels **individual fields or series**.

Example:

- Panel title: `HTTP requests/s — ${environment:text}`.
- Series legends: `checkout-api · ap-southeast-1`, `payment-api · eu-west-1`.

Setting a static Display name like `${service:text}` across all series during multi-select creates **duplicate legend labels**. Retaining per-series **identity** via labels or query aliases matters far more than stuffing the entire dropdown selection into every legend entry.

---

## 4. Using Variables in Descriptions and Text Panels

### 4.1. Panel Descriptions Should Clarify Data Scope

Example description:

```text
Source: Prometheus.
Environment: ${environment:text}.
Service: ${service:text}.
Each point is error ratio computed from 5m rolling rates.
When multiple services are selected, values reflect query aggregation.
```

Such notes help viewers who otherwise lack denominators, units, or calculation windows.

**Compatibility caveat:** Whether **panel descriptions** or arbitrary text fields fully interpolate variables depends on Grafana version and UI slot. Never assume Markdown descriptions, annotations, or custom tooltips interpolate identically to panel titles. Save, view the description, and toggle variables—if literal `${environment:text}` stays visible, that field does not interpolate as expected.

### 4.2. Using Text Visualizations for Multi-Line Dynamic Notes

When you need a richer instruction block with links or multiple fields, a **Text visualization** in Markdown mode is a solid option if your version interpolates dashboard variables there.

Example content:

```markdown
### Current Investigation Scope

- Environment: **${environment:text}**
- Service: **${service:text}**
- Region: **${region:text}**

Panels below share these variable selections, though query windows or data
sources may differ. Check time ranges and freshness across Prometheus,
Loki, and Tempo before comparing signals.
```

After creating a Text panel:

- Verify live interpolation in view mode, not only the Markdown preview.
- Never embed secrets in variables rendered by Text panels.
- Avoid HTML/JavaScript modes disallowed by your organization; Grafana applies sanitization/security policies.
- If the Text panel includes links, verify generated URLs and time-range forwarding.

### 4.3. Dynamic Text Does Not Replace Static Metric Definitions

Panels need both layers:

- **Static definition:** "Error ratio = sum(HTTP 5xx rate) / sum(all HTTP request rate) over identical filters."
- **Dynamic scope:** "Viewing service X in production."

Writing only "Error rate for ${service:text}" leaves viewers guessing whether it means **% of requests**, **requests/s**, or **error log lines**.

### 4.4. Dynamic Data in Annotations

**Annotations** generally pull from queries/events or dashboard metadata. Whether variable interpolation works inside annotation titles/descriptions depends on the annotation source and Grafana version. To keep annotations scoped to the right service:

1. Filter the annotation query by the `service` variable where supported.
2. Check the labels returned by annotation events.
3. Never rely on client-side text substitution alone to determine which service emitted an event.

---

## 5. Three Link Types Learners Must Distinguish

Grafana offers multiple navigation hooks; exact UI and options depend on visualization, version, and data source.

| Type | Where triggered | Best for | Available context |
| --- | --- | --- | --- |
| **Dashboard link** | Top of dashboard | Jumping to another dashboard or external resource | Variables/time range if corresponding toggles enabled |
| **Panel link** | Panel menu / link icon | Opening runbooks, docs, or specialized dashboards | Variables/time range via link settings or URL |
| **Data link** | Clicking a supported data point, bar, cell, or series | Drilling down using **clicked point/row labels and values** | Both dashboard variables and field/value/row context |

### 5.1. Dashboard Link

An overview dashboard links to `Checkout detail`. When an operator picks `environment=prod` and `service=checkout-api`, the target dashboard should open with those selections.

Link editors commonly provide options like:

- **Include current time range**.
- **Include current template variable values**.
- Open in a new tab.

**Option names and availability vary**, so check the live UI and resulting URL after clicking. Crucially, the target dashboard must define **matching variable names**. If the source uses `environment` and the target uses `env`, "include current variables" will not map them automatically.

### 5.2. Panel Link

A `p95 latency` panel can link to:

- A deep-dive performance dashboard.
- The selected service's timeout runbook.
- Deployment docs or incident playbooks.

Panel links are not tied to **one specific data point**, so URLs only have dashboard variables and time range. If you need to click a row to jump to a `trace_id`, use a **Data link** instead.

### 5.3. Data Link

On a multi-route Time series, clicking the 10:12 point on `/checkout` can open a route detail dashboard or logs around that timestamp.

A Data link can access:

- **Dashboard variables:** active `environment`, `service`.
- **Field/series context:** field name or series labels of the clicked series.
- **Value/time context:** numeric value and timestamp of the clicked point.
- **Table row context:** values from other columns in the same row, e.g., `trace_id`.

Example Data link context variables:

```text
${__field.name}
${__field.labels}
${__field.labels.route}
${__value.raw}
${__value.time}
${__data.fields["trace_id"]}
```

Availability depends on **visualization type, link type, and data frame fields**. If a series lacks label `route`, `${__field.labels.route}` produces nothing. If a row lacks `trace_id`, the link turns blank or invalid. Use the Data link editor's variable picker where offered and test on live data.

---

## 6. Passing Variables via URL Properly

### 6.1. The `var-<name>` Convention

In Grafana dashboard URLs, variable selections use parameters formatted as:

```text
var-service=checkout-api
var-environment=prod
var-region=ap-southeast-1
```

Illustrative URL (hostname is fictional):

```text
https://grafana.example.invalid/d/checkout-detail/checkout-detail
  ?var-environment=prod
  &var-service=checkout-api
  &from=...
  &to=...
```

In real URLs, never insert line breaks or spaces between parameters; line wrapping here is strictly for readability.

### 6.2. Forwarding from the Current Dashboard

A target URL template can look like:

```text
https://grafana.example.invalid/d/checkout-detail/checkout-detail?${environment:queryparam}&${service:queryparam}&${__url_time_range}
```

**Idea:**

- `${environment:queryparam}` generates `var-environment=...` per Grafana formatting.
- `${service:queryparam}` generates `var-service=...` (emitting repeated parameters for multi-select).
- `${__url_time_range}` forwards the active time range where supported in link contexts.

Verify the generated URL on your **running Grafana version**, because not every text box interpolates identically. Whenever the link editor offers **Include current time range** and **Include current template variable values**, prefer those built-in toggles over hand-built URL templates.

### 6.3. Alternative: Forwarding All Variables

In supported link contexts:

```text
https://grafana.example.invalid/d/checkout-detail/checkout-detail?${__all_variables}&${__url_time_range}
```

This is convenient when source and target dashboards share **identical variable names and meanings**.

Risks:

- Carries irrelevant variables the target dashboard does not use.
- Carries unintended values or colliding names.
- Leaks **sensitive variable values** into URLs, browser history, proxy logs, or shared tickets.
- Inflates URL length under large multi-selections.
- Adding `var-service=...` manually alongside `${__all_variables}` sends **duplicate** service parameters.

**Avoid using `${__all_variables}` indiscriminately for external links.** Pass only required variables, especially across systems or tenants.

### 6.4. URL Encoding: Special Characters and Multi-Select

Suppose a `route` variable holds:

```text
/api/v2/orders/{orderId}/confirm-payment
```

Inserting that unencoded into a URL breaks on `/`, `{`, `}`, `?`, `&`, or `#`. Use Grafana's link builder or `:percentencode` to encode **the value** safely.

Conceptual example:

```text
...?var-route=${route:percentencode}
```

For multi-select, a single comma-joined parameter **does not reliably equal** repeated `var-route=...` parameters. Where supported, `:queryparam` or the link editor's variable-forwarding toggles avoid guessing multi-value formatting.

**Test edge cases:** single route, multiple routes, All, routes with `?`/`&`, Unicode routes, and display-truncated routes.

### 6.5. Preserving Time Range

Omitting the time range means clicking a 10:12 spike opens the detail dashboard on its default "Last 6 hours", burying the signal.

Depending on link context, built-ins include:

```text
${__url_time_range}
${__from}
${__to}
```

Explicit example:

```text
?from=${__from}&to=${__to}&${service:queryparam}
```

`$__from`/`$__to` usually interpolate as **epoch milliseconds** when unformatted in many contexts, with custom date formatting available in some slots. Never guess human-readable timezone strings without verifying what the target accepts.

To focus around **one clicked point** instead of the whole range, URLs can compute a window around the clicked timestamp if supported by the link editor/backend—avoid unverified arithmetic inside URL templates.

---

## 7. Critical Case: Dashboard Variable Selection vs. Clicked Data Point

Suppose a dashboard has:

- `service = All`.
- A Time series query returns one line per service.
- The user clicks a point on **`payment-api`**.

If the Data link passes only:

```text
${service}
```

the value passed is **All** from the dropdown, not `payment-api`. The target dashboard loads all services, defeating point-level drilldown.

### 7.1. Extracting Series or Cell Identity

If the series retains label `service`, a Data link can reference:

```text
${__field.labels.service}
```

In a Table with a `service` column, reference the clicked row's field:

```text
${__data.fields["service"]}
```

**Note:** Exact syntax and available context variables depend on visualization, link type, and data frame shape. Transformations can alter or strip labels; inspect aliases, labels, and the Data link variable picker.

### 7.2. Link Design Comparison

Inputs:

| Source | Value |
| --- | --- |
| Dropdown `service` | All |
| Clicked series | `payment-api` |
| Dropdown `environment` | `prod` |
| Clicked point | 10:12, HTTP 5xx = 2.4% |

Desired target parameters:

| Parameter | Where to pull from |
| --- | --- |
| `environment` | Dashboard variable `environment` |
| `service` | **Field label** of clicked series |
| `time range` | Dashboard range or window centered on clicked point |
| `metric/route` | Field label or dashboard variable if semantically aligned |

If the link passes the wrong service, that is a **context-forwarding bug**, not a Prometheus issue.

### 7.3. Display Text vs. Identity Value

Suppose a variable has Text "Payments Service" and Value `payment-api`. If the target filters `service="payment-api"`, the URL must pass **Value**, never Text "Payments Service".

Conversely, panel titles should favor readable **Text** when displaying human summaries. Do not force one default format onto both titles and queries/links when they need different formats.

---

## 8. Using Variables in Transformations

Transformations modify **data frames after queries return**: filtering fields, renaming, joining/merging, reducing series, grouping, calculating, and more. They can adapt display to variables, yet keep three layers distinct:

- **Query interpolation:** variables enter queries so the data source filters/aggregates before returning frames.
- **Transformation interpolation:** variables enter a **specific transformation property** if that transformation supports interpolation.
- **Display interpolation:** variables substitute text in titles, descriptions, or links.

**Do not assume every transformation accepts dashboard variables in every input box.** Support depends on the specific transformation and Grafana version. Check transformation names, verify interpolation actually happens, and inspect preview output as dropdowns change.

### 8.1. Case 1: Filter Fields by Name

Suppose a query returns numeric fields per route with standardized field/alias names:

```text
Time
/checkout
/payment
/catalog
/health
```

Variable `route` selects one or more routes. In **Filter fields by name**, if your version's regex field supports variable interpolation, a pattern like:

```regex
^(${route:regex})$
```

aims to keep only fields matching selected routes.

**Requirements for this to work:**

1. `route` values **match exact field/alias names**, not another ID.
2. That regex box genuinely interpolates variables.
3. `:regex` escapes special characters like `/`, `{`, `}` cleanly across multi-select.
4. The `Time` field is preserved if plotting a Time series—filtering strictly for routes without keeping `Time` strips the time axis.
5. Output preview still holds valid frames and retains fields needed by data links.

Keeping the time field may require an explicit alternation in the regex depending on the transformation and frame structure. **Never assume `Time` is auto-preserved; inspect output on live data.**

### 8.2. Case 2: Filter Data by Values

A Table lists rows with `service`, `region`, and `error_ratio`, and the user wants to filter rows by `service`.

If **Filter data by values** (or equivalent) in your Grafana version **supports variable interpolation in its comparison value**, you can wire it to the selection. Watch out:

- With multi-select, single-string equality often fails; you need list/regex matching or another approach.
- If the field lacks variable support, `${service}` is treated as **literal text**.
- Transformations run **after data arrives**, meaning the query still pulls all rows/series first.

With large SQL, Prometheus, or Loki datasets, **prefer filtering inside the query** to reduce backend and browser load. Reserve transformations for presentation tweaks on modest datasets or queries that cannot easily filter upstream.

### 8.3. Case 3: Rename by Regex

Rename transformations accept regular expressions and replacements, though variable support in **regex/replacement** must be checked per version.

Suppose fields are named:

```text
checkout-api / requests_per_second
payment-api / requests_per_second
```

To show clean service names in legends, first consider:

- Prometheus query **Legend format** using the `service` label.
- **Display name** templates reading field/label metadata.
- **Rename by regex** only when bulk renaming field names is truly necessary.

Avoid shoehorning dashboard variables into rename transformations when a stable Display name template already solves it. Extra rename layers make debugging and Field overrides harder.

### 8.4. Case 4: Group / Join / Calculate

Transformations such as **Group by**, **Join by field**, **Add field from calculation**, and **Reduce** expect specific schemas and operators. Never type `${service}` into an arbitrary calculation field assuming it acts as a typed operand.

To drive dynamic thresholds from a `threshold` variable:

1. Verify whether the expression/transformation actually interpolates variables.
2. Otherwise, compute inside the **query** (SQL/PromQL within appropriate safety constraints).
3. Or return the threshold as a numeric field from a query and apply field math where supported.
4. Check units, data types, and empty or multi-value states.

**Do not confuse string variables with numeric fields.** `window="5m"` works as a PromQL range selector, not automatically as the number `300` inside transformation arithmetic.

---

## 9. Why Prefer Query-Level Filtering on Large Datasets?

Suppose Loki holds millions of logs, and the panel needs only one `service`.

**Approach A — Filter inside LogQL:**

```logql
{environment=~"${environment:regex}",service=~"${service:regex}"} |= "timeout"
```

The data source returns only logs matching the stream selectors.

**Approach B — Query many services, then Filter data by values:** Grafana discards rows only after the backend processes and ships them—wasting query capacity, network bandwidth, browser memory, and risking row limits.

### Comparison

| Criterion | Filter in query | Filter in transformation |
| --- | --- | --- |
| Execution location | Data source / backend | Client/Grafana after data is fetched |
| Data transferred | Can drop dramatically | Often remains large |
| Variable support needed? | Query language/plugin must support it | Specific transformation property must support it |
| Authorization safety | Still requires backend policy | **Never** an access control mechanism |
| Filtered data | Returned pre-filtered from source | Just a transformed UI view |
| Best when | High cardinality or large log volumes | Small datasets, presentation/field selection |

Hiding a sensitive column from a Table via transformation **does not keep that data off the wire or stop users from querying it**. Enforce data protection strictly through permissions and backend policies.

---

## 10. Combining Query Variables and Transformations: A Clean Example

### Context

Dashboard `Checkout overview` defines:

- `environment`: `prod`, `staging`.
- `service`: `checkout-api`, `payment-api`.
- `route`: `/checkout`, `/payment`, `/health`.
- Panel A: HTTP requests/s by route.
- Panel B: Table of Top 10 routes by errors.
- Panel C: Loki logs for selected service/route.

### Prometheus Query

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    route=~"${route:regex}"
  }[$__rate_interval])
)
```

When a route is selected, the backend returns matching series if exporters emit those labels.

If you want **all routes fetched so you can toggle visible columns** via selection, transformations may fit. However, on a panel showing Top 10 error routes, filtering `route` in the query **changes which routes enter the Top 10 ranking**—which may or may not match the question.

### Two Distinct Questions

1. **"Top 10 routes among the selected routes"**: filter `route=~"${route:regex}"` in the query before `topk`.
2. **"Top 10 routes across the whole service, highlighting the selected route"**: rank across the whole service; highlighting is a presentation concern—do not drop non-selected routes upstream.

Clarify the exact question before putting variables into transformations; otherwise dashboards look clean while answering **the wrong question**.

---

## 11. Linking Prometheus, Loki, and Tempo

### 11.1. Prometheus: From Metric Spike to Logs

Example error-ratio query:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    status=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum by (route) (
    rate(http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval])
  ),
  1e-9
)
```

Output is a **0–1 fraction**; set unit Percent (0.0–1.0). When multiple routes exist, clicking a series should pass **the clicked series's `route`**, not merely a dashboard variable set to All.

In a Data link, use point/label context variables (where available) to open logs/details:

```text
environment = ${environment}
service     = ${__field.labels.service}
route       = ${__field.labels.route}
time        = ${__value.time}
```

**Watch out:** `sum by(route)` above **keeps only `route`**, dropping `service`. Consequently `${__field.labels.service}` will be **missing**. When `service` is single-select you can use the dashboard variable; when `service` allows All and links need series identity, keep `sum by(service,route)` or supply identity another way.

Key lesson: **data link variables cannot recover labels stripped by query aggregation.**

### 11.2. Loki: Linking into Properly Scoped Logs

A logs dashboard query:

```logql
{environment=~"${environment:regex}",service=~"${service:regex}"} |= "timeout"
```

When opened from a metrics panel, the target must receive `environment`, `service`, and time range. If `route` is a JSON log field rather than an indexed stream label, filter in the pipeline:

```logql
{environment=~"${environment:regex}",service=~"${service:regex}"}
| json
| route=~"${route:regex}"
```

Use this only if logs genuinely emit `route` and parsers support it. Route templates must align between metric labels and log fields; if logs record raw URLs with embedded IDs, do not expect route templates to match directly.

### 11.3. Tempo: Trace IDs Are Not Service Dropdowns

A logs Table includes `trace_id`. To jump to a specific trace, build a Data link to Tempo/Explore using **the clicked row's trace ID**:

```text
${__data.fields["trace_id"]}
```

`service=checkout-api` alone cannot pinpoint a single trace. Conversely, trace IDs in logs only work if trace context propagates, spans ingest into Tempo, and the viewer holds query permissions.

Verify:

1. Is the Trace ID properly formatted?
2. Do logs and traces belong to the same environment/tenant?
3. Does the search window cover span timestamps?
4. Does the link pull `trace_id` from **the clicked row** rather than another row?
5. If missing, could sampling, ingestion delay, or retention explain it?

### 11.4. Links Provide Correlation, Not Proof of Root Cause

Rising HTTP 5xx alongside timeout logs and a trace showing a slow DB span provide **corroborating evidence**, yet do not by themselves prove the DB is root cause—verify timeline ordering, connection-pool errors, recent deploys, and alternative hypotheses.

---

## 12. Common Semantic Pitfalls in Titles and Descriptions

| Situation | Misleading display | Better design |
| --- | --- | --- |
| Service = All | "Checkout error rate" | "Error rate — selected services" or `${service:text}` |
| Region = All | Hardcoded "Region ap-southeast-1" | Include region variable dynamically in title |
| Absolute range 10:00–10:15 | "Current errors" | "Errors in selected time range" |
| SQL `SUM` over 1h | "Last error count" | "Total errors (last 1h)" |
| PromQL `rate` | "Requests in 5m" | "Requests/s, rolling 5m" |
| Loki `count_over_time` | "Failed requests" | "Matching log lines, rolling window" |
| Title uses variable, query ignores it | "Checkout errors" over `payment-api` data | Cross-check query selectors against titles |
| Multi-service query with identical Display name | Three lines all labeled "Traffic" | Preserve labels in legends/field names |
| Description lacks interpolation support | Renders literal `${service:text}` | Use a Text panel or clear static definition |

### Title / Description Templates

**Title template:**

```text
HTTP 5xx ratio — ${environment:text} / ${service:text}
```

**Description template** (where interpolation is supported):

```text
Error ratio = sum(rate(HTTP 5xx)) / sum(rate(all HTTP requests))
across matching label filters.
Environment: ${environment:text}.
Service: ${service:text}.
Value is a 0–1 fraction formatted as % in the panel.
```

If description interpolation does not evaluate in your version, use:

```text
Error ratio computed by the active query under the environment/service
variables selected at the top of the dashboard. Check panel title and
Query inspector for exact context.
```

Static descriptions stay accurate as long as they **never hardcode a stale variable value**.

---

## 13. Variables vs. Field Overrides: Two Separate Mechanisms

Dashboard variables **pick context or values**; Field overrides **control how fields render**.

Example Prometheus query grouped by `region`:

```promql
sum by (region) (
  rate(http_requests_total{
    service=~"${service:regex}"
  }[5m])
)
```

You can:

- Use `service` to filter the query.
- Use Display name templates or query legends to show `region`.
- Use a Field override by name/regex to set Unit `requests/s` and Decimals `1`.
- Use a Data link referencing field label `region` for drilldown.

**Variables do not automatically update Field override matchers.** If a transformation renames fields when switching services, a `byName` override matcher stops matching. Test both single-field and multi-field outputs whenever multi-select or All is enabled.

### Hidden Override Conflict Example

An override targets exact field name `checkout-api` to apply unit `requests/s`. When `service=payment-api` is chosen, the field alias becomes `payment-api`, breaking the override match and dropping the unit despite a valid query.

Fixes:

1. Use stable field aliases independent of service when applying shared units.
2. Or match by query/refId or a pattern covering **all series sharing that unit** (where supported and safe against unintended fields).
3. Check Inspector/preview across selection changes.

---

## 14. URLs and Security: Never Put Secrets in Variables

Variables can surface in:

- Query requests and data source logs.
- `var-name=value` URLs shared between dashboards.
- Browser history and bookmarks.
- Links pasted into tickets and chat channels.
- Screenshots, panel titles, Text panels, exports, and provisioning files.

**Never place API tokens, passwords, credentials, session IDs, or sensitive PII in dashboard variables expecting them to stay hidden.** Variables interpolate into URLs and rendered text.

### 14.1. Switching Environment Does Not Change Permissions

If a user can query production, an `environment` dropdown simply provides convenient scope switching. If they lack production access, opening a link with `environment=prod` does not grant it. Enforce authorization at the **backend and data source**.

### 14.2. URL Injection and Free-Form Input

A **Text box variable** accepts free text that may include `&`, `?`, or quotes. Splicing it raw into URLs or queries breaks structure.

Principles:

1. Apply proper formatters and URL encoding.
2. Validate/constrain Text box inputs used in queries.
3. Prefer curated lists from trusted sources whenever feasible.
4. Never treat `:sqlstring` as complete SQL injection protection; enforce read-only SQL roles, query limits, and parameterization where supported.
5. In regexes, use `:regex` or proper escaping; avoid unnecessary `:raw`.
6. Audit link targets per security policy; never exfiltrate internal data to external sites.

### 14.3. Data Links Can Expose Trace/Log Context

If a Table contains `trace_id`, `user_id`, or `request_path`, a Data link dumping all fields into a URL can leak unnecessary values. Forward **only needed fields** and rely on target app access controls.

---

## 15. Provisioning and Dashboard Reuse

In JSON or provisioned dashboards, variables live under **templating**, while titles, panel links, data links, and transformations sit across panel configurations.

### 15.1. Conceptual Structure Example

```json
{
  "templating": {
    "list": [
      {
        "name": "environment",
        "type": "custom",
        "query": "prod,staging"
      },
      {
        "name": "service",
        "type": "query"
      }
    ]
  },
  "panels": [
    {
      "title": "HTTP 5xx ratio — ${environment:text} / ${service:text}",
      "description": "HTTP 5xx ratio for the selected variable scope."
    }
  ]
}
```

This is **not a complete importable dashboard JSON**. Live Grafana versions require IDs, queries, options, data sources, field configs, and metadata. Never hand-craft full schemas from snippets; **configure in the target UI → export JSON → inspect diff → provision**.

### 15.2. Cross-Dashboard Variable Naming Conventions

If the source uses `service` and the target uses `app`, passing `var-service` will not populate `app`. Two strategies:

- **Standardize shared variable names:** `environment`, `service`, `region`, `route`.
- **Map explicitly in links:** target `var-app` receives the source `service` value with proper syntax/encoding.

Consistent naming makes "Include current variables" reliable and prevents broken links when cloning dashboards.

### 15.3. Renaming Variables Breaks Multiple Layers

Renaming `service` to `application` requires auditing:

- PromQL/LogQL/SQL queries.
- Dependent variables like `route`.
- Panel titles and descriptions.
- Dashboard links, panel links, and data links.
- Text panels and annotations using interpolation.
- Transformations referencing variables.
- Dashboard JSON/provisioned templates and test cases.

Never stop after checking that panel queries run. Mismatched titles or links cause **subtler failures** because charts still render numbers.

### 15.4. Keep Sensitive Environment Values Out of Shared JSON

For shareable dashboard templates, keep environment-appropriate data source UIDs, non-sensitive defaults, and verified URLs. Never save tenant-specific selections inside shared templates.

---

## 16. Case Study: Right Variable Selection, Broken Link and Transformation

### 16.1. Context

An organization runs:

- Prometheus metrics `http_requests_total`, `http_request_duration_seconds_bucket`.
- Loki application logs with `service` and `environment` labels.
- Tempo traces with trace IDs.
- Grafana dashboard `Service overview` with `environment`, `service`, `route`.

At 10:12 payment errors spike. The responder selects:

```text
environment = prod
service = checkout-api
route = /checkout
time range = 10:00–10:30
```

### 16.2. Three Bugs

**Bug A — Title Ignores Selection**

Panel title stays hardcoded as `"Staging HTTP errors"` while queries hit production. A shared screenshot misleads responders into investigating staging.

**Bug B — Dashboard Link Drops Time Range**

Link to `Service detail` passes only `var-service=checkout-api`. The target opens its default Last 6 hours, burying the 10:12 spike.

**Bug C — Filter Fields Transformation Stays Hardcoded**

A routes Table uses Filter fields by name with hardcoded regex `^/payment$`. Picking `/checkout` still shows only `/payment`.

### 16.3. Layer-by-Layer Fix

**Step 1 — Query**

Confirm PromQL uses `environment`, `service`, and `route`. Check interpolated expressions in Query inspector. Never patch a title while the query still pulls from the wrong scope.

**Step 2 — Title**

Update to:

```text
HTTP 5xx — ${environment:text} / ${service:text} / ${route:text}
```

Re-test after toggling each dropdown.

**Step 3 — Description**

State **HTTP 5xx ratio, 5m window, % unit** with active variable scope. Include variables inside descriptions only if your UI interpolates them; otherwise keep a clear static definition while the title carries selection context.

**Step 4 — Link**

Use the dashboard link editor to forward **time range** and **current variables** where supported. If crafting URLs manually, verify `var-...` and `${__url_time_range}` formatting in place.

**Step 5 — Transformation**

Confirm field names and whether **Filter fields by name** interpolates variable regexes. If yes, bind it to formatted `route`; if not, filter inside the query instead of hardcoding. Confirm `Time` remains intact for Time series/Tables.

**Step 6 — Drilldown**

In the logs Table, configure a Data link reading `trace_id` from **the clicked row**. Open Tempo in the matching tenant and window—never hardcode a sample trace ID.

**Step 7 — Regression Testing**

Test across:

- One service, one route.
- Two services, two routes.
- All services.
- A route containing `/`, `{`, and `}`.
- Absolute and relative time ranges.
- Clicking a specific series while `service = All`.
- Empty/No data state.

The fix passes only when **query, title, description, link, and transformation reflect the exact same context**.

---

## 17. Debugging When Variables Fail to Interpolate

### 17.1. Raw Placeholder Text Still Appears in Title/Description

If viewers see literal `${service:text}`:

1. Does variable `service` exist on this dashboard?
2. Is the syntax valid (matching `{ }`, no typos)?
3. Does that UI slot support variable interpolation?
4. Does your version support the `:text` formatter there?
5. Is the panel rendered inside the dashboard or embedded somewhere lacking variable scope?
6. Did the panel re-render after changing the variable?

If unsupported in that slot, use a **Text panel / query alias** or clean static text rather than expecting Grafana to evaluate it.

### 17.2. Link Opens the Wrong Dashboard or Drops Variables

Check:

- Correct dashboard UID/slug?
- Does parameter `var-service` match the target variable name?
- Is it passing Value rather than display Text?
- Are multi-select values emitted as proper repeated parameters?
- Does URL encoding handle `&` and `?` inside routes?
- Are duplicate `var-service` params created by combining `${__all_variables}` with explicit params?
- Are `from/to` or `${__url_time_range}` interpolated in that link slot?
- Does the user hold access permissions for the target dashboard and data source?

### 17.3. Data Link Passes Wrong Service Under All

Inspect the **value source**:

- `${service}`: dropdown selection (`All`).
- `${__field.labels.service}`: clicked series's `service` label (if retained).
- `${__data.fields["service"]}`: clicked row's `service` column (if present).

Never swap among these without inspecting post-transformation data frames.

### 17.4. Transformation Ignores Variable Changes

Check:

1. Does that transformation support variables in **that specific input box**?
2. Does the pattern match actual field names and types?
3. Is it using `:regex` or raw strings?
4. On multi-value, does the condition understand OR/list syntax?
5. Did an earlier alias/transformation rename the field?
6. Does filtering happen before or after other transformations?
7. Is the panel receiving fresh query results or No data?

If unsupported, move filtering into the query or reshape frames upstream rather than piling syntax into a literal-only box.

---

## 18. Quick Troubleshooting Table

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Title shows literal `${service}` | Missing variable, typo, or unsupported slot | Check variables and test live title/description |
| Title right, numbers show wrong service | Query lacks variable filter or wrong selector | Open Query inspector and check labels |
| Selecting All makes PromQL return No data | Used `=` instead of `=~` or broken All value | Check `:regex` and interpolated query |
| Title shows one service when two selected | Formatting/text rendering or hardcoded title | Test multi-select and `:text` |
| Target dashboard link loses time range | Missing `from/to` | Enable include range or use built-in link helper |
| Link opens wrong route | Passed dashboard variable instead of clicked point | Use field label / row data context |
| `&` inside value truncates URL | Missing URL encoding | Use `:percentencode` / `:queryparam` properly |
| Link carries two conflicting `var-service` params | Combined `__all_variables` with manual param | Pick one clean forwarding method |
| Table still lists all services | Transformation ignores variable or query unfiltered | Check output; prefer filtering at source |
| Regex transformation drops `Time` axis | Pattern matches series only, excluding `Time` | Inspect transformation output and preserve `Time` |
| Data link lacks `trace_id` | Row lacks field or transformation stripped it | Inspect Data and retain required fields |
| Switching region causes duplicate legends | Display name omits distinguishing labels | Keep labels/aliases clear |
| Loki query stalls under All | All matches too many streams | Restrict tenant/service, tune selectors and options |
| Variable text differs from value | Title and query reuse the same wrong format | Use `:text` for headings, value for queries |
| Valid URL fails to load target | Missing target dashboard/data source permissions | Verify permissions and tenant access |
| Cloned dashboard blank in new env | Incompatible variable names, UIDs, or sources | Audit provisioning, queries, and link mappings |

---

## 19. Self-Check Exercises

### Exercise 1 — Static Title

A dashboard has `service` and `environment`; a panel title is hardcoded `Checkout errors — prod`. Viewers switch to staging and `payment-api`.

**Question:** Write a clean title template and list test cases before publishing.

### Exercise 2 — Text vs. Value

`environment` has Text = "Production", Value = `prod`.

**Question:** Should the panel title use text or value? What should the Prometheus label selector use?

### Exercise 3 — Multi-Select PromQL

`service` has `checkout-api` and `payment-api` selected.

**Question:** Why does `service="${service}"` fail? Write the proper multi-select selector.

### Exercise 4 — Missing Time Range

A data link opens a detail dashboard that always defaults to Last 6h even though the source was set to 10:00–10:30 absolute.

**Question:** What parameters must be passed, and what two ways can you configure it?

### Exercise 5 — Dashboard Variable vs. Field Label

Dashboard variable `service=All`; the user clicks series `payment-api`.

**Question:** To drill down strictly to `payment-api`, should the link pass `${service}` or the clicked point's label/row value?

### Exercise 6 — Special Characters in URLs

Route value is `/api/orders/{id}/confirm?source=mobile`.

**Question:** Why is URL encoding needed, and which formatter fits?

### Exercise 7 — Filter Fields by Name

Query returns `Time`, `/checkout`, `/payment`. Variable `route=/checkout`. Regex filtering matches `/checkout` yet the Time series loses its X-axis.

**Question:** What likely happened, and how do you inspect and fix it?

### Exercise 8 — Filter Data by Values

A learner puts literal `${service}` into a transformation filter on a Grafana version that does not interpolate variables in that box. Output is empty.

**Question:** Why should you stop adding unsupported regexes there, and what are the alternatives?

### Exercise 9 — Uninterpolated Description

Panel title displays `checkout-api` cleanly while panel description prints literal `${service:text}`.

**Question:** Should this be treated as bad metrics data? How do you fix the description?

### Exercise 10 — Loki and Prometheus

Metric label is `route="/checkout"` while JSON logs record `request_path="/checkout/19345"`.

**Question:** Does forwarding `route` from metrics to Loki filter logs accurately? Why or why not?

### Exercise 11 — Trace ID

A logs Table has column `trace_id` alongside dashboard variable `service`.

**Question:** When clicking a log row, where should `trace_id` come from, and what conditions make the trace link succeed?

### Exercise 12 — Security

A dashboard puts an API credential in a Text box variable `token`, then appends `${__all_variables}` to an external link.

**Question:** What risk arises and how should it be resolved?

### Exercise 13 — Renaming a Variable

A dashboard renames `environment` to `env`; queries were updated, yet panel titles and links kept `environment`.

**Question:** Which places must a review checklist audit?

### Exercise 14 — Top N

A dashboard has a `route` variable; users want Top 10 highest-error routes **across the whole service**, yet the query filters by `route` before `topk`.

**Question:** Which question is the query actually answering, and how must the design change?

### Exercise 15 — All and Load Limits

`service` allows All; choosing All makes the Loki query very slow.

**Question:** How can you optimize load without relying on transformations as an access boundary?

### Sample Answers

1. Use `HTTP 5xx — ${environment:text} / ${service:text}`. Test single, multi, All, long names, and No data; confirm title and query match selection.
2. Title uses **Text** "Production" for readability; PromQL uses **Value** `prod` with the appropriate formatter.
3. Under multi-select, interpolation expands to multiple values rather than one label literal. Use `service=~"${service:regex}"` and inspect Query inspector output.
4. Forward **from/to or current time range** plus required variables. Enable the link editor's include-time-range toggle or use `${__url_time_range}` in supported link contexts.
5. Use the clicked point's **field label / row value**; `${service}` resolves to All and cannot identify one series.
6. `/`, `{`, `?`, `=` corrupt URL parsing if left unencoded. Use `:percentencode` or `:queryparam` per context and check the URL preview.
7. The filter likely stripped the **`Time` field**, breaking Time series structure. Inspect transformation output, keep `Time`, and match field names accurately.
8. That input expects a literal and does not interpolate variables. Move filtering into the data source query or use a property/transformation that supports variables.
9. It is an **interpolation support gap in that UI slot**, not a data failure. Use a clear static description, a variable-capable Text panel, or another supported field.
10. **No.** Metrics use route templates while logs store raw paths; normalize routes or adapt the query rather than assuming identical values.
11. Pull `trace_id` from **the clicked row** (when present) and open Tempo with matching tenant, time range, and ingested spans.
12. The credential leaks into URLs, browser history, server logs, and the external target. Never store secrets in dashboard variables; rotate/revoke exposed credentials and forward only non-sensitive variables.
13. Audit **queries, chained variables, titles, descriptions, Text panels, dashboard/panel/data links, transformations, provisioning JSON, and tests**.
14. The query returns **Top 10 within selected routes**, not service-wide. Drop the `route` filter from ranking or separate selection from ranking.
15. Narrow data source scope, optimize stream selectors, scope region/tenant, limit multi/All, bound series/time range, and enforce backend policies. Transformation filtering does not eliminate backend load and is not authorization.

---

## 20. Pre-Publish Checklist for Variable-Rich Dashboards

- [ ] Variable names are stable, unique, and unambiguous across dashboards.
- [ ] **Value** and **Text** are clearly distinguished.
- [ ] **Single / multi / All** behaviors tested independently.
- [ ] PromQL/LogQL/SQL queries apply **context-appropriate formatters** (`:regex`, `:sqlstring`, etc.).
- [ ] Titles accurately reflect active service, environment, and region.
- [ ] Descriptions explain definitions, units, and scope; interpolation used only where verified supported.
- [ ] Panel titles and Display names preserve series identity without creating duplicate legends.
- [ ] Dashboard links and panel links preserve variables and time ranges.
- [ ] Data links capture **exact point/row/field context** on click.
- [ ] URLs are properly encoded, without duplicate `var-name` params or Text/Value mix-ups.
- [ ] No secrets or PII passed via variables or external links.
- [ ] For transformations, confirmed **the exact input property supports variables** and checked output at each step.
- [ ] Transformations are never used to replace backend filtering on large datasets.
- [ ] Variables are never used to replace tenant or data source authorization.
- [ ] After renaming variables or aliases, audited titles, links, and transformations.
- [ ] Query inspector and Inspect → Data verified actual interpolation.
- [ ] Both absolute and relative time ranges tested.
- [ ] Verified path from metrics to Loki logs and Tempo traces where correlation is instrumented.
- [ ] Tested in staging/prod with appropriate data source UIDs and permissions.
- [ ] Provisioned JSON and URLs version-controlled and peer-reviewed.

## 21. Summary and Further Reading

**Dashboard variables do more than fill query filters.** Used in the right slots with the right formatters, they keep titles/descriptions aligned with scope, preserve service/environment/time range across links, and drive dynamic field/row selection in supported transformations. Crucially, **active dashboard selections** differ from **clicked point or row values**—the key distinction behind effective drilldown data links.

To avoid dashboards that "look right while carrying wrong context," trace end-to-end: **variable selection → interpolated query → data frames → transformation output → title/description → link preview → target dashboard**. When a component lacks variable support, use a supported alternative and test directly on your deployed Grafana version instead of assuming uniform text interpolation everywhere.

Official documentation for version-specific verification:

- [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Variable syntax and advanced formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/)
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/)
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Configure dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Text visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/text/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
