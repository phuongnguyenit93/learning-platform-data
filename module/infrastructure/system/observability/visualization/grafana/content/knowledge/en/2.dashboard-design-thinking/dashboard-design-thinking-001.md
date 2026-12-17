# Identifying Viewers, Questions, and Decisions to Support

> **Chapter:** Dashboard Design Thinking  
> **Scope:** OBSERVABILITY_VISUALIZATION_GRAFANA — designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. The focus of this lesson is the mindset of identifying **who will view it**, **which questions they need to answer**, and **what decisions they will make** before choosing panels or writing queries.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish dashboards used for **monitoring**, **anomaly detection**, **incident investigation**, and **trend evaluation**, and identify who is responsible for taking action in each situation.
2. Turn vague requests such as "build a service performance dashboard" into a list of questions verifiable with observable signals.
3. Construct the chain **viewer → context → question → evidence → threshold or condition → decision → action**.
4. Choose metrics, logs, traces, and Grafana panel types based on the question; know when to pivot from a dashboard to Explore or link to a trace.
5. Define dashboard acceptance criteria based on speed of finding information, data reliability, and decision-making capability.

**Key takeaway:** A good dashboard is not measured by the number of charts. It is measured by whether the right person can determine status, understand impact, and choose the appropriate action based on evidence.

## 2. Why Start from the Viewer?

Grafana provides many tools: Time series, Stat, Table, and Heatmap panels, dashboard variables, transformations, data links, Explore, and connections to data sources. Those tools only answer "how to display." Before that, you must know "what to display for."

A dashboard with 30 panels on CPU, memory, traffic, logs, and traces can still fail if an on-call responder cannot quickly determine: **Are customers affected? When did the impact start? Which service should be checked first?**

Given the same system observability data, different groups need different perspectives:

| Viewer | When used | Priority questions | Decisions supported |
|---|---|---|---|
| SRE / on-call | In the first few minutes after an alert | Is there a real incident? What is the impact and fault domain? | Confirm incident, triage severity, escalate/page support, roll back per runbook |
| Backend developer | When isolating and fixing bugs | Which endpoint, version, dependency, or request path is abnormal? | Pick a hypothesis, open logs/traces, identify the component to fix |
| Platform / infrastructure engineer | When checking resources | Is the bottleneck in CPU, memory, queues, connections, or infrastructure limits? | Adjust resources, check autoscaling, resolve bottlenecks |
| Tech lead / service owner | In service quality reviews | Is the SLO threatened? What is the trend across releases? | Prioritize reliability improvements, allocate remediation time |
| Product / business operations | During an outage | Which user features are affected and how many users? | Communicate impact, coordinate customer handling |

Not everyone needs access to detailed logs or all infrastructure parameters. **One dashboard for all audiences** often buries critical information amid metrics that only a small group understands and uses.

### 2.1. Interviewing Viewers with a Concrete Scenario

Instead of asking "Which metrics do you want to see?", ask:

- **Role and responsibility:** When you see red, what are you authorized to decide? Who executes the next action?
- **Triggering situation:** Do you open the dashboard because of an alert, during a deployment, or for periodic reporting?
- **Time to decision:** Do you need to distinguish status in 30 seconds, 5 minutes, or over a one-week trend?
- **Unit of impact:** Are you responsible for one service, one product, multiple clusters, or individual tenants?
- **Pre-action question:** What needs to be checked to avoid a mistaken rollback or scaling the wrong resource?
- **Next step:** After seeing an abnormal signal, do you need to open a runbook, Explore, logs, traces, a ticket, or a related dashboard?

For example, when an on-call engineer says "I need to see API errors right away," clarify whether that means **error request ratio**, **error request count**, **error rate by endpoint**, or **a sample error log**. Each answers a different question and leads to a different action.

### 2.2. Distinguishing Four Purposes

| Purpose | Typical question | Typical time range | Appropriate format |
|---|---|---|---|
| Health monitoring | Is the service currently serving requests normally? | Near real-time | Contextual status Stat, key Time series |
| Change detection | When did errors or latency start increasing? | Minutes to hours | Time series with trends, deployment annotations |
| Root-cause investigation | Which service, route, version, and trace are involved? | Around the incident time | Breakdowns, Tables, links to Explore/Loki/Tempo |
| Long-term evaluation | Are reliability, performance, and capacity improving or degrading? | Days to months | Trends, distributions, comparison tables against targets |

A single panel should not be overloaded with all four purposes. For example, a current p95 latency number helps identify status, but is insufficient to determine when errors began or which request group is affected.

## 3. Turning a Question into an Actionable Decision

Propose a **decision contract** for each critical question:

> **When** [situation occurs], **[role]** needs to know **[question]** over **[time range/scope]**, using **[evidence]** compared against **[baseline or condition]**, in order to **[decision/action]**; if data is missing, then **[verification step]**.

Example:

> When the HTTP error rate alert fires, the on-call engineer needs to know the 5xx error rate of the checkout service in production, over a 5-minute window and by region, compared against traffic and normal baseline, to decide whether to declare an incident and investigate the recently deployed version. If no recent metrics exist, they need to check telemetry collection status first.

### 3.1. Question → Evidence → Action Matrix

Example for a checkout service; the numbers and thresholds below are **illustrative assumptions**, not universal thresholds for every system.

| Question | Evidence and analysis approach | Decision or action |
|---|---|---|
| Are customers affected? | 5xx rate, requests/s, business success rate; viewed over the same time frame | Confirm impact, estimate severity |
| When did the impact start? | Error rate and p95 latency charts over time; deploy markers | Select investigation window, check concurrent changes |
| Is it concentrated in one region or version? | Breakdown by region and version; check request volume per group | Narrow scope, consider traffic shifting/rollback |
| Where do errors originate? | Structured logs, error codes, dependencies, traces of failed/slow requests | Choose hypothesis to verify and owner |
| Is this resource exhaustion? | Queues, CPU, throttling, connections, saturation, worker limits | Investigate or adjust capacity per runbook |
| Did the mitigation work? | Before/after comparison on the same SLIs; monitor latency and errors | Maintain, revert, or escalate remediation |

**Important point:** "CPU 80%" is merely an observation. "Sustained 80% CPU, rising queue depth, rising p95 latency, and the service hitting worker limits" is evidence that can support investigating resource saturation. Thresholds must be tied to application characteristics, service targets, and historical data.

### 3.2. Three Layers of an Operational Question

1. **Status:** Is something abnormal, and are users or SLOs affected?
2. **Scope:** Where is the impact, since when, which cohort, and how severe?
3. **Action:** What evidence helps pick the first remediation step, and how is success verified?

An on-call dashboard should prioritize layer 1 at the top, layer 2 immediately below, and layer 3 via detailed information and investigation links. A service owner dashboard can put SLO trends, error budget, and week-over-week changes at the top instead of per-request logs.

## 4. Matching Signals to Questions

In observability, **metrics** describe magnitude and trends, **logs** provide event context, and **traces** describe a request's journey across components. Grafana can bring these signals into a single investigation workflow when they are collected and carry appropriate correlation identifiers.

| Question to answer | Suggested data source | Representation or navigation | Limitations to remember |
|---|---|---|---|
| Is the error request rate increasing? | Metrics from Prometheus or compatible source | Time series for error rate and request count | A high ratio on 2 requests differs from 2% across millions of requests |
| Is p95 latency degrading? | Histogram metrics | p95 time series with unit and interval | p95 does not tell why a specific request was slow |
| Which endpoint errors the most? | Metric with route label or structured logs | Table / breakdown by route | Overly granular route labels can inflate cardinality |
| What message do errors contain? | Logs from Loki or compatible source | Explore, log panel, or data links | Text logs may lack context, contain sensitive data, or omit requests |
| Which service slowed down the request? | Distributed traces from Tempo or compatible source | Open trace and spans from dashboard/Explore | Without instrumentation or with sampling, traces may not represent all traffic |
| Does a change coincide with the anomaly? | Metrics + deployment annotations | Overlay deployment timestamps onto trends | Coincidence in time does not prove causality |

### 4.1. Start with Service Signals, Not Just Host Signals

A practical starter set of questions is **traffic, errors, latency, saturation**:

- **Traffic:** How many requests/s or transactions/s are arriving? Is there a sudden drop?
- **Errors:** How many and what percentage of requests fail? Does the definition of "failure" include business errors?
- **Latency:** How long does it take to respond? Are p50, p95, or p99 aligned with user experience?
- **Saturation:** Which resource or queue is near its limit, and does it correlate with service degradation?

Use agreed-upon SLIs/SLOs if available. An **SLI** is a quality measurement, such as successful request ratio; an **SLO** is the quality target over a predefined time window. If no SLO exists yet, do not turn an arbitrary display threshold into a "service commitment."

Infrastructure signals like CPU or memory remain essential during investigation, but generally should not replace the user-impact view in the top row of a service dashboard.

### 4.2. PromQL Examples to Clarify Questions

Suppose Prometheus has **illustrative** metrics with labels **service**, **env**, **status_code**, and a latency histogram metric **http_request_duration_seconds_bucket**. Actual names must be verified against the system's instrumentation.

**Requests per second for checkout in production:**

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

**HTTP 5xx ratio over total requests, in the same 5-minute window:**

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod", status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

This yields a ratio in **0–1** when traffic is present. Configure the panel's display unit consistently with that ratio, such as percent (0.0–1.0), or multiply by 100 and select percent (0–100). **When the denominator is 0, display and explain the no-traffic/no-data state appropriately** rather than silently turning the result into 0% errors.

**p95 latency in seconds from a classic histogram:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", env="prod"
    }[5m])
  )
)
~~~

This query assumes the metric uses a **classic histogram** with buckets labeled **le**; native histograms or other metric types are queried differently. The panel must use the **seconds** unit or transform data and units consistently. To compare by region, preserve the **region** label when aggregating buckets and ensure every group has enough samples.

Before placing a query on a dashboard, validate it in **Explore**: confirm that values appear, labels exist, the time range fits, and the result matches business semantics. A syntactically valid query can still answer the **wrong question** if the wrong metric or aggregation is chosen.

### 4.3. Using Logs and Traces to Pivot from Detection to Investigation

Example LogQL query for Loki, assuming the log stream has labels **service_name** and **env**, and JSON log content has a **level** field:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

This query searches for error logs; actual labels and fields may differ. Use logs to inspect error messages, correlation IDs, and involved dependencies, then cross-check the same time window on metrics.

If the system writes traces to Tempo, an illustrative TraceQL query to find checkout traces longer than 500 ms:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Traces show the request path and slow/errored spans. From a metrics dashboard, you can use **data links**, **exemplars**, or appropriate correlation links to open Explore, logs, or traces. That depends on data source configuration and consistent propagation of linking fields such as **trace_id**. **Simply creating panels does not automatically provide metrics–logs–traces correlation.**

### 4.4. Map Data Quality Before Promising an Answer

For each question, check:

- **Definition:** Does a "success" request mean HTTP 2xx or a completed transaction? Do retries double-count?
- **Coverage:** Do metrics cover all services, regions, clusters, gateways, and dependencies mentioned?
- **Freshness:** Does data lag behind wall-clock time? Could missing telemetry be mistaken for a healthy service?
- **Identity labels:** Are service, env, region, and version consistent across Prometheus, Loki, and Tempo?
- **Retention and sampling:** Do dropped logs, trace sampling, or retention limit the certainty of conclusions?
- **Query cost:** Splitting by user ID, request ID, or URLs with dynamic parameters can cause high cardinality and slow down dashboards.

Explicitly document data gaps in the design. An empty panel due to zero requests, a broken query, and a broken collection pipeline are three situations requiring different handling.

## 5. Designing Reading Order Along the Decision Flow

Readers typically scan top to bottom. Place evidence that resolves the most urgent question at the top of the page, then progress to detailed evidence.

Example layout for **Checkout — Operational Overview**:

~~~text
┌───────────────────────────────────────────────────────────────────┐
│ TITLE: Checkout | Env: prod | Region: All | 1h | Last refresh     │
├───────────────────────────────────────────────────────────────────┤
│ [RPS]   [5xx %]   [p95 latency]   [SLI/SLO if any]  [Data health] │
├───────────────────────────────────────────────────────────────────┤
│ Errors & Traffic over time          │ p95 latency over time       │
├───────────────────────────────────────────────────────────────────┤
│ 5xx by region / version             │ Deployment annotations      │
├───────────────────────────────────────────────────────────────────┤
│ Affected routes / top errors        │ Saturation & dependencies   │
├───────────────────────────────────────────────────────────────────┤
│ Open Explore logs | Open traces | Runbook | Dependency dashboard  │
└───────────────────────────────────────────────────────────────────┘
~~~

**Rationale for choices:**

1. **Title and scope:** Viewers must immediately see service, environment, region, time range, and freshness. A "checkout" dashboard that does not distinguish staging from production easily leads to wrong decisions.
2. **Priority metric row:** Answers "is there impact?" before looking at causes. Pair RPS with errors to provide denominator/context; show telemetry health separately.
3. **Time charts:** Show when it started and whether the change persists. When comparing before/after, keep the calculation window consistent.
4. **Label breakdowns:** Narrow down region, version, and route after confirming a problem exists. Only use standardized labels with sufficient traffic.
5. **Navigation:** Pivot to Explore logs/traces or runbooks while preserving time and scope context when configuration allows.

Do not stack dozens of charts at the top of the page just because "the metrics exist." Each panel should have a title describing the question or meaning, e.g., **"5xx rate by region (5m)"** is clearer than **"Errors"**.

### 5.1. Choosing Panel Types by Question

| Question | Appropriate Grafana option | How to avoid misinterpretation |
|---|---|---|
| Current value or total in window | Stat / Gauge when thresholds are genuinely meaningful | Specify unit, calculation window, formula, and thresholds |
| When did the signal change? | Time series | Keep color conventions fixed, show sufficient before-and-after data |
| Which group is causing impact? | Table, Bar chart, or grouped Time series | Show both count and ratio, avoid too many series |
| What is the latency distribution? | Heatmap or appropriate histogram | Do not treat a single p95 line as the full distribution |
| Which logs are relevant? | Logs/Explore or data link | Preserve timestamp, labels, and trace_id if present |
| Which spans did the request traverse? | Trace view via Tempo/Explore | Verify the trace matches the right environment and timestamp |

**Transformations** in Grafana can join, rename, calculate, or sort fields to make data easier to read. However, transformations cannot fix flawed metric definitions or invalid aggregations. If series are summed incorrectly, fix the query first.

### 5.2. Variables Must Serve Decision-Making

Usually useful: **environment → service → region → version**, depending on actual scope. Each variable needs:

- A safe, meaningful default, e.g., **prod** if the dashboard is for production.
- A clear name and scope; use "All" only when system-wide aggregation genuinely makes sense.
- No panel misinterpretation from mixing incompatible units, services, or labels.
- No overly expensive queries when a selection generates thousands of time series.
- When needed, preserve filters and time range in links to investigation dashboards.

For a leadership view, only service and time selection may be needed. For an on-call dashboard, region/version filters can be critical. Number of variables is not a measure of quality.

### 5.3. Thresholds, Colors, and "No data"

Thresholds should lead to **action** and document their origin: SLOs, infrastructure limits, approved alerts, or verified baselines. A red Stat panel without clear thresholds and a linked runbook creates ambiguous alarm.

Distinguish at least four states: **normal**, **abnormal**, **no traffic**, and **missing/delayed data**. Never let a failing query or missing series turn into a fake zero. Do not rely on color alone: add labels, units, legends, and text that support color-vision-deficient viewers.

## 6. Practical Scenario: Design First, Place Panels Later

### 6.1. Context

The **checkout** service receives requests from the storefront app. Assumed existing sources:

- **Prometheus:** request counts, HTTP status, and request duration histogram by service/env/region/version.
- **Loki:** JSON application logs with level, service, env, and trace_id.
- **Tempo:** distributed traces with resource service name; trace_id injection into logs is set up.
- **Grafana:** these data sources are configured and on-call engineers have appropriate read permissions.

**Hypothetical scenario:** at 14:30, an alert reports that checkout 5xx rate in production exceeded the 2% operational threshold over a 5-minute window. The team just deployed a new version at 14:20. That is enough information to start investigating, **not enough to conclude the deploy caused the errors**.

### 6.2. From Alert to the First Three Decisions

| Responsible role | Question and analysis window | Priority signals | Next decision |
|---|---|---|---|
| On-call | Are errors real and is traffic large enough? View 14:10–14:40, 5m rate window | RPS, 5xx ratio/count, freshness | Confirm incident and assess impact severity |
| On-call + developer | Are errors concentrated in a region, version, or endpoint? | Errors by label, p95 latency, deployment annotation | Narrow hypothesis; consider rollback per runbook if evidence and conditions are met |
| Developer / platform | Which component generates the errors? | Structured error logs, slow/errored traces, saturation and dependencies | Choose remediation, verify recovery after change |

Reasoning workflow:

~~~mermaid
flowchart TD
    A["Alert: 5xx rising"] --> B{"Are metrics fresh and traffic sufficient to interpret?"}
    B -->|No| C["Check telemetry, query, and scope"]
    B -->|Yes| D["Measure impact, onset time, and scope"]
    D --> E{"Concentrated by version/region after deploy?"}
    E -->|Yes| F["Compare affected/unaffected groups; inspect logs/traces"]
    E -->|No| G["Check routes, dependencies, saturation, and logs/traces"]
    F --> H["Evaluate hypotheses with runbook"]
    G --> H
    H --> I["Execute action per authorization and procedure"]
    I --> J{"Did SLIs recover over the same scope?"}
    J -->|Not yet| H
    J -->|Yes| K["Continue monitoring and record evidence"]
~~~

These checks can run in parallel when multiple responders are on duty. The dashboard should clarify the path rather than forcing every investigation down a single hypothesis.

### 6.3. Describing Panels via the Decision Contract

**Panel 1 — "Checkout 5xx rate (5m)"**

- **Audience:** on-call.
- **Answers:** Are error requests a significant share, and when did they start?
- **Evidence:** 5xx/total ratio plotted as Time series; paired with RPS and absolute error count.
- **Decision:** confirm impact and select window/cohort for isolation.
- **Limitations:** low traffic causes wild ratio swings; stale metrics must not render as healthy.

**Panel 2 — "5xx by region and version"**

- **Audience:** on-call and developer.
- **Answers:** Did errors spike in the new version or a specific region?
- **Evidence:** error ratio alongside request count per group, synchronized time range.
- **Decision:** prioritize inspecting deployment, routing, or dependencies of the affected group.
- **Limitations:** missing version labels or skewed request distribution make comparisons unfair.

**Panel 3 — "Open error evidence"**

- **Audience:** developer.
- **Answers:** Which components do failing/slow requests pass through?
- **Evidence:** data link to Loki Explore filtered by service/env/time, and Tempo trace via trace_id when present.
- **Decision:** choose testable root cause and fix.
- **Limitations:** trace sampling, missing log fields, or data source permissions can leave evidence incomplete.

**Panel 4 — "After mitigation"**

- **Audience:** on-call / service owner.
- **Answers:** Did the mitigation improve service quality?
- **Evidence:** same RPS, errors, and p95 metrics before/after; change marker annotations.
- **Decision:** keep the change, revert, or continue remediation.
- **Limitations:** a few dipping data points are insufficient to declare long-term stability.

### 6.4. Checking Counterexamples

- **5xx jumps from 0% to 50%, RPS near 0:** do not conclude "half of customers are failing" if there were only 2 requests. Sample size and actual impact are required.
- **RPS equals 0 and errors equal 0:** the service may have stopped receiving traffic; do not conclude it is healthy.
- **p95 rises while 5xx stays flat:** user experience may still be degraded; check saturation and slow requests.
- **A deployment coincides with error onset:** establishes temporal correlation, not causation; cross-check versions, logs, traces, and other changes.
- **Prometheus normal, Loki empty:** logs may be dropped or filtered incorrectly; do not treat "no error logs seen" as proof of zero errors.

## 7. Short Specification Template Before Opening Grafana

Use this template for each dashboard. This is a **design sheet for discussion**, not a provisioning config.

| Field | Example filled for Checkout Operational Overview |
|---|---|
| Dashboard title | Checkout — Operational Overview |
| Primary / secondary viewer | SRE on-call / backend developer |
| Triggering scenario | 5xx alert, high latency, production deployment |
| Scope | checkout, production; region and version filters |
| Default time range | Last 1 hour; can narrow to incident window |
| Priority question #1 | Is there real request impact, and how large? |
| Question #2 | When did it start, and which cohort is concentrated? |
| Question #3 | Which logs, traces, or dependencies need inspection? |
| Decision | Confirm incident; isolate; pick mitigation; verify recovery |
| Agreed SLIs/thresholds | HTTP 5xx and p95 per service definition; SLO if established |
| Data and limits | Prometheus request histogram; Loki JSON logs; sampled Tempo traces |
| Navigation | Explore logs, traces, runbook, dependency dashboard |
| Access permissions | Viewer for viewers; restricted Editor for maintainers; verify data source permissions |
| Acceptance criteria | Answers priority questions on test data; panels do not equate No data with 0; links open in right scope |

If a row in the specification cannot be filled in, that is a signal to clarify requirements or instrumentation quality **before** investing in building panels.

### 7.1. Additional Questions When One Dashboard Serves Multiple Groups

If both SREs and management want a single dashboard, ask whether they share the same **viewing frequency**, **time context**, and **decisions**. When differences are large, consider two linked dashboards:

- **Operational overview:** freshness, errors, traffic, latency, breakdowns, investigation navigation.
- **Service reliability review:** SLO attainment rate, long-term trends, degradation events, improvement priorities.

The dashboards can reuse queries, SLI definitions, and data sources while varying layout and depth. The key is avoiding placing long-term context above immediate incident-response questions.

## 8. Clarifying Access Permissions and Design Lifecycle

Viewers are defined not only by job role but also by **data viewing permissions**. In Grafana, organization, folder, dashboard, and data source permissions can affect what users can access. Specific RBAC capabilities also depend on Grafana edition and deployment setup.

Before finalizing the design:

1. Define who **views**, who **edits**, and who **owns** metric definitions and fixes when the dashboard breaks.
2. Ensure dashboards and links only point to sources viewers are permitted to access. Never expose sensitive content, secrets, or personal data in panels or logs.
3. Establish naming conventions, tags, folders, panel descriptions, and maintainers so newcomers know which dashboard to use.
4. If using **provisioning** or dashboard-as-code, store data source and dashboard definitions under the team's change management; test variables, links, and permissions after deployment.
5. Document changes affecting SLI semantics, filters, histograms, naming, and thresholds; an old dashboard can "still run" while answering the wrong question after telemetry schemas change.

Dashboards have a lifecycle. Questions and decision authority evolve as architecture, SLOs, or response procedures change. Dashboard owners should periodically verify that panels still support real decisions.

## 9. Validating with Users and Test Data

Do not merely check "does the panel draw a graph." Ask the actual target role to walk through a representative scenario, using historical data or a simulated environment.

**Suggested validation scenario:** "At 14:30, a 5xx alert spiked after a deploy. Determine whether there is real impact, which region spiked, what to investigate first, and how to verify after mitigation."

Observe and record:

| Criterion | Passing evidence |
|---|---|
| Finds the right page and context | Viewer immediately sees service, env, time range, refresh, and data source |
| Answers the impact question | Distinguishes ratio, error count, traffic, and missing-data state |
| Isolates the abnormal cohort | Can select region/version/route without losing time context |
| Continues into investigation | Data links, Explore, logs/traces, and runbooks open for the right target |
| Interprets values correctly | Units, rate window, percent scale, SLI/thresholds, and legends are clear |
| Takes grounded action | Viewer states the evidence, confidence level, and next step |
| Sustainable dashboard | Has owner, metric definitions, view permissions, and config update path |

Record task completion time and clarifying questions needed to assess usability, but **do not use an arbitrary speed benchmark as an absolute standard**. A deep-investigation dashboard takes longer to read than a health-check screen. What needs improvement are unproductive searches and decisions based on misread numbers.

### 9.1. Readiness Checklist Before Declaring a Dashboard Ready

- [ ] Primary viewer and decision responsibilities are explicitly documented.
- [ ] Every key row or panel maps to a question, evidence, and action.
- [ ] Metrics, units, calculation intervals, thresholds, and scope have verifiable definitions.
- [ ] Traffic/sample counts help interpret ratios and percentiles accurately.
- [ ] **No data**, missing telemetry, zero traffic, and real errors are distinguished.
- [ ] Variables, transformations, links, and drill-downs preserve the right context.
- [ ] Logs/traces are linked where identifiers and permissions allow.
- [ ] Panels do not expose sensitive data or generate excessively heavy queries.
- [ ] The target role tested a scenario and knows the next step upon seeing anomalies.
- [ ] An owner and update plan exist for when metrics, labels, SLOs, or architecture change.

## 10. Practice Exercises

**Exercise A — Turn a Vague Request into Questions**

Initial request: "Build a Kafka dashboard for the operations team."

Identify: primary viewer, when the dashboard is opened, three critical questions, evidence to collect, decisions after observing, and what data needs clarification.

One approach: on-call platform engineers care about **whether consumer lag is rising and sustained**, **which topic/consumer group is affected**, and **whether backlog is draining faster than it is accumulating**. From there, select lag, throughput, consumer health metrics, and log links. Know who is authorized to scale consumers or intervene on consumer groups. Do not hardcode a single threshold across all topics.

**Exercise B — Critique a Dashboard**

A dashboard has 24 CPU/memory/network panels across all nodes, with no service, error rate, traffic, or log links. Its stated goal is "help on-call resolve checkout errors faster."

Answer:

1. Which three operational questions can the dashboard not yet answer?
2. Which two panels should be placed at the top and why?
3. What minimal filter variables or identifiers are needed to avoid confusing environments/services?
4. What reasoning risk does a viewer face in the case of "low CPU yet checkout is erroring"?
5. What data or links should be added to trace failing requests?

**Evaluation hints:** a strong answer puts user impact and traffic first; explains why infrastructure signals alone are insufficient; clarifies service/env/region/version and pivots to logs/traces when correlated; and states concrete decisions after reviewing evidence.

## 11. Design Mistakes to Avoid

| Common mistake | Consequence | Fix |
|---|---|---|
| Copying a template dashboard with no goal | Many panels that support no decisions | Write three critical questions and order panels accordingly |
| Mixing executive and engineering audiences on one dense screen | Both groups struggle to find needed data | Split views and link between dashboards |
| Showing only percentages without sample counts | Misjudging impact severity | Place ratios alongside counts and traffic |
| Picking arbitrary default thresholds | False red alarms or missed impact | Use validated SLOs/runbooks/baselines |
| Treating the dashboard as the sole root-cause tool | Stopping at charts without detailed evidence | Design paths to Explore, logs, and traces |
| Aggregating all regions/routes/versions without breakdown | Unable to scope the problem | Use controlled breakdowns and variables |
| Treating missing data as healthy | Missing telemetry pipeline failures | Separate lost/delayed data, zero traffic, and real errors |
| Ambiguous panel titles, units, or intervals | Users misread or miscompare | State question, window, units, and aggregation |
| No dashboard owner | Metrics go stale after system changes | Assign an owner and update/provisioning process |

## 12. Key Takeaways

Dashboard design thinking starts with **the person responsible for making a decision in a concrete situation**. From there, you define questions, clarify data definitions, select signals, and design panels. Grafana shines at connecting Prometheus, Loki, Tempo, and other sources so viewers move from **spotting an anomaly** to **isolating scope, investigating, and verifying action effectiveness**.

Before adding any panel, complete the sentence: **"Which question does this panel help whom answer, and what will they do differently after seeing it?"** If you cannot answer yet, clarify the requirement instead of adding more charts.
