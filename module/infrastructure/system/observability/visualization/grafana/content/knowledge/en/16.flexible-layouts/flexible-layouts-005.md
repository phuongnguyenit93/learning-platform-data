# Repeating Panels or Content Groups by Variable Value

You need to track request rate, HTTP 5xx error ratio, and p95 latency for the `checkout`, `inventory`, and `payment` services in Grafana. One approach is duplicating those three panels for each service and editing queries manually. That works quickly at first, but when adding a service or updating an SLI formula, operators must edit many copies and easily leave stale filters behind. **Repeat panel** and **Repeat row** let you use **one template** so Grafana renders repeated instances based on **selected dashboard variable values**.

This lesson belongs to the **Flexible Layouts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus here is choosing the **repeat unit**, scoping each instance properly, organizing readable layouts, and checking performance as selection counts vary.

After this lesson, you can:

- Distinguish **one multi-series panel**, **repeated panels**, and **repeated rows**.
- Create a multi-value variable and repeat panels/rows across selected values.
- Explain **per-instance variable scoping** and multi-value/`All` cases.
- Choose horizontal, vertical, or row-grouped layouts by operational question instead of merely filling screen space.
- Write PromQL/LogQL suited to each service while preserving environment/region/time range.
- Avoid excessive query multiplication, duplicated statistics, wrong thresholds, or drilldown links that drop filters.
- Inspect how presentation changes when selecting one, several, or all values; complete a lab exercise and handover checklist.

## 1. What Is “Repeating” in Grafana?

On a dashboard, a **variable** holds a single choice like `service=checkout` or a set of choices like `checkout`, `inventory`, `payment`. When repeat is enabled on a supported panel or row, Grafana uses these values to render **display instances corresponding to each choice**.

Three easily confused approaches:

| Approach | Result | Appropriate Question |
|---|---|---|
| **One panel, multiple series** | One Time series with three curves for checkout/inventory/payment | “How do services fluctuate relative to each other on the same time axis?” |
| **Repeat panel by service** | Three separate Time series, each focused on one service | “What does each service’s timeline look like when each curve needs clear space?” |
| **Repeat row by service** | Three content groups, each able to show RPS, 5xx, and p95 | “Does every service share the same full set of health indicators?” |

Conceptual diagram:

```mermaid
flowchart TD
    V["Variable service selects: checkout, inventory, payment"]
    V --> P["Template panel: Request rate"]
    V --> R["Template row: Service health"]
    P --> P1["Panel: checkout RPS"]
    P --> P2["Panel: inventory RPS"]
    P --> P3["Panel: payment RPS"]
    R --> R1["Row checkout: RPS + 5xx + p95"]
    R --> R2["Row inventory: RPS + 5xx + p95"]
    R --> R3["Row payment: RPS + 5xx + p95"]
```

A repeated instance **is not necessarily an independently saved and manually maintained panel**. The idea of repeat is keeping a shared template configuration and letting Grafana generate display instances from current selections. When updating a query, unit, or threshold, edit the **source template** as supported by your Grafana version rather than treating each repeat instance as a separate dashboard.

### 1.1. What Is Usually Shared

- Template queries, visualization type, field options, overrides, and thresholds configured on the template.
- Dashboard time picker and global variables, unless a local condition/time override exists.
- Referenced data sources and access permissions.
- Data link generation, tooltips, and template axis/unit formatting.

### 1.2. What Changes Across Repeated Instances

- The **current value of the repeat variable** within each instance’s scope, e.g., `checkout` then `inventory`.
- Query results corresponding to that value.
- Titles, legends, and links if they reference the variable.
- Data-driven presentation details, such as auto-scaled axes or tables displaying different present fields.

**Do not assume repeated instances have equal data quality.** One service may have enough samples for `rate`, while another lost telemetry; an empty table or a panel with no data must be treated as a signal to inspect.

## 2. When to Repeat a Panel vs. Repeat a Row?

### 2.1. Repeat Panel: Comparing One Metric Across Many Entities

Suppose an on-call engineer wants to view RPS across services. A Time series template “HTTP requests/s — `${service:text}`” can repeat three times, each querying only one service.

Advantages:

- Uses a unified template, avoiding manual query edits per copy.
- Compares curve shapes and spots a diverging service.
- Gives each panel room for timeline, legend, and annotations.

Limitations:

- When many services are selected, the dashboard becomes tall or wide.
- Different auto-scaled Y-axes can make two curves look similar despite vastly different RPS.
- If each panel executes multiple queries, total load grows with instance count.

**Use when:** tracking one or a few metrics across a moderate number of services, aiming to compare curve shapes/statuses of the same kind.

### 2.2. Repeat Row: Grouping Multiple Signals per Entity

Suppose each service needs RPS, 5xx, and p95 together. Create **one template row** holding those three panels, then repeat the row by `service`.

Each group can render as:

```text
Row: checkout
  [Request rate] [5xx ratio] [p95 latency]

Row: inventory
  [Request rate] [5xx ratio] [p95 latency]

Row: payment
  [Request rate] [5xx ratio] [p95 latency]
```

Advantages:

- Preserves the investigation narrative for **one service** within one row/group.
- Responders can expand noteworthy groups and collapse others if row collapse is supported.
- Convenient when the “detect → assess service → drilldown” flow needs multiple metrics together.

Limitations:

- Visible panel count and query load grow very fast: 10 services × 4 panels × 2 queries = **80 configured query expressions**, before accounting for how plugins/backends batch requests.
- Long rows can make finding other services on the dashboard harder.
- Complex/multi-level repeat layouts may hit version limits; test directly instead of assuming arbitrary nested Repeats work everywhere.

**Use when:** each entity has a **set of related panels**, group-level drilldown is needed, and the corresponding display/query cost is acceptable.

### 2.3. Do Not Repeat When One Multi-Series Panel Suffices

If the goal is simply comparing request rates of checkout, inventory, and payment on **one shared Y-axis**, a single Time series:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

can return three series and clearly show which service is larger. No need for three panels if curves are easy to distinguish with a legend.

Conversely, a panel with too many series also becomes hard to read. Choose **multi-series** to compare correlation/magnitude on one axis; choose **panel repeat** when each entity needs its own interpretive space; choose **row repeat** when each entity needs a **set of evidence panels**.

## 3. The Repeat Variable: Name, Label, Text, Value, and Multi-Value

A Repeat depends on a **specific variable**, so design the variable before configuring the panel/row.

Example:

| Property | Value |
|---|---|
| Name | `service` |
| Label | Service |
| Type | Query or Custom, depending on data source |
| Option Text/Value | Checkout API / `checkout`; Inventory API / `inventory`; Payment Gateway / `payment` |
| Multi-value | Enabled when wanting to select multiple services |
| Include All | Depends on scope and performance decision |
| Current selection | `checkout`, `inventory`, `payment` |

**Name** is the identifier referenced by queries, such as `${service}` or `${service:regex}`. **Label** is the dropdown label; **Text** is what users see; **Value** is the service code queries need. Each repeated instance typically corresponds to one selected option, and queries must receive **Value**, not the “Service” label.

### 3.1. Enable Multi-Value Before Expecting Multiple Repeats

For the dashboard to generate multiple instances, the variable must allow selecting **multiple values** or an **All** option that expands into an appropriate set. If only one service is selected, you typically see **one instance**, even when Repeat is configured properly.

Do not use a **Text box** or interval variable as a service list when the real goal is selecting from a managed set of options. A Query variable pulling services from Prometheus or a standard catalog works better as the system changes.

### 3.2. One Option Is Not a Hand-Written Regex

Suppose an on-call engineer picks two options: `checkout` and `payment`. Grafana needs each option to be a distinct entity for repeating; if you create **a single option Value** holding the string `checkout|payment`, that is not two separate options. It may generate **one** repeated instance with a regex selector, defeating the purpose.

To repeat two panels, define two actual option Values and select both.

### 3.3. Include All Needs Guardrails

The **All** option can represent all queried options or a **Custom all value**. This behavior varies by configuration; for Repeat, how All expands determines the **number of repeated instances**.

Never assume “All” means “every production service”. If a service variable pulls across multiple environments or uses a custom regex expansion, it can generate too many repeats or filter incorrectly. You should:

- Scope option queries by the selected environment/cluster.
- Verify whether All actually expands into **individual selections** suitable for Repeat rather than one special Value.
- Pick a default with a moderate number of items.
- Avoid using thousands of pods/routes as Repeat options just to create an ultra-long dashboard.

### 3.4. Chained Variables: environment → service

The `service` variable can derive its options from `environment`:

```text
environment: Lab → lab
service options: only services with data in lab
service selected: checkout, inventory
```

When switching environments, the service list may reload; old selections may no longer be valid. Check variable refresh behavior, selected Values, and repeated instances after changing environment. **No panels shown** can mean **no option selected**, which differs from a panel appearing and returning **No data**.

## 4. Configuring Repeat Panel Step by Step

UI label names can vary across Grafana versions. In principle, the workflow is:

1. **Create variable `service`** with multi-value enabled and verified options.
2. **Create a template panel** with a query referencing `service`, e.g., `service=~"${service:regex}"` when sharing syntax across single/multi-value.
3. **Set a contextual title**, e.g., “Requests/s — `${service:text}`” where supported by Grafana.
4. In panel configuration, locate **Repeat options** or **Repeat by variable** and select `service`.
5. Choose **Repeat direction** horizontal or vertical if supported by UI; for horizontal repeat, set **Max per row** to fit available space.
6. Return to dashboard view and select one, two, then three services. Confirm panel count and each panel’s Value change accordingly.
7. Inside each panel, verify interpolated queries, units, Y-scales, and data links. To make edits, edit the **template/source panel**, not a generated display instance expecting changes to apply only to that copy.
8. Save and reload the dashboard if needed per version to confirm repeat state regenerates on reopen.

### 4.1. Horizontal or Vertical Repeat Direction?

| Layout Style | Best For | What to Watch |
|---|---|---|
| **Horizontal** | 2–4 similar RPS panels compared on a wide screen | Width, columns, legend, and Max per row limit |
| **Vertical** | Multiple timelines needing clear X-axis reading | Page height and scrolling |
| **One multi-series panel** | Direct comparison of services on the same scale | Legend, curve count, and visual distinction |
| **Repeat row** | Each service having 2–4 panels of different types | Group structure and expand/collapse state |

On a small screen, 4 charts side by side can clip axis labels/legends. Horizontal layout **is not automatically better** just because it fills desktop width.

### 4.2. Max Per Row Does Not Cap Total Entities

**Max per row** in horizontal repeat limits the number of **panels per layout row**; do not treat it as a cap on total services or query cost. If 20 services are selected with Max per row = 3, you can still get 20 panels wrapped across multiple rows.

To limit processed entities, constrain **options, selections, and query scope**, not merely Max per row.

### 4.3. Working with the Source Template

Repeated instances are generated from a **template**; UI interactions on repeated copies can vary by version. To modify sibling panels, edit the **source template** and verify regenerated copies after saving/refreshing. If one service needs a completely different query and presentation from the rest, consider a **dedicated panel** instead of distorting the shared Repeat configuration.

## 5. Repeat Row to Group Panels by Service

When a service needs multiple metrics together, repeating a **row** prevents mixing checkout’s RPS with inventory’s latency.

### 5.1. Designing the Template Row

Create a row named “Health `${service:text}`” and place three panels inside it:

1. **Request rate (requests/s)** — a Time series.
2. **HTTP 5xx ratio (%)** — a Time series or Stat with a clear window definition.
3. **p95 latency (ms)** — a Time series from an appropriate histogram.

Set **Repeat row by variable = service** (UI wording may vary). Each row displays the same set of metrics for **one service Value** from the selected set. If the row supports collapse/expand, check behavior after reload and on another device.

### 5.2. A Repeated Row Must Share the Same Grain

Every panel in the row should share:

- The instance’s **Service Value**.
- Environment/region/cluster if the dashboard filters by those variables.
- The time range used to inspect the incident; panels with **time shift/relative time overrides** must state differences explicitly.
- Compatible rate/histogram windows for comparison, rather than panels silently using non-comparable values.

RPS for `lab` alongside p95 across all environments in the same row does not produce a consistent health picture.

### 5.3. Avoid Untested Nested Repeats

Some designs attempt **repeating rows by region, then repeating panels by service** inside, or vice versa. Instance counts then multiply: 5 regions × 8 services × 3 panels = **120 panels** before counting queries.

Support for combining multiple Repeats, variable scoping inside rows, and layout interactions can differ by version or dashboard model. Never assume arbitrary nested Repeats automatically bind both variables cleanly. If multi-dimensional comparison is needed:

- Prefer **one variable to repeat**, using the other as a shared filter.
- Or create dashboards per region and repeat by service within each.
- Or use a Table by `region + service` to narrow scope before drilling down.
- Test thoroughly on lab data on the exact Grafana version you will run.

## 6. PromQL for Repeated Instances: One Clear Question per Service

Suppose lab Prometheus has counter `http_requests_total{service,environment,status}` and classic histogram `http_request_duration_seconds_bucket{service,environment,le}`. Metric/label names are **illustrative**; verify in Explore before using.

### 6.1. Request Rate

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment="lab"
    }[$__rate_interval]
  )
)
```

When the panel repeats per `service` Value, each instance must filter only its corresponding service. Using `:regex` with `=~` can work both when dashboard selections are multi-value and when each instance receives one Value within Repeat scope. **Check Query Inspector on at least two instances** to confirm Grafana/version interpolated different Values rather than repeating the same combined selector in every panel.

Computing `rate` on each counter before `sum` handles input series counter resets better than summing raw counters before taking rates. The query returns **requests/second**, not cumulative request counts.

### 6.2. HTTP 5xx Ratio

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment="lab"
    }[$__rate_interval]
  )
)
```

The result is a **0–1** ratio when the denominator is positive and data is complete. In the panel, choose unit **Percent (0.0–1.0)**. Numerator and denominator must use the same service, environment, and rate window. With no requests (0/0), the ratio is **undefined**; do not force 0% just to make the row look healthy.

### 6.3. p95 Latency

For a **classic histogram** with label `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service=~"${service:regex}",
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

The returned value is in **seconds**, because the source duration metric uses seconds. The Grafana unit must match; if displaying milliseconds, apply proper presentation conversion. This calculation applies to classic histograms; native histograms have a different model/syntax—do not copy `_bucket` verbatim if the metric lacks those buckets.

Do not take the **average of per-pod p95s** as a substitute for service-wide p95. Aggregate histogram buckets properly before computing quantiles.

### 6.4. Multi-Series Panel and Repeat Must Not Double-Count

When a query has `sum by(service)` and variable `service` picks three Values, **one panel** can return three lines. When that same query runs inside **three repeated panels**, each panel can return one line for its service if scoped properly. Both views are valid for different questions, but never both repeat panels and have each panel show **all services**: that just yields three identical copies at extra cost.

If each instance also uses `sum by(service,instance)` across 20 pods, 10 services create 200 curves; decide **grain** before multiplying layouts.

## 7. Loki and Tempo in Repeated Content Groups

Repeating layouts by a variable does not mean every data source shares the same label names. For instance, Value `checkout` might filter Prometheus label `service`, while Loki uses `service_name`.

### 7.1. Log Panel per Service

Illustrative LogQL query for each service row:

```logql
{service_name=~"${service:regex}", environment="lab"} |= "timeout"
```

In a repeated row, the query must be scoped to that row’s Value. This LogQL searches log lines containing `timeout`; it does not directly measure failed HTTP request counts.

Do not embed days of raw logs in every row if the goal is checking health. It is usually better to:

- Show an error-log count/rate over a window when measurable.
- Add a **data link to Explore Loki** to read raw logs when needed.
- Preserve absolute time range, service Value, environment, and the right Loki data source UID during investigation.

If keeping a log panel inside each row, check line limits, query intervals, and the multiplicative impact of running many log queries across selected services.

### 7.2. Repeating by Service Does Not Produce One Representative Trace

Tempo/TraceQL can search spans of a service using a single-selection Value:

```traceql
{ resource.service.name = "${service}" }
```

Depending on instrumentation, `resource.service.name` may differ from Prometheus’s Value and must be mapped accurately. Having a checkout row **does not mean** all checkout requests share one trace, nor does it generate a Trace ID automatically. To inspect a waterfall, follow a log/exemplar/trace search result with a valid ID to the right Tempo data source.

Traces are subject to sampling and retention; finding no matching trace in a window does not prove the service never executed.

### 7.3. Do Not Force Every Source to Return Data at the Same Instant

Metrics are scraped periodically, logs may experience ingest delay, and traces may be sampled. Rows group **related signals**; they do not automatically align signal coverage. When comparing, state the time window, missing data, and measurement method of each panel.

## 8. Designing Layouts That Stay Readable When Repeated

### 8.1. Use Titles Showing the Current Value

A title like “HTTP requests/s” repeated 12 times is hard to tell apart. Use a variable-driven title such as “Requests/s — `${service:text}`” when supported by Grafana. When Text and Value differ, a friendly display name aids fast reading while queries still use the backend Value.

Never **use Text to filter Prometheus** if the label only stores `checkout` and Text is “Checkout API”. If two services/regions share identical option Text, include environment or sufficiently distinct names.

### 8.2. Shared Scales for Comparing Magnitudes

Across repeated panels, Grafana may auto-select Min/Max per panel’s data. Two charts can both show curves “filling the panel height” even when one is 10 req/s and the other is 1,000 req/s.

| Purpose | Suggested Configuration |
|---|---|
| Compare **absolute magnitude** of request rate across services | Consider a meaningful shared Y-scale or one multi-series panel |
| Compare **shape of change** per service | Auto-scale can be acceptable, provided Y-axis/legend labels are clear |
| Compare error ratios | Consistent 0–1 or 0–100 unit and scale across panels |
| Compare latency | Same seconds/ms unit, same window, and clear notice if axes differ |
| Null/No data present | Do not connect gaps or fill 0 to hide lost measurement |

A fixed Max set too low can clip values above Max. Preserve access to real numbers/tooltips and check peaks before assessing impact.

### 8.3. Selection Order and Screen Space

When users select multiple Values, option ordering can govern repeat order. Do not rely on implicit order to claim “the first service is always gateway”. If priority order matters, define variable query sorting or selection guidance; note that users can change selections.

For dashboards opened on laptops or wall displays:

- Keep charts wide enough to read the time axis and legend.
- Avoid putting too many unreadable tiny panels in one row.
- Use grouped layouts so responders scroll intentionally.
- If a system-wide comparison is needed, add an overview/Table before the repeated panels.
- Keep variable pickers and time range easy to verify; never let users think they are viewing all of production when only `lab` is selected.

### 8.4. Repeat Does Not Replace Investigation Prioritization

A dashboard repeating RPS for 50 services can still lack a way to know **which service to open first**. Combine:

1. **Overview**: System-level Stats/Time series and a Table ranked by errors, p95, traffic.
2. **Service selector**: narrow down entities to compare.
3. **Repeat panel/row**: consistent detail view for the chosen subset.
4. **Drilldown**: Explore, logs, and traces for the noteworthy service/route.

This makes flexible layouts serve a **diagnostic workflow**, not just duplicate charts.

## 9. Query Cost: Repeat Count Multiplies Panels and Queries

Repeat reduces configuration maintenance for dashboard authors, but **does not automatically reduce query cost**. When multiple instances render, each may query data for its corresponding Value.

### 9.1. Quick Volume Estimate

Suppose you select `N` services, each template row has `P` panels, and each panel has `Q` query expressions. A rough estimate of configured expression evaluations scales as:

\[
\text{Expressions configured across repeats} \approx N \times P \times Q.
\]

Examples:

| Selected Services | Panels per Row | Query Expressions per Panel | Total Expressions in Layout |
|---:|---:|---:|---:|
| 3 | 3 | 1 | 9 |
| 8 | 3 | 2 | 48 |
| 20 | 4 | 2 | 160 |
| 50 | 4 | 3 | 600 |

This is a **structural estimate**, not the exact number of backend HTTP requests. Grafana/data sources may batch or split requests, cache, run concurrently, or apply limits. Still, as instance count climbs, load, processing, and rendering costs can rise sharply, especially for multi-bucket histogram queries or high-cardinality labels.

### 9.2. What Drives Per-Query Cost?

- **Time range:** 15 minutes usually scans less data than 30 days, though this also depends on step and backend policies.
- **Step/Max data points:** determines evaluation steps per range query; does not replace choosing the calculation window.
- **Metric cardinality:** a query for `service` can read thousands of series across `pod`, `route`, or `status` without proper selectors and aggregations.
- **Aggregations:** p95 histograms across many buckets can cost more than a simple gauge.
- **Loki log volume:** many repeated panels querying raw logs can weigh more than one log count and an Explore link.
- **Tempo search:** searching traces for many services simultaneously can be costly and is rarely ideal by default in every row.
- **Auto-refresh cadence:** a 30-second refresh dashboard can generate continuous repeated load, especially if users pick `All`.

### 9.3. Deliberate Ways to Bound Load

1. Use `environment`, `cluster`, or `team` variables to narrow the `service` list before repeating.
2. Set defaults to the 2–5 services genuinely needing focus instead of blindly selecting `All`.
3. Aggregate at the **right grain** in Prometheus, e.g., `sum by (service)`, rather than returning every pod when only service RPS is needed.
4. Do not pack extra “just in case” queries into every repeated instance; provide data links to Explore for deep analysis.
5. Choose refresh intervals and time ranges suited to on-call needs.
6. Check Query Inspector and permitted backend performance metrics if the dashboard slows down.
7. When reviewing dozens/hundreds of services, use a Table/Top N to narrow down first, then Repeat a small subset.

**Do not assume collapsed rows or off-screen panels stop querying.** Fetching/refresh behavior can depend on version, layout, and rendering mechanics. Measure on your actual Grafana instance rather than using collapse as a guaranteed load limiter.

## 10. Null, No Data, Missing Series, and “No Repeated Instances”

There are at least four distinct situations:

| Observation on Dashboard | Possible Cause | What to Check |
|---|---|---|
| **No repeated instances at all** | No option selected in variable, empty Query variable list, broken chained filter | Variable’s current selection, options, and refresh |
| **Repeated panel exists but has no data** | Value selected, but metric/label/query returns no series | Interpolated query, time range, datasource, and labels |
| **Panel shows 0** | Measured 0 by valid calculation, or value filled to 0 | Raw samples, fill/transformations, scrape status |
| **Panel shows only stale samples** | Last not null reducer, cache, or time window covering past data | Sample timestamp, freshness, collection status |
| **Row has metrics but Loki shows no logs** | No logging, different label, ingest lag, retention, or permissions | Loki labels, query, time range, limits |

### 10.1. Query Variables Based on Active Telemetry Can Hide Failing Targets

Suppose `service` is populated by querying “services currently emitting metrics in Prometheus”. When a collector fails or a service stops emitting metrics, the service can vanish from the **options list**. The repeated instance disappears, making the dashboard look “clean and healthy” even though a service requires attention.

To monitor **every expected service**, consider using a service catalog source or an options list managed independently from traffic. Add a panel checking scrape/freshness status instead of inferring “no row means no problem”.

### 10.2. Zero Differs from Missing Measurement

For request counters, `rate` equal to 0 can mean the counter was measured and did not increment in the window. If the series is absent, `rate` may return nothing, **which does not mean 0 req/s**. For HTTP error ratio, `0/0` must not be treated as 0%.

In Repeat rows, a service lacking p95 due to missing histograms should clearly display **No data**, not green 0 ms. The `No value` field option changes display text without creating data; panel **No data** state and backend query errors must remain distinct.

### 10.3. Do Not Blindly “Fix” Empty Queries with or vector(0)

A query like `sum(rate(metric[5m])) or vector(0)` is sometimes used to replace **missing series** with 0 in controlled contexts. Applying it everywhere can mask telemetry outages or turn “unknown” into “no errors”.

Before doing so, clarify:

- When does an absent series **truly equal business zero**?
- Do you need labels/identifiers preserved so the repeated panel matches the service?
- Is there an independent signal for scrape/ingest/freshness?
- Would zero-filling distort error ratios, latency, or SLA/SLO?

For incident investigation dashboards, preserving genuine **Unknown/No data** is usually safer than a tidy row of zeros.

## 11. References in Titles, Legends, Tooltips, and Data Links

A useful Repeat configuration must show readers **which service’s instance they are viewing** and let them open matching deep queries.

### 11.1. Titles Using Text, Queries Using Value

Suppose variable:

| Option Text | Option Value |
|---|---|
| Checkout API | `checkout` |
| Inventory API | `inventory` |
| Payment Gateway | `payment` |

A repeated panel can use:

```text
Panel title: Requests/s — ${service:text}
PromQL label matcher: service=~"${service:regex}"
```

When an instance is scoped to checkout, the title displays **Checkout API**, while the selector filters Value **checkout**. If a query uses `${service:text}` inside a label while the backend only has `service="checkout"`, the panel may return empty despite a correct title.

When Text equals Value, mistakes go unnoticed; always test at least one option where Text and Value differ.

### 11.2. Data Links Must Preserve Instance Scope

For example, from the checkout row, an on-call engineer wants to open a detail dashboard. If the target dashboard’s variable Name is `app`, the URL must pass the **target Name** with the Value:

```text
https://grafana.example.test/d/service-detail/example
  ?var-app=checkout
  &var-environment=lab
  &from=<epoch-milliseconds>
  &to=<epoch-milliseconds>
```

This is a **structural template**, not a live URL because it contains placeholders and line breaks. Build links using Grafana’s Data links/Share features and inspect the final URL. A source dashboard having variable Name `service` does not mean the target dashboard uses the same Name. If the target uses `app`, pass `var-app`; dropdown Labels do not determine URL parameter Names.

Beyond service, preserve:

- Absolute **From/To** when reproducing past incidents, including timezone.
- Environment, region/cluster, route if they affect queries.
- Appropriate data source UID and tenant/organization; links do not grant permissions.
- Multi-value selections when a link should carry **the entire set**, rather than an ambiguous “All” text.
- Calculation window/step if two panels must match exact numbers.

### 11.3. Test Dynamic Data Links on Two Different Instances

If the “Open logs” button from both checkout and inventory opens Loki filtered to `checkout`, the link is broken even if the repeated panels display the right metrics. Do this:

1. Click a point/row on the checkout instance and inspect the target URL and query.
2. Repeat on the inventory instance.
3. Compare passed service Value, environment, and time range.
4. Check whether the Loki source label is actually named `service_name`.
5. Verify permissions and data presence instead of jumping to conclusions on an empty query.

In some Data link contexts, Grafana exposes field/series variables; distinguish **dashboard variables** from **datapoint variables** and use the appropriate syntax. Supported link syntax can differ by visualization/version, so never hand-assemble URLs with special characters without testing/encoding.

## 12. Managing Repeated Layouts via JSON and Provisioning

When dashboards are managed via source control or provisioning, repeat config is **part of the dashboard definition**. JSON fields and dashboard schemas can vary by version or newer dashboard models; export configuration directly from the Grafana instance you run.

### 12.1. Conceptual Panel Config Example

In some traditional dashboard JSON models, `repeat` references the variable **Name**; `repeatDirection` and `maxPerRow` control panel repeat layout. An **illustrative JSON fragment**:

```json
{
  "type": "timeseries",
  "title": "Requests/s — ${service:text}",
  "repeat": "service",
  "repeatDirection": "h",
  "maxPerRow": 3
}
```

This is **not a complete dashboard JSON**: it lacks datasource, queries, panel ID, position, schema version, and other required properties. In newer systems/dashboard schemas, repeat and layout representation can differ. Use **an export from your target instance** as the configuration baseline and verify import/reload, rather than treating the snippet above as a ready-to-provision file.

### 12.2. Conceptual Row Repeat Example

In dashboard models supporting row repeat, conceptually:

```text
Row template: Health ${service:text}
Repeat by variable Name: service
Children: Request rate, 5xx ratio, p95 latency
```

Child panels must reference the same variable scoped by the row; do not hardcode `service="checkout"` in a panel expecting the inventory row to fix it automatically. If a plugin or newer schema lacks the same structure, adapt using layout features provided by your actual Grafana version.

### 12.3. Post-Import / Provisioning Checklist

1. Does variable `service` retain the right Name, Type, query/options, and multi-value setting?
2. Do option Values match the backend in the target environment? Production may use different IDs than lab.
3. Do data source UIDs in panel queries exist and can target users read them?
4. Does the template panel/row still reference the right Repeat variable?
5. Are one, two, and multiple repeated instances rendered per current selections?
6. Are titles, units, thresholds, field overrides, and data links valid on every instance?
7. When switching environments and reloading, do instance counts, queries, and filters update properly?
8. Can resources/backends handle the default selections and actual auto-refresh rate?

Successful import only confirms configuration acceptance; **it does not prove each repeated instance’s queries are scoped properly**. Test at least two different Values after deployment.

## 13. Investigation Scenario: A New Deployment Slows One Service

**Hypothetical lab context:** the team just deployed a new version. The on-call selects three services: `checkout`, `inventory`, `payment`. The dashboard uses **Repeat row**, each row showing RPS, 5xx ratio, and p95 latency.

### Illustrative Data in the Same Observation Window

| Service | Requests/s | 5xx ratio | p95 latency |
|---|---:|---:|---:|
| checkout | 120 | 8% | 1,800 ms |
| inventory | 95 | 1% | 1,100 ms |
| payment | 20 | 0% | 280 ms |

These are **hypothetical numbers**, not real system evidence. Using a repeated layout, the on-call sees three distinct rows without building each group by hand.

### Step A — Verify Instances Really Match Their Service

Open Query Inspector on the RPS panel for both checkout and inventory. Confirm interpolated selectors filter `checkout` and `inventory` respectively. If both filter `checkout`, Repeat has a scoping/hardcoding bug even if the titles differ.

### Step B — Read Three Signals Together

Checkout has high 5xx and p95; inventory p95 is also elevated; payment is lightly affected. This provides an **investigation priority**. Yet one row of three numbers does not prove inventory is the root cause. Compare error onset timing, routes, dependencies, and traces.

### Step C — Open Explore and Logs

From the checkout row, open error Time series by route, then Loki logs for the matching window. If you find an `inventory timeout` log containing an instrumented Trace ID, open Tempo on the right backend to inspect the waterfall. Preserve environment/time range and row filters during drilldown.

### Step D — Check Missing Data

Suppose the payment row loses p95 because the histogram has no samples. Do not show p95 = 0 ms. A Repeat row must still report **no data** on the specific panel and prompt scrape/ingest checks.

### Step E — Evidence-Based Conclusion

Appropriate assessment: “In the observed window, checkout shows higher 5xx and p95, and inventory also shows rising latency. Verify the relationship between the two services using logs/traces and timing.”

Unproven claim: “Inventory definitely caused checkout errors because the inventory row has high p95.” Good group layout aids **signal comparison**; it does not establish causality on its own.

## 14. Common Mistakes and How to Check

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Only one panel despite Repeat enabled | Variable selects one Value, multi-value off | Check current selection and Repeat config |
| No repeated panels at all | Options list empty or chained variable changed | Check variable query, selected options, refresh |
| Every repeated panel shows the same curve | Query hardcodes service or misuses scoped variable | Query Inspector on **two instances** |
| Title changes while query stays identical | Title uses variable, query uses literal | Compare interpolated queries and labels |
| Panels work, but log link always opens checkout | Hardcoded data link or wrong Name/Value | Test link from two different Values |
| Selecting All makes dashboard very slow | Too many panels/queries or high source cardinality | Count instances, query expressions, data source load |
| Max per row = 3 yet 12 panels appear | Max per row only controls horizontal wrapping | Limit options/selections if needed |
| Two RPS charts fill the same height despite huge numeric difference | Different auto-scaled Axis Min/Max | Check units, Y-scales, actual values |
| Failing service disappears from dashboard | Telemetry-backed variable hid missing service | Cross-check service catalog and scrape status |
| 5xx ratio in one row shows No data | Zero denominator, missing counter, or wrong label query | Check numerator/denominator rates and targets |
| Row still shows old numbers after outage | Last not null or stale data | Check timestamps, freshness, and scrape status |
| Checkout group shows inventory’s p95 | Wrong query filter or wrong variable scope | Check selectors across all three panels in the row |
| Switching environment does not update repeats | Dependent service variable refresh misconfigured | Check options/values and reload per version |
| Editing one repeated panel changes others | Editing shared template, not an independent copy | Locate source panel and check saved config |
| Imported dashboard stops repeating | Variable Name/schema/plugin or datasource mismatch | Export/import, Inspect Data, permissions, Repeat config |
| No improvement when collapsing rows | Queries may still execute | Measure real load; do not treat collapse as query throttle |

### Layered Troubleshooting Method

**Layer 1 — Variables:** Name, Type, options, Text/Value, Multi-value, All, current selection, chained dependencies.

**Layer 2 — Layout:** which panel or row is the template, is Repeat by set to the right Name, are Repeat direction/Max per row sensible?

**Layer 3 — Query:** in each instance, what Value did the selector interpolate to? Are environment/region filters right? Is the query Range/Instant and using what window?

**Layer 4 — Data:** do series exist, are there enough samples for rate/p95, are scrape/ingest healthy?

**Layer 5 — Experience:** are titles and units clear, Y-axes comparable, links preserving Value and From/To, load time acceptable?

Never skip Layer 1 and jump straight to tweaking colors when two repeated instances are querying the exact same wrong service.

## 15. Lab: One Repeated Panel and One Repeated Row

### Preparation

Use a lab Grafana with Prometheus holding metrics for at least two services. If the lesson’s hypothetical metrics are absent, substitute real metrics/labels verified in Explore. Loki/Tempo are optional extensions; never generate production load just to populate charts.

### Part A — Prepare Variables

1. Create variable `environment`, Label “Environment”, with Value `lab` or valid lab environments.
2. Create variable `service`, Label “Service”, as Custom/Query with at least three Values: `checkout`, `inventory`, `payment` (or real lab services).
3. Enable **Multi-value**, select two services; record each option’s Text and Value.
4. If the Query variable depends on environment, switch environment and verify services refresh.
5. Test Include All if the environment is small enough and permitted; note how many Values All expands to.

### Part B — Repeat Panel

6. Create Time series “Requests/s — `${service:text}`” with a `rate` query scoped by service, environment, and rate interval.
7. Verify the panel works for a single service before enabling Repeat.
8. Enable **Repeat panel by variable = service**; pick Horizontal direction, Max per row = 2 or your UI’s equivalent layout.
9. Select one, two, and three services; record how many panels actually appear.
10. Inspect Query Inspector for checkout and inventory, proving selectors receive **two different Values**.
11. Compare Y-scales across panels and note when auto-scaling is unsuitable for magnitude comparison.

### Part C — Repeat Row

12. Create a template row containing three panels: RPS, 5xx ratio, and p95 (when histogram exists).
13. Put the scoped service name in the row title; check that all child panels use the same variable instead of hardcoded services.
14. Enable **Repeat row by service** using the feature supported by your version.
15. Select two services and confirm **two rows** appear, each with all three panels; if a real metric is missing, render the missing state accurately.
16. Test collapsing/expanding rows and observe behavior; do not assume collapse stops queries.
17. Switch selection from inventory to payment; confirm both row title and row data change.

### Part D — Scope, Load, and Drilldown

18. Try selecting All if service count is bounded; compute `N × P × Q` structurally and compare with generated panels.
19. Use Query Inspector or permitted metrics to check query latency with few vs. many selected services.
20. Add a data link from the RPS panel or row to a detail dashboard. Check target variable Value and Name, plus From/To.
21. If Loki is available, open logs for the matching `service_name`; if Tempo and a real Trace ID exist, open a related trace.
22. Test a service with no data in the selected range; explain how **panel No data** differs from **no repeated instance created**.
23. Save/reload the dashboard; confirm variable selections, Repeat, and links still work.
24. If the dashboard is provisioned, test in an authorized lab environment and verify datasource UID/variables/schema.

### Lab Results Table

| Check | Record |
|---|---|
| Grafana version, data source UID | … |
| Variable Name, Label, Text/Value options | … |
| Multi-value/All supported and configured? | PASS / FAIL |
| Selected Values / repeated panels count | … / … |
| Repeat direction, Max per row, layout | … |
| Queries of two instances receive different Values? | PASS / FAIL |
| Row count and panels per row | … |
| Units, Min/Max, rate windows semantically consistent? | PASS / FAIL |
| Did query load multiply excessively? | Notes and measurements |
| No data distinct from 0 and empty options? | PASS / FAIL |
| Data links preserve service/environment/From–To? | PASS / FAIL |
| Config intact after save/reload/provisioning? | PASS / FAIL / NOT_VERIFIED |

**Pass Criteria:** learner creates at least **two repeated panels** from one template or **two repeated rows** from a panel group; Query Inspector proves each instance filters a distinct service; instance multiplication impact is calculated; others can read the right service, unit, timeframe, and jump to Explore without losing filters.

## 16. Self-Check Questions

**1. How does Repeat panel differ from one multi-series panel?**  
A multi-series panel shares one space/axis to compare lines, while Repeat panel creates separate panels from one template for each selected Value.

**2. When should you choose Repeat row?**  
When each entity needs a **group of related panels** like RPS, 5xx, and p95 so on-call engineers can read all signals for one service inside one group.

**3. If only one Value is selected and Repeat yields only one instance, is Grafana broken?**  
No. Repeat creates instances for selected values; one Value normally produces one instance.

**4. Why must you check Query Inspector on at least two repeated instances?**  
To prove queries interpolated into **different Values**. Changing the title while keeping a hardcoded selector makes every panel return the same data.

**5. Does Max per row = 3 prevent the dashboard from creating more than three panels?**  
No. It mainly limits panels per row in horizontal layout, not option/query count.

**6. Why is All dangerous when repeating by high-label dimensions like pod or route?**  
Because it can generate huge numbers of repeated instances and queries, making the UI hard to read and straining backend resources.

**7. If a service vanishes from a telemetry-driven Query variable list, was it definitely deleted?**  
No. Data or scrape targets might be missing, query options changed, or filters wrong. Cross-check a service catalog and monitoring health.

**8. Two RPS charts both fill nearly their entire panel height—does that prove both services have the same RPS?**  
No. With different auto-scaled Y-axes, a 10 req/s panel and a 1,000 req/s panel can look identical. Read units, scales, and actual numbers.

**9. The payment row’s p95 panel shows “No data”; should you replace it with 0 ms?**  
No. Missing histograms/samples differ from actual zero latency; check telemetry.

**10. Does Repeat row cause a single Trace ID to represent the whole service?**  
No. A row is a display group; a trace ID belongs to one specific request/trace and must be found via logs, exemplars, or search.

**11. Why cannot row collapse be used as a promise of query load reduction?**  
Because fetching/rendering behavior while collapsed depends on version and data-loading mechanics; measure instead of assuming.

**12. Source dashboard has variable `service` and target has `app`; should the URL pass `var-service` or `var-app`?**  
Pass **`var-app`** with a valid Value, because the target dashboard’s URL uses the **target variable’s Name**.

## Key Takeaway

**Repeat panel** fits when you need **one metric across many entities**; **Repeat row** fits when you need **a set of panels per entity**. Both depend on the variable’s **actually selected Values**, and each instance must scope its queries properly rather than only changing titles. Keep repeated instance counts reasonable, label units/scales/time windows clearly, distinguish No data from 0, and preserve Values/time ranges on drilldowns. When entity lists grow large, use an overview or Table to narrow scope first; **flexible layouts are only helpful when they let responders investigate faster while preserving semantics and performance**.
