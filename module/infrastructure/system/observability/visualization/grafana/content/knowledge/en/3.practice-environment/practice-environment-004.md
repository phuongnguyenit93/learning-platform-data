# Getting Familiar with View Mode, Edit Mode, and the Panel Editor

## 1. Objectives of the Practice Session

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible data sources. Operators typically start by **viewing a dashboard** to spot symptoms, pivot to **Explore** to investigate, and enter **Edit mode** only when improving visualizations or queries. The **Practice Environment** chapter helps learners master these workflows before building complex dashboards with variables, transformations, signal correlation, permissions, and provisioning.

After this lesson, learners can:

- Distinguish **dashboard view mode**, **dashboard edit mode**, and the **panel editor**, and know when to use Explore.
- Use key controls in view mode: time range picker, data refresh, dashboard variables, and the panel menu.
- Open the panel editor, locate the data source selector, write queries, choose visualizations, and configure display options.
- Create or modify a test panel, and verify the difference between **applying changes to the dashboard being edited** and **saving the dashboard to persist changes**.
- Recognize permission boundaries and cases where dashboards are managed by provisioning.

> **Scope:** button labels and toolbar positions may vary slightly across Grafana versions or organizational setups. Focus on identifying **capabilities** (`Edit`, `Add visualization`, `Queries`, `Save dashboard`, ...) rather than relying solely on fixed screen positions.

## 2. Three Interaction Levels to Distinguish

Grafana provides several related views with distinct purposes. The table below describes common states when working with a dashboard:

| Workspace | Primary Question | Actions Performed | Effect |
| --- | --- | --- | --- |
| **Dashboard – View mode** | What is happening? | Select time range, inspect panels, change variables, inspect details, and open investigation links | Primarily changes how data is **read**; does not modify dashboard structure |
| **Dashboard – Edit mode** | How should the dashboard be arranged? | Add/remove/rearrange panels, rows, edit dashboard metadata, open a panel's editor | Creates **unsaved edits** on the dashboard |
| **Panel editor** | How does this panel fetch and display data? | Select data source, edit queries, transformations, visualization type, units, legend, thresholds, overrides, links | Modifies **one panel** within the dashboard currently being edited |
| **Explore** | Which query tests my hypothesis? | Test PromQL/LogQL/TraceQL, adjust time range, inspect logs/traces and query details | An investigation sandbox; changes here **do not automatically update** dashboard panels |

A typical workflow:

```mermaid
flowchart TD
    A[View dashboard] --> B[Change time range and variables]
    B --> C{Need deeper investigation?}
    C -->|Yes| D[Explore: test queries, inspect logs or traces]
    D --> A
    C -->|Need to modify dashboard| E[Dashboard Edit]
    A -->|Has edit permission| E
    E --> F[Panel editor]
    F --> G[Apply or return to dashboard being edited]
    G --> H{Verified correct?}
    H -->|No| F
    H -->|Yes| I[Save dashboard]
    I --> J[Reopen to verify]
```

**Key point:** *viewing*, *editing on screen*, and *persisting permanently* are separate steps. Closing the panel editor or seeing a new chart on the dashboard does not guarantee the change has been saved.

## 3. Preparing the Practice Environment

Learners need a Grafana session they can log into, at least one queryable data source, and **dashboard edit permissions in a practice space** to complete the panel-creation steps. The environment may include:

| Component | Purpose | Prerequisite to Check |
| --- | --- | --- |
| **Grafana** | Access dashboards, Explore, and panel editor | UI opens and user has appropriate permissions |
| **Prometheus or compatible metrics data source** | Query and graph time series | Data source appears in list and executes queries |
| **Loki** (optional) | Inspect logs in Explore/supported panels | Active log streams and real labels exist |
| **Tempo** (optional) | Investigate traces, link from logs or metrics | Traces exist and Tempo is configured as a data source |

This is a **UI-focused** exercise and does not require Prometheus, Loki, and Tempo all at once. The main exercise uses Prometheus because it provides a verifiable series even before instrumenting an app. If Prometheus is unavailable, use another metrics data source provided by your environment, or **TestData DB** if enabled by an administrator; the UI and query language will vary by data source.

**Before editing:** open a dedicated practice dashboard or make a copy via **Save as** if permitted. Do not practice changes directly on shared operational dashboards. If a dashboard is managed via provisioning/Git, the UI may block saving or overwrite changes on the next sync.

## 4. Getting Familiar with Dashboard View Mode

In Grafana's navigation menu, go to **Dashboards**, locate the assigned dashboard, and open it. View mode lets operators answer operational questions without immediately diving into every panel's query details.

Controls to identify:

| Control | Action | Interpretation Note |
| --- | --- | --- |
| **Dashboard title, folder, breadcrumbs** | Identify the dashboard/space being viewed | Similarly named dashboards may belong to different environments |
| **Time range picker** | Select `Last 15 minutes`, `Last 1 hour`, or an absolute range | Changing the window alters which data points are queried |
| **Refresh** | Re-run queries; enable auto-refresh if appropriate | Very frequent auto-refresh can load data sources heavily |
| **Dashboard variables** | Filter `environment`, `cluster`, `service`, etc., if configured | Not every dashboard has variables; wrong filters can yield empty results |
| **Panel title and legend** | Read the panel's purpose and series | Pay attention to units like `%`, `ms`, `req/s` |
| **Panel menu (`...` or title-adjacent menu)** | Open `Inspect`, `Edit` (if permitted), links, and panel actions | Depending on version/permissions, some items may be hidden |
| **Panel links / data links** | Open related dashboards or investigation context | Target destinations depend on the dashboard author's configuration |

Try selecting `Last 1 hour`, then `Last 6 hours`, then return to the initial range. If a `service` variable exists, switch between two values and observe changes in titles, legends, and empty vs. populated data. Hover over a time series to inspect tooltips, click legend items to highlight series, and drag across a range on the graph (if supported) to zoom into the time axis.

**Four questions when reading any panel:** *what* does it measure, on *which target*, over *what time window*, and in *what unit*? For instance, Prometheus's `up` reflects target scrape success, not automatic proof that an API serves end users normally. Similarly, a flat line at 0 differs from a **No data** panel; understand the query and data source before drawing conclusions.

### 4.1. Inspect Instead of Guessing

When a chart looks unusual, open the panel menu → **Inspect** (or equivalent data/query inspection view) if version and permissions allow. Inspection views expose returned data frames, query details, or request statistics depending on panel type. This verifies whether an issue lies in the underlying data, the query, or only the visualization settings.

**Example:** an "Error rate" panel displays 0, yet Inspect reveals no series. Having no returned data **does not equal** a 0% error rate; check the `service` variable, time range, and data source connection.

## 5. Entering Dashboard Edit Mode

To modify layout or panels, click **Edit** on the dashboard if available; depending on version, you can also open the panel menu → **Edit** to jump directly into that panel's editor. Dashboard edit mode provides actions to add visualizations, move, resize, manage rows, or edit dashboard settings.

Before making changes, check:

1. **Do you have edit permissions?** A `Viewer` role is typically read-only; `Editor`/`Admin` or explicit folder/dashboard permissions allow editing. Role names do not replace checking actual permissions on the specific dashboard.
2. **Which copy are you editing?** For team dashboards, work on a copy inside a practice folder. **Save as** can create a new dashboard when permitted.
3. **Is the dashboard provisioned from code?** Provisioned/Git-backed environments may require editing the source config and syncing; some block UI saves or overwrite UI edits.
4. **Are there unsaved changes?** Grafana may indicate dirty state or prompt on navigation; verify before switching dashboards.

Dashboard **Edit** mode enables layout changes, while the **panel editor** is where queries and visualizations are edited. If `Edit` is missing, verify permissions and dashboard provisioning state first rather than seeking workarounds on locked organizational dashboards.

## 6. Structure of the Panel Editor

From the practice dashboard, click **Edit**, then **Add visualization** (or `Add` → `Visualization` depending on version) to open the editor for a new panel. For an existing panel, use panel menu → **Edit**. A panel editor typically contains:

| Section | Common Settings | Questions to Ask |
| --- | --- | --- |
| **Data source & Queries** | Select Prometheus/Loki/...; query builder or code editor; query options; run query | Which source is queried, and are the metrics/labels and time window right? |
| **Preview** | Live chart preview reflecting current query and options | Does the output match the expected data shape? |
| **Transformations** | Filter, organize fields, join, reduce, rename depending on data | Is post-processing needed for display, and could it distort meaning? |
| **Visualization** | Time series, Stat, Table, Logs, Gauge, Heatmap, etc., per data source/plugins | Does the chart type fit the operational question? |
| **Panel options** | Title, description, panel links | Can a viewer understand the panel without asking the author? |
| **Standard options** | Unit, decimals, min/max, display name, colors | Could units or rounding mislead the reader? |
| **Thresholds, value mappings, overrides** | Threshold colors, status text mappings, per-field overrides | Are thresholds grounded in SLOs/capacity or arbitrary numbers? |
| **Data links** | Links to URLs, dashboards, or context-preserving Explore views | Is there a next investigation step when an anomaly appears? |

Tab placement for `Queries`, `Transformations`, visualization lists, and confirmation buttons may vary across versions. Selecting a **visualization** in Grafana does not automatically make data valid: the query must return an appropriate data shape. For example, time series requires time-indexed values, while tables suit labeled rows and columns.

### 6.1. Differences Between Query, Transformation, and Field Options

Consider a panel displaying request metrics by `job`:

- **Query** (executed at the data source) selects and aggregates data. In Prometheus, `sum by (job) (up)` returns the count of successfully scraped targets per job at query timestamps; it is not application throughput.
- **Transformation** (executed in Grafana on returned results) can filter fields, rename fields, or reorder table columns; it cannot replace semantic PromQL operations like `rate()` or proper histogram aggregation.
- **Field options** control presentation, such as decimal places, `short` units, series names, or colors. They never alter raw data stored in Prometheus.

**Warning:** joining two queries with mismatched labels, timestamps, or sample counts via transformations can produce nulls or misalignments. Inspect raw query output before applying transformations and verify in **Preview/Inspect**.

## 7. Main Exercise: Creating a Test Panel with Prometheus

This exercise uses one practice dashboard and one basic query—enough to experience view mode, edit mode, and the panel editor. It assumes Grafana has a working Prometheus data source and you have permission to save dashboards in a practice folder.

### Step 1: Observe Initial State

Open the practice dashboard in **View** mode, select `Last 1 hour`, and trigger a manual `Refresh`. Inspect at least one existing panel and note its title, unit, time range, and data source if Inspect is available. If starting from an empty dashboard, note its name and folder rather than searching for nonexistent panels.

### Step 2: Create an Editable Workspace

If the existing dashboard is shared with a team, make a copy via **Save as** if permitted; give it a clear name such as **Grafana Lab - Panel Editor**. If you have permission to create new dashboards in a practice folder, go to **Dashboards** → **New dashboard** and work there. If both options are blocked by permissions, skip saving steps and continue practicing with View mode or Explore; results will not be treated as persisted.

### Step 3: Open the Panel Editor

Enter **Edit** mode on the practice dashboard, click **Add visualization** (or equivalent), and choose the **Prometheus** data source. In **Queries**, switch to **Code** mode if the editor opens in Builder mode, and enter:

```promql
up
```

`up` is a gauge valued at `1` when the latest scrape of a target succeeded and `0` when it failed, per target/labels. If Prometheus is working but has no `up` series in range, to verify the **query pipeline and UI** you can temporarily use:

```promql
vector(1)
```

`vector(1)` produces an instant vector containing value `1` at every Prometheus evaluation timestamp. In a **range query**, Grafana renders this as a flat horizontal line at 1; it is synthetic test data and **measures no service's health**. For non-Prometheus data sources, these two expressions may not apply.

Run the query or wait for the preview to update. If no line renders, check the data source, time range, query mode (range/instant), backend connectivity, and error messages. **Never confuse "No data" with a flat line at 0**.

### Step 4: Choose Visualization and Formatting

Select **Time series** and configure:

| Option | Suggested Value | Rationale |
| --- | --- | --- |
| Panel title | `Prometheus target scrape status` | Accurately states what `up` measures |
| Description | `1 = scrape succeeded; 0 = scrape failed; does not replace an application SLI` | Prevents misinterpretation |
| Unit | `none` or `short` | `up` has no physical unit |
| Decimals | `0` | Binary 0/1 status values |
| Legend | Show `job`/`instance` if multiple series return | Clarifies which target is measured |
| Time range | Keep `Last 1 hour` | Matches initial view comparison |

Configure legend fields based on **actual labels**; `vector(1)` has no `job` or `instance` labels to distinguish. Do not add red/green thresholds yet. If you experiment with thresholds, always document what they represent and check whether they reflect 0/1 status or real business rules.

### Step 5: Test a Change and Read the Preview

Temporarily switch the visualization to **Stat** and observe how the same query collapses into one or more summary values; depending on panel and reduction settings, Stat may show the latest value rather than full history. Then switch back to **Time series**. Note that **the query stayed identical**, yet how the viewer interprets the information changed. If multiple `up` series exist, notice they appear as separate stats/lines; do not implicitly sum or merge them without intent.

### Step 6: Apply and Save the Dashboard

Once the Preview looks right, click **Apply** or the equivalent action to confirm/return to dashboard edit mode in your Grafana version. Confirm the new panel appears on the dashboard in its **edited** state. Next, click **Save dashboard** (some versions show `Save` or a save icon), enter a change note if prompted, and confirm.

Clearly distinguish the two milestones:

| Milestone | What Happened | What Is Not Yet Guaranteed |
| --- | --- | --- |
| Panel applied to dashboard in Edit | Panel appears in the current editing draft | Not guaranteed to be permanently saved |
| Dashboard Save succeeded | Dashboard configuration persisted per environment permissions/storage | Does not guarantee real data source metrics or immunity from future provisioning overwrites |

### Step 7: Verify After Saving

Exit Edit mode back to **View**, reload the page via normal browser refresh or reopen it from the Dashboards list. Verify the panel **still exists**, its title/description are intact, and the query returns data for the time range. Open panel menu → **Edit** once more to confirm the query persisted; exit without further edits. If the panel disappeared after reload, check whether Save succeeded, whether you saved to the copy, and whether provisioning manages the dashboard.

## 8. Additional Practice: Modifying an Existing Panel

Once comfortable creating a panel, try editing an existing panel **on the practice dashboard**:

1. From **View**, open panel menu → **Edit**; if only `Inspect` appears or `Edit` is missing, check permissions.
2. Inspect the data source and query **before editing**. For example, a requests-per-second panel may use `rate()` on a counter and cannot be replaced with `sum(http_requests_total)` while preserving meaning.
3. Update just the **panel title** to clearly name the subject and unit, e.g., `Checkout requests/s` if the query actually measures checkout RPS, and describe any environment/route filters.
4. Test display options and check Preview. To convert units from `s` to `ms`, choose a field unit/scale matching the **raw data's unit**; relabeling a display string alone does not rescale values.
5. Apply changes to the dashboard, Save, return to View, and verify. Record the dashboard name, panel title, query, and behavior after reload.

If you only want to test an alternative query to find out why a panel is empty, test it in **Explore** before altering a shared dashboard's query. Explore fits ad-hoc probing, whereas dashboard panels require stable, purposeful queries.

## 9. Looking at Loki and Tempo in the Same Workflow

Operators do not need dashboard panels for every data type. Prometheus metrics typically fit Time series/Stat panels; Loki logs fit **Logs** or summary tables; Tempo traces shine in **Explore/trace view** for span waterfall analysis. Signal correlation lets you continue investigating from an error or latency panel.

For example, **only if** Loki already holds streams labeled `service_name="checkout"`, you can run LogQL in Explore:

```logql
{service_name="checkout"} |= "error"
```

This filters log lines containing the substring `error`, which is **not** an exact definition of "all failed requests." To build a related panel, choose the Loki data source and an appropriate visualization, and check time ranges and real labels. Do not copy queries verbatim if your pipeline uses `service`, `app`, or other labels.

For Tempo, select the data source in **Explore**, search traces using backend-supported filters, and inspect services/spans and durations. A metrics panel may expose **data links/exemplars** jumping to matching traces if correlation and trace ID fields are configured. Seeing a link does not guarantee it works: click it on real data to verify the time range, trace ID, and access permissions.

Two reminders when building multi-datasource panels:

- **Time alignment:** logs/traces have different retention and sampling than metrics; when investigating an incident at 09:00, keep that exact window in Explore. Missing traces may stem from sampling, retention, or missing instrumentation.
- **Label alignment:** `job`, `service`, `service_name`, and `resource.service.name` do not automatically match across every data source. Map them carefully per your environment's telemetry conventions.

## 10. Common UI Pitfalls and How to Handle Them

| Symptom | Common Cause | How to Check and Fix |
| --- | --- | --- |
| `Edit` button missing | Insufficient edit permissions, locked space/dashboard, or UI version difference | Check granted permissions and panel menu; ask admin for an editable practice folder |
| Desired data source missing in editor | Data source unconfigured, unauthorized, or unsupported for query type | Check available data sources and access permissions |
| Panel displays **No data** | No series in time range, wrong variable filter, wrong label/query | Test `up`/`vector(1)` on Prometheus, clear filters, widen time range, check Inspect/Explore |
| Panel displays query error | Invalid PromQL/LogQL or backend unreachable | Read error banner, validate syntax and test query in Explore |
| Numbers differ from expectations | Wrong unit, instant vs. range mismatch, transformation drops fields, wrong aggregation | Compare raw query vs. Preview/Inspect, verify unit and each transformation step |
| Changing chart type leaves values unchanged | Visualization only changes presentation | Pick an appropriate chart; edit the query only if the measurement question changed |
| Panel visible on screen, gone after reload | Applied in editor without Saving; Save failed; wrong copy | Check save confirmation, dashboard UID/title/folder, permissions, and provisioning |
| Dashboard reverts to older configuration | Dashboard is provisioned or synced from external source | Apply edits at the designated source of truth or use a practice copy |
| Frequent refresh slows down dashboard | Too many panels, heavy queries, or overly short refresh interval | Increase refresh interval, narrow time range/series, and check query cost |

### 10.1. Key Diagnostic Distinctions

- **`0` is not `No data`:** `0` is a returned value; `No data` indicates missing series/results.
- **`View` is not `Edit`:** changing time range or dashboard variables views a slice of data; it does not redefine panels.
- **`Apply` is not `Save dashboard`:** panel editor changes must be saved at the dashboard level to survive page reloads.
- **`Inspect` is not `Edit`:** Inspect examines existing data; Edit alters queries and panel definitions.
- **`Explore` is not a saved panel:** testing queries in Explore does not update dashboard panels; verified queries must be moved into the editor manually.

## 11. Permissions, Safe Changes, and Provisioning

Dashboards are shared operational assets. Edit mode allows modifying queries, visualizations, titles, and investigation links, so changes must follow permission boundaries. In systems with granular access control, permissions may come from **organization roles**, folder/dashboard permissions, or RBAC; two users viewing the same dashboard may see different available actions.

If a dashboard is **provisioned from files or Git**, that configuration source may be the "source of truth." Some setups block UI writes; others permit UI edits that are overwritten on the next sync. Therefore, check how a shared dashboard is managed and its change workflow before editing. For this lesson, an editable practice copy or sandbox dashboard is the safest target.

Editing **queries** also carries operational impact: a query scanning millions of series can strain a data source, and heavy transformations on large tables can slow down the browser. Favor scoped queries, narrow time windows, and avoid excessively fast auto-refresh intervals unless necessary. Never use high-cardinality labels like request IDs or user IDs to split metric series.

## 12. Expected Outcomes and Self-Check Exercises

By the end of the session, learners should have a saved practice dashboard (if permitted) and be able to document:

| Criterion | How to Self-Verify |
| --- | --- |
| Distinguish the three modes | Correctly name actions exclusive to View, Dashboard Edit, and the panel editor |
| Read a panel | Explain metric, time range, unit, data source, and active variables |
| Create a Prometheus panel | Query `up` (or test `vector(1)`) renders preview; title and visualization fit |
| Understand save lifecycle | Distinguish Apply/return to Dashboard Edit vs. Save dashboard; panel survives reload |
| Use Explore | Run a test query and explain why that change did not alter the dashboard |
| Handle basic troubleshooting | Distinguish `0`, `No data`, query errors, and insufficient permissions |
| Know technical limits | Recognize when permissions/provisioning block saving and verify real data sources |

**Extension exercise:** on your practice copy, create two panels using the same `up` query: one **Time series** panel showing scrape status over time, and one **Stat** panel summarizing the latest value. Compare the two views: when does an operator need history to catch transient blips, and when is current state sufficient? Then open Explore and run `sum by (job) (up)` to observe how aggregation differs from displaying raw series. Do not label a dashboard "healthy" solely because targets report `up=1`.

**Core takeaway:** View mode serves **observation**, dashboard edit mode serves **layout organization**, the panel editor serves **query and visualization definition**, and Explore serves **investigation**. Operators must always know which mode they are in and when a change has actually been saved.
