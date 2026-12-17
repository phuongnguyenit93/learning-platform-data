# Placing Release Markers Beside Error or Latency Changes

## 1. Objective and operational context

In the **Application Dashboards** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources. When an application sees rising errors or latency after a deploy, the on-call engineer must answer quickly: **what change was released, when, to which environment, and does the telemetry shift align with the rollout?**

A dashboard that only plots error rate/p95 without change markers forces readers to switch to the CI/CD system, look up deploy times, and align them manually. Grafana **annotations** place event markers on the same time axis as the panels. Events can include version releases, rollout starts, canary traffic increases, rollbacks, feature flag toggles, configuration changes, or impactful migrations.

For example: from 10:00 to 10:15, 5xx errors rise right after releasing checkout `v2.7.4` in production. With an annotation "10:05 — checkout v2.7.4 rollout 10%" right on the chart, readers have a clear hypothesis to test. **Temporal coincidence does not prove causation**: load may have increased simultaneously, a downstream may have failed, or telemetry may have changed.

After this lesson, learners will be able to:

1. Distinguish **release event**, **deployment annotation**, **alert**, **metric threshold**, and **trace/log evidence**.
2. Design request rate, error rate, and p95/p99 latency panels sharing the same time range and context.
3. Add manual annotations, recognize query-based annotations, and model automated annotations via API/pipeline.
4. Standardize UTC timestamps, service, environment, version, deploy ID, phase, and rollback/runbook links.
5. Distinguish deployment *started*, *progressing*, *completed*, *failed*, and *rolled back*; do not assign one deploy timestamp to an entire prolonged rollout.
6. Use PromQL properly for counters/histograms, aligning calculation windows and units in Grafana.
7. Verify change impact via canary/control, traffic mix, per-pod/version breakdowns, and cross-source data.
8. Write conclusions with appropriate confidence levels and build reproducible evidence tables.

**Central question:** "How do we place a verifiable release event onto the exact timestamp and scope of an error/latency shift without turning correlation into a causal conclusion?"

## 2. What are annotations, and what are they not?

### 2.1. Release annotations

An **annotation** in Grafana describes an event at a point in time or across a time span. It can render as a vertical line, marker, or shaded region on supported panels. Users can usually hover, open details, and inspect the annotation's text/tags; exact visual presentation depends on visualization type and Grafana version.

A release marker should record what actually happened in the pipeline, not merely say "deploy": service, environment, version, phase, deploy ID, CI/CD link, and the person/system confirming status.

| Component | Example | Meaning |
| --- | --- | --- |
| Timestamp | `2026-12-08 03:05:00 UTC` | At what time |
| Service | `checkout` | Which application changed |
| Environment | `production` | Affected environment |
| Version | `v2.7.4` | Artifact/version |
| Phase | `rollout-start` | Started, not yet completed |
| Deploy ID | `deploy-1842` | Cross-reference key to CI/CD |
| Traffic | `10% canary` | Impact scope at that marker |
| Status | `in-progress` | Status when event was created |
| Link | URL to release record | Verification and rollback path |

Use structured tags such as `deploy`, `service:checkout`, `env:production`, `version:v2.7.4`; text explains state and differences. Tag syntax is stored as strings, not Prometheus labels; do not assume Grafana automatically joins them with PromQL label selectors.

### 2.2. Distinguishing easily confused concepts

| Object | Input | Question answered |
| --- | --- | --- |
| Annotation | Release/rollback event with timestamp | Which change happened when? |
| Error rate Time series | Failed requests / total requests | How is the error ratio changing? |
| Latency p95/p99 Time series | Histogram observations | How is tail latency changing? |
| Alert rule | Query, condition, evaluation, and policy | When should an alert fire? |
| Panel threshold | Coloring/display rule | Which level gets colored in the panel? |
| Logs/Trace evidence | Specific requests, errors, spans | Which requests failed/slowed, and why? |

An annotation does not replace an alert rule. Alerts can emit annotation-like events depending on integrations/configs, but the purpose differs: a release is **an executed change**, whereas an alert is **a triggered monitoring condition**.

### 2.3. A deploy is usually a process

For rolling deployments or canaries, distinguish the milestones:

~~~text
03:05  checkout v2.7.4 — rollout started
03:08  checkout v2.7.4 — canary 10% traffic
03:12  checkout v2.7.4 — canary 50% traffic
03:20  checkout v2.7.4 — rollout completed (100%)
03:29  checkout v2.7.4 — rollback started
03:35  checkout v2.7.3 — rollback completed
~~~

Do not label "deployed" at 03:05 and assume all requests from 03:05 onward ran the new version. At 03:08, if only 10% of traffic routes to the canary, a failure affecting only the canary may be diluted in the service-wide error ratio.

### 2.4. Choosing point vs. region annotations

- **Point annotation:** use for distinct instantaneous events, e.g., "rollout started", "flag enabled", or "rollback completed".
- **Region annotation:** use for a meaningful duration, e.g., 03:05–03:20 as the active rollout window, if your Grafana version/annotation source supports start/end.
- **Multiple point events:** often better than one long region when you need to see 10% → 50% → 100% progression.

Clearly state whether the timestamp is when **the event occurred** or when **CI/CD logged it**. Event queues/log ingestion can introduce delays that shift markers along the axis if receive timestamps are used.

## 3. Designing release event data: minimal yet traceable

### 3.1. Suggested event schema

~~~json
{
  "event_id": "deploy-1842",
  "service": "checkout",
  "environment": "production",
  "cluster": "prod-apac",
  "version": "v2.7.4",
  "git_sha": "7ac91fe",
  "phase": "rollout-start",
  "traffic_percent": 10,
  "event_time": "2026-12-08T03:05:00Z",
  "result": "in-progress",
  "release_url": "https://ci.example.invalid/runs/deploy-1842"
}
~~~

This is **hypothetical data**; `example.invalid` is not a real endpoint. Never put secrets, tokens, customer data, or sensitive payloads in text/tags. Git SHA, artifact digest, and deployment ID must point to an official release record—avoid relying solely on reusable version labels.

### 3.2. States to standardize

| Phase | When to emit event | What must NOT be inferred |
| --- | --- | --- |
| `rollout-start` | Pipeline begins changing workload/routing | 100% of pods are running the new version |
| `canary-10` | Routing confirms 10% traffic to canary | Exact traffic split across every route/user |
| `canary-50` | Routing raises canary to 50% | Impact has stabilized |
| `rollout-complete` | Orchestrator confirms target state reached | No post-deploy risk remains |
| `rollout-failed` | Orchestrator reports failure | All pods have rolled back |
| `rollback-start` | Recovery to previous version begins | Errors will vanish immediately |
| `rollback-complete` | Recovery/routing returned to target state | Side effects, caches, and queue backlogs are gone |

The "completed" state must be verified by the pipeline against workload/rollout status, not merely from a deploy command returning exit code 0.

### 3.3. Timestamps and timezones

Prefer event timestamps in **UTC** (RFC 3339/ISO 8601), e.g., `2026-12-08T03:05:00Z`. Grafana viewers can set their timezone to `Asia/Ho_Chi_Minh`, where that marker corresponds to **10:05 on 08/12/2026**. It remains the exact same instant.

Distinguish:

- **Event time:** when the rollout transitioned phases.
- **Observed time:** when CI/CD or the Kubernetes observer saw the phase.
- **Ingestion time:** when Grafana or the backend received the annotation/log.
- **Panel evaluation time:** when PromQL is evaluated, typically at step points along the time axis.

If markers are placed at an ingestion time delayed by 4 minutes, investigators might wrongly infer errors rose **before** the deploy when the deploy had already begun. Record provenance and clock synchronization.

### 3.4. Identifier keys for consistent filtering

A service can deploy across multiple environments, clusters, and versions in a day. Matching keys should include at least:

- `service` / `application`, using the same identifier standard across CI/CD and telemetry.
- `environment` such as staging/production.
- `cluster`, namespace, or region when needed.
- `version` / build / commit SHA.
- `deployment_id` to separate two releases of the same version.
- `phase` to avoid confusing start with completed.

If the dashboard uses `service=checkout` and `environment=production` variables, the annotation source must apply matching filters. Production markers from `payment` should not appear as if they were `checkout` deploys.

## 4. Building error and latency panels before placing annotations

Annotations are only meaningful when metric lines measure accurately. Examples below assume Prometheus has an HTTP request counter `http_requests_total` with `service`, `environment`, `code` labels. Metric/label names are illustrative; verify schema in Explore first.

### 4.1. Request rate: load context

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

Set visualization **Time series**, unit **requests/sec**, title "Request rate — req/s". `$__rate_interval` is interpolated by Grafana; it helps pick a rate window based on scrape interval/query interval when configured properly.

Request rate is essential because rising error rates can accompany shifts in traffic mix or volume. A 10% error rate at 10 req/min means something very different from 10% at 100,000 req/min.

### 4.2. 5xx error rate by service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      code=~"5.."
    }[$__rate_interval]
  )
)
~~~

Unit **requests/sec**. This is **failed request rate**, not error ratio. If the real status label name is `status_code`, replace `code` with the real label. If the metric does not distinguish 5xx, fix instrumentation/schema before building the panel.

### 4.3. Error ratio: 5xx / all requests

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

The result is a **ratio from 0 to 1**. In Grafana, choose Unit **Percent (0.0–1.0)** so raw `0.03` displays as **3%**, without multiplying by 100. If there is no traffic, the denominator may be 0; if series are missing, the result may not exist. **No data does not default to 0% errors.** For alerts, define a separate No Data/Error policy.

When retries exist, select the request population carefully: one user interaction can generate multiple HTTP attempts. An HTTP attempts counter does not necessarily equal the number of affected users.

### 4.4. p95 latency from classic histogram

Assuming `http_request_duration_seconds_bucket` is a classic Prometheus histogram with `service`, `environment`, and `le` labels:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        service=~"${service:regex}",
        environment=~"${environment:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

For metrics ending in `_seconds`, raw results are in **seconds**: set Unit **seconds** so Grafana formats consistently (automatically displaying ms when sufficiently small). Only use Unit **milliseconds** if the query already converts raw results to milliseconds, e.g., multiplying by `1000`; never change the unit while omitting the conversion factor. p95 is a **quantile estimate** from histogram buckets, not average latency and not p95 derived from a single trace.

### 4.5. p99 and latency by version

If instrumentation has a `version` label or a validly joined workload/deployment label, you can split by version:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service, version) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="production"
      }[5m]
    )
  )
)
~~~

Splitting by version is especially useful in canaries. However, not every system has a `version` label; do not infer version from unstable pod names without an explicit mapping rule. If traffic per version is low, p99 can fluctuate strongly and depends on bucket resolution.

### 4.6. PromQL mistakes to avoid

- **Counters must take rate before aggregation:** `sum(rate(counter[5m]))`, never compute `rate` on summed raw counters as it can mask counter resets.
- **Histogram quantiles must preserve `le`** when aggregating classic histograms.
- **Error ratios need the same population** in numerator and denominator; never divide one route's sum by the service total.
- **Never average per-pod p95s** to infer service-wide p95; aggregate buckets first, then compute quantile.
- **Rate windows are sliding windows**; a marker at 10:05 can sit beside a change smoothed over multiple minutes, which does not mean the system flipped state at precisely 10:05.
- **Metric p95 and trace duration have different semantics**; trace sampling does not necessarily represent all traffic.

## 5. Arranging the dashboard to read release markers accurately

### 5.1. Suggested layout

~~~text
Dashboard: Checkout / production                 Time range: absolute UTC
+----------------------------+-----------------------------+
| Request rate (req/s)       | Error ratio (%), 5xx rate   |
| Deploy markers              | Deploy markers              |
+----------------------------+-----------------------------+
| p95 latency (seconds)      | p99 latency (seconds)       |
| Deploy markers              | Deploy markers              |
+----------------------------+-----------------------------+
| Errors by version/pod      | Latency by version/pod      |
| Canary vs stable            | Canary vs stable            |
+----------------------------+-----------------------------+
| Loki logs / Trace links / release runbook      |
+----------------------------------------------------------+
~~~

Use the **same time range/timezone** for related panels so markers align consistently. Prometheus Time series may use different query steps due to panel widths; inspect Query Inspector when comparing exact rise times.

### 5.2. Dashboard variables

- `$service`: service name.
- `$environment`: production/staging.
- `$cluster`: cluster, when an environment has multiple clusters.
- `$version`: filter rollout/canary if metrics carry a version label.
- `$region`: geography/zone when drilldown is needed.

In PromQL selectors, multi-value variables typically use regex syntax `${service:regex}` if multiple choices are allowed; do not apply this mechanically to other datasources. For annotation sources, verify variable interpolation and plugin filter semantics. Changing dashboard context variables does not automatically filter every annotation unless the source query references those variables.

### 5.3. Reading two lines in parallel

Suppose a `rollout-start` annotation sits at 10:05:

- Error ratio starts rising around 10:07.
- p95 rises from 10:09.
- Request rate stays flat.
- Canary only receives 10% traffic until 10:12.

This matches the hypothesis that the release affects the canary, but you must compare **canary** error ratio against **stable** and check the deployment phase. Do not rely on service-wide totals to conclude 100% of traffic is failing.

### 5.4. Panels that may not display annotations

Not every visualization supports markers like Time series, and annotation queries may be hidden/disabled at the dashboard or panel level depending on version. When markers do not appear on Stat, Table, or custom plugins, use Time series as the primary timeline and add a "Recent deployments" table from the event source so information is not hidden.

## 6. Creating manual annotations in Grafana

### 6.1. When to create manually?

Manual annotations fit lab exercises, one-off ad-hoc changes, or pipelines not yet integrated. In recurring operations, automating from a trusted event source reduces timestamp drift and missed markers.

A general workflow:

1. Open the application dashboard and select a **time range** covering the release timestamp.
2. Pick a Time series panel with a clear time axis, e.g., error ratio or p95.
3. Use **Add annotation** at the desired time position (menu/toolbar/context action depends on Grafana version and edit mode).
4. Enter structured text: `checkout v2.7.4 — canary 10%, deploy-1842`.
5. Attach tags `deploy`, `service:checkout`, `env:production`, `phase:canary-10`.
6. Verify the marker sits at the chosen timestamp; save the annotation and dashboard if prompted by the UI.
7. Switch the dashboard timezone and verify the marker still represents **the exact same instant in time**.
8. Confirm the marker appears on related Time series panels; if not, check annotation settings and panel/dashboard scope.

Button labels vary across Grafana versions; check the live UI rather than relying on a fixed button location. Users need sufficient permissions to create annotations in the org/dashboard; Viewer rights may not suffice.

### 6.2. Reading and editing annotations

When hovering/clicking a marker, check that contents suffice to identify **service, version, phase, and timestamp**. If an annotation was placed at the wrong time or wrong environment, edit or delete it per granted permissions; avoid adding a second marker just to correct the first without explaining the old one. In audited environments, edit/delete history must follow organizational event policies.

**If the marker is not visible:** check time range, timezone, whether the annotation query is enabled, whether the panel supports display, tag filters, and permissions. A hidden marker does not mean the event source failed to record the deploy.

### 6.3. Dashboard annotations vs. query-based annotations

There are two common implementation approaches:

- **Annotations stored in Grafana:** users or CI/CD create them via UI/API, storing annotation metadata inside Grafana.
- **Query-based annotations from a datasource:** the dashboard configures an annotation query reading deployment events stored in PostgreSQL, Loki, or a supported datasource/plugin. Markers are built from source data, which works well when CI/CD already logs events centrally.

Depending on Grafana version, built-in annotation queries may exist by default, such as dashboard annotations and alert-related annotations. Toggling, colors, tags, and multi-panel propagation depend on configuration. Do not treat an annotation query as a PromQL panel query; it is an event-source configuration for the dashboard.

## 7. Automating markers from CI/CD via the Grafana Annotations HTTP API

### 7.1. Verifiable event flow

~~~mermaid
flowchart LR
  A[Deploy pipeline] --> B[Deployment record: ID, version, phase]
  B --> C{Record event with UTC timestamp}
  C --> D[Grafana Annotations API]
  D --> E[Dashboard: deploy markers]
  A --> F[Kubernetes/Release controller]
  F --> G[Prometheus metrics]
  F --> H[Loki logs]
  F --> I[Tempo traces]
  E --> J[Incident triage]
  G --> J
  H --> J
  I --> J
~~~

**Pipeline directive:** every marker must tie to a confirmed state. For `rollout-start`, record when start is confirmed; for `rollout-complete`, record after the orchestrator reports success per organizational criteria. Avoid emitting a "success" marker right after a deploy command if workloads are still initializing.

### 7.2. Sample API payload

Grafana provides an HTTP API to create annotations, typically via `POST /api/annotations`. The example below illustrates a **dashboard-scoped annotation** with a known dashboard UID; the `time` field is a Unix timestamp in **milliseconds**, not seconds.

~~~json
{
  "dashboardUID": "checkout-production",
  "time": 1796699100000,
  "tags": [
    "deploy",
    "service:checkout",
    "env:production",
    "phase:rollout-start",
    "version:v2.7.4"
  ],
  "text": "checkout v2.7.4 rollout-start; deploy=deploy-1842; traffic=10%; https://ci.example.invalid/runs/deploy-1842"
}
~~~

In the example above, `time` is `1796699100000`, corresponding to `2026-12-08T03:05:00Z`. A region annotation (if supported by the API version/object) can add `timeEnd` to represent rollout completion. Do not confuse seconds and milliseconds; mixing units pushes the marker to 1970 or far into the future.

**Example request sent from a pipeline** after creating a valid `annotation.json` file and configuring a secure service account token:

~~~bash
curl --fail-with-body -X POST "$GRAFANA_URL/api/annotations" \
  -H "Authorization: Bearer $GRAFANA_SERVICE_ACCOUNT_TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary @annotation.json
~~~

Examples use illustrative environment variable names; real CI/CD requires a secret manager and must never print tokens to logs. Depending on `curl` version, `--fail-with-body` may be unavailable; use compatible HTTP status/error handling. The URL must point to an authorized Grafana endpoint—never use a production token against staging.

Ensure the service account has permission to create annotations per organizational RBAC. Check HTTP responses: 2xx means API-layer success, yet you must still verify the marker renders on the intended dashboard/time range. 401/403 can indicate token/permission issues; 404 can indicate URL/UID issues; 400 can indicate malformed payload/time.

### 7.3. Idempotency and retries

Pipelines can retry on timeouts. If an annotation creation request succeeded yet the response was lost, a retry can create a **duplicate marker**. Do not assume the API automatically deduplicates by deployment ID.

Solutions:

- Use a deployment event store with a unique `event_id` and record published status.
- If needed, query for an existing annotation via authorized read/filter APIs before creating; still guard against race conditions.
- Store the annotation ID returned by the API so it can be updated/deleted under controlled permissions.
- For high-audit events, prefer a canonical event store with query-based annotations rather than creating unkeyed duplicates.
- Log failed publishes to CI/CD logs/metrics and retry per policy, without failing the deployment just because observability is temporarily unavailable unless required by policy.

### 7.4. Which dashboard should receive the marker?

With many application dashboards, do not hardcode hundreds of dashboard UIDs across every pipeline without centralized management. Options include:

- Using a canonical product dashboard per service/environment.
- Storing release markers in a deployment-events datasource that dashboards query dynamically via variables.
- Using Grafana annotations scoped to dashboard/organization per version capabilities, paired with clear tags/service scope.
- Maintaining a central release record to support tools outside Grafana.

Check annotation scope: a marker bound to one specific dashboard will not automatically appear on another dashboard. If multiple dashboards need the same events, design a shared event source or annotation query rather than expecting a dashboard UID to propagate automatically.

## 8. Query-based annotations from a release event store

### 8.1. When is this appropriate?

If deployment pipelines already store history in an events table or structured log stream, dashboards can use datasource annotation queries to display that data. Advantages: a single source of truth, filtering by tenant/service/version, and easy reconciliation against audit trails.

**Note:** field/time/tag syntax and annotation query capabilities vary by plugin/version. Examples below are design patterns to verify on your actual datasource, not a guarantee every plugin supports identical schemas.

### 8.2. SQL example reading a deployment events table

Assume a PostgreSQL table `deployment_events` with columns `event_time` (`timestamptz`), `service`, `environment`, `version`, `phase`, `deployment_id`. Read-only query:

~~~sql
SELECT
  event_time AS "time",
  CONCAT(service, ' ', version, ' — ', phase,
         ' (', deployment_id, ')') AS "text",
  CONCAT('deploy,service:', service,
         ',env:', environment) AS "tags"
FROM deployment_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND environment = 'production'
ORDER BY event_time ASC;
~~~

Depending on the PostgreSQL annotation query editor, field mapping may require `time`, `text`, `tags` or equivalent configuration. Verify output in Grafana and confirm tags parse properly. The time column must be a valid timestamp—never truncate local time strings into UTC.

The example hardcodes service/environment to avoid injecting dashboard variable strings directly into SQL. When using variables, rely on datasource/plugin-supported escaping/filtering mechanisms; never concatenate untrusted text into raw SQL. The datasource account should have minimal `SELECT` privileges.

### 8.3. Deploy events as Loki logs example

If CI/CD sends JSON logs for release events with reliable labels `job="deployment-events"` and `environment="production"`:

~~~logql
{job="deployment-events", environment="production"}
| json
| service="checkout"
| phase="rollout-start"
~~~

This query is for **inspecting release event logs in Explore**. To use it as a Grafana annotation query, verify Loki datasource/version support for annotation queries and how timestamp/text/tags fields map. If the log timestamp reflects ingest time rather than deployment event time, markers can drift; adjust the event source or pipeline timestamps in a controlled manner.

### 8.4. Filtering markers and avoiding noise

The checkout production dashboard should not load every deploy across the entire cluster. Apply filters:

- `service=checkout`.
- `environment=production`.
- Region/cluster when multiple independent groups exist.
- Directly relevant phases: `rollout-start`, `traffic-shift`, `complete`, `rollback`.
- Cap events within an appropriate time range; too many markers make charts unreadable.

If an annotation query uses tags/filters, check whether they filter annotation tags or datasource labels. The two filtering systems can behave differently.

## 9. Placing markers at the right time: timing, rate windows, and prolonged rollouts

### 9.1. Three timelines to distinguish

~~~text
Actual time         10:00      10:05       10:10      10:15      10:20
Deployment          baseline   started     canary 50% complete    stable
Telemetry events               5xx begin   5xx peak             recover
Grafana rate[5m]             rises gradually / smoothed in sliding window
~~~

If the error ratio panel uses `rate(...[5m])`, the value at 10:10 reflects the estimated average rate over the window ending at 10:10. Changing signals may appear gradually rather than as an instant step at the 10:05 marker. Additionally, query step, scrape interval, missing samples, and histogram bucket sizes all shape the line.

### 9.2. Event time is not receive time

Suppose rollout starts at 10:05, yet the pipeline delivers the event to Grafana at 10:09 after retries. The marker must sit at **10:05** if reliable event time is known; meanwhile, receive time can be stored in the event store to investigate event latency. Never shift deploy time to match when the dashboard happened to be opened.

### 9.3. UTC, timezones, and daylight saving

Store event times in UTC. Grafana can display in browser timezone or a dashboard-selected timezone. For `Asia/Ho_Chi_Minh`, local time is UTC+07 year-round; regions with DST must be careful when comparing local times around transition months. Incident reports should record **absolute UTC timestamps** so people across regions query the exact same data.

### 9.4. Accounting for observation lag

A deployment can raise latency several minutes later due to:

- Cache warm-up or cache invalidation.
- Connection pool/DB migrations.
- Pod readiness, rolling restarts, scaling replicas.
- Growing queue backlogs.
- Feature flags taking effect only after config propagation.
- Gradual traffic shift to canary.
- Async jobs triggered post-deploy.

Thus release markers split the time range into **pre-/during/post-rollout** windows, while accounting for system response lag. Metrics do not have to jump at the exact same timestamp for a release to be relevant.

### 9.5. When to use multiple markers?

If a rollout progresses through 5%, 25%, 50%, 100%, record events per phase or at least start/end. Especially with canaries, a single "deployed" marker hides the dose–response relationship between traffic percentage and the new version's error rate.

## 10. Canary, control, and avoiding false causal conclusions

### 10.1. Comparing canary vs. stable under equal conditions

Suppose checkout production receives 1,000 requests/minute. At the 10% canary phase:

| Version | Requests/min | 5xx/min | Error ratio |
| --- | ---: | ---: | ---: |
| stable `v2.7.3` | 900 | 9 | 1% |
| canary `v2.7.4` | 100 | 12 | 12% |
| **Whole service** | **1,000** | **21** | **2.1%** |

The service-wide error ratio only rose from 1% to 2.1%, yet the canary is failing at **12%**, many times worse than stable. Looking only at the aggregate chart can understate the severity.

**Prerequisite:** metrics must have a `version` label or accurate request-to-deployment mapping; never fabricate canary groups from markers alone. Verify whether routing genuinely sends 10% of requests uniformly across routes/tenants.

### 10.2. PromQL comparing error ratio by version

Assuming a `version` label is present on the request counter:

~~~promql
sum by (version) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      code=~"5.."
    }[5m]
  )
)
/
sum by (version) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

This is error ratio by version. Do not use `group by (version)` if instrumentation lacks a `version` label or cannot classify version at request time. If version labels change on every pod restart, revisit labeling for stability.

### 10.3. Confounders

Changes that can coincide with a deploy:

- Traffic increases, peak hours, or campaign load.
- Shifts in route/tenant/region proportions.
- Issues in a dependency like database, payment gateway, or cache.
- Infrastructure changes in CPU/memory limits, autoscaling, or network.
- Feature flags enabled for a user cohort that does not align with canary.
- Instrumentation changes to metric names, sampling, or histogram buckets.
- Increased retries causing HTTP attempts to diverge from user operations.
- Query/filter variables no longer preserving scope.

If pre- and post-deploy cover different populations, comparing raw p95/error ratios can mislead. Stratify by version, route, region, and traffic class, and compare against a proper control group.

### 10.4. Structuring conclusions by evidence strength

| Level | Evidence | Valid conclusion |
| --- | --- | --- |
| Observation | Deploy marker sits near 5xx rise | Temporal correlation exists |
| Comparison | Canary fails more than stable on same route/traffic mix | Stronger correlation with the new version |
| Cross-check | Logs/trace IDs point to errors in new canary code | Well-founded hypothesis against new version |
| Experiment | Reducing canary/rolling back lowers errors under similar conditions | Evidence supporting causal impact |
| Formal conclusion | Combined verification, confounders ruled out, postmortem | Root cause identified with stated limits |

Even when rollback reduces errors, still check whether a dependency fix, autoscaling, or another traffic shift happened concurrently. A sound experiment measures impact using the same SLI with a baseline/control.

## 11. Investigating incidents along metrics → logs → traces

### 11.1. From marker to Prometheus

1. Select the `rollout-start` marker on Time series.
2. Capture/record UTC timestamp, service, environment, version, deploy ID, and phase.
3. Compare error ratio/p95/p99 before, during, and after rollout over defined windows.
4. Inspect request rate, histogram sample count, replica count, and `up`/scrape health.
5. If `version` labels exist, compare canary with stable.
6. Check Query Inspector to see actual PromQL after interpolation, range selectors, and steps.

### 11.2. From 5xx to Loki logs

LogQL example for checkout error logs (illustrative schema):

~~~logql
{service_name="checkout", environment="production"}
| json
| level="error"
~~~

Inspect error type, route, deployment version, and trace ID if present. One log event does not equal one request, and logs may be sampled/filtered. Never replace Prometheus error counters with error log line counts as if they were request rates.

### 11.3. From Loki to Tempo traces

When logs contain `trace_id`, use derived fields/data links (if configured) or copy the ID for direct Tempo lookup. Inspect span status, downstream calls, duration, and parent-child hierarchy. Traces may be missing due to sampling, ingestion, retention, or wrong tenant; never conclude a request did not occur.

TraceQL example searching checkout spans:

~~~traceql
{ resource.service.name = "checkout" }
~~~

This TraceQL query is only a starting point; resource/attribute names must match real telemetry. Given a specific trace ID, direct trace lookup inspects the known request more reliably than broad searches.

### 11.4. Closed-loop investigation flow

~~~mermaid
flowchart TD
  A[Release annotation: service/version/phase/time] --> B[Prometheus: throughput, 5xx ratio, p95/p99]
  B --> C{Change vs baseline/control?}
  C -- No --> D[Check time window, volume, sampling, and labels]
  C -- Yes --> E[Stratify canary/stable, route, region]
  E --> F[Loki: logs with version, request ID, trace ID]
  F --> G[Tempo: trace ID and spans]
  G --> H[Cross-check deploy events, config, and dependencies]
  D --> H
  H --> I[Evidence-backed conclusion with confidence level]
~~~

### 11.5. When ID links are missing

If logs lack trace IDs, exemplars do not exist, or Tempo didn't retain the trace, you can still analyze by **service + environment + version + time range** and state the limitation. That is scope-level correlation, not proof the records belong to the same request. Propose adding context propagation, structured logging, and trace-to-logs links as post-incident observability improvements.

## 12. Choosing pre- and post-release comparison windows

### 12.1. Baseline, rollout, and stabilization windows

Instead of dropping one vertical line and averaging "left vs. right", define three window types:

- **Baseline:** pre-release interval with comparable traffic and workload, e.g., 30 minutes immediately before rollout.
- **Rollout window:** interval while the application transitions between versions, potentially mixing old and new pods/traffic.
- **Stabilization window:** interval after `rollout-complete`, long enough for caches, queues, autoscaling, or config propagation to settle.

For rollbacks, add **rollback window** and **post-rollback**. Pick window lengths based on service type and SLO rather than assuming 5 minutes suffices for all systems. If hourly batch jobs or daily/weekly traffic cycles exist, comparing adjacent windows can mislead due to seasonality.

### 12.2. Comparing error ratios without denominator distortion

Suppose 5 minutes of baseline had 10 errors in 1,000 requests (1%), and 5 minutes post-rollout had 20 errors in 100 requests (20%). Present **absolute errors**, **total requests**, and **ratio** together. A 20% ratio is notable, yet 100 requests is a small sample, especially when breaking down by route.

When combining intervals, calculate:

\[
\text{error ratio} = \frac{\sum \text{5xx requests}}{\sum \text{all requests}}
\]

Do not take an unweighted average of two percentages from groups with different traffic volumes.

### 12.3. Pre/post p95/p99 requires enough observations

Quantiles are non-linear functions. Do not compute p95 by averaging p95 values across pods or windows. With classic histograms, aggregate **bucket counts/rates over the right population before calling `histogram_quantile()`**. If request volume is low or buckets are coarse, p95/p99 fluctuates heavily.

A deploy marker right next to a p99 spike does not automatically prove a code regression. Check traffic, route mix, histogram scrape gaps, source labels, and instrumentation/bucket changes.

### 12.4. Controlled comparison using PromQL `offset`

When viewing the same query shifted backward in time, PromQL offers the `offset` modifier, e.g.:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      code=~"5.."
    }[5m] offset 1h
  )
)
~~~

The query above represents data evaluated 1 hour earlier relative to current timestamps; **do not assume it is the deploy baseline**. Use `offset` only when windows are meaningfully comparable and step/range are verified. For rollback/canary analysis, absolute time ranges and version-scoped queries are generally better than an arbitrary offset.

### 12.5. Counting errors over windows vs. checking SLOs

A 5-minute error ratio is a rapid diagnostic signal. If the system defines SLOs via burn rates or multi-window multi-burn-rate alerts, measure against the dedicated SLI/SLO definition rather than replacing it with one threshold panel. Annotations mark **release events**, whereas evaluating SLO compliance is a separate measurement process.

## 13. Hands-on lab A — plotting errors and latency around a hypothetical rollout

### 13.1. Input data

Hypothetical scenario: production `checkout` service, stable version `v2.7.3` and candidate `v2.7.4`. Each row below represents **a 5-minute bucket ending at the UTC time listed**, not a raw counter sample. p95 values are provided for chart-reading practice; they are not derived from error totals.

| Bucket end UTC | Requests/5m | 5xx/5m | Error ratio | p95 (s) |
| --- | ---: | ---: | ---: | ---: |
| 03:00 | 500 | 5 | 1.00% | 0.22 |
| 03:05 | 520 | 5 | 0.96% | 0.23 |
| 03:10 | 550 | 16 | 2.91% | 0.42 |
| 03:15 | 600 | 30 | 5.00% | 0.75 |
| 03:20 | 620 | 49 | 7.90% | 0.95 |
| 03:25 | 590 | 35 | 5.93% | 0.79 |
| 03:30 | 560 | 7 | 1.25% | 0.27 |
| 03:35 | 540 | 5 | 0.93% | 0.23 |

Events:

| Event time UTC | Event ID | Phase | Version |
| --- | --- | --- | --- |
| 03:05 | `deploy-1842` | `rollout-start` | `v2.7.4` |
| 03:10 | `deploy-1842` | `canary-10` | `v2.7.4` |
| 03:15 | `deploy-1842` | `canary-50` | `v2.7.4` |
| 03:20 | `deploy-1842` | `rollout-complete` | `v2.7.4` |
| 03:25 | `deploy-1843` | `rollback-start` | `v2.7.3` |
| 03:30 | `deploy-1843` | `rollback-complete` | `v2.7.3` |

Select absolute time range `2026-12-08 02:55:00Z` to `2026-12-08 03:40:00Z`. If the dashboard uses Vietnam timezone, that corresponds to **09:55–10:40 on 08/12/2026**.

### 13.2. Testing path without real metrics

If a **PostgreSQL datasource** with `SELECT` access is available, the query below uses static `VALUES` rows without reading or writing production tables. Use Table/Time series if the plugin recognizes the `timestamptz` `time` field:

~~~sql
SELECT
  t AS "time",
  requests::double precision,
  errors::double precision,
  errors::double precision / NULLIF(requests, 0) AS error_ratio,
  p95_latency_seconds
FROM (
  VALUES
    (TIMESTAMPTZ '2026-12-08 03:00:00+00', 500,  5, 0.22),
    (TIMESTAMPTZ '2026-12-08 03:05:00+00', 520,  5, 0.23),
    (TIMESTAMPTZ '2026-12-08 03:10:00+00', 550, 16, 0.42),
    (TIMESTAMPTZ '2026-12-08 03:15:00+00', 600, 30, 0.75),
    (TIMESTAMPTZ '2026-12-08 03:20:00+00', 620, 49, 0.95),
    (TIMESTAMPTZ '2026-12-08 03:25:00+00', 590, 35, 0.79),
    (TIMESTAMPTZ '2026-12-08 03:30:00+00', 560,  7, 0.27),
    (TIMESTAMPTZ '2026-12-08 03:35:00+00', 540,  5, 0.23)
) AS m(t, requests, errors, p95_latency_seconds)
WHERE $__timeFilter(t)
ORDER BY t;
~~~

The query returns both `error_ratio` (raw 0–1) and `p95_latency_seconds`. In Grafana, pick fields to plot via visualization/transform/field overrides; avoid plotting ratio and seconds on the same axis without compatible units. Never use these rows to pretend real Prometheus histograms were collected from a live system.

### 13.3. Simulated annotation query

If the PostgreSQL annotation query editor in your version supports mapping `time`/`text`/`tags`, test:

~~~sql
SELECT
  t AS "time",
  event AS "text",
  tags AS "tags"
FROM (
  VALUES
    (TIMESTAMPTZ '2026-12-08 03:05:00+00',
      'deploy-1842 checkout v2.7.4 rollout-start',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:10:00+00',
      'deploy-1842 checkout v2.7.4 canary-10',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:15:00+00',
      'deploy-1842 checkout v2.7.4 canary-50',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:20:00+00',
      'deploy-1842 checkout v2.7.4 rollout-complete',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:25:00+00',
      'deploy-1843 checkout v2.7.3 rollback-start',
      'rollback,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:30:00+00',
      'deploy-1843 checkout v2.7.3 rollback-complete',
      'rollback,service:checkout,env:production')
) AS e(t, event, tags)
WHERE $__timeFilter(t)
ORDER BY t;
~~~

If the datasource/plugin does not support this SQL annotation format, create **six manual annotations** at the table's timestamps, or analyze the data table on paper. **No tables need to be created or databases modified.** The lesson objective is reading the marker–metric relationship accurately.

### 13.4. Practice tasks

1. Build a Time series for `error_ratio` with Unit Percent (0.0–1.0) and Y bounds showing 0–10%.
2. Build a separate Time series for `p95_latency_seconds`, Unit seconds.
3. Add or load the annotation markers and verify timestamps in UTC.
4. Switch dashboard timezone to `Asia/Ho_Chi_Minh`; verify the 03:05 UTC marker displays as 10:05 local.
5. Identify where error ratio and p95 start rising most clearly by **5-minute ending bucket**.
6. Explain why the 03:20 `rollout-complete` marker does not mean all errors in bucket 03:20 came from the new version.
7. Calculate error ratio in buckets 03:20 and 03:30 from counts.
8. Write a conclusion containing "observation", "hypothesis", and "missing evidence".

### 13.5. Suggested answers

- `03:20`: 49/620 ≈ **7.90%** errors; p95 is **0.95s**.
- `03:30`: 7/560 = **1.25%** errors; p95 is **0.27s**.
- Error ratio rises clearly across buckets ending 03:10–03:20 as the rollout increases traffic share to the new version.
- After `rollback-start` at 03:25 and `rollback-complete` at 03:30, both metrics drop.
- This is an **ordered correlation**, insufficient to prove `v2.7.4` is the sole cause without canary/stable breakdowns, logs/traces, and dependency/traffic-mix checks.
- The bucket ending 03:10 contains data from roughly 03:05–03:10; you cannot conclude every error happened at exactly 03:10 or solely after `canary-10`.
- Switching timezone from UTC to UTC+07 changes display labels only, not event times.

**Acceptance criteria:** markers sit at the exact points, units are not off by 100x, ratios are computed from counts, bucket/rate windows are interpreted properly, and conclusions do not exceed the evidence.

## 14. Hands-on lab B — designing CI/CD integration and canary verification

### 14.1. Scenario

A pipeline deploys the `payment` application to `production` across three phases `5% → 25% → 100%`. The dashboard has service-wide error ratio/p95, yet lacks a `version` label. Your task is to design marker placement and evidence gathering before enabling automated rollback.

### 14.2. Design requirements

1. Define a minimal event schema including deployment ID, service, environment, version, phase, traffic, UTC event time, and release record URL.
2. Choose the source of truth: direct Grafana Annotation API or a deployment-events store with query-based annotations. Explain how to prevent duplicates on CI retries.
3. Define exact emission conditions for `rollout-start`, `canary-25`, `rollout-complete`, and `rollback-start`.
4. Write names/tags for at least four events; all must filter cleanly to `payment` `production`.
5. Propose metric labels or mappings to add for canary vs. stable comparison.
6. Define at least one ratio comparison, one latency comparison, and one request volume check.
7. Explain how to cross-check Loki/Tempo when logs lack complete trace IDs.
8. Handle late events and clock skew across CI/CD, clusters, and Grafana.
9. Separate answering "did the marker appear" from "did the release cause a regression".

### 14.3. Approach and criteria

- Emit events when the orchestrator/routing **confirms** the phase, not when the pipeline schedules the job.
- Attach a unique `deployment_id`; persist published IDs or use an idempotent event store.
- Use UTC timestamps and render timezones per user/dashboard.
- You cannot compare canary/stable by version when metrics lack reliable version/traffic mappings. Propose adding `service_version`, deployment labels, or service mesh routing weight reports.
- Compare error ratio numerator/denominator with matching scope and p95 from properly bucketed histograms; enforce a minimum traffic volume check.
- For rollbacks, record separate start/complete markers and evaluate post-rollback stabilization windows.
- Never use missing sampled logs/traces to prove zero errors.
- Before enabling automated threshold rollbacks, require SLO/alert rules, confidence criteria, windows, No Data policy, guardrails, and designated owners.

**Acceptance criteria:** the design ensures reliable markers, rollbacks do not rely on time-range mistakes, and canary/stable differences are proven before acting.

## 15. Common mistakes when attaching release markers

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| Annotation not visible | Query disabled, time range excludes event, panel unsupported | Check dashboard annotation settings, range, datasource |
| Marker sits in year 1970 | Using Unix seconds instead of milliseconds in API | Check timestamp unit and conversion |
| Marker shifted by 7 hours | Recording local time as UTC or different display timezone | Use ISO 8601 UTC and verify local offset |
| Marker shows on wrong dashboard | Wrong UID/tenant/tags/scope | Check dashboard UID, environment, event source |
| Production annotation appears on staging | Query does not filter environment | Apply service/environment/cluster filters |
| Same deploy creates identical duplicate markers | Pipeline retries lack deduplication | Use `event_id`/publish record; verify idempotency |
| Only `rollout-start` visible, missing `completed` | Pipeline failed to emit final state or API failed | Check CI/CD events, API status, release controller |
| Deploy marker appears after metric spike | Event ingestion delay or unstandardized timestamp | Compare event time, receive time, and clocks |
| Errors rise while p95 stays flat | Fail-fast errors, low requests, or histogram excludes failed requests | Inspect histogram observations and route mix |
| p95 rises while 5xx stays flat | Slow downstream, queueing, retries, or timeouts before 5xx | Cross-check traces, logs, and request rate |
| 5xx ratio missing when service has no traffic | Zero denominator or missing metric series | Intentionally show No data; do not replace with 0% |
| Canary 12% errors yet service total only 2% | Canary holds small traffic share | Split metrics by version and traffic population |
| Markers too dense to read | Query loads every cluster deploy | Filter by service/environment/phase, group events |
| Rollback works yet error ratio drops slowly | Sliding rate window and request/drain backlog | Check range selector, step, stabilization time |
| API returns 401/403 | Service account lacks permission or bad token | Check Grafana RBAC and secret management |
| API creates marker yet marker won't show | Mismatched scope, annotation query, and visibility | Look up annotation record then check dashboard settings |
| Error in one region hidden in total | Aggregation masks affected region | Split region/cluster before concluding |
| Trace not found after release | Sampling, ingest, retention, or wrong tenant | Check Tempo datasource/tenant, log `trace_id`, sampling |

## 16. Security, permissions, and governance of deployment events

### 16.1. Separate dashboard read rights from annotation write rights

Do not share one admin account across all pipelines. Create Grafana service accounts with least-privilege scopes to publish annotations per your version's RBAC capabilities. Tokens must live in CI/CD secret stores, rotate periodically, and never print to console or annotation text. If groups are only viewers of a dashboard, do not grant broad event create/edit permissions.

### 16.2. Annotations are operational data with a lifecycle

A release event may contain service names, versions, Git SHAs, artifact paths, and owners. This is potentially sensitive operational metadata. Enforce policies:

- Never put secrets, access tokens, request payloads, or personal data into text/tags.
- Only link to CI/CD URLs viewers are authorized to access; never embed secrets in query strings.
- Define retention, backups, and edit/delete rights for annotations per audit requirements.
- Use consistent `service`/`environment` tags to avoid leaking cross-tenant events.
- Set clear rules for failed/partial/rolled-back releases.
- Verify datasource permissions and proxy/auth in both Grafana and backends.

### 16.3. Monitoring the annotation delivery pipeline

A pipeline may deploy successfully while the annotation API is temporarily down. Maintain dedicated telemetry for event sends, successes/failures, retries, and event-time-to-visible-time latency. Missing markers can hide release–incident links, yet operators must never assume "no marker" means "no deploy".

### 16.4. Provisioning and source of truth

When dashboards are provisioned as JSON or via API, annotation query settings/UIDs can be part of code-managed config. Export/update configs from the exact Grafana version, keep them in source control, and verify after deploying dashboards. Never hand-edit JSON blindly expecting UI changes to survive provisioning. Release events are **dynamic data**, distinct from static **dashboard configuration**.

## 17. Decision flowchart when suspecting a release caused failures

~~~mermaid
flowchart TD
  A[Error ratio or p95 rises] --> B[Check time range, labels, sample count]
  B --> C{Release marker in relevant timeframe?}
  C -- No --> D[Check CI/CD event store and annotation query]
  C -- Yes --> E[Read event_time, phase, version, traffic share]
  D --> F[Check confounders: load, dependency, telemetry]
  E --> G{Canary and stable data available?}
  G -- Yes --> H[Compare versions under same traffic class]
  G -- No --> I[Gather version/routing labels; do not infer from totals]
  H --> J[Loki logs and Tempo traces by ID]
  I --> J
  J --> K[Cross-check control, rollback, and stabilization]
  F --> K
  K --> L[Write conclusion separating observation from cause]
~~~

Before deciding to roll back, verify the deployment marker didn't confuse environment/version, the change is significant relative to baseline, and strong indicators exist across SLIs, logs/traces, or controls. Rollback is a separate operational decision, never automatically triggered by an annotation line itself.

## 18. Completion checklist for application dashboards with release markers

- [ ] Dashboard shows request rate, 5xx rate/ratio, and p95/p99 for the same service/environment.
- [ ] PromQL takes per-series `rate` before aggregating; histogram quantiles preserve `le`.
- [ ] Metric units, 0–1 ratios, and Percent formatters have no scaling errors.
- [ ] Related panels use consistent time ranges/timezones.
- [ ] Annotations contain service, environment, version, deploy ID, phase, and event time.
- [ ] UTC timestamps reflect reliable event times, not receive times or seconds/milliseconds mix-ups.
- [ ] `rollout-start`, canary phases, `completed`, and `rollback` are distinguished.
- [ ] Annotation scope/filters match dashboard variables; production never mixes with staging.
- [ ] Markers render accurately on at least one live Time series panel.
- [ ] Pipeline retries do not create unintended duplicate events.
- [ ] Event sources are checked when markers are missing; absence of markers does not mean no deploy.
- [ ] Version/canary/stable metrics exist, or limitations are explicitly noted when absent.
- [ ] Error ratio denominators share the same population, have sufficient traffic, and handle No Data explicitly.
- [ ] p95/p99 histograms have enough observations; per-pod quantiles are never averaged.
- [ ] Baseline, rollout, stabilization, and rollback windows are defined.
- [ ] Traffic mix, dependency incidents, config flags, and metric schema changes are checked.
- [ ] Loki logs/Tempo traces are linked via request/trace IDs when available.
- [ ] Grafana annotations and datasource permissions follow least privilege.
- [ ] Annotation text/tags/links contain no credentials or PII.
- [ ] Provisioned dashboards are saved/reproduced and verified after edits.
- [ ] Reports document observations, hypotheses, evidence, and unverified gaps.

**Conclusion:** Release markers are valuable when they sit on the **same time axis** as error and latency metrics, carry accurate deployment identifiers, and reflect rollout phases faithfully. Use annotations to open an investigation path from deployment records to Prometheus, Loki, and Tempo; use canaries/controls and well-chosen measurement windows to test impact. **Markers tell you "when a change happened", not on their own "whether the change caused the incident".**

## 19. References

- Grafana — Annotations: https://grafana.com/docs/grafana/latest/dashboards/annotations/
- Grafana — Annotations HTTP API: https://grafana.com/docs/grafana/latest/developers/http_api/annotations/
- Grafana — Dashboard variables: https://grafana.com/docs/grafana/latest/dashboards/variables/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Prometheus query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/
- Grafana — PostgreSQL data source: https://grafana.com/docs/grafana/latest/datasources/postgres/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Alerting: https://grafana.com/docs/grafana/latest/alerting/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/

Documentation on the `latest` branch may describe newer features or UI names than your running instance. Before using in production, verify the API, annotation query schemas, service account permissions, metric labels, and provisioning behavior against your actual Grafana/plugin versions. Examples in this lesson are **hypothetical scenarios and illustrative queries**; operational outcomes must be verified against deployed live data sources.
