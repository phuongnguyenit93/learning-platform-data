# The Role of Dashboards in System Observability and Incident Investigation

## Learning Objectives

After this lesson, learners will be able to:

- Explain which questions a Grafana dashboard helps answer in monitoring and incident investigation, as well as its limitations.
- Distinguish how metrics, logs, and traces are used when detecting anomalies, scoping impact, and verifying hypotheses.
- Propose a dashboard layout for system operations, selecting appropriate panels, time ranges, filter variables, and investigation paths.
- Follow a sample investigation workflow from an anomalous signal on a dashboard to raw data in Explore.

## 1. Where Do Dashboards Fit in System Observability?

**System observability** is the ability to understand a system's internal state and behavior through the signals it emits. In a distributed application, a server being up does not mean users are completing actions successfully. We need to know request volume, response times, errors, resource usage, and the path of each request across services.

Grafana provides an interface to **query, correlate context, and visualize** those signals. A **dashboard** is a collection of panels organized around shared operational questions, such as:

- Is the service meeting user-facing quality targets?
- When did the error rate and latency change, and in which environment or version?
- Is the anomaly system-wide or isolated to one service, endpoint, or region?
- Does this change coincide with a deployment, a traffic surge, or resource saturation?

A dashboard **is not where all observability data is stored**. Grafana typically queries configured sources—such as Prometheus for metrics, Loki for logs, and Tempo for traces. The value of a dashboard lies in placing query results side by side, maintaining a shared time context, and showing operators how behavior changes over time.

| Signal | Questions Answered Best | Example Data Sources | Role in Investigation |
| --- | --- | --- | --- |
| **Metrics** | *How much? Since when did it rise or fall?* | Prometheus or compatible metrics sources | Identifying trends, impact magnitude, error rates, latency, load, and resources |
| **Logs** | *What specific events and errors did the application record?* | Loki or compatible logging systems | Finding error messages, error codes, deployment details, timeouts, and event context |
| **Traces** | *Which components did a request traverse, and which step was slow or failed?* | Tempo or compatible tracing backends | Inspecting spans and inter-service dependencies within a single request |

The three signals complement each other. Metrics can show rising latency but usually do not explain the exact cause. Logs hold local details, whereas traces reveal request flow across multiple services. To correlate them effectively, the system must propagate consistent attributes such as service name, environment, version, error labels, and trace IDs.

~~~mermaid
flowchart LR
    P[Prometheus: metrics] --> D[Grafana Dashboard]
    L[Loki: logs] --> D
    T[Tempo: traces] --> D
    D --> O[Detect and scope]
    O --> E[Explore and correlate data]
    E --> H[Verify hypothesis]
    H --> A[Remediate and confirm recovery]
~~~

The diagram depicts a typical investigation flow; it does not mean a dashboard automatically discovers root causes. Links from metrics to logs or traces must be configured and require the corresponding data fields.

## 2. How Do Dashboards Contribute Across the Incident Lifecycle?

### 2.1. Anomaly Detection and Severity Assessment

In operations, a dashboard is where you observe the **progression** of critical indicators: request rate, error rate, latency, and resource saturation. A latency spike lasting a few seconds has a different meaning than elevated latency sustained for 30 minutes. Viewing time series helps distinguish transient blips from persistent trends.

Dashboards are also valuable after an alert fires: opening the right time window and seeing related metrics helps the on-call engineer quickly assess impact. However, **having a dashboard open on a screen does not automatically generate alerts**. Proactive incident detection requires configuring alert rules, notification policies, and appropriate response workflows.

### 2.2. Scoping Impact

Suppose the HTTP 5xx rate of the payment service spikes. An aggregated system-wide panel only tells you *something is wrong*. Meaningful breakdowns help answer the next questions:

- Is the increase occurring in the payment service itself or in an upstream caller?
- Does it affect only one endpoint, one cluster, one region, or a newly deployed version?
- Did the error rate rise alongside traffic, latency, or CPU/memory utilization?

**Dashboard variables** (filter variables) such as environment, cluster, namespace, service, and instance let you reuse the same dashboard across scopes. Panels should apply filters consistently to avoid accidentally comparing data from different environments.

### 2.3. Forming and Verifying Hypotheses

A good dashboard does more than color-code metric tiles. It places operationally related charts close together, helping investigators form hypotheses: *latency increased due to resource saturation*, *errors spiked after a deployment*, or *a downstream dependency is timing out*.

A hypothesis must be **verified with detailed data**. For example, two curves rising together after 14:00 only show temporal correlation; they do not prove causality. When you need to read specific logs, inspect spans, or write ad-hoc queries to check a subset of data, switch to **Grafana Explore**.

### 2.4. Coordinating Response and Confirming Recovery

A dashboard also serves as a shared picture for on-call operators, application teams, and incident commanders to communicate using the same numbers. Sharing the time range, filter variables, panel names, and inflection points helps avoid subjective guesses.

After applying a remediation, watch the dashboard to confirm errors, latency, traffic, and resource usage return to healthy levels. Observe long enough and verify against service targets; a panel turning green for a moment is not enough to prove the system has stabilized.

## 3. Which Signals Should Be Placed on a Dashboard?

No single layout fits every system. Start from the questions of the dashboard's audience, then choose the signals and panels that answer them.

### 3.1. Focus on Service Quality

For request-serving workloads, the **RED** method is a practical starting point:

| RED Metric | Meaning | Suggested Panel | What to Check |
| --- | --- | --- | --- |
| **Rate** | Requests processed per unit of time | Time series, requests/second | Is there an unusual surge or drop in traffic? |
| **Errors** | Rate or count of failed requests | Time series, `%` rate and error count | Which endpoints, versions, or client groups are seeing errors? |
| **Duration** | Distribution of response times | Time series with p50, p95, p99 | Is latency high for most requests or mainly in the slowest tail? |

For a broader perspective, you can use the **Four Golden Signals**: latency, traffic, errors, and saturation. For infrastructure resources, the **USE** method—utilization, saturation, and errors—helps identify CPU, memory, queue, connection, or I/O bottlenecks.

If the service has an **SLO** (Service Level Objective), display the good-request ratio based on the defined criteria, SLI trend, and error budget burn. SLOs must reflect user experience; low CPU does not equate to a high transaction success rate.

### 3.2. Choosing Appropriate Visualizations

- **Time series** to compare trends, state transitions, and time-correlated signals.
- **Stat** to view a single key summary value over the selected time range, such as the error rate over the last 5 minutes.
- **Table** to list top erroring endpoints, high-latency services, unhealthy instances, or label groups.
- **Logs panel** (if supported by the data source and visualization) to inspect related records; more flexible filtering and deep-dives are typically done in Explore.

Set the proper **unit** for every panel: requests/second, %, milliseconds, bytes, CPU cores, and so on. A latency line without units or two axes with misleading scales can lead to wrong conclusions.

Avoid displaying only mean latency. For instance, if most requests finish in 100 ms while a small subset takes several seconds, the average can mask a poor user experience. Percentiles such as p95/p99 help expose the tail of the distribution, provided the collection and percentile calculation method are valid.

### 3.3. Organizing in Decision-Making Order

A dashboard for the **checkout** service might follow this layout:

| Section | Content | Operational Question |
| --- | --- | --- |
| **Health Overview** | SLI/SLO, requests per second, error rate, p95, related alert count | Are users being impacted? |
| **Service Performance** | Rate, errors, duration broken down by endpoint, method, status, or version | Where is the anomaly concentrated? |
| **Resources and Dependencies** | CPU, memory, connections, queues, duration of calls to databases/external APIs | Is there resource saturation or a slow dependency? |
| **Deep Investigation** | Deployment markers, links to logs, traces, and dependency dashboards | What evidence helps verify the hypothesis? |

Panels at the top should answer the most urgent questions during an incident. More granular data can sit below or on a separate drill-down dashboard to prevent overloading the primary screen.

## 4. Grafana Capabilities That Speed Up Investigation

**Time range and data refresh.** Use the time picker to select a window matching the incident; you can start with the last 1 hour and zoom in around the anomaly. Keep display timezone in mind when cross-referencing deployment times, logs, and incident reports. Refresh frequency should match data collection cadence and query cost.

**Variables.** Configure variables for environment, cluster, service, or namespace and use them consistently across panels. When supporting *All* or multi-value selection, filter syntax in queries must match Grafana's variable interpolation mode. Avoid building variables from attributes with extremely high cardinality such as user IDs or trace IDs.

**Annotations.** Mark deployment events, configuration changes, or operational milestones to give viewers extra context. An annotation near an error spike is an investigation lead, not proof of causation.

**Data links, dashboard links, and correlations.** Configure links from a panel or data field to another dashboard, Explore, or corresponding logs/traces. When metrics carry exemplars with trace IDs and links are properly configured, investigators can jump from a metric point to a sample trace. Actual functionality depends on the data source, labels, support level, and user permissions.

**Transformations.** Use transformations to sort, join, or reshape query results for display. Document how data is transformed so post-query calculations do not mislead viewers about the underlying metric definition.

**Permissions and provisioning.** Dashboards are shared operational assets that require appropriate view/edit permissions; access to underlying data sources must also be controlled. Across multiple environments, dashboards and data sources can be provisioned from version-controlled configuration for consistent reproduction, review, and deployment. Be aware that provisioned dashboards may be overwritten by deployment configurations depending on how they are managed.

## 5. Example Queries for an Error-Investigation Dashboard

Suppose an e-commerce system emits HTTP metrics to Prometheus, JSON logs to Loki, and distributed traces to Tempo. When the checkout dashboard shows an elevated error rate, we can use the illustrative queries below.

> **Note:** The metric, label, and attribute names below are examples. They **do not exist by default** in every application. Verify actual labels, instrumentation conventions, and data source settings before using them. These queries are for learning purposes and do not replace alert rules or SLOs for a specific production system.

### 5.1. PromQL: Traffic and Error Rate

Requests per second over a 5-minute window:

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

HTTP 5xx error rate as a percentage:

~~~promql
100 *
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Here, **rate** converts a counter into per-second average increase; **sum** aggregates the service's series; the status matcher selects HTTP 5xx codes. If traffic is 0, the division has no meaningful error rate: the panel should handle *No data/NaN* explicitly rather than interpreting it as a healthy system. If the application uses the label **status_code** instead of **status**, update the matcher to match the real data.

### 5.2. PromQL: p95 Latency

If the service exports a **classic histogram** with bucket series for HTTP handling duration, an illustrative p95 query is:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

This query estimates p95 from the buckets; **le** is the bucket boundary label that must be preserved during aggregation. The result is in seconds if the metric is measured in seconds; you can switch the panel display unit to milliseconds. With native histograms or different instrumentation, the query formulation may differ. Do not compute a service-wide p95 by averaging per-instance p95 values.

### 5.3. LogQL: Searching for Error Messages

In Explore, select Loki and the incident time range:

~~~logql
{service_name="checkout"} |= "timeout" | json
~~~

The query filters logs for the service, searches for lines containing **timeout**, and attempts to parse the JSON payload into fields. The **service_name** label is only meaningful if the log pipeline actually assigns that label. Cross-check timestamps, version, error codes, request IDs, or trace IDs; do not expose sensitive data from logs on widely shared dashboards.

### 5.4. TraceQL: Finding Related Requests

In Explore, select Tempo and search for traces containing spans from the service:

~~~traceql
{ resource.service.name = "checkout" }
~~~

After opening a relevant trace, inspect sequential or parallel spans, span durations, errors, and calls to databases or external services. TraceQL results depend on the attributes the application actually sends; if traces are missing or cannot be linked, check instrumentation, trace sampling, retention, and correlation IDs.

## 6. Hands-On Workflow: From an Anomalous Curve to a Hypothesis

Suppose at **14:10**, the checkout service dashboard shows the HTTP 5xx rate jumping from below 1% to 8%, while p95 also increases. This is a hypothetical scenario for practicing the workflow, not data from a live system.

**Step 1 — Confirm the issue.** Select the 13:45–14:30 range and examine rate, error rate, and p95 together. Verify whether traffic is high enough for the error percentage to be meaningful; check whether the chart has missing data or collection gaps. Compare against a normal period with similar traffic conditions.

**Step 2 — Determine the scope.** Filter by environment and service, then break errors down by endpoint, version, or region if the data supports it. If only the payment endpoint is failing, the investigation path differs from a scenario where all endpoints are slow.

**Step 3 — Correlate changes and dependencies.** Check annotations and deployment times. Cross-reference CPU, memory, connection pools, queues, and call latency to databases or the payment API. Record observations with clear timestamps and avoid locking in a cause merely because two signals moved together.

**Step 4 — Drill down with Explore.** Switch to Loki with the same time window and service to search for timeout lines; if logs include a trace ID, follow the link to the trace in Tempo. Open several representative traces for both successful and failed requests, comparing bottlenecks, span statuses, and downstream dependency durations. Do not conclude from a single trace, as traces may be sampled and not representative of all traffic.

**Step 5 — Verify the hypothesis.** Example: *failing requests are all timing out while waiting on the payment API*. Verify against affected request counts, related logs, and multiple traces; if they do not match, return to the breakdown step. Assign a cause only when evidence is consistent and competing explanations have been ruled out.

**Step 6 — Confirm recovery.** After the owning team applies an appropriate fix, monitor errors, p95, and traffic over a sufficiently long window. Check against SLI/SLO targets and verify primary user journeys. Document dashboard links, timestamps, queries, and findings for post-incident review.

## 7. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Dashboard has dozens of panels without answering specific questions | On-call staff hunt through clutter during an outage | Design around decisions to be made; put critical signals at the top |
| Looking only at averages while ignoring distributions and error rates | Bad experience for a subset of users goes unseen | Combine rate, errors, p95/p99, and SLO-aligned metrics |
| Panels use different time ranges or filters without clear labeling | Two metrics appear contradictory or falsely correlated | Synchronize time range and variables; clearly label filters and calculation windows |
| Grouping by too many labels or high-cardinality labels | Slow queries, cluttered charts, higher storage cost | Break down only by operationally useful dimensions; keep IDs in logs/traces |
| Interpreting empty gaps as zero or green status | Telemetry outages go unnoticed | Display *No data*, monitor data freshness and collection health |
| Inferring causation purely from overlapping chart timestamps | Misdirected fixes, prolonged incidents | Inspect logs, traces, recent changes, and reproducibility |
| No links from high-level signals to detailed data | Time wasted copying timestamps, labels, and writing queries manually | Configure Explore links and trace correlations with proper access checks |
| Uncontrolled direct edits to shared dashboards | Panel definitions drift and produce inconsistent numbers | Assign owners, review changes, and use versioning and provisioning when appropriate |

In particular, distinguish a **real service incident** from an **observability outage**. For example, if Prometheus fails to scrape metrics or Loki ingestion lags, panels will lack data; seeing no errors on the dashboard in that state does not prove the application is healthy.

## 8. Practice Exercise

Sketch a Grafana dashboard for the operations team on call for the checkout service. You can use lab data or mock data if Prometheus, Loki, and Tempo are not yet available.

1. Identify the two most important questions an on-call engineer must answer within the first 2 minutes of an HTTP 5xx spike alert.
2. Propose at least six panels, specifying each panel's title, visualization type, unit, signal, and data source.
3. Choose three useful filter variables and explain how they help isolate failures.
4. Describe an investigation path from the error-rate panel to timeout logs and then to a trace; specify which labels or IDs are needed to link them.
5. Explain what to check if a panel displays *No data* or if Tempo finds no traces during an error window.

**Self-check criteria:** The dashboard must show user impact, help narrow scope, point to deeper raw telemetry, and support recovery verification. Every panel must have a clear question, unit, and interpretation. Relying only on colors or a single aggregate number to declare the system healthy is insufficient.

## 9. Key Takeaways

A Grafana dashboard is **the starting point and navigation map for incident investigation**: it brings metrics, logs, and traces into a shared context to detect anomalies, assess impact, and prioritize where to look next. A dashboard's value depends on telemetry quality, well-framed questions, thoughtful panel design, and links to granular data. When a root cause is suspected, move to Explore and verify with multiple pieces of evidence before drawing conclusions.
