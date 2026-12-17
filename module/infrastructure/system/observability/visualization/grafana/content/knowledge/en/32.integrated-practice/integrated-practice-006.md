# Visualizing Deployments Alongside Service Health

> **Chapter:** Integrated Practice  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

An SRE team deploys `checkout-api 2.8.0` in waves: staging, canary in one production cluster, and then progressive rollout to remaining clusters. Throughout the rollout, the operational dashboard must answer three questions simultaneously: **when and where did each deployment occur; how did each service's health state change; and do health changes align with the rollout?**

If you only look at deployment history, on-call knows which version shipped but not whether the service degraded. If you only look at an error rate chart, they see errors rising without knowing what just changed. If you only put annotations on one global chart, deployments across multiple services/clusters overlap and obscure timing relationships.

This lesson guides you through building **an integrated deployment-events and service-health dashboard**. We standardize an event schema, feed deployment events into Grafana annotations, visualize state via State timeline or Status history, add metrics/Logs/Traces panels, and build drill-down paths from deployment markers to operational evidence. The hands-on section uses canary/lab data to verify successful rollouts, failed rollouts, rollbacks, partial rollouts, and missing-telemetry cases.

**Learning outcomes:** design a deployment event record; distinguish deployment lifecycle from service health; choose point annotations vs. time regions; build annotation queries from an event store or Loki; build status series with value mappings; overlay deployment milestones onto time-series panels; compare pre/post-deploy windows; link logs/traces/change records; handle multiple services and clusters; and accept the dashboard using operational scenarios.

## 1. Operational Model: Deployment Events and Service Health Are Two Separate Streams

A deployment is a **change event**. Service health is a **time-varying observation**. They relate closely, yet neither replaces the other.

| Stream | Question | Example |
|---|---|---|
| Deployment events | What changed, where, and when? | Checkout v2.8.0 started canary at 10:05 UTC |
| Service health | How did the service perform over time? | Healthy → Degraded → Healthy |
| Metrics | How did quantitative signals change? | Error ratio rose, p95 latency rose |
| Logs | Which specific errors appeared? | Migration timeout, connection refused |
| Traces | Which requests slowed/failed and which span caused it? | Checkout call to inventory timed out |
| Alert events | When did alerting detect anomalous conditions? | HighErrorRate firing/resolved |

A good dashboard places these streams on a shared time axis within the same service/environment scope. It never proves causation automatically; it lets operators examine correlation and inspect evidence.

### Example Event Sequence

~~~text
10:00  Checkout v2.7.9 is Healthy
10:05  Deploy v2.8.0 starts in canary cluster
10:07  Error ratio rises from 0.2% to 4.8%
10:08  Service health transitions Healthy → Degraded
10:10  Alert HighErrorRate firing
10:13  Rollout halted, rollback to v2.7.9 starts
10:17  Error ratio drops
10:19  Service health returns to Healthy
10:22  Alert resolved
~~~

On the dashboard, on-call sees the 10:05–10:13 deployment region, service health transitions, error ratio, alert transitions, and links to logs/traces. Temporal correlation is an investigation clue, not absolute causal proof.

## 2. Defining Dashboard Questions and Users

Before picking panels, write down the questions the dashboard must answer:

1. Which deployments started/finished within the time range?
2. Which service, environment, cluster, and namespace does each deployment belong to?
3. What were the old/new versions and the rollout outcome?
4. How did service health change before, during, and after the rollout?
5. Did error rate, latency, traffic, or saturation shift abnormally?
6. Did any alert fire/resolve around that same window?
7. Can operators open logs/traces and the CI/CD change record from an event?
8. Did the rollout succeed across all clusters or only partially?
9. Does missing status data mean Healthy or Unknown?
10. Does the dashboard clearly separate a deployment event from a service outage?

### Three Perspectives

| User | What They Need | Priority Panels |
|---|---|---|
| On-call / SRE | Spot impact, compare before/after, drill down | Status timeline, error ratio, latency, deployment annotations |
| Release engineer | Rollout progress by cluster/service/version | Deployment table, rollout timeline, success/failure |
| Service owner | Service health and change history | Service status, RED metrics, logs/traces links |

An overview dashboard must not turn into a wall of raw logs and traces. Overview shows status and timing; detail pages handle deep investigation data.

## 3. Standardizing the Deployment Event Schema

Deployment events need stable identifiers and clear timestamps. A minimal schema:

| Field | Type | Example | Purpose |
|---|---|---|---|
| `event_id` | string | `dep-20261208-0042` | Unique event ID |
| `event_type` | string | `deployment` | Event classification |
| `started_at` | UTC timestamp | `2026-12-08T10:05:00Z` | Rollout start |
| `finished_at` | UTC timestamp/null | `2026-12-08T10:13:00Z` | Completion / region end |
| `environment` | string | `production` | Environment |
| `cluster` | string | `prod-hcm-01` | Cluster |
| `namespace` | string | `checkout` | Workload namespace |
| `service_name` | string | `checkout-api` | Target service |
| `version_from` | string | `2.7.9` | Previous version |
| `version_to` | string | `2.8.0` | New version |
| `rollout_stage` | string | `canary` | canary, progressive, full |
| `result` | enum | `succeeded` | started/running/promoted/succeeded/failed/rolled_back |
| `deploy_id` | string | `release-0042` | Rollout identifier |
| `change_url` | URL | Internal CI/CD link | Open change record |
| `commit_sha` | string | `a1b2c3d4` | Trace back to source |
| `actor` | string | `release-bot` | Deployment actor |

This is a suggested lab schema, not a mandatory Grafana schema. Standardize field names, timestamps, and enums across CI/CD systems before writing annotation queries.

### Point Events vs. Rollout Regions

- Use a **point event** when marking a single instant: deployment started, approval, rollback triggered.
- Use a **time region** when start/end bounds exist: canary window, rollout window, maintenance window.
- One rollout may emit multiple point events (started, promoted, failed) plus one summary region; avoid cramming every lifecycle transition into a single ambiguous marker.

### Timestamp Conventions

- Store event timestamps in UTC.
- Convert to whatever format your data source annotation query expects.
- Never mix timezone-less local timestamps with UTC.
- Document `finished_at` semantics clearly: rollout completion, not necessarily when the service stabilized.
- If an event is still running, leave `finished_at` null; never write current wall-clock time prematurely into historical storage.

## 4. Choosing a Data Source for Deployment Events

Three common approaches exist:

| Source | Advantages | Limitations / Controls Needed |
|---|---|---|
| Event store / SQL | Structured schema, clean filtering by service/cluster, explicit timestamps and links | Requires database management and access control |
| Loki deployment logs | Reuses log pipeline and `environment`/`service` labels | Log parsing, retention, and query limits; never turn every field into a stream label |
| Grafana annotations API / UI | Writes markers directly into Grafana | Requires producer integration, write permissions, and annotation lifecycle management |

### Source Selection Recommendations

- If CI/CD already emits structured events to an event store, use the event store as the queryable history source.
- If deployment controllers emit structured logs to Loki, query events with LogQL and map timestamp/text/tags per your plugin's annotation support.
- If only lightweight markers stored in Grafana are needed, use the annotations API/UI matching your deployment's API version and auth model.
- Keep deployment history's source of truth in CI/CD / the event store; dashboard annotations are the display/correlation layer.

**Never use `deploy_id` or `commit_sha` metric labels as long-term event history storage.** Every deploy creates new label values, exploding time-series cardinality. Metrics should capture operational state/rates with bounded dimensions; detailed event metadata belongs in event stores or logs.

## 5. Event Store and Annotation Query Example

Suppose a PostgreSQL table `deployment_events` exists:

~~~sql
CREATE TABLE deployment_events (
  event_id       text PRIMARY KEY,
  started_at     timestamptz NOT NULL,
  finished_at    timestamptz,
  environment    text NOT NULL,
  cluster        text NOT NULL,
  namespace      text NOT NULL,
  service_name   text NOT NULL,
  version_from   text,
  version_to     text NOT NULL,
  rollout_stage  text NOT NULL,
  result         text NOT NULL,
  deploy_id      text NOT NULL,
  change_url     text,
  commit_sha     text
);
~~~

A SQL annotation query can return fields corresponding to `time`, `timeEnd`, `text`, and `tags`:

~~~sql
SELECT
  started_at AS time,
  finished_at AS "timeEnd",
  service_name || ' ' || version_to || ' (' || result || ')' AS text,
  ARRAY[environment, cluster, service_name, result] AS tags
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment = '$environment'
  AND cluster IN (${cluster:sqlstring})
  AND service_name IN (${service:sqlstring})
ORDER BY started_at;
~~~

This illustrates mapping for a PostgreSQL data source annotation query. Macros and interpolation must be verified against your Grafana/PostgreSQL plugin version; column alias `timeEnd`, tag format, and variable formatters must match plugin docs. The query assumes `environment` is single-select while `cluster` and `service` allow multi-select via SQL string formatting. If Include All is enabled, never set custom All value to regex `.*` inside a SQL `IN` list; configure explicit list expansion or omit All in this query. Never concatenate raw user input into SQL unsafely.

### Point Events and Regions from SQL

- `time` is the start timestamp.
- `timeEnd` is the end timestamp; when populated, Grafana renders a time region.
- `text` is tooltip content.
- `tags` enables event filtering/categorization by field.

Never let the query fetch full deployment history when the dashboard views 6 hours. Apply time, environment, and service filters plus appropriate limits.

## 6. Deployment Events from Loki Example

A structured log from a release controller:

~~~json
{
  "event": "deployment",
  "event_id": "dep-20261208-0042",
  "environment": "production",
  "cluster": "prod-hcm-01",
  "namespace": "checkout",
  "service_name": "checkout-api",
  "version_from": "2.7.9",
  "version_to": "2.8.0",
  "rollout_stage": "canary",
  "result": "started",
  "deploy_id": "release-0042",
  "change_url": "https://ci.example.internal/releases/0042"
}
~~~

Structured logs can be stored in Loki with stable labels like `job`, `environment`, and `cluster`; keep granular attributes in the log body or structured metadata according to pipeline design. Avoid creating stream labels for `event_id`, `commit_sha`, `deploy_id`, or raw user identities if high cardinality results.

Example LogQL to find events:

~~~logql
{job="release-controller", environment=~"${environment:regex}"}
  | json
  | event="deployment"
  | service_name=~"${service:regex}"
~~~

This queries structured logs; to render them as annotations, configure a Loki annotation query matching your version/plugin capabilities, mapping timestamps and display fields. Never assume an arbitrary log query becomes an annotation without configuring it under Dashboard settings → Annotations.

### What to Verify

1. Is the log timestamp event time or ingestion time?
2. Does the JSON parser cleanly extract `service_name`, `version_to`, and `result`?
3. Did multi-value variables interpolate into valid regexes?
4. Does the annotation query return expected event times and text?
5. Do tags reflect environment/cluster/service/result?
6. Does the query bound the time range rather than scanning all deployment logs?

## 7. Grafana Annotations: Points, Regions, and Content

Dashboard annotations overlay events onto panel time axes. Annotations can be added manually, generated from data source queries, or pushed via API matching your Grafana deployment.

| Component | Role | Example |
|---|---|---|
| Time | Marker timestamp | Deployment started |
| Time end | Region end (if present) | Canary window ended |
| Text | Tooltip content | checkout-api 2.8.0 — canary started |
| Tags | Group/filter annotations | production, prod-hcm-01, checkout-api |
| Data link | Navigate to change record | CI/CD release URL |

### Creating an Annotation Query

1. Open Dashboard settings → Annotations.
2. Select Add annotation query.
3. Choose the data source storing deployment events.
4. Write a query scoped to the active time range and variables.
5. Map title/text/tags per the data source/plugin's supported fields.
6. Run Preview/Query Inspector if available.
7. Save and open a time range containing deployment events to verify markers.

Menu names and field mapping UIs vary across Grafana/plugin versions. Consult the UI/API docs of your running deployment.

### Designing Clear Markers

- One annotation per major transition, e.g., `started`, `promoted`, `failed`, `rolled_back`.
- Keep text concise with service, version, and result.
- Include environment/cluster/service in tags for filtering.
- Use regions for rollout windows when start/end timestamps are reliable.
- Avoid dumping full JSON payloads into tooltips.

An annotation is not service health. A `deployment succeeded` marker only states the pipeline finished; it does not prove error rate, latency, or user experience are healthy.

## 8. Designing Service Health States

To plot State timeline or Status history, you need a state series with stable semantics. Avoid inferring overall service health from a single metric measuring only one sub-aspect.

### Distinguishing Health Signals

| Signal | What It Measures | What It Does Not Prove |
|---|---|---|
| `up` | Whether Prometheus scraped the target successfully | That user requests succeed |
| `process_start_time_seconds` | When the process started | That the service is ready to serve |
| `service_ready` | Readiness per instrumentation | That end-to-end dependencies/SLIs are healthy |
| Error ratio | Failing request ratio in window | Error-free operation when traffic is zero |
| p95 latency | Percentile latency per query definition | That every request is fast |
| SLO burn rate | Rate of error budget consumption | Root cause of failures |

### Defining State Codes for the Lab

Assume a `service_health_status` gauge emitted by a health evaluator:

| Value | State | Meaning |
|---:|---|---|
| 0 | Down | Health evaluator confirms the service is not serving |
| 1 | Degraded | Service is serving while violating health conditions |
| 2 | Healthy | All health conditions are met |
| 3 | Maintenance | Planned maintenance window |

**No data/null is not 0.** When samples are absent, the dashboard must render Unknown/No data or a dedicated state; never silently turn missing telemetry into Down or Healthy.

### Example PromQL

~~~promql
max by (environment, cluster, service_name) (
  service_health_status{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

This assumes `service_health_status` emits one meaningful state per service/cluster and timestamp. If multiple evaluators/replicas emit values, define the aggregation rule upfront; `max` is only an example, not universally right for every model.

### If Only `up` Exists

~~~promql
min by (environment, cluster, service_name) (
  up{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

Results `0`/`1` show whether target scrapes failed per cluster under the chosen aggregation. Title the panel **Scrape target availability**—do not call it comprehensive service health. With multiple replicas per cluster, `min` drops the service to `0` if any single target goes down; `avg` reflects the fraction of up targets, yet still is not a user-facing SLI.

### Deriving State from SLIs

When deriving health state from error ratio/latency, define thresholds, evaluation windows, and zero-traffic rules explicitly. Centralize that logic in recording rules or a health evaluator for reuse. Never attach Healthy/Down colors directly to raw unnormalized metrics lacking explicit state semantics.

## 9. Choosing State Timeline vs. Status History

Both visualizations plot states over time, tailored to different reading styles.

| Visualization | Use When | How to Read |
|---|---|---|
| **State timeline** | You want continuous intervals and state transition boundaries | Each series/entity is a row; color spans intervals over time |
| **Status history** | You want discrete periodic status cells per timestamp bucket | Cells/segments show state per time step, suited to comparing many entities |

Option details vary across Grafana versions. Pick the panel matching your data shape and verify in the lab dashboard.

### Configuring State Timeline

1. Add a panel and choose **State timeline**.
2. Select the Prometheus data source and write a range query for the state metric.
3. Configure Format/Query type to return time series per service.
4. Under Value mappings, map `0 → Down`, `1 → Degraded`, `2 → Healthy`, `3 → Maintenance`.
5. Choose consistent colors following operational standards.
6. Configure row labels/legends to identify service and cluster.
7. Configure null/No value display as `Unknown`.
8. Check merge/consecutive values to avoid overly dense markers.
9. Set Min interval matching the health evaluator cadence.
10. Cross-check a real state transition interval against raw source events.

### Configuring Status History

1. Add a **Status history** panel.
2. Use a range query returning one series per service or cluster/service.
3. Map numeric state values to readable names.
4. Derive row names from service/cluster labels.
5. Bound the time range to dashboard goals.
6. Render `Unknown` for gaps with missing data.
7. Confirm the panel visibly distinguishes Healthy, Degraded, Down, and Maintenance.

### Never Turn Missing Samples into Healthy

If a query lacks samples over an interval, that state is **Unknown/No data** until proven otherwise. Investigate:

- Was the metric not scraped yet?
- Did the service not exist during that period?
- Did the exporter drop out?
- Is the query selector wrong?
- Has retention expired?

Depending on requirements, you may fill/transform nulls to show Unknown explicitly, never defaulting nulls to `2` (Healthy).

## 10. Value Mappings and Colors Must Share Consistent Semantics

Suggested lab mapping:

| Numeric Value | Display Text | Standard Color | Interpretation |
|---:|---|---|---|
| 0 | Down | Red | Health evaluator confirms service is not serving |
| 1 | Degraded | Orange | Serving while violating health conditions |
| 2 | Healthy | Green | Health conditions met |
| 3 | Maintenance | Blue / Gray | Planned maintenance active |
| Null | Unknown | Gray | Insufficient data to conclude |

This is an illustrative convention; operations teams must standardize colors and semantics across all dashboards. Avoid using identical red styling for both deployment failed and service down without clear labels/text; viewers must immediately tell deployment result from health state.

### Two Separate State Domains

**Deployment lifecycle:**

- Started
- Running/Canary
- Promoted
- Succeeded
- Failed
- Rolled back

**Service health:**

- Healthy
- Degraded
- Down
- Maintenance
- Unknown

For instance, a deployment may have `Succeeded` while service health turns `Degraded` minutes later. The dashboard must display both outcomes independently.

## 11. Overlaying Deployment Annotations on Metrics Charts

Grafana dashboard annotations appear on time-series panels to mark events along the timeline. With annotation queries properly configured, viewers can align events against metrics such as:

- Request rate.
- Error ratio.
- p50/p95/p99 latency.
- Saturation (CPU, memory, queue depth, connection pools).
- SLO burn rate.

### Example Request Rate by Service

~~~promql
sum by (environment, cluster, service_name) (
  rate(
    http_requests_total{
      environment="$environment",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

### Error Ratio by Service

~~~promql
100 *
sum by (environment, cluster, service_name) (
  rate(
    http_requests_total{
      environment="$environment",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      status_code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (environment, cluster, service_name) (
  rate(
    http_requests_total{
      environment="$environment",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
and on (environment, cluster, service_name)
(
  sum by (environment, cluster, service_name) (
    rate(
      http_requests_total{
        environment="$environment",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}"
      }[$__rate_interval]
    )
  ) > 0
)
~~~

If the status label has a different name, substitute the real label. The `and on(...)` guard retains only services with positive traffic in the window; services without requests are not displayed as `0` error ratio as if valid data existed. Verify No data/No traffic panel behavior.

### p95 Latency from Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, environment, cluster, service_name) (
    rate(
      http_request_duration_seconds_bucket{
        environment="$environment",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

This query assumes a classic histogram with bucket label `le`. For native histograms or different schemas, adapt the query to match your instrumentation/backend.

### Reading Deployment Markers Alongside Metrics

1. Select a time range covering 15 minutes before and at least 30 minutes after the rollout.
2. Locate the `started` and `succeeded`/`failed` annotations.
3. Inspect error ratio, latency, and traffic prior to the marker.
4. Compare when service state shifted to Degraded/Down relative to the event.
5. Inspect alert firing/resolved events.
6. Open logs/traces around the anomaly timestamp.
7. Note concurrent changes: traffic spikes, dependency outages, config changes.

Never blame a deployment just because its marker sits near a metric spike. Gather corroborating evidence from logs/traces, rollout scope, versions, dependencies, and concurrent changes.

## 12. Visualizing Rollout Progress by Service and Cluster

During multi-cluster rollouts, a single aggregated status can hide partial failures. For example, 4/5 clusters succeeded while one cluster remains stuck on an older version.

### Recommended Deployment Table Fields

| Field | Purpose |
|---|---|
| Environment | Staging/production |
| Cluster | Where rollout occurred |
| Namespace | Workload scope |
| Service | Updated service |
| Version from → to | Version transition |
| Stage | Canary/progressive/full |
| Result | Started/succeeded/failed/rolled_back |
| Started/finished | Duration and ordering |
| Deploy ID | Rollout identifier |
| Change URL | Link to CI/CD / change record |

### Example Rollout Status Table

| Cluster | Service | Version | Stage | Result | Current Health |
|---|---|---|---|---|---|
| prod-hcm-01 | checkout-api | 2.8.0 | Full | Succeeded | Healthy |
| prod-hcm-02 | checkout-api | 2.8.0 | Full | Succeeded | Degraded |
| prod-hcm-03 | checkout-api | 2.7.9 | Blocked | Failed | Healthy |
| prod-hcm-01 | payment-api | 4.1.2 | Canary | Running | Healthy |

Hypothetical data. Keep Deployment result and Service health as two separate columns. Merging them into one "Status" column tricks readers into confusing pipeline success with service health.

### Never Aggregate Away the Cluster Dimension

If status queries aggregate only by service, one Healthy cluster can mask a Down cluster elsewhere. During multi-cluster rollouts, keep `cluster` in series:

~~~promql
max by (environment, cluster, service_name) (
  service_health_status{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

Aggregate to service level only after defining explicit aggregation rules: all clusters healthy, quorum healthy, or percentage of healthy clusters. Never use `max` by default to declare the entire service healthy.

## 13. Designing Dashboard Layout Along the Investigation Flow

Reference layout:

~~~text
┌──────────────────────────────────────────────────────────────┐
│ Variables: Environment | Cluster | Namespace | Service       │
│ Time range | Refresh                                        │
├──────────────────────────────────────────────────────────────┤
│ Deployment summary: Running | Succeeded | Failed | Rollback   │
├──────────────────────────────────────────────────────────────┤
│ Service state timeline (each row = service/cluster)           │
├──────────────────────────────────────────────────────────────┤
│ Request rate + Error ratio + p95 latency                     │
│ Deployment annotations on shared timeline                    │
├──────────────────────────────────────────────────────────────┤
│ Rollout table: version, stage, result, started, finished      │
├──────────────────────────────────────────────────────────────┤
│ Alerts | Logs | Traces | Change links                         │
└──────────────────────────────────────────────────────────────┘
~~~

### Reading Order

1. Pick environment/cluster/service and time range.
2. Check deployment status summary.
3. Scan State timeline for services changing state.
4. Correlate deployment markers with RED metrics.
5. Check the rollout table for cluster/version differences.
6. Drill down into logs/traces and CI/CD.

### Required Variables

- `environment`: staging/production.
- `cluster`: specific cluster or All within permitted scope.
- `namespace`: namespace.
- `service`: deployed service.
- `deploy_id`: optional variable only when the list is small/scoped; avoid loading all deployment IDs globally.

Avoid defaulting every variable to All if that queries hundreds of services and thousands of pods. Use chained variables to narrow scope and enforce query limits at the backend.

## 14. Data Links: From Deployment Event to Change Record

The deployment table should carry `change_url` or an identifier usable to construct a link.

### Configuring Links

1. In the Table panel, open Field overrides for `change_url` or the deployment column.
2. Add a Data link.
3. Point to the validated/allowlisted URL field from the event.
4. Set a clear title like `Open release record`.
5. Test opening the link with an authorized operational account.

If constructing URLs from variables, apply proper formatting/escaping and never permit arbitrary user-controlled URLs. If the CI/CD URL requires authentication, viewers still need valid CI/CD permissions.

### Linking to a Service Detail Dashboard

Data links can pass:

- Environment.
- Cluster.
- Service.
- Time range.
- Deploy ID.

URLs must reference stable dashboard UIDs and exact target variable names. Test single/multi-select values, spaces, slashes, and special characters.

### Linking Logs and Traces

- From a deployment row, open Loki Explore scoped around the event time range.
- From logs carrying a trace ID, use derived fields/data links to open Tempo.
- From metric exemplars, open traces where instrumentation and exemplar mapping support it.
- Preserve service/environment/time scope across every link.

Never place tokens or credentials in URLs. Links only navigate; they never grant access to Grafana, Loki, Tempo, or CI/CD.

## 15. Alert Transitions on the Same Timeline

Deployment events, service health, and alert states should appear as distinct layers:

| Layer | Example | Meaning |
|---|---|---|
| Deployment annotation | Release started | Change initiated |
| Health state | Degraded | Health evaluator recorded state |
| Alert transition | HighErrorRate firing | Alert rule condition satisfied |
| Recovery event | Rollback completed | Recovery action finished |

An alert often fires several minutes after a deployment due to pending periods and evaluation intervals. Never force alert timestamps to equal deployment timestamps.

### Checking Alert Context

- Do rule labels include accurate `environment`/`service`/`cluster`?
- Do annotations/summaries contain valid dashboard links?
- Does alert history align to the same timezone (UTC) as deployment events?
- Did the alert resolve due to rollback or merely because the condition lapsed?
- Do notifications link to relevant logs/traces or runbooks?

Alerting has its own evaluation lifecycle. Dashboard annotations help read history; they never replace alert rules or alert state history.

## 16. Pre/Post-Deployment Comparison

To assess impact, choose a baseline window before deployment and an observation window afterward.

Example:

| Window | Relative Timing | Purpose |
|---|---|---|
| Pre-deploy | 15 minutes before rollout starts | Baseline traffic, errors, latency |
| Canary | Rollout start to promotion/abort | Evaluate canary |
| Post-deploy | 30 minutes after rollout finishes | Verify stability |
| Recovery | After rollback/hotfix | Verify recovery |

### Metrics to Compare

- Request rate: did traffic shift significantly?
- Error ratio: both error ratio and absolute error rate.
- p95/p99 latency: tail performance.
- Saturation: CPU, memory, queues, connection pools.
- Availability/SLI: successful request ratio per definition.
- Service health state: Healthy/Degraded/Down/Unknown.

### Avoiding Flawed Comparisons

1. Compare identical service, environment, and cluster scope.
2. Compare matching days/hours if traffic is cyclical.
3. Isolate the canary cluster from un-upgraded clusters.
4. Never compare error ratios when one window had zero traffic.
5. Inspect sample counts and scrape gaps.
6. Record concurrent changes happening in the same window.
7. Assess both magnitude and duration of regressions.

Grafana dashboard time shifts can help on some panels, though they do not automatically align to deployment timestamps. When comparing per deployment, read event start/end from the event store and choose exact windows, or use a reproducible analysis workflow.

## 17. Filtering Annotations by Environment, Service, and Rollout Stage

A dashboard may accumulate many deployment events within a time range. If annotation queries return everything, markers clutter charts and become unreadable.

### Scoping Annotations

- `environment` must match the dashboard variable.
- `service` filter must support Multi-value using the right formatter.
- `cluster` should appear in tags or text during cluster-by-cluster rollouts.
- Query only needed event types, e.g., deployment, rollback, config change.
- Bound the time range inside the annotation query.
- Keep large raw event payloads out of tooltips.

### Useful Tags

| Tag | Used to Filter | Notes |
|---|---|---|
| environment | staging/production | Primary scope |
| cluster | prod-hcm-01 | Distinguishes per-cluster rollouts |
| service | checkout-api | Service ownership |
| result | failed/rolled_back | Filter by outcome |
| stage | canary/full | Distinguish rollout phase |

Avoid using commit SHA or deploy ID as tags if cardinality is high and per-ID tag filtering isn't needed. Detailed fields can remain in tooltip text or the event table.

### Concise Annotation Text

Examples:

~~~text
checkout-api 2.8.0 — canary started
checkout-api 2.8.0 — canary failed
checkout-api 2.7.9 — rollback completed
~~~

Text should tell viewers service, version, stage, and result directly in the tooltip. Detailed links open the CI/CD record.

## 18. Visualizing Multiple Concurrent Deployments

With many services, annotations can overlap. Tailor presentation to event volume:

- Overview dashboard: show only major events (started, promoted, failed, rollback).
- Per-service dashboard: show every stage transition in the time range.
- Rollout detail dashboard: filter by deploy ID and show the complete lifecycle.
- Deployment table: always preserve a sortable/filterable list, even when chart markers overlap.

### Avoiding Annotation Overload

If a rollout updates 50 pods and each pod emits an event, do not draw 50 markers on the overview. Aggregate by service/cluster/stage in the event store or query while keeping per-pod detail in a table or CI/CD. A summary marker should preserve counts and results, e.g., "checkout-api canary: 48/50 pods ready".

### Per-Cluster Rollouts

If a rollout runs concurrently across three clusters, draw three distinct regions or three rows in the rollout table. Never collapse them into one region if start/end times and outcomes differ. One cluster can roll back while two others proceed.

## 19. Creating Recording Rules for Health States

When multiple dashboards need the same service state, avoid duplicating complex expressions and varying thresholds across panels. Standardize using recording rules or a health evaluator.

Hypothetical rule example:

~~~yaml
groups:
  - name: service-health
    interval: 30s
    rules:
      - record: service:error_ratio:rate5m
        expr: |
          sum by (environment, cluster, service_name) (
            rate(http_requests_total{status_code=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (environment, cluster, service_name) (
              rate(http_requests_total[5m])
            ),
            1e-9
          )
~~~

This rule only computes error ratio; **it is not a state code yet**. To emit health state, define thresholds, minimum traffic floors, and no-data handling explicitly in an evaluator or dedicated rules. For instance:

~~~yaml
      - record: service:health_degraded
        expr: service:error_ratio:rate5m > 0.05
~~~

Illustrative rules must be completed with traffic/no-data guards, labels, and Down/Maintenance states per actual policy. Never infer Healthy from the absence of a `degraded` series without verifying underlying metric existence.

### Why Standardize?

- Dashboards A and B share the exact same health definition.
- State timeline never disagrees with alert rule thresholds.
- Release reports can compare pre/post-deploy health consistently.
- Prevents a panel from glowing green while an alert fires degraded due to divergent logic.

### Verifying Recording Rules

1. Confirm the rule is loaded.
2. Open Prometheus query UI / Explore and inspect recorded series.
3. Verify `environment`/`cluster`/`service` labels.
4. Test zero-traffic behavior.
5. Test missing input series behavior.
6. Cross-check against alert rules and the health evaluator.
7. Record evaluation interval and scrape interval.

## 20. Building the Service Health Panel Alongside Deployment Annotations

A State timeline panel can use:

~~~promql
max by (environment, cluster, service_name) (
  service_health_status{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

Reference settings:

| Setting | Suggested Value | Rationale |
|---|---|---|
| Visualization | State timeline | Shows state intervals |
| Query type | Range | Requires history |
| Legend / Display name | `service_name` + `cluster` | Distinguishes rows |
| Value mappings | 0 Down, 1 Degraded, 2 Healthy, 3 Maintenance | Readable state labels |
| No value | Unknown | Never infer missing data |
| Tooltip | All series or single | Inspect concurrent states |
| Min interval | Matches evaluation/scrape interval | Avoids wasteful oversampling |
| Annotations | Deployment event query | Correlate changes |

Setting names vary across Grafana versions. Map row labels and fields according to the returned data frame shape.

### One Panel Is Not Enough for Every Signal

Arrange dedicated panels:

1. Service state timeline.
2. Request rate.
3. Error ratio.
4. p95 latency.
5. Rollout table.
6. Deployment annotations overlaid on time-series panels.

When annotations are enabled at dashboard level, verify they render on the intended panels; Table and State history panels display annotations differently or may not support vertical line overlays like Time series. Never assume every visualization draws vertical markers identically.

## 21. Adding Metrics, Logs, and Traces Around Deployments

### Metrics

Keep overview panels at service/cluster grain. Example:

~~~promql
sum by (environment, cluster, service_name) (
  rate(http_requests_total{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }[$__rate_interval])
)
~~~

### Logs

Search logs by service and deployment window:

~~~logql
{environment=~"${environment:regex}", cluster=~"${cluster:regex}", service_name=~"${service:regex}"}
  | json
  | level=~"error|warn"
~~~

Labels and field names must match your log pipeline. If deployment events share the same stream, filter event types separately; never mix release logs and application logs in an uncategorized query.

### Traces

In Tempo, bound searches by service/operation and deployment timing. Conceptual TraceQL example:

~~~text
{ resource.service.name = "checkout-api" }
~~~

This basic query illustrates service scoping; add attributes/conditions matching your instrumentation and TraceQL version. Never assume all traces share identical span attributes.

### Correlation Path

~~~mermaid
flowchart LR
    D["Deployment annotation"] --> M["Metrics around rollout"]
    D --> L["Loki logs by service/time"]
    L --> T["Trace ID / derived field"]
    M --> X["Exemplar, if available"]
    X --> T
    T --> C["Tempo trace detail"]
    D --> R["CI/CD change record"]
~~~

The goal is minimizing steps during incident response. Preserve time range, service, and environment when moving from dashboard to Explore.

## 22. Checking Dashboard Provisioning and Ownership

If the dashboard is managed via provisioning or GitOps:

- Store dashboard JSON and annotation queries in the source of truth.
- Keep data source UIDs consistent across environments by convention.
- Do not hardcode divergent UIDs across staging/production if pipelines support standardized mapping.
- Document owner and folder permissions.
- Grant Query permissions on data sources matching viewer personas.
- Verify CI/CD links resolve properly from each Grafana instance.
- Never store event store credentials inside dashboard JSON.
- Include annotation queries and panel mappings in PR reviews.

### Multi-Environment Differences

| Setting | Staging | Production |
|---|---|---|
| Datasource UID | prom-staging | prom-prod |
| Event datasource | deploy-events-stg | deploy-events-prod |
| Default environment | staging | production |
| Folder | Observability / Staging | Observability / Production |
| CI/CD link | Staging release UI | Production change UI |
| Permissions | Team staging | On-call/owner teams |

UIDs above are illustrative. Use appropriate provisioning variables/templating; never assume exporting dashboard JSON automatically maps data source UIDs in target environments.

### Access Control

Deployment annotations can expose versions, change URLs, actors, or release metadata. Expose only authorized fields; keep tokens, secrets, and sensitive data out of tooltips. Viewers still need appropriate permissions on underlying data sources and target CI/CD systems.

## 23. Hands-On Lab: Building a Deployment and Service Health Dashboard

**Lab context:** A system has three services (`checkout-api`, `payment-api`, `inventory-api`), two environments (`staging`/`production`), and two production clusters. CI/CD emits deployment events into PostgreSQL or Loki. Prometheus collects request metrics plus a synthetic health state metric. Learners build an on-call dashboard tracking rollouts alongside service health.

Use only approved lab or staging data. Never inject fake deployments, alert spam, or high-cardinality labels into production.

### Phase A — Prepare Data Sources

1. Record Grafana version and data source UIDs.
2. Confirm Prometheus provides request counters, latency histograms, and target health.
3. Confirm Loki has application logs and/or structured release logs.
4. If using PostgreSQL, create `deployment_events` in the lab database.
5. Choose the primary event source; document whether source of truth is CI/CD/event store or Loki.
6. Create at least 6 events: started, succeeded, failed, promoted, rollback started, and rollback completed.
7. Use UTC timestamps and consistent service/environment/cluster naming.
8. Verify event time vs. ingestion time if the log pipeline has delay.
9. Verify data source permissions for learner accounts.
10. Document which fields may be exposed on dashboards and which must remain hidden.

### Phase B — Standardize Service Health

11. Define lab health semantics: Down, Degraded, Healthy, Maintenance, Unknown.
12. Create or use `service_health_status` emitting values `0–3`.
13. Generate samples per service and cluster across multiple timestamps.
14. Create a missing-sample gap to verify `Unknown`.
15. Simulate a scraped target going down while service-level health is evaluated independently.
16. Open Explore and verify PromQL returns time series with expected labels.
17. Ensure each service/cluster has no conflicting state samples at identical timestamps.
18. Record evaluation interval and scrape interval.

### Phase C — Create Dashboard and Variables

19. Create a new dashboard in the lab folder.
20. Create `environment` variable.
21. Create `cluster` variable dependent on `environment`.
22. Create `service` variable dependent on `environment`/`cluster`.
23. Create `namespace` variable if instrumentation requires it.
24. Verify Single/Multi/All and default values.
25. Keep All bounded to authorized scope.
26. Set default time range to cover a deployment event.
27. Choose a sensible refresh interval; avoid rapid refresh solely for demo effect.
28. Confirm variables never strip scope from event queries or panel queries.

### Phase D — Build Deployment Annotations

29. Create an annotation query from the event store or Loki.
30. Map event time, text, and tags.
31. Where `started_at`/`finished_at` exist, render rollout regions.
32. Filter annotations by environment/service.
33. Keep text concise with service, version, stage, and result.
34. Verify markers align to accurate UTC timestamps.
35. Verify started, failed, succeeded, and rollback markers look distinct.
36. If the annotation query lacks support for a desired field, use an event table or alternative plugin mapping and document the limitation.

### Phase E — Build Service State and Metrics Panels

37. Create a State timeline by service/cluster.
38. Configure Value mappings for `0–3` and `Unknown`.
39. Create Status history if discrete time-slice comparisons help.
40. Create Request rate Time series.
4. Create Error ratio Time series.
42. Create p95 latency from histogram.
43. Enable annotations on relevant Time series panels.
44. Create a rollout table showing version/stage/result/start/end.
45. Keep deployment result and service health as separate fields.

### Phase F — Correlation and Acceptance

46. Add a Data link from deployment rows to CI/CD change records.
47. Add links from services to Logs/Explore preserving time range and service.
48. Verify Loki logs carrying trace IDs/derived fields if supported by the pipeline.
49. Verify Tempo trace details within the time window.
50. Run scenarios: successful deploy, failed canary, rollback, partial rollout, missing telemetry, and alert firing.
51. Compare metrics before/during/after deployment.
52. Confirm the dashboard never claims causation solely from timestamp alignment.
53. Test with an appropriately scoped Viewer/On-call account.
54. Verify staging and production data source mappings.
55. Save redacted screenshots or evidence, recording UIDs and versions.
56. Hand over a runbook covering event source, state semantics, owners, permissions, and known limitations.

### Required Submission Evidence

| Item | Criteria |
|---|---|
| Deployment event schema | Includes ID, timestamps, environment/cluster/service/version/result |
| Event source | Clear source of truth and retention documented |
| Annotations | Accurate UTC markers/regions, concise text and tags |
| Service state | Value mappings for `0–3` and `Unknown` |
| Metrics | Request rate, error ratio, latency |
| Rollout table | Separates stage/result from service health |
| Correlation | Scoped Logs/Traces/CI links |
| Partial rollout | Shows per-cluster status accurately |
| Missing telemetry | Never guesses Healthy/Down |
| Permissions | Viewer accesses only authorized sources and links |
| Reproducibility | Records Grafana version, data source UIDs, dashboard UID |
| Handover | Runbook and limitations |

## 24. Operational Scenario Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| D01 | Deployment started | Marker appears at start time |
| D02 | Deployment has start/end | Rollout region spans exact interval |
| D03 | Deployment succeeded, service Healthy | Both deployment and health render separately |
| D04 | Deployment succeeded, service Degraded | Pipeline success is never treated as service healthy |
| D05 | Deployment failed | Failed marker/result appears |
| D06 | Rollback started/completed | Separate lifecycle markers appear |
| D07 | Canary in one cluster only | Event appears only for that cluster |
| D08 | Multi-cluster rollout | Each cluster shows its own timing/result |
| D09 | One cluster fails, others succeed | Aggregation never hides partial failure |
| D10 | Service health turns Degraded post-deploy | Timeline and metrics show transition |
| D11 | Health recovers to Healthy after rollback | Timeline shows recovery |
| D12 | Missing health samples | Unknown/No data, never Healthy |
| D13 | Scrape target down | Scrape availability distinguished from service health |
| D14 | No traffic | Zero error ratio never assumed healthy |
| D15 | Delayed event log | Uses event timestamp rather than ingestion time when semantics require |
| D16 | Missing `finished_at` | Renders point or ongoing event per design |
| D17 | Duplicate event delivery | Deduplicated by `event_id` at source/query if needed |
| D18 | Excessive deployment events | Overview shows key events; table keeps full detail |
| D19 | Time range excludes deployment | No out-of-range markers rendered |
| D20 | Environment changes | Annotations, metrics, and state all switch scope |
| D21 | Multi-value service | Queries and annotations filter selected list properly |
| D22 | All clusters | Returns only authorized data |
| D23 | Annotation query fails | Displays clear error rather than pretending no deployments |
| D24 | Event store disconnects | Health panels still operate; marks event source unavailable |
| D25 | Loki parser fails on JSON | Fails visibly rather than silent loss; Query Inspector flags parse issue |
| D26 | Unauthorized CI/CD URL | Dashboard reads events fine; clicking link prompts access |
| D27 | Local/UTC timezone mismatch | Test catches marker offset; standardized to UTC |
| D28 | Alert fires after pending period | Alert timestamp independent of deploy timestamp |
| D29 | Inverted state color mappings | Value mappings and labels catch mismatch |
| D30 | Dashboard Viewer | Sees only permitted dashboards/data sources |
| D31 | Multi-replica state metric | Aggregated per defined semantics |
| D32 | Overlapping deployment markers | Tooltip/tags/table disambiguate |
| D33 | Old/new rollout versions | Table shows accurate `version_from`/`to` |
| D34 | Long annotation text | Tooltip remains readable without leaking sensitive JSON |
| D35 | Extended rollout region | `timeEnd` accurate without overshooting actual duration |
| D36 | Continuous new `deploy_id` labels | Metrics never abused as an event store |
| D37 | Logs carry trace ID | Data link opens matching trace if available |
| D38 | Metrics carry exemplars | Trace link works where data source supports |
| D39 | Staging/production datasource mapping | Never points to wrong environment's event store |
| D40 | Dashboard provisioning | Queries/annotations/UIDs managed via source of truth |

### PASS Criteria

- Deployment events and service state display independently.
- Annotations carry accurate timestamps, text, and scope.
- Partial rollouts are never masked by service-level aggregation.
- No data is never arbitrarily mapped to Healthy/Down.
- Metrics/logs/traces links land on the right service and time range.
- Viewers never gain permissions beyond Grafana/data source/CI/CD policies.
- Negative tests write nothing outside the lab.

## 25. Troubleshooting: Wrong Marker Times or Incorrect States

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No deployment annotations visible | Query disabled/unsaved or time range misses events | Check Annotations settings and query |
| Markers shifted by minutes/hours | Timezone or event time vs. ingestion time | Standardize UTC, check timestamp source |
| Markers lack tooltips | Wrong text/field mapping | Inspect annotation query output |
| No rollout region drawn | Missing `timeEnd`/`finished_at` or plugin doesn't map | Check field mapping; use point event if end missing |
| Every deployment has the same color | Result omitted from text/tags/styling | Categorize by result, keep clear rollout table |
| Overcrowded markers | Query fetches pod-level events on overview | Aggregate by service/cluster, drill down |
| Annotations ignore service filter | Broken variable interpolation or missing tags | Inspect interpolated query |
| SQL annotation query errors | Wrong macro/column alias/formatter | Check plugin docs and Query Inspector |
| Loki query finds logs without annotations | Query not registered under Dashboard annotations | Add annotation query and map timestamp/text |
| Event table has data while markers stay blank | Annotation query reads wrong time field | Check plugin's required schema |
| State timeline always Down | Wrong state mapping or query aggregation | Inspect raw values in Explore |
| State timeline always Healthy | Null/No data filled improperly | Map null to Unknown |
| One cluster Down while service looks Healthy | Aggregation dropped `cluster` dimension | Preserve `cluster` in series/table |
| Scrape `up=0` while service still serves | Scrape failure ≠ service outage | Label panel as scrape availability |
| Service health flaps rapidly | Health evaluator lacks hysteresis | Review window, debounce, evaluation policy |
| State panel shows duplicate rows | Multiple evaluators/replicas | Define aggregation/unique label |
| State panel loses history | Narrow range query or short retention | Check time range, scrape, retention |
| Deployment succeeded while health degraded | Pipeline success ≠ user-facing health | Keep states separate; investigate metrics |
| Rollback marker lacks version | Event schema missing `version_from`/`to` | Standardize event producer |
| CI/CD link opens wrong release | Wrong URL mapping/UID | Check field value and allowlist |
| Link opens 403 | Viewer lacks CI/CD permissions | Request access via CI/CD workflow |
| Trace link fails to open | Broken trace ID/derived field or data source mapping | Check log parsing and Tempo UID |
| Dashboard shows no logs post-deploy | Wrong time range/selector/retention | Query Loki directly in Explore |
| Annotation query scans too broadly | Missing time/environment/service filters | Scope down the query |
| Release events inflate metric cardinality | `deploy_id`/`version`/`commit` labels on metrics | Move event metadata to logs/event store |
| Annotation leaks sensitive data | Text includes unapproved actor/URL/payload | Redact fields, review access |
| Staging dashboard shows production deploys | Wrong data source UID/default variable mapping | Fix provisioning and data sources |
| Dashboard misses older events | Event retention/pagination/query cap | Inspect historical event source |
| Alert marker aligns with deploy time | Temporal coincidence, not proof of causation | Gather corroborating evidence |
| Time series panel hides annotations | Panel type/config disables overlay | Check panel visualization and annotation settings |

### Diagnostic Sequence

1. Verify the event exists in the source of truth.
2. Verify event timestamp/timezone and query time range.
3. Run the annotation query standalone in the data source.
4. Check `time`/`timeEnd`/`text`/`tags` field mappings.
5. Verify variables, filters, and permissions.
6. Cross-check raw health metrics in Explore.
7. Check Value mappings, null handling, and aggregation.
8. Check panel types, dashboard annotations, and data links.
9. Document limitations specific to your Grafana/plugin version.

## 26. Self-Assessment Questions

1. How does a deployment event differ from a service health state?
2. Why does `deployment succeeded` not imply the service is `Healthy`?
3. When should you use a point annotation vs. a time region?
4. Which timestamps and identifiers should a minimal event schema contain?
5. Why is a stable `event_id` important?
6. How does event time differ from ingestion time?
7. Why avoid `deploy_id`/`commit_sha` as long-term Prometheus labels?
8. What trade-offs exist among event stores, Loki, and Grafana annotations API?
9. Which fields must an annotation query map?
10. Why must annotation queries be bounded by time range and service?
11. How do State timeline and Status history differ in reading style?
12. Why must No data never be mapped arbitrarily to Down or Healthy?
13. What does the `up` metric measure, and what does it not measure?
14. Why use a unified health evaluator or recording rules?
15. During multi-cluster rollouts, why preserve the `cluster` dimension?
16. What failure scenario can `max` aggregation by service hide?
17. How should partial rollout failures be displayed?
18. Which metrics belong alongside deployment annotations?
19. Why examine request rate alongside error ratio?
20. What bucket data does `histogram_quantile` p95 require?
21. Why aren't aligned markers and metric spikes proof of causation?
22. Which panels should an on-call deployment/health dashboard include?
23. What controls are needed on Data links from a deployment table?
24. Why doesn't a CI/CD link grant access automatically?
25. Does an alert firing timestamp have to match deployment start time?
26. When should you use recording rules for service state?
27. How do you prevent annotation overload?
28. What should you check if a Loki query returns logs while annotations remain empty?
29. How do you distinguish a scrape failure from a service outage?
30. What must PASS before handing over an integrated-practice dashboard?

## 27. Deployment and Service Health Dashboard Acceptance Checklist

1. **Event schema:** includes event ID, event type, start/end, environment, cluster, namespace, service, version, and result.
2. **Source of truth:** CI/CD/event store/Loki clearly established as historical source.
3. **Timestamp:** UTC used, distinguishing event time from ingestion time.
4. **Event point/region:** accurate semantics without fabricating finished times.
5. **Annotations:** queries have clear time filters, tags, text, and scope.
6. **Annotation volume:** overview shows key events; tables/detail keep granular logs.
7. **State model:** Down/Degraded/Healthy/Maintenance/Unknown explicitly defined.
8. **State source:** service health never equated with scrape `up`.
9. **Value mappings:** consistent labels and colors.
10. **Missing data:** Unknown/No data never converted into Healthy.
11. **Multi-cluster:** cluster preserved to inspect partial rollouts.
12. **Metrics:** request rate, error ratio, latency, and saturation properly scoped.
13. **Time windows:** baseline, canary, post-deploy, and recovery windows supported.
14. **Alerts:** alert transitions tracked independently of deploy timestamps.
15. **Logs:** queried by service/time without loading wide raw logs.
16. **Traces:** trace links point to the right data source, service, and time range.
17. **Deployment table:** displays version, stage, result, start/end, and change URL.
18. **Data links:** validated URLs free of secrets.
19. **Variables:** environment/cluster/service properly scoped; Multi/All tested.
20. **Permissions:** dashboard, data source, and CI/CD access verified.
21. **Provisioning:** data source UIDs, dashboard UID, and source of truth stable.
22. **Partial rollout:** one failed cluster is never masked by healthy clusters.
23. **No traffic:** error ratio and availability never misinterpreted.
24. **Performance:** annotation/event queries bounded by time range; overview panels lightweight.
25. **Testing:** D01–D40 executed or justified as Not Applicable.
26. **Evidence:** redacted queries, screenshots, and results saved.
27. **Ownership:** owners assigned for event schema, health state, and dashboard.
28. **Runbook:** deploy-related incident investigation guide exists.
29. **Limitations:** unsupported feature/version/plugin/backend gaps documented.
30. **Review:** on-call and release owners confirm usability.

**Key Takeaways:** An integrated dashboard must show **what was deployed, what state each service is in, and how operational signals shifted along one shared timeline**. Deployment annotations mark change milestones; State timeline/Status history shows service health; metrics, logs, traces, and alerts provide investigation evidence. Keep deployment lifecycle and service health as two independent streams, preserve cluster/service scope where needed, and never mistake temporal correlation for proven causation.

### Official References

- [Grafana — Annotations](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/annotate-visualizations/).
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/state-timeline/).
- [Grafana — Status history visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/status-history/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Table visualization and data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/).
- [Grafana — Loki query editor](https://grafana.com/docs/grafana/latest/datasources/loki/query-editor/).
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Explore logs and traces](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
