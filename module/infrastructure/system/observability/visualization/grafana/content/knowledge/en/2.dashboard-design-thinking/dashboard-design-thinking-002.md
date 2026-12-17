# Distinguishing Overview, Diagnostic, and Deep-Analysis Dashboards

In system operations, three questions usually appear in order: **Is the service healthy?**, **If not, where is the issue concentrated?**, and **What evidence explains the cause for long-term remediation?** A single Grafana dashboard that tries to answer all three on one screen quickly becomes dense, hard to read, and slows down on-call responders looking for critical signals.

This lesson belongs to the **Dashboard Design Thinking** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. We use Grafana to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible data sources; while also learning how to use panels, variables, transformations, Explore, cross-signal links, permissions, and provisioning to support operational decisions. The focus is **distinguishing the design purpose** of the three dashboard types and knowing when to transition from one to another.

> **Key takeaway:** Overview dashboards help **detect and prioritize**; diagnostic dashboards help **isolate scope and test hypotheses**; deep-analysis dashboards help **investigate relationships, explain mechanisms, and evaluate improvements**. All three may share data sources, but must differ in questions, granularity, and interaction patterns.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify the three dashboard types by **viewer, decisions required, data granularity, time frame, and interaction level**.
2. Choose panels and signals suited to each type instead of dumping every available chart onto one page.
3. Design a navigation flow from **overview dashboard → diagnostic dashboard → deep-analysis dashboard / Explore** while preserving service and time context.
4. Read an incident scenario and state which dashboard to open first, which hypotheses to test, and the corresponding metrics–logs–traces evidence.
5. Recognize common pitfalls: averages hiding tails, premature grouping, confusing correlation with causation, data loss from sampling, or missing permissions.

## 2. Quick Comparison of the Three Dashboard Types

| Criterion | Overview Dashboard | Diagnostic Dashboard | Deep-Analysis Dashboard |
|---|---|---|---|
| **Primary question** | Is there an incident or risk of violating targets? | Which component, region, version, or operation has the issue? | Why is it happening, can it be reproduced, predicted, or prevented? |
| **Typical viewers** | On-call, SRE, shift lead, service owner | On-call engineer, DevOps, service owner | SRE, platform engineer, developer, performance team |
| **Decisions** | Keep monitoring, alert, open investigation, escalate/hand off | Isolate scope, compare before/after changes, pick mitigation | Identify strongest hypothesis, assess impact and long-term fix |
| **Granularity** | System- or service-wide; few grouping dimensions | By service, route, region, instance, version, dependency | By request cohort, latency distribution, trace samples, long time span |
| **Default time range** | Near real-time, typically 15 minutes to a few hours | Spans onset and prior stable period | Flexible: from a single request to weeks or months |
| **Priority signals** | SLIs/SLOs, traffic, errors, latency, saturation | Grouped metrics, related logs, operation traces | Distributions, historical comparisons, exemplars, selective traces and logs |
| **Suitable panels** | Stat, Time series, per-service status, small summary tables | Label-split Time series, Table, Heatmap, Logs, Trace view | Heatmap, histogram, Table, comparative Time series, Trace view, Explore |
| **Information density** | Low, scannable at a glance | Medium to high, organized into hypothesis-testing zones | High yet structured, supporting ad hoc querying and drill-down |
| **Success criterion** | Responder knows **whether action is needed** | Responder knows **where to investigate or intervene** | Team has **evidence explaining the phenomenon** and a verification plan |

Time ranges and panel counts are guidelines only. An organization may place multiple layers on one dashboard if layout and navigation remain clear, while still keeping **decision questions** distinct.

### Usage Flow During an Incident Response

~~~mermaid
flowchart TD
    A["Overview Dashboard<br/>Any abnormal signal?"] --> B{"Need investigation?"}
    B -- "No" --> C["Continue monitoring"]
    B -- "Yes" --> D["Diagnostic Dashboard<br/>Isolate labels and onset time"]
    D --> E{"Enough basis to act?"}
    E -- "Yes" --> F["Execute appropriate action<br/>and observe recovery"]
    E -- "No" --> G["Deep Analysis / Explore<br/>Query logs, traces, history"]
    G --> H["Verify hypotheses<br/>and assess root cause"]
    H --> F
    F --> A
~~~

This is a **reasoning flow**, not a rigid procedure. When an alert already includes a trace ID, a responder may open the trace directly; once impact is mitigated, the team still continues deep analysis to prevent recurrence.

## 3. Overview Dashboard: Detect the Right Problem with Minimal Effort

### 3.1. Purpose and Audience

An overview dashboard is a **service health control panel**. On-call responders need to glance at it for a few seconds to tell which service is degraded, whether users are impacted, and investigation priority. It does not need to display every possible cause.

A good overview dashboard answers in sequence:

- **How is user experience?** Error rate, success rate, p95/p99 latency, availability, or relevant SLIs.
- **Is the situation worsening?** Trend over time, error budget burn rate if an SLO exists.
- **What is the scale of impact?** Request volume, number of affected services/regions, abnormal traffic drop.
- **Where do I go next?** Links to the diagnostic view for the exact service and time window.

Example layout for an API service:

| Position | Panel | Purpose |
|---|---|---|
| Row 1 | 4 Stat tiles: availability/SLI, error ratio, p95 latency, request rate | Health at a glance |
| Row 2 | Time series: traffic, errors, and latency over time | Spot onset and spike magnitude |
| Row 3 | Table of affected services/regions, deployment markers (annotations) | Prioritize and launch investigation |

**Rule:** If errors rise while traffic is near 0, error percentage alone can mislead. Always place ratios beside request volume or active probe signals. A value of 0 caused by **missing data** must never be assumed healthy.

### 3.2. Sample Queries with Prometheus

Suppose the Prometheus source has illustrative metrics:

- **http_requests_total**: counter of HTTP requests, with labels **service**, **env**, **status**, **route**.
- **http_request_duration_seconds_bucket**: buckets of a **classic histogram**, with label **le** alongside service labels.

These metric and label names **are examples only** and must be replaced with actual system names. In Grafana, create variables **env** (single-select environment) and **service** (multi-select capable), then query:

**Throughput (requests/second)**

~~~promql
sum(
  rate(http_requests_total{
    env="$env",
    service=~"$service"
  }[$__rate_interval])
)
~~~

**HTTP 5xx error ratio (result from 0 to 1)**

~~~promql
sum(
  rate(http_requests_total{
    env="$env",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    env="$env",
    service=~"$service"
  }[$__rate_interval])
)
~~~

In the panel, use unit **Percent (0.0–1.0)**, or multiply the query by 100 and use **Percent (0–100)**. When the denominator is 0, the result may not be meaningful; display the no-traffic state explicitly and check heartbeats or synthetic checks when the service should always receive traffic. If multiple services are selected, summing can hide a small failing service: add a per-service summary table.

**p95 latency (seconds) with a classic histogram**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="$env",
      service=~"$service"
    }[$__rate_interval])
  )
)
~~~

Only compute p95 this way when the metric is genuinely a **classic histogram** with cumulative buckets. Do not use this formula unmodified for native histograms or summaries. p95 latency estimates the quantile of the approximated distribution; it is not the average of per-instance p95 latencies.

### 3.3. Design Rules

- **Prioritize user-meaningful metrics**, such as failed request rate, rather than CPU or memory alone. High CPU can be normal when the system handles load well.
- **Provide baselines**: SLO targets, threshold lines, prior trends, or load-normalized expectations; avoid red/green colors without context.
- **Keep panel count reasonable** to fit a typical operational screen; every panel must support an action decision.
- **State units, scope, and time clearly**: ms vs. s, 0–1 vs. 0–100 ratio, prod vs. staging.
- **Place diagnostic links right next to signals.** Users should not have to re-select service and timestamps from scratch.

**Anti-pattern:** 30 per-pod CPU/memory charts at the top of the overview screen, while request errors and SLOs sit at the bottom.

## 4. Diagnostic Dashboard: Narrow Scope, Test Hypotheses

### 4.1. Shifting the Question from "Are There Errors?" to "Where Are the Errors?"

When the overview dashboard shows p95 and 5xx rising, that only tells you **there is a symptom**. The diagnostic dashboard must provide useful breakdown dimensions:

- **Spatial**: region, cluster, namespace, node, pod.
- **Component**: service, endpoint/route, database, queue, upstream.
- **Temporal**: onset time, version change, deploy, scale, config.
- **Affected slice**: request group or feature; avoid exposing identities or sensitive data.
- **Cross-signal correlation**: pivot from a metric spike to corresponding logs, and from logs containing trace IDs to traces in Tempo.

Choose breakdown dimensions based on **hypotheses**, not the number of available labels. For example, if errors spike right after a deploy, inspect **version** and **route** before opening every pod.

### 4.2. Suggested Layout Following the Triage Flow

| Panel group | Data | Verification question |
|---|---|---|
| Symptoms over time | Error rate, p95/p99, throughput | When did the incident start? Does it track load? |
| Impact distribution | Errors/latency by service, route, region, version | Which slice differs from the rest? |
| Resources and dependencies | CPU throttling, saturation, pool, queue, upstream latency | Is there resource or dependency contention? |
| Recent changes | Deployment annotations, version, config changes | Which event preceded the symptom? |
| Event evidence | Logs filtered by time/labels; slow/errored traces | Which steps did specific requests go through? |

In Prometheus, find routes with the **highest 5xx rate** using:

~~~promql
topk(
  8,
  sum by (route) (
    rate(http_requests_total{
      env="$env",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
)
~~~

This query ranks by **errors/second**, not by **per-route error ratio**. A low-traffic route with a high error ratio may not appear; if relative impact is needed for decisions, build a per-route 5xx ratio panel paired with throughput. The **route** label should be a normalized route pattern such as **/orders/:id**, avoiding raw URLs containing per-request IDs that explode cardinality.

### 4.3. Connecting to Loki and Tempo

Suppose logs are sent to Loki with labels **service** and **env**, and JSON log bodies contain a **level** field. In Grafana Explore or a Logs panel, filter with:

~~~logql
{service="checkout", env="prod"}
  | json
  | level=~"(?i)(error|fatal)"
~~~

This query only works with the assumed **stream labels** and **log structure**. If the application logs plain text or uses different field names, adjust the parser and filter; error messages lacking a matching level field will be missed.

With Tempo, search for slow spans of the **checkout** service using TraceQL:

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

Open a trace to inspect **span order, total duration, slow dependencies, and per-span errors**. This query returns traces matching the criteria within Tempo's queryable data; it does not guarantee every request has a trace due to sampling and retention. The service attribute must match actual OpenTelemetry data.

To move faster from a metric panel to traces or logs, configure:

- **Dashboard link**: open the diagnostic dashboard carrying service, environment, and time range.
- **Data link**: attach a link to a table row or data point; e.g., from an error panel to Explore pre-filled with a filtered query.
- **Correlations / derived fields** (depending on Grafana and data source setup): jump from a log containing **trace_id** to the trace in Tempo.
- **Exemplars** if the metrics pipeline collects exemplars: open a representative request trace from a metric data point.

**Note:** Seeing CPU and latency rise together **does not prove CPU is the cause**. A slow dependency can increase in-flight requests and drive up CPU, or a new traffic burst can raise both. Form falsifiable hypotheses and use traces, logs, and deploy history to distinguish them.

### 4.4. When Is Diagnosis Complete?

The desired outcome is a **scoped, evidence-backed statement**, such as: "In prod, errors are concentrated on the checkout route, only on the new version, starting after the deploy; traces show increased database wait time." That statement is enough to decide on investigating the change or mitigating impact. If multiple plausible hypotheses remain, move to deep analysis.

## 5. Deep-Analysis Dashboard: Understand Distributions and Mechanisms

### 5.1. The Goal Is Not Just Adding More Panels

A deep-analysis dashboard serves a **specific investigative question** that overview and diagnostic views could not answer. It may be created temporarily for an incident, become a periodic performance-review page, or be executed as a set of **Explore** queries. What distinguishes it is the **mode of analysis**, not chart count.

Examples of suitable questions:

- Did latency rise because **all requests slowed down** or only **a small p99 tail**?
- Did the new deployment affect all regions or only requests hitting a specific dependency?
- When traffic doubles, how do queue wait time and connection pool usage scale?
- Did reducing retries improve tail latency and errors or merely shift load elsewhere?
- Is before/after mitigation data comparable in load, route mix, timing, and sampling rate to draw conclusions?

### 5.2. Analysis Tools and Panel Selection

| Technique | Grafana / data source | Best used when |
|---|---|---|
| Compare p50, p95, p99 over time | Time series, Prometheus histograms | Detecting tail latency or anomalies confined to one quantile |
| Latency distribution over time | Heatmap from histogram buckets | Checking whether one or multiple latency modes coexist |
| Group by version or region | Variables, Time series, Table | Testing "only group X is affected" |
| Inspect a request's execution chain | Tempo trace view | Identifying which span and dependency dominate duration |
| Correlate request logs | Loki and trace_id / request_id | Checking timeouts, retries, exceptions, and related messages |
| Before/after change trends | Time range, annotations, comparison queries | Evaluating impact of a deploy or config tweak |
| Ad hoc query iteration | Explore with PromQL, LogQL, TraceQL | Needing flexible filter edits without adding permanent panels |

Grafana **transformations** support renaming fields, filtering rows, computing fields, and joining query results for readable tables. However, dashboard-layer transformations **cannot automatically make series from different timestamps, granularities, or keys equivalent**. For large aggregations or critical joins, build the proper query at the data source first and verify join semantics.

### 5.3. Evidence-Driven Analysis Workflow

1. **Formulate a testable hypothesis.** Example: "The checkout route is slow because the database connection pool saturates after raising concurrency."
2. **Identify predicted signals.** If true, connection wait time, active connections, and database call span durations should rise together in the affected cohort.
3. **Hold control variables steady.** Compare the same route, same env, similar load, and same measurement method; compare before/after deploy or between two versions if possible.
4. **Traverse observability layers.** Metrics establish trends, traces locate slow segments, and logs add event details. Check whether data is sampled, missing labels, or expired from retention.
5. **Separate correlation from causation.** Stronger conclusions require additional evidence, such as reproducing in a test environment or observing SLI recovery after a controlled change.
6. **Record verifiable findings.** Note timestamps, queries, filters, versions, sample traces, and data limitations so others can reproduce the analysis.

**Example:** Rising p95 with nearly flat p50 suggests a subset of requests is much slower; it is **not yet proof** of database saturation. Latency heatmaps, per-route traces, and timeout logs will test competing explanations.

## 6. End-to-End Example: An Incident in the Checkout Service

Suppose an e-commerce platform has **gateway → checkout → inventory → payment**. This is a **hypothetical scenario** for practicing reasoning, not measurements from a real environment.

At 14:05, a new checkout version is deployed. By 14:12, the overview dashboard shows:

| SLI / signal | Before 14:05 | Around 14:12 | Initial interpretation |
|---|---:|---:|---|
| HTTP 5xx rate | 0.2% | 2.1% | Users clearly experiencing errors |
| p95 latency | 240 ms | 1.9 s | Experience degraded significantly |
| Throughput | 950 req/s | 980 req/s | No major traffic spike in this sample |
| Deployment | version v1 | version v2 | A change occurred near error onset |

### Step A — Overview: Decide Whether Action Is Needed

The responder observes **both error rate and p95 rising** while throughput remains relatively steady, so they open the checkout diagnostic dashboard for 13:45–14:30. They do not immediately conclude v2 is the root cause, because a concurrent deployment is only a clue.

### Step B — Diagnosis: Isolate the Affected Slice

The diagnostic dashboard shows:

- Errors are concentrated on **POST /checkout**; cart-reading routes barely changed.
- Region prod-eu has a much sharper error increase than prod-apac.
- Among errored requests, many logs contain **timeout** when calling inventory.
- Several traces found in Tempo show longer wait times on the checkout → inventory span.

These clues shift the hypothesis from "all of checkout is overloaded" to "checkout is hitting issues calling inventory, possibly affected by region or version." The responder still needs to check before/after data, per-version error rates, and inventory's own status.

### Step C — Deep Analysis: Verify the Cause

The team opens Explore and the investigation dashboard:

1. Compare checkout → inventory span latency across version v1/v2, route, and region.
2. Read timeout logs by request/trace ID, noting retry counts and error context.
3. Inspect connection pools, waiting connections, errors from inventory, and upstream latency.
4. Check timeout/retry configuration or API call changes in v2.
5. Apply an approved mitigation per operational runbook, then compare SLIs and trace data to verify recovery.

For instance, **if** v2 code increased the number of inventory calls per checkout and traces show more inventory query spans, that forms a much stronger evidence-backed hypothesis. Confirming root cause still requires verification via controlled change, reproduction, or inspecting relevant code and config.

### Same Signal, Three Presentations

| Signal | Overview | Diagnostic | Deep analysis |
|---|---|---|---|
| HTTP 5xx | One service-wide error rate, 1-hour trend | Error rate and count by route/version/region | Cohort comparison and error-condition analysis |
| p95 latency | One service-wide trend chart | Latency by endpoint/dependency | p50/p95/p99, heatmaps, and cohort traces |
| Logs | Link "View recent errors" | Logs by service, time range, and labels | Event sequence correlation by request/trace ID |
| Traces | Link to anomalous traces if available | Selected typical slow/errored traces | Path, span, dependency, and cross-version diff analysis |

## 7. Designing Navigation in Grafana

A three-tier dashboard system is only useful when users **switch analysis layers without losing context**.

### 7.1. Standardize Variables and Time Range

Keep variable names consistent across related dashboards, for example:

| Variable | Value type | Role |
|---|---|---|
| **env** | prod, staging | Avoid mixing environments |
| **service** | checkout, payment, inventory | Select analysis target |
| **region** | available regions/clusters | Isolate impact scope |
| **version** | deployed version | Compare before/after changes |
| **route** | normalized route | Narrow down endpoints |

If **Multi-value** or **Include All** is enabled for a variable, verify how it interpolates into queries. For Prometheus/Loki sources supporting regex label matchers, multi-value selections typically require **=~**; with **=**, a regex string may match no labels at all. Also avoid an All option expanding into overly broad queries the dashboard was not designed to handle.

### 7.2. Use Links for the Right Purpose

- **Dashboard links**: from overview to diagnostic, then to deep investigation; configured to carry the current time range and matching variables.
- **Panel links**: open runbook docs, deployment pages, or dependency dashboards related to the panel.
- **Data links**: from a specific value (service, route, trace_id) to inspect that exact target.
- **Explore**: destination for ad hoc queries. Save useful queries as panels or document them in investigation guides if used repeatedly.

Test links using a sample incident timestamp: open from overview and verify **env, service, region, and time range** carry over properly to the target page. Links to Loki/Tempo only work effectively when data shares common fields like trace_id, service labels, and consistent timestamps.

### 7.3. Permissions and Provisioning

- Place dashboards in **folders matching owning teams**, granting view/edit permissions appropriately so on-call responders can access them during incidents.
- Verify **data source read permissions** for Prometheus, Loki, and Tempo on the target Grafana version/setup; dashboard view access does not automatically guarantee successful data queries in all configurations.
- Prefer **provisioning or managing dashboards as code** for shared standard pages: versioned, reviewed, and consistently deployed.
- Define who can edit variables, SLOs, color thresholds, and data links; a single configuration change can break the entire team's investigation workflow.
- Avoid exposing tokens, secrets, or sensitive identifiers in panels, query URLs, or notes.

Details of RBAC, provisioning, and UI paths vary by Grafana version, edition, and configuration. Verify on the actual instance before enforcing production permissions.

## 8. Common Design Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Using one dashboard with every metric for everyone | Viewers miss actionable signals | Split overview, diagnostic, and analysis questions into layers |
| Viewing average latency only | Very slow tail requests are hidden | Combine p95/p99, histograms/heatmaps where data supports it |
| Showing an error ratio without traffic | Ratio swings wildly on low request counts | Show error count, request volume, and handle No data |
| Aggregating all regions/services before assessing impact | Localized incidents get diluted | Enable drill-down by region, service, or version |
| Plotting every pod/route as series on overview | Cluttered charts and heavy queries | Move details to diagnostic, limit top N with legends |
| Using user ID, request ID, or raw URL as metric dimension labels | High cardinality, resource heavy | Use normalized routes; keep detailed IDs in logs/traces where appropriate |
| Equating error log count with failed request count | One request can emit multiple error logs | Derive SLIs from well-defined request counters, use logs to explain |
| Assuming sampled traces represent all traffic | Skewed conclusions due to sampling | Understand sampling config; cross-check metrics and representative sets |
| Joining two tables of different granularity and inferring causation | False correlation or duplicated rows | Check keys, timestamps, granularity, sources, and hypotheses |
| Dropping variables/time range on navigation | Investigating wrong environment or losing incident onset | Test dashboard/data links with an incident scenario |
| Panel colors based on arbitrary thresholds | Misprioritized response | Base thresholds on SLOs, baselines, and user impact |

## 9. Seven-Step Workflow for Building Three Dashboard Tiers for a Service

**Step 1 — Write questions and actions before creating panels.** For example: "On-call needs to know if checkout breached its SLO and needs escalation"; "Developer needs to know which route/region/version is failing"; "Performance team needs to know what drives p99 up." If a panel answers no question, consider removing it.

**Step 2 — Inventory observability sources.** Identify metrics measuring user behavior, reliable labels, whether logs include trace_id, how traces are sampled, and retention windows. Accurate distributions cannot be plotted if the source only stores an average.

**Step 3 — Build the overview.** Start with SLI, throughput, error rate, latency, and a set of investigation links. Test low traffic, missing metrics, partial service failure, and multi-value service selection.

**Step 4 — Build the diagnostic view.** Add breakdowns by route, region, version, dependency, and annotations. Every panel must tie to at least one common hypothesis. Bound series count and query cost, preferring recording rules for repeated expensive calculations.

**Step 5 — Prepare deep-analysis paths.** Create reusable investigation panels, links to Explore, logs, traces, and runbooks. Do not force every rare question into a permanent panel.

**Step 6 — Rehearse.** Use a past incident or hypothetical scenario: from overview identify the issue, move to diagnostic, pick a log/trace, and test hypotheses. Check whether responders retain the right context without excessive manual parameter copying.

**Step 7 — Operationalize.** Set permissions, version via provisioning where appropriate, assign owners, and periodically review panels/variables that no longer add value. Dashboards are operational tools requiring maintenance like service code and configuration.

## 10. Self-Practice Exercises

**Scenario 1.** A responder needs to determine within 30 seconds whether the payment service is exceeding its error threshold. Pick one of the three dashboard types, list three metrics to place at the top of the page, and explain why not to start with a per-pod log table.

**Scenario 2.** The dashboard shows p95 rising sharply in prod while p50 stays stable. State two competing hypotheses, pick breakdown dimensions to inspect on the diagnostic dashboard, and state when to pivot to deep analysis.

**Scenario 3.** A panel shows HTTP 5xx = 0%, yet throughput is also 0. Can you conclude the system is healthy? Which additional data sources or signals should you inspect?

**Scenario 4.** A trace in Tempo shows inventory is slow when checkout fails. Is this enough to prove inventory is the root cause? Propose at least two additional verification checks.

### Suggested Answers

1. Choose the **overview dashboard**; prioritize error rate, request rate, and latency/SLI or SLO status. Per-pod logs have high detail and are ill-suited for fast service-wide impact decisions.
2. Two example hypotheses: a rare route experienced tail latency growth, or a dependency slowed down in one region only. Split by **route, region, version**, inspect histograms and slow trace groups; move to deep analysis if distribution shape or span-to-resource relationships need explanation.
3. **No.** Metrics may be missing, no requests may be arriving, recording may be broken, or upstream may not be sending traffic. Check scrape/No data status, synthetic checks, gateway traffic, logs, and dependency signals.
4. **Not enough.** Checkout might be retrying excessively and overloading inventory, or inventory might already be slow due to external load. Cross-check inventory metrics, change timestamps, before/after traces, and perform a controlled test change to check causality.

## 11. Pre-Production Evaluation Checklist

- [ ] **Overview** answers "Is there an incident, how bad is it, and where to next?" in a single glance.
- [ ] **Diagnostic** supports slicing along meaningful dimensions and testing common hypotheses.
- [ ] **Deep analysis / Explore** allows checking distributions, specific requests, historical trends, and data limits.
- [ ] Metrics have consistent **units, definitions, sources, and time intervals**; No data is handled intentionally.
- [ ] Variables, data links, trace IDs, and timestamps preserve context when pivoting across metrics, logs, and traces.
- [ ] Queries avoid excessive cardinality or cost; high-series tables have proper filtering.
- [ ] On-call responders have dashboard and data source access; standard dashboards have owners and update procedures.

## 12. Key Takeaways

**Overview** optimizes for **detection and action prioritization**; **diagnostic** optimizes for **scoping and hypothesis testing**; **deep analysis** optimizes for **understanding mechanisms and strengthening evidence-backed conclusions**. In Grafana, the strength lies not only in individual panels, but in **the path from an abnormal SLI to context-matched logs and traces**, and back to the SLI to confirm recovery.
