# Displaying Annotations on Charts Without Obscuring Data

## 1. Problem Statement: Putting Events on Time Series While Keeping Metrics Readable

The `checkout` dashboard displays **requests/s**, HTTP 5xx rate, and p95 latency over 24 hours. Operations wants to mark these milestones:

- 09:40 — deployment of version `checkout 2.8.1`;
- 10:05 — HTTP 5xx alert transitioned to Firing;
- 10:12–10:24 — canary rollback;
- 10:27 — alert returned to Normal;
- 11:00–11:30 — scheduled maintenance window.

Placing these **annotations** on Time series shows operational events alongside metrics. However, if a panel receives hundreds of annotations, vertical lines and shaded areas can bury the p95 curve, hide spikes, make tooltips hard to use, and create the impression that every metric change resulted from a deploy.

The real task is not "turning on all annotations to make them stand out," but **keeping two information layers clearly distinct**:

1. **Measurement data:** requests/s, error rate, latency, with readable units, axes, timestamps, and numbers.
2. **Event context:** deploy, incident, alert state change, maintenance, config change, shown only to the extent needed.

This lesson belongs to the **Annotations and Alerts** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module focuses on designing Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **point annotations**, **region annotations**, annotation queries, and alert state history.
2. Use official display options to reduce visual density: **Annotation clustering**, **Multi-row annotations**, **Hide lines and areas**.
3. Scope annotation queries using **Show in**, tags, dashboard variables, time range, and toggles.
4. Choose colors, text, and priority events so series, legends, and tooltips are never obscured.
5. Distinguish **hiding the annotation overlay** from **deleting annotation records** or **disabling alert rules/notifications**.
6. Create manual annotations, annotation queries, and time regions appropriately.
7. Place a separate **Annotations list** panel when events become too dense so primary charts stay clean.
8. Test sparse/dense event states, multiple screen sizes, viewer permissions, and historical time ranges.
9. Use annotations as a starting point to correlate Prometheus → Loki → Tempo, **without inferring causation from timestamp coincidence alone**.
10. Save, verify, and maintain configurations via dashboard JSON/provisioning.

> **Principle:** Annotations must let readers **spot notable timestamps without obstructing numeric reading**. If metric curves, spikes, thresholds, or time scales become hard to see, reduce the annotation layer instead of shrinking the data.

## 2. What Is an Annotation, and What Is It Not?

Per Grafana, annotations mark **points or intervals** with event details and tags; on supported graphs, they typically appear as icons, vertical lines, and shaded areas. On hover, users can read descriptions/tags and reference links.

| Component | What Does It Mean? | Do Not Interpret As |
| --- | --- | --- |
| **Point annotation** | An event at a timestamp, like deploy started | A new metric value |
| **Region annotation** | A start–end event/interval, like a maintenance window | A metric confidence band or threshold |
| **Annotation query** | Source supplying events to display | Metric query generating numeric series |
| **Grafana built-in annotations** | Notes stored in Grafana, potentially including alert state history | An independent alert evaluation engine |
| **Alert state annotation** | Marker of an alert state transition | Proof of root cause or proof notification arrived |
| **Threshold line/region** | Threshold value along the Y-axis | Timestamp annotation along the X-axis |
| **Data link** | Navigation target when clicked | A historical event |

Example on a 5xx panel:

- A **2% threshold line** runs horizontally along Y to answer "how high."
- A **deploy annotation** at 09:40 runs vertically along X to answer "what happened when."
- **Alert history** at 10:05 marks when the rule transitioned; it does not replace the 5xx values plotted on the series.

These layers can coexist, provided they stay visually distinguishable.

## 3. Three Ways to Create/Retrieve Annotations

Grafana provides three primary paths:

1. **Manual creation on a panel** via the built-in annotation query.
2. **Creation via HTTP API** with appropriate point/region objects and tags.
3. **Adding an annotation query** pulling events from a data source: Grafana built-in or a plugin-supported source.

### 3.1. Manual Annotations

Once a dashboard is saved and the **built-in annotation query is enabled**, appropriately authorized users can add annotations directly from a panel.

Per current Grafana docs workflow:

1. Save the dashboard first; if just saved, refresh the page.
2. Click a data point and choose **Add annotation** in the tooltip, or hold **Ctrl/Cmd** and click on the panel.
3. Enter description and tags.
4. Save and hover the marker to verify.

For a **region annotation**, use **Ctrl/Cmd + drag** across the graph to select the interval per UI support, fill text and tags, then Save.

Test only on lab dashboards or authorized environments; never write fake production events onto live dashboards.

### 3.2. Annotation Queries

An annotation query loads events by configured source, scope, and time range at the dashboard level. It does not necessarily create new events. A query fetching deployments from an event store eliminates manual entry for every deploy.

In recent Grafana releases, configuration is typically **Edit → Add new element → Annotation query**. Older UIs place it under **Dashboard settings → Annotations**. Menu names/locations differ by version, but the principles are:

- Name the query and choose marker color.
- Select data source and query.
- Choose whether the query is enabled.
- Choose where toggles appear and which panels show annotations.
- Save and test in a time range containing data.

### 3.3. Annotations via API

The HTTP API is useful when deployment pipelines or incident management systems create events automatically. With the API, handle authentication, permissions, token protection, and duplicate prevention.

Two API families may exist:

- **Legacy Annotations HTTP API** using `POST /api/annotations`, `time`/`timeEnd` in Unix milliseconds, `text`, `tags`, and dashboard/panel metadata.
- **New Annotation resource API** in Grafana 12.4+ using `annotation.grafana.app/v0alpha1`, still in **alpha** with differences in identifiers, updates, and alert annotations.

Never send JSON from one API family verbatim to an endpoint of the other; check your exact version and documentation. This lesson focuses on **visualization**, and does not require calling production APIs.

## 4. Point vs. Region: Choose by Event Nature

Suppose three events occur:

| Event | Time | Preferred Representation | Why |
| --- | --- | --- | --- |
| Deploy started | 09:40 | **Point annotation** | A single milestone |
| Canary rollback | 10:12–10:24 | **Region annotation** | Has a duration needing comparison |
| Planned maintenance | 11:00–11:30 | **Region annotation** if the span matters | Viewers need to distinguish data inside the maintenance window |

Do not convert all point events into wide bands just to "make them easier to see"; wide shaded bands can mislead readers into thinking errors spanned the entire interval or obscure spikes.

Conversely, if maintenance lasts 30 minutes, placing only a vertical line at 11:00 hides when it ended.

### 4.1. Recurring Time Regions

Grafana provides **Time regions** inside annotation queries to highlight recurring intervals by day/hour, timezone, and advanced Cron options in supported versions.

Example: every Monday–Friday from 02:00–02:30 **in a specified timezone** as a maintenance window. Always specify the timezone, especially for multi-region systems.

**Do not use recurring time regions** to record that an actual deploy occurred on a specific date; recurring schedules describe time slots, not executed work.

### 4.2. Region Semantics Must Be Explained

A `maintenance` region does not imply every sample inside it is invalid. An `incident` region does not prove every request inside it failed.

Annotation text should state the **event type and observed scope**, avoiding overly strong claims like "Root cause confirmed" before verifying metrics/logs/traces.

## 5. Visual Hierarchy: Metrics First, Annotations Second

A Time series already carries:

- X-axis time and Y-axis values, units, and labels.
- Metric lines or points.
- Service legend.
- SLO thresholds or zones.
- Hover tooltips.
- Possibly multiple Y-axes or series fill.

When adding annotations, top priority remains answering **metric magnitude and progression**. Annotations provide **context**, never taking over the data's role.

### 5.1. Signs Annotations Are Obscuring Data

- Spikes are hidden behind dense vertical annotation lines.
- Shaded regions obscure the difference between 1% and 5% error rates.
- Annotation tooltips block metric tooltips or adjacent axes.
- Overly long text forces repeated opening/closing to inspect points.
- Legends or labels get squeezed by too many overlay layers.
- Markers are visible on a laptop, while the p95 line underneath disappears.
- Viewers mistake a shaded annotation region for a threshold zone.

### 5.2. Good vs. Bad Choices

**Bad:** Enlarging panels, thickening all markers, always showing full text, and filling backgrounds solid red across dozens of deployments.

**Better:** Keep metric colors stable, use markers/tooltips for discovery, cluster adjacent points, scope queries per panel, hide lines/areas when needed, and pair with an Annotations list table for details.

### 5.3. Avoid CSS/DOM Hacks on the Overlay

Avoid hacking Grafana CSS/DOM or relying on unsupported plugins just to hide markers. These break on upgrades and can accidentally hide critical events. Prefer official **Annotation options** and query filtering.

## 6. Annotation Clustering: Grouping Nearby Point Annotations

Under **Time series → Annotation options**, Grafana documentation describes **Annotation clustering** as merging adjacent point annotations into a single shared annotation region.

### 6.1. Why Clustering Helps

Suppose a deployment pipeline emits seven events within two minutes:

```text
09:40:00 deploy started
09:40:08 image pulled
09:40:23 first replica healthy
09:40:41 canary traffic 10%
09:41:03 canary traffic 50%
09:41:27 rollout completed
09:41:39 deployment verified
```

Across a 24-hour range, seven tightly packed vertical lines merge into a thick smudge obscuring the metric curve. Clustering presents an **event cluster** instead of seven separate lines within a few pixels.

**Test on your actual version:** what counts as adjacent and how details appear on interaction depend on implementation. Do not assert a hard rule like "merges everything under 60 seconds" unless published by your UI.

### 6.2. Clustering Is Not Deduplication

- It changes **how multiple point annotations are drawn**.
- It does not mean the source only recorded one event.
- It does not delete records, alter history, or merge deploy IDs semantically.
- It does not replace duplicate prevention in an annotation API pipeline.

To inspect all seven individual events, use tooltips, Annotations list, or the event source instead of assuming a cluster is a single deploy.

### 6.3. When to Choose Clustering

| Density | Preferred Choice | Reason |
| --- | --- | --- |
| 1–3 milestones over several hours | May not be needed | Individual points remain legible |
| 10–30 closely spaced milestones | **Try clustering** | Reduces overlapping lines |
| Hundreds of per-pod events | Filter query **before** clustering | Even clusters can stay too noisy |
| Need to inspect individual event IDs | Pair with **Annotations list** or detail links | Preserves queryability |
| Different event types overlap | Split queries/tags/colors, pick panels | Avoids merging unrelated semantics |

Never treat clustering as a fix for an overly broad annotation query pulling thousands of events over the network.

## 7. Hide Lines and Areas: Reducing Clutter While Keeping Context

**Hide lines and areas** under Time series Annotation options controls rendering of **annotation indicator lines** and **region annotation shaded areas**.

### 7.1. When to Try Enabling It

- Vertical lines obscure thin series or short spikes.
- Long maintenance regions make the chart background visually heavy.
- Panels already combine thresholds, area fills, and annotations, creating too many color layers.
- On-call only needs subtle markers and opens details on interaction.

When hiding lines/areas, **check whether markers remain recognizable** on your exact Grafana version. Do not assume the UI preserves identical icons/tooltips across every visualization and release.

### 7.2. When Not to Hide Too Much

If a region annotation exists specifically to show the **entire 10:12–10:24 rollback span**, hiding areas can make the span hard to notice. Consider instead:

- Displaying regions on a dedicated investigation panel.
- Limiting annotations to only the relevant panel.
- Reducing other point event types.
- Placing an Annotations list or State timeline beside the chart.

**No single setting fits every panel.** Overview Time series and deep-dive investigation panels should have different display policies.

### 7.3. Difference from Disabling the Entire Annotation Query

| Action | Expected Visual Impact | Deletes Event? | Disables Alert Rule? |
| --- | --- | --- | --- |
| Hide lines and areas | Reduces lines/shaded regions on Time series | No | No |
| Annotation clustering | Groups adjacent points visually | No | No |
| Move toggle to Controls menu | Reduces header control clutter | No | No |
| Disable annotation query display | Stops drawing events from that query while off | No | No |
| Change Show in → Selected panels | Draws only on selected panels | No | No |
| Delete an annotation | Removes event if permitted | **Yes** | Does not disable rule |
| Silence/mute alert notification | Affects notifications per policy | Does not delete history | **Not the same as disabling rule** |

## 8. Multi-Row Annotations: Separating Layers from Different Sources

**Multi-row annotations** on Time series separate **each annotation data frame** into its own marker row. This helps when multiple event sources crowd into a single marker strip.

### 8.1. Example Separating Deploys and Alerts

Suppose two annotation queries exist:

- `deployments`: events from CI/CD.
- `alert-transitions`: events from alert state history.

If both render on one row, markers overlap at 10:05. Multi-row separates them by **annotation frames** on panels supporting multiple sources.

**Remember:** "One row" here does not necessarily mean one line per **tag or event**. Docs specify one row per **annotation data frame**, so verify how your sources return frames.

### 8.2. Vertical Height Trade-Off

- **Pros:** separates event groups and reduces marker overlap across frames.
- **Cons:** adding multiple annotation rows consumes vertical plot height, squishing metrics—especially on laptops.
- **Conclusion:** use when the panel is tall enough and has a few critical annotation frames.

If you have 20 event sources, enabling multi-row will not look clean; **filter sources** first.

## 9. Choosing Meaningful Colors Without Overusing Red

Grafana lets you pick marker colors per **annotation query**. Colors should help users distinguish event categories, **without assuming color itself defines severity** absent a legend/convention.

An illustrative internal convention:

| Type | Suggested Color | Documented Semantics |
| --- | --- | --- |
| Deploy | Blue | Version change milestone |
| Maintenance | Light purple | Scheduled window |
| Alert state | Controlled orange/red | Alert state at timestamp |
| Confirmed incident | Distinct consistent color different from deploy | Recorded incident start/end |
| Low-priority info | Neutral gray | Supporting context |

This is a **design convention**, not mandatory Grafana fixed colors.

### 9.1. Avoid Semantic Color Collisions

If an error-rate series already turns red above threshold, making deploy annotations bright red as well can mislead viewers into thinking the deploy is confirmed broken. Use neutral/distinct colors for deploys and reserve bold accents for meaningful alerts/incidents.

### 9.2. Do Not Rely on Color Alone

Viewers may have color-vision deficiency or view monochrome screenshots/projectors. Pair color with **query names, descriptions, tags**, and legends/notes in panel descriptions or runbooks.

### 9.3. Check Contrast in Both Themes

A pastel color legible in dark mode can vanish in light mode; overly opaque shaded bands can obscure metric lines. Inspect dashboards in both light and dark themes if supported by your team, and at real screen sizes.

## 10. Show In: Not Every Event Belongs on Every Panel

Dashboard annotation queries offer **Show in**:

- **All panels:** render on every annotation-supporting panel.
- **Selected panels:** render only on panels you choose.
- **All panels except:** render on all supported panels excluding chosen ones.

This cuts clutter right at the **target display area** rather than forcing every panel to receive the same marker set.

### 10.1. Three-Panel Dashboard Pattern

| Panel | Question | Needed Annotations |
| --- | --- | --- |
| **RPS** | Did traffic change after deploy? | Deploy, maintenance |
| **HTTP 5xx (%)** | When did errors rise? | Deploy, alert state, incident |
| **p95 latency** | In which phase did latency rise? | Deploy, rollback, incident |

To correlate deployment ↔ error rate, keep deploys on the main panels. However, **alert state** need not clutter RPS if it adds noise without answering the question.

### 10.2. Do Not Expect Show In to Work on Unsupported Visualizations

Current Annotate visualizations docs list supported visualizations as **Time series, State timeline, Candlestick**. Panels like Stat, Gauge, or Table do not render graph-style annotation markers by default.

Picking Selected panels will not magically make non-supporting panels draw markers. Verify Grafana version/plugin support before designing.

### 10.3. Show In Differs from Query Data Filtering

Show in restricts **target rendering panels**. It does not necessarily reduce annotation query execution per panel count; measure query/frame cost separately.

To cut the number of events returned, **filter tags, scope, or source queries** where supported; do not hide markers from one panel and assume backend load dropped.

## 11. Dashboard Annotation Controls: Giving Users Noise Controls

On dashboards with many annotations, on-call should be able to **toggle annotation layers** without editing metric queries.

In current UIs, annotation queries provide:

- `Enabled`: enable/disable the query.
- `Show annotation controls in: Above dashboard` — toggle appears above dashboard.
- `Controls menu` — toggle sits inside the controls menu.
- `Hidden` — **hides the toggle** from the dashboard UI.

### 11.1. Hidden Control Differs from Disabled Query

These have **different** meanings:

- **Hidden** only controls whether the toggle button is visible; never interpret it as "query does not load" or "annotations are not displayed."
- **Enabled/Disabled** controls whether the query is active/displayed by the system.

To let on-call actively cut noise during incidents, placing toggles **Above dashboard** or in **Controls menu** is clearer than Hidden.

### 11.2. Task-Based Toggle Guidelines

- **On-call overview:** enable deploy + incident, allow toggling off lower-priority annotations.
- **Deep investigation:** toggle on alert transitions and canary events as needed.
- **Postmortem report:** use absolute time range, display curated annotations, and link detailed sources.
- **Externally shared dashboard:** audit annotations/tag queries before enabling display to avoid leaking internal event details.

### 11.3. Do Not Confuse Display Toggles with Alert Controls

Turning off an annotation toggle **does not disable alert evaluation, does not mute notifications, does not silence rules, and does not delete alert history**. To manage alerts, use Grafana Alerting with proper features and permissions.

## 12. Tags: Filtering Events Before Drawing

Annotations commonly carry `text` and `tags`; tags are key to organizing event sources.

Convention example:

```text
type:deploy
service:checkout
environment:prod
team:commerce
release:2.8.1
```

This is a **team-defined tag format example**, not automatic Grafana labels. If a creator only tags `deploy` while the dashboard query expects `type:deploy`, the event will not match.

### 12.1. Default AND or OR?

For **built-in Grafana annotation queries** filtering by tags:

- When multiple tags are specified, Grafana defaults to showing only annotations containing **all tags**.
- Enabling **Match any** broadens it to annotations containing **at least one** tag.

Example:

| Tags in Query | Match Any | Meaning |
| --- | --- | --- |
| `deploy` | Off | Only events with `deploy` |
| `deploy, service:checkout` | Off | Events having **both** tags |
| `deploy, incident` | On | Events having **deploy or incident** |

A `deploy + incident` query under AND can return **0 events** if no annotation carries both tags; never interpret that as "there were no deploys that day."

### 12.2. Dashboard Variables in Tag Queries

Grafana supports template variables when filtering tags in built-in queries. For instance, dashboard variable `service=checkout` can select annotations tagged for that service **when tag conventions and interpolation are configured accurately**.

Test these cases:

- `service=checkout`.
- `service=payment`.
- `service=All`.
- Multi-value checkout+payment.
- No matching tag present.

Do not assume `All` always expands into a regex compatible with every source. Test in practice and document scope.

### 12.3. Avoid High-Cardinality Tags

Avoid creating tags like `request_id=<unique>` or `trace_id=<unique>` on **every request** for an overview dashboard, which explodes annotation volume. Those IDs belong in **Loki logs/Tempo traces**, opened via drill-down when needed.

Annotation tags should describe **meaningful operational events**, not replace logging systems.

## 13. Filtering by Time and Service Scope

Annotation queries should respect dashboard time range, service/environment scope, and security policies.

### 13.1. Same Time Range for Comparison

A Time series plotting 09:30–10:40 while an annotation query fetches an entire month can draw out-of-range markers or waste backend load. Ensure annotation queries return events for the **observed window** and right source conditions.

When reviewing an old incident, use an **absolute** time range so it does not shift to "Last 15m" on later visits.

### 13.2. Do Not Apply Every Deploy to Every Service

If a panel shows `payment` while the annotation query returns every deploy in the cluster, viewers may mistake a `checkout` event for a `payment` change.

Filter by:

- `service` or representative tag.
- `environment`, `cluster`, or `namespace` if present.
- Event `type`.
- Time range.

**Important:** annotation tags and metric labels are two separate metadata systems. Both having string `service=checkout` does not prove source semantics are identical; verify conventions and mappings.

### 13.3. Prefer Standardized Event Sources

A CI/CD system emitting deploy-started and deploy-completed events is usually far more reliable than inferring deploys from per-pod `"image pulled"` logs. When only logs exist, consider aggregating to **one event per deploy ID** in the backend before using as annotations rather than plotting all log lines.

## 14. When Annotations Are Too Dense: Prioritized Density-Reduction Order

Do not start by hiding all markers. Follow an ordered noise-reduction strategy:

1. **Clarify the question:** compare RPS with deploys, or p95 with alerts?
2. **Drop low-value events:** exclude irrelevant noise (e.g., every minor pod restart).
3. **Narrow scope:** exact service, environment, cluster, time.
4. **Target panels:** use Show in → Selected panels or All panels except.
5. **Group adjacent points:** enable Annotation clustering on Time series.
6. **Separate sources:** consider Multi-row annotations when a few frames need separation.
7. **Tone down strokes:** try Hide lines and areas when lines/regions obscure metrics.
8. **Provide a detail reader:** Annotations list panel or links/runbooks.
9. **Test screen sizes:** desktop, laptop, and postmortem screenshots.
10. **Verify data visibility:** never sacrifice visibility of spikes, axes, and thresholds.

### 14.1. Internal Warning Heuristics, Not Grafana Limits

Teams may set design review heuristics, such as:

- If a 15-minute span holds more than 10 markers, **consider** clustering or query filtering.
- If a marker/region obscures the p95 peak in screenshots, fix before release.
- If tooltip values cannot be read within two interactions, simplify.

These numbers are **illustrative UX conventions**, not technical Grafana limits.

### 14.2. Density Depends on Zoom Level

The same 20 annotations:

- Over a **24-hour** range, may cram into a few pixels.
- Over a **30-minute** range, may separate cleanly.
- On mobile screens, even 5 markers can overlap.

Therefore testing must cover both **overview and zoom-in**, not just a full-screen screenshot.

## 15. Designing Tooltips and Legends So Metrics Stay Primary

Time series includes **Tooltip mode = Single, All, or Hidden**, plus **Max width / Max height** limits. This is the series data tooltip, distinct from annotation marker popovers; when both interact nearby, test in the real UI.

### 15.1. Tooltip Mode Single vs. All

- **Single:** easy to read the hovered series value, less obstructive when many series exist.
- **All:** helps compare services at the same timestamp, though the tooltip can grow large.
- **Hidden:** use only when another reading view exists; never hide tooltips merely because they touch annotations, or viewers lose numeric verification.

On annotation-heavy Time series, try **Single** and max dimensions before turning tooltips off.

### 15.2. Legends Are Not for Annotation Text

Legends present **series name, Min/Max/Last**. Never stuff dozens of event names into series display names. Annotation text belongs in annotation tooltips or Annotations list, alongside tags and detail links.

### 15.3. When Static Snapshots Lack Hover

Report screenshots cannot display hover tooltips. If key events are readable only on hover, add:

- A concise caption/table of key milestones alongside.
- An **Annotations list** filtered by time range/tags.
- A link to the incident timeline.

Do not add excessive lines/regions just to force all text onto the graph permanently.

## 16. Shaded Regions, Thresholds, and Multi-Layer Charts

A Time series can combine:

- Series **Fill opacity**.
- **Gradient mode**.
- **Threshold lines/regions**.
- **Region annotations**.
- **Multiple Y-axes**.
- **Stacking** or bar styles.

Shading all of them simultaneously makes the graph unreadable.

### 16.1. Use Moderate Fill Opacity

Lower series fill opacity when an annotation region needs to show through; test with real data so subtle changes remain visible. Note this belongs to metric **Graph styles**, not annotation-specific opacity.

### 16.2. Do Not Mix Thresholds and Regions as the Same Concept

A 2% error-rate threshold is a **Y-axis value** condition. A 11:00–11:30 maintenance region is an **X-axis time** condition. If both use dark red, viewers may think the dashboard is alerting over thresholds for the whole maintenance window.

Use distinct styles/colors and clear descriptions in the panel.

### 16.3. Split Overcrowded Charts

When viewers must distinguish deploy, alert, maintenance, p95, RPS, 5xx, and histograms on one panel, the design tries to answer too many questions at once.

A cleaner layout:

| Panel | Primary Metric | Primary Annotations |
| --- | --- | --- |
| Traffic | RPS | Deploy |
| Reliability | HTTP 5xx (%) | Deploy + incident |
| Latency | p95 seconds | Deploy + rollback |
| Timeline details | Annotations list | All events with valid tags |

This gives every panel **one primary question** over a shared time range; annotations no longer compete across mixed Y-axis units.

## 17. Annotations List Panel: Moving Details Off the Graph

Grafana provides an **Annotations list** visualization to list events and filter by tags and current dashboard. It is ideal when you need **event details without drawing dozens of markers**.

### 17.1. Key Options to Know

Per Annotations list docs:

- **Query filter:** All dashboards or This dashboard.
- **Tags:** filter by one or more tags.
- **Limit:** caps displayed results; documented default is 10.
- **Time range:** unrestricted or matching dashboard time range.
- **Show user / Show time / Show tags:** displayed metadata.
- **Link target:** Panel or Dashboard.
- **Time before / Time after:** window opened around an annotation when clicked; documented default is 10m.

### 17.2. Combined Layout

```mermaid
flowchart LR
  A["Time series: p95 latency<br/>only key deploys + alerts"] --> B["Annotations list<br/>full milestones, tags, links"]
  B -->|"Click an event"| C["Panel or dashboard<br/>zoomed around event time"]
  C --> D["Explore metrics/logs/traces<br/>correlate evidence"]
```

On-call reads the graph for trends and reads the list for event IDs, descriptions, tags, and scope. This avoids cramming all details onto vertical lines in one plot.

### 17.3. Limit Is Not a Safe Source Filter

Setting Limit 10 in the list does not mean the annotation data source only holds 10 events or that graphs show only 10 markers. Graph queries and list queries can differ. Control **source and query scope** rather than relying solely on list panel limits.

## 18. Distinguishing Annotations from Alert State History

**Grafana-managed alert rules** have an evaluation lifecycle and states like Normal, Pending, Alerting/Firing, Recovering, or No Data/Error depending on version/config. **Alert state history** consists of transition records managed by the alerting engine.

An annotation marking an alert event at a timestamp does not by itself state:

- Who received notifications from the rule.
- Whether the contact point received and acted on the notification.
- Whether the fault is resolved.
- That the event caused p95 to rise.

### 18.1. Three Distinct Timelines

| Timeline | Example | Source of Truth |
| --- | --- | --- |
| **Metric timeline** | 5xx rose from 1% to 6% at 10:01 | Prometheus/metrics source |
| **Alert state timeline** | Rule Firing at 10:05, Normal at 10:27 | Grafana Alerting state history |
| **Incident timeline** | On-call started rollback at 10:12 | Incident/change management |

If the alert appears several minutes after the metric spike, it may be due to **evaluation interval, pending period, query window**, or ingest/clock differences. Never alter alert timestamps to match a spike intuitively.

### 18.2. Enabling/Disabling Annotation Queries Does Not Change Alert State

Toggling off **Annotations & Alerts (Built-in)** or an annotation toggle only changes display/query behavior per config. It **does not edit alert rules, does not silence notifications, and does not delete history**.

To investigate alerts, open **Alerting → History** or rule details/State history per version, inspecting labels, current/previous state, and timestamps. Grafana OSS/Enterprise may require configuring Loki-backed state history to view history in those screens.

### 18.3. Do Not Mix Unrelated Alert Events

If a dashboard tracks only checkout yet built-in/queries pull every alert in the org, red lines will clutter the graph continuously. Display only alert states that genuinely help explain the metric, or keep the alert layer toggleable for deep dives.

## 19. Prometheus, Loki, and Tempo: Linking Events to Evidence

### 19.1. Prometheus: Numeric Curves for Visual Verification

Hypothetical counter `http_requests_total` has labels `service`, `environment`, `status`.

**RPS by service:**

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

**HTTP 5xx ratio as percentage 0–100:**

```promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

These are **example PromQL queries** that work only if matching metrics/labels exist. If a service lacks 5xx series or denominator is 0, No data/null does not mean 0 errors. Set Unit **Percent (0–100)** when multiplying by 100.

A deploy annotation at 09:40 lets you compare **error curves before/after that time**, though coincidence alone does not prove the deploy caused errors.

### 19.2. Loki: Logs to Inspect Event Nature

Reference log query:

```logql
{service="checkout", environment="prod"}
  |= "timeout"
```

If logs are JSON:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Investigation aims to inspect specific errors, timestamps, deployment version, and trace ID when available. **Do not turn all log lines into annotations** on overview dashboards.

To automate annotations from log events, use a query/plugin supporting proper **time**, **text**, and **tags** mapping, while filtering/aggregating events to meaningful granularity (e.g., one event per deploy ID). LogQL `count_over_time` returns a statistical time series, **not a list of deploy events**.

### 19.3. Tempo: Traces to Verify Causal Mechanisms

A log containing `trace_id` can open a trace in Tempo to inspect waterfalls/spans, service/route/status. An annotation is not a trace, and Tempo does not gain an annotation just because a trace exists.

Sound investigation path:

```mermaid
flowchart TD
  M["Prometheus<br/>p95/5xx at spike time"] --> A["Annotation<br/>nearby deploy/alert"]
  A --> L["Loki<br/>log events matching service/time"]
  L -->|"Real trace_id"| T["Tempo<br/>trace and spans"]
  T --> R["Causal hypothesis<br/>correlate rollback and metrics"]
```

If Tempo lacks traces due to sampling/retention/ingest/permissions, note **not found** rather than claiming no requests occurred.

## 20. Writing Short Yet Evidence-Backed Annotation Descriptions

When hovering a marker, on-call needs to understand **what happened and why it matters** within seconds.

### 20.1. A Consistent Format

Good annotation text includes:

- **Verb/event:** Deploy started, Rollback completed, Incident declared.
- **Target:** service, environment, or deployment ID.
- **When:** timestamp if hover is unclear.
- **Reference:** change/incident ID or link to runbook/ticket.
- **Certainty:** "observed," "suspected," "confirmed" if used by policy.

Example:

```text
Deploy checkout 2.8.1 to prod started.
Change: CHG-1842. Rollout initiated by pipeline.
See deployment record for exact affected instances.
Tags: deploy, service:checkout, env:prod
```

Never place passwords, tokens, customer data, or PII-laden logs in annotation text, especially since tag queries can expose annotations onto shared dashboards.

### 20.2. Avoid Stating Unproven Causation in Descriptions

**Poor:** "Deploy 2.8.1 broke payments."

**Better initially:** "Deploy 2.8.1 started; 5xx rose after this timestamp, logs/traces under review."

**After verification:** "Incident review INC-123 confirmed timeout misconfiguration in version 2.8.1" with report link and exact scope.

### 20.3. Brief in Tooltip, Detailed at Source

Annotation text need not copy the whole incident report. Include a link/runbook where policy permits to keep Graphs clean. An event marker should **point to the source of truth**, not replace incident documentation.

## 21. API Annotations: Preserving Scope and Avoiding Duplicates

Examples below describe the **legacy Annotations API** commonly present in Grafana systems, **not commands to run blindly**. In newer environments, check differences with the Annotation resource API v0alpha1 (12.4+).

### 21.1. Sample Point Annotation Payload

```json
{
  "dashboardUID": "checkout-lab-uid",
  "panelId": 7,
  "time": 1700000000000,
  "text": "Lab deploy marker: checkout 2.8.1 started",
  "tags": ["deploy", "service:checkout", "env:staging"]
}
```

`1700000000000` is a hypothetical Unix **milliseconds** schema example, not corresponding to 09:40 in the opening scenario. For real timestamps, convert an explicit-timezone timestamp to epoch milliseconds verifiably.

### 21.2. Sample Region Annotation Payload

```json
{
  "dashboardUID": "checkout-lab-uid",
  "panelId": 7,
  "time": 1700000000000,
  "timeEnd": 1700000300000,
  "text": "Lab rollback window; verify actual start and finish",
  "tags": ["rollback", "service:checkout", "env:staging"]
}
```

The region spans five minutes in the sample numbers. Do not treat these values as evidence of an actual rollback.

### 21.3. Safety When Writing Annotations Automatically

An annotation pipeline should:

- Use a service account with scoped annotation-write permission, not a broad admin token.
- Restrict dashboard UID/panel scope and tenant.
- Create one event per **event ID** when business logic requires uniqueness.
- Validate timestamps, timezones, and `timeEnd >= time`.
- Protect secrets in CI/CD and audit requests.
- Apply standardized tags, avoiding sensitive info.
- Avoid creating 100 annotations for 100 pods when reporting one "deploy succeeded."

**Note:** Omitting `dashboardUID` per API contract creates an **organization annotation** queryable across dashboards. Useful for global events, but review scope/permissions and data sharing carefully.

### 21.4. Do Not Use Annotation APIs to Modify Alert Rules

The Annotation API stores/reads events; it does not replace APIs for alert rules, notification policies, or silences. For the new API, docs note alert annotations are not yet supported in v0alpha1; use the dedicated API/feature for each purpose.

## 22. Permissions and Tag-Based Information Leakage Risks

Annotation text, tags, and links can carry internal operational info: incident IDs, service names, deploy versions, or outage times.

Per Grafana docs, **tag-based annotation queries** can pull matching annotations **from multiple dashboards across the same organization**. Specifically, if annotations are enabled on an externally shared dashboard, an annotation from an unshared dashboard with matching tags can leak onto the shared dashboard.

### 22.1. Mandatory Checks

- Who can create/edit/delete annotations?
- Can Viewers read annotations from other dashboard scopes?
- Does a tag query use overly broad generic tags like `incident` or `deploy`?
- Does annotation text contain sensitive internal URLs or customer data?
- Does any externally shared dashboard have annotations enabled?
- Which organization/tenant owns the dashboard?
- Do annotation-backing data sources enforce matching ACLs?

### 22.2. Hidden Control Is Not Security

Moving a toggle to `Hidden` or hiding annotation lines on Time series **does not stop annotation data from being queried/transmitted or accessed via other APIs**. For sensitive content, filter/deny access **at the source and permission layers**, not by hiding UI controls.

### 22.3. Separating Write and Read Permissions

On-call engineers may view annotations without having permission to create manual annotations. Never embed high-privilege accounts/tokens in dashboards so "anyone can add one." Enforce scoped Grafana permissions and operational workflows.

## 23. Annotations and Provisioning: Controlling Two Types of Configuration

A provisioned dashboard can contain:

1. **Annotation query definitions** (source, tags, colors, Enabled, Show in, control placement).
2. **Time series panel settings** (Annotation clustering, Multi-row annotations, Hide lines and areas, line width/tooltip/legend).
3. **The events themselves** in Grafana storage or external event systems.

**Do not confuse** manual events stored in Grafana with declarative query definitions in dashboard JSON. Exporting dashboard JSON does not automatically export annotations created via the UI.

### 23.1. Checklist When Deploying Dashboards via Git

1. Store version-controlled dashboard JSON/source.
2. Record data source UID/name in annotation queries.
3. Record tags/variables used for filtering.
4. Record key panel IDs/scopes.
5. Review Show in, Controls menu, and Enabled options.
6. Review Time series annotation options.
7. Verify permissions on event sources.
8. Import/provision to staging.
9. Test both a range with events and a no-data range.
10. Compare with baseline and update source config rather than patching only in UI.
11. After deploy, verify toggles/annotation queries were not reverted.
12. Keep a rollback plan in case a new query floods every panel with markers.

### 23.2. Save As Can Lose Old Built-In Annotations

Grafana docs note: **Save As** can create a new dashboard ID, so manual annotations attached to the source dashboard **do not automatically appear on the copy**. They can be surfaced via tag-filtered annotation queries if events have suitable tags and permissions allow.

This is a major reason to standardize tags and test dashboard copies in lab.

## 24. Lab A — Creating Controlled Point and Region Annotations

**Goal:** record a deploy marker and a rollback window in lab, then verify metrics remain readable.

**Prerequisites:** saved lab dashboard with a working Time series and built-in `Annotations & Alerts` enabled. Appropriate annotation creation permissions.

### Step 1 — Prepare Panel

Suppose a p95 latency metric from a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="staging",
        service="checkout"
      }[5m]
    )
  )
)
```

Metric and labels are hypothetical; substitute a real source verified in Explore. Set unit **seconds** if query returns seconds.

### Step 2 — Choose Absolute Time Range

Pick a staging/lab window containing data, e.g., 30 minutes. Record exact date, time, and timezone. If data is missing, never invent a spike; test markers on an authorized sample panel.

### Step 3 — Create Point Annotation

Ctrl/Cmd+click or click point → Add annotation. Text: `Deploy checkout 2.8.1 started (lab)`; tags `deploy, service:checkout, env:staging`. Save and hover marker.

### Step 4 — Create Region Annotation

Ctrl/Cmd+drag across a 5–10 minute window to simulate rollback; text `Rollback window (lab)`; tags `rollback, service:checkout, env:staging`.

### Step 5 — Verify No Data Obstruction

1. Hover p95 before and after the marker and read numeric values.
2. Check whether spikes or gaps remain visible.
3. Check whether the region excessively covers thresholds/series.
4. Toggle Hide lines and areas and compare both states.
5. Note cases where shaded regions carry essential info so hiding completely is undesirable.

**Acceptance criteria:** both annotation types appear at accurate times, and viewers can still read p95 values near them.

## 25. Lab B — Clustering and Multi-Row Annotations

**Goal:** reduce overlapping vertical lines across dense events.

### Step 1 — Prepare Lab Dataset

Suppose the event source has:

| Time | Type | Content |
| --- | --- | --- |
| 09:40:00 | deploy | Started |
| 09:40:08 | deploy | Image pulled |
| 09:40:23 | deploy | First replica healthy |
| 09:40:41 | deploy | Traffic 10% |
| 09:41:03 | deploy | Traffic 50% |
| 09:41:27 | deploy | Completed |
| 10:05:00 | alert | HTTP 5xx firing |

If no event pipeline exists, create manual annotations **on the lab dashboard** or use appropriate simulated data; never add fake events to production.

### Step 2 — Compare Modes

- Screenshot/record the UI with **clustering off**.
- Enable **Annotation clustering** on Time series.
- Observe how nearby points organize.
- Hover markers/clusters to verify users can still locate individual event details.

### Step 3 — Test Multi-Row

If two or more annotation data frames/queries exist, enable **Multi-row annotations**:

- Do deploy and alert separate into distinct rows?
- Does the metric plot area retain enough vertical space?
- Does it make legends or tooltips harder to read?

### Step 4 — Choose Configuration

| Configuration | Observations to Record |
| --- | --- |
| Unclustered, single row | Line count and obstruction level |
| Clustered, single row | Change in overlap |
| Clustered, multi-row | Better source separation vs. height loss? |
| Hide lines and areas | Clearer metrics vs. lost region semantics? |

**Acceptance criteria:** learners go beyond "looks nicer" to explain **which metrics and events on-call can still read**.

## 26. Lab C — Restricting Annotation Queries with Selected Panels

**Goal:** prevent one annotation source from cluttering every panel.

### Step 1 — Build Three-Panel Dashboard

- RPS Time series.
- HTTP 5xx (%) Time series.
- p95 latency Time series.

Select matching environment/service and lab time range.

### Step 2 — Create Annotation Query

In Edit → Add new element → Annotation query (where supported):

1. Name it `checkout_deploys`.
2. Choose a meaningful color distinct from primary series.
3. Choose suitable data source/tags.
4. Choose **Show in → Selected panels**.
5. Select only **HTTP 5xx** and **p95 latency**.
6. Place toggle **Above dashboard** or in **Controls menu**.
7. Click Test annotation query if present, Save.

### Step 3 — Verify

- On HTTP 5xx/p95, markers show matching events.
- On RPS, no markers appear from that query.
- Toggle off/on to test state.
- Confirm **metrics continue plotting** when annotation query is off.
- Ensure no pre-existing built-in annotation query still draws on RPS, mistaking it for a broken filter.

**Acceptance criteria:** clear policy "this query serves two panels" instead of using a global toggle to kill all event sources.

## 27. Lab D — Tags, Match Any, and Service Variable

**Goal:** cut clutter by selecting the right service and event type.

Suppose Grafana's built-in annotation store holds lab events:

| Event | Tags |
| --- | --- |
| Checkout deployed | `deploy, service:checkout, env:staging` |
| Payment deployed | `deploy, service:payment, env:staging` |
| Checkout incident | `incident, service:checkout, env:staging` |
| Checkout maintenance | `maintenance, service:checkout, env:staging` |

### Step 1 — Narrow Filter

Create a query with tags `deploy` and `service:checkout`, leaving **Match any Off**. Expected: only Checkout deployed (assuming that is the entire test dataset).

### Step 2 — Test Match Any

Switch Match any On. Expected: query broadens and may return Payment deployed or other checkout events depending on tags. Record actual returned events rather than guessing.

### Step 3 — Service Variable

If the dashboard has variable `service`, use it in the tag query per plugin/version syntax. Switch `checkout → payment` and check the event list updates accordingly.

### Step 4 — Test All

With `service=All`, inspect how it interpolates. If the query expands to all tags, decide whether `All` fits an overview dashboard.

### Step 5 — Check Shared Data

Never enable an externally shared dashboard with a generic tag query like `incident` that could pull internal org-wide events unreviewed. Document source and query scope.

**Acceptance criteria:** demonstrate **AND vs. Match any**, and avoid using tags purely for color coding.

## 28. Lab E — Annotations List and Historical Readability

**Goal:** offload event details to a dedicated panel so graphs stay clean.

### Step 1 — Add Annotations List

Select **Annotations list** visualization on the lab dashboard.

### Step 2 — Scope the Event Set

- Query filter: **This dashboard** if only current-dashboard events are needed.
- Tags: `deploy` or `incident`.
- Time range: **This dashboard** when investigating the same window.
- Limit: sensible cap (e.g., 10 or 20 for lab).
- Show time/tags: enable so viewers understand events.
- Link target: Panel or Dashboard.
- Time before/after: e.g., 10 minutes on each side.

### Step 3 — Use the List to Open Details

1. Click an event in the list.
2. Open the panel or dashboard per Link target config.
3. Confirm the time range centers around the event.
4. Compare p95/5xx before and after the milestone.
5. If the event carries an incident ID, follow the authorized source link.

### Step 4 — Evaluate Layout

Compare Time series with minimal markers (deploys only) + full Annotations list vs. Time series with every marker enabled.

**Acceptance criteria:** on-call can read both **metric trends** and **event details** without sacrificing either.

## 29. Lab F — Alert State Does Not Mean Root Cause

**Goal:** separate metric timeline, alert transitions, and incident events.

### Step 1 — Prepare Hypothetical Data

| Time | Target | Value/State |
| --- | --- | --- |
| 10:01 | HTTP 5xx | Rose from 1% to 6% |
| 10:05 | Alert rule | Firing |
| 10:12 | Incident | Rollback started |
| 10:20 | HTTP 5xx | Dropped to 1.5% |
| 10:27 | Alert rule | Normal |

### Step 2 — Configure Two Separate Annotation Types

One query/source for alert transitions, one for incident/rollback. Choose distinct colors/tags and limit target panel to HTTP 5xx.

### Step 3 — Verify

- Alert Firing must **not** be shifted to 10:01 to match the spike.
- Alert Normal at 10:27 does **not** prove earlier metrics across all services were error-free.
- Distinguish alert evaluation/history from notification delivery.
- Inspect Alerting History/State history per permissions and version if real data exists.

### Step 4 — State Conclusions at Appropriate Confidence

From the hypothetical table: "Rollback started after 5xx rose; after rollback 5xx was observed dropping; logs/traces and deployment records must be checked to confirm root cause." Never conclude causation from timeline order alone.

**Acceptance criteria:** learner articulates the three clocks and confidence boundaries of inferences.

## 30. Advanced Lab — Comparing Performance Under Overly Broad Annotation Queries

When an event source emits thousands of events daily, even though clustering tidies the graph, fetching and processing that data still costs resources.

### 30.1. Lab Measurements

Use the exact same absolute time range, data source, variable values, and browser. Compare:

| Scenario | Actual Annotation Events | Render Time | Tooltip/Spike Still Readable? |
| --- | ---: | --- | --- |
| All events | … | … | … |
| Filter deploy+checkout | … | … | … |
| Filter + clustering | … | … | … |
| Filter + Selected panels | … | … | … |
| Filter + Hide lines and areas | … | … | … |

Record measured times; never invent numbers. Caching, backend latency, and network conditions affect results.

### 30.2. Do Not Equate Clustering with Reducing Backend Queries

Clustering is a **rendering** option. If the query still pulls 5,000 events, the backend/network still processes that payload. Source filtering and scoped queries are the reliable way to cut queried event counts.

### 30.3. Risk of Plotting Every Log Line

A service may write 10,000 logs/hour. Making every log an annotation floods the dashboard and can slow the browser. Logs belong in Loki/Explore; annotations should carry only **meaningful operational events** like deploys, rollbacks, or aggregated incident transitions.

## 31. Troubleshooting: Annotations Obscuring Data or Disappearing

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Many vertical lines hide p95 | Query returns too many point events | Filter tags/service, enable clustering |
| Dark shaded region hides thresholds | Region area competes with threshold/fill | Try Hide lines and areas or split panels |
| Dense even with clustering on | Events not close enough or overly broad source | Narrow query first, test another range |
| Multi-row shrinks metric lines | Multiple annotation frames/rows added | Disable multi-row or reduce sources |
| Annotations missing on Table | Visualization does not plot markers like graphs | Use Time series/State timeline or Annotations list |
| Add annotation missing | Dashboard unsaved/built-in disabled/missing permission | Save/refresh, check built-in and role |
| Point annotation missing | Timestamp outside range or query hidden | Check time/timezone, toggle, and Show in |
| Region shifted by hours | Seconds/ms or timezone mismatch | Verify timestamp and timezone |
| Switching service still shows other service deploys | Tag query misfiltered | Test variable interpolation and AND/Match any |
| Match any returns too many | OR widens annotation set | Use specific tags with AND and right scope |
| Selected panels shows no apparent effect | Built-in or another query still active | Toggle queries individually to isolate source |
| Hidden toggle yet annotations still appear | Hidden only hides the control | Check Enabled and query |
| Toggle off yet lines remain | Multiple annotation queries active | Check names/colors of each query |
| Built-in annotations vanish after Save As | Dashboard ID changed | Use tag queries or check source dashboard |
| Alert markers miss spike | Different evaluation/pending/window | Check alert history and metric timing |
| Turning off annotations leaves alert Firing | Toggle does not affect alert evaluation | Use Alerting to inspect state |
| Annotations list shows few events | Limit/time filter/tags | Compare query scope and list Limit |
| One milestone appears twice | Two queries fetch same event or duplicate ingest | Check event IDs, sources, and filtering |
| Tooltip hard to read | Many series or tooltip mode All | Try Single/Max width/height |
| Annotation text too long | Pasted entire incident report | Shorten text, link to document |
| Metrics have no data when enabling annotations | Unrelated metric query error/No data | Check Prometheus Explore and panel inspector |
| Externally shared dashboard leaks other events | Tag query matches org-wide events | Audit sharing/permissions/tags |
| Annotation query config lost after deploy | Provisioning overwrote UI edits | Update source dashboard JSON |
| Imported dashboard changes data source UID | Query points to missing/wrong source | Check UID/data source and permissions |
| Clean on desktop, cluttered on laptop | Same density in smaller area | Cut layers, adjust layout, or use list |

## 32. Pre-Release Checklist for Dashboards with Annotations

1. **Question:** which metric does the annotation help explain?
2. **Grain:** event point or region interval?
3. **Time:** UTC/offset/timezone and epoch milliseconds verified?
4. **Target:** are service, environment, and cluster scoped accurately?
5. **Source:** built-in, API, or annotation query clearly known?
6. **Meaning:** tags and text avoid premature causal claims?
7. **Color:** distinct from main series/thresholds, sufficient contrast?
8. **Density:** tested with multiple clustered events?
9. **Clustering:** tested when point events overlap?
10. **Multi-row:** sufficient panel height and modest frame count?
11. **Hide lines and areas:** improves readability without losing region semantics?
12. **Show in:** annotations appear only on panels that actually need them?
13. **Control:** Above dashboard/Controls menu/Hidden chosen intentionally?
14. **Enabled:** understood that disabling query differs from hiding control?
15. **Tags:** AND/Match any configured properly?
16. **Variables:** `service=checkout`, `payment`, and `All` tested?
17. **Time range:** historical absolute ranges and zoom-in tested?
18. **Metrics:** spikes, gaps, thresholds, Y-axis, legend remain legible?
19. **Tooltip:** metric values near markers remain accurately readable?
20. **Annotations list:** detailed view provided when charts must stay clean?
21. **Alerting:** markers not confused with rule evaluation/notifications?
22. **Logs/traces:** real links/sources available for deeper investigation?
23. **Performance:** returned event count and render cost measured?
24. **Permissions:** viewers never receive sensitive content via tag queries?
25. **Externally shared:** annotation exposure reviewed?
26. **Save As:** aware source-dashboard events may not follow copies?
27. **Provisioning:** dashboard source and query configs version-controlled?
28. **Responsive:** tested on laptops and report screenshots?
29. **No data:** missing metrics never interpreted as "no events happened"?
30. **Runbook:** policy exists on who creates/edits annotations and cleans up mistakes?

## 33. Self-Check Questions

**Question 1.** A deploy occurred at 09:40:05. Use point or region annotation?

*Answer:* Point, if it represents an instantaneous milestone.

**Question 2.** Maintenance from 11:00 to 11:30 should be represented how?

*Answer:* Region if showing the full span matters, while minimizing background obstruction; optionally paired with a list.

**Question 3.** Does enabling Annotation clustering delete original events?

*Answer:* No. It organizes how adjacent point annotations render, not storage deduplication.

**Question 4.** Does Hide lines and areas stop alert rules from evaluating?

*Answer:* No. It is a chart line/area drawing option, not an Alerting control.

**Question 5.** Does setting Show in = Selected panels make the annotation query fetch events only from those panels?

*Answer:* Do not assume so. Show in controls **display** panels; source data filtering must be configured separately.

**Question 6.** Using two tags `deploy` and `service:checkout` with Match any Off means what?

*Answer:* Displays only annotations carrying **both** tags in built-in tag queries.

**Question 7.** Why avoid emitting an annotation for every `timeout` log line?

*Answer:* Log events can be huge, cluttering graphs and raising cost; use Loki/Explore for logs and annotations for curated operational events.

**Question 8.** Alert Firing annotation is at 10:05 while 5xx rose at 10:01. Can you edit the annotation to 10:01 to make them match?

*Answer:* No. The two timestamps have distinct semantics; inspect evaluation window/pending and source data.

**Question 9.** Does setting the toggle to Hidden guarantee annotations won't be queried or exposed?

*Answer:* No. Hidden only hides the UI control; it does not change data permissions.

**Question 10.** A dashboard copied with Save As loses manual annotations. Is that a Time series bug?

*Answer:* Not necessarily. Annotations may bind to the original dashboard ID; use tag queries if sharing is desired and permitted.

**Question 11.** Does Multi-row annotations create one row per annotation text?

*Answer:* Not by default. Docs describe splitting by **annotation data frame**.

**Question 12.** What should you do when a graph needs all events tracked yet annotations obscure p95?

*Answer:* Plot only key events on Time series, apply clustering/hide lines/selected panels appropriately, and move full details to **Annotations list**.

## 34. Official References and Version Caveats

UI/time-series annotation features may change across Grafana releases/editions. In real systems, verify against your exact deployed version:

- [Grafana — Annotate visualizations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/): creating points/regions; annotation queries; Show in; controls; built-in, tags/Match any; recurring time regions; external sharing warning.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): Annotation clustering, Multi-row annotations, Hide lines and areas; tooltips, legends, graph styles, thresholds.
- [Grafana — Dashboard controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/): adding annotation queries and placing controls.
- [Grafana — Annotations list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/annotations/): filtering time range/tags, Limit, metadata, and link target.
- [Grafana — Legacy Annotations HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/annotations/): point/region payloads with `time`/`timeEnd`, `dashboardUID`, `panelId`, `text`, `tags`.
- [Grafana — Annotation resource API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/annotations/): new API family (Grafana 12.4+), v0alpha1, and differences from legacy.
- [Grafana Alerting — View alert state history](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-alert-state-history/): inspecting transition history and distinguishing from notifications.

Links point to `latest`, which may differ from your lab Grafana UI. Measurements, timestamps, service names, tags, and API JSON in this lesson are **training examples**, not data from a live operational system.

## 35. Summary

To **display annotations on charts without obscuring data**, treat them as a **lower-priority context layer beneath metrics**. Point annotations mark instantaneous events; region annotations mark intervals; alert state annotations reflect state transitions rather than causes of metric shifts.

In Grafana Time series, three key mechanisms are **Annotation clustering** to group nearby points, **Multi-row annotations** to separate annotation frames when needed, and **Hide lines and areas** to cut strokes/shading. At the dashboard level, **Show in → Selected panels**, tags, service/environment variables, and annotation controls surface only events relevant to the question. When details grow too dense, use **Annotations list** and investigative links rather than cramming everything onto the plot.

A well-designed observability dashboard lets on-call **clearly read p95/5xx/RPS, spot deploy/incident milestones, and verify via Explore, Loki, and Tempo** without mistaking colors/shaded regions for measured data, falsifying timestamps, or leaking out-of-scope annotations.
