# Organizing Content with Rows or Tabs When Supported

## 1. The Problem: Many Signals on One Dashboard While Keeping Key Info Findable

In the **Flexible Layouts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics** from Prometheus, **logs** from Loki, **traces** from Tempo, or compatible sources. An operational dashboard may simultaneously track HTTP traffic, 5xx errors, p95 latency, queues, CPU, timeout logs, slow traces, and deployment info. When every panel is stacked sequentially without structure, viewers must scroll endlessly, risk missing alerts, and struggle to remember which panel relates to which incident hypothesis.

**Rows (vertical collapsible sections)** and **Tabs (context-based tabbed sections)** divide content into purposeful regions. They are **dashboard organization and navigation tools**; they do not change metric semantics, automatically fix queries, or replace data source permissions. The layout must guide operators from **symptom detection → scoping → cross-checking metrics/logs/traces → saving evidence**.

After this lesson, you can:

1. Choose **Row**, **Tab**, or a combination based on monitoring needs and Grafana version limits.
2. Create, name, order, and collapse/expand rows; organize tabs by service, signal type, or investigation question.
3. Distinguish **content grouping** from **panel placement** via Custom layout or Auto grid.
4. Use nested Rows/Tabs, Content outline, variables, repeated sections, and controlled visibility rules **when supported by your version**.
5. Avoid pitfalls where a hidden tab creates the false impression of “no incident”, or a collapsed row is assumed to stop backend queries.
6. Verify consistency of **time range, data source UIDs, units, labels, permissions, data links, and performance** across groups.
7. Build a sample Grafana dashboard for checkout error investigation, save it, and verify configuration after reopening.

> **Principle:** Rows divide a page into sections read sequentially; Tabs switch between **contexts that do not need to appear simultaneously**. Do not use Tabs merely to hide poorly designed queries, or Rows merely to create decorative headings.

## 2. Check Feature Support Before Designing

### 2.1. Rows Are Long-Standing; Tabs Depend on Dashboard Generation

Grafana has supported **Rows** in traditional dashboards since before Dynamic dashboards. On older versions, you can add a Row, move panels into it, and collapse via the row header. However, menu names, configuration models, and rendering can differ on newer versions.

**Tabs as a native dashboard grouping type** were introduced under the **Dynamic dashboards** program: experimental in Grafana 12.0 (2025), public preview in Grafana 12.4 (early 2026), and **general availability in Grafana 13.0 (April 2026)**. Grafana 13/later docs describe Rows, Tabs, nested groups, Auto/Custom layouts, and content control options. Do not assume Grafana 11.x or all 12.x releases provide the same experience.

| Grafana Environment | Rows | New-Model Tabs | Safe Approach |
|---|---|---|---|
| Legacy dashboard UI, typically pre-12 | Usually available | Not default | Use Rows and dashboard links if no Tabs button exists |
| Grafana 12.x | Yes | Depends on minor version and feature configuration; was experimental/public preview | Confirm on running instance; weigh preview feature risk |
| Grafana 13+ with Dynamic dashboards | Yes | Described as official feature in new-line docs | Verify actual capabilities, Edit rights, layout engine, and post-migration data |
| Dashboards with plugins or custom admin policies | Depends on allowed layout | Depends on version/plugin/config | Inspect real UI; never copy unsupported settings |

**Version numbers do not replace UI verification.** Features may be constrained by deployment configuration, compatibility modes, permissions, and product changes. To check, open **Edit dashboard** and look at panel-grouping controls. If you do not see **Add tab / Group into tabs**, do not manually edit dashboard JSON by guessing fields.

### 2.2. Three Preflight Steps Before Changing Layout

1. Confirm **Grafana version**, dashboard type, your account’s Edit permission, and whether the dashboard is managed by **provisioning/GitOps**.
2. Enter **Edit** to check for actions like **Add row**, **Add tab**, **Group panels**, **Content outline**, **Auto grid/Custom**, or equivalent names.
3. If Tabs are unsupported, choose the fallback plan: **clearly titled Rows + dashboard links** (e.g., Overview → Logs → Traces) or organize via folders and separate dashboards.

Never upgrade a system or enable experimental features in production solely to finish a lab without an approved change process and backup/migration plan.

## 3. How Do Rows and Tabs Differ in Information Decisions?

| Criterion | **Row** | **Tab** |
|---|---|---|
| Viewing style | Stacked vertically, usually coexisting on the page and collapsible/expandable | Viewer selects one context/tab to see its content group |
| Best used when | Sequential monitoring flow: KPI → detail → dependencies | Content serves distinct services/tasks or relatively independent investigation modes |
| Signals always visible | **Overview** Row placed at top and expanded by default | Keep critical KPIs in a shared region or prominent default tab; never hide alerts |
| Context switching | Scroll to row, expand/collapse row | Click target tab |
| Advantage | Preserves visual connection across sections on one page | Shortens page height and switches quickly between panel sets |
| Risk | Too many rows with vague titles still require scrolling | Other tabs hold vital data viewers fail to open and miss |
| Collapsing | Rows typically support collapse | Tabs typically display only the active tab’s content |
| Dependencies | Hierarchy organization and collapse state | Must verify tab support, links/selected state |
| With variables | Can use dashboard variables and section-level variables if supported | Similar, though tabs do not automatically hold independent time ranges |

**When two charts need direct side-by-side comparison:** putting them on **two different tabs** usually prevents seeing both at once. Keep both charts in the **same row/tab**, or use Explore Split View for comparative investigation. Tabs are a context-switching tool, not a side-by-side comparison mechanism.

### 3.1. Distinguishing Organization Dimensions

- **Functional dimension:** Overview / HTTP / Dependencies / Logs / Traces / Capacity.
- **Technical dimension:** Prometheus / Loki / Tempo.
- **Ownership dimension:** API Gateway / Checkout / Payment / Database.

You do not need to turn all three dimensions into three layers of Tabs/Rows. For an on-call operator, splitting by **investigation question** is usually more helpful than backend names: e.g., “Errors & Latency”, “Dependencies”, and “Log Evidence” can pull from multiple sources while sitting side by side purposefully.

## 4. Sample Dashboard Architecture: Checkout Incident Investigation

Suppose an SRE team manages `checkout`, `payment`, and the database. When checkout 5xx rises, they want to:

- Recognize impact severity within seconds.
- See which service and dependency are involved.
- Find error logs and specific trace IDs.
- Compare pre/post-deploy without mixing environments.
- Provide a separate capacity section for infrastructure engineers.

Illustrative design using **Rows**:

~~~text
Dashboard: Checkout Observability
Variables: environment, cluster, service
Time range: Last 1 hour (can pin absolute range during postmortem)

▼ Row 1 — Service Health (expanded by default)
   [Error rate %] [Requests/s] [p95 latency] [SLO status]
   [5xx vs total requests over time]

▼ Row 2 — Dependencies
   [Payment p95] [Database latency] [Timeout rate]
   [Data on same time range for correlation]

▶ Row 3 — Logs (collapsible until deep investigation)
   [Loki error logs] [Query context/trace_id]

▶ Row 4 — Traces and Evidence Links
   [Links to Tempo/Explore] [Slow trace examples]

▶ Row 5 — Infrastructure & Capacity
   [CPU/Memory] [Pod restarts] [Queue depth]
~~~

Design with **Tabs** on versions that support them:

~~~text
Dashboard: Checkout Incident Workspace
Global: environment, cluster, time range
Key KPIs: [5xx %] [Requests/s] [p95]  (if layout allows a shared area)

Tabs: [Overview] [Dependencies] [Logs & Traces] [Capacity]

Tab Overview:
    [HTTP metrics] [Errors] [Service breakdown]
Tab Dependencies:
    [Payment latency] [DB duration] [Timeouts]
Tab Logs & Traces:
    [Loki errors] [Trace IDs and links to Tempo]
Tab Capacity:
    [CPU] [Memory] [Pod restarts] [Queue depth]
~~~

**Model note:** depending on dashboard layout, you cannot always place KPIs outside Tabs at the same top level. If the current layout requires the same grouping type at the first tier, use a **“Summary” Row** holding KPIs and an **“Investigation” Row** holding the Tabs. Do not treat text diagrams as a guarantee of the layout tree in every version.

## 5. Nested Group Structures: Organize Enough, Avoid a Maze

According to Grafana’s newer dashboard groupings documentation, you can nest:

- **Rows inside Rows**.
- **Rows inside Tabs**.
- **Tabs inside Rows**.
- Do not nest **Tabs directly inside Tabs**. If deeper organization is required, you can use **Tab → Row → Tabs** when the current layout permits.

Current documentation describes group nesting limits; verify on your **specific version** and UI rather than assuming a fixed depth limit across all releases. A deep tree may satisfy technical limits while still making content hard for viewers to locate.

~~~mermaid
flowchart TD
  D[Dashboard: Checkout Workspace] --> R1[Row: Shared KPIs]
  D --> R2[Row: Investigation]
  R1 --> P1[Stat: 5xx and SLO]
  R1 --> P2[Time series: p95]
  R2 --> T1[Tab: Metrics]
  R2 --> T2[Tab: Logs and Traces]
  R2 --> T3[Tab: Capacity]
  T1 --> P3[HTTP and dependency panels]
  T2 --> R3[Row: Logs]
  T2 --> R4[Row: Trace links]
  R3 --> P4[Loki logs]
  R4 --> P5[Tempo/Explore links]
  T3 --> P6[CPU and queue depth]
~~~

### 5.1. Naming Rule: Clear at a Glance

Group names should answer the **viewer’s question**, for example:

| Vague Name | More Useful Name | Benefit |
|---|---|---|
| Row 1 | Checkout Health — HTTP & SLO | Identifies group and purpose |
| Row 2 | Dependencies — Payment & Database | Signals which metrics appear inside |
| Tab A | Logs & Traces — Request Evidence | Guides users to incident details |
| More | Infrastructure — CPU, Memory & Restarts | Avoids directionless “misc/other” buckets |
| Misc | Deep Diagnostics (open only when needed) | Reduces blind searching |

Keep **a handful of meaningful top-level groups** and add nested tiers only when many panels genuinely need division. A dashboard with 20 tabs of 1 panel each can be less usable than 4 well-named Rows.

### 5.2. Nesting Constraints to Verify

Newer Grafana docs note that at any nesting level, **sibling groupings generally share the same type** (all Rows or all Tabs), while inner groups may switch type per rules. There is also a restriction against Tabs directly containing Tabs. When using **Ungroup/Convert**, Grafana may require converting all sibling groups to one type. Therefore:

1. Sketch the layout tree before clicking Add/Group.
2. Put Tabs as children of a Row if you want to keep a separate KPI Row.
3. Do not try to mix Rows and Tabs at the same level if the UI disallows it.
4. Use a test dashboard before migrating many production panels.

## 6. Creating Rows in the Grafana UI

### 6.1. Workflow for a New Dashboard

1. Open **Dashboards → New dashboard** or a test dashboard with Edit permission.
2. Add at least one `Error rate` panel from Prometheus, verify the query returns data, and set the proper unit.
3. Click **Edit** dashboard. In classic Row UI, find **Add row**; in newer UI, look for **Add new element → Group into rows / Add row** or **Group panels**.
4. Create a Row titled **Service Health — HTTP & SLO**.
5. Place `Error rate`, `Request rate`, and `p95 latency` panels into that Row via grouping or moving.
6. Add a Row **Dependencies — Payment & DB** and place dependency panels inside.
7. Add a Row **Logs and Evidence** for Loki and Tempo links.
8. Save the dashboard, switch to View mode, and test expanding/collapsing each Row.
9. Reload the dashboard to verify contents, group order, and collapse/expand behavior.

Some versions support **Group selected panels**: select multiple panels and group them into a Row. Never drag a panel across a grouping boundary without verifying it actually joined the target group; use **Content outline** when available to inspect the tree.

### 6.2. What Is Collapse State For?

A Row usually has a header that toggles open/closed:

~~~text
▼ Service Health
    [Error rate] [Throughput] [Latency]

▶ Logs & Traces
    (Content collapsed in UI)
~~~

Collapsing is useful when:

- On-call engineers want to read top-of-page KPIs first.
- Long log sections only need opening when metrics show anomalies.
- Laptop/mobile screens have limited vertical height.
- A dashboard is shared across roles, while viewers can still expand deep sections.

**Do not assume collapsing means the backend stops receiving queries.** Query cost depends on Grafana version, rendering behavior, refresh/repeat, caching, and plugins. Collapsing **hides layout visually**; if you need to confirm request savings, measure via Query Inspector/network/Stats or source monitoring before and after. Never treat collapse as access control or a guaranteed way to prevent heavy queries.

### 6.3. Do Not Equate a Row with a Blank Text Panel Used as a Header

Avoid inserting multiple Text panels solely to create Row-like divider lines. A Row is a **container grouping**, enabling group management, collapse/repeat, or hierarchy depending on version. Text panels are appropriate for **usage instructions or SLO definitions**; they do not replace a Row’s structural role.

## 7. Creating Tabs When Supported by Your Grafana Version

### 7.1. Preflight Specifically for Tabs

In Edit mode:

1. Check whether **Add tab / Group into tabs** appears in the toolbar or group menu.
2. Check dashboard/folder edit permissions and layout compatibility requirements.
3. If opening an older dashboard through a migration flow, save a copy or keep an approved export/backup before changing multiple groups.
4. If the feature is preview/experimental in your running version, test only in a lab environment; **do not assume production safety**.

### 7.2. Steps to Create Tabs

Suppose a learner wants three Tabs:

~~~text
[Overview] [Dependencies] [Investigation]
~~~

Steps:

1. Click **Edit** dashboard.
2. If needed, use a parent Row named **Incident Investigation** to hold the Tabs, especially if keeping a shared KPI Row above.
3. On the appropriate grouping, click **Add tab** or **Group into tabs**.
4. Rename the first Tab to **Overview** and place HTTP metric panels inside.
5. Add **Dependencies** with payment/database metrics.
6. Add **Investigation** with Loki log panels and Tempo trace links.
7. Switch between all three Tabs, verifying which panels show and that none were placed in the wrong group.
8. Check the default/active tab, state retention across refresh, and navigation URLs **on your exact version**.
9. Save, reopen from a fresh link, and test even when the viewer lacks Edit permissions.

**Do not assume the active Tab name is always encoded in the URL**, or that linking to a panel in an inactive Tab automatically switches to that Tab. Navigation/deep-linking behavior can vary; test a concrete link with a Viewer account.

### 7.3. Avoid Hiding Critical Signals

Tabs must not cause viewers to overlook incidents on an unopened tab. For instance, if error rate > 5% is shown only in the `Dependencies` Tab while the dashboard opens `Overview` by default, the responder may miss it. Keep **health KPIs** in a default or shared region, or add verified navigation/status indicators; **Grafana Alerting** must still evaluate independently, never depending on which Tab a user opens.

### 7.4. What If Tabs Are Unavailable?

Do not mimic Tabs using unapproved third-party plugins. Three fallback options:

| Option | When Appropriate | Limitation |
|---|---|---|
| **Rows** | Want a single, easy-to-maintain dashboard | Viewers must scroll; can collapse to shorten page |
| **Dashboard links** | Large contexts with separate owners/permissions | Must manage multiple dashboards and pass variables/time range via URL |
| **Drilldown Explore** | Operators need interactive querying and quick comparison | Explore is not a fixed reporting layout |

When two dashboards link together, clearly align **service, environment, time range, and data source** to avoid misreading two contexts.

## 8. Auto Grid and Custom Layout: A Different Question from Rows/Tabs

Rows/Tabs answer “**Which group does a panel belong to?**”. Auto grid/Custom answer “**How are panels arranged inside a group?**”. In newer layout models, each group can hold panels using its own layout mode.

| Property | **Custom layout** | **Auto grid layout** |
|---|---|---|
| Panel size and position | Edited individually on the grid via drag/drop | Auto-arranged on grid by layout parameters |
| Multi-size screens | Requires testing actual breakpoints/viewports | Automatically reflows; suits multi-device dashboards |
| Differently sized KPIs | Easy to make one large Time series dominate | Suits cards/panels of relatively uniform dimensions |
| Drag-resize per panel | Usually available | Not the primary action; adjust via layout settings |
| Show/hide rules | Version-dependent, may not be supported in Custom | Newer model documents support inside Auto grid |
| Risk | Small unreadable panels, awkward whitespace | Panels packed into too many columns, losing comparison context |

### 8.1. Choosing Auto Grid for KPI Dashboards

For instance, an `Overview` tab has 4 Stat panels and 2 Time series. When viewed on a laptop, Auto grid adjusts column count based on **Min column width, Max columns, Row height** where supported. This is a good choice for responsive layouts without manual sizing.

### 8.2. Choosing Custom to Preserve Visual Relationships

To compare **5xx rate** on the left with **Loki error logs** on the right, an investigator may want two large panels with fixed proportions and aligned time axes. Custom layout reserves room for log lists or trace views instead of making every panel uniform.

**Do not confuse equal panel width with matching units.** A `req/s` curve, a log entries table, and a trace timeline do not share a Y-axis; each panel needs accurate title, unit, and tooltips.

## 9. Dashboard Layout Does Not Fix PromQL, LogQL, or TraceQL Queries

A Row or Tab only groups panels. The queries inside still use their configured data sources, selectors, transformations, variables, and time ranges.

### 9.1. Prometheus Example for Overview

Suppose metric `http_requests_total` has labels `service`, `environment`, `code`. Error rate query on scale `0–1`:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="staging"
}[5m]))
~~~

Use **Unit: Percent (0.0–1.0)** to display 5% when raw ratio = 0.05. To produce 0–100 numbers, multiply by 100 in PromQL and switch Unit to **Percent (0–100)**. Never let a Row header or Tab name make viewers forget that a query can lack series when the denominator has zero traffic.

p95 latency query from a classic histogram, if real metric and buckets exist:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="staging"
      }[5m]
    )
  )
)
~~~

Duration results have unit **seconds**, not percent. Metrics in both panels must share the same service/environment scope to compare correlation.

### 9.2. Loki Example for Investigation

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
~~~

Stream label names and JSON fields must be verified against real Loki data. Switching from `Overview` Tab to `Investigation` Tab generally keeps the **dashboard time range** shared; check whether the log panel has a local time override. Never conclude “no errors” from an empty log panel unless the log pipeline, permissions, retention, and parsing are verified.

### 9.3. Tempo and Data Links

A trace ID logged in a message can jump to Tempo if **derived fields, data links, or correlations** are configured. A `Traces` Row can contain links or suitable panels; do not assume every version embeds a full trace viewer inside dashboards. When opening a trace:

- Preserve or pass the appropriate investigation time range.
- Ensure Tempo data source UID and access permissions are valid.
- Match trace ID/log timestamp, not just service name.
- Never turn trace IDs into ultra-high-cardinality Prometheus labels.

### 9.4. Query Inspector Is Evidence; Row/Tab Is Structure

A `p95 checkout` panel may return No data because the metric is missing in production. Moving that panel to another Tab **does not fix the data source**. Check in order:

~~~mermaid
flowchart TD
    A[Panel has no data] --> B{Right data source and permissions?}
    B -- No --> B1[Check UID/roles/backend]
    B -- Yes --> C{Right query/labels/time range?}
    C -- No --> C1[Explore + Query Inspector]
    C -- Yes --> D{Raw data/frames present?}
    D -- No --> D1[Check scrape/ingest/retention]
    D -- Yes --> E[Check transformations/visualization]
    E --> F[Verify panel is in right Row/Tab and visible]
~~~

## 10. Principle: Important Things First, Details Later

### 10.1. Reading Order in an Incident Dashboard

A commonly useful sequence:

1. **Impact:** error rate, throughput, latency, affected entity count.
2. **Scope:** service, cluster, route, pod, and environment.
3. **Hypotheses:** downstream timeout, CPU saturation, restarts, deployment changes.
4. **Evidence:** logs and trace IDs.
5. **Deep diagnosis:** slow traces, queue depth, cardinality, underlying nodes.

This sequence does not necessarily map one-to-one to a Tab per step. A **top KPI Row** can stay expanded while remaining Tabs/Rows serve investigation branches. Users must be able to answer “Is there an incident requiring priority?” before asking “Which backend component caused it?”.

### 10.2. Panel Sizing Follows Decisions

| Signal | Suitable Form | Suggested Placement |
|---|---|---|
| Error rate (%), request rate, p95 | Small Stat/Gauge + large Time series | Top KPI row |
| Multi-line Loki logs | Wide Logs visualization | Investigation Tab/Row, open as needed |
| Pod restarts | Time series/Stat with annotations | Capacity or Dependencies Row |
| Traces | Link/trace view when supported | Investigation, preserving context |
| Query definitions/SLO notes | Short Text panel | Near relevant KPIs, not occupying full page |
| Long-retention comparisons | Historical Time series | Dedicated Tab or dashboard link |

Each group should have a **brief purpose note**, e.g., “These panels filter the same environment and service, except cluster-wide capacity”, preventing viewers from comparing mismatched populations.

## 11. Variables and Filters: Dashboard Scope or Group Scope?

### 11.1. Dashboard-Level Variables

A dashboard has shared variables:

~~~text
environment = staging
cluster     = cluster-a
service     = checkout
Time range  = Last 1 hour
~~~

When panels across multiple Rows/Tabs reference the same `service` and `environment` variables, viewers can switch services quickly. However, **interpolation lives inside each panel query**; a variable existing on the toolbar does not mean every query filters by it automatically.

Example Prometheus query:

~~~promql
sum(rate(http_requests_total{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}[$__rate_interval]))
~~~

And Loki:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
| json
| level="error"
~~~

These are examples only when metrics/logs carry those labels. For Text/Constant/Query/Data source variables, verify interpolation syntax and datasource compatibility per panel. Choosing `All` or Multi-value can expand results beyond expectations if tenant/cluster is unbounded.

### 11.2. Section-Level Variables and Filters (If Supported by Version)

Newer Grafana dashboard groupings docs describe **variables/filters at the Row or Tab level**. They allow a group to use a distinct scope, for example:

~~~text
Global dashboard:
  environment = production
  time range  = Last 1 hour

Row "API Gateway":
  instance = gateway-01

Row "Database":
  instance = postgres-02
~~~

In supported versions, panels inside a grouping can prioritize **section-level variables/filters** and fall back to dashboard-level variables if undefined in the group. Check precedence rules, name collisions, and behavior with nested groups on your exact version. Do not assume each tab gets an independent time range just because it has local variables: current docs state **the same dashboard time range** is shared across groupings.

### 11.3. Why Scoping Variables by Group Is Useful

Some dashboards monitor both Gateway and Database together, yet each uses distinct `instance` labels. With one global `instance` variable, users can only pick a value valid for one system at a time, leaving the other panel with No data. Section variables allow **two different instances over the same time window**.

| Need | Dashboard Variable | Section Variable (if available) |
|---|---|---|
| Switch environment for whole dashboard | Suitable | Risk of fragmentation if overridden carelessly |
| Compare Gateway and DB on two separate instances | May need two distinct variable names | Suitable when wanting same control name with separate scopes |
| Keep all panels on same service to correlate signals | Suitable | Be careful not to override service silently |
| Compare data at same hour across two Tabs | Shared time range | Do not assume independent time range |

**Group variable checklist:** pick two groupings, change one section variable, verify only intended panels update their queries; confirm other panels keep the same time range and proper data source UID.

### 11.4. Do Not Treat Variables as Access Control

Even if a Row named `Production` sets `environment=production`, users can still alter URLs/queries within their real permissions. **Grafana folder/dashboard permissions**, **data source permissions**, backend ACLs, and tenant isolation must be designed independently. Never use a hidden Tab to hold confidential data for unauthorized viewers.

## 12. Repeat Rows/Tabs and Conditional Visibility: Advanced Features with Risks

### 12.1. Grouping Repeated by Variable

On supported versions, **Repeat by variable** generates multiple panels/Rows/Tabs from a **Multi-value variable**. For example, `service` selects:

~~~text
service = [checkout, payment, inventory]
~~~

Designing a template Row with 5xx rate, throughput, and p95 and repeating by `service` can generate three Rows:

~~~text
▼ Checkout — 5xx / throughput / p95
▼ Payment  — 5xx / throughput / p95
▼ Inventory — 5xx / throughput / p95
~~~

If the version supports repeated Tabs, you might instead get:

~~~text
[Checkout] [Payment] [Inventory]
~~~

**Note:** generated groups are **dynamic template instances**, not permanently independently editable sections. Direct editability of repeated copies, position persistence, ordering, and instance limits vary by version. Using **All** across hundreds of services can generate too many groups and queries, making the dashboard unwieldy.

### 12.2. Limit Group Count and Scope When Repeating

Before enabling repeat:

1. Verify the variable truly supports **Multi-value** and options represent the intended set.
2. Test with 1 service then 2 services, counting generated groups.
3. Bound selection counts and cardinality, especially for ephemeral pods/instances.
4. Confirm each repeated group’s query filters only **its corresponding value**, rather than running the same `All` query inside every group.
5. Reload the dashboard and verify names, group count, and ordering.
6. If using the **-- Dashboard -- special data source** to read data from another panel, check references carefully. Grafana docs note cases where panels inside repeated groups using `-- Dashboard --` still reference the **original template panel**, not the corresponding panel in the repeated instance.

Therefore, if per-service panels share derived transformations, verify refIds/source panels rather than assuming copying a Row yields completely isolated panel graphs.

### 12.3. Show/Hide Rules When Supported

In newer layout models, rules may include:

- **Template variable**: hide/show a panel, Row, or Tab by variable value.
- **Time range less than**: hide/show depending on time window width.
- **Query result**: `Has data`/`No data` rules for **panels** on supported versions, **not assumed** for entire Rows or Tabs.

Per current docs, show/hide depends on **supported layouts**; Auto grid supports it while Custom has restrictions. Test conditions directly in the editor rather than claiming a rule works in every layout type.

For example: show the **Detailed Logs** panel only when the time range is under 1 hour and variable `mode` equals `investigation`. This reduces UI clutter, **not a guarantee of query savings** or security enforcement.

### 12.4. Hiding a Panel Does Not Prove No Data Exists

If a panel is hidden by a `Has data/No data` rule, viewers may not know whether:

- The query truly returned `No data`.
- The query failed with permission/timeout errors.
- The rule uses a misselected variable.
- The panel is hidden because the time range exceeds the threshold.
- Transformations filtered out the data.

Provide a **clear KPI/status in an always-visible area** or a fallback message/link so “hidden” never turns into “OK”. For real alerting, use **Grafana Alerting** with independent evaluation rules, never relying on UI-selected Tabs.

## 13. Performance: Do Not Assume Hidden Groups Lighten Backend Load

### 13.1. Large Dashboards Have Multiple Cost Layers

A 40-panel dashboard creates load across layers:

| Layer | Cause | What to Check |
|---|---|---|
| Browser | Chart rendering, long logs, heavy DOM/layout | Client CPU/memory and responsiveness |
| Grafana server | Query coordination, transforms, panel rendering workflow | Query Inspector, request/status where available |
| Prometheus | Broad PromQL, rate over many series, high cardinality | Query duration/series count, backend metrics |
| Loki | Overly broad log selector, long range, heavy line parsing | Query volume, scan/timeout, limits |
| Tempo | Searching traces over wide range or many services | Search limits, retention, sampling |
| Variable queries | Multiple label-values queries on load/filter change | Refresh policy, option count, query timings |

Collapsing a Row reduces **visual clutter**, but if resource savings matter, **measure** afterward, because Grafana versions and plugins handle hidden panel fetching differently.

### 13.2. Before-and-After Measurement

A fair verification:

1. Fix **data source, service, environment, absolute time range, refresh interval**.
2. Open the dashboard with all Rows/Tabs in the initial state; record request count and query duration using allowed tools such as Query Inspector, Stats, or backend monitoring.
3. Collapse a Row or switch Tabs, and record changes in **executed query count** on refresh.
4. Toggle states back to check for prefetching/caching/per-group refreshes.
5. Test with the target user role, browser, and real Grafana version.
6. Report accurately: “measured reduction of X requests” or “only reduced visible content”; never infer one from the other.

Never rely on **expanding/collapsing Rows** as a guaranteed way to reduce Prometheus load without measurement data.

### 13.3. More Verifiable Ways to Reduce Load

- Filter `environment`/`service`/`cluster` directly in PromQL/LogQL; avoid overly broad `All`.
- Narrow time ranges or tune query step/rate windows deliberately.
- Use summary panels/stats and drill down to Explore only when detailed logs/traces are needed.
- Split oversized dashboards into specialized linked dashboards if groups have different owners/refresh cadences.
- Limit repeated services/pods and variable queries.
- Verify transformations do not retain unnecessary fields/series.
- Use caching/recording rules appropriately where architecture permits, without expecting layout itself to alter data.

## 14. Navigation, Data Links, and Investigation Context

### 14.1. Content Outline Helps Locate Groups

In newer dashboard UIs, **Content outline** shows the tree of dashboard, Rows, Tabs, and Panels. When a dashboard has dozens of sections, the outline provides better navigation than scrolling for headings. If an item is missing, check whether it is hidden by a rule, misgrouped, or unsupported by your Grafana version.

### 14.2. From Row/Tab to Explore

Suppose the `Investigation` Tab shows Loki logs, and the investigator wants to compare with Prometheus:

1. From the error panel, open Explore using the available link/action.
2. Note the actual PromQL or LogQL query, time range, and data source UID.
3. Open Explore Split View if needing two sources side by side.
4. From a log with `trace_id`, open Tempo if derived fields/data links are configured.
5. Return to the dashboard via an appropriate link, checking that variable selections and time range have not shifted unexpectedly.

**A Tab is not an Explore session**; changing a query in Explore does not automatically update dashboard panels or preserve dashboard variables verbatim.

### 14.3. When to Split into Multiple Dashboards Instead of Multiple Tabs

A large section like **Database Capacity** may belong to another team and run heavy queries. If Tabs are unsupported or governance requires distinct folder permissions, create a dedicated dashboard and connect via **Dashboard links**. Check:

- Does the link carry the right **time range/variables**?
- Does the target dashboard’s data source point to the same environment/tenant?
- Does the user have permissions on the folder, dashboard, and backend?
- Do breadcrumbs/titles help return to the overview dashboard?
- Does the target dashboard run queries the user is not allowed to view?

**Tabs inside one dashboard do not create per-group ACLs.** If two audiences have different access rights, never use Tabs to simulate security boundaries.

## 15. Usability, Small Screens, and Accessibility

### 15.1. Order, Language, and Labels Beat Color Alone

A dashboard named `Checkout Incident Investigation` with Tabs named `A`, `B`, `C` wastes operator time. Use:

- **Short, concrete names** like `Overview`, `Dependencies`, `Logs & Traces`.
- Panel titles stating metric + unit + window, e.g., `HTTP 5xx / requests (%) — 5m rate`.
- Thresholds and SLO explanations in panel descriptions; never rely on “green/red” as the sole information carrier.
- Order flowing from customer impact to deep diagnostics.
- A brief “How to use this dashboard” note if viewers need to know sections are collapsed or live in another Tab.

### 15.2. Small Screens

On desktops, a tab bar may fit four Tabs easily; on narrow screens, titles can truncate or overflow. Auto grid inside groups helps responsiveness, but Tab bars and group menus still need real-device testing.

Test at least:

1. Large desktop display.
2. Narrow laptop viewport.
3. If the ops team uses phones, Grafana’s actual mobile view.

Especially for log panels, keep enough width for timestamps, labels, and messages. A Row with 8 tiny plots side by side may fit a grid yet fail investigation because tooltips and legends overlap.

### 15.3. Keyboard, Screen Readers, and Color

Do not assume every drag/drop action or Tab switch is accessible across all browsers. Check:

- Navigating between Row headers/Tabs and panels via keyboard where supported.
- Reading titles/descriptions without relying on color position.
- Contrast across light/dark themes.
- Clear names instead of emoji-only tabs.
- No critical alert sitting solely inside a hidden/off-scroll Tab without an aggregate indicator.

Choosing a clean layout does not replace dedicated accessibility checks on your running Grafana version.

## 16. Editing, Ungrouping, Deleting, and Provisioned Dashboard Management

### 16.1. Ungroup Is Not Delete

In newer grouped layouts, **Ungroup** removes the grouping layer while **keeping the panels**, and may require converting child layout/group types to remain valid. **Delete grouping** can delete both the group and **all panels inside it**. Before operating on an active dashboard:

1. Save or export a copy per team policy.
2. Record panel count, panel titles, and key UIDs/IDs.
3. Test **Ungroup** on a dashboard copy if you only want to promote panels to the parent tier.
4. If nested rows/tabs exist, check prompts for **Convert to Rows/Tabs** or Auto/Custom before confirming.
5. Inspect **repeat options**: ungrouping may drop repeat settings attached to the removed group.
6. Afterward, recount panels and confirm queries/data links/variables remain intact.

Do not click Delete merely to remove a section border/tab wrapper. **Ungroup** and **Delete** have very different impacts on dashboard data.

### 16.2. Row Headers Can Be Hidden in Newer Layouts

Newer docs describe a **Hide row header** option. When hidden, panels may look as though they do not belong to a Row. However, a Row with a hidden header **cannot be collapsed** in that mode. Thus, if the goal is collapsing logs/capacity sections, do not hide that row’s header just for a “cleaner” look.

A Row’s **Fill screen** option (when available) adjusts display sizing, not security settings or query time windows.

### 16.3. Dashboard JSON: Be Careful Between Legacy and New Layouts

Grafana has multiple dashboard storage generations:

- Traditional dashboards typically represent Rows as `row`-type panel entries with `gridPos` positioning.
- **Dynamic dashboards** layouts use new layout/grouping structures to represent Rows, Tabs, Auto grid, visibility, and nesting.
- Specific schemas can change across migrations/upgrades; **never hand-craft JSON with guessed `tabs`/`rows` keys** and import directly into production.

When dashboards are managed via GitOps/provisioning:

| Item | What Must Be Verified |
|---|---|
| Schema/version | Matches the target Grafana dashboard format? |
| Dashboard UID | Does not accidentally create a duplicate or overwrite another dashboard |
| Panel identity | Panel IDs/refIds and data links stay consistent? |
| Group hierarchy | Panels sit in the right Row/Tab, no unintended empty groups |
| Data sources | Real UIDs and query permissions exist in target environment |
| Variables | Defaults, Multi/All, and section-level scopes if present |
| Repeat/visibility | Rules supported and working after import |
| Rollback | Export/Git commit ready to revert if layout edit fails |

**No universal “works-on-all-versions” JSON template** is assumed in this lesson. Export the model from **a dashboard created and saved by the target Grafana instance**, diff after modifying Rows/Tabs, and only then integrate into your pipeline.

### 16.4. Permissions Inside Dashboards

Panel groupings are strictly UI. To separate dashboards for teams with different permissions, use **folder/dashboard permissions, data source permissions, and backend roles**. Even when a Tab is not displayed, underlying data sources/queries may still need backend protection. Never rely on collapse/show-hide/section variables to prevent unauthorized access.

## 17. Rows/Tabs Troubleshooting Table

| Symptom | Possible Cause | Check / Resolution |
|---|---|---|
| No Add tab button | Older Grafana version, feature config, or permissions/layout | Check version and Edit UI; use Rows/links if unsupported |
| Cannot create Tab inside Tab | Disallowed nesting structure | Place an intermediate Row if appropriate and supported |
| Cannot mix Row and Tab at same level | Sibling groupings share one type | Pick one group type at that level or use parent Row holding Tabs |
| Panel “disappeared” after grouping | Inside another Tab, collapsed Row, or hidden grouping | Open Content outline and inspect hierarchy |
| Panels vanished after Delete row/tab | Deleted grouping along with descendants | Restore from copy/Git/version history per process |
| Repeat config lost after Ungroup | Repeat config was bound to removed group | Re-create repeat intentionally, watch prompts |
| Row header gone, cannot collapse | Hide row header enabled | Show header if collapse is needed |
| Row collapsed yet Prometheus still receives queries | Collapse does not guarantee stopping queries | Measure backend requests; optimize queries or split dashboard |
| Changed service but only one Tab updated | Different query/section variable scopes | Check interpolation and section vs dashboard variables |
| Two Tabs share time range yet show different timestamps | Panel-level time overrides or different timezones | Check panel query options and timestamps |
| Show/hide rule unavailable | Custom layout or unsupported version | Check Auto grid, rule types, and version |
| Hidden Tab causes missed incident | Only looking at active Tab | Keep aggregate KPIs/independent alerts and clear navigation labels |
| Layout shifted after import | Different schema/layout engine version, conversion | Export on target version, check migration and rollback |
| Logs empty when opening Tab | Loki selector/retention/permissions/ingestion | Use Query Inspector and Explore; do not blame Tab immediately |
| Link to Tempo fails to open | Wrong derived field/UID/permissions/time range | Check trace ID, link encoding, and data source |
| Dashboard slow due to repeated tabs | Multi/All too large or heavy queries | Restrict variable options, measure query count |
| Panel in repeated group reads original panel data | `-- Dashboard --` datasource ref not remapped | Use independent source/query or verify refs per repeated instance |

## 18. Practice A — Choosing Row vs. Tab from Real Requirements

### 18.1. Problem Statement

An SRE team has a dashboard monitoring `checkout`. Data to present:

| Information Group | Panel Count | Characteristics |
|---|---|---|
| KPIs: 5xx, request rate, p95, SLO | 4 | Must be visible immediately upon opening |
| Payment and database dependencies | 3 | Checked once an incident needs scoping |
| Loki error logs | 2 | Needs wide space, can be tall |
| Traces/Tempo links | 2 | Opened only when investigating specific requests |
| CPU, RAM, pod restarts, queue | 4 | Primarily for infrastructure engineers |
| Deployment annotations and runbook | 2 | Useful while multiple hypotheses remain open |

**Requirement:** design at most **two navigation tiers** if appropriate, keeping KPIs always visible; provide designs both when Grafana supports Tabs and when only Rows exist.

### 18.2. Suggested Design: With Tabs

~~~text
Dashboard — Checkout Incident Workspace
Global variables: environment, service; shared time range

Row 1: Shared KPIs (4 panels, expanded by default)
Row 2: Investigation
  Tab "Dependencies": 3 panels + deployment annotations
  Tab "Evidence": 2 Loki logs + 2 trace links
  Tab "Capacity": 4 panels
  Tab "Runbook": remediation guide and links
~~~

**Explanation:** The KPI Row preserves overall status. The Investigation Row acts as a parent so Tabs do not conflict in grouping type at the top level. Viewers navigate by **task**, without needing to know underlying backends.

If your version imposes different nesting/grouping constraints, adapt in the UI and document them. Do not try to force unsupported structures.

### 18.3. Suggested Design: Without Tabs

~~~text
Dashboard — Checkout Incident Workspace

▼ Row "Shared KPIs" (4 panels)
▶ Row "Dependencies" (3 panels)
▶ Row "Evidence — Loki & Tempo" (4 panels)
▶ Row "Capacity" (4 panels)
▶ Row "Runbook & Deploy" (2 panels)
~~~

This structure prioritizes clearly titled Rows, keeping KPIs open by default and deep sections collapsed. If logs/traces are too heavy or target users with different permissions, move them to a **separate dashboard with dashboard links** instead of one giant Row.

### 18.4. Reflection Questions

1. Why not hide error rate inside the `Evidence` Tab?
2. If users need to see payment timeouts **at the same time** as 5xx rate, where should they go?
3. If `Capacity` requires different source permissions, is a Tab secure enough?
4. If a Row has 20 panels, does collapsing guarantee fewer queries?
5. If changing `service` at dashboard level while the `Evidence` Tab has its own section variable, what must be checked?

**Guided Answers:** KPIs must remain visible; two charts compared directly belong in the same area or Explore Split View; Tabs do not enforce ACLs; collapse requires performance measurement; section variables may override/fall back and interpolated queries must be checked.

## 19. Practice B — Building, Verifying, and Handing Over a Dashboard

### 19.1. Practice Prerequisites

- Grafana configured with at least one populated data source or a provisioned learning environment.
- Learner has permission to create/edit a test dashboard.
- Prometheus `up` can be used if app metrics are absent; if Loki/Tempo data does not exist, record **not yet tested** and use descriptive placeholder panels instead of fabricating logs/traces.
- If Tabs are unavailable in your version, implement the Rows design and note the version limitation. Never enable preview features in production.

### 19.2. Steps

1. Create dashboard `Checkout Layout Lab`, set time range to `Last 30 minutes`, then optionally pick an absolute range for reproducible testing.
2. Create 4 simple panels: `up` (Prometheus), a real app metrics query if available, a panel describing Loki status, and a panel explaining Tempo links.
3. Group the 2 metrics panels into Row `Health`. Group the remaining 2 panels into Row `Investigation`.
4. Collapse/expand `Investigation`, confirming panels can still be reopened and were not deleted.
5. If your version supports Tabs, use Row `Investigation` as parent and create two Tabs: `Logs`, `Traces`. Move each panel into the right Tab.
6. Inspect contents with **Content outline** if available, recording panel count and tree structure.
7. Toggle `Investigation` between Auto grid/Custom (if available), observing changes in panel sizing and column count.
8. Create a dashboard variable `environment` only if telemetry has that label; otherwise use a sample UI variable without wiring it into queries and note the limitation.
9. If section-level variables exist, test one group-level variable with a different value and verify its impact scope; do not change a group’s time range and assume it is independent when time range is actually shared.
10. If repeat/conditional show-hide exists, test on a small copy with one/two variable values; do not enable `All` on a large list.
11. Save, reload, switch tabs/collapse, and check dashboard URL, time range, and View permissions.
12. Open Query Inspector on at least one real panel and verify raw data, source UID, and filters did not change from grouping actions alone.

### 19.3. Result Log Template

~~~text
Dashboard UID/folder:
Grafana version and layout mode:
Rows present? Tabs present? UI evidence:
Hierarchy diagram after saving:
Names of each Row/Tab and child panels:
Are KPIs immediately visible on default open?
Time range and timezone:
Data source UIDs, queries/refIds:
Dashboard-level and grouping-level variables (if supported):
Auto/Custom mode:
Repeat/show-hide and verified limitations:
Behavior after collapse/tab switch:
Backend request count before/after (if measured):
Tested permissions and remaining errors:
Conclusion: PASS / FAIL / NOT VERIFIED:
~~~

**Pass Criteria:** Rows/Tabs show the intended panel groups; panels/queries are not lost after saving and reloading; the learner can explain why the layout was chosen, what the running version supports, and why a hidden group **does not mean** missing telemetry or restricted permissions.

### 19.4. Advanced Exercise: Refactoring a Long Dashboard

An old dashboard has 18 sequentially stacked panels, six heavy LogQL panels, and two panels using the `-- Dashboard --` data source. The learner should:

- Sketch a new layout tree with a **KPI Row** and an Investigation group.
- Choose Rows or Tabs based on supported capabilities.
- Identify which panels must sit in the same Tab/Row for direct comparison.
- Before repeating groups, identify the risk of `-- Dashboard --` references.
- Design a plan to measure query cost instead of assuming collapse reduces load.
- Prepare a rollback plan from dashboard backup/Git.

Valid answers vary by permissions, data source count, and viewer workflows. Grading depends on **clear rationale, Inspector evidence, and explicitly stated limitations**.

## 20. Checklists and References

### 20.1. Pre-Publish Checklist

- [ ] Verified Grafana version, layout engine, and Edit permissions.
- [ ] If using Tabs, confirmed target version truly supports them in this environment rather than relying on screenshots from another release.
- [ ] Key KPIs are prominent immediately upon opening the dashboard.
- [ ] Row/Tab names clearly express task, service, or signal type.
- [ ] Group structure complies with nesting/sibling rules of the current version.
- [ ] Panels requiring simultaneous comparison are not split across two Tabs without another comparison tool.
- [ ] Row collapse/expand works after save and reload; panels are not accidentally deleted.
- [ ] Auto grid/Custom is chosen to fit goals and target devices.
- [ ] Variable scopes, section filters, and current values are checked after switching Tabs/Rows.
- [ ] Time ranges, units, service/environment, and data source UIDs of groups are clearly documented.
- [ ] Repeat and conditional visibility are used only when version/layout supports them; cardinality is controlled.
- [ ] Collapse/hidden tabs are never treated as security boundaries or guaranteed query throttles.
- [ ] Folder/dashboard/data source and backend permissions are configured independently.
- [ ] Explore/Loki/Tempo links preserve trace IDs, variable values, and time range.
- [ ] Ungroup/Delete are distinguished and a copy exists before restructuring active dashboards.
- [ ] JSON/provisioning is exported/diffed from the **target Grafana**, with a rollback plan.
- [ ] Dashboard tested on real user screens and with the Viewer role.
- [ ] Panels still return valid results in Query Inspector, not merely “looking like charts”.
- [ ] Learner can explain when **Rows suffice**, when **Tabs help**, and when to **split into separate dashboards**.

**Conclusion:** Rows organize vertical reading flow and support collapsing; Tabs provide quick context switching when supported by your version. Combined thoughtfully with **Auto grid/Custom**, variables, data links, and clearly scoped queries, a Grafana dashboard becomes an incident investigation interface rather than a page of disconnected charts. Treat panel grouping as **information design**, not a fix for data issues or an access control boundary.

### 20.2. Official Documentation

These sources help verify **versions**, grouping behavior, and current UI:

- Grafana — Dashboard panel groupings, Rows/Tabs, nesting, section variables, ungroup: https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/
- Grafana — Create dashboards, Auto grid/Custom, repeat/show-hide: https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/
- Grafana — Panels and visualizations: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/
- Grafana — Configure panel options and repeating panels: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/
- Grafana — Dashboard variables: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Dynamic dashboards (experimental, Grafana 12.0, 2025-04-10): https://grafana.com/whats-new/2025-04-10-dynamic-dashboards/
- Grafana — Dynamic dashboards public preview (12.4, 2026-01-14): https://grafana.com/whats-new/2026-01-14-dynamic-dashboards-in-public-preview/
- Grafana — Dynamic dashboards GA (Grafana 13, 2026-04-08): https://grafana.com/whats-new/2026-04-08-dynamic-dashboards-is-now-generally-available/

Pages under `latest` may describe layouts newer than your lab instance. When differences arise, record **actual version, support status, query context, and verified interaction outcomes**. Do not treat documentation demos/screenshots as proof that your Grafana instance has the same features enabled.
