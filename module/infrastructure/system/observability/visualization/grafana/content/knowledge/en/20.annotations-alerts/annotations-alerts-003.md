# Distinguishing Point Annotations from Time Region Annotations

A Grafana dashboard shows the HTTP 5xx error rate of the `checkout` service rising after a new version deployment. On-call needs to record: **09:10 UTC** deployment started, **09:15–10:05 UTC** user-facing impact window, **09:52 UTC** rollback executed, and **10:05 UTC** impact confirmed resolved. If everything is placed as vertical lines, viewers cannot see the impact duration. If the entire 09:10–10:05 span is shaded and labeled a deploy window, viewers may think the rollout lasted 55 minutes. The two annotation types must be separated by **temporal semantics**.

This lesson belongs to the **Annotations and Alerts** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; and use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

A **point annotation** answers: "When did an event happen?". A **region annotation** answers: "From when until when did an event or state last?".

> **Note:** Annotations provide context; **they do not prove causation on their own**. A deploy before an error spike is a temporal correlation worth investigating, not proof that the deploy caused the error.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish point annotations and region annotations by **timestamps, visual representation, and operational meaning**.
2. Choose the right type for deployments, rollbacks, maintenance, outages, incidents, and alert state transitions.
3. Create manual points with **Ctrl/Cmd + click** and manual regions with **Ctrl/Cmd + click-drag** on supported panels.
4. Distinguish **one-off regions** from **recurring scheduled Time regions**.
5. Understand the `time`, `timeEnd`, `text`, `tags`, `dashboardUID`, and `panelId` fields in annotation data/APIs.
6. Use the **built-in annotation query**, data-source annotation queries, and understand limitations when creating via HTTP API.
7. Distinguish annotations from **Grafana Alerting rules, notification policies, alert state history, silences/mutes, and incident records**.
8. Read **Unix milliseconds/seconds** timestamps, UTC/local timezones, viewing ranges, and events starting before the viewport accurately.
9. Scope annotations by **tags, service, environment, dashboard/panel** and understand access permissions.
10. Link event milestones to **Prometheus metrics, Loki logs, and Tempo traces** without over-extrapolating.
11. Troubleshoot missing/wrong/duplicated markers using **Explore, Query inspector, annotation query controls, and source checks**.
12. Verify behavior after **Save/reload, changing dashboard variables, and provisioning**.

## 2. How Do Points and Regions Differ?

| Criterion | Point Annotation | Region Annotation |
|---|---|---|
| Number of timestamps | **One** timestamp `t` | **Two** timestamps `t_start`, `t_end` |
| Common appearance | Vertical line/icon on the time axis | Shaded band between two timestamps |
| Meaning | A milestone/observed event | An activity, state, or impact with duration |
| Example | Feature flag enabled at 09:10 | Flag enabled from 09:10 to 09:40 |
| Incident example | Alert entered Firing at 09:15 | Confirmed user impact 09:15–10:05 |
| Key data | `time` | `time` and `timeEnd` |
| Question | "What just happened?" | "What lasted how long?" |
| Risk | Mistaking the marker for outage start | Mistaking the shaded band for root cause or 100% error coverage |
| Manual action | Ctrl/Cmd + click | Ctrl/Cmd + click and drag |

The difference **is not red vs. green**, but **a single instant vs. a time span**. The same incident can contain point annotations inside a region.

### 2.1. Illustrating an Investigation

```text
UTC         09:00 09:10 09:15       09:52 10:05 10:15
            |-----|-----|-----------|-----|-----|
Deploy            ▲
                  Point: deploy started

User impact             ╔════════════════╗
                        ║ INC-1042       ║
                        ╚════════════════╝
                        Region: 09:15–10:05

Rollback                                  ▲
                                          Point: rollback started

Recovered                                       ▲
                                                Point: impact resolved
```

If the rollout ran 09:10–09:25, you can add a **separate rollout region**. Do not merge the rollout region with the user-impact region, as they describe **two intervals with different meanings** even though they overlap.

### 2.2. A Point Does Not Prove Duration Is Zero

A "deploy started" point only marks when it began; it does not mean the deployment finished instantaneously. An "Alert Firing" point does not specify how long the alert fired without a recovery milestone or corresponding state history.

### 2.3. A Region Is Not Proof of Outage on Its Own

A "maintenance 02:00–03:00" region may be a scheduled window, not proof that users were impacted for the entire hour. An "incident impact 09:15–10:05" region must be defined/verified using the incident timeline and telemetry, rather than dragging a box and arbitrarily calling it an outage.

## 3. Matrix for Choosing Annotation Type

| Data to Represent | Chosen Type | Basis |
|---|---|---|
| Start of v2.4.1 deploy | **Point** | Single milestone |
| Rollout with start/end timestamps | **Region** | Has real duration |
| Feature flag enabled | **Point** | Change milestone |
| Feature flag enabled for 30 minutes then off | **Region** | State existed over an interval |
| On-call starts rollback | **Point** | Single action |
| Maintenance performed 02:00–03:00 | **Region** | Recorded interval |
| Alert OK → Firing | **Point** | State transition |
| Alert Firing lasting until Resolved | **Region if reliable interval source exists** | Requires real start/end |
| Incident started, end unknown | **Point + mark ongoing** | Do not fabricate a fake end |
| Incident with confirmed impact start/end | **Region** | Duration can be calculated |
| Weekly recurring maintenance window | **Recurring Time region** | Schedule rule, not a single event |
| One ERROR log line | **Point if event timestamp is reliable** | Single log event |
| One trace with 430ms duration | **Do not turn into an impact region** | Span duration differs from incident duration |
| Load test running for 30 minutes | **Region** | Has duration |

**Decide based on the operational question**, not on wanting more colors on the chart.

## 4. Data Model: `time`, `timeEnd`, and Accompanying Metadata

| Field | Role | Illustrative Example |
|---|---|---|
| `time` | Start timestamp; corresponding APIs use epoch milliseconds | 1735689600000 |
| `timeEnd` | End timestamp of region | 1735691400000 |
| `text` | Explanatory content | Incident checkout impact |
| `tags` | Categorization/search | `incident`, `production` |
| `dashboardUID` | Dashboard linked to the annotation | `ops-demo` |
| `panelId` | Panel linked to the annotation, if any | `2` |

In the common model, a point has `time` with no end needed; a region uses `timeEnd` greater than `time` to form a positive duration:

\[
\text{duration}=t_{\mathrm{end}}-t_{\mathrm{start}}>0.
\]

The two timestamps in the example JSON are `1,800,000` milliseconds apart, i.e., **30 minutes**. This data only illustrates format and does not describe a real incident.

### 4.1. Epoch Seconds vs. Epoch Milliseconds

```text
1735689600     // epoch seconds
1735689600000  // epoch milliseconds of the same instant
```

Documented Grafana Annotations HTTP APIs use **Unix milliseconds** for `time`/`timeEnd`. Passing seconds into a field expecting milliseconds pushes the marker far away from the intended event.

### 4.2. Classifying Records

| Input Values | Suggested Meaning | What to Check |
|---|---|---|
| Has `time`, no end | Point | Is event time accurate? |
| Has start and end > start | Region | Are both timestamps measured correctly? |
| End = start | Zero positive duration | Do not call it a "15-minute region" |
| End before start | **Invalid data** | Fix ordering/timezone |
| End unknown | Ongoing or missing data | Do not mark resolved |
| Unstandardized timezone | Risk of hour offset | Normalize to UTC/offset |

**Do not** store `timeEnd=now` in an incident record and implicitly treat it as the recovery time. To represent an **ongoing** incident, mark it explicitly as a provisional span or use a point with ongoing status until an official end exists.

### 4.3. Content Sufficient for Traceability

A high-quality point:

```text
[DEPLOY] checkout v2.4.1 started
UTC: 2025-01-01 09:10
Scope: production / cluster-a
Change ID: CHG-2041
Owner: release engineering
```

A high-quality region:

```text
[INCIDENT] checkout elevated 5xx
Impact start: 2025-01-01 09:15 UTC
Impact end: 2025-01-01 10:05 UTC (confirmed)
Scope: production / checkout
Incident ID: INC-1042
Evidence: Prometheus 5xx, Loki error logs, Tempo sample traces
```

Do not embed tokens, passwords, sensitive customer info, or secrets in text/tags/links.

## 5. Annotations Are Overlays, Not Metrics or Alert Rules

```mermaid
flowchart LR
    A["Prometheus / Loki / Tempo queries"] --> B["Metrics/logs/traces signals"]
    C["Manual / API / annotation query"] --> D["Events/regions"]
    B --> E["Supported Grafana panel"]
    D --> E
    E --> F["Compare order/duration"]
    F --> G["Investigate cause, do not speculate"]
```

Annotations place events onto charts; they **do not change a single sample** in Prometheus, do not alter Loki or Tempo retention, and do not turn a measurement point into a state transition. Nor do they send PagerDuty/Slack/email alerts.

Per Grafana documentation, visualizations supporting annotations include **Time series**, **State timeline**, and **Candlestick** in newer versions; do not assume every **Stat, Table, Gauge, or Logs/Trace view** has the same annotation creation or rendering behavior.

### 5.1. Notes on Color and Tooltips

- Points usually render as a vertical line and marker with a tooltip.
- Regions usually render as a shaded band between start and end.
- Tooltips can display text/tags and related links.
- Color depends on the annotation query or settings; **it is not a source of truth for severity**.

Red does not prove an alert is Firing; green does not prove a deployment succeeded.

## 6. Creating a Manual Point Annotation

Per Grafana documentation:

1. Open a **Saved** dashboard.
2. If you just saved the dashboard for the first time, **reload the page**.
3. Verify **Annotations & Alerts (Built-in)** is **Enabled** and uses the special `-- Grafana --` source for manual annotations.
4. On a supported panel, **click a data point** to open the tooltip and choose **Add annotation**.
5. Or hold **Ctrl/Cmd + click** at a position on the panel.
6. Enter a description and optional tags.
7. Click **Save**.
8. Hover the marker to verify timestamp, text, tags, and scope.

Lab example:

```text
Point: Deploy started
Time: 09:10 UTC
Text: [LAB DEPLOY] checkout v2.4.1
Tags: lab, deploy, production, checkout
```

After saving, confirm the marker sits at **exactly 09:10**, not at the nearest data point if the click/tooltip picked a nearby timestamp.

### 6.1. Lacking Edit Permission Is Not a Data Bug

If Add annotation is missing, check Grafana permissions, the built-in query, panel type, and whether the dashboard is Saved. Do not use higher-privileged API calls to bypass organizational controls.

## 7. Creating a Manual Region Annotation

1. On a panel supporting annotations, hold **Ctrl/Cmd**.
2. **Click and drag** from the start point to the end point.
3. Confirm the **Add annotation** dialog appears.
4. Enter text/tags.
5. Click **Save**.
6. Inspect the shaded band and both timestamps in the tooltip/source.
7. Save/reload to verify persistence.

Example:

```text
Region: User-facing impact
Start: 09:15 UTC
End:   10:05 UTC
Text:  [LAB INCIDENT] checkout elevated 5xx
Tags:  lab, incident, production, checkout
```

Sample duration:

\[
10{:}05-09{:}15=50\text{ minutes}.
\]

This duration is based on **two confirmed timestamps**, not computed by Grafana from the 5xx curve.

### 7.1. Do Not Confuse Ctrl/Cmd + Drag with Zoom

Regular dragging on Time series zooms the time range. If only the time axis changes without opening the Add annotation dialog, you did not create a region. Follow the UI/version gesture and check the record after Saving.

### 7.2. A Point Can Lie Inside a Region

The 09:52 rollback milestone sits **inside the 09:15–10:05 impact region**. This makes sense: the point represents an action, whereas the region represents an impact state. Never change the incident end time to when rollback started.

### 7.3. Edit, Delete, and Permissions

Grafana may allow hovering an annotation indicator and using a **pencil** icon to edit or a **trash** icon to delete, depending on permissions/version.

- Do not delete a real incident annotation just because its color looks unattractive.
- Check what is editable: text/tags or timestamps, as legacy/new APIs differ in update support.
- Per audit policy, you may need to preserve a change trail on incident records.
- If true start/end must be corrected, cross-check the source of truth first.

## 8. Built-In Annotation Query: Display Is Not Storage

Grafana includes a built-in **Annotations & Alerts (Built-in)** query, using `-- Grafana --` by default to retrieve manual annotations stored in Grafana.

If the query is disabled, markers can disappear even though records remain in the Grafana database.

### 8.1. Checking the Built-In Query

In current UIs, one workflow is:

1. Dashboard → **Edit**.
2. **Dashboard options** → **Annotations**.
3. Expand **Hidden** if the query is listed there.
4. Select **Annotations & Alerts (Built-in)**.
5. Check the **Enabled** checkbox.
6. Save/reload and inspect markers.

Menu names may vary across versions; follow the actual UI.

### 8.2. Queries Have Dashboard/Panel Scope

- An annotation attached to one dashboard does not automatically appear on all dashboards.
- A panel-scoped annotation may appear only on that panel.
- Organization-level annotations can be queried by tags according to permissions.
- After **Save As** on a dashboard, the dashboard ID/UID changes; manual annotations tied to the source dashboard may **not automatically appear** in the copy.
- You can configure tag queries to pull events from the store when scope and permissions match.

**Disabling a query ≠ deleting annotations. Changing filters ≠ losing data.**

## 9. Annotation Queries from Data Sources

Beyond manual entries, Grafana can receive events from an annotation query reading SQL, Prometheus, or compatible sources.

Via UI:

1. Dashboard → **Edit** → **Add new element**.
2. Select **Annotation query**.
3. Name the query and select **Enabled**.
4. Pick color, annotation toggle placement, and target panels.
5. Open the **query editor**, select the data source and query.
6. Map event fields to time/timeend/text/tags where supported by the plugin.
7. Click **Test annotation query** if available in the UI.
8. Save, reload, and verify markers/regions.

### 9.1. Display Settings

| Option | Effect |
|---|---|
| Query Name | Toggle name shown on the dashboard |
| Enabled | Whether the query executes/displays |
| Color | Marker/region color |
| Show annotation controls in | Above dashboard, Controls menu, or Hidden |
| Show in | All panels, Selected panels, or All panels except |
| Filter by tags | Select specific event types/scopes |
| Template variables | Can filter by service/environment when supported by source |

These options only control **which events display where**; they do not verify whether event timestamps themselves are accurate.

### 9.2. Match All vs. Match Any

Suppose:

```text
A: tags = deploy, production, checkout
B: tags = deploy, staging, checkout
C: tags = incident, production, checkout
```

When selecting tags `production` and `checkout`:

- **Match all**: A and C.
- **Match any**: A, B, and C.

If a query uses a service variable while data tags vary inconsistently between `checkout` and `checkout-api`, markers may display wrongly or go missing. Tags are **filtering metadata**, not a substitute for backend permissions.

### 9.3. External Sharing Risks Exposing Annotation Text

Grafana documentation warns that **tag-based annotation queries** on externally shared dashboards may display matching annotations from **other dashboards in the organization**, including unshared dashboards.

Therefore review **text, tags, sources, filters, and permissions** before external sharing. Never store credentials, PII, or confidential incident details that viewers are unauthorized to see.

## 10. Recurring Time Regions vs. One-Off Regions

In annotation queries, Grafana provides **Query type: Time regions** to shade **recurring scheduled** intervals by weekday/time window and timezone, with advanced Cron options in supported versions.

Example:

```text
Recurring Time region:
  Monday–Friday
  From 09:00
  To   10:00
  Timezone UTC
  Meaning: operational check schedule
```

| Type | Characteristic | Example |
|---|---|---|
| Point | Event at one timestamp | Deploy 09:10 |
| One-off region | Single event with duration | Incident 09:15–10:05 on one day |
| Recurring Time region | Repeating rule | Every Monday–Friday 09:00–10:00 |

A scheduled region **does not prove** maintenance actually took place or that users were actually affected. To record real activity, you need timestamped event records.

### 10.1. Timezone and DST

A region defined in local time can shift relative to UTC when that zone observes daylight saving time. Check the timezone of the dashboard, query, event source, and schedule policy. One-off incidents should have **absolute start/end with explicit timezone**, not ambiguous local clock times.

## 11. Description and Tag Conventions

A usable annotation set needs consistency:

| Metadata Type | Example |
|---|---|
| Event type | `deploy`, `rollback`, `incident`, `maintenance` |
| Environment | `production`, `staging` |
| Service | `checkout`, `payment` |
| Cluster | `cluster-a` |
| Severity | `sev1`, `sev2` |
| Source | `manual`, `ci-cd` |
| Incident ID | `inc-1042` |

**Tag names must be consistent**: `prod` and `production` are not automatically equivalent. With multi-value/All, filters can broaden unexpectedly if Match any is misused.

### 11.1. Color Is Only a Presentation Code

A team might standardize blue for deploy, orange for maintenance, red for incident, gray for rollback. This is a team convention; users must read **text/tags/time** rather than relying on color to determine cause or alert state.

### 11.2. Avoiding Annotation Floods

- Do not use a continuous metric as an annotation query if every sample becomes a marker.
- Filter service/environment/event type clearly.
- Use suitable Min step/aggregation while avoiding dropping real events.
- Deduplicate events by event ID when supported by the source.
- Provide query controls to toggle off lower-priority annotation types.
- Use a separate panel/Annotations list when the main chart becomes too crowded.
- Check performance when combining many sources/series.

## 12. SQL Annotation Queries: `time` and `timeend`

Grafana supports annotation queries from PostgreSQL and compatible SQL sources/plugins. For PostgreSQL, an annotation query can return columns:

| Output Field Name | Required? | Meaning |
|---|---|---|
| `time` | Yes | Start timestamp of point/region |
| `timeend` | No | End timestamp of region, if present |
| `text` | No | Description shown in tooltip |
| `tags` | No | Classification metadata |

Suppose an operational events table contains:

| event_start (UTC) | event_end (UTC) | text |
|---|---|---|
| 09:10 | null | Deploy checkout v2.4.1 |
| 09:15 | 10:05 | INC-1042 user impact |
| 09:52 | null | Rollback started |

If the source provides accurate start/end, it can return **points** and **regions** with proper semantics.

### 12.1. Illustrative PostgreSQL Query

Suppose table `ops_event_log` exists with `timestamptz` columns `event_start`, `event_end`, plus suitable `summary` and `tags`:

```sql
SELECT
  event_start AS time,
  event_end   AS timeend,
  summary     AS text,
  tags        AS tags
FROM ops_event_log
WHERE event_start <= $__timeTo()
  AND (
    event_end IS NULL
    OR event_end >= $__timeFrom()
  )
ORDER BY event_start;
```

This is an **illustrative query**; the `ops_event_log` schema does not exist by default in Grafana. The PostgreSQL query editor provides `$__timeFrom()` and `$__timeTo()` macros to expand time boundaries into valid SQL. Inspect **Query inspector** to see the actual SQL sent to the backend.

### 12.2. Why Filtering `event.start` Within Range Is Insufficient

A region:

```text
Event:     08:30------------------------10:30
Dashboard:       09:00----------10:00
```

If the query only uses:

```sql
WHERE $__timeFilter(event_start)
```

start 08:30 **lies outside** the dashboard range 09:00–10:00, so the region may be dropped even though it spans the entire viewed window.

For intervals, the overlap condition is generally:

\[
\text{event.start}\leq\text{view.end}
\quad\text{and}\quad
\text{event.end}\geq\text{view.start}.
\]

Inclusive/exclusive boundaries should follow business rules. For **ongoing** events with null end, define what null means rather than defaulting it to a point.

### 12.3. Null End Has Multiple Causes

In SQL, `event_end IS NULL` can mean:

- A truly **instantaneous** event, like deploy started.
- An **ongoing** incident without an end yet.
- An event record **missing its end** due to a pipeline failure.

Seeing null alone does not tell which case it is. Include `event_type` or `status` and clear point/region mapping rules.

Never use `COALESCE(event_end, now())` and then claim the incident resolved at the current moment. If `now` is used purely as a **temporary display boundary for ongoing state**, explicitly state it is not a confirmed end.

### 12.4. Timezones in SQL

A `timestamptz` column may be converted for display per connection/UI timezone. When writing events, use timestamps with **explicit offset/UTC**. If data is stored as naive local time, know the original timezone before converting to an absolute instant. Never add or subtract arbitrary hours just to make a marker "line up" with a spike.

## 13. HTTP API: Same Data, Adding `timeEnd`

Grafana provides an Annotations HTTP API. The **Legacy API** commonly uses `POST /api/annotations`, while newer Grafana versions introduce a new API structure with a different annotation resource. Starting in Grafana 13, some legacy `/api` endpoints follow a deprecation path, and the new API may be alpha/rolling out gradually. Always **check your actual version and API docs** before integrating CI/CD or event bots.

### 13.1. Payload for Point Annotation

Illustrative **legacy API** example:

```http
POST /api/annotations HTTP/1.1
Content-Type: application/json
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
```

Body:

```json
{
  "dashboardUID": "ops-demo",
  "time": 1735689600000,
  "text": "[DEPLOY] checkout v2.4.1 started",
  "tags": ["deploy", "production", "checkout"]
}
```

The timestamp here only illustrates **epoch milliseconds**. Do not run requests against production without approval, and do not treat example placeholders as real credentials.

### 13.2. Payload for Region Annotation

```json
{
  "dashboardUID": "ops-demo",
  "time": 1735689600000,
  "timeEnd": 1735691400000,
  "text": "[INCIDENT] checkout elevated 5xx",
  "tags": ["incident", "production", "checkout"]
}
```

Difference between the two timestamps:

\[
1735691400000-1735689600000=1800000\text{ ms}=30\text{ minutes}.
\]

**Create a region** when valid start/end exist; do not set `timeEnd` to an arbitrary time just to make Grafana shade color.

### 13.3. Newer Version Fields May Differ

New Annotations HTTP API documentation describes a resource with properties like:

```text
kind: Annotation
apiVersion: annotation.grafana.app/v0alpha1
metadata: ...
spec:
  time: ...
  timeEnd: ...
  text: ...
  dashboardUID: ...
  tags: ...
```

This is a **conceptual outline**, not a complete payload for the new API. Do not mix legacy JSON with the new resource structure or guess endpoints.

Fields allowed on **update** also differ across APIs. If you need to edit timestamps of a saved annotation, check your current API/version instead of assuming every endpoint supports updating start/end.

### 13.4. Checklist for Automated Creation

1. Obtain start/end timestamps from a trustworthy event system.
2. Convert to **Unix milliseconds** matching the API format.
3. Validate `start <= end` and end semantics.
4. Attach proper dashboardUID/panelId scope or create controlled organization annotations.
5. Attach useful text/tags containing no sensitive data.
6. Verify API version/endpoint/rate limits against the target instance.
7. Use a service account with appropriate **annotations:create/read/write** permissions.
8. Never embed bearer tokens in URLs/query strings or logs.
9. Design idempotency/deduplication by event ID so retries do not create extra markers.
10. Read back from UI/API and verify the real marker/region.

### 13.5. Annotation API vs. Provisioning Differ

A provisioned dashboard JSON can hold annotation **query configurations**, whereas manual/API annotations are typically **separate records stored** in the Grafana database. Thus exporting dashboard JSON does not by default back up annotation history.

## 14. Prometheus Annotation Queries: Samples Are Not Events

Prometheus returns **time series**, unlike SQL event records. Per Grafana Prometheus annotations docs:

- PromQL annotations run as range queries.
- **Every returned data point** can become a marker.
- Grafana does not automatically filter out **0** samples.
- Multiple series can generate many annotations.
- **Time, TimeEnd, Title, Text, and Tags** fields can be mapped when data shape supports it.

Therefore do not blindly query a continuous metric to mark "each state change."

### 14.1. Example That Floods Markers

```promql
up{job="checkout"}
```

This is a continuous time series with values 1 or 0. If the annotation query returns all samples, Grafana may draw markers **at every step**—not only when the target flips Up/Down.

### 14.2. Filtering Down Samples Only Reduces Density

```promql
up{job="checkout"} == 0
```

Without `bool`, the expression filters for non-zero samples matching `== 0`. Yet if a target is down continuously for 10 minutes, it can still return **many 0 points** across steps. This is **not yet an edge detector**, nor an outage region.

If you need a single marker per state transition:

- Use an event/state-transition source with reliable timestamps.
- Or design a verified edge-detection expression, accounting for resets/missing samples.
- For intervals, use a source with real start/end or validated state-aggregation logic.
- Min step can reduce marker density, but does not replace proper event modeling.

### 14.3. The `ALERTS` Metric Can Also Repeat

Example:

```promql
ALERTS{alertstate="firing"} == 1
```

In Prometheus setups emitting `ALERTS`, this expression returns samples **throughout the entire firing duration**, rather than emitting a single annotation at the **Firing transition**. Never treat every sample as a new alert.

### 14.4. Do Not Infer Incident Duration from Zero Metrics

An interval where `up=0` only proves **Prometheus observed the target as not up at those query steps**; it does not prove from which minute to which minute users were impacted. It could stem from scrape/endpoint/exporter issues, routing, target selection, or missing telemetry.

Creating a "user impact" region requires an impact definition and corroborating data.

## 15. Loki Logs: Event Milestones and Activity Ranges

Loki stores **log lines** with timestamps, labels, and messages. Example:

```json
{
  "timestamp": "2025-01-01T09:10:00Z",
  "service": "checkout",
  "event_type": "deploy_started",
  "release": "v2.4.1"
}
```

A log event with a clear timestamp can produce a **point** if the annotation query/plugin supports mapping, or be forwarded by an intermediate system as a Grafana annotation via API.

### 15.1. LogQL to Find Events

```logql
{service_name="checkout"} | json | event_type="deploy_started"
```

This query returns **log lines**, not `timeEnd` by default. To represent a 09:10–09:25 rollout window, you need:

- A `deploy_finished` log/event paired with `deploy_started` via a deployment ID.
- A processed event table containing start/end.
- A region created via API from a reliable CI/CD source.

**Do not treat two nearby logs as two ends of the same incident** without a deployment/transaction key.

### 15.2. Event Time Differs from Ingestion Time

A log pipeline may record an event at 09:10 while Loki ingests it at 09:12. Depending on timestamp/parser configuration, markers can shift if ingest time is used instead of event time.

When investigating, note:

1. Application-side event timestamp.
2. Timestamp Loki indexes/queries.
3. Timezone and clock skew.
4. Ingest lag.
5. Deploy/request/trace ID for linking.

If a deploy marker is off by a few minutes, never manually drag it to align with the 5xx curve just to "look right."

### 15.3. Building Regions from Logs Requires Proper Schema

One request can emit many error lines; log line counts do not equal request counts and do not imply incident duration. An aggregated event source with reliable start/end is far better suited for regions.

## 16. Tempo Traces and Incident Milestones

Tempo stores **traces/spans**. Trace start and span duration describe **one observed request/transaction**, not the impact interval of the entire service.

Example:

```text
trace_id: t-1042
service: checkout
root start: 09:17:12.100 UTC
duration: 430 ms
status: error
```

You can link to open a trace while viewing an incident annotation, but:

- 430 ms is a **trace/span** duration, not a 50-minute outage.
- One sampled trace does not represent all requests.
- Span clocks can skew and spans can overlap.
- Tempo sampling/retention means not every request remains retrievable.
- An annotation can still exist after the trace expires past retention.

### 16.1. Matching the Right Time Granularity

| Source | Timestamp/Duration | Appropriate Annotation |
|---|---|---|
| Deploy event | Deploy start | Point |
| Deployment job | Job start/end | Region |
| HTTP 5xx metric | Samples by query step | Not an event by default |
| Log line | Event timestamp | Point if event is meaningful |
| Trace/span | Request/span start + duration | Can link/sample marker, not an outage region |
| Incident record | Confirmed impact start/end | Region |

### 16.2. Correlating Metrics/Logs/Traces in the Same Scope

When clicking an incident region:

1. Confirm service, environment, cluster, tenant.
2. Zoom the time range to exact start/end plus margin before/after.
3. Inspect Prometheus error ratio and RPS in Explore.
4. Search Loki event logs for the same service/time range.
5. If logs contain `trace_id`, open the trace in Tempo via an authorized data link.
6. Separate **evidence** from causal **hypotheses**.
7. If traces are missing, check sampling, retention, and permissions rather than concluding the system is healthy.

## 17. Annotations and Grafana Alerting: Not Synonymous

| Component | Purpose | Sends Notification Automatically? | Defines Impact Duration by Default? |
|---|---|---|---|
| Point annotation | Marks one milestone | No | No |
| Region annotation | Marks one interval | No | Interval supplied by source |
| Annotation query | Displays events on dashboard | No | Depends on data source |
| Grafana alert rule | Evaluates conditions and manages alert instances | Can route notifications | Not synonymous with user impact |
| Alert state history | Records alert transitions | Not a notification action | Reflects alert state |
| Silence/mute | Adjusts notifications per policy | Can suppress/block notifications | Does not fix incident |
| Incident record | Records impact/actions/recovery | Depends on system | Can hold confirmed duration |

### 17.1. Alert Firing Is a State Transition Point

A "CPU > 80%" alert flips OK → Firing at 09:12, yet users may not be impacted yet. It is solely the timestamp of an **alert state transition**.

Do not use Firing as the start of an incident region unless you have verified that the alert genuinely measures **user-facing impact**.

### 17.2. Alert Resolved Is Not Automatically Recovery Time

An alert has an evaluation interval, pending/recovery period, or missing data. Resolved time can be **later or earlier** than the actual confirmed end of impact. Incident regions must track the impact definition.

### 17.3. State History and Backend

Grafana provides **Alerting → History** to view state transition events. In some Grafana OSS/Enterprise setups, docs note **Loki alert state history** must be configured to use the History page/State history view. RBAC, retention, and backend setup can limit visibility.

If annotations lack alert transitions, it may be due to state history or built-in query configuration rather than the rule never firing.

### 17.4. Annotations Neither Trigger Nor Disable Alerting

Shading a red region sends no alert. Deleting a marker disables no alert rule. Silence/mute does not restore the service; it only affects notifications. To verify Alerting behavior, inspect rules, contact points, policies, and history directly.

## 18. Incident Timeline: Marking Accurately Without Speculating Cause

| Time | Event/Observation | Type |
|---|---|---|
| 09:10 | Deploy checkout v2.4.1 started | Point |
| 09:15 | User impact confirmed started | Point milestone + region start |
| 09:17 | Sample error Tempo trace | Sample link/point if needed |
| 09:20 | Rollout stopped | Point |
| 09:52 | Rollback started | Point |
| 10:03 | An alert transitioned to OK | Point |
| 10:05 | User impact confirmed resolved | Point milestone + region end |
| 09:15–10:05 | Incident impact | Region |

### 18.1. Four Timelines Can Differ

```text
Deploy:    start -------- end
Telemetry:    first 5xx ------- last 5xx
Impact:         confirmed start ------- confirmed recovery
Alert:             Firing ---------- Resolved
```

Timestamps across these four lines do not have to match. Do not equate deploy region length with impact region length, nor mechanically infer impact from alert firing duration.

### 18.2. Questions to Investigate

- Did error metrics rise before or after the deploy?
- Were there concurrent changes in the database, gateway, or config?
- Did Prometheus scrape targets continuously?
- Does Loki have error logs matching service/cluster and event time?
- Do Tempo traces match route/tenant and sampling policy?
- What did the rollback change? Was traffic mix before/after comparable?
- Was there an overlapping but unrelated maintenance region?

**Annotations are evidence of the timestamp of a recorded event, not conclusive proof of causation.**

## 19. Absolute Time, Timezones, and Overlapping Intervals

### 19.1. Record Explicit UTC or Offsets

```text
start = 2025-01-01T09:15:00Z
end   = 2025-01-01T10:05:00Z
```

`Z` means UTC. If a dashboard displays another timezone, clock numbers change but the **absolute instant stays the same**. Never add hours to a UTC timestamp just to "fix" it for a local screenshot.

### 19.2. Relative Ranges Do Not Reproduce Past Incidents

```text
from=now-1h
to=now
```

changes meaning depending on when it is opened. For audits/postmortems, use an **absolute range** and record incident ID and release ID.

### 19.3. Three Interval Intersection Cases

1. Region lies completely inside the dashboard range.
2. Region starts before but ends inside the range.
3. Region starts before and ends after the dashboard range.

All three may need to display. If one case disappears, inspect **time filtering/overlap logic** of the annotation data source instead of altering event timestamps.

### 19.4. Do Not Erase Ongoing Status

When no end exists yet:

- Record a start point with text `ONGOING`.
- Or use a source/visualization representing an open interval by clear convention.
- Never store `now` as if it were a real resolved event.
- Once impact end is finalized, update the source of truth per authorized process.

## 20. Dashboard Variables, Tag Filters, and Scope

Suppose dashboard variables:

```text
$service=checkout
$environment=production
$cluster=prod-a
```

If metric panels filter checkout while the annotation query pulls deploys for all services in production, on-call may see a payment deploy marker and misattribute cause.

### 20.1. Keeping Context Consistent

- Prometheus metric queries filter matching service/environment/cluster.
- Loki event queries use corresponding labels, e.g., `service_name`.
- Tempo trace searches use matching resource attributes.
- Annotation queries filter tags/fields matching dashboard variables.
- For Multi-value/All variables, document annotation scope clearly.

Grafana does not automatically know `service` in Prometheus matches `service_name` in Loki or `resource.service.name` in Tempo. Standard mapping rules are needed.

### 20.2. When Changing a Variable Leaves Old Markers Behind

Check:

1. Does the annotation query actually use `$service`?
2. Is the tag query scoped to organization or dashboard?
3. Is the annotation bound specifically to the current panel?
4. Are both built-in and custom queries fetching the same event?
5. Has the dashboard refreshed its annotation queries?
6. Do tag/label names follow different naming conventions?

Do not alter marker timestamps when the problem is a **filter**.

## 21. Troubleshooting: Missing, Mistimed, or Overly Dense Annotations

When points/regions do not render properly, inspect **by layer** instead of immediately editing timestamps or recreating annotations.

### 21.1. Investigation Flowchart

```mermaid
flowchart TD
    A["Annotation missing/malformed"] --> B{"Time picker covers/overlaps event?"}
    B -->|No| C["Set absolute range; check UTC, ms/seconds"]
    B -->|Yes| D{"Built-in/source query Enabled?"}
    D -->|No| E["Enable right query, check Save/reload"]
    D -->|Yes| F{"Source has valid event/time/timeEnd?"}
    F -->|No| G["Check API/SQL/PromQL/LogQL, RBAC, retention"]
    F -->|Yes| H{"Tag/variable/panel scope right?"}
    H -->|No| I["Fix service/env/cluster filter, panel assignment"]
    H -->|Yes| J{"Valid timeEnd and visual supports it?"}
    J -->|No| K["Fix schema/mapping, point vs region"]
    J -->|Yes| L["Check color/toggle/duplicates/density"]
    C --> M["Compare source data; Save and readback"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
```

### 21.2. Common Failure Matrix

| Symptom | Possible Cause | Priority Check |
|---|---|---|
| Point missing | Outside dashboard time range | Set absolute range around milestone |
| Region renders as point | Missing `timeEnd` or wrong mapping | Inspect event row/API payload |
| Region backwards | End before start | Check timestamps/UTC |
| Marker in 1970 | Sent epoch seconds instead of milliseconds | Check timestamp length, convert properly |
| Marker off by hours | Wrong timezone/local parsing | Check timestamp `Z`/offset |
| Maintenance region repeats weekly | Recurring Time regions schedule | Check Query type and timezone |
| Region only covers half frame | Region overlaps edge of time picker | Check real start/end |
| Overlapping region disappears | Filter only selects starts inside range | Check interval overlap |
| Too many vertical lines | Prometheus query returns every sample | Use event-oriented query/dedupe |
| Missing on Table/Stat | Panel does not share overlay support | Use Time series/supported panel |
| Only one panel shows annotation | `panelId`/Show in restriction | Check panel scope |
| Manual annotations lost after Save As | Dashboard UID/ID changed | Check built-in scope/tag query |
| Changing service still shows old deploys | Tags/annotation query ignores variable | Check service filter |
| Event appears twice | Built-in + custom query or API retry | Compare source/ID, deduplicate |
| Deleted marker still appears | Event comes from another source | Check source queries/retention |
| Viewer cannot see | Missing RBAC/data source query permission | Test with real account |
| Alert marker does not mean notification | History differs from routing | Check Alerting rule/policy |
| Incident end is `now` while unresolved | Source uses `now()` for temporary end | Mark ongoing explicitly, do not finalize end |
| Annotation exists but cannot open trace | Tempo retention/permissions/sampling | Check trace ID/tenant |
| Query disappears after dashboard deploy | Provisioning overwrote config | Review source-of-truth and readback |

### 21.3. Verifying with Explore and Query Inspector

**Explore** verifies raw underlying data:

- Did the Prometheus metric really rise at the marker time?
- Does the Loki query show a matching log event and what is its timestamp?
- Does Tempo have an accessible trace at that time?
- Are data source/tenant/service and time range right?

**Query inspector** reveals the actual query, interpolated macros/variables, responses/errors, and returned data where supported by the plugin. For dedicated annotation queries, you may need **Test annotation query** or source-query inspection per UI capability. Do not assume Inspect Data of a **metric panel** always holds raw annotation data, since annotations are a **separate overlay/query**.

### 21.4. Determining a Marker's Origin

Ask four questions:

1. Was the annotation created **manually in panel**, **via API**, or from an **annotation query**?
2. Is the source the **Grafana database** or an external data source?
3. Which query/Tag filter is displaying it?
4. Is the same event coming through both built-in and custom tag-based queries?

Knowing the source before editing prevents accidentally deleting an audit annotation.

## 22. Security, Permissions, and Annotation Lifecycle

### 22.1. Access Permissions

Depending on version/edition, Grafana supports permissions such as `annotations:create`, `annotations:read`, and `annotations:write`, combined with dashboard/folder/organization scope. Use properly scoped service accounts or users.

Never use admin credentials to turn a read-only request into annotation creation/modification/deletion.

### 22.2. Annotations Can Expose Operational Information

Text/tags may contain:

- Customer/tenant names.
- Internal ticket IDs or URLs.
- Runbook paths.
- Service names and production regions.
- Log snippets containing sensitive data.

Do not put API keys, access tokens, passwords, cookies, or sensitive PII in annotations or data links. For external sharing, heed the warning that **tag-based queries can expose annotations from other dashboards in the same organization**.

### 22.3. Provisioning and Backup

- Dashboard JSON stores query/toggle definitions.
- Manual/API annotations typically live in the Grafana database, not automatically inside dashboard JSON.
- External event annotations depend on source data retention.
- Save As/new UIDs may not carry over annotations from the source dashboard.
- After provisioning, check UIDs, query configuration, and marker visibility.
- When backups/migrations are needed, follow supported backup/API mechanisms and org policies.

### 22.4. Do Not Equate Visible Data with Existing Underlying Data

If logs/traces have expired past retention while the annotation record remains, the marker can still appear. Conversely, an external annotation query may return no events due to retention while metric panels still hold data.

An investigation record should document **source, event ID, time, tags, references, and retention caveats**, rather than relying on links remaining open forever.

## 23. Lab: Points, Regions, and Recurring Time Regions

### Lab Prerequisites

You need Grafana with edit permission on a **test** dashboard, a valid Time series panel, and a viewable data source. Prometheus is the metric example; PostgreSQL/Loki/Tempo are optional extensions if connected.

Never create real incidents or production impacts just to practice. Mark all illustrative data `lab`.

### Part A — Initialize Dashboard

1. Create/open a test dashboard.
2. Include at least one Time series panel with Time and a valid numeric field.
3. Save dashboard, reload.
4. Open **Annotations & Alerts (Built-in)** and confirm Enabled.
5. Set a fixed **absolute time range**.
6. Record dashboard UID, timezone, data source, and operator role.
7. Do not assume other panels automatically support annotations.

### Part B — Point Annotation

1. On Time series, hold Ctrl/Cmd + click.
2. Create annotation `[LAB DEPLOY] checkout v-test started`.
3. Add tags `lab`, `deploy`, `checkout`.
4. Save and hover the marker.
5. Record the exact time Grafana stored/displayed.
6. Also try clicking a data point to add an annotation via tooltip.
7. Shift the time range so the marker falls outside, then bring it back.
8. Explain why a hidden marker **does not mean deleted**.

### Part C — Region Annotation

1. On the same panel, hold Ctrl/Cmd and drag across a 10-minute window.
2. Create region `[LAB INCIDENT] Elevated 5xx impact window`.
3. Add tags `lab`, `incident`, `checkout`.
4. Save and inspect start/end and duration in tooltip/source.
5. Add a `rollback started` point **inside the region**.
6. Compare three timestamps: impact start, rollback, impact end.
7. Explain why the rollback point does not shorten the region.
8. Never label the lab region a real production incident.

### Part D — Recurring Time Regions

1. Create a **Time regions** annotation query if supported by the UI.
2. Set a weekday schedule 09:00–10:00 UTC in the lab dashboard.
3. View multiple days to see the **repeating** region.
4. Compare against a manual incident region that appears only once.
5. Disable the recurring annotation query and re-enable it.
6. Try another timezone if permitted, noting display changes.
7. Explain why a schedule does not confirm actual maintenance occurred.

### Part E — Table-Source Annotation Query

1. If PostgreSQL or a compatible table annotation source is available, prepare three lab events.
2. Return fields `time`, `timeend`, `text`, `tags`.
3. Test two points with null end and one region with `end > start`.
4. Test a region starting **before the time range** and ending inside the time range.
5. Compare filtering only start vs. using **overlap**.
6. Verify results on the panel and via Test annotation query.
7. If the data source is unavailable, mark **NOT TESTED** without fabricating results.

### Part F — Prometheus Annotation Density

1. If Prometheus is available, test lab query:
   ```promql
   up{job="checkout"}
   ```
2. Observe marker count with many samples.
3. Try filtered query:
   ```promql
   up{job="checkout"} == 0
   ```
4. Explain why multiple 0 samples during downtime still create many markers.
5. Try an appropriate Min step in lab and record limitations.
6. Disable/delete the noisy lab query after observing.
7. Never call the first marker incident start without impact evidence.

### Part G — Alerting and Correlation

1. Locate an **alert state transition** your account is allowed to view.
2. Record state, timestamp, source.
3. Distinguish Firing time from confirmed impact start.
4. Distinguish Resolved from confirmed impact end.
5. Use Explore Prometheus to view metrics before/during/after the region.
6. If Loki is available, cross-check log event times for the same service/environment.
7. If Tempo is available, inspect a sample trace and note sampling/retention.
8. Record causal hypotheses separately with supporting evidence.
9. Never create real alert rules/notifications just to add annotations.

### Part H — Save/Readback

1. Save dashboard, reload, verify points/regions at exact times.
2. Check built-in annotation query Enabled.
3. Toggle an annotation query off/on to test storage vs. display.
4. Change service/environment variables if present.
5. Verify Viewer permissions.
6. If using provisioning/GitOps, verify dashboard config after deploy.
7. Check safety of tags/text when sharing dashboards.
8. Mark NOT TESTED for steps lacking data sources/permissions.

### Acceptance Sheet

| Code | Completion Criterion |
|---|---|
| **AC-01** | Accurately defines point and region |
| **AC-02** | Creates point via Ctrl/Cmd + click |
| **AC-03** | Creates region via Ctrl/Cmd + drag |
| **AC-04** | Verifies duration from confirmed start/end |
| **AC-05** | Does not call a deploy point the deploy duration |
| **AC-06** | Does not call alert Firing confirmed impact start without evidence |
| **AC-07** | Distinguishes one-off regions from recurring Time regions |
| **AC-08** | Explains `time`, `timeEnd`, and epoch milliseconds |
| **AC-09** | Detects seconds/milliseconds/timezone errors |
| **AC-10** | Verifies built-in query, Save, and reload |
| **AC-11** | Recognizes SQL annotation schema time/timeend/text/tags |
| **AC-12** | Filters interval overlap accurately against time picker |
| **AC-13** | Recognizes marker-flood risk from continuous Prometheus queries |
| **AC-14** | Queries tags/variables accurately for service/environment |
| **AC-15** | Distinguishes annotation, alert rule, history, and notification |
| **AC-16** | Uses Explore/Query inspector to confirm source |
| **AC-17** | Does not finalize end for ongoing incidents lacking evidence |
| **AC-18** | Avoids exposing sensitive data in annotations/external share |
| **AC-19** | Save/reload/provisioning and Viewer permissions verified |
| **AC-20** | Documented report of timestamps, source, text/tags, point/region output |

## 24. Operational Pre-Handoff Checklist

- [ ] Identified the investigative question the annotation supports.
- [ ] Points are for milestones; regions have verified start/end.
- [ ] No fabricated end timestamp on ongoing incidents.
- [ ] Recurring maintenance bands are not confused with executed events.
- [ ] UTC/local timezone and epoch units are explicit.
- [ ] Dashboard time range is wide enough to show the event.
- [ ] Query interval accepts regions overlapping the viewport.
- [ ] Dashboard Saved and built-in annotation query Enabled if using manual entries.
- [ ] Annotations are not misfiltered by tag/variable/panel scope.
- [ ] Text/tags include relevant service/environment/incident/change ID.
- [ ] No tokens, secrets, sensitive PII, or unauthorized links.
- [ ] Prometheus annotation queries do not flood the dashboard with markers.
- [ ] No duplicate events from built-in + custom queries/API retries.
- [ ] Colors, tags, and descriptions are distinguishable in the UI.
- [ ] Alert state transitions are not confused with user impact start/end.
- [ ] Temporal coincidence is not treated as causal proof.
- [ ] Links to metrics/logs/traces preserve service/tenant/time range.
- [ ] Trace sampling/retention caveats recorded when used as evidence.
- [ ] RBAC and external sharing reviewed.
- [ ] Dashboard Save/reload and provisioning read back verified.
- [ ] Authoritative source exists for start/end of critical events.

## 25. Self-Check Questions

1. When should you use a point annotation instead of a region?
2. Does a deployment starting at 09:10 prove the deploy finished immediately at that time?
3. How many minutes does an incident from 09:15–10:05 last?
4. Why must a deploy marker not automatically be treated as impact start?
5. How does Ctrl/Cmd + click differ from Ctrl/Cmd + drag?
6. Why must you Save and reload a dashboard before creating manual annotations?
7. Does disabling the built-in annotation query delete manual annotations?
8. What role does `timeEnd` play in a region?
9. Where do markers land if epoch seconds are sent instead of milliseconds?
10. Why should timezone be recorded instead of shifting UTC to match a local screenshot?
11. Does a recurring Time region prove maintenance actually ran?
12. Why can a query filtering only event start drop a region overlapping the viewport?
13. Why is a null `event_end` insufficient to conclude the event is a point?
14. Why can Prometheus query `up` fill a dashboard with markers?
15. Does `up == 0` create a single marker for an outage?
16. Why does a LogQL log event not automatically provide a rollout end time?
17. Can a 430 ms span duration be called a 50-minute outage?
18. How do Alert Firing and incident impact start differ?
19. Does Alert Resolved necessarily coincide with confirmed impact end?
20. Does a red annotation automatically send notifications?
21. How does Match all tag filtering differ from Match any?
22. If `checkout` is selected yet `payment` deploys appear, what should you check?
23. Does a Save As copy always carry over manual annotations from the original dashboard?
24. Why must legacy and new APIs be checked against the Grafana version before use?
25. Does a region stored in the Grafana DB automatically appear in an exported dashboard JSON?
26. Why might a Viewer see metrics but not annotations?
27. Why do externally shared dashboards using tag queries risk metadata leakage?
28. Can a relative time picker reliably reproduce last week's incident?
29. When a marker fails to align with a 5xx spike, what bugs do Explore and Query inspector help uncover?
30. What is the minimum condition to conclude an annotation region represents reliable impact duration?

## Takeaways

**Point annotations** record an event at one timestamp. **Region annotations** record an activity or state with reliable start/end timestamps. Also separate **recurring Time regions** from regions describing real incidents, and separate **alert state transitions** from confirmed user impact.

Grafana can store/display annotations via manual built-in queries, APIs, and annotation queries from Prometheus, Loki, PostgreSQL, or compatible sources. Always verify **timestamp format, `timeEnd`, time range, labels, tags, permissions, and panel type**. Markers/alert states do not prove causation, do not fix metrics, and do not send notifications.

A reliable workflow is **record events accurately → pick point/region by meaning → verify timestamp/source → display/filter accurately → correlate Prometheus/Loki/Tempo → Save/readback**. That way, operations teams read the **progression** of an incident instead of staring at colored lines and guessing.

## References

- [Grafana Docs — Annotate visualizations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/): manual points/regions, built-in queries, tag filters, recurring Time regions, and external sharing warning.
- [Grafana Docs — Annotations HTTP API (legacy)](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/annotations/): legacy endpoints, `time`, `timeEnd`, dashboardUID, tags, and RBAC.
- [Grafana Docs — New Annotations HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/annotations/): annotation resource structure and version/alpha API notes.
- [Grafana Docs — PostgreSQL annotations](https://grafana.com/docs/grafana/latest/datasources/postgres/annotations/): `time`, `timeend`, `text`, `tags` columns for points/regions.
- [Grafana Docs — PostgreSQL query editor](https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/): `$__timeFrom()` and `$__timeTo()` macros for interval checks.
- [Grafana Docs — Prometheus annotations](https://grafana.com/docs/grafana/latest/datasources/prometheus/annotations/): range queries, per-sample markers, Min step, and field mappings.
- [Grafana Docs — View alert state history](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-alert-state-history/): alert states and state-history backend dependencies.
- [Grafana Docs — Annotations list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/annotations/): annotation listing, metadata, and panel/dashboard navigation.
