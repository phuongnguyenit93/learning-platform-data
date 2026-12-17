# Using Annotations List to Summarize Events for Review

An HTTP 5xx error-rate chart for the `checkout` service rises at 09:12. During the same shift, a new version was deployed at 09:05 and rolled back at 09:18. Looking only at the graph, on-call knows **when the metric changed**, yet lacks a clean index recalling **which operational events happened nearby**. Grafana provides the **Annotations list** visualization: a panel listing accessible annotations that lets viewers filter events by dashboard scope, time, and tags, then jump back into event context for investigation.

Key takeaway: **Annotations list summarizes recorded milestones/events—it is not a table of currently firing alerts, nor does it prove the root cause of an incident**. We use it to organize evidence, link to metrics, logs, and traces, and provide a quick path back to the exact time window to inspect.

This lesson belongs to the **Annotations and Alerts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This lesson focuses on **using Annotations list to aggregate, filter, read, and navigate key events** within that workflow.

After this lesson, you will be able to:

- Explain what an annotation event is and why the **Annotations list** panel differs from annotation markers on Time series, **Alert list**, and a logs table.
- Scope events using **Query filter: This dashboard/All dashboards**, **Time range: This dashboard/None**, **Tags**, and **Limit**.
- Decide when to show **user, time, tags**, pick **Link target: Panel/Dashboard**, and set **Time before/Time after** for investigation.
- Establish tag conventions, event descriptions, timezones, and service identifiers for accurate filtering and avoiding mixed sources.
- Correlate deployment, maintenance, alert state, config change, and incident annotations with Prometheus, Loki, and Tempo without mistaking correlation for causation.
- Diagnose empty lists, missing events, duplicate entries, broken link targets, truncated results, and permission/retention issues.
- Build an Annotations list in a Grafana lab, walk through an evidence-backed incident scenario, and hand off a reproducible configuration.

## 1. Annotations Are Contextual Events, Not Measurements

In Grafana, an **annotation** attaches information to a timestamp or time interval to mark something noteworthy on data. Examples:

- Deploying `checkout v2.4.1` to production.
- Starting a database maintenance window.
- Recording a gateway configuration change.
- Recording an alert state transition inserted into annotation history by an applicable mechanism.
- Marking when on-call verified a hypothesis or triggered a rollback.

On metric dashboards, annotations can render as **vertical markers** or **shaded time regions** on supported visualizations. With **Annotations list**, events are compiled into a **scrollable list** for fast searching and reopening context.

### 1.1. Attributes to Pay Attention To

| Attribute | Example | Why Needed |
| --- | --- | --- |
| **Event time** | `2026-12-01 09:05:00 UTC` | Align with telemetry anomalies |
| **Event end time** (if region) | `09:20:00 UTC` | Know how long the event lasted |
| **Text/description** | `Deploy checkout v2.4.1 completed` | Understand event nature |
| **Tags** | `deploy`, `service:checkout`, `env:prod` | Intentional filtering |
| **Dashboard/panel association** | Checkout service dashboard | Determines query scope and link target |
| **Creator/source** | On-call, automation, alerting system | Assess data provenance |
| **Context link** (when present) | Runbook, deployment ID, incident ID | Open detailed evidence in the right system |

Not every annotation carries all of these fields. A manually created annotation may have only time, text, and tags; annotations from other sources have different structures. **Verify which attributes Annotations list actually receives/displays on your specific Grafana version and annotation source.**

### 1.2. Event Points and Event Regions

| Type | Illustration | How to Read |
| --- | --- | --- |
| **Point annotation** | Deploy at `09:05` | Single milestone when an event occurred |
| **Region/range annotation** | Maintenance from `09:00` to `09:30` | Interval during which an impact or activity occurred |
| **Alert state annotation** (if present) | Firing/normal at recorded timestamp | Historical state transition marker, not live state |

If an event starts before the dashboard range and ends inside it, verify how your version/source handles **region overlap with the query range**. Do not assume every query shares the same "boundary-touching regions still show" rule.

### 1.3. Events and Measurements Answer Two Different Questions

```mermaid
flowchart TD
    D["Deploy v2.4.1 at 09:05"] --> A["Annotation event"]
    M["Prometheus: 5xx rises from 09:12"] --> G["Time series"]
    L["Loki: timeout logs 09:11–09:20"] --> E["Detailed evidence"]
    T["Tempo: traces with slow dependency"] --> E
    A --> Q["Annotations list: review event sequence"]
    G --> Q
    Q --> H["Select milestone and open panel/dashboard"]
    H --> E
    E --> C["Correlate timestamps, labels, data"]
    C --> R["Evidence-based conclusion; do not assume causation yet"]
```

A deployment and an error spike occurring close in time **is only temporal correlation**. Causes could be the deploy, a dependency, traffic, network config, or missing telemetry. Annotations list helps ask the right questions rather than replacing investigation.

## 2. How Annotations List Differs from Similar-Sounding Panels

| Component | What Does It Display? | When to Use |
| --- | --- | --- |
| **Annotations list** | List of annotation events queried by scope, time, and tags | Need an index of operational events to reopen context |
| **Annotation markers on Time series** | Points or regions drawn over metric curves | Want to see where events sit relative to metric trends |
| **Alert list** | Alert/rule instances by current state and visualization alert filters | Need to triage currently active alerts |
| **Alert rule / notification** | Logic evaluating thresholds and routing notifications per policy | Need detection, routing, and incident paging |
| **Table/Logs panel** | Rows from queries such as SQL/Loki | Want raw detailed records or custom event schemas |
| **Incident/change management** | Logging, approval, owner, timeline, and business workflow states | Need an authoritative audit and record system |

### 2.1. Annotations List Does Not Create Alerts

An annotation reading "5xx elevated" is **event data**; it does not define `rate(errors)/rate(total) > threshold`, an evaluation interval, a pending period, a contact point, or a notification policy. For real alerting, configure **Grafana Alerting or a corresponding alerting system**.

Conversely, a firing alert may write a marker into annotation history depending on mechanism/version, yet **that does not mean every org-wide alert automatically appears in Annotations list**. Verify which annotation types are actually stored, dashboard scope, and retention policies.

### 2.2. Alert List Does Not Replace Event History

In modern Grafana Alert list visualizations, the primary purpose is **current alert status**; it is not a complete log of all historical alerts in the dashboard time range. Therefore:

- Use **Alert list** to see which alerts are currently firing/pending/no data per config.
- Use **Annotations list** to review recorded event milestones within an appropriate scope/history.
- Use **alert history/incident systems** when investigating full alert lifecycles with guaranteed completeness and audit trails.

**Never infer from an empty Annotations list that no alerts ever occurred.**

### 2.3. Annotations List Differs from Annotation Queries

Dashboard/source **annotation queries** define which events are fetched to plot markers on supported visualizations. **Annotations list** is a **visualization** rendering a list of annotations retrieved according to its Query filter, Time range, and Tags settings.

An external annotation query source vs. annotations created and stored inside Grafana may have different scopes and retrieval paths. **Do not assume Annotations list automatically aggregates events from every data-source plugin just because a chart shows markers.** Verify the source type, storage, and what actually appears in the panel on your version.

## 3. Event Sources You Can Bring into the Workflow

### 3.1. Manual Annotations on Dashboards

Grafana supports creating annotations on compatible visualizations once a dashboard is saved and the built-in annotation query is enabled. In supported versions, authorized users can:

1. Open a saved dashboard and view a Time series or annotation-capable panel.
2. Trigger the UI gesture to add an annotation.
3. Enter a short description, tags, and timestamp; save.
4. Confirm the marker appears on the panel and the annotation appears in Annotations list when scope/query filters match.

Never test annotation edits on production if permissions/impact are unclear; use lab dashboards for practice.

### 3.2. Annotations Created via API or Automation

CI/CD pipelines or change management tools can write deployment events into Grafana through the **version-supported annotation API**, using proper auth/permissions. Conceptually common fields:

```json
{
  "event_time_utc": "2026-12-01T09:05:00Z",
  "text": "checkout v2.4.1 deployed",
  "tags": [
    "deploy",
    "service:checkout",
    "env:prod",
    "team:orders"
  ],
  "deployment_id": "deploy-1234"
}
```

**This is a conceptual record, not a valid JSON request for a specific Grafana endpoint.** Field names, timestamp formats, dashboard/panel associations, and API paths vary across APIs/versions; do not POST this snippet directly. Consult your Grafana instance's **Annotations HTTP API** docs for the exact schema. Practice safely with manual annotations in lab first.

Automation reduces inconsistent manual notes; its downside is that duplicates, bad timestamps, or wrong service mappings can be generated at scale. Assign a source owner, tag conventions, permissions, and duplicate detection.

### 3.3. Annotations from Telemetry or Alerting Sources

Some data sources provide **annotation queries** backed by events stored in the source. For example, deploy logs or change records can draw markers on time series depending on plugin/version. Never assume an ordinary LogQL/TraceQL query turns into annotations automatically; configure the data source's annotation query mechanism and output format as required.

For alert history, verify how alert state annotations or rule history are recorded; never turn arbitrary metric fluctuations into "alert" annotations unless a rule actually evaluated them.

## 4. Annotations List Options You Must Master

In Grafana versions providing the **Annotations list** visualization, main configuration options include:

| Group | Option | Effect |
| --- | --- | --- |
| **Panel options** | Title, Description | Explains which shift/scope the list serves |
| **Annotation query** | **Query filter** | Pick annotations from current dashboard or all dashboards in org |
| **Annotation query** | **Time range** | Whether to restrict by the dashboard time range |
| **Annotation query** | **Tags** | Retrieve only annotations matching tag criteria |
| **Annotation query** | **Limit** | Caps results returned; current docs state default **10** |
| **Display** | **Show user** | Show/hide creator info |
| **Display** | **Show time** | Show/hide annotation timestamp info |
| **Display** | **Show tags** | Show/hide tags; may allow inline filtering inside the panel |
| **Link behavior** | **Link target** | Open **Panel** or **Dashboard** associated with the event |
| **Link behavior** | **Time before/Time after** | Window opened before/after annotation timestamp; docs cite **10m** default each side |

Menu names/groupings may shift across versions, especially in newer UIs. Verify on your instance before writing internal runbooks. **Do not confuse Annotations list Limit with Alert list Max items**: the two panels serve different datasets.

### 4.1. A Clear Sample Config for On-Call

```text
Panel title    : Events to review — checkout
Query filter   : This dashboard
Time range     : This dashboard
Tags           : service:checkout, env:prod
Limit          : 30
Show user      : On (if allowed by policy)
Show time      : On
Show tags      : On
Link target    : Dashboard
Time before    : 15m
Time after     : 30m
```

This is a **suggested config to test in lab**, not mandatory defaults. If deploy annotations are written to a separate deployment dashboard, **This dashboard** may miss them; then use **All dashboards** within the same org alongside proper tags, permissions, and limits.

## 5. Query Filter: This Dashboard or Org-Wide?

The **Query filter** option answers **"which dashboard scope should we search for annotations?"**. Per Grafana documentation, the two main options are:

| Query Filter | Scope | Good For | Things to Remember |
| --- | --- | --- | --- |
| **This dashboard** | Annotations bound to the dashboard holding the Annotations list panel | Checkout dashboard with its own investigation notes | Does not pull annotations recorded on other dashboards by default |
| **All dashboards** | Annotations across dashboards in the **current Grafana organization** | SRE dashboard aggregating deploys and incidents across services | Does not cross orgs, tenants, or arbitrary external data sources |

### 5.1. When to Choose This Dashboard

Choose when users need a **short list specific to this dashboard**:

- Change milestones recorded by the dashboard's owning team.
- Investigation notes pinned directly alongside service health charts.
- An on-call scratchpad of annotations created on this dashboard.

Strength: tight, clear scope. Weakness: on-call may **miss deployments logged on a separate CI/CD dashboard**, even if they affect the viewed service.

### 5.2. When to Choose All Dashboards

Choose when you need a **cross-dashboard operational event index** within the same org, e.g.:

```text
Dashboard A — Checkout metrics:
  09:12  Investigating elevated 5xx

Dashboard B — Release operations:
  09:05  Deploy checkout v2.4.1
  09:18  Rollback checkout v2.4.1

Dashboard C — Platform maintenance:
  09:00–09:30  Database maintenance
```

If Dashboard A's Annotations list uses **All dashboards** with matching tags and accessible records, on-call **can see** events from B/C and correlate timestamps.

However, "All dashboards" **does not query all company data**:

- It is scoped to the current **Grafana organization**.
- Results remain subject to **permissions, tags, time range, limit, retention, and stored annotation types**.
- If CI/CD does not write annotations into the source queried by the list, no records will appear.
- Arbitrary Loki/Tempo/Prometheus events do not automatically become annotations.

**Control experiment:** create one annotation on Dashboard A and one on Dashboard B in a **lab org**, then toggle Query filter between This dashboard and All dashboards. Record **counts and origins of each item**, rather than guessing just because the list looks longer.

### 5.3. Broad Scope Requires Proper Filtering

An All dashboards panel without tags or time limits can pull many events unrelated to the shift. Never solve that merely by shrinking Limit, because a small Limit drops events arbitrarily before you know **which ones matter most**. Instead:

1. Clarify the goal: prod checkout, all orders-team incidents, or all recent deploys?
2. Pick the matching Query filter.
3. Set Time range and tags to match the goal.
4. Set Limit large enough for practical review.
5. Verify layout space, permissions, and links.
6. For full monthly audit reports, use a dedicated historical query/export system rather than treating Annotations list as a complete export.

## 6. Time Range: Events Around an Incident or Unbounded by Dashboard?

The **Time range** option in Annotations list typically offers:

- **This dashboard**: restricts the list to the dashboard's current time range.
- **None**: does not apply the dashboard time range as a query bound for the list.

### 6.1. This Dashboard for Investigating a Known Window

Suppose on-call selects:

```text
Dashboard From: 2026-12-01T09:00:00Z
Dashboard To:   2026-12-01T09:40:00Z
Time zone: UTC
```

If there was a deploy at 09:05, rollback at 09:18, and config change at 10:20, choosing This dashboard shows annotations **matching that query range**; the 10:20 event falls outside and may not show.

This helps answer: **"During the 5xx rise from 09:12 to 09:18, what changes were recorded nearby?"**

### 6.2. None Does Not Mean Full Multi-Year History Loads

With Time range = None, the list is not bounded by the dashboard time picker under that option. Still, results **remain constrained by**:

- Result **Limit**.
- Tags and Query filter.
- Access permissions and organization.
- Retention/cleanup policies or whether history was recorded at all.
- Backend retrieval, pagination, and version behavior.

Never claim that setting None + Limit 100 guarantees you found **all annotations across all years**.

### 6.3. Relative vs. Absolute Time

| Time Picker | When to Use | Risk When Sharing |
| --- | --- | --- |
| **Last 1 hour** | Live shift; spotting recent changes | Opening the next day shows a different window |
| **Last 24 hours** | Reviewing recent changes | Hard to reproduce exact past incident view |
| **Absolute From–To** | Incident review, postmortem, handoff | Must record exact timezone and bounds |

For an incident with clear bounds, use absolute From–To or Grafana links targeting the exact window. If annotations were logged in local time while the dashboard displays UTC, **never arbitrarily shift timestamps**; verify original event time, display timezone, and source clock.

### 6.4. Region Annotations Crossing Window Edges

A maintenance window spans **08:50–09:20**, while the dashboard views **09:00–09:10**:

- **Operationally**, maintenance overlaps the observed window.
- **For query/list display**, verify whether your backend/version filters region annotations by **start time**, **overlap**, or another rule.

If the event is missing, do not immediately conclude "no maintenance occurred." Widen From–To around the full region and check the raw record.

## 7. Tags: Shared Filters Across Teams

Tags keep the list from becoming an unstructured text dump. With a stable convention, on-call can filter by **event type, service, environment, and owning team**.

### 7.1. A Practical Taxonomy

| Classification Dimension | Example Tags | Use |
| --- | --- | --- |
| Event type | `deploy`, `rollback`, `maintenance`, `incident` | Filter change sequence |
| Service | `service:checkout`, `service:inventory` | Scope by service |
| Environment | `env:prod`, `env:staging` | Avoid mixing lab and production |
| Owning team | `team:orders`, `team:platform` | Trace responsible owners |
| Region | `region:ap-southeast-1` | Distinguish regional rollouts |
| Component | `component:gateway`, `component:database` | Investigate dependencies |
| Reference | `release:v2.4.1` | Tie to version history |

An annotation:

```text
Time: 2026-12-01T09:05:00Z
Text: Deployed checkout v2.4.1 to production
Tags:
  deploy
  service:checkout
  env:prod
  team:orders
  release:v2.4.1
```

On-call picks **`service:checkout`** and **`env:prod`** to narrow scope. However, **how multiple tags combine** (AND/OR, escaping, behavior when clicking a tag in view mode) must be verified on your exact Grafana version; do not generalize from a single-tag test.

### 7.2. Tags Are Not Dashboard Variables

Suppose a dashboard has variable `service` set to `checkout`. This **does not guarantee** Annotations list automatically filters by tag `service:checkout` just because names match. These are two separate mechanisms:

- **Dashboard variables** drive queries/display of components referencing them.
- **Annotation tag filters** select annotations in the list per panel config.

Where Grafana supports variable interpolation inside the Annotations list Tags field, you may use the variable value, provided **you test exact syntax and output**. If your version lacks support, use static filters, separate dashboards, or supported query mechanisms rather than assuming automatic binding.

### 7.3. Standard Tags Require Naming Discipline

Do not mix `production`, `prod`, `env:prod`, and `environment:production` for the same concept expecting one filter to catch all. Pick one convention:

- Use stable key prefixes `service:`, `env:`, `team:`, `region:`.
- Specify case sensitivity.
- Keep free-form text out of tags; put details in description.
- If IDs differ across Loki/Prometheus/Tempo, maintain a canonical mapping rather than treating display names as identical services.
- Use traceable release/deployment IDs; never put tokens, customer addresses, or secrets into tags.

### 7.4. Interactive Tag Filtering in View Mode

Grafana docs describe leaving Tags empty in the editor and **clicking tags shown in panel results** to filter interactively while viewing. This lets on-call pivot quickly from all recent events to just `deploy` or `service:checkout`.

However, view-mode interactive filtering does not modify the saved query filter for other viewers. If a list must **default to prod checkout events only**, save that filter explicitly in panel configuration and verify after reload.

### 7.5. Tags Do Not Grant Permissions

Attaching `env:prod` to an event **does not** grant production access to viewers, nor block unauthorized users if backend/org permissions are too broad. Configure access control in Grafana and underlying systems rather than relying on hiding tags or dropdowns.

## 8. Limit: Visible Items Differ from Existing Events

Per Annotations list docs, the **default Limit is 10**. That default easily causes an operational mistake: seeing 10 annotations and assuming only 10 events occurred.

For example, between 09:00–10:00 the system logged 26 checkout annotations. With Limit = 10, the panel returns at most a subset of 10. **Never conclude the other 16 events did not exist.** Inspect query ordering/conditions, raise Limit, and cross-check the source to assess completeness.

### 8.1. Choosing Limit by Need

| Situation | Recommended Approach |
| --- | --- |
| Shift dashboard needing 5–10 notable milestones | Moderate Limit, tightly filtered by tags and time |
| Multi-hour incident review | Raise Limit enough to cover all events for that service |
| Many org dashboards emitting annotations | Apply tags/time filter first, then set Limit |
| Need **complete** history export for audit | Never rely on Annotations list row count as complete proof; use verified sources/APIs/reports |

### 8.2. Does Limit Always Return the "Most Important" Events?

No. **Limit caps result count**, which does not mean ranking by severity, customer impact, or relevance. Even if the backend sorts chronologically, a recently created annotation **is not automatically more important** than the deployment that triggered an incident.

To keep an "events to review" list genuinely helpful:

1. Restrict source and window first.
2. Standardize classification tags.
3. Set Limit high enough not to drop critical shift milestones.
4. When prioritization by impact is required, rely on runbooks/incident management or classified event tables rather than expecting Limit to rank importance.

### 8.3. Never Use Limit to Hide Broken or Duplicate Data

An automation bug emitting 200 duplicates of one deploy causes Limit 10 to show only duplicates. The fix is to **resolve the duplication source**, fix the pipeline or annotation policy, and re-verify—not lowering Limit to 1 so the dashboard looks clean.

## 9. Display: Show User, Show Time, Show Tags

Display options in Annotations list balance **investigative context** against **information density**.

| Option | Enable When | Things to Check |
| --- | --- | --- |
| **Show user** | Need to see who logged the milestone or Grafana-displayed source | Can expose user identities; respect privacy/internal policies |
| **Show time** | Need exact ordering of deploy/alert/rollback | Verify timezone and meaning of displayed timestamp |
| **Show tags** | Need quick event-type/service/env recognition and click filtering | Overly long or messy tags hurt readability |

### 9.1. Event Time and Creation Time Can Differ

Suppose an engineer **writes an annotation at 09:40 describing a deploy that occurred at 09:05**. Three timestamps can exist:

- **Event time:** 09:05.
- **Record creation time:** 09:40.
- **Viewer observation time:** 10:00.

Across versions/APIs, check which timestamp "Show time" actually displays. Never treat a displayed timestamp as the **event occurrence time** for backdated annotations without verifying the source field.

### 9.2. Show User Is Metadata, Not Truth Verification

An annotation created by an authorized user is not guaranteed accurate. An automated annotation is not guaranteed deploy success—it might mark only when the job **started**. Text should distinguish:

- `Deployment started` — job began.
- `Deployment completed` — pipeline reported finish.
- `Deployment validated` — health checks confirmed.
- `Rollback started/completed` — two distinct milestones.

When Annotations list shows many entries, **clear descriptions and provenance** matter more than seeing a creator's username.

## 10. Link Behavior: Jumping from an Event Row Back to Data

Annotations list is more than a note table; each entry can jump on-call back to the **panel** or **dashboard** associated with the annotation, framed around the event's time window.

### 10.1. Link Target: Panel or Dashboard?

Per Grafana docs, **Link target** in Annotations list offers:

| Link Target | Expected Result | When to Use |
| --- | --- | --- |
| **Panel** | Opens panel view associated with the annotation | Need focus on one metric, e.g., 5xx ratio |
| **Dashboard** | Opens event in **full dashboard** context | Need simultaneous view of RPS, errors, latency, saturation |

**Panel** is documented as the default. However, if an annotation lacks a specific panel link (e.g., an API entry without `panelId`), navigation behavior may vary; test with your actual annotation types in the target environment. Never claim every record jumps to an individual panel if the source lacks association metadata.

### 10.2. Time Before and Time After

Two options set the window **before/after the annotation** when an item is clicked:

```text
Annotation event:     09:05 UTC
Time before:          15m
Time after:           30m

Target time range:    08:50 UTC → 09:35 UTC
```

For point annotations, this provides a "before–during–after" deployment view. Grafana docs list **default Time before 10m, Time after 10m**, accepting duration strings such as `10m` or `1h`.

| Need | Time Before | Time After | Rationale |
| --- | --- | --- | --- |
| Inspect deploy milestone | `15m` | `30m` | Baseline before and reaction after deploy |
| Inspect quick config change | `5m` | `10m` | Focused around nearby impact |
| Trace pre-alert symptoms | `30m` | `15m` | Captures pre-symptom buildup |
| Long incident | `1h` | `1h` | Broad trend view, watch query load |

These numbers are **design suggestions**, not mandatory values. If an alert began at 09:12 while the annotation was logged at 09:30, opening a window centered on **09:30** may miss symptom onset; know what timestamp the annotation represents.

### 10.3. Do Not Confuse Time Range Filter with Time Before/After

These two option groups have distinct roles:

- **Time range = This dashboard/None** controls **which annotations qualify to appear in the list**.
- **Time before/Time after** controls **the time window opened around a clicked event**.

For example, a dashboard views 09:00–09:20, the panel filters Annotations list to dashboard range, and includes a 09:05 annotation. Clicking it with before = 15m, after = 30m opens 08:50–09:35. Widening that window is **navigation behavior**; it does not mean annotations at 08:50 or 09:35 appeared in the list before clicking.

### 10.4. Region Annotation Case

If an annotation represents a **09:00–09:30 interval**, do not assume every version's link behavior picks start, end, or full span identically. In practice:

1. Click the region annotation in Annotations list.
2. Observe actual From–To on the destination page.
3. Verify the entire maintenance window fits inside the view.
4. If clipped, adjust before/after or use the dashboard time picker to cover the full region.

For incident reviews, the **actual URL time range after clicking** is the proof you are viewing the right span.

### 10.5. Navigation Links Do Not Fix Broken Data Sources

Annotations list opening the right panel/dashboard does not guarantee target data remains available:

- Dashboard UID or panel ID may have changed after provisioning.
- Metrics may have expired past retention.
- Data source UID/tenant may have shifted.
- The recipient may lack read access to the dashboard or source.
- Dashboard variable `service` may not match the annotation's service.

Always verify **title, source, service, environment, time picker, and query results** after landing, rather than stopping once a URL opens.

## 11. Building an Annotations List on a Grafana Dashboard

Button names and editor layouts change across Grafana versions; the sequence below outlines **the decisions and checks to complete**.

### 11.1. Step 1 — Define Who the List Serves

Answer clearly:

- Is the audience single-service on-call, platform engineering, or incident response?
- Do they need **deploys/rollbacks near error metrics**, shared maintenance, or all investigation notes?
- Are events recorded on the **current dashboard**, other dashboards, or an external source?
- Should it stay within the **dashboard time range** or browse wider history?

Goal example: **"List production checkout changes near 5xx spikes, allowing opening the dashboard 15 minutes before and 30 minutes after each milestone."**

### 11.2. Step 2 — Ensure Real Lab Annotations Exist

Before configuring the panel:

1. Save a lab dashboard containing a Time series.
2. Verify the built-in annotation query is enabled if using manual annotations.
3. Create a lab annotation with timestamp, description, and tags `deploy`, `service:checkout`, `env:lab`.
4. Create another `rollback` or `maintenance` annotation at a different time to test filtering.
5. To test All dashboards, create an annotation on a **second** accessible lab dashboard in the same org.

Never fabricate annotations for real production incidents; label learning events **lab/simulated**.

### 11.3. Step 3 — Create the Annotations List Panel

1. Open the lab dashboard in edit mode.
2. Add a panel/visualization and pick **Annotations list** from version-supported types.
3. Set a clear **Title** such as "Deployments & Maintenance Events — lab."
4. In Description, state **source, scope, and limits**: "Annotations from this dashboard in current time range; not a list of firing alerts."
5. Set Query filter appropriately, starting with **This dashboard**.
6. Set **Time range = This dashboard** and align the time picker to cover your lab events.
7. Leave Tags blank initially to test the source, then filter by `service:checkout`.
8. Set Limit high enough to see the whole sample set, e.g., **20**.
9. Enable Show time and Show tags; enable Show user if permitted by policy.
10. Pick Link target **Dashboard** when multiple panels need simultaneous inspection.
11. Set Time before = `15m`, Time after = `30m`.
12. Save, reload, and verify the list retains exact item counts.

If **Annotations list is absent** from visualizations, check Grafana version/plugin availability, permissions, and dashboard type. Never swap in Alert list and mark the lab passed: those two visualizations have different purposes.

### 11.4. Step 4 — Controlled Verification

With three lab annotations:

| Event Time UTC | Event | Tags |
| --- | --- | --- |
| 09:05 | Deploy checkout | `deploy`, `service:checkout`, `env:lab` |
| 09:18 | Rollback checkout | `rollback`, `service:checkout`, `env:lab` |
| 09:25 | Deploy inventory | `deploy`, `service:inventory`, `env:lab` |

Test:

1. **No tag filter**, time range covering 09:00–09:30: should see annotations matching Query filter/limit.
2. Filter `service:checkout`: inventory item **drops out of expected set**.
3. Narrow time range to end before 09:18: rollback annotation drops when filtering by event time.
4. Switch Time range = None: verify whether rollback reappears under remaining filters.
5. Switch Query filter = All dashboards: verify adding events from the second lab dashboard.
6. Set Limit = 1: verify panel caps results, then restore to 20.
7. Click deploy checkout: verify Panel/Dashboard target and actual From–To.

Record **row counts and observed Event IDs/timestamps** if available, rather than merely noting "data shown."

### 11.5. Step 5 — Place the Panel Beside Related Charts

A clean dashboard layout:

```text
Dashboard: Checkout incident review
Time picker: 09:00 – 09:40 UTC

┌──────────────────────┬──────────────────────┐
│ Requests/s           │ HTTP 5xx ratio       │
├──────────────────────┼──────────────────────┤
│ p95 latency          │ Error logs summary   │
├──────────────────────┴──────────────────────┤
│ Annotations list: deploy / rollback / ops   │
└─────────────────────────────────────────────┘
```

Annotations list acts as an **event index**. Chart lines show **magnitude and shift timing**, while logs/traces provide **per-request or dependency evidence**. Never use Annotations list as the sole panel on an incident dashboard.

## 12. Operational Scenario: Deploy → Errors → Rollback

Assume production has reliable telemetry; timestamps and figures below are **illustrative data**, not from a live system.

### 12.1. Recorded Timeline

| UTC Time | Type | Annotation / Observation Content | Source |
| --- | --- | --- | --- |
| 09:05 | Deploy | `checkout v2.4.1 deployed` | Release system |
| 09:12 | Metrics | 5xx ratio starts rising from 0.3% to 7% | Prometheus |
| 09:13 | Alert | 5xx alert may enter firing per rule | Grafana/alert system |
| 09:15 | Incident | On-call logs "investigating checkout timeouts" | Manual annotation |
| 09:18 | Rollback | `checkout v2.4.1 rollback completed` | Release system |
| 09:22 | Metrics | 5xx ratio drops near baseline | Prometheus |
| 09:25 | Incident | Logs "metric recovery verified" | Manual annotation |

Not every row above is automatically an annotation: the **Metrics** rows are data observations, the **Alert** row may become an annotation entry depending on history setup, and **Deploy/Rollback/Incident** rows appear only if actual annotations were created.

### 12.2. Building the "Events to Review" Annotations List

For a checkout dashboard:

```text
Query filter: All dashboards
Time range: This dashboard
Tags: service:checkout, env:prod
Limit: 30
Show time: On
Show tags: On
Link target: Dashboard
Time before: 15m
Time after: 30m
```

Choosing **All dashboards** is deliberate: deploy annotations live on a release dashboard while investigation notes live on the service dashboard. Standard tags filter out unrelated noise. Still, if release events live in a different org or outside the annotation store queried by the list, **never assume All dashboards covers them**.

### 12.3. Reading Data Around 09:05

On-call clicks the Deploy annotation in the list. With before = 15m and after = 30m, the intended window is **08:50–09:35 UTC**.

On the target dashboard:

- Confirm `service=checkout`, `environment=prod`, and the right Prometheus source.
- Compare request rate, 5xx ratio, and p95 latency **before and after deploy**.
- Check whether 5xx after 09:12 stayed elevated or was a single spike.
- Open Loki with matching service/environment/time range to find timeouts, errors, and trace IDs.
- If a real trace ID exists, open Tempo to inspect spans for affected requests.

Do not conclude "deploy caused the error" solely because 09:05 precedes 09:12. Gather corroborating evidence such as route shifts, dependency behavior, rollback validation, or unchanged cohort comparisons.

### 12.4. Reading the Rollback Event

Click the 09:18 rollback annotation and observe the 5xx drop afterward. Check:

- Did 5xx start falling **before**, **right after**, or **well after** rollback?
- Did backend error logs drop correspondingly?
- Did any dependency change around the same time?
- Did time picker/step/rate windows make the graph appear lagged relative to event time?
- Was rollback recorded as **started**, **completed**, or **validated**?

If `rate(counter[5m])` is computed at 09:22, it aggregates samples over a trailing window; a curve not dropping instantaneously at 09:18 does not prove rollback failed. Interpret alongside scrape intervals and rate semantics.

### 12.5. Separating Known Facts from Hypotheses

**Observed:** deployment recorded at 09:05; 5xx rose near 09:12; rollback recorded completed at 09:18; metrics recovered afterward.

**Hypothesis to verify:** the new deployment introduced errors in calls to inventory.

**Still needed:** matching trace/log evidence, release diff, dependency signals, and change-system status.

Annotations list organizes milestones for structured investigation; **it does not replace root-cause confirmation**.

## 13. Connecting Annotations List with Prometheus, Loki, and Tempo

An annotations list is most useful when each item opens a dashboard with **matching-scope telemetry**, allowing on-call to drill deeper by specific question.

### 13.1. Prometheus: Inspecting Before/After Event Magnitude

Suppose counter `http_requests_total{service,environment,status}` exists. Illustrative PromQL for 5xx ratio:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Output is a **0–1** ratio when data is complete and the denominator is positive. To show 5%, use Unit Percent (0.0–1.0) for raw `0.05`. When Query Inspector returns empty, never assume errors equal 0: inspect labels, status codes, rate windows, scraping, and permissions.

Around a deploy annotation, compare **pre-deploy baseline** and **post-deploy progression** on the same query/time range, rather than comparing two Stat numbers from different ranges.

### 13.2. Loki: Deploy Events and Error Logs Are Different Data Types

Illustrative Loki query:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

When 5xx rises near 09:12, open Explore Loki with matching service/environment and window around the event. Look for:

- Errors appearing before/after deploy.
- Route/operation/dependency fields parsed from logs.
- `trace_id`, `request_id` leading to specific requests.
- Log ingestion delay, line limits, and retention.

A "rollback completed" annotation is an **action record**, not a guarantee a matching rollback log exists in Loki. Conversely, a log containing the word "deploy" **does not automatically appear in Annotations list** unless properly created/ingested as an annotation.

### 13.3. Tempo: Opening Traces from Real IDs

Illustrative TraceQL finding service traces in a supported environment:

```traceql
{ resource.service.name = "checkout" }
```

This returns a set of traces; it **does not automatically identify which trace relates to a deploy annotation**. To inspect a failed request's waterfall:

1. Find a log/exemplar or search result with a real **Trace ID**.
2. Open Tempo under the right data source UID/tenant.
3. Compare trace start time/duration/status against the error window.
4. Check sampling/retention before generalizing from one trace to the whole service.

If the service is named `checkout-api` in Tempo vs. `checkout` in Prometheus, maintain a service-catalog mapping rather than altering annotation text and expecting all three backends to align automatically.

### 13.4. Not Every Click Should Trigger an API Action

In Annotations list, **Panel/Dashboard** link behavior is **read-only data navigation**. It is not a mechanism to restart services, approve deployments, acknowledge external incidents, or silence alerts. To perform state-changing actions, use change/incident tools with proper authentication, authorization, and auditing. **Never embed side-effecting actions into investigation flows just to save a click.**

## 14. Filtering Events to Review Without Losing Crucial History

### 14.1. Define What "Needs Review" Means

Annotations list has no built-in ranking by business impact. To help on-call spot what matters, classify event categories:

| Group | Investigative Question | Utility |
| --- | --- | --- |
| `deploy` / `rollback` | Did a version change coincide with the metric shift? | Priority when debugging post-release issues |
| `maintenance` | Was there a valid maintenance window explaining churn? | Needed to understand planned impact |
| `incident` | When did investigation start / status confirm? | Helpful for shift handoffs |
| `config-change` | Did routes/timeouts/quotas change? | Clue for config hypotheses |
| `alert-state` | When was a rule recorded changing state? | Historical reference, not a substitute for Alert list |
| `validation` | Was post-change health verified? | Separates "completed" from "healthy" |

A clean recording convention:

```text
[Type] [Service] [Environment] [Action] [Status] [ID]

[deploy] checkout prod v2.4.1 completed deploy-1234
[incident] checkout prod investigation started INC-204
[rollback] checkout prod v2.4.1 completed change-337
```

IDs here are **illustrative strings**; never create fake tickets or confuse lab notes with real incidents. If linking to an incident system, viewers still need read permissions in that target system.

### 14.2. Avoid Vague Entries

| Too Vague | More Useful |
| --- | --- |
| `Deploy` | `checkout v2.4.1 deploy completed in prod` |
| `Error happened` | `checkout 5xx investigation started, INC-204` |
| `Fixed` | `Rollback completed; metrics validation pending` |
| `Maintenance` | `Database failover maintenance started, cluster=db-a` |

Annotation authors can make timestamp or wording mistakes. Encourage noting **source and confirmation level**, such as "reported by pipeline" vs. "verified by on-call," avoiding "resolved" until verified.

### 14.3. Too Many or Too Few Tags

**Too few tags:** All dashboards fills with notes lacking service/environment separation.

**Too many tags:** adding every variant of version, pod, and request ID makes filtering clumsy, creates clutter, and risks hitting resource/config limits. Never turn every trace ID into a dashboard tag; trace IDs belong in logs/tracing or detail links.

**Inconsistent tags:** deploy uses `service:checkout` while rollback uses `svc:checkout`, causing filters to miss the rollback even though both belong together.

Standardize at minimum **type, service, environment**, adding team/region when needed. Store details and IDs in text or reference systems rather than expecting everything to be a tag.

## 15. Permissions, Retention, and Annotation Reliability

### 15.1. View Permissions vs. Create/Edit Permissions

Dashboard viewers, annotation creators, and users allowed to edit/delete annotations **do not necessarily hold the same permissions**. Access depends on roles, organizations, folders/dashboards, and product RBAC policies.

When designing:

1. Separate who only **views** operational history from who can **record** events.
2. Do not let unverified free-form user notes pass as "official evidence" of an incident.
3. Restrict editing/deleting critical milestones per org policy; for strict auditing, use a dedicated audit system.
4. Never put API credentials in annotation text/tags or URLs.
5. Test with read-only accounts: can they open target dashboards/panels properly?

### 15.2. All Dashboards Does Not Cross Organization Boundaries

Someone authorized in organization A cannot automatically see annotations in organization B. Tags like `team:platform` or `env:prod` neither grant nor revoke permissions. In multi-tenant setups, **cross-source event lists** must be architected with explicit tenant/permission boundaries; never use Annotations list to bypass data access controls.

### 15.3. Retention and Cleanup Determine Remaining History

Grafana may apply retention/cleanup policies to annotations depending on type and deployment. Manual dashboard annotations, API annotations, and external-source annotations can follow different lifecycles.

Therefore:

- An **empty list** does not prove no events ever happened.
- **Time range = None** cannot restore expired or deleted annotations.
- A **large Limit** cannot recreate missing records.
- Compliance/audit milestones require dedicated durable storage and backup policies, not just a dashboard panel.

When documenting findings, record **check timestamp, Grafana version, annotation source, time range, org, filters, limit**, and sample entries.

### 15.4. Clock Skew, Timezones, and Retroactive Notes

If a deploy pipeline's clock lags by 7 minutes, annotations appear misplaced relative to metrics. On-call must distinguish:

- Event time logged by the deploy system.
- Event time entered manually.
- Created/updated timestamp of the annotation record, if stored.
- Timestamps from Prometheus scrapes, Loki logs, Tempo spans.
- Display timezone in Grafana.

Never "fix" an offset by dragging a deploy marker to line up with the 5xx curve without proof. Verify clock synchronization and provenance first.

### 15.5. Annotations Are Not Raw Data Archives

A good annotation acts as an **index to evidence**: deployment ID, change ticket, incident ID, runbook. It does not hold:

- Full logs from the incident window.
- Request latency distributions.
- Trace waterfalls for all requests.
- Complete change-management audit trails.
- Proof that a deployment or rollback succeeded if entered manually.

To reach technical conclusions, return to the raw telemetry and **authoritative systems of record** for each action.

## 16. Common Issues and How to Check Them

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| Annotations list completely empty | No annotations exist or wrong Query filter | Create 1 lab annotation, test This dashboard first |
| Marker visible on chart but missing from list | Different annotation query source, scope/tag/time/limit mismatch | Check annotation source and what list actually queries |
| Deploy on Dashboard B missing on Dashboard A | Query filter = This dashboard | Try All dashboards in same org with valid permissions |
| Still missing under All dashboards | Event in another org, unqueried source, retention/permission | Inspect record and source; do not assume All is global |
| Yesterday's event vanished | Time range = This dashboard set to Last 1 hour | Switch to absolute range covering old timestamp |
| Time range = None still shows only a few items | Limit, tags, permissions, or retention | Raise Limit carefully and cross-check source |
| Only 10 events shown | Default Limit 10 | Check Limit and total possible events |
| Filter `service:checkout` misses rollback | Rollback lacks tag or uses different tag convention | Inspect tags on each entry |
| Multi-tag filter too narrow | Unexpected tag-combination syntax/logic | Test single tags then combinations on real instance |
| Clicking tag does not filter as expected | View-mode filter/version behavior or duplicate tag names | Check displayed tags and actual list |
| Show time differs from deploy record | Event time vs. creation time, timezone/clock skew | Compare original timestamp metadata |
| Show user blank | Missing creator metadata or permissions/version | Check annotation source, never invent author |
| Clicking annotation opens wrong panel | Missing panel association or panel ID changed | Check Link target and source/IDs |
| Opens right panel, yet metrics are gone | Retention, query, data source UID, or permissions | Check Query Inspector, From–To, and backend |
| Clicking deploy misses error time window | Before/After too short or wrong annotation timestamp | Check target time picker, widen window |
| Maintenance region missing when zoomed | Unexpected overlap/time-boundary filtering | Widen range around whole region and verify source |
| Duplicate events | CI/CD retries or multiple sources logging same deploy | Compare deployment ID, write logic, deduplication |
| Many events mixing prod/lab | Missing tags or overly broad scope | Standardize `env:prod` and filter accurately |
| List slow with All dashboards | Broad scope, high volume, limits/source load | Narrow by tags/time, check server |
| Cannot create annotation | Dashboard unsaved, built-in query disabled, or insufficient permissions | Check permissions and annotation settings |
| Alert firing yet list empty | Alert list and annotation history are separate | Check Alert list/rule history and annotation source |
| List empty after dashboard provisioning | Query filter/UID/org, permissions, or migration issue | Compare JSON/export, source, and control lab |

### 16.1. Layered Diagnostic Checklist

1. **Right panel?** Confirm visualization is **Annotations list**, not Alert list.
2. **Record exists?** Verified at least one annotation exists in the right source?
3. **Right scope?** This dashboard vs. All dashboards, same Grafana org?
4. **Right time?** Time range = None/This dashboard, UTC/local, and event timestamp?
5. **Right tags?** Tags actually exist, spelled right, combination logic verified?
6. **Right Limit?** Capped at 10 or another low value?
7. **Permissions/retention?** Viewer authorized and event still retained?
8. **Right link?** Panel/Dashboard, Time before/after, UID, and post-click time picker?
9. **Right telemetry?** Target Prometheus/Loki/Tempo matches service and time window?
10. **Evidence-backed conclusion?** Checked actual telemetry rather than relying solely on event order?

When troubleshooting, change **one filter at a time** and note item counts before/after; changing scope, tags, time, and limit simultaneously hides the true cause.

## 17. Layout, Performance, and Provisioning

### 17.1. Placing the List Where On-Call Can Spot It Easily

A production observability dashboard contains many panels. **Annotations list** should sit near the charts it contextualizes without dominating screen space.

| Layout Option | When Suitable |
| --- | --- |
| Annotations list below RPS, 5xx, p95 | Service health dashboard prioritizing metrics first |
| Annotations list beside Time series | Deploy events are central to shift triage |
| Collapsible "Change timeline" row | Long dashboards with many events not always needed |
| Dedicated incident review dashboard | Postmortem analysis combining multiple sources in one window |

Write a **Description** stating source/scope: "Events for this dashboard in current time range, filtered `service:checkout`; max 30 items." When events are numerous, a truncated list misleads viewers into thinking nothing else happened; **documenting Limit** prevents false inferences.

### 17.2. Load Speed Depends on Data Scope

Annotations list is typically lighter than a multi-million-line raw logs table, yet All dashboards + None + huge Limit can still add query load and UI clutter. Check:

- Actual number of annotations queried by the backend.
- Whether Query filter and time range are overly broad.
- Whether tags narrow the dataset effectively.
- Whether deployment pipelines emit excessive duplicate annotations.
- Load and responsiveness when shifting time ranges or reloading.

Never "optimize" by setting Limit = 5 when 30 critical changes happened in an incident. Prefer **proper scope filtering, clean data, and adequate Limit**; for long-term reporting, use dedicated history query/export tools.

### 17.3. Contract When Dashboards Are Provisioned

If a dashboard is deployed via JSON, API, or provisioning, preserve and verify these properties after import:

| Component | What to Verify |
| --- | --- |
| Visualization type | Remains **Annotations list**, not switched to another panel |
| Query filter | This dashboard/All dashboards still matches intent |
| Time range | None/This dashboard matches policy |
| Tags | Canonical names preserved, not drifted across environments |
| Limit | Not accidentally reset to 10 |
| Show user/time/tags | Sufficient metadata for shifts, compliant with privacy policy |
| Link target | Panel vs. Dashboard as designed |
| Time before/after | Valid duration format, wide enough to observe impact |
| Dashboard/panel UIDs | Associations and links stay valid after migration |
| Organization/RBAC | Events and target dashboards remain accessible |

**Changing a dashboard UID alone** can cause annotations bound to the old UID to drop out of This dashboard scope. Verify actual records/associations after import rather than assuming import migrates annotation history automatically.

### 17.4. Example Config Is a Contract, Not Fixed JSON Schema

```yaml
lesson_example_only:
  title: "Events to review — checkout"
  visualization: "Annotations list"
  query_filter: "This dashboard"
  time_range: "This dashboard"
  tags:
    - "service:checkout"
    - "env:prod"
  limit: 30
  show_time: true
  show_tags: true
  link_target: "Dashboard"
  time_before: "15m"
  time_after: "30m"
```

**This YAML illustrates option choices, not a Grafana provisioning schema, and must not be pasted straight into dashboard JSON.** Internal panel structures, visualization options, and annotation APIs vary by version. To automate, configure on a lab instance, **export from the exact target version**, compare output fields against schema docs, and test import/save/readback.

### 17.5. Do Not Provision Alert List and Notifications Instead of an Event List

A dashboard can hold both **Alert list** and **Annotations list**:

```text
Alert list:
  Firing: CheckoutHigh5xx
  Pending: InventoryLatency

Annotations list:
  09:05 Deploy checkout
  09:15 Incident investigation started
  09:18 Rollback checkout
```

Yet provisioning two empty panels without real rules and annotation sources creates neither history nor alerts. Configure each layer properly: **alert rules** for state evaluation; **annotation events/sources** for historical milestones; **panels** for display.

## 18. Lab: Building an Event Index on a Lab Dashboard

### Goal

Build an **Annotations list** panel containing at least three lab-recorded annotations and use filters to prove:

1. This dashboard differs from All dashboards.
2. Time range = This dashboard differs from None.
3. Tags and Limit determine the visible result set.
4. Link target + Time before/after reopen charts in accurate context.
5. An annotation and a current alert state are distinct objects.

### Setup

Use a **Grafana lab** with permission to edit dashboards and create annotations inside an authorized organization. If Prometheus/Loki/Tempo labs exist, extend with signal correlation; otherwise, one Time series with test data and two saved dashboards suffice. Never create fake events in a production organization.

Name two dashboards:

```text
Dashboard A: Checkout metrics — LAB
Dashboard B: Release events — LAB
```

Pick a lab date with data; timestamps below are **relative UTC samples** and must be adjusted to real timestamps in your lab.

### Part A — Create Control Events

1. Verify Grafana version and annotation creation permissions.
2. Create/save Dashboard A with a simple Time series having a Time axis.
3. Confirm Dashboard A's built-in annotation query is enabled if using manual annotations.
4. Create annotation A1: `09:05 Deploy checkout — lab`, tags `deploy`, `service:checkout`, `env:lab`.
5. Create annotation A2: `09:18 Rollback checkout — lab`, tags `rollback`, `service:checkout`, `env:lab`.
6. Save and reload; verify A1, A2 appear at their timestamps on supported visualizations.
7. Create/save Dashboard B in the **same organization**.
8. Create annotation B1: `09:25 Deploy inventory — lab`, tags `deploy`, `service:inventory`, `env:lab`.
9. Record event time, text, tags, dashboard association, and creator (if metadata shows).

**Minimum control set** once completed:

| Lesson ID | Dashboard | Event | Key Tags |
| --- | --- | --- | --- |
| A1 | A | 09:05 Deploy checkout | `service:checkout`, `env:lab` |
| A2 | A | 09:18 Rollback checkout | `service:checkout`, `env:lab` |
| B1 | B | 09:25 Deploy inventory | `service:inventory`, `env:lab` |

If the environment prevents creating annotations on available visualizations, mark **NOT_VERIFIED** with reason and version/feature checks rather than tampering with external systems.

### Part B — Create and Filter Annotations List

10. On Dashboard A, add an **Annotations list** panel.
11. Set Title = `Events to review — LAB` and Description noting lab scope.
12. Set Query filter = **This dashboard**.
13. Set Time range = **This dashboard**, using absolute time covering 09:00–09:30 on the lab date.
14. Leave Tags blank, set Limit = **20**.
15. Enable Show time, Show tags; enable Show user per privacy policy.
16. Save/reload, verify A1/A2; B1 should not appear on Dashboard A if bound strictly to Dashboard B.
17. Switch Query filter = **All dashboards**, keeping other settings. Verify B1 appears when same org, source, and permissions apply.
18. Filter tag `service:checkout`; confirm A1/A2 remain while B1 is excluded.
19. Test `deploy` and `rollback` individually; observe results.
20. Test combining two tags, recording how your version handles multiple tags without guessing AND/OR.
21. Set Limit = **1**, compare against actual created annotation count; restore to 20.

### Part C — Test Time Range Scope

22. Set From–To to 09:00–09:10 with Time range = This dashboard; verify whether A1 and A2 appear.
23. Switch Time range = **None**, keeping Query filter/Tags/Limit unchanged. Verify whether events outside the time picker return.
24. Restore Time range = This dashboard and an absolute range covering all sample events.
25. Record how the UI renders timezones vs. stored timestamps; if different, confirm UTC/local before concluding.

### Part D — Test Link Target and Event Windows

26. Set Link target = **Panel**, Time before = `10m`, Time after = `10m`.
27. Click annotation A1, verify target opens the corresponding panel (if panel association exists) with time picker around 09:05.
28. Set Link target = **Dashboard**, Time before = `15m`, Time after = `30m`.
29. Click A1 again, verify dashboard opens in the expected **08:50–09:35 UTC** window.
30. Click A2 at 09:18, verify corresponding **09:03–09:48 UTC** window.
31. If links fail to position accurately, inspect dashboard/panel ID, annotation association, and Grafana version; never mark PASS if the time picker is wrong.

### Part E — Correlate Telemetry and Alerts

32. If Prometheus lab exists, inspect request rate, error rate, or p95 near A1/A2; record source and window.
33. If Loki lab exists, query logs by service/environment/time range; do not assume a "deploy" annotation must exist as a log line.
34. If logs have a real Trace ID and Tempo lab is available, open the trace and match timestamps; never invent IDs.
35. If Alert list exists in lab, compare it with Annotations list: identify which shows **current alert state** vs. **recorded milestones**.
36. Pick a **No data** or unavailable-source case (if present) and explain why Annotations list can still hold events while metric panels return empty.

### Part F — Detect Missing, Duplicate, and Handoff

37. Create a few more same-type lab annotations within allowed bounds to verify Limit behavior; avoid load-inducing floods.
38. For any duplicate annotations, record ID/time/text and check whether they share a deployment ID; never bulk-delete before understanding the source.
39. Test a misspelled tag in lab to demonstrate how filtering drops events.
40. Test with a read-only account if available, especially links to Dashboard B and underlying data sources.
41. Save/reload dashboard; confirm Title, Query filter, Time range, Tags, Limit, Show/Link/Time before/after persist.
42. Record results in the verification sheet below as **PASS / FAIL / NOT_VERIFIED**, noting lab conditions and version.

### Verification Sheet

| Item | Result to Record |
| --- | --- |
| Grafana version, organization, dashboard UID A/B | … |
| Operator role/permissions | … |
| Control annotation IDs or timestamps/text/tags | … |
| Query filter = This dashboard: event count/types | … |
| Query filter = All dashboards: event count/types | … |
| Time range = This dashboard/None: difference | … |
| Single tag and multi-tag: results | … |
| Limit = 1/20: item counts and truncation | … |
| Show user/time/tags: observed metadata | … |
| Link target Panel: destination and From–To | … |
| Link target Dashboard: destination and From–To | … |
| Time before 15m / after 30m: opens from 09:05 to? | … |
| Prometheus/Loki/Tempo linked in matching scope? | PASS / FAIL / NOT_VERIFIED |
| Alert list clearly distinct from Annotations list? | PASS / FAIL |
| Config preserved after save/reload/provision? | PASS / FAIL / NOT_VERIFIED |
| Permission, retention, timezone, duplicate findings | … |
| Lab outcome | PASS / FAIL / NOT_VERIFIED |

**Acceptance criteria:** learners can explain where Annotations list pulls events from, create a control dataset, prove the effects of **Query filter/Time range/Tags/Limit**, click through to the right panel/dashboard and time window, and accurately distinguish annotations from alerts. Anything untestable due to version/permissions/sources must be marked **NOT_VERIFIED** rather than claimed successful.

## 19. Self-Check Questions

**1. Which question does Annotations list answer?**  
It lists annotations matching the chosen **scope, time, and tags**, helping on-call review and reopen event context. It does not evaluate alert conditions or prove root causes.

**2. You see "CheckoutHigh5xx" firing in Alert list while Annotations list is empty. Is that a contradiction?**  
Not necessarily. Alert list shows current alert state, whereas Annotations list lists annotations present in the queried source and scope. Not every alert automatically becomes an annotation visible in the list.

**3. Will Query filter = This dashboard fetch deploys recorded on a separate CI/CD dashboard?**  
Do not assume so. To view events across dashboards in the same Grafana organization, consider **All dashboards** and verify permissions/sources.

**4. Does All dashboards mean viewing annotations across all Grafana organizations?**  
No. Documented scope is dashboards within the **current organization**, still bound by permissions and storage/source state.

**5. Does Time range = None guarantee the list holds full multi-year history?**  
No. None removes the dashboard time-picker limit, yet **Limit, tags, permissions, retention, and record existence** still govern results.

**6. Why is seeing 10 annotations in a panel insufficient to prove only 10 events occurred?**  
Because the **default Limit is 10** per Grafana docs; larger sets may be truncated, and filters may exclude items.

**7. Do tags `service:checkout` and `env:prod` automatically bind to dashboard variables `service` and `environment`?**  
Not by default. Annotation tags and dashboard variables are two separate mechanisms. Consider them linked only when your version/config supports it and interpolation/filtering has been verified.

**8. With multiple tags, can you assume AND logic by default?**  
Do not guess before testing on your actual version. Test single tags and combinations against control data, then document behavior.

**9. How do Link target Panel and Dashboard differ?**  
Panel opens the view of the associated panel; Dashboard opens the event in full dashboard context. Actual behavior depends on whether the annotation has valid association metadata.

**10. Annotation at 09:05, Time before 15m, Time after 30m opens which window?**  
For a properly linked point annotation: **08:50–09:35** in the same timezone.

**11. Are list Time range and Time before/after the same thing?**  
No. Time range filters **which items appear in the list**; Time before/after sets **the window opened when clicking an item**.

**12. Must a maintenance region from 08:50–09:20 appear when the dashboard views 09:00–09:10?**  
Do not conclude before checking how your backend/version filters regions by overlap vs. other timestamps. Widen range around the full region and inspect raw records.

**13. Does a "rollback completed" annotation prove the system is healthy?**  
No. It records an operational action status; metrics, logs, traces, and health checks are needed to prove recovery.

**14. Show user reveals the creator—does that automatically make the annotation more trustworthy?**  
No. Creator/provenance metadata aids tracing origin, not verifying the accuracy of descriptions or event times.

**15. Why pair Annotations list with Time series instead of replacing Time series with the list?**  
The list provides event chronology; Time series provides numeric curves and progression. Combining both enables before/after investigation.

**16. Will a Loki log containing "deploy" automatically appear in Annotations list?**  
Not by default. You need a compatible annotation source/query or creation flow; ordinary logs do not turn into Grafana annotations automatically.

**17. Why can clicking an annotation open a valid URL yet still show the wrong incident?**  
Because time picker, data source UID, service/environment variables, dashboard/panel association, or target permissions may be wrong. Always verify after landing.

**18. Why might yesterday's annotation vanish from the list today?**  
Due to relative dashboard time range, tags, scope, Limit, permissions, retention, or edits/deletions. Not enough basis to say "no event occurred."

**19. What should you do if automation writes duplicate deploy entries?**  
Inspect deployment/event IDs, write paths, retry logic, and source deduplication. Never just lower Limit to hide the bug.

**20. Should Annotations list serve as the sole audit system for deploys/incidents?**  
No, if completeness, immutability, retention, and legal/operational accountability are needed. The list aids investigation; dedicated change/incident/audit systems must maintain official records per policy.

## 20. Annotations List Configuration Handoff Template

When handing off a dashboard to an on-call team, include a brief summary:

```text
Panel name: Events to review — checkout
Purpose: Correlate deploy/rollback/incident with 5xx and p95 charts
Grafana version: [record actual version]
Organization: [authorized org]
Dashboard UID: [actual UID]
Annotation source: [manual / API / verified source]
Query filter: [This dashboard / All dashboards]
Time range: [This dashboard / None]
Tags: [service:checkout, env:prod, event types...]
Limit: [30]
Show: [time, tags, user per policy]
Link target: [Panel / Dashboard]
Time before / after: [15m / 30m]
Permissions: [who can view, who can create/edit annotations]
Retention: [deployment policy]
Control check: [timestamp and ID of one observed annotation]
Limitations: [not full alert history; performs no system changes]
```

For incident handoffs, add **absolute From–To**, timezone, service/environment/region, metric/log/trace sources, verified milestones, and open hypotheses. Never put tokens, personal accounts, or sensitive payloads in widely shared documents.

## 21. References and Version Limitations

Official references to verify option names and behavior in your **deployed Grafana version**:

1. [Grafana — Annotations list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/annotations/): Query filter, Time range, Tags, Limit, Display, and Link behavior.
2. [Grafana — Annotate visualizations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/): creating annotations, built-in queries, and annotation queries.
3. [Grafana — Alert list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/alert-list/): distinguishing alert status lists from annotation lists.
4. [Grafana — Annotations HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/annotations/): verifying endpoints/schemas/permissions when creating or querying annotations via API on your version.

`latest` URLs can change across Grafana releases. In real environments, verify **instance version**, visualization/plugin features, org, annotation sources, and RBAC bounds before relying on menu labels or API schemas.

## Takeaways

**Annotations list is an index of event milestones for investigation**, not a live firing-alert board or complete incident/audit system. Set **Query filter** to choose dashboard scope, **Time range** to set query bounds, **Tags** to filter event types/services/environments, and **Limit** to cap displayed rows—never mistaking row count for total events that occurred. Enable helpful metadata, pick **Panel** or **Dashboard**, and configure **Time before/Time after** to reopen charts before/after a specific event. When deploys, alerts, and rollbacks cluster together, use Prometheus, Loki, Tempo, and change records to verify; **timestamps suggest where to look, never proving cause or action outcome on their own**.
