# Distinguishing Auto Grid from Custom Layout by Version

## 1. Lesson Objectives

In the **Flexible Layouts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, engineers design Grafana dashboards to visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. A dashboard may contain Stats for service health, Time series for traffic, Heatmaps for latency distribution, Tables for top errors, logs, and links to traces. **Layout** determines what an on-call operator sees first, whether panels remain readable across different screens, and whether adding or removing panels breaks the arrangement.

Grafana provides two panel arrangement modes to distinguish:

1. **Auto grid** — **self-arranging layout**: Grafana adjusts panel sizes and positions to fill the grid according to global rules, rather than the user positioning each panel individually.
2. **Custom layout** — **custom grid**: the user actively drags, drops, and resizes each panel’s width and height to build an information hierarchy.

These options **depend on Grafana version, dashboard schema, and editing mode**. On older Grafana versions, users mainly encounter the traditional fixed grid; on versions with **Dynamic dashboards**, Auto grid and Custom are two explicit layout modes. Never instruct someone to “click Auto grid” without verifying the environment supports that feature.

After this lesson, learners can:

- Explain the pros/cons of Auto grid and Custom in terms of **readability, flexibility, small screens, and maintenance effort**.
- Identify the active layout and how to switch it using the Grafana UI appropriate to the version.
- Adjust **Min column width, Max columns, Row height** in Auto grid when provided; understand why you cannot freely drag a single panel’s corner.
- **Move and resize** panels in Custom and recognize classic `gridPos` grids.
- Choose positions for critical panels during incident investigation rather than arranging solely for aesthetics.
- Combine **Rows, Tabs, Variables, Repeat**, and **Show/hide rules** conditionally depending on version support.
- Test dashboards when switching layouts, across different screen sizes, and with Viewer accounts.
- Keep dashboard contents stable across JSON management, provisioning, and Grafana upgrades.

> **Scope:** This lesson focuses on **panel layout** and verifying capabilities by version. Illustrative PromQL/LogQL queries only run when matching data sources/labels exist. Auto grid does not generate metrics, Custom does not alter source data, and layout is not an authorization mechanism.

## 2. What Is “Layout”, and How Does It Differ from “Visualization” and “Query”?

A dashboard has three layers to separate:

| Layer | Responsibility | Examples |
|---|---|---|
| **Query / Data source** | Select data and calculations | PromQL calculating requests/s; LogQL filtering logs; Tempo fetching traces |
| **Visualization / Panel** | Present data inside a single panel | Stat, Time series, Table, Heatmap, Logs |
| **Dashboard layout** | Determine panel position, size, order, and grouping | Auto grid, Custom, Rows, Tabs |

Switching a Time series from Custom to Auto grid **does not change the PromQL expression**, nor does it automatically fix units or thresholds. It changes the **presentation space**, which can cause legends, axis labels, tooltips, tables, and key info to clip or wrap differently.

For example, a Stat “HTTP 5xx = 6.2%” needs to be large enough to read from a distance; a Table listing 40 DOWN pods needs enough width for pod/namespace names and height for multiple rows; a Time series needs a wide enough time axis to reveal error peaks. Placing all three panels in uniformly sized tiles may be convenient to manage, but is not always optimal for incident analysis.

### 2.1. Observation Hierarchy Should Flow from Overview to Root Cause

A practical arrangement:

~~~mermaid
flowchart TD
    A[Top row: 4 Stats<br/>Traffic / 5xx / p95 / Targets DOWN] --> B[Middle row: Time series<br/>traffic, error rate, latency]
    B --> C[Investigation section: Logs / Table<br/>top errors, pods, deployments]
    C --> D[Explore / Tempo traces<br/>links and detailed analysis]
~~~

On-call engineers typically need to answer three questions in order:

1. **Is there an incident?** — Stats, error rate, source status.
2. **When did it start and where is the impact?** — Time series, Table/Heatmap, variables.
3. **Why did it happen?** — logs, traces, drilldown in Explore.

A sound layout makes answers appear in that order. Choosing Auto or Custom is a **means decision**, not the end goal.

## 3. Identifying Layout Capabilities by Grafana Version

UI and option names change across release stages. Check the **running Grafana version**, edition, enabled features, and dashboard type being edited; never infer capabilities solely from screenshots in an old guide.

| Release Milestone | Layout Experience to Note | Recommendation |
|---|---|---|
| **Classic Grafana** (especially before Dynamic dashboards) | Manually draggable/resizable panel grid, usually stored with `gridPos` in Classic JSON | Use traditional drag-and-drop workflow; do not look for Auto grid if absent from UI |
| **Grafana 12.0** (2025) | Dynamic dashboards and new schema appear in **experimental** stage | Do not assume all Grafana 12 installs have Auto grid; check config/feature flags and production policy |
| **Grafana 12.4** (early 2026) | Dynamic dashboards with Auto grid, Custom, Tabs, Show/hide in **public preview** | Learn capabilities, but check stability/support conditions of your version |
| **Grafana 13.0** (April 2026) | Dynamic dashboards reach **general availability**; Auto grid and Custom are the two main panel layouts | Can design Auto/Custom per dashboard/group when UI supports it |
| **Grafana 13.2** (August 2026) | Auto grid editing UI adds indicators and prompts when users try manual resize | Use the prompt to adjust Auto config or switch to Custom |

**Caution:** version numbers only guide expectations; they do not guarantee the setup of a specific Grafana Cloud/self-managed instance. Patches, feature flags, permissions, imported dashboards, and documentation versions may differ. Some UI docs may describe different **creation defaults**; when practicing, **inspect the Layout actually selected**, rather than assuming “new dashboards are always Auto” or “always Custom”.

Official references for these milestones: [Dynamic dashboards in Grafana 12 (experimental)](https://grafana.com/whats-new/2025-04-10-dynamic-dashboards/), [Public preview 12.4](https://grafana.com/whats-new/2026-01-14-dynamic-dashboards-in-public-preview/), [General availability 13.0](https://grafana.com/whats-new/2026-04-08-dynamic-dashboards-is-now-generally-available/), [Improved Auto layout UI 13.2](https://grafana.com/whats-new/2026-08-05-improved-auto-layout-indication-when-editing-dashboards/).

### 3.1. How to Check Quickly in a Real Environment

1. Check the Grafana version via **About**, administration pages, or info provided by operators; location may vary across versions.
2. Open **a test dashboard**; do not edit an important production dashboard directly.
3. Click **Edit**, open **Dashboard options**, or select the section/row/tab containing panels.
4. Look for **Layout**, **Auto grid**, **Custom**, or the corresponding mode selector.
5. If you only see traditional drag-and-drop panels with no layout selector, note that state and follow the **classic custom grid** section of this lesson.
6. Check permissions: a **Viewer** account can view dashboards without necessarily having Edit access; do not confuse a missing Edit button due to permissions with a missing Auto grid feature.

**Check output:** briefly note `Version / Layout selector present or not / Current layout / Can edit` before starting the lab.

## 4. Auto Grid: Grafana Arranges Panels Automatically

In **Auto grid**, Grafana manages panel positions and sizes to create a uniform grid fitting available space. When screen size or panel count changes, the layout can reflow to satisfy configured constraints.

Consider starting with Auto grid when:

- The dashboard has many panels of **equal priority** and roughly comparable size.
- It must be shared across desktops, laptops, and monitors of varying widths.
- Panels **repeat by variable**, so panel count can change.
- You want to reduce manual alignment effort when adding/removing a panel.
- You want to use **Show/hide rules** and have the layout automatically fill the gap when a panel is hidden, if supported by your version.

### 4.1. Common Auto Grid Parameters

| Option | Meaning | Design Thinking Example |
|---|---|---|
| **Min column width** | Desired minimum width for each panel/column | Stats can use narrower tiles than wide Tables |
| **Max columns** | Upper limit on columns per row | Avoid 8 tiny tiles on a large monitor |
| **Row height** | Row height via preset or custom value | Time series need more height than small Stats |
| **Fill screen** | Option to fill screen height when provided by the version | Suits dedicated monitoring displays |
| **Auto fit** | Some versions/experiments fit height to content, especially Table/Text | Do not assume it is always present or stable |

Do not copy raw **pixel values** directly from a 4K monitor to a laptop. First determine the **width needed to read labels, tooltips, and legends**, then test several real screen widths. A Max columns setting defines a **ceiling**, not necessarily a fixed column count across all window sizes.

**Illustrative example, not mandatory config:** set **Max columns = 3**, min column width wide enough for Time series, row height `Standard`. On a wide monitor it can display three panels per row; when narrowing the screen, Auto grid can reduce column count to keep panels legible.

### 4.2. Illustration of Automatic Layout

~~~text
Wide screen (example)
+-----------------+-----------------+-----------------+
| Service traffic | HTTP 5xx %      | p95 latency     |
+-----------------+-----------------+-----------------+
| Pod health      | Error logs      | Deploy events   |
+-----------------+-----------------+-----------------+

Narrow screen (same panels, illustrative reflow)
+----------------------+----------------------+
| Service traffic      | HTTP 5xx %           |
+----------------------+----------------------+
| p95 latency          | Pod health           |
+----------------------+----------------------+
| Error logs           | Deploy events        |
+----------------------+----------------------+
~~~

Actual column count and distribution depend on **version, Auto grid settings, and container size**. The ASCII diagram illustrates the principle, not a guarantee that Grafana will yield that exact order on every device.

### 4.3. Why Dragging a Panel Corner Does Not Change Its Width

In Auto grid, resizing an individual panel **is not the primary way to set custom dimensions**. If you try dragging a corner, some versions display a prompt:

- **Edit auto layout:** adjust Min column width, Max columns, Row height, or corresponding Auto parameters.
- **Switch to custom layout:** switch to Custom so individual panel sizes/positions can be controlled.

This is expected behavior, **not necessarily a UI bug or permission error**. Before reporting “cannot resize”, check the Layout mode of the container holding the panels.

### 4.4. Limitations of Auto Grid

Auto grid can be a poor fit when:

- A **primary Time series** needs twice the width of adjacent Stats.
- Log/trace detail tables contain long text, many columns, or many rows requiring dedicated width/height.
- A dashboard needs a **large map/canvas** surrounded by small tiles.
- Users require a fixed layout with a very specific visual hierarchy.

In those cases, switch the relevant container to **Custom**, or split the dashboard with Rows/Tabs if your version allows. You do not need to switch the entire dashboard to Custom just because one panel group needs different priorities; inspect the **layout of each container**.

## 5. Custom Layout: Designer-Controlled Custom Grid

In **Custom**, editors can **drag and drop** and **resize** individual panels. This resembles Grafana’s traditional dashboard grid and fits when each panel needs a different width or height.

Choose Custom when:

- An error/latency chart must occupy most of the screen as the primary signal.
- KPI (Stat) panels only need small tiles while Tables and Logs need large areas.
- A “left: metrics, right: context” arrangement aids investigation.
- You need to keep a relatively fixed width for a prominent panel in a row.
- An existing validated operational layout needs its priority positioning preserved.

### 5.1. Illustration of Asymmetric Distribution

~~~text
+------------------------------------------------+-----------------------+
| HTTP 5xx & request rate — Time series (wide)   | 5xx % — Stat          |
|                                                +-----------------------+
|                                                | p95 latency — Stat    |
+---------------------------+--------------------+-----------------------+
| Pods DOWN — Table         | Error logs / Loki                          |
|                           |                                            |
+---------------------------+--------------------------------------------+
~~~

The idea is not exact pixel counts, but **keeping the most critical panel in sight** and giving long labels and investigative details room.

### 5.2. Resizing and Moving in Custom

1. Open the dashboard in **Edit mode**.
2. Select Layout = **Custom** at the dashboard or panel-group container, if that selector exists.
3. To resize, drag the **bottom-right corner** of the panel when supported by the UI.
4. To move, drag the panel by its title/handle to the new spot; wait for the target slot to highlight, then drop.
5. Watch whether other panels shift, overlap, or get pushed downward.
6. Save the dashboard, exit Edit, and check in View mode on both laptops and large displays.

On classic versions, this may just be direct **drag/resize** on the grid without opening a Layout sidebar. With Dynamic dashboards, you may need to select the **right container** before changing layout. Treat command names as directional guidance, not assertions that every version looks identical.

### 5.3. Risks of Custom

- Panels fit large monitors, but **legends/axes become cramped** on laptops.
- Inserting a panel in the middle pushes lower panels down and lengthens the page.
- Uneven panel heights make Tables/Logs look unbalanced next to adjacent charts.
- Operators misread reading order if panel positions do not follow the investigation flow.
- Switching to Auto can lose **custom arrangement intent**; back up/compare before switching.

With Custom, invest time testing **at least two screen sizes** and checking behavior when the dashboard holds more panels than during initial design.

## 6. Comparing Auto Grid and Custom Across Concrete Criteria

| Criterion | **Auto grid** | **Custom layout** |
|---|---|---|
| Who positions panels? | Grafana based on global rules | Editor per individual panel |
| Individual resizing | Not the main workflow; change Auto config or switch modes | Manual corner-drag/resize |
| Panel widths | Typically balanced automatically by the grid | Can assign distinct wide/narrow sizes |
| On screen resize | Automatically reflows per constraints | Relies on grid and UI responsive behavior; needs testing |
| Adding/removing many panels | Minimal realignment effort | May require manual repositioning |
| Equal-weight panels | Usually very suitable | Possible, but more manual work |
| One panel must dominate space | Harder to control individually | Better suited |
| Repeated panels | Adapts easily to variable panel counts | Has version-specific repeat rules |
| Show/hide rules on panels | Supported in matching Dynamic Auto grid modes | Current Dynamic docs **do not support panel show/hide rules in Custom** |
| Portability across versions | Requires Dynamic dashboards/Auto grid | Familiar manual grid style from classic Grafana |
| Main risk | Panels lack height/width for specialized content | Less adaptable when screen size changes |

**There is no “best mode” for every dashboard.** If a dashboard needs 12 identical Stats, Auto grid is usually clean. If a latency chart needs two-thirds of the width and a Table takes the rest, Custom may fit better.

### 6.1. Decision Flow

~~~mermaid
flowchart TD
    A[Designing a new panel group] --> B{Does version have Auto grid?}
    B -->|No| C[Custom / classic grid]
    B -->|Yes| D{Do panels need very<br/>different sizes?}
    D -->|Yes| E[Custom layout]
    D -->|No| F{Using repeat / show-hide<br/>or multiple screens?}
    F -->|Yes| G[Auto grid]
    F -->|No| H[Try Auto and Custom<br/>pick by readability]
    C --> I[Inspect dashboard in View mode]
    E --> I
    G --> I
    H --> I
~~~

This is a **guiding decision tree**, not a rigid technical boundary. If Custom already reads well across target screens, there is no need to switch just because Auto is newer. If Auto hides critical info, adjust settings or regroup panels.

## 7. Classic Grid and JSON Formats: Understanding to Avoid Bad Edits

Traditional **Classic JSON** dashboards in Grafana store panel placement via the `gridPos` object. An **illustrative structural example**:

~~~json
{
  "id": 7,
  "type": "timeseries",
  "title": "Checkout - HTTP 5xx rate",
  "gridPos": {
    "x": 0,
    "y": 0,
    "w": 16,
    "h": 9
  }
}
~~~

In **Classic grid**:

- `x`: horizontal starting position.
- `y`: vertical starting position.
- `w`: width, measured in **column units of the 24-column grid**.
- `h`: height in grid units; Classic docs describe each unit as roughly **30 px**.

For instance, `x=0, w=16` means the panel spans **16 of 24 columns** in the classic grid. It is **not** 16 pixels, 16% width, or “16 columns” of Auto grid. Modern Auto grid has its own **Max columns** setting and adapts per screen; **do not confuse the two coordinate systems**.

### 7.1. Three Dashboard JSON Families to Distinguish

Grafana’s dashboard JSON documentation distinguishes:

| Schema Family | Characteristics | Watch Out For |
|---|---|---|
| **Classic** | Traditional dashboard JSON with `panels` and usually `gridPos` | Suits legacy docs/exports/dashboards |
| **V1 Resource** | Kubernetes-style resource wrapper where `spec` holds Classic model | API/provisioning wraps differently from raw Classic |
| **V2 Resource** | Modern model with `elements`, `layout`, `variables`, `timeSettings`; supports advanced layouts | Do not edit assuming `panels[].gridPos` works like Classic |

Grafana 13 moving Dynamic dashboards onto the new schema gives advanced layouts their own data model. **Do not copy a `gridPos` object verbatim into V2 JSON** expecting Grafana to build an Auto grid. If your team manages dashboards as code via API/Terraform/Git Sync, choose the matching **API version/schema** and test on the target instance.

Further reading: [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/) and [Grafana — Dashboard HTTP API v1/v2](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/).

### 7.2. When Upgrading or Importing Old Dashboards

1. **Back up/export** the current dashboard in an appropriate format before editing or modifying provisioning.
2. Record the Grafana version and schema of the exported file.
3. After opening/importing in the newer version, verify the **Layout** of the dashboard/Rows/Tabs.
4. Compare **panel count, queries, data source UIDs, variables, time range, and data links**, not just visual positions.
5. Test both Auto/Custom and editing workflows in a **lab copy of the dashboard**.
6. If the team uses CI/provisioning, update the official source in version control instead of editing manually in the UI only to be overwritten on the next sync.

Grafana announced Dynamic dashboards GA as of v13.0 and old dashboards run with the new engine/schema via product compatibility mechanisms. Still, **never equate “Grafana can open the dashboard” with “all old JSON forms are completely equivalent to V2 when edited and exported”**; verify your organization’s provisioning workflow and plugins carefully.

## 8. Rows and Tabs: Grouping Structure vs. Panel Grid Mode

**Rows** and **Tabs** organize **content groups**:

- **Row**: splits a dashboard into vertical sections that can be collapsed/expanded in supported versions.
- **Tab**: splits content into tabbed contexts, such as Overview, Metrics, Logs, Traces.

They are not synonymous with Auto/Custom. In Dynamic dashboards, a **group holding panels** can pick **Auto grid or Custom** depending on structure and version. Outer levels use Rows/Tabs, while inner groups select the panel layout mode.

Example dashboard for checkout:

~~~text
Service Health
  Overview [Tab]
    [Auto grid] Traffic Stat | 5xx Stat | p95 Stat | Targets DOWN
  Metrics [Tab]
    [Custom]  Traffic and errors Time series (wide)
              Latency, CPU Time series (narrow)
  Logs [Tab]
    [Auto/Custom] Top errors Table | Logs panel
  Traces [Tab]
    [Custom] Investigation via links/metadata
~~~

This is a **suggested blueprint**, not a pre-built dashboard description. Nesting Rows/Tabs, nesting depth, and selecting Auto/Custom per level depend on **version and grouping model**. Before building, check [Grafana — Dashboard groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/).

### 8.1. When Do Rows/Tabs Help More Than Dragging Panels?

- Dashboards hundreds of grid rows tall: use Tabs to separate investigation goals instead of forcing everything onto one long scrolling page.
- One group needs simple KPIs/overview while another needs detailed logs/traces: each group can use a fitting layout.
- Panels serving the same task should appear near each other so viewers know they relate.
- When environment/service variables change, viewers still know **which tab/row they are in**.

**Do not use Tabs to hide urgent signals completely**: a critical 5xx spike needs a clear indicator on Overview, even if detailed logs/traces live in another tab.

## 9. Show/Hide Rules: Important Link to Auto Grid

In Grafana-supported Dynamic dashboards, **Show/hide rules** let you hide or show a panel, Row, or Tab based on conditions such as:

1. **Query result:** whether a panel returns data.
2. **Template variable:** which value `service` or `environment` currently selects.
3. **Time range less than:** whether the dashboard time range is shorter than a configured threshold.

Current Grafana docs explicitly state that **panel Show/hide rules are supported only when the panel belongs to an Auto grid layout**. When using Custom, do not promise equivalent configuration across versions. Auto grid **automatically closes the gap** when a panel is hidden instead of leaving empty layout space.

### 9.1. Example: Show/Hide by Data Availability

A dashboard has a **Trace search results** panel useful only if Tempo returns matching data. In versions with show/hide:

- Choose an **Auto grid** container.
- Select the panel and open **Show/hide rules** in the sidebar.
- Configure **Show when Query result → Has data** if that option exists.
- Change `service` or time range and verify the panel appears/disappears as intended.

**Key risk:** do not hide **every** panel on No data if the operations team needs to detect **lost telemetry**. “No metrics” can indicate a scrape, permission, retention, or source config failure; hiding the panel leaves the dashboard looking blank without explaining why.

For critical monitoring panels, maintain a clear Stat/alert for **collection health** (e.g., `up`, freshness) and never use show/hide as a substitute for No data handling.

### 9.2. Show/Hide Is Not Authorization

Hiding a Logs panel when `environment=staging` only changes dashboard presentation; if the backend/data source still allows production access, users can reach that data by other paths. Enforce access via **Grafana RBAC, data source permissions, and backend/tenant controls**. Never put sensitive data in a panel and rely on visibility rules to “protect” it.

## 10. Repeat Panels and Variable-Driven Layouts

Grafana can **Repeat** panels/rows/tabs across selected values of a **multi-value variable**, such as `$service` selecting checkout, payments, catalog. Changing selection count from one to five changes the number of rendered panels.

**Auto grid** is often well suited when repeated panels share comparable shapes; automatic arrangement cuts alignment work.

**Custom** lets you arrange repeated panel groups according to version-specific rules. In modern Grafana, horizontal repeating may offer **Max per row** or **Repeat direction** in Custom; do not assume identical options behave identically in Auto grid.

Example:

~~~text
Select service=checkout
  [Checkout traffic]

Select service=checkout,payments,catalog
  [Checkout traffic] [Payments traffic] [Catalog traffic]
~~~

When service counts grow large, the dashboard can fire dozens of queries to Prometheus/Loki, slowing both browser and backend. **Repeat does not make data computation free.** Consider replacing with a service-grouped Time series or Top N Table if the goal is comparing everything at once.

### 10.1. If Repeated Panels Become Misaligned

1. Identify the layout of the Repeat panel container: Auto or Custom.
2. Check variable values and selection counts; avoid overly broad `All`.
3. If Custom, check Repeat direction/Max per row and original panel position (when supported by version).
4. If Auto, check Min column width/Max columns/Row height.
5. Reload the dashboard and test with 1, 3, and 8 selected services.
6. Verify with a Viewer account to ensure panels have permission to query the data source.

## 11. Choosing Layout by Metrics, Logs, and Traces Content

Different visualizations have **different area requirements**. A good dashboard does not force every panel into identical rectangles when their contents differ.

| Content | Reading Characteristics | Initial Layout Recommendation |
|---|---|---|
| **Stat** requests/s, HTTP 5xx, p95 | One large number + name/unit | Auto grid with even, sufficiently wide tiles |
| **Time series** multi-line, legends | Needs legible X-axis and tooltips | Wide Custom or Auto group with adequate min width |
| **Heatmap** latency histogram | Colors, scale, Y-axis, many buckets | Sufficiently wide/tall panel; Custom if focal |
| **Table** top pods/errors | Many columns, long names, pagination | Custom for custom width/height or Auto fit if supported |
| **Logs** from Loki | Long lines, labels, timestamps, trace_id | Avoid low height; needs log-expansion room |
| **Trace waterfall** or link to Tempo | Many spans or investigative details | Use Explore/dedicated page, avoid cramped panel |
| **Text/Runbook** | Threshold notes, SOP links | Small readable area; consider Rows/Tabs |

### 11.1. A Custom Layout for Incident On-Call

~~~text
+-----------------------+-----------------------+----------------------+
| Traffic (Stat)        | HTTP 5xx % (Stat)     | p95 (Stat)           |
+-----------------------+-----------------------+----------------------+
| Prometheus: error rate Time series (very wide panel)                 |
+-----------------------------------+----------------------------------+
| Latency p95 / saturation Time     | Top failing services             |
| series                            | Table                            |
+-----------------------------------+----------------------------------+
| Loki error logs / trace links — wide and tall area                   |
+----------------------------------------------------------------------+
~~~

This is an illustrative design; in Custom you decide exact sizes and positions. If you need Auto grid and equal-priority panels, split into **separate Auto groups** so each group uses tailored settings.

### 11.2. PromQL Examples to Verify Panels Stay Intact Across Layout Switches

**Request rate** (when metric is instrumented):

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**HTTP 5xx rate** (not percentage):

~~~promql
sum(
  rate(http_requests_total{service="checkout",code=~"5.."}[5m])
)
~~~

**p95 latency** from a classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{service="checkout"}[5m]
    )
  )
)
~~~

Switching Auto grid ↔ Custom **does not alter these expressions**. However, panel width/height can affect query options like **Max data points, display interval**, or visual formatting; to compare two layouts fairly, cross-check actual queries, time ranges, step/interval, and units with **Query inspector** rather than just eyeballing curves.

### 11.3. Logs and Trace Drilldown

If Loki ingests logs with label `service_name`:

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

When a metrics spike appears, open Explore with the **same UTC time range** and filter logs. If a log has `trace_id` and Tempo holds the trace, use a data link/correlation or search the Trace ID in Explore. A neat layout does not link metrics–logs–traces by itself; you must configure valid **data source UIDs, trace context, and permissions**.

## 12. Lab A — Experimenting with Auto Grid on a Test Dashboard

### 12.1. Prerequisites

Requires Grafana with **Dynamic dashboards / Auto grid** supported and an account permitted to edit dashboards. You can use:

- Prometheus already scraping real data.
- An approved test data source if the checkout service does not exist yet.
- Existing panels to practice layout; **no need to build or alter data backends**.

Do not run this lab directly on the sole production dashboard. **Duplicate/copy** into a lab folder or export a copy per your version’s UI.

### 12.2. Practice Steps

1. Open the lab dashboard in **Edit**. Record Grafana version and current Layout.
2. In Dashboard options, choose **Auto grid** for the appropriate panel container.
3. Add 6 clearly titled panels: Traffic, 5xx, p95, CPU, Pods DOWN, and Errors/Table. Use real metrics or a test data source; keep original queries unchanged while comparing layouts.
4. Set **Max columns** suitably, e.g., **3** if that option exists in your version.
5. Test **Min column width** with wide/narrow presets; watch panels automatically change column count as you resize the browser window.
6. Test **Row height** Short/Standard/Tall if present; note legibility for Time series and Table.
7. Try dragging a panel’s corner. If you see `Edit auto layout` or `Switch to custom layout`, note what it means; do not report a bug.
8. If Show/hide is available, test a **variable-based rule** on a non-critical panel; check for unexpected empty gaps.
9. Save and open the dashboard in View mode, testing desktop and laptop widths.

### 12.3. Expected Outcomes

- All panels retain complete queries, titles, and data sources.
- Panels automatically adjust position/size as screen width changes without dragging each panel.
- Auto parameters have visible effects, though an individual panel cannot be freely resized as in Custom.
- Hiding a panel (if supported) does not disrupt reading flow for remaining panels inexplicably.
- Numbers/units read accurately; if Tables/legends are cramped, adjust min width/row height or redesign groups.

## 13. Lab B — Comparing Custom with the Same Panel Set

### 13.1. Prepare a Copy for a Fair Comparison

Create a copy of the lab dashboard or a separate Custom group containing the **same panels and queries**. Keep data source, variable selections, time range, and refresh identical while comparing.

### 13.2. Practice Steps

1. Open the copy in Edit and select Layout = **Custom** for the target container.
2. Drag the **error Time series** panel into the widest slot to easily see spikes and legends.
3. Arrange the three **Stats** (traffic, 5xx, p95) into a smaller row.
4. Give **Pods DOWN Table** enough width to show namespace/pod names without unreadable truncation.
5. If Logs are present, make the panel taller to read more log lines with less scrolling.
6. Add a new panel and observe how existing panels shift.
7. Narrow the browser window to laptop width and inspect titles, legends, Y-axes, and tooltips.
8. Save, reload, and open View mode; compare against the Auto grid version over the same time range.

### 13.3. Comparison Based on Observable Criteria

| Test | Auto grid | Custom | Learner’s Conclusion |
|---|---|---|---|
| Reading three Stats from a distance | ? | ? | Which loses fewer legends/labels? |
| Spotting 5xx spike on Time series | ? | ? | Which is wide enough to show the trend? |
| Reading pod names and long logs | ? | ? | Which minimizes text clipping? |
| Adding a 7th panel | ? | ? | How much manual adjustment is needed? |
| Resizing desktop → laptop | ? | ? | Which panels become hard to read? |
| Repeating panels across many services | ? | ? | Which layout is easier to control? |

Fill in observations from **a real instance**, rather than merely marking “Auto good” or “Custom good”. Learners must articulate **trade-offs** by panel type and usage scenario.

## 14. Switching Layout on Existing Dashboards: Before and After Checks

Switching layout is not just flipping a toggle. If a dashboard serves an on-call team, preserve usability and readability:

1. **Back up or duplicate** the dashboard before experimenting with changes.
2. Inventory: panel count, Rows/Tabs, visualization types, data source UIDs, and key variables.
3. Record baseline: screenshots/views at two screen sizes, Table/Logs heights, legend clarity.
4. Switch layout on the **right container**; a dashboard may have multiple grouping tiers.
5. Check **show/hide**, repeat, and variable-dependent panels; never assume they retain exact presentation after switching.
6. Change environment/service and time range; compare metrics/logs before and after.
7. Verify Viewer permissions and links to Explore/Tempo.
8. Save the dashboard with a change description using your organization’s versioning/provisioning workflow.

### 14.1. Why Saved Positions May Change

In Custom/Classic, panels hold manual positions/sizes. In Auto, designers pick **rules** rather than per-tile coordinates. Switching from Custom to Auto may **drop conventions** like a panel spanning two-thirds of a row; switching back requires checking whether generated sizes fit.

**Do not flip back and forth repeatedly on a production dashboard just to test.** Test on a copy, especially when dashboards are managed as code; version/schema can affect how data serializes and exports.

### 14.2. Do Not Confuse Query Errors with Layout Bugs

After switching layouts, a panel may report `No data`. Before concluding “Auto grid lost my metrics”:

- Open **Explore** and run the equivalent query at the same time range/tenant.
- Check data source UID, environment/service variables, and backend permissions.
- Check Query inspector for query errors, timeouts, step, or transformations.
- Confirm the panel only changed **display area** and was not deleted/hidden by show/hide rules.
- Verify the query’s panel is not inside a collapsed/hidden Tab or Row.

A **hidden** panel differs from a **deleted** panel, and both differ from a panel whose **query returns No data**. Distinguish all three states during handover.

## 15. Multi-Device Readability and Performance

### 15.1. Desktop, Laptop, NOC Monitor

| Scenario | Design Priority |
|---|---|
| **Large NOC monitor** | KPIs legible from afar, priority signals on top row, avoid excessive text |
| **13–15 inch laptop** | Prevent clipping of legends/axes/tooltips, reduce columns when needed |
| **Narrow screen/tablet** | Test layout reaction to tight space; avoid 4K-only designs |
| **Sharing screenshots** | Clear titles, time range, units, and environment names; do not rely solely on panel position |
| **Viewing many services via repeat** | Check query count, panel count, and render time with multiple selections |

A 10-column “Pods DOWN” table does not become readable just because Auto grid puts it in a narrow tile. Reduce columns, put the Table in its own Tab/Row, or switch that group to Custom for proper space.

### 15.2. Layout Does Not Make Queries Cheaper

Auto grid can improve **arrangement**, but does not guarantee lower Prometheus/Loki/Tempo CPU/IO. A 40-panel dashboard can fire many queries, especially with auto-refresh or multi-value repeats.

- Limit overview pages to truly necessary panels.
- Set time range and refresh interval to match data characteristics.
- Reduce cardinality via filters/aggregations in backend queries.
- For logs/traces, drill down to Explore instead of making overview dashboards scan full history.
- Compare Query inspector, render times, and query counts before/after layout changes.

**Show/hide** is a presentation decision; never assume a hidden panel always **skips sending queries** or reduces backend cost equivalently. Actual behavior depends on version/execution mechanics; measure and verify when optimizing.

## 16. Permissions, Provisioning, and Dashboard Consistency

### 16.1. Permission to Edit Layout

A Viewer account can read dashboards without permission to Edit or Save. Editor accounts can also be restricted by folder/dashboard permissions or org policies. If the Layout selector is missing, distinguish:

- **No Edit permission.**
- **Viewing a legacy dashboard without Dynamic layout.**
- **Selecting a panel instead of the right Row/Tab/dashboard container.**
- **Grafana version/feature flag/plugin does not provide the option.**

Layout must not be used to restrict access to sensitive data. Hiding a Row/Tab or panel via show/hide **does not enforce** backend authorization.

### 16.2. Dashboard as Code

If dashboards are managed via provisioning/Terraform/Git Sync, UI layout edits may be **overwritten** on sync by the version in Git. Make changes through your organization’s approved pipeline:

1. Identify whether the dashboard uses **Classic/V1 or V2 schema**.
2. Use the exact JSON/API/CRD format supported by your Grafana version and provisioning tool.
3. Test Auto/Custom and export/import in a test environment.
4. Preserve **dashboard UID, panel references, data source UIDs, variables, links**.
5. Commit/review layout changes with a description explaining why readability improved.

Per current Grafana documentation, **V2 Resource** supports advanced layouts, whereas Classic-style dashboards use `panels` and `gridPos`. Do not manipulate `gridPos` directly when the managed source uses V2 schema. See [Grafana — Provisioning dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/).

## 17. Quick Diagnostic Table

| Symptom | Likely Cause | Check / Action |
|---|---|---|
| No **Auto grid** option | Older Grafana, Dynamic not supported, permissions/different edit mode | Check version, feature availability, Edit mode, and Layout container |
| Dragging panel corner does not resize | Panel is in **Auto grid** | Adjust auto layout settings or switch to Custom |
| Auto grid shows fewer columns than expected | Large Min column width or narrow screen | Check min width, max columns, and window size |
| Panels too short, Table unreadable | Small Row height / content too long | Increase row height, use Custom, or separate group |
| Switching to Custom causes overlap/pushing | Manual coordinates/sizes and grid packing | Resize/reorder in Edit, verify in View |
| Custom → Auto loses “large Time series” layout | Auto uses global rules, drops custom sizing intent | Keep that group Custom or redesign groups |
| Panel missing though query exists | Show/hide rule, hidden Tab/Row, or different selection | Check Content outline, rules, variables |
| Panel vanishes when Query returns No data | Show/hide rule by Query result | Evaluate whether No data should stay visible to spot telemetry loss |
| Too many Repeat tiles | Multi/All variable has many selections | Trim options, aggregate in one panel, check performance |
| Only Admin can resize, Viewer cannot | Dashboard edit permissions | Check folder/dashboard permissions and roles |
| Dashboard has `gridPos` but no Auto | Classic schema/legacy grid | Check JSON model and version before changing |
| Layout shifts or tabs disappear after import | Schema/version/import capability mismatch | Compare Classic/V1/V2, back up, and run round-trip tests |
| Queries slower after adding Repeat panels | More queries, not just panel size | Inspect request count, time range, and refresh |
| Tooltips/legends clip on another screen | Narrow panel or too many series | Increase min width/Custom width, reduce series, adjust legend |
| Dashboard shows prod logs with staging metrics | Inconsistent data source/variables/tenant | Check UID, labels, time range in Explore |

## 18. Comprehension Exercises

### Exercise A — Choosing Auto or Custom

A dashboard has 12 equal-sized Stats used on both a 4K NOC screen and laptops. Occasionally two more Stats are added when new services launch.

**Question:** which layout type would you pick first and why?

**Guidance:** **Auto grid** if supported by the version, because panels are peers, count changes, and it must fit multiple screen sizes. Tune Min column width, Max columns, and Row height; still test readability.

### Exercise B — One Large Time Series and Small Stats

A dashboard needs an error chart occupying most of a row, with two small Stats on the right and a fairly wide logs Table below.

**Guidance:** **Custom** usually fits better because panels need distinct dimensions. You can separate an Auto Overview and Custom Details via Rows/Tabs if your version supports it.

### Exercise C — Why Cannot Drag the Corner?

A user enters Edit mode, grabs a panel corner, and cannot resize; Grafana displays a prompt with two choices: “Edit auto layout” and “Switch to custom layout”.

**Answer:** the panel belongs to **Auto grid**. Adjust Auto parameters to affect the grid or switch to Custom to resize individually; do not jump to blaming a JS/browser bug.

### Exercise D — Reading `gridPos` Correctly

A Classic panel has:

~~~json
{
  "gridPos": {
    "x": 12,
    "y": 0,
    "w": 12,
    "h": 8
  }
}
~~~

**Question:** is `w=12` 12 pixels or 12 in the 24-column grid? Can it be copied verbatim into a V2 Auto layout?

**Answer:** it is **12 width units of the 24-column Classic grid**; `h=8` is in Classic grid height units. V2 has its own `layout` model; do not copy `gridPos` as Auto config.

### Exercise E — Hidden No-Data Panel

A dashboard uses Auto grid and a Show/hide rule “Hide if No data”. Right when Prometheus loses scrape, the CPU panel vanishes. The on-call sees fewer panels and assumes there is no issue.

**Prompt:** state the risk and remediation.

**Guidance:** hiding panels can mask **lost telemetry**. Do not unconditionally hide vital signals; include panels/alerts monitoring `up` and freshness, and distinguish Query error/No data from a valid zero value.

### Exercise F — Repeat and Panel Count

A dashboard has panels repeating by variable `service`. A user selects `All` covering 30 services and the dashboard slows down.

**Guidance:** 30 repeated panels can trigger many queries/renders. Limit selections, use a grouped Time series or Top N Table, inspect backend/query cost; switching Custom ↔ Auto does not automatically remove load.

### Exercise G — Version and Backup

A team wants to follow new docs to apply Auto grid to a Grafana 11 dashboard managed with Classic JSON and provisioning.

**Guidance:** **do not assume** Grafana 11 has Auto grid. Verify version, upgrade/migration path, schema, and import behavior; take backups, test in a test environment, and avoid editing Classic files arbitrarily.

### Exercise H — Testing After Switching Layout

A Custom dashboard is switched to Auto. p95 data looks different than before even though the query editor shows the same PromQL.

**Guidance:** check **time range**, variable selection, data source UID, query step/Max data points, panel width/legend, and Query inspector. Layout can alter sampling resolution or display; this alone is insufficient evidence that backend latency changed.

### Completion Checklist

- [ ] Can check Grafana version and verify whether Auto grid/Custom exists in Edit.
- [ ] Distinguish Auto grid’s automatic arrangement from Custom’s per-panel drag/resize.
- [ ] Know how to tune Min column width, Max columns, Row height when Auto supports them.
- [ ] Understand `gridPos` belongs to Classic grid and differs from V2 schema.
- [ ] Know how to choose layouts for Stat, Time series, Table, Logs, and Heatmap.
- [ ] Know Rows/Tabs are **grouping**, not synonyms for Auto/Custom.
- [ ] Understand Show/hide rules, the risk of hiding No data, and never using hidden panels for security.
- [ ] Understand Repeat can multiply panel count and query cost.
- [ ] Tested dashboards at multiple screen sizes and in View mode.
- [ ] Know how to back up and test import/provisioning before altering production layouts.

## 19. Official References

- [Grafana — Create dashboards (Auto grid, Custom, Repeat, Show/hide)](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/).
- [Grafana — Dashboard groupings (Rows and Tabs)](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/).
- [Grafana — Dashboard JSON model (Classic, V1, V2)](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/).
- [Grafana — Dashboard HTTP API v1/v2](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/).
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Dynamic dashboards experimental (2025)](https://grafana.com/whats-new/2025-04-10-dynamic-dashboards/).
- [Grafana — Dynamic dashboards public preview, 12.4 (2026)](https://grafana.com/whats-new/2026-01-14-dynamic-dashboards-in-public-preview/).
- [Grafana — Dynamic dashboards GA, 13.0 (2026)](https://grafana.com/whats-new/2026-04-08-dynamic-dashboards-is-now-generally-available/).
- [Grafana — Improved Auto layout indication, 13.2 (2026)](https://grafana.com/whats-new/2026-08-05-improved-auto-layout-indication-when-editing-dashboards/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Key Takeaway:** **Auto grid** uses **global rules so Grafana arranges panels automatically**, suiting peer-level panel groups, variable counts, or multi-screen viewing. **Custom layout** uses a **grid allowing individual panel sizing/positioning**, suiting dashboards needing a large primary chart, compact Stats, wide Tables/Logs, and clear visual hierarchy. **Grafana version determines which features actually exist**, while accurate data, proper permissions, and readability during incident response ultimately decide whether a dashboard is useful.
