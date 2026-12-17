# Marking Deployments, Configuration Changes, and Incident Times in Grafana

## 1. Why Do Metric Charts Need Event Milestones?

During an on-call shift, an operator opens a Grafana dashboard and sees the HTTP 5xx rate for `checkout` jump from around 0.4% to 4.3%. The Time series shows the **magnitude** and **timing** of the increase, but it does not automatically answer key questions:

- Before errors spiked, did the team **deploy a new version**?
- Were there any changes to **configuration, feature flags, quotas, routing, or dependencies**?
- When was the incident **detected, declared, mitigated, and resolved**?
- Did any alert transition to firing or resolved during that window?
- After a rollback, did errors drop because of the reverted change or due to something else?

An **annotation** places a **timestamp marker** or a **time range** onto a chart so operational events can be compared alongside metrics, logs, and traces. A vertical line at 10:05 can indicate when a deploy occurred; a shaded region from 10:18 to 10:46 can represent the confirmed incident coordination window.

This lesson belongs to the **Annotations and Alerts** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query/visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; and use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **point annotations** and **region annotations**, and know how to use them for deployments, configuration changes, incidents, rollbacks, and other milestones.
2. Design event records with **standard timestamps, event types, service/environment, authoritative sources, tags, and evidence links**.
3. Create/display annotations manually or from **event sources** when supported by the version/data source; know how to verify queries, filters, and permissions.
4. Understand the boundaries between **dashboard annotations**, **alert rule metadata**, **alert state**, **incident timelines**, and **actual data state**.
5. Correlate deployment/configuration changes with Prometheus metrics, Loki logs, and Tempo traces **without mistaking temporal correlation for causation**.
6. Verify time accuracy, timezones, late-arriving events, clock skew, retention, duplicates, security, and provisioning.
7. Complete an exercise going from creating markers to building a verifiable timeline sufficient for a postmortem.

> **Key principle:** An annotation is **context/evidence about a recorded event**, not a calculation from a Time series, and **it does not trigger alerts on its own**. A deploy marker near a spike only forms a **hypothesis to investigate**—it is not enough to conclude the deploy caused the error.

## 2. Distinguishing Annotations, Alerts, and Source Events

These concepts can appear side by side on a dashboard, yet they are not identical.

| Component | Nature | Example | What It Does **Not** Guarantee |
|---|---|---|---|
| **Dashboard annotation** | Time marker/region with text/tags for viewer comparison | "Deploy checkout v2.4.1 at 10:05" | Not automatically an alert or written into metric backends |
| **Deployment/audit event** | Record confirmed by CI/CD, GitOps, or config system | Deployment job succeeded, ConfigMap updated | Does not appear in Grafana automatically unless connected |
| **Incident event** | Response-process milestone | Incident declared 10:18; resolved 10:46 | Does not prove the service recovered at the exact ticket-close time |
| **Alert rule** | Rule evaluating data on a schedule, condition, and state | 5xx ratio exceeded threshold for a defined period | Not synonymous with a manual annotation |
| **Alert notification** | Message sent to a contact point per routing | On-call page or incident message | Does not guarantee a recipient read or acted on it |
| **Alert rule annotation metadata** | Fields like summary/description/runbook URL attached to an alert | "HTTP 5xx elevated on checkout" | Not a time-marker annotation like a dashboard annotation |

**Terminology note:** In **Grafana Alerting**, the word *annotations* can also refer to **key/value metadata on an alert rule**. In this lesson, **"annotation marker"** mainly refers to **events displayed on the dashboard time axis**. Identical names do not mean they share the same records, API, or lifecycle.

### 2.1. How Can Alerting Appear on the Time Axis?

Depending on **Grafana version, data source, annotation query setup, and alert history storage**, a dashboard may display alert state events or require querying a source that stores alert history. **Do not assume** every firing alert automatically creates a dashboard annotation on every panel. Verify on the specific instance.

During an investigation, distinguish these timestamps:

- **Metrics began degrading:** determined by telemetry source, scrape/ingest, and query.
- **Alert rule entered firing:** depends on evaluation interval, pending period, condition, and data.
- **Notification sent:** depends on routing, group wait, schedules, and integration connectivity.
- **On-call declared an incident:** an operational action recorded separately.

These timestamps may legitimately differ; do not merge them into "incident started" without defining what each means.

## 3. Two Marker Forms: Instant Events and Time Ranges

### 3.1. Point Annotations

Use when an event has a **single specific timestamp or representative milestone**:

- Deploying an image/version to production.
- Applying a confirmed configuration change.
- Toggling a feature flag.
- Starting a rollback, restarting a service, or running a migration.
- Detecting/declaring/closing an incident as **separate milestones**.

On compatible charts, a point annotation usually appears as **a vertical tick/line on the time axis**, with tooltip text/tags on interaction. Do not write only "deploy"; specify **service, environment, version/change ID**, and data source.

### 3.2. Region Annotations

Use when an event has a **meaningful start and end time**:

- A **multi-step deployment** window from job start until rollout completion.
- An approved **maintenance window**.
- An **active incident** window from declared to resolved per workflow.
- A recorded rollback or canary evaluation window.

A region lets viewers see **both duration and span**, unlike a single line. If the end time is unknown, **do not invent a duration**. You can mark "ongoing" in incident management, or use a start marker and update once resolved, depending on tool capabilities.

### 3.3. Distinguishing Event Time from Query Scope

A deploy at 10:05 remains **one event**. Whether the dashboard shows "Last 1h" or "Last 24h" only determines **whether that event is visible in the window**, not the event's timestamp. An incident region starting at 09:50 and ending at 10:30 **crosses the boundary** of a 10:00–10:15 time range; the annotation query system must support **overlapping intervals**, not just events whose start lies inside the window.

## 4. Designing a Trustworthy Event Record

If an annotation simply says "Fixed," a week later it is hard to tell what actually happened. Standardize an **event contract**.

| Recommended Field | Meaning | Example |
|---|---|---|
| `event_id` | Unique identifier for deduplication and lookup | `deploy-checkout-20261208-042` |
| `event_type` | Event category from a controlled vocabulary | `deployment`, `config_change`, `incident`, `rollback` |
| `occurred_at` | Time the event **actually occurred**, in UTC | `2026-12-08T03:05:00Z` |
| `ended_at` | End time if a region | `2026-12-08T03:46:00Z` |
| `recorded_at` | When the system recorded the entry | May be later than `occurred_at` |
| `environment` | Environment | `prod` |
| `service` / `cluster` | Impact scope | `checkout` / `cluster-a` |
| `change_id` / `version` | Key linking to release/config audit | `CHG-1234` / `v2.4.1` |
| `summary` | Short summary without overclaiming | "Deploy checkout v2.4.1 completed" |
| `source` | System that produced the event | `ci_cd`, `gitops`, `incident_tool` |
| `reference_url` | Link to evidence/runbook/change record | Trusted internal URL in the org |
| `tags` | Consistent filtering/identification | `deploy`, `service:checkout`, `env:prod` |
| `status` (if any) | Verified outcome/status | `succeeded`, `failed`, `declared`, `resolved` |

**This is not a mandatory Grafana schema**: it is a **source-event model** to ensure complete data. A dashboard annotation may only support fields like **time/timeEnd, text, tags** plus dashboard/panel links; other fields can live in an event table or reference URL. Mapping depends on version and plugin.

### 4.1. Standardizing Tags

One convention could be:

```text
type:deploy
type:config
type:incident
service:checkout
environment:prod
cluster:cluster-a
change:CHG-1234
version:v2.4.1
```

Tags aid search/filtering and quick scanning; they do not replace **access permissions**. If `service:checkout` events exist across multiple clusters and you filter only by service, on-call may mix events across environments; therefore tenant/environment/cluster scope must be handled explicitly in the source and annotation query.

### 4.2. What Information Should Not Be Put in Annotations?

Avoid secrets, access tokens, configurations containing passwords, personal email addresses, sensitive log payloads, or customer data. Annotations are often readable by many dashboard viewers and may appear in exports/APIs or shared reports. **Linking to a permission-controlled change record** is generally better than copying full change details into text.

## 5. End-to-End Scenario: Deploy, Config Change, and Incident Response

Suppose the `checkout` service in `prod` has a CI/CD pipeline, a config audit source, and on-call coverage. On **2026-12-08**, all local times below are **Asia/Ho_Chi_Minh (UTC+07:00)**:

| Local Time | UTC | Event | Marker Type | Proper Recording |
|---|---|---|---|---|
| **10:05** | 03:05Z | Deploy `checkout v2.4.1` completed | Point | "Deploy completed", change ID and outcome |
| **10:12** | 03:12Z | Payment dependency timeout config changed | Point | "Config applied", config version/source |
| **10:17** | 03:17Z | Metrics show 5xx ratio begins rising | Measurement/observation; optional detection marker | Do not automatically label "deploy caused error" |
| **10:18** | 03:18Z | On-call declares `INC-204` | Incident region start | "Incident declared", incident link |
| **10:19** | 03:19Z | Alert rule transitions to firing | Alert event (if history source exists) | Record exact alert state, do not replace declared |
| **10:35** | 03:35Z | Config rollback started | Point/range start | "Rollback initiated" |
| **10:39** | 03:39Z | 5xx measurement drops to baseline | Measurement | Add query/histogram evidence |
| **10:46** | 03:46Z | Incident marked resolved | Incident region end | "Incident resolved" per process |

These milestones and IDs `INC-204`, `CHG-1234` are **hypothetical for learning**, not a real incident. In practice **the order may differ**, and late-arriving events should preserve both occurrence time and recorded time.

### 5.1. What Might a Timeline Look Like?

```mermaid
flowchart LR
    A["10:05<br/>Deploy v2.4.1"]
    B["10:12<br/>Config change"]
    C["10:17<br/>5xx spike"]
    D["10:18<br/>Incident declared"]
    E["10:35<br/>Rollback"]
    F["10:39<br/>Metrics recover"]
    G["10:46<br/>Incident resolved"]
    A --> B --> C --> D --> E --> F --> G
```

On a Time series chart, **lines** mark deploy, config change, and rollback; a **region** spans 10:18–10:46 for the incident; the metric line shows the error rate over time. The diagram above only represents **recorded sequence**, not a causal graph.

### 5.2. Reading Events Without Jumping to Conclusions

If 5xx increases 12 minutes after deploy and 5 minutes after a config change, there are **at least two hypotheses**. Concluding root cause requires evidence:

1. Compare metrics across versions/pods and before vs. after each milestone, ruling out traffic shifts.
2. Check error logs by `service, environment, route, dependency`.
3. If a real `trace_id` exists, inspect Tempo traces to identify where timeouts occur.
4. Inspect change diffs, config audits, and rollout status; confirm which change actually took effect on pods.
5. If rollback appears to restore health, check **concurrent factors** (traffic, dependencies, rate limits, scaling) and verify whether recovery holds.

**"After this" does not mean "because of this."** Annotations guide queries and record sequence, but they are not causal proof on their own.

## 6. Choosing Standard Time Representations: Local, UTC, Epoch Milliseconds

### 6.1. One Instant, Multiple Representations

For example, deploy **2026-12-08, 10:05 UTC+07:00** corresponds to:

```text
Local time:      2026-12-08 10:05:00 Asia/Ho_Chi_Minh
ISO 8601 UTC:    2026-12-08T03:05:00Z
UTC offset ISO:  2026-12-08T10:05:00+07:00
```

All three represent **the exact same instant**. Grafana may display the axis in browser timezone, UTC, or a dashboard-configured timezone; **different displayed clock labels do not imply different events**.

Some annotation APIs use **epoch milliseconds**. To convert, use timezone-aware time handling rather than taking a bare `"10:05"` string and treating it as UTC.

```javascript
// Illustrates converting an ISO UTC timestamp to Unix epoch milliseconds.
const deployedAtMs = Date.parse("2026-12-08T03:05:00Z");
const incidentStartMs = Date.parse("2026-12-08T03:18:00Z");
const incidentEndMs = Date.parse("2026-12-08T03:46:00Z");
// Use the numeric result in the actual API/schema supported by Grafana.
```

**Do not confuse seconds with milliseconds**: 1 second = 1000 milliseconds. Passing epoch seconds to an API expecting milliseconds puts markers around 1970 or outside the current time range.

### 6.2. Four Types of Timestamps to Distinguish

| Time Type | Meaning | Example Confusion Error |
|---|---|---|
| **Event occurred_at** | Actual time of deploy/config change | Job completed 10:05 |
| **Recorded/ingested_at** | When the system received the event | Audit log arrived 10:08 |
| **Metric sample/event timestamp** | Time represented by telemetry | Prometheus scrape sample 10:17:30 |
| **Alert evaluated/notified_at** | When rule evaluated or notification sent | Alert firing 10:19 |

If the CI/CD runner's clock drifts by 4 minutes, a marker may fail to align with a spike even when part of the same event chain. Check clock sync, timezone, and timestamp source; never drag a marker onto a spike just to make it look aligned.

### 6.3. Incident Regions and Overlapping Window Queries

An incident from 10:18–10:46 must appear even when the dashboard views **10:30–10:40**. If the annotation source filters only `start_time BETWEEN from AND to`, it will **miss** incidents that started before `from`. Proper overlap filtering rule:

\[
\text{event.start}\le \text{view.end}
\quad\land\quad
\text{event.end}\ge \text{view.start}
\]

Instantaneous points can be treated as `end = start`. For events without an end yet, define a clear policy: is the event still active, or is update data missing?

## 7. Choosing Creation Methods: Manual, Query, or Automation

| Creation Method | Pros | Risks/Limitations | When to Use |
|---|---|---|---|
| **Manual in Grafana** | Fast, captures on-call observations | Easy to miss events, mistype times, hard to standardize | Marking decisions/observations during investigation |
| **Annotation query from data source** | Leverages authoritative event/audit records | Requires suitable query/schema/permissions | Deploy, config change, incident feeds |
| **Grafana HTTP API or integration** | CI/CD/incident tools can push markers automatically | Requires auth, permission control, deduplication | Deploy completion, incident start/end |
| **Alert state/events from alerting source** | Preserves rule firing/resolved times more accurately than manual entry | Display varies by version/config | Comparing detection vs. incident |

These options are not always present on every instance. **Verify Grafana capabilities, dashboard type, data source, and API version** before implementing. Menu names, request formats, and display mechanisms vary; never import an example schema verbatim without verification.

### 7.1. Which Events Should Be Entered Manually?

Suitable for **on-call human decisions**:

- "10:18 – Incident declared – INC-204".
- "10:28 – Traffic shifted to backup per incident commander decision".
- "10:46 – Incident resolved; monitoring for 30 more minutes".

**Deploy/version/config hash** details should come from CI/CD/audit when available, since manually typing "just deployed" easily introduces wrong timestamps, missing build numbers, or duplicate entries.

### 7.2. When Is Automation Needed?

With dozens of deploys per day, manual entry is unsustainable. An ideal pipeline:

```mermaid
flowchart TD
    C[CI/CD and GitOps<br/>deploy/config events]
    I[Incident tool<br/>declared/resolved]
    A[Alert state history<br/>firing/resolved]
    N[Normalize event<br/>UTC, ID, type, tags, URL]
    D{Supported annotation<br/>delivery method?}
    Q[Annotation query<br/>from event store]
    P[Grafana API/integration<br/>push annotation]
    G[Grafana dashboard<br/>Time series + event markers]
    C --> N
    I --> N
    A --> N
    N --> D
    D -->|Query data source| Q --> G
    D -->|API / integration| P --> G
```

This diagram is a **reference architecture**. Ingestion into Grafana must match the **API, permissions, retention, and schema** of the real system. Source records should remain independent enough for auditing and recovery if Grafana is migrated.

## 8. Creating Manual Annotations on a Dashboard

### 8.1. General Workflow

1. Open a dashboard with a **Time series** covering the time range around the event.
2. Check the **dashboard timezone** and confirm the exact timestamp from the source (do not rely solely on cursor position).
3. Find **Add annotation** or the panel/dashboard annotation creation action **if supported by the current version and permissions**.
4. Choose a **point** marker for an instant event or a **time range** if the UI supports regions.
5. Enter text following the pattern: **event type – service/env – version/change ID – verified outcome**.
6. Assign consistent tags, e.g., `type:deploy`, `service:checkout`, `environment:prod`.
7. Save and inspect the marker/tooltip on the chart; change the time range to verify timestamps do not shift wrongly.
8. Reload the dashboard and test with a viewer role; confirm who can create/edit/delete annotations.

**Do not hardcode shortcuts or menu paths**: annotation creation differs by Grafana version and visualization. If the UI does not support creating regions directly, use start/end point events per workflow or a supported query source instead of arbitrarily hacking JSON.

### 8.2. Writing Text That Does Not Mislead

**Good:**

> Deploy completed: `checkout v2.4.1`, `prod`, `CHG-1234`; CI/CD reported success at 10:05 (UTC+07). Source: approved change record.

**Avoid:**

> "10:05 – Deployed and caused 5xx error" before root-cause investigation.

Good text states **confirmed facts**, while hypotheses belong in tickets/postmortems marked **under investigation**. If noting "suspected config," write "Hypothesis: config timeout; unconfirmed" instead of turning a guess into a fact marker.

### 8.3. Business Meaning of an Incident Region

The 10:18–10:46 region can represent the **coordinated incident window**. It is not automatically the metric-error window, because errors may have begun at 10:17 and recovered at 10:39. Label it **"INC-204: declared → resolved"**, not "All requests failed for 28 minutes" if it actually marks incident management duration.

## 9. Annotation Queries from Event Sources

If deployments/configs/incidents are already stored in a timestamped system, Grafana can display them via an **annotation query** on supported data sources/plugins.

### 9.1. Mapping Diagram

A hypothetical event source contains:

```text
event_id | occurred_at | ended_at | event_type | service |
environment | summary | version | change_id | reference_url
```

Depending on plugin capabilities, an annotation query may require mapping **time**, **timeEnd**, **title/text**, **tags**, and **scope**. There is no **universal SQL schema** across all plugins or versions. The query below demonstrates **correct overlapping-range filtering**, not a guarantee that pasting it into any annotation editor will run.

### 9.2. Illustrative PostgreSQL Example for Event Range Logic

Suppose `observability_change_events` uses `TIMESTAMPTZ` for `occurred_at` and `ended_at`:

```sql
SELECT
  event_id,
  occurred_at AS event_start,
  ended_at AS event_end,
  event_type,
  service,
  environment,
  summary,
  change_id,
  reference_url
FROM observability_change_events
WHERE occurred_at <= $__timeTo()
  AND COALESCE(ended_at, occurred_at) >= $__timeFrom()
  AND environment = 'prod'
  AND service = 'checkout'
ORDER BY occurred_at;
```

In a **Grafana PostgreSQL plugin supporting these time macros**, `$__timeFrom()` and `$__timeTo()` expand to the dashboard time boundaries. The table/field layout is **hypothetical for study**. Verify **annotation field mapping and query mode** in the real plugin/version; if only point markers are supported, you may need separate start/end events or another mechanism.

### 9.3. Incorrect Filtering Drops Events

The condition:

```sql
WHERE occurred_at BETWEEN $__timeFrom() AND $__timeTo()
```

works for **point events**, but is **insufficient** when displaying an ongoing incident that started before the window and overlaps the view. If a region vanishes at 10:30 because it started at 10:18, inspect **overlap logic** rather than assuming the incident was deleted.

### 9.4. Retrieving Events from Loki / Log Sources

A CI/CD pipeline might emit structured logs for `event_type=deploy`. If the Loki/Grafana plugin supports using log results as annotation queries or an appropriate correlation mechanism, events can be queried as:

```logql
{job="deployment-events", environment="prod"} |= "checkout"
```

This is a **LogQL log query**, not a guarantee that every log result automatically becomes an annotation. Configure/map time/text/tags per available data source features; prefer **structured fields** like `service`, `event_type`, and version rather than substring matching that can collide.

If CI/CD events are not shipped to Loki or the plugin lacks that annotation query support, use a verified event store/API. **Do not create annotations from an arbitrary unverified log line**.

## 10. Pushing Annotations from CI/CD or Incident Tools via API

Some Grafana versions provide an **Annotations HTTP API** to create, query, or manage annotations. When automating, verify the **actual endpoint, request schema, permissions, service account token, and behavior** of your version/instance.

### 10.1. Example JSON Body for a Deploy Milestone

The example below illustrates **common fields** for creating an annotation; UID/version values are hypothetical:

```json
{
  "dashboardUID": "checkout-ops-demo",
  "time": 1796699100000,
  "tags": [
    "type:deploy",
    "service:checkout",
    "environment:prod",
    "change:CHG-1234"
  ],
  "text": "Deploy completed: checkout v2.4.1; change CHG-1234."
}
```

Here `time` is **UTC epoch milliseconds** for **03:05Z, 2026-12-08**. A commonly seen endpoint is `POST /api/annotations`; consult the **official documentation for your deployed Grafana version** for required fields and permissions. Never send requests to production just to test an illustrative body.

### 10.2. Example JSON Body for an Incident Region

```json
{
  "dashboardUID": "checkout-ops-demo",
  "time": 1796699880000,
  "timeEnd": 1796701560000,
  "tags": [
    "type:incident",
    "service:checkout",
    "environment:prod",
    "incident:INC-204"
  ],
  "text": "INC-204: declared 10:18; resolved 10:46 (UTC+07)."
}
```

`timeEnd` specifies the end milestone **if supported by that version's endpoint and region feature**. If the API/renderer does not display regions as intended, use an **event-store annotation query** or two point markers per the supported contract.

### 10.3. Proper Integration Must Handle Idempotency

CI/CD may retry a webhook after a timeout: one deploy will create **two or three identical annotations** if the integration blindly sends POST on each retry. Therefore:

1. Use a **stable event ID** from the deployment/config/incident.
2. Track event ID ↔ annotation ID mappings in controlled storage, or use an idempotent upsert/query mechanism if supported by the API.
3. Verify event source, environment, and dashboard UID/organization before writing.
4. Send only when the exact business milestone occurs: **job started**, **rollout completed**, and **rollback initiated** are three distinct facts.
5. Limit retries, log errors without tokens, and monitor delivery failure rates.
6. Ensure late-arriving events are written at their original **occurred_at** rather than the current POST time.

Do not generate a new random `request_id` per retry as a deduplication key; keep the ID of the **same business event**.

### 10.4. The API Does Not Replace an Audit System

Pushing markers to Grafana does not mean source audit records, deployment logs, or incident records are archived long-term. **Authoritative sources** must still be maintained; Grafana serves visualization and investigation. When migrating instances, backing up/importing/provisioning annotations may require separate procedures depending on storage/version, and **annotations are not automatically included in dashboard JSON**.

## 11. Selecting Dashboard, Panel, and Marker Scope

### 11.1. Dashboard-Wide Marker or Single Panel?

A checkout deploy can affect **multiple panels**: 5xx, p95 latency, throughput, and pod restarts. If an annotation is scoped too narrowly to one panel, on-call engineers may miss it when looking at other charts.

Conversely, a staging deployment should not appear on **every production dashboard** just because both share the name `checkout`.

Choose scope based on:

- Correct **service/namespace/environment**;
- Dashboard UID and panel ID if supported by the annotation mechanism;
- Query tags and time;
- Organization/tenant/permissions;
- Annotation visibility support in the specific visualization.

### 11.2. One Event Can Affect Multiple Services

For example, upgrading a shared ingress or changing service mesh config is an **infrastructure event**; a marker tagged only `service:checkout` can obscure impact on `payment` and `catalog`. For system-wide events, use **`scope:cluster` or `component:ingress`** and link affected services by rule, rather than cloning the event into misleading per-service deploys.

### 11.3. Annotation Query Filters

Suppose a dashboard has `environment` and `service` variables. If the plugin supports variable interpolation in annotation queries, ensure:

- Actual value `checkout` differs from display text "Checkout API".
- Multi-value selections are not passed as **a single literal string** in the query.
- `Include All` does not inadvertently pull another tenant's events.
- Tag/label filters do not break on regex or SQL escaping.
- If multiple environments are allowed on one dashboard, annotations carry explicit scope labels.

**Variables and tags are not access control.** The backend/source must block unauthorized access even if the URL contains `var-environment=prod`.

## 12. Reading Annotations on Time Series Charts

### 12.1. Always Separate Measurement Lines from Milestone Markers

A Time series of 5xx ratio may show:

- **Numeric line:** raw query values (e.g., `0.043`) formatted as **4.3%**;
- **Point annotation lines:** deploy/config/rollback timestamps;
- **Region annotation:** declared→resolved window;
- **Alert/event markers:** if supported by configuration and version;
- **Tooltip:** description, tags, and link to change/incident.

Annotations **do not create data points** in Prometheus, do not fill `No data` gaps, and do not alter thresholds. If a dashboard shows a prominent shaded region, do not interpret the entire region as continuous 5xx errors; it may simply represent **incident response duration**.

### 12.2. When Markers Do Not Align on the Chart

1. Compare the **original UTC timestamp** with the time axis and Grafana timezone.
2. Check whether the API/plugin expects epoch **milliseconds** or another unit.
3. Verify dashboard **From/To** covers the marker.
4. Check the annotation query and `service/environment/tags` filters.
5. Verify the marker is attached to the right dashboard UID/panel/scope.
6. Verify read permissions for annotations and the data source.
7. Reload/refresh using built-in controls; account for caching or event ingestion lag.
8. For regions, check whether the query fetches **overlapping intervals**.

**Never edit a timestamp just to align a marker with a 5xx peak.** If the clock source is wrong, fix clock sync/event logging and document the confirmed offset.

### 12.3. Handling Clustered Markers Close Together

Deploy, config change, alert firing, and incident declared can all land within one minute. To handle this:

- Use consistent **tags/types** and specific tooltips;
- Keep only **key events** on overview screens, with details in a dedicated view;
- Limit query volume/event counts over wide time ranges;
- Provide click/navigation per event instead of relying on hard-to-distinguish colors;
- Do not rely on **color** as the sole signal for color-vision-deficient users;
- Verify the actual UI on small/kiosk screens if used during shifts.

## 13. Correlating Annotations with Prometheus Metrics

Suppose Prometheus has counter `http_requests_total{service,environment,status}`. First verify metric/labels in Explore.

### 13.1. HTTP 5xx Ratio Over Time

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

The result is a **0–1 ratio** when populations match and the denominator is valid. If raw is `0.043`, Grafana Unit **Percent (0.0–1.0)** renders **4.3%**. A 10:05 deploy annotation does not alter this formula; it provides context to compare before and after the milestone.

### 13.2. Comparing with Throughput and Version Labels

A 5xx ratio spike at very low traffic does not carry the same impact as a spike at high traffic. View in parallel:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

If metrics are properly instrumented with version/rollout labels, you can split by version to see whether canary or old pods are affected. **Do not assume** every metric has `version`: verify the schema, avoid excessive cardinality, and avoid mixing traffic across distinct populations.

### 13.3. Rate Windows Can Make Spikes Appear Offset from Markers

`rate(counter[5m])` computes values from a window of **multiple samples preceding the evaluation time**, so a change at 10:12 can affect a smoothed/lagging rate curve. Additional factors include:

- Scrape interval, query step, downsampling;
- Metrics ingest latency;
- Timezone/clock skew;
- How the chart interpolates points and renders tooltips.

Do not force a marker to shift to where a line crosses a threshold when two sources have different time semantics.

## 14. Correlating Annotations with Loki Logs and Tempo Traces

### 14.1. Loki: Finding Logs After a Change

Suppose Loki has stream labels `service` and `environment`:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Zoom into **10:05–10:46** and inspect log events before/after the 10:12 config change. To measure timeout log rate:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The output is **log lines/second**, not HTTP requests/second. One request can emit multiple log lines; never apply HTTP 5xx ratio units/thresholds without proper calculation.

When searching for deployment events in Loki, verify the event log has accurate **timestamps and fields**; an application log saying "deploying" does not prove **deploy completed**. Obtain completion timestamps from CI/CD/GitOps audit.

### 14.2. Tempo: Inspecting Dependencies and Individual Requests

Illustrative TraceQL finding `checkout` traces:

```traceql
{ resource.service.name = "checkout" }
```

A log containing a valid `trace_id` can link to Tempo Trace view if Loki derived fields/Tempo and permissions are configured. Remember:

- A Trace ID identifies **one trace**, distinct from an annotation event ID.
- One slow trace is **evidence for one specific request**, not representative of service-wide p95.
- Traces may be missing due to sampling, retention, ingest delay, or propagation failures.
- A config-change annotation only helps **form a hypothesis**: inspect relevant spans/dependencies and cross-check across other requests.

### 14.3. Investigation Path Anchored by Milestones

```mermaid
flowchart TD
    A[Annotation: config change 10:12]
    B[Prometheus: 5xx ratio<br/>and requests/s 10:00-10:50]
    C{Relevant change<br/>after milestone?}
    D[Compare version/route/pod labels<br/>and dependency metrics]
    E[Loki: timeout/error logs<br/>same service/env/range]
    F[Tempo: real trace_id<br/>and dependency spans]
    G[Change diff and rollback outcome<br/>+ counter-hypotheses]
    H[Write evidence-backed conclusion<br/>or mark undetermined]
    A --> B --> C
    C -->|Yes or suspected| D --> E --> F --> G --> H
    C -->|Unclear| G --> H
```

When metrics recover before the incident is resolved, do not shrink the incident annotation region to match the 5xx curve. You can add **"metrics recovered 10:39"** as an observed-event marker while the incident stays active for follow-up and verification.

## 15. Alerting: From Detection to Incident and Annotation

### 15.1. Alert Milestones Have Distinct Semantics

Suppose a rule has condition `5xx ratio > 3%` with a 2-minute pending period (example only, not a default config):

1. Metric crosses threshold while data is present.
2. Rule **evaluates** on its evaluation interval.
3. Rule may transition through pending and then firing once the condition holds per rule logic.
4. Notifications are dispatched per contact point policies, mute/silence, grouping, and timing.
5. On-call acknowledges and declares an incident if needed.
6. Rule resolves when the condition no longer holds per evaluation logic; the incident may still remain open.

Timestamps can differ. An **alert firing** marker comes from rule state and should not be renamed **incident start**; likewise, **alert resolved** is not automatically **incident resolved**.

### 15.2. Annotation Text Does Not Send Notifications

Writing "P1 5xx alert" as a dashboard annotation **creates no rule**, runs no periodic query evaluation, routes to no on-call engineer, and guarantees no delivery.

Conversely, an alert rule's `summary`, `description`, or `runbook_url` annotations clarify alert messages, but those fields **are not automatically deploy/config markers**. To show alert state on a dashboard, configure a query/display mechanism supported by your version.

### 15.3. Do Not Use Panel Colors as Alert History

A Stat threshold only changes visual coloring when values exceed a limit. It does not prove alert firing occurred, much less that notifications were delivered. For postmortems, cross-check **alert state history, notification logs, rule definition/evaluation timing**, and the incident timeline.

## 16. Automating Deploy/Config Milestones from Authoritative Sources

### 16.1. CI/CD: Choosing "Started" vs. "Completed"

A pipeline may have phases:

```text
10:02 Pipeline started
10:05 Image deployed / rollout completed
10:07 Readiness checks passed
10:12 Config change applied
```

If an annotation only states **"deploy at 10:02"**, on-call may mistakenly assume all traffic shifted to the new image when the pipeline began. Convention should record accurately:

- **deploy-start** when rollout begins;
- **deploy-complete** when the deployment system confirms completion;
- **readiness-verified** when health checks pass;
- **rollback-start/rollback-complete** as separate events.

You do not need to show all of them on overview dashboards if too noisy; show **completion** or a rollout region on detail dashboards.

### 16.2. A Config Change Is More Than a Commit

A Git commit changing a timeout at 10:10 does not prove the config was **applied to running pods** at 10:10. Distinguish:

- `commit_created`: change in source control;
- `change_approved`: approved;
- `config_applied`: deployment system confirmed application;
- `process_reloaded`: application reloaded config if required;
- `effective_version`: actual value now in effect.

Markers used to correlate runtime behavior should use the system-verified **effective timestamp**, or explicitly note limitations if only commit time exists. Tags/references should link to the diff/manifest/version.

### 16.3. Incident Tools as the Source for Incident Intervals

If an incident tool stores `declared_at` and `resolved_at`, that is usually the right source for an incident region. If on-call updates ticket status several minutes after actual recovery, keep both the **business-process event time** and **metrics recovery** in the timeline without overwriting one with the other.

### 16.4. Correcting a Mistaken Milestone

When an event is entered incorrectly:

1. Verify the authoritative source and exact timestamp.
2. Correct the annotation or source record per workflow/permissions.
3. Preserve an edit/audit trail if supported.
4. Avoid leaving **two annotations with the same event ID** at different times without marking one as superseded.
5. Check any reports or incident links pointing to the old timestamp.

## 17. Operating Dashboards: Filters, Scope, and Clutter

### 17.1. What Should Overview vs. Detail Dashboards Show?

| Screen | Priority Markers | Rationale |
|---|---|---|
| **System-wide Overview** | Major incidents, broad-impact deploys/configs | Avoid burying charts under hundreds of per-pod deploys |
| **Service Details** | Service/env deploys/versions, config changes, rollbacks, incidents | Ties specific changes to service SLIs |
| **Infrastructure Details** | Network, cluster, mesh, node configs/maintenance | Places infra-scoped milestones accurately |
| **Postmortem/Incident Review** | All confirmed milestones, alert states, decisions, rollbacks, recovery | Reconstructs clear sequence |

### 17.2. Source Events and Dashboard Variables

A dashboard has `service=checkout` and `environment=prod`. If a viewer switches to `catalog`:

- Annotation queries must filter the right source/labels;
- Manually created point annotations may be scoped rigidly to a dashboard/panel and **not automatically filter by the service variable**;
- Do not misread a `checkout deploy` annotation as a `catalog deploy` simply because the dropdown changed;
- If the dashboard allows Multi-value, define whether markers show for one, several, or all services;
- Limit event counts in wide windows without silently dropping critical incident milestones.

This is why **event records carrying service/environment/cluster fields** yield a more reliable annotation system than free-form text.

### 17.3. Display Rules Do Not Alter Source Data

Disabling/hiding an annotation query, filtering tags, or changing time ranges **does not delete** deploys/incidents from audit sources. Conversely, deleting a Grafana annotation via UI/API does not remove a rollback or incident from the authoritative system.

## 18. Access Control, Security, and Retention

### 18.1. Viewer, Editor, Service Account

Dashboard viewers may only need **read annotations**; creating/editing/deleting requires appropriate permissions per organization/Grafana version. Automation should use a service account/token following **least privilege**. Never use a shared admin token just to push CI/CD markers.

If an annotation query reads an event store, query permissions on the **data source** itself must also be restricted by environment/tenant. Tags like `env:prod` or `service:checkout` do not stop someone who can edit queries from reading another tenant.

### 18.2. Milestone Content Can Be Sensitive

Do not include:

- Tokens/secrets/full configs;
- Order numbers, PII, or customer log payloads;
- Unapproved vulnerability exploit details;
- URLs containing credentials in query strings;
- Change records from another tenant on shared dashboards.

Instead, record the **change ID/ticket ID** and link to an RBAC-protected system with minimal necessary title/tags. When clicked, the target system must enforce permissions independently.

### 18.3. Retention and Auditing

Retention of **Grafana annotations**, **audit records**, **Prometheus metrics**, **Loki logs**, and **Tempo traces** may differ. Seeing a deploy marker today does not guarantee metrics or traces will still exist six months later. For postmortems, record:

- Absolute From/To range and timezone;
- Change IDs, incident IDs, versions, and event sources;
- Snapshots/figures or reproducible queries per policy;
- Evidence from logs/traces while within retention;
- Verified facts separated from unproven hypotheses.

**Do not treat annotations as incident backups.** Follow organizational evidence-preservation and archival policies.

## 19. Provisioning, Dashboard-as-Code, and Version Testing

### 19.1. Three Configuration Layers to Review

1. **Dashboard/panel:** time range, variables, visualization, dashboard-supported annotation query configs.
2. **Event source/automation:** CI/CD, config audit, incident tool, API tokens, event schema, mapping, and retries.
3. **Permissions/retention:** who can create/edit/delete, data source tenants, event history, backup, and storage.

A provisioned dashboard JSON can **carry annotation query configurations**, but **there is no guarantee manual/API-created annotation records live inside that JSON**. Depending on storage/version, annotation data may require its own backup/migration plan.

### 19.2. Environment Compatibility Checks

| Component | What to Verify |
|---|---|
| Grafana version | Whether manual/region UI and required endpoints are supported |
| Dashboard schema | Whether annotation query configs export/import cleanly |
| Plugin/data source | Whether SQL/Loki/Prometheus annotation query modes and field mappings are supported |
| API | Whether endpoint/body/status/auth are compatible |
| Alert state events | Whether state history and overlay mechanisms exist in that version |
| Provisioning | Whether it overwrites UI edits or drops annotation queries |
| UID/panel ID | Whether markers attach to the wrong dashboard after clone/import |
| Permissions | On-call/viewers and automation only see/create within proper scope |

**Do not invent custom JSON keys** to "enable" an unsupported feature. Configure on a test dashboard, export from the **target instance itself**, verify, and then provision to production.

### 19.3. Avoid Single Dependency on the Annotation System

Even with automated dashboard annotations, deploy/incident processes still need **independent source systems**. If Grafana loses connectivity or the annotation data source fails, deployment pipelines and incident records must still log timestamps and IDs so they can be re-ingested upon recovery.

## 20. Troubleshooting: Why Milestones Don't Appear or Mislead

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Deploy happened but no line appears | Annotation not created, query disabled, or wrong scope | Cross-check CI/CD event, annotation query/API, dashboard UID |
| Line appears shifted 7 hours | Wrong local-to-UTC conversion | Compare `2026-12-08T03:05:00Z` with 10:05 +07 |
| Line appears in 1970 | Epoch seconds passed instead of milliseconds | Check API units and timestamp |
| Marker shows on staging instead of prod | Tags/scope/annotation query not filtering env | Check event source and selectors |
| Incident 10:18–10:46 missing in 10:30–10:40 view | Query filters only start within window | Fix **interval overlaps** logic if source/plugin supports |
| Three identical deploy markers | CI/CD retries created duplicate records | Check event ID, idempotency, API responses |
| Tooltip says "deploy completed" while rollout still runs | Emitted from pipeline started | Choose right business milestone, inspect CI/CD phases |
| Spike precedes config marker by a few minutes | Clock skew, ingest lag, or marker uses `recorded_at` | Compare `occurred_at` vs. `recorded_at` and source lag |
| Alert fired but no annotation shown | Alert rule does not auto-map to dashboard annotation in this config | Check alert history and annotation query/version |
| Milestone present but 5xx query shows no data | Dashboard range/scope, scrape, retention, or permissions | Check Explore/query/raw data before concluding |
| Viewer cannot open change URL | RBAC on target system | Check target link and permissions, do not bypass |
| Too many markers clutter chart | High event verbosity or wrong tag filter | Group by type/scope, restrict intentionally |
| Cloned dashboard lacks markers | Different UID/panel linkage or provisioning | Check UID/query config/data storage |
| Metric recovers at 10:39 but region runs to 10:46 | Region represents **incident lifecycle**, not continuous error | Label region accurately and add "metrics recovered" marker |

### 20.1. Layered Diagnostic Flow

```mermaid
flowchart TD
    A[Annotation missing, shifted, or duplicated]
    B{Source event real<br/>with accurate timestamp?}
    C[Check CI/CD, config audit,<br/>incident tool, clock/UTC]
    D{Event reached Grafana<br/>or query source?}
    E[Check API response, auth,<br/>annotation query, retries]
    F{Scope, time range,<br/>and filters right?}
    G[Check dashboard/panel UID,<br/>tags, region overlap, variables]
    H{Metric/log/trace sources<br/>in matching scope?}
    I[Check query/time semantics,<br/>sampling, freshness, retention]
    J[Correlate timeline, link evidence,<br/>and note hypotheses separately]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

**The goal of verification** is to determine whether the annotation is wrong, telemetry is missing, or there is truly no relationship between the event and the spike. Never use a missing marker as proof that "no deployment occurred."

## 21. Pre-Production Test Matrix

| Case | Action | Expected Result |
|---|---|---|
| Point deploy | Create 10:05 +07 marker | Vertical line at 03:05Z on matching axis |
| Point config change | Create 10:12 +07 marker | Has event ID, standard text, and tags |
| Incident region | Create 10:18–10:46 region | Region spans exact two timestamps; not assumed continuous error |
| View slices region | Select 10:30–10:40 | Region still queried/shown if overlap mechanism supported |
| Relative range shifts | Switch Last 1h to yesterday's absolute | Marker retains original timestamp |
| Viewer in UTC | Another user opens dashboard | Same instant despite different clock labels |
| Multi-service | Switch checkout to catalog | Event not misattributed to wrong service |
| Multi-env | Switch prod to staging | Prod deploys stay out of scope per design |
| API retry | Resend same event | No unintended duplicate markers |
| Late-arriving event | POST at 11:00 for 10:05 event | Marker still sits at 10:05 if using `occurred_at` |
| Alert firing | Cross-check alert history | Does not confuse firing, notified, declared |
| Telemetry loss | Temporary missing scrape/log | Marker stays clear as event; metric not forced to 0 |
| Insufficient permission | Use restricted viewer account | Cannot view/edit events beyond permissions |
| Clone/provision | Deploy dashboard to test instance | Annotation query/UID/permissions verified |

## 22. Hands-On Exercise: From Deployment Event to Postmortem Timeline

**Hypothetical context:** `checkout` in `prod` has Prometheus, Loki, Tempo, and a deploy/config audit source. On **2026-12-08**, `v2.4.1` deployment completed at 10:05, timeout changed at 10:12, 5xx started rising at 10:17, incident `INC-204` declared at 10:18, rollback at 10:35, metrics recovered at 10:39, and incident resolved at 10:46 (all UTC+07).

### Part A — Standardize Events

1. Create an event table with `event_id, occurred_at, ended_at, type, service, environment, summary, source, change_id`.
2. Convert all timestamps to ISO UTC; verify 10:05 +07 deploy is `2026-12-08T03:05:00Z`.
3. Classify point events: deploy, config change, rollback; incident is the declared→resolved interval.
4. Define tags such as `type:deploy`, `service:checkout`, `environment:prod`, `incident:INC-204`.
5. Verify every event has an evidence source and contains no secrets or customer data.

### Part B — Create Annotations

6. On a test dashboard, place an `HTTP 5xx ratio` Time series covering 09:55–10:55 +07.
7. Manually add the 10:05 deploy marker and 10:12 config-applied marker **if supported by the UI**.
8. Create the 10:18–10:46 incident region, or two start/end point markers if regions are not supported.
9. Attach title/tags/links to the change record and incident record; verify tooltip accuracy.
10. Toggle the annotation query off/on, change time ranges, and reload the dashboard; distinguish hidden vs. deleted events.
11. If the test environment provides the API, create a deploy event using an example body adapted to the exact version/schema; do not use real tokens in documentation.

### Part C — Cross-Signal Correlation

12. In Explore Prometheus, query 5xx ratio and throughput with matching `service/environment` and a 5-minute window.
13. Check whether the spike starting at 10:17 statistically aligns with deploy/config; state **two competing hypotheses**.
14. In Loki, search timeout logs in the same window and check timestamps and labels.
15. If logs contain a trace ID, open Tempo; note observations strictly for that request without turning one trace into service-wide p95.
16. Compare the 10:35 rollback with 10:39 metric recovery, checking load/traffic shifts or other systems before concluding rollback was the cause.

### Part D — Alerting, Permissions, and Deployment

17. Compare alert firing/notification with incident declared; explain why timestamps may differ.
18. Test a viewer without annotation-edit permissions; verify dashboard/data source RBAC is not bypassed.
19. Simulate an API retry for an event with the same ID and explain how duplicate markers are prevented.
20. Test cloning/importing the dashboard to a test instance; verify UIDs, annotation queries, event storage, and rendering.
21. Set an absolute From/To for reporting; verify with an account set to UTC timezone.
22. Write a postmortem timeline separating **facts**, **hypotheses**, **decisions**, and **resolutions** with evidence links; note anything that could not be verified.

### Grading Criteria

| Competency | Required Evidence |
|---|---|
| Point vs. region | Deploy/config are points; incident declared→resolved is a region |
| Time handling | Correct ISO UTC/offset, no seconds vs. milliseconds confusion |
| Event contract | Includes source, ID, scope, type, tags, and suitable reference |
| Source data | Distinguishes `occurred_at` from `recorded_at` |
| Integration | Knows differences among manual, annotation query, and API |
| Alerting | Does not treat annotations as alert firing/notifications |
| Correlation | States multiple hypotheses; does not assert causation by timing alone |
| Multi-signal | Correlates PromQL, LogQL, TraceQL in proper scope |
| Permissions & retention | No secret leaks; backend/incident tool enforces access |
| Operations | Tested filtering, overlap, duplicates, import/provisioning, and postmortem |

## 23. Self-Check Questions

1. Functionally, how does a deploy annotation differ from an alert rule?
2. Why is **alert rule annotation metadata** not automatically a chart timeline marker?
3. Deployment started at 10:02 and completed at 10:05: which milestone is more appropriate for correlating runtime changes, and why?
4. Incident declared 10:18, metrics recovered 10:39, ticket resolved 10:46: which span should the incident region use if defined as declared→resolved?
5. Why can a 10:18–10:46 region vanish if the annotation query only filters starts within 10:30–10:40?
6. What time in Asia/Ho_Chi_Minh corresponds to `2026-12-08T03:05:00Z`?
7. Why can passing epoch seconds to an API expecting epoch milliseconds place a marker in 1970?
8. When CI/CD retries a webhook, what prevents three markers for one deploy?
9. Why does a Git commit at 10:10 not prove config took effect at 10:10?
10. A deploy line at 10:05, a spike at 10:17: can you conclude the deploy caused the spike?
11. Why does one trace with 800 ms latency not prove service p95 reached 800 ms?
12. When an annotation is hidden because a dashboard variable changed, is the event deleted from the audit system?
13. If an alert fires at 10:19 while on-call declared the incident at 10:18, do those timestamps contradict each other?
14. Why should access tokens or configs with secrets never be stored in annotation text?
15. When cloning a dashboard to a new UID, what must be checked so markers continue appearing?
16. Why should an absolute time range be used when writing a postmortem?

**Hints:** (1) marking context vs. evaluating conditions; (2) rule metadata is not an event marker; (3) verified runtime applied/completed milestone, optionally alongside start; (4) 10:18–10:46; (5) predicate did not check overlapping intervals; (6) 10:05 +07; (7) off by a factor of 1000; (8) stable event ID/idempotency; (9) commit differs from applied/reloaded; (10) no, only temporal correlation so far; (11) one sample differs from a percentile; (12) no; (13) no, different sources and meanings; (14) info can be viewed/exported/shared; (15) scope/UID/query/storage/permissions; (16) to reproduce the exact same incident.

## 24. Key Takeaways

**Marking deployments, configuration changes, and incident times** helps on-call view **when changes happened** next to **when symptoms appeared**, without turning Grafana into a root-cause conclusion engine. Use **point annotations** for deploys, configs, rollbacks, and point-in-time decisions; use **region annotations** for incidents/maintenance with reliable start/end timestamps. Standardize **UTC/epoch milliseconds, event ID, `occurred_at`, source, service/environment, tags, and references**; distinguish late-ingested events from late-occurring events. Annotations can be created manually, queried from event sources, or automated via API **when supported by the instance**; never confuse dashboard annotations with **alert rule annotations, alert firing, or notifications**. When correlating Prometheus, Loki, and Tempo, maintain accurate data, time ranges, sampling, permissions, and metric/log/trace semantics; never treat an event preceding a spike as causal proof. A good timeline is **reproducible, sourced, secret-free, and verifiable**.
