# Querying Annotations from Data Sources and Filtering by Tags

## Lesson Objectives

At 14:05, the HTTP 5xx error rate of `checkout-api` spiked sharply. On Grafana Time series, the on-call engineer sees a vertical line annotated **"Deploy checkout-api v2.14.0"** a few minutes before errors rose. This annotation was fetched from a deployment events table via an **annotation query**, rather than drawn by hand on the chart.

However, the same dashboard could display hundreds of deployments across all services and environments if the annotation query or label filter is wrong. A vertical line reading "Deploy payment-api staging" could appear next to the checkout-api production chart and send operations down the wrong path. Furthermore, if an annotation is generated from a continuous metric rather than **events with specific timestamps**, Grafana may draw many markers for the same alert state.

Therefore, the skill to learn is not just "enabling annotations," but **fetching events from the right source, normalizing timestamp/text/tags, filtering the exact target, and ensuring annotations preserve event semantics**.

This lesson belongs to the **Annotations and Alerts** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning when analyzing system incidents.

After this lesson, you will be able to:

1. Distinguish **manual annotations**, **annotations stored in Grafana**, **annotations queried from data sources**, and **alerts/alert states**.
2. Describe an event schema: **time, timeEnd, text, tags**, source, scope, and identifier.
3. Create dashboard annotation queries when supported by the data source and Grafana version, rather than confusing them with panel queries.
4. Filter annotations by **tags** on Grafana sources and by **labels/fields** on Prometheus, Loki, and SQL sources.
5. Safely use dashboard variables `environment`, `service`, and `region` when filtering events.
6. Distinguish **AND/OR** filtering with tags from backend query-expression filtering.
7. Use SQL to fetch deployments/incidents; use Loki to find event logs; understand limits when creating markers from Prometheus metrics or alert states.
8. Distinguish **points in time** and **time regions**, handle timezones, retention, late arrivals, and events crossing time-range boundaries.
9. Diagnose "missing," "too many," "wrong service," "duplicate marker," and "time-shifted" annotations.
10. Design maintainable event data, access permissions, drill-down links, tests, and provisioning.

> **Principle:** Annotations provide **temporal context for investigation**, and do not prove causation on their own. A deployment appearing before a spike is a **hypothesis worth checking**, not conclusive proof that the deployment caused the spike.

---

## 1. What Is an Annotation, and What Is It Not?

In Grafana, an **annotation** is typically a marker or shaded region on the time axis, accompanied by text and metadata describing an event. Examples:

- Start or end of a version deployment.
- Reverse proxy configuration change.
- Start/completion of a database migration.
- Scheduled maintenance window.
- Start and end of an incident.
- Alert state transitions from an appropriate event/history source.
- A significant business event recorded with an explicit timestamp.

### 1.1. Visualizing an Incident with Annotations

```text
Error ratio
  12%  |                          /\        /\
       |                         /  \______/  \
   5%  |                 _______/              \__
       |
   0%  +----|--------------|------------------------- Time
            |              |
          Deploy         Rollback
          v2.14.0        v2.13.8
            13:58          14:17

Seeing markers ≠ confirmed root cause.
```

Annotations help viewers quickly locate the right **point to inspect** in metrics, then open Loki logs/Tempo traces to collect detailed evidence.

### 1.2. Distinguishing Annotations from Related Components

| Component | Role | What Must Not Be Inferred |
| --- | --- | --- |
| **Annotation** | Marks an event or interval on a dashboard | Not automatically an alert, does not prove causation |
| **Panel query** | Queries metrics/logs/traces to plot or display | Does not create annotations by default |
| **Annotation query** | Queries events from a source to draw markers/regions | Not necessarily the sole source of telemetry |
| **Alert rule** | Evaluates conditions to determine alert state | Not synonymous with a chart marker |
| **Notification policy** | Routes alerts to people/channels per config | Not created simply by adding annotations |
| **Alert state history** | Stores/queries state changes if configured | Not an arbitrary `ALERTS` metric series |
| **Data link** | Opens target dashboard/Explore/runbook in context | Does not turn an annotation into root-cause proof |

### 1.3. Points and Time Regions

**Point annotation:** Has a single timestamp, e.g., 13:58:30 UTC when deployment started.

**Region annotation:** Has a **start** and **end** timestamp, e.g., maintenance from 13:00 to 13:30 UTC.

If a source knows `started_at` without `ended_at` yet, do not automatically stretch a region up to `now` and treat it as completed maintenance duration. Define an **open-event** convention or create only a point until the source confirms completion.

### 1.4. Annotations Are Not Telemetry Health

Having no annotations for 15 minutes **does not mean no deployments happened** if the event pipeline broke, tags were misfiltered, or the data source is unreachable. Similarly, a "deploy success" marker does not prove the service is healthy after deploying. Check metrics/logs/traces and the event source separately.

---

## 2. Three Annotation Sources to Distinguish

### 2.1. Annotations Created/Stored in Grafana

Grafana has a built-in annotation system allowing markers/tags to be stored according to configuration and granted permissions. Depending on version and workflow, users can create annotations manually or via API, with text/tags/time and dashboard/panel associations.

A dashboard can have an annotation query using the **Grafana built-in annotation source** to retrieve stored annotations. The **Tags** filter on this source typically applies to **annotation tags**, not Prometheus metric labels.

Example metadata:

```text
time: 2026-12-08T06:58:00Z
text: "Deploy checkout-api v2.14.0"
tags:
  - deploy
  - env:prod
  - service:checkout-api
  - team:checkout
```

Tags `env:prod` and `service:checkout-api` are **agreed string conventions**. Grafana does not interpret `:` as PromQL syntax; that meaning is defined by team convention.

### 2.2. Annotations Queried Directly from a Data Source

Some Grafana data source plugins support **annotation queries** returning events from SQL, logs, or other data. Those sources may let you specify time/text/tags fields or use a dedicated query type.

Exact capabilities depend on:

- Grafana version/edition.
- Data source plugin.
- Annotation query editor.
- Query response format.
- Query permissions and data schema.

**Do not assume every data source has identical annotation query support**. Being able to run SQL/LogQL in Explore does not guarantee the current plugin renders it as annotations without the right adapter/schema.

### 2.3. Annotations Reflecting Alert State

Some workflows/versions provide a source or feature to surface **alert state** on dashboards. Distinguish:

- **Event "alert entered firing at 14:05"**: a single state transition milestone.
- **Metric "alert is firing = 1" every 30 seconds**: many samples while the alert remains active.
- **Notification to Slack/PagerDuty**: a message delivery action, distinct from both data forms above.

Using a continuous series like `ALERTS{alertstate="firing"}` to draw markers can create **repeated markers throughout the same firing period**. To mark exact fired/resolved timestamps, use a proper **state-transition history or event log** source.

---

## 3. Data Flow from Event to Marker

```mermaid
flowchart TD
  A["Event source<br/>CI/CD, incident DB, logs, alert history"] --> B["Store/ingest event<br/>ID, timestamp, scope"]
  B --> C["Grafana annotation query<br/>time range + selectors/labels"]
  C --> D["Map results<br/>time, timeEnd?, text, tags?"]
  D --> E["Filters<br/>tags / dashboard variables / permissions"]
  E --> F["Render marker or region<br/>on Time series dashboard"]
  F --> G["User opens annotation<br/>reads text, tags, and link"]
  G --> H["Correlate metrics, Loki, Tempo,<br/>deploy/incident records"]

  C -.-> I["Explore / query test"]
  D -.-> J["Verify schema and timestamps"]
  E -.-> K["Check if filters dropped everything?"]
```

Any stage can prevent a marker from appearing. **A successful query with zero matching events** differs from a **403 query error** or a **marker outside the time range**.

### 3.1. Minimum Event Contract

| Field | Meaning | Example | Note |
| --- | --- | --- | --- |
| `event_id` | Unique identifier | `deploy-9f31` | Used for dedup; Grafana does not always store this by default |
| `time` | Point/start timestamp | `2026-12-08T06:58:00Z` | Timestamp with explicit timezone |
| `timeEnd` | Region end, if any | `2026-12-08T07:03:00Z` | Use only when the event has reliable duration |
| `text` | Human-readable description | `Deploy checkout-api v2.14.0` | No secrets or sensitive data |
| `tags` | Group/target/filter | `deploy,env:prod,service:checkout-api` | Stable convention, plugin parses cleanly |
| `service` | Actual service | `checkout-api` | May be a source column/label, not necessarily an annotation tag |
| `environment` | Scope | `prod` | Never mix staging with prod |
| `source` | Event-producing system | `ci-cd` | Helps evaluate reliability |
| `url` | Drill-down | Build/ticket link | Needs permissions, encoding, and time context |

**Not every plugin uses all of these fields automatically.** This is an event content design model; required fields and naming for annotation queries must follow the documentation of the plugin in use.

### 3.2. Source of `text` Differs from Source of `tags`

For example, a SQL query returns `text` containing "deploy checkout-api" without a `tags` field. An annotation filter for tag `service:checkout-api` **will not necessarily** match this event, because words in `text` do not automatically become annotation tags.

To filter by service, you must:

- Return properly formatted `tags` from the query, **or**
- Filter with `WHERE service = ...` at the source,
- Or use label/field filters supported by the plugin's annotation query.

---

## 4. Sample Dataset for Understanding Filtering

Suppose a deployment source contains five events:

| UTC Time | Environment | Service | Kind | Text |
| --- | --- | --- | --- | --- |
| 06:58 | prod | checkout-api | deploy | Deploy v2.14.0 |
| 07:01 | staging | checkout-api | deploy | Deploy v2.15.0-rc |
| 07:06 | prod | payment-api | deploy | Deploy v1.44.2 |
| 07:12 | prod | checkout-api | config | Increase timeout |
| 07:21 | prod | checkout-api | rollback | Rollback v2.13.8 |

Illustrative tags:

```text
Event #1: kind:deploy,   env:prod,    service:checkout-api
Event #2: kind:deploy,   env:staging, service:checkout-api
Event #3: kind:deploy,   env:prod,    service:payment-api
Event #4: kind:config,   env:prod,    service:checkout-api
Event #5: kind:rollback, env:prod,    service:checkout-api
```

### 4.1. Filtering `env:prod` AND `service:checkout-api`

Expected: **events #1, #4, #5**—no staging, no payment-api.

### 4.2. Filtering `kind:deploy` AND `env:prod`

Expected: **events #1 and #3**—all prod deployments, regardless of service.

### 4.3. Filtering `kind:deploy` OR `kind:rollback`

Expected: **events #1, #2, #3, #5** if the scope includes both prod and staging.

### 4.4. Filtering `kind:deploy` AND `env:prod` AND `service:checkout-api`

Expected: **only event #1**.

**Note:** How a UI presents "match any"/"match all" may vary by Grafana version and source type; always test against a known dataset like the above instead of guessing whether a Tags box applies AND or OR.

---

## 5. Configuring an Annotation Query in a Dashboard

Item names and navigation may vary by Grafana version and dashboard type, but the main workflow is usually as follows.

1. Open the dashboard where annotations should overlay Time series.
2. Go to **Dashboard settings → Annotations** or the **Annotations** area of your dashboard editor.
3. Review the built-in **Grafana annotations** query if present on the dashboard.
4. Click **Add annotation query** when pulling from another data source.
5. Choose **Data source**: Grafana built-in, PostgreSQL, Loki, Prometheus, or a plugin that actually supports annotation queries.
6. Give it a meaningful name, e.g., `Deployments — prod/checkout`.
7. Enter the query or filters for the source.
8. If using SQL, ensure query output includes **time** and **text/tags/timeEnd** fields matching the adapter format.
9. Verify time range/variables interpolate properly.
10. Enable the query and choose a marker color if available.
11. Widen the time range to cover a known event; confirm the marker or region appears.
12. Click the annotation to check text, tags, timestamps, and links.
13. Test filtering a single service and multiple services; compare against source data.
14. Save the dashboard and re-test using an actual viewer role.

**Tip:** Before concluding "Grafana won't draw annotations," create a test dataset/event whose timestamp is definitely inside an **absolute time range**. Many issues stem from time windows or timezones rather than rendering bugs.

### 5.1. Annotation Query Configuration Is Not a Panel Query

Annotation queries can be managed at the **dashboard level**. A panel query returning metrics does not create annotations just because both use Prometheus.

When debugging:

- Check the dashboard's annotation settings.
- Check the source and query used for annotations.
- Check series/panel queries separately.
- Do not assume Query inspector on a metric panel always shows every annotation request; depending on version, test the equivalent query in Explore or the appropriate query editor.

### 5.2. Which Panels Display Markers?

Whether annotations appear on all time-axis panels or specific visualizations depends on the dashboard and plugin. Do not assume annotations render identically across **Table, Stat, Logs, and Time series**. If one panel lacks markers, check a Time series in the same dashboard and the annotation query settings.

---

## 6. Fetching Annotations from Grafana Built-In and Filtering by Tags

When the source is **Grafana annotations**, a stored annotation can include:

- Point timestamp.
- Region end timestamp if created as a range.
- Text.
- **Tags**: list of strings.
- Dashboard/panel context if scoped accordingly.
- Other metadata per API/version.

A dashboard annotation query may offer options like **Tags** and **Match any** or equivalent, depending on version.

### 6.1. Match All vs. Match Any

Suppose an event has:

```text
tags = ["deploy", "env:prod", "service:checkout-api"]
```

Filter **Tags = deploy, env:prod**:

- **Match all**: selects only annotations having **both** tags.
- **Match any**: selects annotations having **at least one** tag.

If Match any is enabled when the dashboard needs "production deployments only," results may include:

- Staging deployments (because they have tag `deploy`).
- Prod maintenance (because it has tag `env:prod`).
- Prod deployments (because they have both).

Thus, **Match any widens the result set** and should not be treated as equivalent to AND filtering.

### 6.2. Tags Are Not Full-Text Search

Searching for text containing "checkout-api" **is not the same** as filtering by tag `service:checkout-api`. An annotation might have text "Deployed checkout-api" while its tags contain only `deploy`; a service tag filter will not find it automatically.

Design exporters/processes to generate accurate tags from the start.

### 6.3. Dashboard Annotations vs. Global Annotations

Depending on settings and version, annotations stored in Grafana can bind to a dashboard/panel or exist globally/queryable across dashboards by tags. Do not assume:

- An annotation created on dashboard A automatically appears on dashboard B.
- Any annotation in Grafana is inherently global.
- Tag `env:prod` is enough to cross dashboard scopes.
- Users have identical view/create/edit permissions across all dashboards.

Verify the **built-in query scope** and actual permissions. A valid filter with the wrong scope still returns empty.

### 6.4. Keep a Consistent Tag Vocabulary

For example, standardize one scheme:

```text
kind:deploy
kind:rollback
kind:config
env:prod
env:staging
service:checkout-api
region:ap-southeast-1
team:checkout
source:ci
```

Avoid letting the same concept appear in multiple forms:

```text
prod
Prod
production
environment=prod
env:prod
```

If variants coexist, event producers will not know which to emit and dashboard filters will miss markers. Define a canonical value table and test consistency.

---

## 7. Distinguishing Annotation Tags from Prometheus/Loki Labels

Annotation **tags** and telemetry **labels** may carry the same concept `service`, yet **they are not the same data field**.

| Property | Annotation Tags | Metric/Log Labels |
| --- | --- | --- |
| Where it lives | Annotation/event metadata | Series/stream metadata |
| Example | `service:checkout-api` | `service="checkout-api"` |
| How filtered | Tags/Match any or adapter | PromQL/LogQL label matchers |
| Role | Organize/filter events | Identify telemetry and select series/log streams |
| Stability | Defined by event schema convention | Defined by instrumentation/relabeling |
| Auto-synced? | **No** | **No** |

### 7.1. Same Service, Two Different Filters

Prometheus query:

```promql
rate(http_requests_total{
  environment="prod",
  service="checkout-api"
}[5m])
```

Grafana annotation tags:

```text
env:prod
service:checkout-api
kind:deploy
```

Even though both refer to prod checkout-api, the two systems use **different syntax, evaluation engines, and scopes**. Never type `service="checkout-api"` verbatim into the Tags box assuming it matches `service:checkout-api`.

### 7.2. SQL Columns Are Not Automatically Annotation Tags

A SQL table has columns:

```text
environment = "prod"
service     = "checkout-api"
```

They do not automatically become Grafana annotation tags if the query/plugin expects a column named `tags` or explicit mapping. Two options exist:

- **Filter in SQL:** `WHERE environment = 'prod' AND service = 'checkout-api'`.
- **Emit tags:** return a `tags` field formatted as the plugin requires, if users should view/filter tags at the annotation layer.

Depending on use case, combine both: SQL filters narrow large datasets, while tags assist viewing/selection in the UI.

### 7.3. Never Use Tags as a Substitute for Security

If events contain sensitive data across tenants, picking `env:prod` in the UI **is not an authorization mechanism**. The backend must return only records the user is permitted to read. Tags are metadata for navigation and filtering, not an authorization boundary.

---

## 8. Complete Example: PostgreSQL as a Deployment Annotation Source

This is a well-defined scenario because deployments are **discrete events** with concrete timestamps and versions.

### 8.1. Hypothetical Source Schema

A `deployment_events` table:

| Column | Type | Meaning |
| --- | --- | --- |
| `event_id` | text | Unique ID |
| `started_at` | timestamptz | Deployment start |
| `finished_at` | timestamptz nullable | Actual finish |
| `environment` | text | prod/staging |
| `service` | text | checkout-api/payment-api |
| `region` | text | Region |
| `version` | text | Release identifier |
| `event_type` | text | deploy/rollback |
| `result` | text | success/failure/in_progress |
| `pipeline_url` | text | CI/CD link |
| `team` | text | Owning team |

These columns are a **hypothetical lesson design**; Grafana does not create this table automatically.

### 8.2. Query for Point Annotations

PostgreSQL example:

```sql
SELECT
  started_at AS "time",
  CONCAT(
    UPPER(event_type), ' ',
    service, ' ',
    version,
    ' [', environment, '/', region, '] ',
    result
  ) AS "text",
  CONCAT_WS(
    ',',
    'kind:' || event_type,
    'env:' || environment,
    'service:' || service,
    'region:' || region,
    'team:' || team
  ) AS "tags"
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment IN (${environment:sqlstring})
  AND service IN (${service:sqlstring})
ORDER BY started_at;
```

**Explanation:**

- `started_at` provides the event timestamp.
- Alias `time` is commonly used in SQL data source annotation query results; verify actual plugin format.
- `text` is the hover/click content helping on-call understand the event.
- `tags` in this example is a **comma-separated tag string**, a form commonly supported by SQL annotation adapters; check the docs for your deployed plugin/version.
- `$__timeFilter(started_at)` limits to the dashboard range.
- `${environment:sqlstring}` and `${service:sqlstring}` illustrate SQL formatting for potentially multi-select dashboard variables; ensure SQL interpolation and `All` handling match the contract.
- The query only fetches events whose **`started_at` falls inside the range**, excluding regions that started before the window and are still ongoing.

**Important:** Column names `time`, `text`, `tags` and SQL annotation query mapping differ from regular Table queries in some plugins. Do not just copy-paste and assume it works across every Grafana version. Test in the **annotation query editor** and inspect sample output on your actual PostgreSQL data source.

### 8.3. Filtering Multiple Dimensions Directly in SQL

Suppose you want only prod deployments of `checkout-api`:

```sql
SELECT
  started_at AS "time",
  CONCAT('Deploy ', version, ' — ', result) AS "text",
  CONCAT_WS(',', 'kind:deploy', 'env:prod', 'service:checkout-api') AS "tags"
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment = 'prod'
  AND service = 'checkout-api'
  AND event_type = 'deploy'
ORDER BY started_at;
```

This is transparent: **filtering by structured fields in the database**, independent of words inside annotation text.

### 8.4. Point or Region?

If each deployment has a start and end and you want to plot execution duration:

```sql
SELECT
  started_at AS "time",
  CASE
    WHEN finished_at > started_at THEN finished_at
    ELSE NULL
  END AS "timeend",
  CONCAT(event_type, ' ', service, ' ', version) AS "text",
  CONCAT_WS(
    ',',
    'kind:' || event_type,
    'env:' || environment,
    'service:' || service
  ) AS "tags"
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment = 'prod'
ORDER BY started_at;
```

**Check:** Does the adapter/plugin expect `timeend` or another name? Does the end field need epoch milliseconds or timestamp? Expect shaded regions only when the schema supports it. Otherwise, emit a point at `started_at` and place finish details in text/link.

### 8.5. Events Spanning Time-Range Boundaries

A region annotation has:

```text
started_at  = 09:50
finished_at = 10:20
dashboard   = 10:00–10:10
```

Query `WHERE $__timeFilter(started_at)` **skips** the event because `start=09:50` lies outside the range, even though deployment was running during the window.

Use an **overlap** query policy:

\[
\text{event.start} \leq \text{range.end}
\quad\land\quad
\text{event.end} \geq \text{range.start}
\]

With PostgreSQL and plugin-supported Grafana macros, an expression can be:

```sql
SELECT
  started_at AS "time",
  finished_at AS "timeend",
  CONCAT('Maintenance ', service) AS "text",
  CONCAT_WS(',', 'kind:maintenance', 'service:' || service) AS "tags"
FROM maintenance_windows
WHERE started_at <= $__timeTo()
  AND finished_at >= $__timeFrom()
  AND finished_at IS NOT NULL;
```

This example covers **closed regions**. Open events (`finished_at IS NULL`) need an explicit policy and must not implicitly be treated as finished. Verify `$__timeFrom()` and `$__timeTo()` on your actual SQL data source. The region renderer must support **overlapping regions** when start is off-screen; avoid assuming a returned row automatically draws correctly.

### 8.6. SQL Is Not the Only Place to Define Tags

If CI/CD records events with standard tags, they may be stored as an array/JSON depending on schema. When exporting for a specific Grafana plugin, transform into the exact field format the adapter requires. **Do not assume a JSON array of tags automatically parses like comma-separated text**.

---

## 9. Query Variables: Keeping Annotations Scoped with Metric Panels

Dashboard has:

```text
environment = prod
service     = checkout-api
region      = ap-southeast-1
time range  = Last 1 hour
```

The Prometheus metric query and SQL annotation query must share scope **if the goal is to mark deploys affecting the exact metric being viewed**.

### 9.1. Chained Variables and Multi-Select

A `service` variable filtered by `environment` can change its selectable values. When users pick `All` or multiple services:

- Metric queries may use `service=~"${service:regex}"`.
- SQL queries often use `service IN (${service:sqlstring})`.
- Built-in Grafana Tags annotations may not directly support the same multi-value logic as SQL/PromQL.

Do not transfer syntax from one query type to another without verifying. Specifically, `:regex` works for PromQL label matchers but is **not** a SQL quoted string list.

### 9.2. Custom All Value

If a dashboard variable has `All` mapped to a **custom all value** like `.*`:

- In PromQL, `=~".*"` matches multiple label values.
- In SQL, `IN ('.*')` **does not mean** "all services."
- In annotation tag filters, `.*` may be treated as a **literal tag** rather than regex.

Build a dedicated branch/query for `All` per dashboard policy, or use a valid plugin interpolation format. Inspect the interpolated query text rather than only looking at the dropdown.

### 9.3. Keep Environment Explicit

A common misleading bug:

- Metric panel: `environment="prod"`.
- Annotation query: no environment filter.
- Staging deploy marker appears next to a prod spike.

Therefore, every annotation should display or carry an **env** tag; better yet, filter the right environment at the source.

### 9.4. Do Not Infer Service from Annotation Text

Text "checkout-api deployment" is human-written description. To filter accurately by service, use a structured `service` field or standardized `service:checkout-api` tag.

---

## 10. Loki: Fetching Event Annotations from Structured Logs

An application or CI pipeline can write **deployment events** to Loki with stream labels and JSON payloads.

### 10.1. Sample Log Event

```json
{
  "event_time": "2026-12-08T06:58:00Z",
  "event_type": "deploy",
  "environment": "prod",
  "service": "checkout-api",
  "version": "v2.14.0",
  "result": "success",
  "event_id": "deploy-9f31"
}
```

Loki stream labels might include:

```text
{job="deployment-events",environment="prod",source="ci"}
```

In this case:

- `environment` is in the stream label (if configured by the pipeline).
- `service`/`event_type` may reside only inside the JSON body.
- `event_id` should be retained to detect duplicate events if needed.

### 10.2. LogQL Filtering Events

```logql
{job="deployment-events",environment="prod"}
| json
| event_type="deploy"
| service="checkout-api"
```

With Loki/LogQL supporting JSON parsing and label filters, this query finds lines whose parsed fields match the conditions.

**Not every query automatically turns into annotations.** The plugin annotation adapter must also know which **timestamp**, **text**, and metadata to use. Test inside the dashboard annotation query editor, not solely in Explore.

### 10.3. Log Timestamp and Event Time Do Not Always Match

A log event has:

```text
event_time  = 06:58
ingest_time = 07:04
```

If the Loki stream timestamp was set to ingest time 07:04 instead of event time 06:58, the marker can appear **six minutes after the actual deployment**. Viewers may wrongly conclude the deployment happened after a spike.

Verify:

1. Event timestamp emitted by the producer.
2. Timestamp Loki uses to index/query the log entry.
3. Pipeline handling of late arrivals and timestamp parsing.
4. Retention/reordering window.
5. Which timestamp the annotation adapter uses.

Where high event timing precision is needed, design ingestion to map event timestamp to log timestamp per schema, or use a SQL/event store with explicit time fields.

### 10.4. Do Not Create Annotations from Every Error Log

Query:

```logql
{service="checkout-api"} |= "error"
```

can return thousands of log lines. Turning each line into a marker clutters the chart and hides important deployment/incident markers.

Filter for meaningful event types:

- Deployment/rollback.
- Configuration change.
- Feature flag rollout.
- Incident start/end.
- Deduplicated alert state transitions.

For continuous error logs, a **Logs panel** or LogQL metrics is much better than turning every line into an annotation.

### 10.5. Tags Do Not Come Automatically from Logs

A JSON log containing `service="checkout-api"` does not automatically turn into annotation tag `service:checkout-api`. The plugin needs explicit tag mapping/generation; otherwise, filter directly in LogQL by fields/labels. Do not rely on the Grafana built-in Tags box to filter a Loki log query without verifying how the plugin handles it.

---

## 11. Prometheus: Using Metrics for Event Context While Avoiding Repeated Markers

Prometheus primarily stores **time series metrics**. A series holding a value at each evaluation step **does not necessarily represent a single event**.

### 11.1. Example Firing Alert State

```promql
ALERTS{
  alertname="HighErrorRate",
  alertstate="firing",
  service="checkout-api"
}
```

This series shows that the alert is firing at sampled timestamps, **not an exact log of state transitions**. If Grafana generates an annotation per sample, each query step can emit repeated markers throughout one firing episode.

### 11.2. Querying Deployment Generation Changes

You might try detecting changes on a gauge metric:

```promql
changes(
  kube_deployment_status_observed_generation{
    namespace="production",
    deployment="checkout-api"
  }[5m]
) > 0
```

This signals **observed generation changed within a 5-minute window**, **not a canonical deployment event**:

- A single change can show up across multiple evaluation steps due to the sliding window.
- Observed generation changing does not guarantee rollout success.
- Missing metrics do not prove no deployment occurred.
- For exact event timestamps, use release/CI/CD data or properly recorded Kubernetes events.
- Even when the Prometheus plugin supports annotation queries, results must still be mapped and tested in the actual UI.

### 11.3. When Is Prometheus Appropriate?

It can be used when the goal is an **observable signal of state** and the team accepts that representation—for example marking threshold crossings, state flips, or availability signals.

Do not use Prometheus range samples to replace a **deployment audit log** when the dashboard requires exact text/version/actor/event IDs or must separate started vs. finished.

### 11.4. Metric Value 0 vs. Missing Series

- `0`: a numeric value measured/computed.
- Empty vector: no series matched the query at evaluation time.
- `up=0`: target scrape failed.
- Missing `up`: target may have dropped out of discovery or selectors didn't match.

Never synthesize a "deployment succeeded" annotation from an empty metric or fallback 0. Annotations must rely on well-defined events/logic.

---

## 12. Tempo: Annotations, Span Events, and Signal Linking

Tempo is a tracing backend, not a general-purpose annotation event store.

### 12.1. Traces and Span Events Differ

A trace can contain many spans, each with start/end and attributes. A **span event** has its own timestamp, yet not every span warrants a marker on a main dashboard.

If a span event carries business significance like "configuration change applied," build a dedicated pipeline/signal to surface it as an event annotation; check whether your current Tempo plugin supports direct annotation queries.

### 12.2. Linking from Annotations to Tempo

A deployment annotation may hold:

```text
text: "Deploy checkout-api v2.14.0"
tags: ["kind:deploy", "service:checkout-api", "env:prod"]
link: deployment run / incident timeline
```

Normally a deployment event has no single trace ID representing the whole release. Thus clicking an annotation can:

1. Open the build/deploy record.
2. Open the service detail dashboard near the deploy timestamp.
3. Open Loki logs to inspect error spikes.
4. From a log row with a trace ID, open the specific Tempo trace.

Do not take an annotation timestamp and assume a matching trace exists. Traces are subject to sampling and different retention.

### 12.3. Trace ID Is a String

If an annotation links to a known trace, keep the trace ID intact as a String—never convert to Number, truncate with ellipsis, or alter hex characters or leading zeros.

---

## 13. Annotation Tags, Labels, and AND/OR Rules

Users often say "filter by label" to mean different mechanisms. Identify **where the label lives**.

### 13.1. Four Filtering Levels

| Layer | Example | Mechanism |
| --- | --- | --- |
| Annotation tag | `service:checkout-api` | Grafana built-in Tags filter |
| Metric/log label | `service="checkout-api"` | PromQL/LogQL selector |
| SQL field | `service = 'checkout-api'` | SQL `WHERE` |
| Dashboard variable | `$service = checkout-api` | Interpolated into one of the queries/filters above |

There is no single syntax shared across all four.

### 13.2. Common Mistake Example

Metric panel filter:

```promql
http_requests_total{
  environment="prod",
  service="checkout-api"
}
```

Grafana built-in annotation tag filter:

```text
service="checkout-api"
```

If annotations actually carry tag `service:checkout-api`, the second expression **is not the same tag string**. Results can return empty even though the event exists in Grafana.

### 13.3. AND vs. OR by Scenario

You want all of:

```text
env:prod
service:checkout-api
kind:deploy
```

You need **AND** semantics to get only prod checkout-api deploys.

If you select **Match any**, an annotation carrying only `kind:deploy` qualifies—pulling in all staging deployments and other services.

When you want **(deploy OR rollback) AND prod AND checkout**, not every Tags UI box supports nested boolean expressions with parentheses. Safe options:

- Filter in SQL/LogQL with explicit boolean conditions, **or**
- Add a shared tag like `category:release-change` on deploys/rollbacks and use Match all with env/service, **or**
- Split into two separately filtered annotation queries.

Do not assume the UI tag input supports arbitrary expressions like `(A OR B) AND C` without verifying.

### 13.4. Tags Distinguish Environments

Keep `env:prod` and `env:staging` as distinct tags. One event should not carry both if it represents a single-environment deployment. Multi-environment fan-out events should be modeled as **separate per-scope events** or a clearly defined structure, avoiding markers where "it is unclear where it occurred."

---

## 14. Event Deduplication: One Event Must Not Become Many Markers

Event sources may record duplicates due to CI/CD retries or at-least-once message processing.

### 14.1. Duplication Example

```text
event_id = deploy-9f31
event_time = 06:58
text = Deploy checkout-api v2.14.0
```

If a pipeline writes the same event three times, Grafana may draw three overlapping markers or a marker holding three entries, depending on adapter/renderer. This **does not prove three deployments happened**.

### 14.2. Event Identity Key

Provide a unique `event_id` or composite key:

```text
(source, external_event_id)
```

Deduplicate by event ID at the source/ingestion layer whenever possible. Without an ID, deduplicating by `time+text` risks merging two independent events with identical text or missing duplicates whose timestamps shifted across retries.

### 14.3. SQL Check for Duplicates

```sql
SELECT
  event_id,
  COUNT(*) AS duplicate_count
FROM deployment_events
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC;
```

This is a source data-quality check, not an annotation query to plot directly.

### 14.4. Every Prometheus Sample Is Not an Event

If using a Range query for a firing state series, returning multiple samples is normal. "Deduplicating" them on a fixed window does not reliably reconstruct exact alert transitions. Use a trustworthy **state-transition event source** or transition-detection logic with known limitations.

---

## 15. Timestamps: Event Time, Ingestion Time, and Display

### 15.1. Four Common Timestamps

| Timestamp | Meaning |
| --- | --- |
| `event_time` | When the event actually occurred |
| `emitted_at` | When the producer sent the event |
| `ingested_at` | When storage received/wrote the event |
| `query_time` | When Grafana queried the event |

These timestamps can differ. For root-cause analysis, **`event_time`** is usually desired on the chart unless specifically monitoring pipeline ingestion.

### 15.2. Timezone

```text
2026-12-08T06:58:00Z
2026-12-08T13:58:00+07:00
```

Both strings represent **the exact same instant**. Dashboard timezone `Asia/Ho_Chi_Minh` displays 13:58, while UTC displays 06:58.

Never pass an offset-less string like `"2026-12-08 13:58"` as an annotation timestamp if the source does not enforce timezone. A UTC/UTC+07 error shifts annotations by **seven hours**, leading to false causal inferences.

### 15.3. Seconds, Milliseconds, Nanoseconds

- SQL `timestamptz`: stores an instant per database/driver semantics.
- Grafana HTTP Annotation API generally uses **epoch milliseconds** for `time` and `timeEnd`.
- Loki logs internally use high-resolution timestamps, though plugins/UIs must map them cleanly.
- Unix seconds do not match Unix milliseconds.

If an event API returns `time=1700000000` while the adapter expects milliseconds, the annotation lands near 1970. Do not fix this by widening the time picker to 1970; fix the timestamp unit per schema.

### 15.4. Time Range and Verification Conditions

A dashboard set to "Last 15 minutes" at 14:30 should not be expected to show an event from 13:58. First verify with an **absolute range** covering a known event, then test relative ranges and refresh.

### 15.5. Annotation Regions and End Timestamps

A region is only valid when `end > start` by definition:

```text
started_at = 13:58
finished_at = 14:03
```

If `finished_at` is NULL or precedes start, do not display a negative region or guess duration. Omit `timeEnd` to render a point and flag the data-quality issue.

---

## 16. Annotation Queries and Query Inspector / Explore

An annotation query typically runs at the dashboard level, while Query inspector is usually opened from a panel. How raw queries are viewed **may vary by plugin/version**.

### Evidence-Based Workflow

1. Open the dashboard and inspect the annotation query configuration.
2. Verify **data source**, query, and tags/variables.
3. Set an absolute time range containing a known event.
4. Run the equivalent SQL/LogQL/PromQL in **Explore** or an appropriate query test tool.
5. Verify events/series return with the right field schema.
6. If using Grafana's built-in annotation source, verify saved annotations and scope/tags via allowed UI/API.
7. Distinguish response errors (403, timeout, parse error) from empty results.
8. Verify field names `time`, `timeend`, `text`, `tags` against the plugin adapter.
9. Remove filters one step at a time to identify **which condition excludes the event**.
10. Re-enable filters step by step and confirm the final render on Time series.

Do not claim "Panel A's Query inspector shows no request, so annotations are not queried." If annotations issue separate requests, inspect the specific annotation query mechanism.

### 16.1. Stepwise Filter Stripping

A useful workflow:

```text
(1) Time range only
    ↓
(2) Add environment
    ↓
(3) Add service
    ↓
(4) Add kind/event_type
    ↓
(5) Add tag filter / Match all
```

At each step, note remaining event counts. If count drops from 50 → 0 as soon as `service` is added, inspect label/tag names, dashboard variables, and source data rather than changing marker color.

### 16.2. Inspecting Schema After Query

A SQL query returns:

| time | text | tags |
| --- | --- | --- |
| 2026-12-08 06:58 UTC | Deploy checkout-api v2.14.0 | kind:deploy,env:prod,service:checkout-api |

If the query runs in Explore yet annotations do not render, also check:

- Query format/adapter configured for annotations.
- `time` column type and alias.
- `tags` formatted as the adapter requires.
- Annotation query enabled toggle.
- Visualization supports marker rendering.

---

## 17. Distinguishing Annotations and Alerts in Practice

### 17.1. Annotations Do Not Page On-Call

A "deployment" marker on a dashboard helps explain a spike, but does not notify on-call. **Alert rules** have dedicated evaluation, states, thresholds/conditions, and routing.

Never say "alerting is configured" simply because an annotation query was added.

### 17.2. Alerts Are Not Root Cause Either

A `HighErrorRate` alert firing at 14:05 signals a problem in a metric/window. A deployment annotation at 13:58 provides context. To determine their relationship:

1. Compare metrics before and after the deployment.
2. Compare service, region, and version scopes.
3. Inspect logs and traces during the error window.
4. Check other concurrent changes.
5. Check whether rollback/recovery restores metrics to normal.
6. Rule out telemetry issues or time misalignment.

Even when rollback coincides with recovery, examine the data and failure mechanism rather than declaring causation from two markers alone.

### 17.3. Alert State History and Annotation Queries

Some environments allow surfacing alert state changes on dashboards. When using this, verify:

- Is the history source Grafana alerting, Prometheus alert state, or an external system?
- Does each row represent a **transition** or a **state sample**?
- Label scope (alertname, service, environment).
- Fired/resolved timestamps.
- History retention and permissions.
- When an alert flaps repeatedly, how markers render each transition.

If only the `ALERTS` time series is available, do not treat it as a complete fired/resolved event log.

---

## 18. Linking from Annotations to Other Signals

A good annotation provides not only text, but also **contextual navigation**.

### 18.1. Where Should a Deployment Annotation Link?

- Build/deploy pipeline run.
- Release commit/changelog.
- Service detail dashboard with the same service/environment.
- Logs in the same time window.
- Incident ticket, if any.

### 18.2. Passing the Right Time Range

A deployment at 13:58 may require viewing metrics/logs across 13:45–14:30. Do not pass a single timestamp as the entire window if the target dashboard needs `from`/`to`.

Depending on link capabilities:

- Preserve **current dashboard time range**.
- Pass service/region/environment variables.
- Set a custom window around the event using target-supported syntax.
- Use timezone-aware timestamps or properly scaled epochs.

### 18.3. Do Not Pull Wrong Metadata from Metric Panels

If dashboard variable `service=All` while the annotation pertains to `checkout-api`, an annotation link should carry the **event's service**, not `All` by default. If the plugin cannot interpolate event tags dynamically into URLs, include a pre-built link from the event source or link to a detail page accepting an event ID.

### 18.4. URL Security Rules

Never embed access tokens, secrets, user emails, or sensitive data in annotation text/tags/URLs; URLs appear in browser history, access logs, and shared notifications. Links must still respect permissions on the target backend.

---

## 19. Permissions and Multi-Tenancy

Annotations can reveal:

- Unreleased service names.
- Release timestamps.
- Outages and recovery times.
- Owning team names.
- Internal CI/CD URLs.

If multiple teams/tenants share Grafana, check three layers:

1. **Dashboard/folder access**: who can view the dashboard?
2. **Annotation source access**: who can view/create/edit stored annotations?
3. **Data source/backend permissions**: are SQL/Loki/Prometheus queries properly tenant-isolated?

### 19.1. UI Tag Filters Are Not a Security Boundary

Anyone with backend query rights can query outside the annotation UI. If data is restricted, block it at the source/role/tenant level—not merely by omitting `team:finance` from a display tag filter.

### 19.2. Account Used for SQL Queries

If an annotation query reads a deployment database:

- Use read-only credentials.
- Restrict readable schemas/tables.
- Keep secrets out of query text and dashboard JSON.
- Use plugin-supported query parameterization/escaping.
- Never allow dashboard variables to inject arbitrary SQL syntax.

### 19.3. HTTP API Annotations

If CI/CD pushes annotations via Grafana API, use a properly scoped service account/token, store it in a secret manager, and avoid logging tokens or placing them in links. This lesson focuses on **query-based annotations**; API push is an alternative ingestion pattern that does not replace permission and event-quality checks.

---

## 20. Provisioning and Changes Across Grafana Versions

Dashboards can be provisioned via JSON/IaC. Annotation queries are part of dashboard configuration and can include data source UID, query model, enable/hidden flags, color, name, filters, and plugin-specific options.

### 20.1. Why Not Hand-Author JSON Schema by Guessing?

Annotation query field names and model versions can differ across:

- Grafana versions.
- Classic dashboards and newer dashboard/layout experiences.
- Built-in Grafana data source vs. PostgreSQL/Loki/Prometheus.
- Plugin-specific query formats.
- Export/import migrations.

The reliable workflow:

1. Configure the annotation query in the **UI of the target Grafana version**.
2. Test with at least one matching event and one non-matching event.
3. Export the dashboard JSON.
4. Review annotation sections and data source UIDs.
5. Commit to version control.
6. Apply to staging.
7. Open as a regular viewer and verify time/tags/rendering.
8. Deploy to production with rollback readiness if query/schema changed.

### 20.2. Contract to Document Alongside the Dashboard

Example for a dashboard description/runbook:

```yaml
annotation_contract:
  source: deployment_events
  event_time: started_at_utc
  point_or_region: point
  tags:
    - kind:deploy
    - env:prod
    - service:checkout-api
  uniqueness_key: event_id
  refresh_expectation: within_5_minutes
  display_scope: matching_environment_and_service
  sensitive_data_allowed: false
```

This is an **illustrative contract document**, not an importable Grafana provisioning schema.

### 20.3. Data Source UID Warning

A dashboard moved from staging to production can reference a non-existent data source UID or point to the wrong backend. When markers vanish after import, check UIDs, permissions, and query models before suspecting missing event data.

---

## 21. Performance and Dashboard Readability

### 21.1. Too Many Markers Is Also a UX Failure

If an annotation query returns 10,000 events over 24 hours, Time series becomes cluttered and hard to click. Instead of plotting every log error:

- Limit to meaningful event types.
- Filter environment/service at the source.
- Use clear tags.
- Enable only genuinely needed annotation queries.
- Use detail dashboards or Logs Explore for granular events.
- Where plugins support limits, cap result counts responsibly without dropping critical events.

### 21.2. Choosing Event Types by Dashboard Tier

| Dashboard | Priority Annotation Types |
| --- | --- |
| Service Overview | Deployment, rollback, incident start/end |
| Kubernetes Cluster | Cluster upgrade, node changes, maintenance |
| Database Dashboard | Schema migration, failover, backup, maintenance |
| API Latency | Release/config changes, feature flag rollout |
| Incident Timeline | Alert transitions, mitigation actions, rollback |
| Team Detail | Events for the team and owned services |

Do not reuse one global annotation query across every dashboard ignoring service/tenant scope.

### 21.3. Annotation Queries Consume Resources

Fetching events from SQL/logs can be impacted by:

- Long time ranges.
- Queries missing index/partition filters.
- Failing to filter environment/service before loading.
- Loki queries scanning excessive streams.
- Variables set to `All` expanding broadly.
- Backend/event-store ingestion lag.

Optimize at the source (indexed timestamps, filters, reasonable limits) while preserving event quality.

### 21.4. Truncation from Query Limits

A data source/plugin may cap returned rows. If an annotation query fetches only the N newest events while investigating a historical window, older events may be missing.

Distinguish **truncated by query limit** from **absent at source**. When using `LIMIT`, define clear ordering criteria and verify against the time window.

---

## 22. Case Study 1 — Staging Deployment Appears on Production

### Context

The production `checkout-api` dashboard displays a marker "Deploy checkout-api v2.15.0-rc," even though that build was only deployed to staging.

### Cause

The annotation query filtered only `service=checkout-api` without environment; or the Tags filter used **Match any** for `kind:deploy` and `env:prod`, matching staging deployments carrying `kind:deploy`.

### Diagnosis

1. Inspect the annotation query/source.
2. Inspect text and tags on the unexpected marker.
3. Verify the event source: `environment=staging`.
4. Check Match any/all if using Grafana built-in annotations.
5. For SQL/Loki, add `environment=prod` at the source.
6. Compare with metric panels: prod scope matches.
7. Deliberately test with a staging event to confirm it does not show on prod.

### Safe Conclusion

"The staging marker appeared next to production metrics because the annotation filter lacked an environment constraint. There is no evidence the staging deployment affected production errors."

---

## 23. Case Study 2 — Deployment Missing Despite Existing Event

### Context

CI/CD logged a successful `checkout-api` deployment at 13:58 UTC+07. The dashboard shows no marker.

### Possibilities to Separate

- Dashboard time range does not cover the event.
- `event_time` is stored in UTC while the operator misread the timezone.
- Annotation query is disabled.
- Wrong data source UID or permissions.
- Tags `service:checkout` vs. `service:checkout-api` mismatch.
- SQL query filters `WHERE started_at` outside range.
- Grafana built-in annotation query reads only annotations bound to another dashboard.
- Query runs successfully, but `time` returned as String is rejected by the adapter.
- Plugin does not support annotation queries in that format.

### Workflow

1. Set an absolute range covering the UTC time.
2. Query the event at the source; verify event ID/time/text/tags.
3. Remove filters step by step.
4. Check adapter field mapping.
5. Check a Time series panel supporting annotations.
6. Once the marker appears, re-enable filters and verify irrelevant events stay excluded.

---

## 24. Case Study 3 — Hundreds of Markers for One Firing Alert

### Context

A dashboard places `ALERTS{alertname="HighErrorRate",alertstate="firing"}` into an annotation query. The alert fires for 20 minutes and the chart fills with dense markers every 30 seconds.

### Analysis

The `ALERTS` series holds **state samples** over time, not necessarily a single "alert entered firing" event. If each sample generates an annotation, one incident turns into dozens of markers.

### Fix

- Clarify the goal: show the **firing duration region** or **firing/resolved timestamps**?
- Use an appropriate alert state history/event transitions source when available.
- If only metrics exist, do not describe them as an exact fired/resolved audit log.
- Do not arbitrarily increase step and call the remaining markers state transitions.
- Cross-check timestamps against logs/alert history.

### Lesson

**State time series differ from state-transition event logs.**

---

## 25. Case Study 4 — Maintenance Region Missing When It Started Before Range

### Context

Database maintenance runs from 09:50 to 10:20. The dashboard views 10:00–10:10, yet the annotation query filters `$__timeFilter(started_at)` and returns zero rows.

### Diagnosis

This is a **start-point-only filtering bug**, not a missing event.

### Fix

- For point annotations: filtering start within range is appropriate.
- For **region annotations**: check **overlap** between `[event.start,event.end]` and `[range.start,range.end]`.
- Check whether the adapter supports `timeEnd` and off-screen starts.
- Handle ongoing open regions explicitly.
- Test maintenance starting before and ending after the time range.

### Lesson

**Match the query predicate to the annotation type: point vs. region.**

---

## 26. Case Study 5 — Annotation Shifted Six Minutes Late

### Context

Deployment actually happened at 13:58, yet the Loki annotation renders at 14:04. On-call thinks deployment happened **after** the 14:00 error spike and dismisses the release hypothesis.

### Investigation

1. Compare `event_time` in JSON against the Loki entry timestamp.
2. Check whether the pipeline used 14:04 ingest time as the log timestamp.
3. Verify timezone and epoch units.
4. Confirm which timestamp the data source annotation adapter reads.
5. If needed, fix ingest timestamp extraction or switch to an event store with accurate timestamps.

### Lesson

**Marker time offsets can invert perceived event order.**

---

## 27. Case Study 6 — Duplicate Annotations from CI/CD Retries

### Context

CI/CD sent the same deployment event three times due to retries. The dashboard shows three markers at the same time, leading operations to believe three deploys happened.

### Diagnosis

- Compare `event_id` values at the source.
- Count occurrences per `event_id`.
- Check pipeline idempotency.
- Cross-check actual deployment executions.

### Fix

- Apply deduplication/upsert by `event_id` at the source where design allows.
- Avoid `COUNT(*)` on log events as deployment count when events retry.
- Include source/run IDs in metadata for auditing.

### Lesson

**Marker count does not automatically equal actual event count.**

---

## 28. Case Study 7 — Annotation Query Permission Error Reported as "No Changes"

### Context

Admins see deployment markers while read-only viewers see none. Viewers conclude production had no recent deployments.

### Checks

1. Are both users viewing the same dashboard UID/time range/variables?
2. Does the Grafana annotations source have view permissions in that scope?
3. Under which credentials/tenant does the SQL/Loki data source run?
4. Did the annotation query return HTTP 403 or another error?
5. Is there a data source UID mismatch between staging and prod?

### Conclusion

"Annotations invisible due to denied source access" **differs from** "source returned an empty set of events." Fix permissions per policy rather than treating missing markers as healthy.

---

## 29. Case Study 8 — Correct Service in Text, Missed by Tag Filter

### Context

Source contains text `"Deploy checkout-api v2.14.0"` and tag `kind:deploy`. Dashboard filters `service:checkout-api`, so the marker never appears.

### Analysis

The service name appears **only inside `text`**, not in `tags`. Tag filtering does not run full-text search.

### Fix

1. Add tag metadata `service:checkout-api` at event creation.
2. Or filter on a structured `service` field in SQL/LogQL.
3. Backfill historical events if needed for historical dashboards.
4. Test an event with matching text but a different service to ensure no false positives.

### Lesson

**Descriptive text does not replace structured tags/labels.**

---

## 30. Lab A — Annotation Tags and Match All

**Setup:** Use a test dashboard and several annotations in Grafana tagged exactly like the dataset in Section 4.

**Tasks:**

1. Add a Grafana annotations query.
2. Filter `env:prod` and `service:checkout-api`.
3. Record marker counts in both Match all and Match any modes if supported by the UI.
4. Compare with expected set #1, #4, #5.
5. Add `kind:deploy`; confirm only #1 remains under AND.
6. Inspect text/tags of excluded events.
7. Shift the time range so events fall outside the window and observe results.

**Acceptance criteria:** Explain why OR pulls in staging/other deployments and why tag filters do not substring-search text.

---

## 31. Lab B — SQL Annotations from CI/CD

**Setup:** A `deployment_events` table or staging dataset readable via PostgreSQL data source, with timestamp, environment, service, and version.

**Tasks:**

1. Run the SQL query in Explore and verify `time/text/tags`.
2. Add an annotation query if supported by the PostgreSQL data source/plugin.
3. Select an absolute range containing events.
4. Filter environment `prod` and then service `checkout-api`.
5. Confirm staging deployments do not appear.
6. Test an event missing tags.
7. Test a `time` field with an intentionally wrong timezone to observe marker drift.
8. Fix the query at the source and re-verify the marker.

**Acceptance criteria:** Annotations fetch true events from SQL, not merely rows in a Table query.

---

## 32. Lab C — Loki Log Events and Labels

**Setup:** Loki with a CI/CD event log stream containing JSON `event_type`, `service`, and `environment`.

**Tasks:**

1. Run LogQL to retrieve all deployment log events in the window.
2. Filter `environment` at the stream label.
3. Filter `event_type/service` in JSON fields.
4. Confirm event time vs. Loki entry time.
5. Configure an annotation query if supported by the plugin and inspect markers.
6. Emit a standard error log; confirm it is not treated as a deploy annotation.
7. Test a broad query to observe marker-overload risk.

**Acceptance criteria:** Distinguish Loki stream labels from extracted fields and annotation tags; avoid turning every log line into markers.

---

## 33. Lab D — Alert State Samples vs. Events

**Setup:** Test environment with alert state sample series or policy-compliant alert transition history records.

**Tasks:**

1. Run PromQL `ALERTS{alertstate="firing"}` during a firing window.
2. Count how many samples return.
3. Explain why many samples do not mean the alert fired many times.
4. If transition history exists, compare actual fired/resolved counts.
5. Design annotations for transition milestones if supported by the source.
6. Add a description clarifying the annotation data source.

**Acceptance criteria:** Do not treat state samples as unique transition events; never claim annotations send notifications.

---

## 34. Lab E — Time Regions and Overlap

**Setup:** Maintenance window 09:50–10:20, dashboard range 10:00–10:10.

**Tasks:**

1. Test filtering by `started_at` inside range; record result.
2. Test overlap condition using `finished_at`.
3. Verify region annotation schema and rendering.
4. Test an event ending before the range to ensure it stays hidden.
5. Test an event starting after the range to ensure it stays hidden.
6. Test an event with unknown finish; choose point vs. open-region policy.

**Acceptance criteria:** Never mistakenly drop an ongoing region merely because its start lies off-screen.

---

## 35. Lab F — Dashboard Variables and `All`

**Setup:** Dashboard with `environment` and `service` variables, plus annotation queries from SQL or Loki.

**Tasks:**

1. Select one service and one environment.
2. Inspect the interpolated query text.
3. Select multiple services.
4. Select `All` with a custom all value if configured.
5. Confirm the annotation query still returns the right event set.
6. Compare with metric panel filter scope.
7. Test a service with zero events; distinguish empty result from query error.
8. Save the dashboard and test with a read-only role.

**Acceptance criteria:** Do not reuse identical interpolation syntax across SQL, PromQL, LogQL, and Tags when semantics differ.

---

## 36. Self-Check Questions

### Question 1 — Definition

What role do annotations play in Grafana? Do they automatically send alert notifications?

### Question 2 — Point vs. Region

Deployment started at 13:58, finished at 14:03. When should you use a point, and when a region?

### Question 3 — Source

An annotation is created in Grafana with tags `kind:deploy` and `env:prod`. Does it automatically become a label on every Prometheus series?

### Question 4 — Match Any

You filter annotations by two tags `kind:deploy` and `env:prod` with Match any enabled. What kinds of events besides prod deploys might appear?

### Question 5 — Match All

An event has tags `kind:deploy,env:prod,service:checkout-api`. Will filtering all three tags with AND match it?

### Question 6 — Tag vs. Text

Text says "checkout-api deployed" while tags contain only `kind:deploy`. Will filtering by `service:checkout-api` find the event?

### Question 7 — Label Matcher

Prometheus has label `service="checkout-api"`. Can this syntax be entered verbatim as a tag string in Grafana's built-in annotation filter?

### Question 8 — SQL

A table has columns `started_at,service,environment`. To filter by service, should you put the condition in `WHERE` or filter substrings in annotation text?

### Question 9 — Tags Output

A SQL query returns column `service` without a `tags` column/mapping. Will the annotation automatically receive tag `service:checkout-api`?

### Question 10 — Time Range

An event occurred at 13:58, and the dashboard is set to "Last 15 minutes" at 14:30. Is not seeing a marker proof that no event happened?

### Question 11 — Timezone

Do `2026-12-08T06:58:00Z` and `2026-12-08T13:58:00+07:00` represent the same instant?

### Question 12 — Epoch

An API expects epoch milliseconds, yet a client sends epoch seconds. How will the marker fail?

### Question 13 — Region Overlap

Maintenance runs 09:50–10:20 while the dashboard views 10:00–10:10. Why can filtering solely by `$__timeFilter(started_at)` drop the event?

### Question 14 — Prometheus

`ALERTS{alertstate="firing"}` returns a sample every 30 seconds for 20 minutes. Can you count samples as the number of times the alert fired?

### Question 15 — Deployment Generation

Does `changes(kube_deployment_status_observed_generation[5m]) > 0` prove the exact moment a rollout succeeded?

### Question 16 — Loki

JSON logs have `event_type="deploy"`, and stream labels have `environment="prod"`. How should you filter for prod `checkout-api` deploys only?

### Question 17 — Loki Timestamp

Producer wrote `event_time` 13:58, yet the log entry timestamp is 14:04. The annotation adapter uses entry timestamp; where does the marker appear and why is that dangerous?

### Question 18 — Duplicates

A CI/CD retry wrote the same `event_id` three times. Does marker count equal real deployment count?

### Question 19 — 403

An annotation query fails with HTTP 403. Can you conclude "no deployments occurred"?

### Question 20 — Security

Does tag filter `team:checkout` replace tenant-level read permissions on SQL/Loki?

### Question 21 — Variable `All`

`service=All` has custom all value `.*`. Can you pass `IN ('.*')` directly into SQL expecting it to match all services?

### Question 22 — Alert

Does an annotation of a deployment before a spike prove the deployment caused the spike?

### Question 23 — Logs and Traces

A deployment annotation has a timestamp. Does it necessarily have a single corresponding trace ID to open in Tempo?

### Question 24 — Data Source UID

After importing a dashboard, annotations disappear because the dashboard's source UID does not exist in the new environment. What should you do?

### Question 25 — SQL `timeEnd`

A region event has `finished_at = NULL`. Should you draw the region ending at `now` and claim it is still ongoing?

### Question 26 — Raw Schema

A PostgreSQL query returns rows with `time`, `text`, and `tags`, yet Grafana draws no markers. What should you check next?

### Question 27 — Marker Volume

LogQL returns 30,000 lines containing "error" in one hour. Should every line be drawn as an annotation on an overview dashboard?

### Question 28 — Scope

Metric panels filter prod, while the annotation query returns both prod and staging. What is the risk?

### Question 29 — Filter Constraints

You want `(deploy OR rollback) AND prod AND checkout`, yet the Tags UI only offers simple Match any/all. What are viable solutions?

### Question 30 — Verification

A dashboard shows no markers. Outline the verification order from time and source to schema, filters, rendering, and permissions.

---

## 37. Reference Answers

1. Annotations mark events or time regions to provide context. **They do not create alert rules or send notifications.**
2. Use a point to mark start; use a region when full duration matters and reliable start/end exist.
3. No. Annotation tags and Prometheus labels belong to two separate metadata systems.
4. It may include staging deploys (matching `kind`) or prod configs (matching `env`), besides prod deploys.
5. Yes. The event holds all three tags; the AND condition is satisfied.
6. No. Text does not automatically generate tag `service:checkout-api`.
7. Not by default. Prometheus label matchers differ from literal annotation tags; follow the required schema mapping.
8. Filter via `WHERE service = ...` or query structured fields; text substring matching does not guarantee identity.
9. No. You need `tags` column/mapping matching the plugin, or filter directly in SQL.
10. No. The event lies outside the relative time range. Switch to an absolute range containing the event to check.
11. Yes. `06:58 UTC = 13:58 UTC+07` is the exact same instant.
12. Markers can land near 1970 or at wrong dates due to being off by a factor of 1000.
13. Because `started_at=09:50` lies outside the range, even though the region overlaps 10:00–10:10. Check interval overlap on start/end.
14. No. Samples represent state over time, not discrete firing events.
15. No. That is a metric signal indicating `observed_generation` changed inside the window, not an audit event of rollout completion.
16. Match stream label `environment="prod"`, parse JSON, and filter `event_type="deploy"`, `service="checkout-api"`; verify timestamps.
17. The marker lands at 14:04 if the adapter uses entry time; this can invert event order relative to a 14:00 spike and mislead causal analysis.
18. No. Retries can create duplicate markers; use `event_id`/idempotency and verify at source.
19. No. 403 is an authorization/access error; you cannot infer an empty source.
20. No. Tag filtering is a filter operation, not an authorization boundary.
21. No. `'.*'` is a literal SQL string, not match-all. Handle `All` per a dedicated query/variable contract.
22. Not yet. Correlate metrics, logs, traces, scope, concurrent changes, and rollback outcome.
23. No. A deployment does not map to a single trace; link to CI/CD/logs/metrics and open a specific trace when an ID exists.
24. Inspect/update the data source UID, permissions, and plugin query model in the new environment; test in staging before deploying.
25. Not by default. Define an explicit open-event convention; display a point or confirmed open region when backed by the source.
26. Check the annotation query editor/adapter, `time` alias/type, `tags` format, enabled toggle, time range, panel annotation support, query errors, and plugin.
27. No. Too many markers create clutter; use a Logs panel/Explore and annotate only meaningful events.
28. Staging markers can be mistaken for production changes, misdirecting investigation. Match the environment filter to the metric panels.
29. Filter in SQL/LogQL with explicit boolean conditions, emit a shared tag `category:release-change`, or split into two annotation queries.
30. Check absolute time range/timezone → event source → query errors/data source UID → `time/text/tags` schema → filters/variables/tags scope → enabled/visualization → permissions and source freshness.

---

## 38. Quick Troubleshooting Table

| Symptom | Common Cause | Priority Action |
| --- | --- | --- |
| No markers | Time range misses event | Open a known absolute range |
| No markers yet SQL returns rows | Wrong `time` adapter/schema, annotation query disabled | Check field mapping and enabled flag |
| Only admins see markers | Different source/tenant/dashboard permissions | Check 403/roles per policy |
| Staging marker on prod panel | Missing environment filter | Add `env` filter and tag |
| Match any returns too many markers | OR instead of AND | Check Match all; filter at source |
| Event in text misses tag filter | Missing expected annotation tag | Emit standard tags or filter structured fields |
| Event duplicated three times | Retries/at-least-once ingestion | Deduplicate by `event_id` |
| Firing alert has marker every step | State samples used as events | Use transition history/event source |
| Maintenance region missing | Filtering only `started_at` | Query start/end overlap |
| Marker shifted 7 hours | Wrong timezone/offset | Standardize ISO UTC/`timestamptz` |
| Marker off by decades | Confused epoch seconds/ms | Fix timestamp scaling |
| Marker sits after spike despite preceding it | Ingestion timestamp used | Check producer/entry timestamp |
| Loki query works in Explore, fails to render | Different plugin annotation adapter/field mapping | Check annotation query mode |
| Only one service missing | Mismatched labels/tags/variables | Strip filters step by step |
| `All` produces zero annotations in SQL | Literal `IN ('.*')` | Design proper `All` handling |
| Marker lacks needed link | Event missing ID/link metadata | Add allowed event schema/link |
| Marker exposes secrets | Sensitive data put in text/tags/URL | Remove sensitive data from pipeline |
| Source renamed fields | Stale provisioned query/schema | Audit aliases and validate in staging |
| Dashboard slow due to annotations | Too many events/overly broad query | Filter at source and cap sensibly |
| Annotation query times out | Backend/SQL/Loki overloaded | Optimize query, indexes, and scope |
| Marker shows on wrong dashboard | Built-in/global scope differs from expectation | Check source query and dashboard scope |

---

## 39. Pre-Publish Checklist for Dashboards with Annotations

- [ ] Defined **annotation purpose**: deploy, rollback, incident, maintenance, or alert transitions.
- [ ] Distinguished **point** vs. **region** annotations.
- [ ] Chose a suitable **event source**, without confusing metric samples for event logs.
- [ ] Verified the data source plugin actually supports **annotation queries**.
- [ ] Verified `time/text/tags/timeEnd` schema matches the adapter.
- [ ] Timestamps carry explicit timezones; epoch scaling is correct.
- [ ] Event time is not accidentally replaced by ingest time.
- [ ] Events have a reliable ID or deduplication rule.
- [ ] Tags follow a standard vocabulary: `kind`, `env`, `service`, `region`.
- [ ] Distinguished annotation tags from metric/log labels and SQL fields.
- [ ] Tested **Match all/Match any** semantics against sample data.
- [ ] Handled complex conditions via source filtering or split annotation queries.
- [ ] Annotation queries and metric panels share `environment/service/region` scope when required.
- [ ] Tested multi-select and `All` variables on each data source type.
- [ ] Tested at least one **matching** event and one **non-matching** event.
- [ ] Tested an absolute time range covering a known event.
- [ ] For regions, tested overlap when start lies outside the range.
- [ ] Tested missing/null end and end-before-start cases.
- [ ] Verified annotations are not rendered repeatedly per sample of a state.
- [ ] Distinguished zero, empty query result, missing telemetry, and query errors.
- [ ] Verified source queries in Explore/editor and inspected errors.
- [ ] Verified color/enabled/visibility on the dashboard and visualization.
- [ ] Inspected annotation text/tags on hover/click.
- [ ] Added drill-down links to deploy logs/runbooks/metrics where appropriate.
- [ ] Links pass time range, service/tenant, and trace IDs accurately.
- [ ] Annotations contain no secrets/PII.
- [ ] Dashboard and data source permissions properly enforced, not relying on tag filters as security.
- [ ] Queries stay performant under long time ranges or `All`.
- [ ] Validated schema and behavior in staging after plugin/version upgrades.
- [ ] Provisioning JSON/data source UIDs and filter rules are under version control.
- [ ] Viewers understand **annotations provide context, not causal proof**.

---

## 40. Summary and References

To effectively **query annotations from data sources and filter by tags**, follow this decision chain:

1. **Pick the right events.** Deployments, rollbacks, maintenance, and alert transitions are meaningful events; continuous metric samples or every log error do not automatically make good annotations.
2. **Standardize events.** Know event time, point/region, text, tags, scope, unique ID, and source reliability.
3. **Query the right source/plugin.** Grafana built-in annotation source uses tag filters; SQL/Loki/Prometheus use dedicated query syntax and adapters. Never mix tag syntax with label syntax.
4. **Filter with accurate semantics.** Understand Match any (OR), Match all (AND), dashboard variables, custom `All`, environment/service scope, and UI limitations.
5. **Verify all the way to the marker.** Use absolute ranges, compare source events against query responses, schemas, and renders, then verify hover/click and access permissions.
6. **Investigate rather than rushing to conclusions.** Place annotations next to metrics, logs, and traces to form incident hypotheses; confirm root cause with independent evidence.

A great dashboard does not simply have many vertical lines—it has **the right markers, at the right time, for the right service and environment, with paths to evidence**.

Official documentation to reference for your deployed version:

- [Grafana — Annotate visualizations](https://grafana.com/docs/grafana/latest/dashboards/annotations/)
- [Grafana — Add or query annotations](https://grafana.com/docs/grafana/latest/dashboards/annotations/#add-an-annotation-query)
- [Grafana — Annotations HTTP API](https://grafana.com/docs/grafana/latest/developers/http_api/annotations/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Variable syntax and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/)
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/)
- [Grafana — PostgreSQL query editor](https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [PostgreSQL — Date/time functions and operators](https://www.postgresql.org/docs/current/functions-datetime.html)
