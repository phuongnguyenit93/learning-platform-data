# Organizing the Viewing Flow from Service Health to Probable Cause

A Grafana dashboard that is useful during an incident does more than indicate the system has a problem. It must also guide on-call operators from **observable symptoms**, through **impact scope**, to **evidence-backed hypotheses worth testing**. This viewing flow typically starts with overview metrics, continues through detailed charts, logs, and traces, and finishes by cross-checking system changes or related dependencies.

This lesson belongs to the **Dashboard Design Thinking** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Within the module scope, Grafana is where we query and visualize data from Prometheus, Loki, Tempo, or compatible sources; learners use dashboards, Explore, panels, variables, transformations, cross-signal links, permissions, and provisioning to support system incident analysis.

After this lesson, you can:

- Design a dashboard reading path starting from service health and leading to the next investigative action.
- Choose signals, grouping dimensions, time windows, and panel types tailored to specific operational questions.
- Preserve service, environment, and time context when moving between dashboards, Explore, logs, and traces.
- Propose and verify **probable** causes using multiple pieces of evidence; avoid concluding causation from a single chart.
- Self-test dashboard usability using a realistic incident scenario.

## 1. Start with the Decisions the Viewer Needs to Make

Suppose the system has a `checkout` service handling payments. An alert reports that the HTTP 5xx rate is rising. On-call responders need to answer in turn:

1. **Is the service truly degraded?** How high did errors rise, how long has it lasted, and is it accompanied by higher latency or lower traffic?
2. **Who and what are affected?** Only production, one region, one endpoint, or most requests?
3. **Where did the anomaly start?** Does it coincide with a deployment, config change, traffic surge, or dependency degradation?
4. **What does detailed data say?** Do error logs share a message, which span is slow in traces, and which resource is saturated?
5. **Which hypothesis should be tested first?** If a dependency looks too slow, what evidence will support or refute that suspicion?

If a dashboard forces readers to hunt across unlinked screens, they lose time reconstructing context. If the first page packs every possible chart, critical signals get buried. Therefore, organize dashboards around **questions and decision steps**, rather than listing all available metrics.

### From Symptom to Hypothesis

| Step | Question to answer | Priority signals | Next action |
| --- | --- | --- | --- |
| 1. Check health | Is user-facing service quality degrading? | Availability/error rate, latency, traffic; SLO if available | Pick the time range and service to investigate |
| 2. Isolate scope | Where is degradation concentrated? | Breakdown by route, region, instance, version, or dependency | Open detailed dashboard scoped appropriately |
| 3. Find clues | What do affected requests have in common? | Logs with context fields, slow/errored traces, deploy events | Open Explore or corresponding traces |
| 4. Verify | Which observations support or refute the hypothesis? | Time correlation, downstream behavior, saturation, control group | Verify further before stating root cause |
| 5. Confirm recovery | Is impact gone and not shifted elsewhere? | Same before/after SLIs, by affected cohort, alerts | Record outcome and improve dashboard |

Key point: a **probable cause** is a hypothesis supported by evidence. For instance, errors rising right after a deployment is a signal to check, not yet proof that the deployment caused the errors.

## 2. Design the Navigation Diagram Before Creating Panels

A sound structure has three main tiers: **service overview → isolation → detailed investigation**. After investigation, viewers return to the same health signals to confirm recovery.

```mermaid
flowchart TD
    A["Service overview: health, SLO, traffic, errors, latency"] --> B{"Is health abnormal?"}
    B -->|No| C["Monitor or compare with baseline"]
    B -->|Yes| D["Service drilldown: route, region, version, dependency"]
    D --> E{"Which cohort is affected?"}
    E --> F["Detailed metrics and deploy events"]
    E --> G["Explore Loki: logs by time and labels"]
    E --> H["Explore Tempo: traces and spans"]
    F --> I["Cross-check evidence, form hypotheses"]
    G --> I
    H --> I
    I --> J["Test hypotheses and execute remediation"]
    J --> K["Return to SLIs to confirm recovery"]
```

This diagram is a **reading path**, not a mandate that every box be a separate dashboard. For small systems, one dashboard with ordered rows and data links to Explore may suffice. For multi-service platforms, overview and detail dashboards should be separated to avoid overloading queries.

### Tier A: Service Health Page

The landing page serves on-call operators wanting to quickly answer *whether anything is abnormal*. The top of the page should show:

- Selected service name, environment, region, and time range.
- SLO/SLI status relevant to user experience, if SLOs are defined.
- **Traffic**: requests per second or work processed.
- **Errors**: error ratio and error request count, not raw count alone.
- **Latency**: p50/p95/p99 if appropriate and sufficient data exists for estimation.
- Event markers such as deploys, config changes, or alert onset times, if event sources are available.

Stat panels can show current values, Time series for trends, and a compact table ranking affected routes/regions. Arrange visually top to bottom: **current status → trend over time → problematic groups → drill-down links**.

### Tier B: Isolation Page

This page explains *where the problem resides*. Pick a few meaningful breakdown dimensions:

| Dimension | Helps detect | Watch out for |
| --- | --- | --- |
| `route` / operation | One affected API or business flow | Use normalized routes like `/orders/:id`; avoid URLs with unique IDs |
| `region` / zone | Regionally scoped incidents | Ensure consistent label naming across sources |
| `version` / deployment | Incidents occurring only on a new release | Concurrent version timing alone does not prove causality |
| `instance` / pod | A subset of replicas behaving abnormally | Keep cardinality and chart count readable |
| Dependency / upstream | Degradation tied to calls to another service | Requires traces or inter-service metrics |

Include a table with columns *group, traffic, error rate, p95, change vs. baseline* so viewers can pick the group to drill into. Do not sort solely by error percentage: a group with 1 error out of 1 request shows 100% yet may matter far less than a group with thousands of failed requests.

### Tier C: Detailed Investigation Screen

This tier serves the question *why it might be happening*. Viewers need to reach the exact logs, traces, or metrics for the abnormal cohort. Use **Explore** for flexible ad hoc querying while keeping dashboards clean and reusable. At this tier, charts for resource saturation, queue length, retries, timeouts, downstream latency, or application errors are included depending on service architecture.

## 3. Keep One Consistent Context Across All Steps

Even with good dashboards, an investigation breaks if clicking an error in `checkout/prod` opens logs for `checkout/staging`, or traces fall outside the incident window.

### Elements That Must Stay Consistent

| Context | Usage in Grafana | What breaks when wrong |
| --- | --- | --- |
| Service | `service` variable or panel-selected value | Opening signals for the wrong service |
| Environment | `env` variable (or `environment` depending on system) | Comparing staging against production |
| Time | Time picker, data links carrying current time range | Missing logs/traces matching the error spike |
| Slice | `region`, `route`, `version` when needed | Losing the isolated cohort |
| Source identifiers | Data source UID and target dashboard UID | Broken links after provisioning updates |
| Request correlation | `trace_id`/`span_id` in logs and traces | Unable to trace back a specific request |

Prefer a small set of high-value investigative variables. A common set is `env`, `service`, `region`, adding `route` on drilldown dashboards. Variables can pull values from Prometheus labels or data source queries; verify actual label names and permissions.

When multi-value selection or *All* is allowed, Prometheus queries should use regex matchers, for example:

```promql
{service=~"${service:regex}", env=~"${env:regex}"}
```

This is an **illustrative selector snippet** that must be placed inside a complete metric query. Using `=~` with `:regex` formatting lets Grafana escape selected values. Watch out for All options, high label counts, and wide query windows slowing dashboards down.

When configuring **dashboard links**, **panel links**, or **data links**, enable options to forward the *current time range* and *template variable values*. For data links on a specific series, pass that series's labels to narrow scope precisely. Test each link after saving: URL syntax, labels, and target variables must match the actual destination dashboard.

**Scoping the time window:** viewers should identify the *anomaly onset time*, pick a window covering both normal baseline before and abnormal behavior after, and keep it consistent across steps. When inspecting logs/traces, you can zoom around the peak while preserving the ability to return to the original window.

## 4. Use Metrics to Find the Right Place to Investigate

The examples below assume Prometheus has a **classic histogram** metric `http_server_requests_seconds` producing `_count` and `_bucket` series, with labels `service`, `env`, `status`, `route`. This is an **illustrative naming set**, not a mandatory Grafana or OpenTelemetry metric name. In real projects, check existing metrics and labels before applying; queries must be adjusted for native histograms or different metric names.

### Traffic: How Many Requests Are Being Served?

```promql
sum(
  rate(
    http_server_requests_seconds_count{
      service=~"${service:regex}",
      env=~"${env:regex}"
    }[$__rate_interval]
  )
)
```

`rate()` converts a counter into per-second growth rate; `$__rate_interval` is a Grafana-supported sampling interval variable for Prometheus queries. Comparing traffic with error rate prevents misreading: error count rising may reflect total request growth, whereas error ratio rising indicates another degradation.

### Error Rate: Share of Requests Returning HTTP 5xx

```promql
sum(
  rate(
    http_server_requests_seconds_count{
      service=~"${service:regex}",
      env=~"${env:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_server_requests_seconds_count{
      service=~"${service:regex}",
      env=~"${env:regex}"
    }[$__rate_interval]
  )
)
```

Display results as **Percent (0.0–1.0)** in the panel. If your metrics use `code` or `http_response_status_code` instead of `status`, substitute the actual label name. When the denominator is 0, do not interpret empty or undefined results as 0% error. For low-traffic services, place request count beside the error ratio.

### Latency: Service p95

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_server_requests_seconds_bucket{
        service=~"${service:regex}",
        env=~"${env:regex}"
      }[$__rate_interval]
    )
  )
)
```

For a standard histogram in seconds, set the panel unit to **seconds**. `histogram_quantile()` over summed buckets estimates the p95 across the entire cohort; never average per-pod p95s because averaged percentiles do not correspond to the system-wide percentile.

### Isolation: p95 by Route

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_server_requests_seconds_bucket{
        service=~"${service:regex}",
        env=~"${env:regex}"
      }[$__rate_interval]
    )
  )
)
```

If overall service p95 rises slightly while `POST /orders` spikes sharply, the logical next step is checking errors, logs, and traces for that route. Do not crowd hundreds of routes onto one chart; filter Top N by traffic or impact, then use another dashboard or Explore for the rest.

### Placing Panels So Viewers See Relationships

| Position | Suggested panel | Role in viewing flow |
| --- | --- | --- |
| Row 1 | Stat: availability/SLO, error rate, p95, traffic | Answers whether the service is healthy |
| Row 2 | Time series: errors, traffic, and latency aligned in time | Shows onset and anomaly shape |
| Row 3 | Table: route/region/version with errors, latency, traffic | Picks affected cohort |
| Row 4 | Time series: saturation, queue, downstream, deploy annotations | Guides hypotheses |
| Links | Data links to logs/traces/Explore | Moves from patterns to request evidence |

Set clear panel units, use thresholds tied to SLOs or baselines, and keep colors consistent per signal type. Red thresholds must not be picked just to make charts stand out; viewers need to know why a level warrants alarm.

## 5. Pivoting from Metrics to Logs and Traces Without Losing Context

Metrics reveal **patterns**, logs reveal **detailed events**, and traces reveal **a single request's journey across spans/services**. Any one signal can have gaps or sampling; conclusions grow stronger when independent signals support the same hypothesis.

### 5.1. From Error Panel to Explore with Loki

Suppose JSON logs from `checkout` are ingested into Loki with labels `service="checkout"` and `env="prod"`, and a body field `status`. Illustrative LogQL query:

```logql
{service="checkout", env="prod"} | json | status >= 500
```

This query only applies if logs actually match that structure and those labels. If status codes sit in another field, logs are not JSON, or Loki uses `service_name`, adjust the filter accordingly. Do not rely solely on substring search `error` as truth for HTTP 5xx: many errors omit that word, and some `error` logs do not correspond to failed requests.

Design data links so viewers can:

1. From an error spike on the chart, open Loki Explore with a time range surrounding the peak.
2. Preserve service, environment, and route if labels/log fields exist.
3. Observe recurring error messages, HTTP codes, business operations, upstreams, or request IDs.
4. Grab `trace_id` from relevant logs to open the trace; if absent, note the correlation limitation.

Avoid putting sensitive data (tokens, PII, payment payloads) into logs or shared URLs. Loki labels should be moderate-cardinality attributes; `trace_id` is usually not indexed as a label because value counts are huge. Trace IDs typically live in log content or structured metadata depending on the pipeline.

### 5.2. From Log to Trace with Tempo

To click from a log to a trace, the application must propagate the same identifier across the request. A typical setup includes:

- App/collector writing `trace_id` and, where needed, `span_id` into log records.
- Loki data source configured with a **derived field/internal link** extracting trace ID from logs and pointing to the Tempo data source; format and regex must match actual data.
- Tempo receiving traces from app instrumentation with resource attributes identifying service, environment, and related properties.
- Viewers opening traces to check slow spans, errored spans, wait times, retries, and dependencies along the request path.

When searching traces by service, an illustrative **TraceQL** query is:

```traceql
{ resource.service.name = "checkout" && status = error }
```

This finds traces containing spans matching the criteria; resource attribute names and span status must be instrumented properly. In many systems, HTTP 5xx does not automatically mark a span `error`. If a trace ID is already in a log, opening directly by ID is usually more accurate than broad searches.

When reading a waterfall, watch the **critical path** and inter-span waits: which span has the longest duration, which parent or child is waiting on whom, and whether retries or sequential calls inflate total time. A long span proves time was spent in that step, not by itself *why* (CPU, database lock, network, queue, upstream) it took long.

### 5.3. From Trace Back to Metrics and Logs

In supported setups, the Tempo data source can link to matching logs/metrics to inspect signals at a span's timestamp. From a `checkout` trace calling `inventory`, we can open the `inventory` dashboard for the same time range and inspect error rate, latency, queue, and saturation.

Grafana can also display **exemplars** on Prometheus charts linking a metric sample to a specific trace, *if* the metrics pipeline emits exemplars with trace IDs and data sources are linked. Never assume exemplar links always exist; collection, storage, and sampling vary by system.

A critical checkpoint is identity mapping across sources. For instance, Prometheus uses `service="checkout"`, Loki uses `service_name="checkout"`, while Tempo uses `resource.service.name="checkout"`. They do not automatically share one label; explicit mapping conventions are needed across variables, links, and instrumentation.

## 6. Sample Scenario: From Checkout Errors to an Upstream Timeout Hypothesis

Suppose at 10:20, an on-call responder receives an alert: `checkout` HTTP 5xx rate in `prod` exceeded threshold. Below is a sample investigation path; numbers are invented to illustrate the method, not measurements from a real system.

**Step 1 — Confirm the symptom.** On Service overview, select 10:00–10:45. Error rate jumped from 0.2% to 8% after 10:17. p95 rose from 250 ms to 2.4 s over the same window, while traffic stayed nearly flat. Thus, the error increase cannot be explained solely by traffic growth.

**Step 2 — Isolate scope.** Open the breakdown table by `route` and `region`. Most failing requests belong to `POST /orders` in one region, while `GET /health` is stable. Carry this scope forward; pod-level drilldown is only useful if metrics show impact concentrated on specific pods.

**Step 3 — Check events.** An annotation shows a new `checkout` version deployed around 10:15. That is a **suspect change**, not yet a conclusion. Compare old/new versions over the same window, request distribution, and configuration changes to evaluate further.

**Step 4 — Search logs.** Open Loki Explore from the 5xx panel, preserving time range and service filters. JSON logs for `POST /orders` contain many `inventory request timeout` messages with trace IDs. This suggests errors may occur when checkout calls inventory.

**Step 5 — Read traces.** Open a matching error trace via internal link. In the waterfall, the span calling `inventory/reserve` takes most of the duration and ends in a timeout. Inspect several similar traces to avoid mistaking a rare request for a general trend; also check dependency p95 and timeout metrics.

**Step 6 — Verify probable cause.** Open the `inventory` dashboard for the same region and time. If inventory queues and latency rose *before* the timeouts, the inventory-bottleneck hypothesis strengthens. If inventory looks normal while only the new checkout version errors, prioritize checking checkout's client timeouts, API call patterns, or config changes. These checks separate **where errors surface** from **where errors originate**.

**Step 7 — Confirm after remediation.** Once operations applies an appropriate mitigation, return to the same dashboard and compare error rate, p95, traffic, and affected cohorts. Monitor long enough to verify sustained effect; check dependencies and retry rates to ensure the issue was not merely masked.

A concise evidence table keeps team discussion transparent:

| Observation | What can be inferred | What cannot yet be concluded |
| --- | --- | --- |
| HTTP 5xx and p95 rise together | Service quality is degrading | Which service causes the degradation |
| Errors concentrate on `POST /orders` | Scope relates to the order-placement path | Every request on that route fails |
| Logs show `inventory request timeout` | Requests fail when calling inventory | Inventory is the root cause |
| Traces spend most time in inventory span | Latency sits at or around this call | The exact reason for the slowness |
| Inventory queue grows before timeouts | Evidence supports inventory saturation | No other concurrent cause exists |
| Errors started after deploy | Change requires inspection | Deploy definitely caused the incident |

In the incident report, one can write: *"Checkout is likely timing out when calling inventory; logs and traces show errors concentrated on this call path, and inventory queues increased beforehand. Cause of queue growth remains to be confirmed."* This phrasing separates observed facts from claims needing verification.

## 7. Choosing Panels and Transformations by Question

No single panel type solves every question. Choosing a visualization should follow how users will read it:

| Question | Panel type / action | Why it fits |
| --- | --- | --- |
| Is current status over threshold? | Stat, Gauge when range is meaningful | Quick reading of value and threshold |
| When did the incident start? | Time series, annotations | Trend visibility and time correlation |
| Which cohort is most affected? | Sortable Table, per-row links | Compare both error ratio and traffic |
| Did latency distribution shift? | Histogram/heatmap if buckets fit | View distribution instead of a single average |
| Which services did the failed request traverse? | Traces/waterfall in Tempo | Inspect span relationships and dependencies |
| Do logs share an error pattern? | Logs in Explore | Search details and inspect fields |

Grafana **transformations** such as *Join by field*, *Organize fields*, *Filter data by values*, or *Reduce* help prepare grouped tables. For instance, a table placing total requests, error requests, and error rate side by side by `route` may sort and combine queries on common labels.

However, when computing critical SLIs, prefer unambiguous formulas at the query source. Joining on mismatched labels can drop rows or fabricate values, and Grafana transformations do not automatically make misaligned timestamps or intervals comparable. Verify results carefully on a few known routes before relying on a table for triage decisions.

Pay special attention to:

- **Never hide the denominator:** 100% errors on 2 requests and 10% errors on 100,000 requests carry vastly different impact.
- **Never abuse averages:** average latency hides tail latency; percentiles across groups must aggregate buckets properly.
- **Never mix time bases:** panels with different step, resolution, or lookback can appear shifted; timestamps from systems may also suffer ingest lag.
- **Never inflate cardinality:** dynamic URLs, user IDs, request IDs, or trace IDs as metric labels make queries expensive; pick bounded, stable labels.
- **Never interpret "No data" as healthy:** lost sources, broken instrumentation, or zero traffic can all leave gaps.

## 8. Organizing Links, Permissions, and Provisioning

A good viewing path remains sustainable over time only if links and configurations survive environment changes.

**Links:** Place panel links for the next investigative step right next to suspect data, using concrete action labels like *"View errors by route"*, *"Open logs around error peak"*, or *"Open this trace"*. Preserve service/env/region selections and time range. Ensure every link targets the right dashboard UID, variable names, and data source. For per-series data, data links can pass the selected point's labels rather than switching the whole service.

**Explore and data sources:** Prometheus serves metrics, Loki serves logs, and Tempo serves traces per actual system configuration. Configure Loki derived fields, Tempo trace-to-logs/trace-to-metrics, or exemplars when bidirectional linking is needed. Verify service-name alignment, trace propagation, and responder permissions; UI configuration without trace IDs in the data produces no correlation.

**Permissions:** Organize dashboards by folder/team and grant view/edit rights by operational role. Anyone following a link needs permission to read the target dashboard and query its data sources; enforce tenant/group data access at the data sources and supported authorization mechanisms. Exact data source permission or RBAC details vary by Grafana version and edition.

**Provisioning:** For shared dashboards, consider storing dashboard JSON, data source configs, and stable UIDs under version control, applied via provisioning or an appropriate release workflow. Whenever UIDs or query variables change, re-test links post-deployment. Provisioning may overwrite direct UI edits depending on setup: teams should agree on the primary source of truth and review process.

**Performance:** Overview dashboards should load quickly across typical on-call windows. Limit heavy panels, default time-range width, series count, Top N, and log/trace queries; move deep investigation to Explore. Measure performance against actual data sources and data volume rather than picking a universal limit for all systems.

## 9. Design Patterns That Mislead Viewers

**CPU/RAM-only dashboards:** resource metrics help during investigation, but low CPU does not mean requests succeed. Put user-perceived SLIs first, then resource signals to explain them.

**Landing pages with dozens of tiny charts:** viewers must stitch charts together manually and struggle to know where to start. Group by question, prioritize 4–6 core signals, and provide drilldown paths.

**Opening Explore with an empty query:** responders must re-enter service, env, route, and time range. Configure data links carrying existing context and test on a real data point.

**Confusing correlation with causation:** latency rising alongside CPU does not mean CPU caused it. Check temporal ordering, control groups, detailed data, and alternative explanations.

**Treating logs/traces as complete proof for all requests:** logs can be filtered or delayed, and traces can be sampled. Cross-check against overview metrics and document observation limits.

**No return path:** after mitigation, responders struggle to confirm impact is resolved if investigation pages show only traces. Link back to initial SLIs and preserve time/scope context.

## 10. Design Practice and Self-Check Criteria

Pick any web service your learning environment can query in Grafana. If real data is unavailable, sketch the layout and use hypothetical data to walk through the reading path, noting clearly that it is an example.

**Design requirements:**

1. Build an overview page with traffic, error rate, latency, and an appropriate health/SLO indicator. Every panel must have a unit, purpose, and short description.
2. Provide at least one isolation view (e.g., by route and region) showing **both** errors and traffic to assess impact.
3. Add a path from an anomaly signal to a detail view or Explore; preserve service, env, and time range.
4. If Loki/Tempo exist, link from logs to traces via trace ID; otherwise document the missing instrumentation and configuration.
5. Walk through a hypothetical failure scenario, write two competing hypotheses, and specify what evidence confirms or refutes each.
6. Return to the landing page to verify recovery status and note any panels/links that slowed the investigator down.

**Passing criterion:** another person uninvolved in building the dashboard can open the landing page and, within a few actions, determine *which service degraded, when it started, which cohort is affected, which detailed signal to open next, and what evidence supports which hypothesis*. Links must preserve context; missing-data cases must be surfaced rather than silently read as normal.

### Key Takeaways

The viewing flow from service health to probable cause is a **chain of questions backed by evidence and next actions**: metrics confirm and isolate symptoms; logs and traces identify relevant execution paths; change events and dependency metrics test hypotheses; finally, the same starting SLIs show whether the system truly recovered. A dashboard's greatest value lies in showing viewers **what to read next and why**, even before root cause can be declared.
