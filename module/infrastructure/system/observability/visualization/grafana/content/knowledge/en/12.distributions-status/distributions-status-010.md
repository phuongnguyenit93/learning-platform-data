# Correlating Status Changes with Deployments or Incidents

> **Chapter:** Distributions and Status  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Context:** Using Grafana to correlate service status with deployment milestones, incidents, rollbacks, and configuration changes. The lesson focuses on State timeline, Status history, annotations, and investigating via Prometheus, Loki, Tempo, or compatible sources—combining Explore, panels, variables, transformations, data links, permissions, and provisioning.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish **operational status**, **system change milestones**, and **root-cause hypotheses**.
2. Choose **State timeline** or **Status history** to clarify the timing and duration of Healthy, Degraded, Down, Recovering, and Unknown states.
3. Attach annotations for deployment started/completed, rollback, and incident declared/resolved with accurate timestamp, service, and environment.
4. Synchronize time range, timezone, and variables to compare before–during–after rollout.
5. Use PromQL, LogQL, and TraceQL to cross-check a status transition against 5xx ratio, traffic, latency, application errors, and traces.
6. Recognize delays between event source, scrape, ingestion, query, and when viewers see the chart.
7. Handle **No data, stale samples, flapping, label errors, wrong step, and wrong rate windows** without inferring healthy status.
8. Construct an evidence-backed incident timeline, expressing the confidence level of conclusions accurately.
9. Design dashboards with clear on-call drilldown paths that remain maintainable via provisioning and proper permissions.

**Central question:** “When did the state change, what changes occurred near that milestone, and is there enough evidence to conclude one event caused the other?”

## 2. Three Distinct Information Layers on One Time Axis

An effective dashboard requires **three layers**:

| Layer | Example | Typical source | What can be concluded |
|---|---|---|---|
| **Health / service status** | Healthy → Degraded → Down | Prometheus metrics, probes, SLIs, state rules | Which health rule was met at which timestamp |
| **Events / changes** | Deploy start, deploy complete, feature flag, rollback | CI/CD, GitOps, annotations, change logs | When a system change was recorded |
| **Evidence / investigation signals** | 5xx spike, p95 rise, payment timeout, slow spans | Prometheus, Loki, Tempo | How the system behaved and which hypotheses are supported |

Never mix these labels. **Deploy successful** is a pipeline job status, **service Healthy** is an application evaluation, and **incident Resolved** is an incident-response workflow outcome. All three states can occur at different timestamps.

~~~mermaid
flowchart LR
    A["CI/CD, GitOps, incident tool"] --> B["Deployment and incident events"]
    C["Application, exporter, synthetic probe"] --> D["Prometheus metrics"]
    C --> E["Loki logs"]
    C --> F["Tempo traces"]
    B --> G["Grafana annotations/event table"]
    D --> H["State timeline + Time series"]
    E --> I["Explore logs"]
    F --> J["Explore traces"]
    G --> K["Correlate along shared time axis"]
    H --> K
    I --> K
    J --> K
    K --> L["Hypotheses and runbook actions"]
~~~

To answer **“why did the state change?”**, move from observed milestones to underlying raw data rather than comparing chart colors alone.

## 3. Define States Before Coloring Them

A state code is meaningful only if its generating source and condition exist.

| Measurement source | What can be inferred | What is not automatically proven |
|---|---|---|
| Prometheus **`up`** | Metrics endpoint scraped successfully/failed | Checkout business transactions succeed |
| **`probe_success`** | Synthetic probe passed/failed | Every business workflow is healthy |
| **HTTP 5xx ratio** | Request error share in window | Which error is root cause |
| **p95 latency** | Latency level per histogram and window | Every request took p95 latency |
| **Alert state** | Specific rule reached firing/pending | Overall business state of the system |
| **Incident status** | On-call is investigating/mitigating/resolved | System definitely recovered when ticket closed |
| **Rollout status** | Deployment running, completed, or failed | Service has no regressions |

### 3.1. Illustrative State Table

| State code | Name | Condition ops must define |
|---:|---|---|
| 0 | Healthy | Telemetry is fresh, traffic sufficient, and SLIs within bounds |
| 1 | Degraded | Error ratio or latency exceeded threshold for defined duration |
| 2 | Down | Business probe failed or confirmed service unavailability |
| 3 | Recovering | Signals improving, not yet past stability observation window |
| 4 | Unknown | Missing data, stale, measurement error, or insufficient criteria |

This schema is **suggested for lab exercises**, not a mandatory Grafana standard. Keep Unknown separate rather than mapping it to Healthy to keep dashboards green.

**Multiple health concepts may coexist:** scrape health, endpoint health, business SLI health. Every panel must state which type it displays.

### 3.2. Designing Health Conditions

When defining state-transition rules:

1. Define the **quantity**: error rate, latency, availability, or probe.
2. Define the **denominator** and minimum traffic if using ratios.
3. Define the **calculation window** and entry threshold for bad state.
4. Define **required persistence duration** and recovery condition back to Healthy.
5. Define **missing-data rules**.
6. Define **scope** by service, region, and version.
7. Version state definitions so historical incidents remain readable.

If thresholds change between two days, identical metric values can map to different states. Dashboards need descriptions so readers do not compare colors out of context.

## 4. How Do State Timeline and Status History Differ?

### 4.1. State Timeline

State timeline fits when wanting to see **how long states lasted** and segments transitioning from one state to another. Usually each row represents a service, region, instance, or group.

Conceptual example:

~~~text
UTC Time      14:00       14:05       14:10       14:15       14:20
              |-----------|-----------|-----------|-----------|
checkout      [Healthy---------][Degraded------][Recovering][Healthy]
payment       [Healthy--------------][Down------][Healthy--------]
checkout-B    [Healthy------------------------------------------]
~~~

Data can be **numbers with Value mappings** or categorical fields supported by the plugin. Merging equal intervals, showing null gaps, and computing segment lengths depend on Grafana version and data shape.

**Never extend the final state indefinitely if telemetry stopped.** A continuous Healthy band on the chart must be backed by fresh source data or a publicly documented carry-forward rule.

### 4.2. Status History

Status history renders **status cells/points over time** and helps when inspecting outcomes of individual checks or discrete check slots.

| Question | Visualization to consider |
|---|---|
| How long did a state persist? | State timeline |
| Did per-minute probes pass or fail? | Status history |
| When did error ratio start rising and recover? | Time series |
| Where do deploy/rollback/incident milestones sit? | Annotations |
| What is the latest state per region? | Stat/Table, with freshness |
| Source evidence for a transition? | Explore Prometheus/Loki/Tempo |

Both status panels require **Range queries** or multi-timestamp data to show history, not just an Instant query at the final point.

### 4.3. Time Series Help Explain Colors

A Degraded band does not reveal impact severity. Pair it with:

- RPS (requests/second) and total requests.
- 5xx rate or 5xx ratio.
- p95/p99 latency.
- Health probe success.
- Saturation of CPU, queues, database connections.
- Error log rate from Loki, if the pipeline has data.

A status panel is a **rule summary**, whereas Time series are the **evidence traces** on-call engineers evaluate.

## 5. Deriving Status from Prometheus

All label and application metric names in this lesson are **examples**; verify real instrumentation in Explore before deploying.

### 5.1. Checking Scrape Health

~~~promql
up{job="checkout"}
~~~

Explanation:

- Value **1**: target scrape succeeded at evaluated sample.
- Value **0**: scrape failed.
- **No data**: no valid series, possibly wrong job, target nonexistent, lost samples, or staleness.

A timeline built from `up` must be labeled **“Scrape health”**, not **“Checkout business availability”**.

### 5.2. Business Synthetic Probes

If the environment exposes **`probe_success`** with matching labels:

~~~promql
probe_success{service="checkout", environment="prod"}
~~~

This metric reports the configured probe's outcome. A `/health` probe returning 1 does not prove multi-step checkout flows succeed. To measure user-facing availability, pick probes/SLIs matching actual business paths.

### 5.3. 5xx Ratio

Suppose counter **`http_requests_total`** carries labels **`service`**, **`environment`**, and **`status_code`**:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Value **`0.03`** corresponds to 3% when computable. When total requests equal 0, the numerator series is absent, or samples are insufficient for `rate`, the result may be invalid/No data. **Never turn that automatically into 0% healthy.**

### 5.4. An Illustrative Binary Status Rule

Suppose the team created and tested recording rule **`checkout_error_ratio_5m`**:

~~~promql
checkout_error_ratio_5m{
  service="checkout", environment="prod"
} > bool 0.02
~~~

For existing series, this returns 1 above 2% and 0 otherwise; **absent series must not turn into 0 automatically**. This rule still ignores minimum traffic, freshness, and Down state. Multi-state health requires a complete model and priority order.

### 5.5. Ensuring Consistent State Definitions

A logical priority sequence:

1. Telemetry too stale or query error → **Unknown**.
2. Confirmed Down business probe → **Down**.
3. SLI breaches threshold with sufficient samples → **Degraded**.
4. Recently improved after mitigation, not yet stabilized → **Recovering**.
5. Sufficient data and SLIs within bounds → **Healthy**.

When using Grafana transformations or value mappings to produce state codes, test logic on **0**, **No data**, threshold boundaries, multiple series, and variable changes.

## 6. Where Do Deployment and Incident Events Come From?

Change milestones must originate from **independent, auditable sources**:

- CI/CD pipelines or release controllers.
- GitOps commits/syncs and Kubernetes rollout events.
- Feature flags, config changes, database migrations.
- Change management and maintenance windows.
- Incident management: detected, declared, acknowledged, mitigated, resolved.
- Manual Grafana annotations or workflow-emitted annotations.
- Service deployment event logs with reliable schemas/timestamps.

### 6.1. Point Events vs. Duration Events

**Point milestone:** deploy completed at 14:08:32 UTC.

**Duration interval:** rollout started 14:03 and completed 14:08:32; incident active 14:09–14:19.

For canary rollouts, record **canary created, traffic shifted, scale-up, completed**, not merely one “deploy done” marker. Users can feel impact as soon as traffic shifts, well before the pipeline reports complete.

### 6.2. Metadata to Preserve

| Field | Example | Purpose |
|---|---|---|
| Event ID | deploy-lab-017 | Trace back event |
| Event type | deployment_completed | Distinguish start/end/rollback |
| Service | checkout | Filter exact app |
| Environment | prod | Avoid mixing staging |
| Region/cluster | ap-southeast-1 | Scope blast radius |
| Version/revision | v2.8.4 | Compare traffic by version |
| Occurred at | 2026-12-08T14:08:32Z | Absolute timestamp |
| Source | CI/CD, operator, incident tool | Evidence provenance |
| Incident ID | INC-042 | Link workflow |
| Safe link | Runbook/deploy details | Deeper inspection |

Never store passwords, tokens, sensitive payloads, or PII in annotation text/tags. Version names and event IDs in this lesson are illustrative data only.

## 7. Grafana Annotations for Marking Milestones

Grafana annotations place markers or intervals onto dashboards that support them. Usage modes typically include:

1. **Manual creation** when an on-call engineer logs a milestone and suspected cause.
2. **Automated creation from CI/CD or incident tooling** via approved APIs/integrations.
3. **Annotation queries** against data sources holding event records.

Menu names and features depend on Grafana version, permissions, and plugins.

### 7.1. What Can an Annotation Carry?

~~~json
{
  "time": 1796738912000,
  "tags": [
    "deployment",
    "service:checkout",
    "env:prod",
    "region:ap-southeast-1",
    "version:v2.8.4"
  ],
  "text": "Illustrative checkout rollout completed; event deploy-lab-017"
}
~~~

This is an **illustrative payload shape**, not a captured system response. In the Grafana annotations API, timestamps are typically **Unix milliseconds**; real integrations must follow the contract, credentials, and permissions of your version.

If the API/UI supports **`timeEnd`**, annotations can span intervals. Otherwise emit separate start and complete events.

### 7.2. Milestone Types to Distinguish

| Type | Suggested label | What to state |
|---|---|---|
| Deployment | DEPLOY | Version, start, complete, region |
| Traffic shift | ROLLOUT | Canary 5% → 20% → 100% if applicable |
| Rollback | ROLLBACK | Previous/target version, completion timestamp |
| Config change | CONFIG | Flag, rule, component |
| Incident | INCIDENT | Detected, declared, mitigated, resolved |
| Maintenance | MAINT | Planned window and expected impact |
| External dependency | DEPENDENCY | Vendor incident, verified evidence |

Filter annotations by service/env/region. A checkout/prod dashboard should not display every staging deploy across all teams, as irrelevant vertical lines invite false causal conclusions.

### 7.3. Annotation Timestamp Differs from Creation Timestamp

An operator creates an annotation at 15:00 for an event that happened at 14:05: **annotation creation time** must not replace **actual event time**. When adding events retroactively, note the source and why the timestamp was backdated.

## 8. Designing a Shared-Time-Axis Dashboard

~~~text
┌────────────────────────────────────────────────────────────────────────┐
│ Checkout / prod / region=A | Last 2h | timezone=UTC | refresh=30s      │
├────────────────────────────────────────────────────────────────────────┤
│ Annotations: deploy start | traffic shift | incident | rollback        │
├────────────────────────────────────────────────────────────────────────┤
│ State timeline: Checkout Health  [Healthy][Degraded][Recovering]       │
│ State timeline: Payment dependency  [Healthy][Down][Healthy]           │
├────────────────────────────────────────────────────────────────────────┤
│ Time series: 5xx ratio + request rate                                  │
│ Time series: p95 latency + health probe                                │
├────────────────────────────────────────────────────────────────────────┤
│ Table: service / version / region / state / last sample timestamp      │
├────────────────────────────────────────────────────────────────────────┤
│ Links: Explore Prometheus | Loki logs | Tempo traces | Runbook         │
└────────────────────────────────────────────────────────────────────────┘
~~~

If a State timeline panel does not render annotations as desired, overlay event markers on compatible **Time series** panels or place an event table beside it. What matters is a shared time context, not forcing a plugin beyond its capabilities.

### 8.1. Identical Filters, Matching Scope

Panels and annotation queries must align on:

- `service=checkout`,
- `environment=prod`,
- actually affected region,
- version/cluster during rollout analysis,
- time range covering **baseline**, **degradation**, and **recovery**.

A panel using yesterday's time shift or a 5-minute time override cannot be aligned directly with current deploy markers unless clearly annotated.

### 8.2. Status Rows by Service or by Pod?

A Kubernetes rollout terminates old pods and creates new ones. If the timeline groups by **pod**, one row vanishes and another appears, even though the **logical service** keeps serving traffic smoothly.

Consider splitting views:

- Service-level health to assess user impact.
- Region/version health to isolate rollouts.
- Pod/instance scrape health for technical diagnostics.

Do not call a vanished old pod series a service-wide outage unless service-level metrics and probes confirm it.

## 9. Source Time, Ingest Time, and Query Time

~~~text
T0 CI/CD records rollout change event
    ↓
T1 New version receives traffic and emits metrics/logs/spans
    ↓
T2 Prometheus scrapes or agent/Collector ingests data
    ↓
T3 Grafana queries and renders states and annotations
    ↓
T4 On-call declares incident or adds notes
~~~

T0 through T4 differ and accumulate delays at multiple layers:

- Prometheus scrapes every 15s/30s/60s; refreshing the browser cannot speed up scraping.
- Log agents batch/buffer; older events can arrive in Loki late.
- Tempo batches exports and applies sampling; not every request gets a trace.
- Alerts have evaluation intervals and pending periods, firing after the first symptom.
- Operators may declare an incident after several minutes of triage.

### 9.1. UTC and Timezones

Store event timestamps in **ISO 8601 with timezone**, e.g., **2026-12-08T14:05:00Z**. Grafana can render in dashboard or browser timezone.

In reports, always state the timezone rather than just “14:05”. When comparing logs/annotations/traces, convert everything to a common absolute timeline and check clock skew/NTP.

### 9.2. Step and Range Window Affect When Transitions Appear

Suppose Prometheus scrapes every 15 seconds, Grafana Range query uses a 60-second step, and error ratio uses **`rate(...[5m])`**:

- A change at 14:05:17 may appear at the 14:06 point or later.
- A 5-minute rate smooths the signal and reflects a rolling window, not the first failing request timestamp.
- Very brief events can be missed if step is too coarse.
- Shrinking step cannot recover raw granularity the backend never collected.

To confirm the first bad request, look up **timestamps in logs/traces** or high-resolution samples rather than reading solely where colored lines cross.

## 10. Unknown State, No Data, and Flapping

### 10.1. Missing Samples Are Not Healthy

For **`up`**:

- 1 is scrape success,
- 0 is scrape failure,
- no series can mean wrong labels, vanished target, or staleness.

If a **Last not null** reducer holds `1` from 20 minutes ago, the panel stays green even after the pipeline stopped. Display freshness and never bridge Healthy across missing-data gaps.

### 10.2. Flapping

Flapping is rapid oscillation of status, e.g., Up/Down/Up/Down over a short span. Causes include:

- Intermittent endpoint failures.
- Unstable network probes.
- Thresholds sitting too close to noise.
- Labels/pods churning during rollout.
- Mismatched query step or rate window.
- Intermittent telemetry drops.

Use **hysteresis** (different entry vs. recovery thresholds), pending periods, or stability requirements to suppress false positives—without smoothing away real outages.

### 10.3. An Anti-Flapping Example

Hypothetical rule:

- Enter Degraded if error ratio > 2% across **three** consecutive evaluation windows with sufficient traffic.
- Move to Recovering after mitigation once ratio drops below 1%.
- Return to Healthy after staying below 1% for 10 minutes with fresh telemetry.
- If pipeline drops samples or series goes stale → Unknown.

These parameters **must be tuned to actual SLOs and data**, not treated as Grafana defaults.

## 11. Alert Fired and Incident Declared Are Two Different Milestones

When Prometheus evaluates alerting rules, an example firing-state series is:

~~~promql
ALERTS{
  alertname="CheckoutHighErrorRate",
  alertstate="firing"
}
~~~

This metric applies to Prometheus-evaluated alert rules. **Do not** assume it covers all Grafana-managed alerts; check which alerting engine is actually running.

| UTC Time | Type | Meaning |
|---|---|---|
| 14:07:30 | Alert fired | Rule met firing condition |
| 14:09:00 | Incident declared | On-call opened incident |
| 14:12:00 | Rollback started | Mitigation initiated |
| 14:16:00 | Rollback completed | Rollback pipeline reported done |
| 14:19:00 | Health recovered | SLI returned to target per metrics |
| 14:25:00 | Incident resolved | Stability verified and workflow closed |

**Alert time is not necessarily the first failing request.** Likewise, Incident resolved often lags Health recovered because on-call engineers require verification time.

## 12. Coinciding Timestamps Do Not Prove Causality

When a red state band starts near a deploy annotation, test competing hypotheses:

1. Regression in the new version.
2. Config/feature flag or database migration change.
3. Independent external dependency failure (payment provider, DNS, storage).
4. Traffic spike or shift in traffic mix.
5. Infrastructure autoscaling/rescheduling/network policy change.
6. Metric label or instrumentation change altering how data reads.
7. Sampling, collector, or scrape health creating artifacts.
8. Another concurrent incident in a different zone.

### 12.1. Evidence Supporting Deploy as Cause

- Errors rose in the **new version**, while the old version at the same time and comparable traffic did not spike.
- Logs from the new version show a new error signature right after traffic shift.
- Error traces show new spans or dependencies matching code/config changes.
- Shifting traffic off canary or rolling back reduces errors under fair comparison conditions.
- Release records show the changed component lies on the failing request path.

This evidence **raises confidence**, without automatically proving a specific line of code caused the bug.

### 12.2. Evidence Against the Hypothesis

- Errors started rising before the new version received requests.
- Both old and new versions fail on a shared dependency.
- Independent vendor incident evidence matches the exact timeframe.
- Metric labels changed post-rollout while actual business error counts stayed flat.
- Rollback fails to improve signals (though check lingering migrations or side effects).

Phrase conclusions proportionally: **“temporally correlated”**, **“hypothesis supported by logs/traces”**, or **“verified via testing and version comparison”**—never calling everything root cause prematurely.

## 13. Before – During – After Investigation Framework

### 13.1. Before Deployment

Record:

- SLI baselines: 5xx ratio, RPS, p95/p99 latency.
- Versions/regions serving traffic.
- Health states and alert states.
- Scrape/log/trace pipeline health.
- Any other events in the comparison window.

### 13.2. During Deployment and Transition

Record milestones:

- Rollout started and **traffic shifted**.
- Rollout completed.
- First bad symptom from telemetry (if identifiable).
- State transition per active rule.
- Alert fired, incident declared.
- Scope: route, region, version, dependency.

### 13.3. After Mitigation

Verify:

- Version/traffic shifted to the intended state.
- SLIs remained within bounds for a sufficient **stability window**.
- Request rate is high enough for ratios to be reliable.
- No collector/scrape outage made charts look artificially green.
- Incident resolved recorded after verification, not merely upon clicking rollback.

### 13.4. Illustrative Timeline Table

| UTC Time | Event | Verification source | Limitation |
|---|---|---|---|
| 14:00 | Healthy baseline | SLIs and probes | Only within inspected window |
| 14:03 | Deploy started | CI/CD event | Traffic not yet shifted |
| 14:06 | New version receives traffic | Controller/labels | Check canary split |
| 14:08 | 5xx increases | Prometheus and logs | Rate uses smoothing window |
| 14:09 | Degraded | State rule | Depends on threshold and samples |
| 14:11 | Incident declared | Incident record | Not the first symptom |
| 14:16 | Rollback completed | CI/CD + traffic label | Does not automatically prove recovery |
| 14:19 | SLIs stabilize | Time series | Requires sufficient observation time |
| 14:25 | Resolved | Incident report | Process closure conclusion |

Timestamps in this table are a **practice scenario**, not a real deployment log.

## 14. Prometheus Queries for Before/After Checks

### 14.1. Error Ratio

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Run as a **Range query**, covering both before and after deploy. Verify traffic denominator and labels before claiming the ratio is meaningful.

### 14.2. Errors Split by Version

~~~promql
sum by (version) (
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (version) (
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Both sides must have consistent `version` labels and scope. If no `version` label exists, this query cannot compare rollouts and instrumentation updates or another source are needed. Place beside per-version traffic to avoid over-interpreting low-volume cohorts.

### 14.3. p95 Latency by Version from a Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

This example uses a **classic histogram**, seconds unit, and emitted `version` label. Native histograms need compatible syntax. Never average per-version p95s to estimate service-wide p95.

### 14.4. Freshness

~~~promql
time() - timestamp(up{job="checkout"})
~~~

Returns `up` sample age (seconds) while the series remains selected. Once stale/outside lookback, output can be **empty**. Use target scrape status and config to explain missing data rather than defaulting to healthy.

## 15. Using Loki to Cross-Check Health Transitions

If Loki has stream labels **`service_name`**, **`env`**, and JSON logs with field **`level`**:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

In Explore:

1. Select a time range spanning before and after the Degraded transition.
2. Check service/env/version labels if present.
3. Look for new error signatures, dependency timeouts, connection failures.
4. Compare logs from old vs. new versions at comparable traffic and region.
5. Note event timestamp and, if known, ingestion delay.
6. If logs contain `trace_id`, follow data link/correlation to Tempo.

**One error log line does not equal one failed HTTP request.** One request can emit multiple logs; collector/exporter logs differ from business logs. Never substitute log entry count for request counters when computing error ratios.

### 15.1. When Logs Arrive Late

A log ingested by Loki at 14:15 may carry an event timestamp of 14:05 due to agent buffering. Operators should not use Explore arrival time as the error timestamp when original event timestamps are available.

### 15.2. When Logs Are Absent

Zero logs in a window do not prove zero incidents. It can stem from wrong filters, broken log ingestion, retention, parser failures, backend limits, or unlogged code paths.

## 16. Using Tempo to Inspect Failing and Slow Traces

Illustrative TraceQL finding checkout traces longer than 500 ms:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Exact TraceQL capabilities depend on backend and instrumentation.

Inspect:

- Trace ID and start time.
- Service/resource attributes, env/version when present.
- Which payment/database/network span was slow or errored.
- Compare pre-deploy traces against incident traces for the same request type.
- Whether logs exist for the same `trace_id`.
- Whether sampling/retention dropped traces.

**Missing traces do not mean requests never happened.** Under Tempo sampling, error traces do not automatically represent all traffic proportionally.

### 16.1. Exemplars

Some metrics/histograms carry exemplars containing trace IDs, letting users open traces directly from metric points if instrumented and configured in the data source. This is an optional investigation aid—**it does not appear automatically** just because Prometheus and Tempo exist.

## 17. Data Links and Variables: Preserving Context

Dashboards often use variables **`service`**, **`environment`**, **`region`**, and **`version`**. During drilldown, links should preserve:

- Accurate data source and query permissions.
- Time range surrounding the transition.
- Target service/env/region/version.
- Matching query/filters and trace ID if available.

Never construct URLs containing secrets or tokens. Test links under a Viewer/on-call role; link failure from missing permissions differs from missing telemetry.

### 17.1. Choosing the Window Around a Transition

Suppose status turns Degraded at 14:10. Open Explore from **14:00 to 14:30** to retain a 10-minute pre-incident baseline and post-transition trajectory. Actual padding depends on scrape interval, rollout duration, severity, and ingest lag.

A link opening only a single timestamp can miss causes that began minutes earlier.

## 18. Permissions and Provisioning

An incident dashboard must be reproducible with minimal manual setup.

- Dashboard/data source provisioning keeps queries, mappings, variables, links, and descriptions consistent.
- **Provisioning does not generate telemetry or events**: CI/CD and incident tools must still emit events, and apps must still send metrics/logs/traces.
- Viewers should view dashboards and query appropriate data sources; permissions to create annotations or manage plugins belong to separate roles.
- If logs/traces contain sensitive fields, enforce RBAC/tenant isolation and data policies.
- Each annotation carries an event source/ID and adequate retention so past incidents remain auditable.

### 18.1. Illustrative Event Schema

~~~yaml
event_id: deploy-lab-017
event_type: deployment_completed
service: checkout
environment: prod
region: ap-southeast-1
version: v2.8.4
occurred_at: "2026-12-08T14:08:32Z"
source: cicd
incident_id: null
description: "Illustrative rollout completed"
~~~

This schema merely illustrates **fields to preserve**, not a YAML file Grafana reads automatically to create annotations. Integrations must follow real APIs, backends, and permissions.

## 19. Lab Exercise: Combining State Timeline and Annotations

### 19.1. Prerequisites

Grafana able to query Prometheus, with permissions to create a lab dashboard. If Loki, Tempo, or checkout demo apps are absent, explicitly mark those parts **unverified**; never claim nonexistent data.

Never trigger production outages or rollbacks for exercises. Use simulated events clearly tagged **LAB / SYNTHETIC**.

### 19.2. Step A — Check Source State

In Explore, run:

~~~promql
up
~~~

Pick a series with data and note job, instance, time range, and sample timestamps. When using `up`, call the state **scrape success/failure**, never business health.

### 19.3. Step B — Create the Status Panel

1. Create a lab dashboard and a State timeline/Status history panel.
2. Select a Range query, e.g., `up` for a verified job.
3. Set time range **Last 1h**.
4. Configure Value mappings `1=Scrape OK`, `0=Scrape Failed`.
5. Check rendering of nulls, missing series, and state merging.
6. Document what each row represents (job/instance/service/region).
7. Compare against raw data in Explore to ensure missing telemetry gaps are not falsely bridged.

### 19.4. Step C — Create Simulated Events

If your account has permission:

- Add annotation **LAB ONLY: simulated deployment started**.
- Add annotation **LAB ONLY: simulated deployment completed**.
- Attach tags `lab`, `synthetic`, `service:checkout`, `env:lab`.
- Place timestamps inside the dashboard range.

If your Grafana version supports annotation regions, display the start–complete span. **Never claim** production CI/CD emitted simulated events.

### 19.5. Step D — Add Time Series

Add a Time series for `up` or a checkout demo metric; position it near the status panel and annotations.

- Keep identical time range/timezone.
- Verify sample timestamps, query step, and refresh.
- If status does not change near the simulated event, record **“no observed impact”** rather than forcing causality.
- If the lab has a real test event, corroborate via logs/traces when available.

### 19.6. Step E — Query Loki/Tempo (If Available)

With ingested lab data:

1. Open Loki and search logs around the transition window.
2. Open Tempo by trace ID or service/time.
3. Record IDs, timestamps, version/region if instrumented.
4. Note which steps used data links vs. manual checks.

If pipelines lack data, record **NOT_VERIFIED** and missing dependencies; never fabricate logs/traces.

### 19.7. Step F — Complete the Acceptance Table

| Milestone | Type | Evidence | Notes |
|---|---|---|---|
| Pre-event | Scrape state | Prometheus query | Are samples fresh? |
| Simulated deploy | Annotation | LAB event | Synthetic tag present? |
| Transition (if any) | State timeline | Raw time series | Did step shift timestamp? |
| Logs in same window | Loki | Event timestamp | Real app logs present? |
| Traces in same window | Tempo | Trace ID | Any sampling limits? |
| Conclusion | Observation/hypothesis | Evidence links | Avoid causality claims when data lacks |

**Passing criteria:** learners distinguish real vs. simulated data, verify raw states and annotation timestamps, and accurately describe what has and has not been proven.

## 20. Case Study: Canary Rollout Followed by Degraded State

Hypothetical scenario:

- **14:00:** checkout/prod baseline is stable.
- **14:03:** new canary version enabled in region A.
- **14:06:** traffic to new version ramps from 5% to 20%.
- **14:08:** error ratio in A rises; region B stays normal.
- **14:10:** region A state transitions to Degraded.
- **14:12:** Loki records payment timeouts in the new version.
- **14:14:** slow Tempo traces show payment spans.
- **14:16:** canary traffic drops back to 0% after mitigation.
- **14:19:** region A SLIs recover.
- **14:25:** incident resolved after stability window.

### 20.1. Investigation Flow Diagram

~~~mermaid
flowchart TD
    A["Annotation: canary traffic shifted"] --> B["State timeline: A Degraded, B Healthy"]
    B --> C["Prometheus: errors, RPS, p95 by version"]
    C --> D["Loki: payment timeouts and error signatures"]
    D --> E["Tempo: slow spans by service/version"]
    E --> F{"Evidence matches deploy hypothesis?"}
    F -->|Yes| G["Mitigate per runbook, compare post-rollback"]
    F -->|Insufficient| H["Check vendor, traffic, config, and telemetry"]
    G --> I["Verify recovery & close incident"]
    H --> I
~~~

### 20.2. Valid Conclusion

There is a **temporal correlation** between the canary rollout and health degradation in region A. The hypothesis that a change in the new version causes timeouts grows stronger if errors occur exclusively on new-version traffic and drop when traffic shifts away.

You still cannot pinpoint a **specific line of code** without checking source, dependencies, and ruling out alternatives. Disabling canary and seeing errors vanish could also affect caches, routing, or traffic patterns simultaneously.

### 20.3. What If State Timeline Remained Healthy?

Check:

- Health rule only tracks `up` scrape, not 5xx.
- Threshold too high or pending period too long.
- Query merged A+B, diluting errors isolated to A.
- Canary traffic too small for SLIs to be reliable.
- Missing version/region labels.
- Step/rate window smoothed away the spike.

Never alter state manually to match expectations; fix state definitions or queries when evidence warrants.

## 21. Common Troubleshooting Table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Deploy annotation missing | Event not sent, wrong tags, wrong time range, permissions | Check event source, query, tags, and scope |
| Annotation shifted by hours | UTC/local timezone mismatch | Compare timestamps with timezone and dashboard config |
| State Healthy despite 5xx spike | State relies only on `up` | Review definition; add SLI and traffic checks |
| State shifts minutes after deploy | Rate window, step, alert pending, ingestion lag | Compare raw samples against event time |
| State oscillates continuously | Flapping, noisy threshold, dropped samples | Inspect raw probes, hysteresis, freshness |
| State stays green when datasource dies | Last not null/carry-forward masks missing data | Use Unknown/No data and sample timestamp |
| State shows “Down” after pod replacement | Grouped by pod instead of service | Check service-level SLIs and rollout labels |
| Incident declared later than errors | Detection/triage delay | Record first symptom and declared separately |
| Rollback complete yet errors stay high | Traffic not shifted yet, dependency outage, ingest lag | Check per-version traffic and SLIs |
| Tempo has no traces | Sampling, Collector, query window, retention | Trace producer → OTLP → Tempo |
| Loki has no logs | Parser, filter, agent, backlog, retention | Check streams/timestamps/ingestion |
| Log → trace link fails | UID, trace_id, time range, permissions | Verify correlation/data links |
| State row full of blank segments | Stale series, step, or missing samples | Inspect raw data, query, and time settings |
| Long-term dashboard hides outage | Step/downsampling/window smoothing | Narrow range, check raw retention |
| Deploys from wrong env appear | Annotation lacks env filter | Align service/env/region tags |
| No deploy near incident | Vendor/config/traffic change | Check other change sources instead of forcing blame |

## 22. Self-Assessment Exercises

### Exercise A — Distinguish Sources

Classify “`up=1`”, “deploy successful”, “incident resolved”, “`probe_success=0`”, and “5xx ratio=5%” into **scrape status**, **rollout status**, **process status**, **synthetic probe**, and **business SLI**. Name at least one thing **not proven** by each signal.

### Exercise B — Choose Panels

Pick State timeline, Status history, Time series, Stat, Table, or annotation:

1. Health of 12 services changing over 24 hours.
2. Per-minute probe pass/fail outcomes.
3. When error ratio began rising.
4. When deploy start/complete occurred.
5. Version serving traffic at the final timestamp.
6. Table of incident events and responders.

Explain how to keep time range and variables synchronized.

### Exercise C — Latency and Lag

Deploy complete annotation is at 14:05; State timeline turns Degraded at 14:10. Prometheus scrapes every 30 s, query step is 1 minute, and error ratio uses a 5-minute rate. Explain why you cannot claim the first failing request happened at 14:10; explain how logs/traces/raw samples verify exact onset.

### Exercise D — No Data or Down?

Checkout's `up` series stops returning after 14:20, yet a Last not null panel stays green from 14:15. Propose how to surface Unknown and how to inspect targets, sample timestamps, and telemetry freshness before concluding the service is Down.

### Exercise E — Causality

Error ratio spikes three minutes after a deploy. List at least five competing hypotheses and one verification check for each using Prometheus, Loki, Tempo, or deployment records.

### Exercise F — Dashboard Blueprint

Propose a checkout dashboard with a per-region State timeline, Time series for 5xx/RPS/p95, annotations for deployment/rollback/incident, an event source/time/version table, and links to Loki/Tempo. Specify the Unknown rule for missing data and how to compare before/after SLIs.

### Exercise G — Writing Qualified Conclusions

Facts: deploy complete 14:05; errors rose 14:09; rollback complete 14:16; errors dropped 14:19; logs show payment timeout; traces not yet inspected. Write:

- One **proven observation** sentence.
- One **hypothesis** still requiring verification.

Do not write “confirmed root cause is new code” without evidence.

### Exercise H — Timestamps

CI/CD stores **`2026-12-08T14:05:00Z`**; Grafana displays in local timezone. Explain why a screenshot showing only clock hours is insufficient when comparing against logs, and how to format timestamps in a postmortem.

## 23. Status Dashboard Acceptance Checklist

- [ ] Every state has a clear definition and telemetry source.
- [ ] Service health, deployment status, and incident lifecycle are separated.
- [ ] Panels preserve appropriate service/env/region/version labels.
- [ ] Value mappings do not equate Unknown with Healthy.
- [ ] Latest state checks freshness rather than masking No data with Last not null.
- [ ] Deployment/incident annotations carry reliable source, event ID, and timestamps.
- [ ] Started, traffic shifted, completed, and rollback are distinguished when needed.
- [ ] Annotations filter properly by environment/region, avoiding unrelated markers.
- [ ] UTC/local timezone handling is verified.
- [ ] Query step and rate window fit incident duration.
- [ ] Baseline before, peak degradation, and post-mitigation recovery are all covered.
- [ ] Error ratio is paired with request count/RPS to spot low traffic.
- [ ] Loki logs searched across the transition window.
- [ ] Tempo traces cross-checked when instrumentation/sampling supports it.
- [ ] Data links preserve time range, variables, and permissions.
- [ ] Version/region comparison performed to test deployment hypotheses.
- [ ] Incident timeline records event type, source, confidence, and evidence.
- [ ] Delay among event time, scrape/ingest, and Grafana query is understood.
- [ ] Flapping, stale metrics, and dropped series are handled properly.
- [ ] Dashboard provisioning is not mistaken for a real event generator.
- [ ] No credentials or sensitive data placed in annotations.
- [ ] Reports never claim causality solely from two adjacent vertical lines.

## 24. Key Takeaways

**Correlating status changes with deployments or incidents means placing verified change events along the same time axis as well-defined health signals.** State timeline and Status history show **state transitions and durations**; annotations show **change milestones**; Prometheus, Loki, and Tempo supply evidence on **impact magnitude, error paths, and scope**.

A deployment marker next to a Degraded band **does not automatically prove the deployment caused the incident**. Check timestamps, timezones, service/env/version, query steps, rate windows, missing data, traffic, logs, traces, and competing hypotheses. Good dashboards separate **what was observed**, **what is suspected**, and **what must be verified before acting**.
