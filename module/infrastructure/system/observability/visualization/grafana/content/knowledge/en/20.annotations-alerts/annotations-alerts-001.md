# How Annotations Add Context to Data Changes

## 1. Goal: Turning a Chart Line into an Evidence-Based Investigation Story

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources. Learners use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents. In the **Annotations and Alerts** chapter, an *annotation* is a way to add **event markers and operational context** alongside measurement lines, helping on-call engineers understand **what changed around the time a metric shifted**.

Suppose the `checkout` dashboard shows p95 latency increasing from **180 ms to 920 ms** at 14:08 and the 5xx rate increasing from **0.2% to 6%** at 14:10. Looking at the two measurement lines, we see the symptoms, but we do not yet know whether a new version was deployed, a configuration was changed, traffic was shifted, or a database incident occurred at that time. An annotation:

> **14:00 — Deploy checkout v2.14.0** · env prod · cluster payments-a · change request link CHG-42

helps viewers form a hypothesis related to the deployment. However, **a deployment marker occurring before an error does not prove the deployment caused the error**; it is still necessary to inspect logs, traces, source changes, and affected/unaffected groups.

After this lesson, you will be able to:

1. Explain how an annotation differs from a **metric**, **log event**, **trace**, **dashboard variable**, and **Grafana-managed alert**.
2. Distinguish between **point-in-time** annotations and **time-range** annotations, and choose the right representation for an event.
3. Create, read, and verify annotations **manually** or **from queries** when supported by the Grafana version and data source.
4. Design **text, title, tags, event source, time, service/environment/region scope, and links** so others can use them effectively.
5. Correlate annotations with RPS, error rate, p95, saturation panels, Loki logs, and Tempo traces without confusing **temporal correlation** with **causation**.
6. Handle **timezones, ingestion lag, incorrect timestamps, overly dense annotations, inconsistent tags, edit permissions, and provenance**.
7. Complete a hands-on exercise marking deployments, incidents, rollbacks, and verifying recovery on a test dashboard.

> **Version limitations:** Actions for creating annotations, query annotation options, APIs, menu locations, and **alert state history** display mechanisms may vary by Grafana version, data source, and permissions. Check the UI and data of the system you are studying; do not assume every annotation creation method is automatically available on every dashboard.

## 2. Which Question Do Annotations Answer?

A standard dashboard answers "**what value, where, and when?**". Annotations add the question "**what notable operational event happened around that time?**".

| Data Layer | Example | Question Answered | Limitation |
| --- | --- | --- | --- |
| **Metric** from Prometheus | 5xx rate, requests/s, p95, DB pool pending | Magnitude and trend of change? | Does not explain the agent that caused the shift on its own |
| **Log** from Loki | `connection pool exhausted` at 14:09:32 | What specific event was recorded? | May be sampled, missing, or have duplicate lines |
| **Trace** from Tempo | Span checkout→db waiting 780 ms | Where did a specific request/span spend time? | One trace does not represent all requests; sampling/retention |
| **Annotation** | Deploy v2.14.0 at 14:00; rollback 14:17 | Which change/investigation milestone coincides with or is near the shift? | Is **context**, does not prove cause on its own |
| **Alert state/event** | Rule `checkout_5xx_high` entered Firing | Which condition did the alerting system evaluate? | Depends on rule, evaluation schedule, No Data/Error state |
| **Dashboard variable** | `environment=prod`, `service=checkout` | Which dataset is the viewer selecting? | Does not confirm annotations are also filtered correctly |

**An annotation is not a calculation**. Adding a "Deploy" line to a chart does not change the query, does not create a series, and does not fix an error rate with an invalid denominator. Nor does it automatically trigger notifications or incident workflows.

An annotation is valuable when others can verify the **event source** and understand its **scope**. Writing `Something changed` without service, environment, time, and details usually provides very little value.

## 3. Two Ways to Represent Time: Point and Range

A **point annotation** attaches to **a single point in time**, for example a deployment starting at 14:00 or an alert transitioning state at 14:10. A **region/range annotation** attaches to **an interval from start time to end time**, for example a maintenance window 14:00–14:20 or a confirmed impact period.

| Event | Appropriate Representation | What Needs to Be Recorded |
| --- | --- | --- |
| A new release was deployed at 14:00 | **Point** | When did the rollout actually complete/start? |
| Rollout lasted from 14:00 to 14:06 | **Range** if supported | Real start/end, do not equate with the time the deploy button was clicked |
| Feature flag change took effect at 14:03 | **Point** | Flag, scope, publicly permitted actor/change ID |
| Maintenance window 13:30–14:30 | **Range** | This is a maintenance schedule, not necessarily downtime for the entire window |
| Alert Firing 14:10, Resolved 14:22 | **State points or range** when source/feature supports | State changes differ from when the error actually started |
| Incident detected 14:12, confirmed ended 14:30 | **Well-defined range** | Detection time differs from actual impact duration |

**Do not create a range by guessing** if only one timestamp is known. If you know a deployment started but do not yet have an end time, use a point annotation or an **ongoing** status according to the appropriate feature, rather than arbitrarily drawing a 30-minute region.

Similarly, a **vertical line** for an event does not imply metrics will change at that exact same timestamp: in-flight requests, caches, queues, rolling pods, and collection lag can all introduce delay.

## 4. Illustrative Timeline: From Symptom to Hypothesis

**Hypothetical** scenario, same timezone `Asia/Ho_Chi_Minh`, date 2026-12-08:

| Time | Event/Observation | Source | Investigative Meaning |
| --- | --- | --- | --- |
| 13:55 | 5xx around 0.2%; p95 around 180 ms | Prometheus | Baseline before change |
| 14:00 | Start rollout of `checkout v2.14.0` | CI/CD deployment event | Configuration/runtime change annotation |
| 14:06 | Rollout completed | CI/CD/Kubernetes | Mark rollout region 14:00–14:06 if data is available |
| 14:08 | DB pool pending increases | Metrics | Clue about saturation |
| 14:09 | Some logs record DB timeout | Loki | Evidence for one error type |
| 14:10 | 5xx rises to 6%, p95 rises to 920 ms | Prometheus | Symptom and impact timing |
| 14:12 | Alert rule enters Firing | Grafana Alerting, if configured | Time the alerting system detected it |
| 14:17 | Rollback started | Change event | A potentially related recovery change |
| 14:20 | Errors drop and traffic returns to comparable levels | Prometheus | Verify effect after intervention |
| 14:23 | Alert transitions to Resolved | Alert state history | Rule state returned to normal |

```mermaid
flowchart TD
    A["13:55: baseline metrics stable"] --> B["14:00–14:06: rollout"]
    B --> C["14:08: DB pending rises"]
    C --> D["14:09: Loki timeout events"]
    D --> E["14:10: 5xx and p95 rise"]
    E --> F["14:12: alert Firing"]
    F --> G["14:17: rollback"]
    G --> H["14:20: metrics recover"]
    H --> I["14:23: alert Resolved"]
```

You can place **14:00, 14:06, and 14:17** markers on the chart with clear tags; Alert Firing/Resolved markers can also be shown if the annotation source or state history feature supports them. There is no need to annotate every datapoint like 5xx 6% because **that is a measurement already on the chart**; focus on events that **add context**.

## 5. Structure of a Verifiable Annotation

An operational annotation can include the following logical attributes; actual storage depends on Grafana/API/data source:

| Attribute | Example | Why It Matters |
| --- | --- | --- |
| **Timestamp** | `2026-12-08T07:00:00Z` | Exact timestamp for 14:00 UTC+7 |
| **End timestamp** if range | `2026-12-08T07:06:00Z` | Avoids turning a six-minute rollout into a single point when comparing progression |
| **Title/summary** | `Checkout rollout v2.14.0` | Short display, scannable by viewers |
| **Text/description** | `Deployment started in payments-a; change CHG-42` | States the event, does not assign cause before proof |
| **Tags** | `deploy`, `service:checkout`, `env:prod` | Groups/filters events if features and conventions support |
| **Scope** | service checkout, prod, cluster payments-a | Prevents staging events from appearing on prod dashboards |
| **Source** | CI/CD deployment event, change system, or creator | Identifies where evidence originates |
| **Reference** | Change ID, runbook, or approved link | Enables post-incident cross-referencing |
| **Actor/provenance** | Pipeline ID or authorized creator | Supports auditing and correcting wrong annotations |
| **Validity** | Confirmed, provisional, or corrected (per organization convention) | Distinguishes facts from hypotheses |

Example of a **conceptual event model**, not a payload used directly for every Grafana API:

```json
{
  "event_time_utc": "2026-12-08T07:00:00Z",
  "event_end_utc": "2026-12-08T07:06:00Z",
  "event_type": "deploy",
  "title": "checkout v2.14.0 rollout",
  "text": "Rollout window in prod/payments-a; change CHG-42",
  "tags": ["deploy", "service:checkout", "env:prod"],
  "service": "checkout",
  "environment": "prod",
  "reference": "CHG-42",
  "source": "ci-cd"
}
```

**Do not record secrets, access tokens, customer emails, or sensitive raw logs in text/tags/URLs**. Annotations may be shared with dashboard viewers and through integrated APIs/sources, so permissions and data policies must be respected.

## 6. Where Are Annotations in Grafana Created From?

In practice there are several ways to create/query annotations; they must be distinguished:

| Method | Data Originates From | Suitable For | What to Check |
| --- | --- | --- | --- |
| **Manual annotation** | User with permission to create/edit annotations | Recording investigation milestones, ad hoc deployments with evidence | Permissions, exact time, editing responsibility |
| **Query-based annotation** | Data source containing deployment/incident/change events | Automatically displaying structured events by time range | Query field mapping, refresh, scope variables, duplicates |
| **Annotations stored in Grafana** | Grafana annotation store/API if configured | Storing shared milestones for dashboards or system | Dashboard/panel association, tags, RBAC, retention |
| **Alert state annotations/history** | Some alert state change history mechanisms | Comparing when rules became Pending/Firing/Resolved | Not shown automatically in every panel/version by default |
| **External change/incident system** | CI/CD, ticketing, GitOps, or event pipeline | Source of truth for changes | Needs controlled integration, timestamps, and access control |

An **annotation query** defined at the dashboard level (where supported by the Grafana version) can return **multiple events matching the time range**. That differs from a person creating **a single manual annotation** directly during an investigation.

**Do not equate "an annotation appeared on the graph" with "Grafana sent an alert"**. A deployment annotation can appear without any alert; an alert can be sent while the dashboard has no corresponding annotation.

## 7. Creating Manual Annotations Following a Safe Workflow

On a practice dashboard where you have permission to edit or add annotations:

1. Open the dashboard and select a **time range** containing the event to mark.
2. Identify the **original timestamp** from CI/CD, change log, monitoring, or incident record. If the event has duration, determine start/end first.
3. Open **Add annotation** from chart interaction, the dashboard menu, or the editor area provided by **the version in use**.
4. Select the **exact timestamp or range**; do not rely on an approximate click position when an exact timestamp is available.
5. Enter a **short text/title**, e.g., `Deploy checkout v2.14.0 – prod/payments-a`.
6. Add **standardized tags** (`deploy`, `service:checkout`, `env:prod`), if supported by the UI.
7. Add a **reference to an approved change ID/runbook** if the text/link input supports it safely.
8. Save the annotation, inspect the **marker/region** on the chart, and open details to verify.
9. Test changing **time range and timezone**: does the event appear in the right interval?
10. Test with a Viewer account or appropriately scoped user to verify annotations are visible and editable according to permissions.

**UI note:** some versions create annotations by clicking on a Time series panel, while others use a menu/toolbar. Not every visualization allows creating/editing annotations the same way. If you lack permission to create one, **do not directly edit the database or dashboard JSON** to bypass permissions; use a practice copy or ask the responsible owner.

### 7.1. When to Edit Instead of Adding a New Annotation?

If `Deploy completed 14:00` was initially recorded, but CI/CD confirms completion was at **14:06**, **edit the annotation or mark a correction** per audit workflow; do not add an unexplained duplicate. Two markers with the same content at different timestamps make later readers think there were two deployments.

## 8. Reading Annotations Correctly in Time Series

An annotation is displayed as a **marker, vertical line, or region** depending on visualization and configuration. Viewers should:

1. Identify which timezone the **X-axis position** belongs to.
2. Open the tooltip/detail to read **text and tags**, rather than inferring the entire meaning from marker color.
3. Check whether the annotation's **service/environment/cluster** matches the panel's query.
4. Compare the annotation timestamp with **shift onset**, **error peak**, **investigation detection time**, and **recovery time**; they do not necessarily coincide.
5. If a marker does not appear, check whether the annotation query returns events, time range limits, tag filters, view permissions, and panel type.
6. Cross-check with the raw change record for high-impact questions; human-entered annotations can be mistaken.

**Example:** a deploy marker at 14:00 and 5xx rising at 14:10 **is not sufficient proof of causation**. However, it provides a hypothesis: "A rollout completed at 14:06, and errors rose 4 minutes later; compare rates by version and inspect traces/DB pool."

### 8.1. The X-Axis Is Different from the Y-Axis

Annotations typically mark **event time**, not a numeric metric value. If a marker sits near the p95 peak visually, do not infer that the annotation has a latency value equal to the Y-axis number at that spot.

Events like `rollback started` or `maintenance ended` are **action** records, not themselves measurements of **recovery level**.

## 9. Query-Driven Annotations: When Change Events Are Stored as Data

When an organization has a table or data source storing **deployments, feature flag changes, or incident windows**, generating annotations from queries avoids **manual entry on every deploy**.

An illustrative flow:

```mermaid
flowchart LR
    A["CI/CD or change system"] --> B["Event source with timestamp + scope"]
    B --> C["Annotation query by dashboard time range"]
    C --> D["Normalize time, text, tags"]
    D --> E["Grafana overlays on Time series"]
    E --> F["Investigate metrics in the same range"]
    F --> G["Open change record / Loki / Tempo to verify"]
```

Conditions for this approach to be reliable:
- The event store contains the **actual event time**, not just the ingestion time.
- It can filter by **environment, service, cluster, or region** matching the dashboard.
- Data is **deduplicated**, with an ID and a way to distinguish start/end for ranges.
- Text/tags describe the **event** rather than concluding causation without evidence.
- Users have permission to **view the event source** or at least access enough information for verification.

If a data source does not support annotation query formats or the desired mapping, **do not assume a regular Table query will automatically become annotations**; choose a query type/visualization/integration supported by the version.

## 10. SQL Annotation Query: Scoped Deployment Events Example

Suppose PostgreSQL has an illustrative table:

```text
deployment_events (
  event_time       timestamptz,
  event_end_time   timestamptz NULL,
  environment      text,
  service          text,
  cluster          text,
  change_id        text,
  event_type       text,
  title            text,
  description      text,
  tags             text
)
```

A query for **start or completion milestones** within the selected range:

```sql
SELECT
  event_time AS "time",
  title,
  description AS "text",
  tags
FROM deployment_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
  AND service = 'checkout'
ORDER BY event_time ASC;
```

When a data source/plugin supports SQL annotations, results generally need a **time field** and **text/title/tags** per the version/plugin contract. The aliases above are data-organization examples and **are not guaranteed to work verbatim in every version**; check the documentation and actual field mapping in the annotation query editor.

### 10.1. Annotation Queries Using Variables

If a dashboard uses `environment` and `service` variables, the query should follow that selection. Conceptual example for PostgreSQL/Grafana interpolation when variables are single-value or support multi-select:

```sql
SELECT
  event_time AS "time",
  title,
  description AS "text",
  tags
FROM deployment_events
WHERE $__timeFilter(event_time)
  AND environment IN (${environment:sqlstring})
  AND service IN (${service:sqlstring})
ORDER BY event_time ASC;
```

**This example depends on the data source and variable definitions.** If `All` is defined specially, it may require a different query pattern; do not assume `IN ('All')` returns all environments. When passing text inputs, use proper interpolation/escaping rather than arbitrary SQL string concatenation.

### 10.2. Events with a Start–End Range

If you want to draw a **14:00–14:06 rollout** as a region and the plugin supports a **time end field**, you can provide `event_end_time` from the source. Do not turn data into two duplicate annotations if the system properly supports range events; conversely, do not assume `timeend`/`timeEnd` in SQL is always recognized by the plugin without testing.

**Important for long-running events:** querying only `WHERE $__timeFilter(event_time)` can miss an event that **started before the left edge of the time range but continues into the viewed window**. For tables with start/end, use an **interval overlap** condition when regions must be displayed:

```sql
SELECT
  event_time AS "time",
  event_end_time AS "timeend",
  title,
  description AS "text",
  tags
FROM deployment_events
WHERE environment = 'prod'
  AND service = 'checkout'
  AND event_time <= $__timeTo()
  AND COALESCE(event_end_time, event_time) >= $__timeFrom()
ORDER BY event_time ASC;
```

Time macros and field names must **be verified with the actual PostgreSQL data source/annotation editor**. The goal here is to clarify **interval overlap logic**, not to promise the SQL snippet works unchanged in every Grafana setup.

## 11. Events from Prometheus: State Metrics Differ from Change Timestamps

Some systems emit metrics or counters like `deployment_events_total` to record deployment counts, or `kube_deployment_status_*` metrics indicating workload status. A Prometheus query can show **counter increases or state transitions**:

```promql
increase(
  deployment_events_total{
    environment="prod",
    service="checkout"
  }[5m]
)
```

If an exporter actually emits this counter, it can help detect a change within a 5-minute window. However:
- **An `increase()` peak does not pinpoint the exact time a deploy happened**: the query is evaluated by step/window and scrape cadence.
- **Kubernetes rollout status** differs from a **completed release event**.
- Series may be missing, reset, or instrumented differently.
- Prometheus-based annotation queries may require specific types/mappings, or plugins may support only certain result shapes.
- `deployment_events_total` is only a **hypothetical metric name**; confirm it in the real source.

**Recommendation:** when **event-accurate deploy timestamps** are needed, prefer records from CI/CD, Kubernetes events, or a change system with clear timestamps and provenance. Prometheus metrics remain very useful to **verify what happened before and after that milestone**.

### 11.1. Three Metric Panels to Place Next to Annotations

**Requests/s:**

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
```

**5xx rate (%) when denominator is positive:**

```promql
100 *
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

**p95 latency from classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Metric and label names are **hypothetical**. The p95 example is in **seconds** if the histogram bucket measures seconds; format/convert units properly when displaying milliseconds. Error rate is invalid when the denominator is 0; missing 5xx series can cause missing results rather than automatically becoming 0%.

The goal of these three panels is to **quantify changes around annotations**; annotations do not fix formulas or data completeness.

## 12. Loki: Using Change Event Logs as Supporting Evidence

If CI/CD or the application writes structured logs, Loki can help locate messages related to deployments, configs, or rollbacks.

LogQL example on a hypothetical system with `service_name` and `environment` labels:

```logql
{service_name="checkout", environment="prod"} |= "deployment"
```

Example when events are logged as JSON:

```json
{
  "event_type": "deployment_complete",
  "service_name": "checkout",
  "version": "v2.14.0",
  "environment": "prod",
  "change_id": "CHG-42",
  "event_time": "2026-12-08T07:06:00Z"
}
```

Log lines help verify **what event was actually recorded**. However:
- Log timestamp and `event_time` inside JSON may differ due to batching/forwarding/ingest delay.
- One deployment may emit **multiple log lines**; do not create a marker per line if they are duplicates of the same event.
- A source may drop logs or have limited retention.
- Querying Logs in Explore **does not automatically mean an annotation query is configured**. Only when the data source/version supports it can an overlay be built with an appropriate query.

**Best practice:** include an **event ID/change ID** in annotation text to cross-reference logs or change records; do not turn raw logs containing secrets into widely visible annotations.

## 13. Tempo: Linking from a Change Milestone to Specific Traces

When an annotation indicates "rollout v2.14.0 completed 14:06", Tempo can help inspect **traces before and after the rollout**. Illustrative TraceQL finding `checkout` traces slower than 500 ms when instrumentation has matching attributes:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

This is a **trace search query** by condition, not a way to automatically generate deployment annotations, nor a system-wide SLI. Traces are subject to sampling, retention, and ingest/search lag.

A sound investigation path:

1. Select the **14:00–14:20** window containing the deploy annotation.
2. Inspect Time series p95, 5xx, and RPS to determine **when** changes occurred.
3. Open Explore Loki to find timeouts, error classes, and versions in the same service/region/time range.
4. Open Tempo using a **real trace ID** or suitable TraceQL query to inspect slow DB/network spans.
5. Compare **canary and stable versions** if labels allow, rather than blaming every error on the deploy.
6. Verify via post-rollback changes or controlled testing when appropriate per procedure.

**Do not create an "Open trace" link from an annotation that only has a change ID** if no trace ID or specific target query is designed. You can link to an investigation dashboard with service/version/time variables, from which users select real traces.

## 14. Timezone, Clock Skew, and Ingest Lag: One Minute of Offset Can Change the Hypothesis

Annotations must be compared by **event occurrence time**, not merely displayed clock time. Different sources may use:

- CI/CD event time stored in ISO 8601 UTC.
- Grafana dashboard displaying timezone from browser or dashboard settings.
- Prometheus sample timestamp from scrape and evaluation step.
- Loki event timestamp or ingest timestamp depending on pipeline.
- Tempo span start time from service/collector clock.
- Ticket/incident record logging when a human **detected** the issue, not when errors began.

For example, 14:00 `Asia/Ho_Chi_Minh` on 2026-12-08 corresponds to **07:00 UTC** on the same day:

```text
2026-12-08 14:00:00 +07:00
          =
2026-12-08T07:00:00Z
```

If a marker appears shifted by 7 hours, check **timezone/timestamp parsing** before concluding the deployment happened at another time.

### 14.1. Event Time and Ingest Time Differ

Suppose a deployment completed at 14:06, but the log event entered Loki at 14:09 due to queueing. If annotations are created from **ingest time**, the marker shifts by 3 minutes; the 14:08 p95 spike appears to happen **before the deploy**, leading to a false hypothesis.

For query-driven annotations, decide:
- Is the original event time or ingest time used?
- If event time is missing or unreliable, is provenance/lag displayed?
- Are systems NTP-synchronized, or do application clocks drift significantly?
- When backfilling historical events, are annotations placed at **occurrence time**?

### 14.2. Rate Windows and Sampling Obscure Exact Timing

A `rate(...[5m])` point at 14:10 uses data from **roughly a five-minute window**, not only requests at exactly 14:10. If a chart has a 1-minute step, a 14:06 annotation sits between evaluation points. **Do not claim causal lag accurate to the second** solely from a smoothed/aggregated chart.

## 15. Scope and Dashboard Variables: Annotations May Belong to the Wrong Target

Dashboards allow selecting `environment`, `service`, `region`, and `cluster`. This filtering **does not mean every annotation query automatically uses those variables**.

For example:
- Metric panels select `environment=prod`, `service=checkout`.
- Annotation query does not filter environment, so it shows `checkout staging deploy`.
- Viewers see the marker right before prod 5xx and misattribute causation.

**Verify two parallel streams:**

```mermaid
flowchart TD
    A["Dashboard variables: env, service, region"] --> B["Metric queries"]
    A --> C["Annotation queries or event scope"]
    B --> D["Prometheus metrics matching scope"]
    C --> E["Change events matching scope"]
    D --> F["Overlay and correlate"]
    E --> F
    F --> G["Verify title/tags/time/provenance"]
```

### 15.1. All and Multi-Select Variables

If `service=All`, an annotation solely for checkout may appear on an aggregate chart of all services. This **can be useful** if the dashboard intentionally tells the story of infrastructure changes, but it must be clear the marker belongs to **checkout**, not all services.

When a link or annotation query uses multi-select:
- Check variable interpolation and the data source's filter syntax.
- Do not treat `All` as all tenants/environments if permissions or queries cover only a subset.
- For per-service annotations, include the **service name in text/tags** so markers do not lose meaning on summary charts.
- If scope cannot be matched accurately between metrics and the event source, **document the limitation** instead of inferring.

### 15.2. Annotation Queries and Panel Time Overrides

Suppose a dashboard uses `Last 30m`, while a baseline panel uses `Last 24h`. Annotation queries may run against the dashboard time range or another mechanism depending on configuration; do not assume markers appear completely on every overridden panel. Check the **annotation query range**, panel range, and real timeline to understand why a marker is missing or appears unexpectedly.

## 16. Designing a Tag Taxonomy: Minimal Yet Searchable and Filterable

Tags are useful when a dashboard has many events from multiple sources. A simple convention:

| Tag Group | Example | Purpose |
| --- | --- | --- |
| **Event type** | `deploy`, `rollback`, `config-change`, `incident`, `maintenance` | Filter change categories |
| **Service** | `service:checkout` | Distinguish when multiple services share a dashboard |
| **Environment** | `env:prod` | Avoid mixing staging and production |
| **Cluster/region** | `cluster:payments-a`, `region:ap` | Relate deployment scope |
| **Team** | `team:payments` | Identify owning team |
| **Source** | `source:ci-cd`, `source:manual` | Know how the event was created |

Choose **exactly one naming convention**; do not mix `production`/`prod`/`prd` or `deploy`/`deployment` for the same meaning without mapping. Tags should be **stable and bounded**: do not put unique request IDs or thousands of high-cardinality values into tags merely to store details that belong in the event body/reference.

**Tags are not an access control mechanism**. Anyone with permission to view an annotation can see its tags; do not store secrets and do not treat `team:payments` as a data protection boundary.

### 16.1. Phrasing Text to Distinguish Facts from Hypotheses

Good:
- `14:00 – rollout checkout v2.14.0 started, CI/CD CHG-42`.
- `14:17 – rollback started, incident INC-128`.
- `14:20 – 5xx rate observed below 0.5%, verification ongoing`.

Misleading:
- `14:00 – v2.14.0 broke production` before verification.
- `14:17 – fixed` immediately when rollback starts.
- `14:20 – healthy` when traffic is 0 or telemetry is stale.

**Record events first, conclusions later**, with supporting evidence.

## 17. Placing Links in Annotations So Investigators Can Trace to the Source

A useful annotation can contain a **change ID, deployment URL, incident ticket, or runbook link** depending on the system's display capabilities. When on-call engineers click a marker, they need to know:

- Which specific release, feature flag, or version changed.
- Who/which team performed it according to viewable audit data.
- Which targets were included in the rollout.
- Path to the changelog, CI/CD run, incident timeline, or detail dashboard.
- Appropriate time window for before/after comparison.

Do not assume annotation text is always rendered as **clickable HTML links**; Markdown/URL linking support depends on Grafana version and sanitization policy. If the environment only allows plain text, use a **change/incident ID** so viewers can look it up in the standard system.

**Link safety:**
- Do not append API tokens, session cookies, or credentials to query strings.
- Do not include unnecessary customer data/PII.
- Verify target domains are organization-approved; do not construct external URLs containing raw labels/log data.
- Do not rely on URL parameters to enforce RBAC; viewers need real permissions in the target system.

## 18. Annotations and Grafana Alerting: Complementary, Not Interchangeable

This is a critical distinction in the **Annotations and Alerts** chapter:

| Aspect | Annotation | Grafana-Managed Alert Rule |
| --- | --- | --- |
| Primary purpose | **Explain/mark context over time** | **Evaluate conditions and manage alert states** |
| Inputs | Manual events, annotation queries, change systems, some state-history | Metrics/queries, expressions, thresholds, and evaluation schedule |
| Behavior | Chart markers/regions, event details | Pending/Firing/Normal/No Data/Error and configured notification workflows |
| Sends notifications? | **Not automatically** merely by appearing | Can route via contact points/policies if configured |
| Proves causation? | No | No; rule shows the monitored condition was met |
| Timestamps | Event time/start-end | Time the rule evaluated/changed state |
| Governance | Annotation create/edit/view permissions, provenance | Permissions for editing rules, contact points, policies, silences |
| Missing data | Annotations may be absent or query empty | Rules have dedicated No Data/Error policies |

An alert rule entering **Firing** at 14:12 does not mean the fault started at 14:12. A rule may have an evaluation interval, pending period, query window, and ingest lag; the actual degradation started earlier.

Similarly, an `incident resolved` annotation at 14:23 may be recorded by an operator or updated by an incident system; verify whether it is a **process decision** or a rule state. Do not treat a "Resolved" annotation as proof that every downstream service recovered.

### 18.1. When Both Are Needed

An investigation dashboard can simultaneously:
- Display **deployment/rollback annotations**.
- Display **alert state transitions** if integration supports it.
- Have **5xx, p95, traffic, saturation metrics** to assess actual state.
- Provide **links to Logs/Traces** to check root cause.

Each layer answers a different question; placing them side by side helps users separate **events**, **symptoms**, **alerts**, and **evidence**.

## 19. Reading Event Sequences Without Falling for Correlation Fallacies

An annotation near a latency spike tempts people to conclude "that event caused the outage." To verify, check at least these perspectives:

1. **Temporal order:** did the change occur **before** the symptom according to reliable event times?
2. **Scope:** do errors occur only in the **deployed version, region, or cluster**, or do they affect unchanged cohorts too?
3. **Technical mechanism:** do logs/traces/metrics show the change affected DB pools, timeouts, retries, or resources?
4. **Alternative causes:** could a traffic surge, dependency outage, network fault, autoscaling, permission change, or telemetry loss explain the symptoms?
5. **Intervention/recovery:** after rollback or config revert, did SLIs improve **while traffic and denominators remained valid**?
6. **Counter-evidence:** is the same version running elsewhere without error? Did an older version suffer the same dependency incident?

A deploy annotation **is an investigation cue**, not a verdict. Even when errors drop after a rollback, consider timing, traffic, caches, and concurrent changes.

### 19.1. Avoiding "Post Hoc" Reasoning with an Evidence Table

| Hypothesis | Supporting Signal | Refuting Signal | Next Step |
| --- | --- | --- | --- |
| Deploy v2.14.0 causes timeouts | Errors rise only on v2.14.0 pods; traces wait on DB | v2.13 pods fail similarly | Split metrics by version and region |
| Database pool exhaustion independent of deploy | Pool pending rose before rollout; DB logs warn | Only v2.14 leaks connections | Inspect connection counts and stack traces |
| Traffic surge causes saturation | RPS rose before p95 | RPS steady, only one route fails | Check load by route/version |
| Telemetry failed | Scrape health drops, sample age increases | Gateway metrics still show fresh data | Check pipeline and cross-check data sources |

**Do not infer "no annotation" means "no change"**. Annotation sources may not cover every system, or queries may fail to load events.

## 20. Display Rules So Annotations Help Without Obscuring Signals

A dashboard might have hundreds of events per hour. Drawing all of them on Time series creates overlapping markers/regions that cause clutter and even hide critical trends.

**Choose by question:**
- **On-call overview** dashboard: show major deploys, rollbacks, and service-impacting incidents/maintenance.
- **Per-service** dashboard: include feature flag/config changes and rollout milestones.
- **Deep investigation** dashboard: can display specific pod/cluster/route events.
- **Infrastructure** dashboard: show only change events for relevant clusters/nodes/dependencies.

### 20.1. Ways to Reduce Clutter

- Use consistent tags; use **enable/disable or filter annotation queries** where supported.
- Restrict event queries by **time range, environment, and service**.
- Merge duplicate events from the same deployment ID instead of repeating every log line.
- Keep marker text short; place details in the change record.
- Prefer **rollout range** representation when start/end are known, rather than spawning per-pod markers on a service-level view.
- Do not rely on **color alone** to distinguish event types; use clear titles/tags.
- Test Time series on narrow screens where dense markers easily overlap.

A dashboard should never force viewers to turn off all annotations just to see the 5xx line. Annotations are an auxiliary layer, **not primary content that obscures metrics**.

## 21. Query-Based Annotations: Performance, Integrity, and Permissions

Data-source annotations are **additional queries**. When many dashboards/panels run heavy queries over long time ranges, they can add load to PostgreSQL, Loki, or event systems.

### 21.1. Keeping Queries Efficient

- **Filter at the data source** by time range and scope before returning large datasets.
- Use **indexes on time and filter keys** where appropriate to the source design and approved by admins.
- Avoid scanning 90 days of full logs and parsing event types in the UI.
- Maintain **retention/archival** policies for important events; do not assume logs/traces are kept as long as dashboards.
- For multi-select or All, test **event counts** and load times to avoid thousands of markers.
- Do not use a 5s refresh rate to poll a change-record source updated only every few minutes without good reason.

### 21.2. Event Sources Can Have Duplicates or Corrections

- A CI/CD job may retry and emit the same event multiple times.
- A change request may transition "approved → started → completed".
- An incident ticket may update its start time after investigation.
- A deployment may roll back midway; do not collapse retries into a single "completed" if semantics differ.

Use a **stable event ID**, deduplication/versioning conventions, and provenance. If a marker's timestamp is corrected, historical investigators should see it as a **correction**, not two independent events.

### 21.3. Access Permissions and Tenant Isolation

Annotation queries running against a data source may require different permissions from metric panels. If a dashboard Viewer sees metrics but not annotations, it may be due to **data source permissions/tenant scope**, not an absence of deployments.

**Do not solve this by embedding tokens in URLs or annotation text**. Enforce security at the data source and event system, and test with low-privilege accounts. Tags like `env:prod` do not prevent staging users from reading prod events.

## 22. Case Study: Deploy Marker Coincides with Spike, but Dependency Is Root Cause

**Hypothetical context:** The prod checkout dashboard has an annotation "Deploy v2.14.0 started" at 14:00. From 14:08, p95 rises, and at 14:10 5xx rises to 6%. The ops team suspects the deploy caused the outage and prepares to roll back immediately.

However, checking the timeline shows **DB connection pool pending began rising at 13:58** on both checkout v2.13 (stable) and v2.14 (canary). Loki logs `database connection timeout` across multiple services sharing the pool before the checkout rollout started. Tempo shows traces waiting on DB connections from both versions.

### 22.1. Step-by-Step Analysis

1. **Read the annotation:** confirm `started 14:00` differs from `completed 14:06`. Check CI/CD record `CHG-42`.
2. **Check the earliest shift:** DB pool pending increased at 13:58, before the deploy. This weakens the hypothesis that "deploy was the sole initiating cause."
3. **Check control group:** stable v2.13 also failed, so the rollout alone does not explain the full impact.
4. **Check traffic:** RPS stayed near baseline; the 5xx denominator has fresh data, not a scrape outage.
5. **Open Loki and Tempo:** find DB timeouts, compare span durations, service/region, and timestamps.
6. **Create an investigation annotation:** `13:58 – DB pool pending began rising (observed), investigation INC-128` citing metrics as source; do not write `DB root cause confirmed` without sufficient evidence.
7. **Verify dependency fix:** after authorized runbook intervention, pool pending, latency, and 5xx all drop while traffic remains normal.
8. **Record verified conclusion:** once root cause analysis is complete, update the incident record and related annotations while preserving original event milestones.

### 22.2. Lesson Learned

The deploy marker **did its job**: it drew attention to a change near the spike. The mistake was treating the annotation as **sole causal proof**. Good annotations help **formulate and eliminate hypotheses systematically**, not replace reading metrics, logs, traces, and evaluating scope.

## 23. Lab A: Creating Manual Annotations for a Rollout

Practice on a **learning dashboard or copy**, never adding fake annotations to production. If you lack permission to create annotations, design a mock version and document the limitation.

### Step 1 — Prepare the Dashboard

Create or select a dashboard with **Time series for requests/s, 5xx rate, and p95** for service `checkout`. Select a time range covering the hypothetical event 14:00–14:30 on the same day and a specific timezone. Ensure panels display valid units and sample data.

### Step 2 — Verify the Time Source

Use demo event `2026-12-08T07:00:00Z` = `14:00 UTC+7` and rollout end `2026-12-08T07:06:00Z`. If the dashboard uses UTC, verify the marker is at 07:00, not 14:00.

### Step 3 — Create Annotations

Add annotation `Checkout rollout v2.14.0 started` at 14:00 with tags `deploy`, `service:checkout`, `env:prod`, source `ci-cd-demo`. If range annotations are supported, add/represent the rollout window 14:00–14:06 with clear text.

### Step 4 — Test the Chart

- Switch between Last 30m and the incident's absolute time.
- Narrow the time range and test UTC/local timezones.
- Open the tooltip/detail to verify title, time, tags, and context.
- If the annotation appears on a staging dashboard, fix scope/query/tags per design.

### Step 5 — Add Rollback Milestone

Mark `Rollback started 14:17`, but **do not** write `Incident fixed 14:17`. Then use metrics to confirm **recovery** when errors drop, p95 drops, and traffic/freshness remain valid.

### Step 6 — Verify Persistence and Permissions

Save according to permissions, reload, and open with a Viewer account if available. Record which markers Viewer sees, which edit/delete actions Viewer cannot perform, and whether the dashboard management source needs updating.

## 24. Lab B: Query-Driven Annotations and Three-Signal Correlation

If the environment has PostgreSQL/a change-event source with suitable data, also do:

1. **Create a demo events table** in an authorized environment, or use an existing queryable table. Do not inject fake data into real operational sources.
2. Build an annotation query from `event_time, title, text, tags` per Section 10, verifying the mapping supported by the data source/plugin.
3. Add events `deploy start 14:00`, `deploy complete 14:06`, and `rollback start 14:17`. For range events, test the overlap condition when the time range starts mid-rollout.
4. Check whether switching `environment=prod` to staging hides prod events; if not, check whether the annotation query uses the variable.
5. Test `service=All` or multi-select, measure marker counts, and distinguish tags per service.
6. Open Explore Prometheus and read error rate, RPS, and p95 around the markers; do not infer causation from temporal coincidence.
7. Open Explore Loki to find deployment/timeout logs for the same service/time range, verifying event time vs. ingest time if applicable.
8. Open Tempo to find slow traces with valid trace IDs/queries; note sampling and query limitations.
9. Test a **duplicate deployment ID** in the demo dataset; describe how to detect and deduplicate at source/query rather than manually hiding markers.
10. Save/reload and verify the annotation query still works. If the dashboard is managed via **provisioning/Git**, apply changes through the authorized source rather than editing manually only to be overwritten.

### 24.1. Acceptance Criteria

| Item | Expected Outcome |
| --- | --- |
| Event time | Markers at exact timestamps; consistent timezone conversion |
| Point/range | Deploy start is a point; rollout window has clear start/end if data exists |
| Content | Title/text state event, service, environment, and source reference |
| Query filter | Metrics and annotations share scope/time; staging does not mix into prod |
| Correlation | Learner states hypotheses without asserting unproven causation |
| Cross-signal | Correlated across Prometheus, Loki, Tempo per real data/capabilities |
| Alerting | Distinguishes alert state transitions from annotation change events |
| No data | Does not treat missing markers as no deployments or healthy telemetry |
| Security | No secrets/PII; appropriate Viewer and data source permissions |
| Readback | After Save/reload, markers and tags remain accurate |

## 25. Common Issues: Why Annotations Don't Show or Show Incorrectly

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Deployment occurred but no marker visible | Time range misses event, annotation query disabled, or wrong filter | Check time picker, query, and raw change record |
| Marker shifted by 7 hours | UTC/local timezone parsed incorrectly | Compare ISO timestamp with offset |
| Marker appears at log ingest time instead of deploy time | Using ingest timestamp | Use event time with provenance |
| Two identical markers | CI/CD retry, two sources writing, or duplicate event | Compare change/deployment ID and source |
| Prod dashboard shows staging annotation | Annotation query does not filter environment | Check variables and executed query |
| Service=All creates too many markers | Query does not limit scope/top events | Use tags/filters and dashboard layering |
| Marker appears but clicking shows no details | Missing text/title/tags or visualization limitation | Check annotation model and UI capabilities |
| Creator sees annotation, Viewer does not | Different data source/tenant permissions | Test with Viewer role |
| Point shows on dashboard but disappears on zoom | Range/time query non-overlapping or panel override | Check from/to and event interval overlap |
| Ongoing maintenance region disappears | Query filters start time only or null end | Define ongoing/overlap handling at source |
| Alert Firing has no corresponding annotation | Alert history/annotation query not integrated | Check alert state history and dashboard config |
| Marker shows Resolved while 5xx stays high | Rule/state timing differs from service health | Check rule conditions, RPS, p95, no-data |
| Deploy marker near spike but other version also fails | Correlation does not prove causation | Compare cohorts by version/region, logs/traces |
| Annotation query is slow | Event store lacks time/scope filtering, too many rows | Optimize query/indexes via ops workflow |
| Text contains sensitive data | Raw log/CI token copied into annotation | Remove sensitive info at source, check permissions and audit |
| Annotation disappears after reload | Not saved properly, query/provisioning changed, or temporary source error | Distinguish manual store, query, and source config |

## 26. Checklist and Self-Assessment Questions

### 26.1. Checklist Before Sharing a Dashboard with Annotations

- [ ] I know **which event** the annotation represents, not just a line where a value already changed.
- [ ] Selected **point** vs. **range** based on true event duration.
- [ ] Timestamps use **event time with timezone/provenance**, not accidental ingest time.
- [ ] Title and text include **service, environment, action, and version/reference ID** as appropriate.
- [ ] Tags are consistent and contain no secrets or unnecessary high-cardinality IDs.
- [ ] Annotation queries (if any) use **time range and variables** matching the metrics.
- [ ] Events from **staging** are not misinterpreted as production changes.
- [ ] Annotation queries do not return **duplicates** for a single event ID.
- [ ] Viewers can **open details or locate the authorized source/change record**.
- [ ] I distinguish **deploy started/completed time** from **metric shift time**.
- [ ] I do not use an annotation near a spike as **sole causal proof**.
- [ ] Checked **RPS, error rate, p95, saturation** to verify before/after trends.
- [ ] If using Loki/Tempo, checked **labels, sampling, retention, ingest lag**.
- [ ] Distinguished manual/query-derived annotations from **Grafana-managed alerting and notifications**.
- [ ] Missing markers are not assumed to mean "no changes occurred."
- [ ] Tested UI on narrow screens so markers do not obscure charts.
- [ ] Verified **Viewer permissions, data source permissions, tenant isolation**.
- [ ] After Save/reload or proper provisioning, annotations still appear as expected.

### 26.2. Questions

**Question 1 — definition:** What does an annotation add that a 5xx rate Time series lacks? Why does it not replace LogQL/TraceQL or an Alerting rule?

**Question 2 — time:** Deploy started at `14:00+07:00`, finished at `14:06+07:00`. A marker stored as `2026-12-08T14:00:00Z` appears shifted by how much? At which layer should it be fixed?

**Question 3 — correlation:** Error rate rises at 14:10, deploy annotation is at 14:00. Name at least three additional types of evidence to test the hypothesis that the deploy caused the error.

**Question 4 — query-derived:** A maintenance window starts at 13:50 and ends at 14:20, while the dashboard views 14:00–14:15. Why does a query filtering only `event_time BETWEEN 14:00 AND 14:15` drop the event? What general condition is more accurate?

**Question 5 — scope variables:** A dashboard with `environment=prod` displays a staging deploy marker. What places should you check before deleting the event?

**Question 6 — alerting:** An alert fires at 14:12, while the metric started degrading at 14:08. Does this necessarily mean the data is wrong? Why?

**Question 7 — security and governance:** Someone copies raw CI/CD logs containing a token into annotation text. Why is this a problem even if the 5xx panel only displays harmless numbers?

### 26.3. Reference Answers

- **1:** Annotations record **operational milestones/events** like deploys, rollbacks, maintenance, and incidents; Time series measure numeric values; logs/traces hold specific events/execution paths; alert rules evaluate conditions. They complement each other and are not interchangeable.
- **2:** `14:00Z` is **21:00 in UTC+7**, shifted by **7 hours** compared to the intended 14:00 in Vietnam. Store `07:00Z` or `14:00+07:00` properly, and confirm timezone parsing/display.
- **3:** Compare by version/region/pod, check DB/queue/saturation, Loki logs/Tempo traces, traffic, and alternative causes; monitor post-rollback with valid data.
- **4:** The event started before the left edge but **was still ongoing** inside the window. Use an overlap condition: `start <= view_end` and `end >= view_start`, with an explicit null-end policy.
- **5:** Check whether the annotation query references the environment variable, event tags/source, dashboard/panel scope, data source permissions, and time range; do not delete a valid event just because a query displayed it wrongly.
- **6:** No; alert evaluation window, pending duration, scrape/ingest lag, and evaluation schedule can make Firing occur later than the actual metric shift.
- **7:** Annotations are displayed/stored data accessible via sharing/APIs; text containing a token can expose credentials. Remove or revoke the token via security procedures, fix the source, and review audit/permissions.

**Takeaway:** **Annotations add "what happened around that time?" to "how did the measurement change?"**. A valuable annotation requires accurate timing, accurate scope, verifiable sourcing, and causal claims bounded by evidence. Use annotations together with Prometheus, Loki, Tempo, and Alerting to reconstruct incident timelines and compare before vs. after rather than judging solely from a marker near a chart peak.
