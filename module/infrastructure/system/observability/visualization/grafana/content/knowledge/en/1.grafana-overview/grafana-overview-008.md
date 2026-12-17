# Prerequisites and Roadmap from Your First Panel to a Complete Dashboard

> **Chapter:** Grafana Overview  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Objective:** Design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal links, permissions, and provisioning to analyze system incidents.

A useful dashboard does more than display lots of charts: it helps an on-call engineer quickly answer **what is wrong with the system, when it started, which services are affected, and where to investigate next**. This lesson maps out the progression from understanding input data, building your first panel, combining panels into a dashboard, to verifying operational readiness and sharing safely.

**Expected outcomes:** After this lesson, learners can explain how data flows into Grafana, build and verify a Prometheus panel, design a dashboard with filter variables and drill-down paths from metrics to logs/traces, and describe how to manage permissions and dashboard configurations as code.

## 1. Understanding Grafana's Role Correctly

Grafana is the **query, visualization, and investigation navigation layer**. It manages data source configurations, dashboards, panels, and related objects; granular observability data normally resides in specialized systems:

| Signal | Primary Question | Example Source | Common Data Shape |
|---|---|---|---|
| **Metrics** | How is the system behaving over time? | Prometheus | Time series with metric name, timestamp, value, and labels |
| **Logs** | What specific events did the application record? | Loki | Log lines with timestamp, labels, and payload |
| **Traces** | Which services and steps did a request traverse? | Tempo | Traces composed of parent–child spans, durations, and attributes |

A typical observability flow:

~~~mermaid
flowchart LR
    A["Applications and infrastructure"] --> B["Metrics / exporter"]
    A --> C["Logs / collector"]
    A --> D["Traces / OpenTelemetry"]
    B --> E["Prometheus"]
    C --> F["Loki"]
    D --> G["Tempo"]
    E --> H["Grafana: Explore and dashboards"]
    F --> H
    G --> H
    H --> I["Detect → scope → investigate"]
~~~

**Important distinction:** Grafana does not automatically generate metrics, logs, or traces for an application. A polished dashboard can still appear empty or wrong if the app does not emit signals, a collector fails, labels are inconsistent, or the user selects the wrong time range.

### Concepts to Know Before Touching a Panel

- **Data source:** a configuration connecting Grafana to where data lives, such as Prometheus, Loki, or Tempo. One dashboard can pull from multiple data sources.
- **Explore:** the workspace for testing queries, inspecting sample data, and pivoting across signals before locking a layout into a dashboard.
- **Query:** a request sent to a data source. Prometheus typically uses PromQL; Loki uses LogQL; Tempo supports trace search and TraceQL where supported by version.
- **Panel:** an individual visualization unit containing queries, chart type, and display options. Multiple panels form a dashboard.
- **Dashboard:** a collection of panels sharing investigation context, time range, filter variables, links, and layout.
- **Variable:** a viewer-selected input reused across queries or links, such as `$service` or `$env`. Variables enable interactivity; **they are not an access-control mechanism**.
- **Transformation:** a post-query processing step such as renaming columns, reducing multiple points to one value, joining tables, or organizing fields.
- **Data link / dashboard link:** a navigation link from a data point or dashboard to another screen, preserving context for deeper investigation.

## 2. Prerequisites and Lab Environment

You do not need to master every aspect of observability before starting. However, learners should meet the baseline prerequisites below:

| Area | What to Know or Be Able to Do | Why It Matters |
|---|---|---|
| Systems | Distinguish application, service, instance, and `dev/staging/prod` environments | Know signal scope and avoid mistaking one instance for an entire service |
| Time | Understand time range, timezone, and resolution | Avoid concluding "no incident" simply from looking at the wrong window |
| Metrics | Know **counter**, **gauge**, **histogram**, and label semantics | Choose valid math for traffic, error rates, and latency |
| PromQL | Understand label matchers, `rate()`, `sum()`, `sum by (...)` | Read and troubleshoot panel queries |
| Logs | Read timestamps, log levels, messages, and correlation/trace IDs | Pivot from a metric spike to specific events |
| Traces | Understand trace ID, span, duration, and service name | Isolate which step in a request was slow or failed |
| Grafana | Have permission to query data sources, use Explore, and create/edit dashboards in your lab | Work end-to-end from query testing to saving dashboards |

### Preparing the Practice Environment

The running example uses a hypothetical service named **`checkout`**. In real environments, replace metric names, labels, and service names with your actual data.

1. Have access to a Grafana instance and at least **one compatible Prometheus data source** returning data. If practicing logs/traces as well, prepare Loki and Tempo with corresponding telemetry.
2. Verify a minimal query like `up` in **Explore → Prometheus**. In Prometheus, `up` indicates whether a target scrape succeeded (`1`) or failed (`0`); `up` alone does not measure overall application health.
3. If possible, prepare example metrics `http_requests_total` (counter with `service` and `status` labels) and `http_request_duration_seconds_bucket` (classic histogram buckets). These names **do not automatically exist in every app**; they represent the data contract for this exercise.
4. Standardize `service="checkout"` and, across multiple environments, `env="staging"` on metrics/logs where pipelines permit. For traces, standardize the resource service name attribute and include trace IDs in logs for linking.
5. Use test data or an appropriately authorized environment. Never place tokens, passwords, cookies, or PII inside queries, shared URLs, or dashboard JSON.

If HTTP metrics above are not available yet, you can still build your first panel with `up` and replace it with business/service metrics once ready. Never build a fake "traffic" chart from a metric that does not measure traffic.

## 3. Overall Roadmap: From Investigation Question to Dashboard

~~~mermaid
flowchart TD
    A["1. Define questions and data sources"] --> B["2. Test queries in Explore"]
    B --> C["3. Build one reliable panel"]
    C --> D["4. Assemble dashboard in investigation order"]
    D --> E["5. Add variables, links, and transformations"]
    E --> F["6. Verify data accuracy, permissions, and performance"]
    F --> G["7. Share, version-control, and provision"]
~~~

This roadmap reflects a dependency order: polish a panel only after the query makes sense, set thresholds only after understanding units and distributions, and share a dashboard only after verifying data sources and access scope.

## 4. Building Your First Panel: Service Request Rate

Suppose `http_requests_total` is a **counter** incremented every time the service receives an HTTP request and carries a `service` label. We want to know how many requests occur per second.

### Step A — Verify in Explore

Open **Explore**, choose the Prometheus data source, select a time range with application traffic, and run:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

What this query means:

- `http_requests_total{service="checkout"}` selects time series belonging to the checkout service.
- `rate(...[5m])` estimates the average per-second rate of increase of the counter over a 5-minute window, handling counter resets per PromQL semantics.
- `sum(...)` sums rates across instances and remaining labels to give total requests/sec.

If the screen reports **No data**, check the data source, time range, metric name, labels, and scrape samples before tweaking panel appearance. **No data** differs from **0**: having no samples to evaluate is not the same as observing zero traffic.

### Step B — Create the Panel

In the Grafana UI, create a new dashboard and add a visualization/panel (exact menu names vary by version). Select the Prometheus data source, paste the verified query, choose the **Time series** visualization, and configure:

| Setting | Suggested Configuration | Rationale |
|---|---|---|
| Title | `Checkout · Request rate` | Clearly states service and metric |
| Unit | Requests/sec or ops/sec as appropriate | Read true physical meaning instead of raw numbers |
| Y-axis | Minimum 0 for request rate | Avoid exaggerating small variations |
| Legend | Clear series name; a single total curve may omit legend | Reduce visual clutter |
| Time range | Inherit dashboard, e.g., Last 1 hour | Keep investigation aligned across panels |
| Description | "Total HTTP request rate for checkout, calculated from counter over 5m" | Helps future readers understand math and scope |

Save the dashboard in an appropriate folder with an intentional name such as **`Checkout · Service health`**. Once one panel works cleanly, check your understanding: "Is this total or per-instance? What is the unit? Why use `rate` instead of the raw counter?"

### Step C — Pick the Panel Type by Question

| Question | Suggested Visualization | Caveat |
|---|---|---|
| "How is the trend changing over time?" | Time series | Preserves time axis and aligns with events |
| "What is the current value?" | Stat | Explicitly choose reduction: last non-null, mean, max, etc. |
| "Which service has the most errors?" | Bar chart or table | Group only by labels needed for decisions |
| "Which log lines are related?" | Logs in Explore or suitable panel | Displays timestamp, labels, and content |
| "Where was this request slow?" | Trace view in Explore | Requires correlated traces and spans |

**Common mistake:** Using Stat with `max` reduction while labeling it "Current"; that actually shows the peak over the viewed window. Every panel's aggregation must match its question.

## 5. Building a Useful Panel Set for Incident Analysis

A service health dashboard should align closely with the **RED** method: Rate (traffic), Errors, and Duration (latency). It can be extended with resource saturation using CPU, memory, queues, connection pools, and similar signals.

### 5.1. Traffic (Rate)

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Display as Time series in requests/second. To compare by response code:

~~~promql
sum by (status) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Breakdowns by `status` are helpful when the service has a small, bounded set of status values. Never include unbounded labels like user ID, request ID, or raw URLs containing IDs on an overview chart.

### 5.2. HTTP 5xx Error Rate (Errors)

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

The ratio falls in **0–1**; selecting unit Percent (0.0–1.0) formats it as percentages—for instance `0.02` renders as `2%`. The query assumes `status` stores three-digit HTTP codes; another system might use `code` or `status_code`.

**Caution:** With zero traffic, the denominator is 0 and the expression yields no useful number. Display the insufficient-data state explicitly rather than treating it as "0% errors." Do not lump all 4xx client responses into server errors if your target is 5xx.

### 5.3. p95 Latency (Duration)

For a **classic histogram** exposing bucket series `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

The output is normally in **seconds** if the metric ends with `_seconds`; in the panel you can set the unit to seconds or display in milliseconds. p95 is an estimate derived from histogram buckets, not an exact statement that "95% of requests took precisely this long." If your system uses **native histograms** or another metric type, adapt the query accordingly.

With multiple services, to compute p95 **per service**, retain that label when aggregating, e.g., `sum by (service, le)`. Never average per-group p95 values and treat the average as a global p95.

### 5.4. Logs and Traces to Explain Fluctuations

In Explore, choose Loki and search checkout logs:

~~~logql
{service="checkout"} |= "error"
~~~

This filters lines containing the text `error` (case-sensitive). If logs are JSON with a `level` field, you can query:

~~~logql
{service="checkout"} | json | level="error"
~~~

Verify log format, label names, and parsing pipelines before relying on them. Keep the time range narrow and stream selectors selective to avoid expensive log scans.

In Explore with Tempo, search traces by the service resource attribute when TraceQL is supported:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Find a trace generated around the p95 spike, inspect the span waterfall, and identify which downstream call or data query took the longest. Traces may be **sampled**, so not every request has a trace; a missing trace does not prove the request never happened.

## 6. Arranging the Dashboard in Investigation Order

Order panels by **the viewer's questions**, not by the order you built them. A suggested layout:

| Area | Panels | What the Viewer Learns |
|---|---|---|
| Row 1 — Detection | Current request rate, error rate, p95, data health status | Is anything abnormal right now? |
| Row 2 — Trends | Time series for traffic, 5xx rate, p95 | When did the problem start and does it correlate with load changes? |
| Row 3 — Breakdown | Broken down by service, instance, normalized endpoint, or status | Which slice is impacted? |
| Row 4 — Drill-down | Logs around the incident, links to traces, links to runbooks | What concrete evidence exists and what is the next action? |

Example scenario: at 10:15, checkout p95 rises while request rate stays nearly flat. The on-call checks the 5xx rate, filters logs in the same window, and opens a slow trace. If most time sits inside the payment API span, the next step is investigating the payment dependency rather than blindly adding compute to checkout.

To make the dashboard self-explanatory, add brief panel descriptions covering metric definitions, data sources, what counts as an "error," threshold meaning if used, and links to runbooks/owners.

## 7. Variables: One Dashboard for Many Services and Environments

Dashboards become hard to maintain if you clone them for every service. Add a `service` variable (and `env` if corresponding labels exist):

1. Open **Dashboard settings → Variables** (or the equivalent menu in your version).
2. Add a **Query** variable named `service` using the Prometheus data source.
3. In Prometheus query editors supporting label-value queries, choose label `service` from `http_requests_total`. In the classic query syntax of some versions, the expression is:

   ~~~text
   label_values(http_requests_total, service)
   ~~~

4. Set a sensible default with data and decide whether to enable Multi-value or All.
5. Switch panel matchers to regex matching when supporting multiple services:

   ~~~promql
   sum(rate(http_requests_total{service=~"$service"}[5m]))
   ~~~

6. If Loki uses an equivalent `service` label, filter with:

   ~~~logql
   {service=~"$service"} |= "error"
   ~~~

Filtering across both sources only works smoothly when labels and values are normalized. When **All** or multiple services are selected, `sum(...)` totals all selected services; use `sum by (service)(...)` if the goal is to **compare services individually**. For Prometheus, consider `$__rate_interval` instead of hardcoded `[5m]` after checking the scrape interval so zooming in and out behaves reliably.

**Never name or present a variable in a way that suggests it acts as a security boundary.** Who can query a data source must still be enforced through Grafana and backend permissions.

## 8. Transformations and Signal Correlation

### When Should You Use Transformations?

Prefer performing math in the data source whenever possible: PromQL for rates, sums, percentiles; LogQL for log filtering. Then use transformations to **present the output**:

- **Reduce:** turns a time series into a current or summary scalar for Stat/Table; always specify the reduction function.
- **Organize fields:** renames, hides, or reorders columns to make tables readable.
- **Join by field:** merges two result sets on a shared key like `service` when one unified table is genuinely needed; check for duplicate or missing keys.
- **Filter fields / rows:** removes irrelevant fields from the displayed output.

Transformations run on panel query outputs and can add processing overhead if queries return too many series. They never fix raw data or replace good metric and label design.

### Metrics → Logs → Traces: Investigation Path

1. From a spike on the p95 panel, open the query in **Explore** (where available) to preserve time context and inspect detailed series.
2. Switch to Loki with the matching service variable and time range; look for errors, timeouts, or correlation IDs.
3. If logs contain `trace_id`, configure a **derived field / trace link** on the Loki data source matching your log format to open the trace in Tempo. Field names, regexes, and target UIDs must match live data.
4. Inside the trace, inspect slow/erroring spans and request attributes to locate the affected dependency. If metrics emit **exemplars** carrying trace IDs, you can configure exemplar links straight to Tempo to shorten the lookup.

**Prerequisites:** sources must have data for the same window; timestamps must align; service name, environment, and trace ID must propagate accurately. Placing links between screens does not create data correlation if telemetry lacks shared identifiers.

Distinguish the link types clearly:

| Link Type | Purpose |
|---|---|
| **Panel/field data link** | Jump from a series, data point, or cell value to a context-aware URL or investigation screen |
| **Dashboard link** | Navigate to a system-level dashboard, dependency dashboard, or runbook |
| **Exemplar / trace link** | Open a specific trace directly from a metric sample carrying a trace ID |
| **Derived field from Loki** | Extract a trace ID from a log line to pivot to Tempo |

Test links using a request or log with a **real existing trace ID**; verify time range, variable passing, and destination access permissions.

## 9. Permissions, Governance, and Provisioning

A dashboard is only operationally effective when the right people can view it, the right people can edit it, and its configuration is reproducible.

**Permissions:** Separate view, edit, folder admin, and data source admin responsibilities according to org/team roles and your Grafana edition's features. Verify permissions at both **folder/dashboard** and **data source** levels; never rely on variables to hide sensitive data. Share snapshots or public links only when authorized to expose the displayed content.

**Configuration lifecycle:** During prototyping, building dashboards in the UI is fine; for production operations, export dashboard JSON to Git, review changes, and deploy repeatably via provisioning or suitable IaC tools. Keep endpoints, secrets, and environment-specific choices out of dashboard payloads whenever possible.

Example Grafana **provider** YAML provisioning dashboards from prepared JSON files:

~~~yaml
apiVersion: 1
providers:
  - name: observability-dashboards
    orgId: 1
    folder: Observability
    type: file
    disableDeletion: false
    editable: false
    options:
      path: /etc/grafana/provisioning/dashboards/json
~~~

This example illustrates structure and deployment paths; **actual dashboard JSON files** must exist where Grafana can read them via mounted folders/volumes. `editable: false` enforces file-managed dashboards. Teams must designate a clear **source of truth** (Git/files vs. UI) so someone editing in the UI does not mistakenly expect manual changes to survive the next provisioning sync.

Before granting access or releasing a dashboard version, validate data source UIDs/access, variables, links, and folder names across environments. Store credentials in dedicated secret mechanisms and never commit them to Git.

## 10. Testing a Dashboard with Realistic Scenarios

Do not stop at "the panel renders a line." Rehearse an incident and verify the dashboard leads to evidence:

| Check | How to Perform | Pass Criteria |
|---|---|---|
| Data source | Run `up` or a known populated query in Explore | Data source reachable, query returns sensible results |
| Metric semantics | Verify request rate, error rate, and p95 against instrumentation definitions | Units and math are accurate; No data states are understood |
| Time handling | View both a quiet period and a period with a known spike | No misinterpretation from timezone or time range |
| Variables | Select single service, multiple services, All (if enabled), switch environment | All panels update cleanly without unintended cross-env mixing |
| Drill-down | Pivot from a spike to logs and traces in the same context | Related data found, or missing prerequisites clearly documented |
| Permissions | Test with a view-only account and an authorized editor account | View/edit rights match intended boundaries |
| Performance | Expand time range from short to long; inspect query duration/cost | Dashboard remains usable without excessive series or slow queries |
| Reproducibility | Reload dashboard or deploy from provisioned config | Panels, data sources, variables, and links remain functional |

### Troubleshooting Errors in Order

| Symptom | Check First |
|---|---|
| **No data** | Time range, data source, metric/label names, scrape or log ingest status, permissions |
| **Unexpected numbers** | Is a counter wrapped in `rate()`, is the service filter accurate, are instances/replicas double-counted |
| **Implausible p95** | Classic histogram buckets, seconds vs. milliseconds, `le` label, observation window, sample distribution |
| **Error rate always empty** | Does denominator have traffic, do status label names and values match |
| **Slow dashboard** | Excessively wide query range, broad label selectors, high cardinality, too many panels/queries, heavy joins |
| **Logs → trace click fails** | Does trace ID exist and match format, sampling, derived field config, Tempo data source, permissions, time window |
| **Cannot save changes** | Folder/dashboard permissions, provisioning settings (`editable`), edit privileges |

Whenever metrics look suspicious, go back to the raw query in Explore and verify labels and raw data points before tweaking thresholds, chart styles, or transformations.

## 11. Learning Stages and Deliverables

| Stage | Learner Activity | Verification Deliverable |
|---|---|---|
| **1. Read signals** | Distinguish metrics, logs, traces; pick right data source; run `up` and an app query | Document investigation questions, data sources, and core labels |
| **2. First panel** | Create request-rate chart; set unit, description, and time range properly | One Time series panel with an explainable query |
| **3. Service dashboard** | Add error rate and p95; arrange overview → detail | Dashboard with at least three RED signals and clear layout logic |
| **4. Cross-signal investigation** | Add variables, test logs, traces, links, and transformations if needed | Ability to pivot from an anomaly to related logs/traces |
| **5. Operational readiness** | Verify permissions, performance, reproducibility, and document data limitations | Shareable dashboard within allowed scope with a verification checklist |

### Capstone Practice: Investigating "Slow Checkout"

**Scenario:** A team reports checkout responding slowly between 10:00 and 10:30, without yet knowing whether traffic spiked, errors climbed, or a dependency degraded.

**Deliverables:**

1. Build a `Checkout · Service health` dashboard with at least three panels for **request rate**, **5xx error rate**, and **p95 latency**. Explicitly document units and calculation windows on each panel.
2. Add a `service` variable and, if available, `env`. Demonstrate that switching variables updates queries without accidentally mixing environments.
3. Use Explore to compare metric trends against logs during the incident window. If trace IDs and Tempo exist, open at least one trace showing a slow span; if absent, specify exactly which instrumentation or pipeline piece is missing.
4. Add a practical link on the dashboard to Explore, a detail dashboard, or a runbook. Test the link with real data.
5. Write a short summary containing **observed symptoms**, **evidence**, **hypothesis**, and **next checks**, clearly separating proven facts from speculation.
6. Verify permissions for a read-only user and describe how to reproduce the dashboard via JSON/provisioning in an operational environment.

**Completion criteria:** Another engineer can open the dashboard, understand what each panel measures, switch service/time range, spot an anomaly, and follow at least one path from metrics into deeper diagnostic data. If log/trace telemetry is not yet deployed, the learner identifies the **missing integration requirements** rather than concluding there was no incident.

## 12. Principles to Carry into Later Lessons

- **Start from operational questions** before picking panels; a chart without an associated decision mostly adds noise.
- **Ensure data quality before visual polish.** Correct queries, consistent labels, clear units, and aligned time ranges establish trustworthiness.
- **Preserve drill-down paths.** Metrics tell you "something is off"; logs and traces supply the context explaining why.
- **Design for the next responder.** Titles, descriptions, links, and layout must be clear enough for someone else to use under incident pressure.
- **Maintain governance.** Access controls, a canonical config source, and post-change testing are part of a complete dashboard.

In advanced lessons, these foundations grow into multi-service dashboard design, query performance optimization, full cross-telemetry correlation, and reproducible Grafana deployments.
