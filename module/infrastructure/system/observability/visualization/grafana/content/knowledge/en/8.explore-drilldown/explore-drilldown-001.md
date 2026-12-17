# When Should You Explore Data Before Creating a Grafana Dashboard?

## 1. First mindset: understand the data before locking in the visualization

Grafana dashboards are designed to **repeatedly answer a defined set of questions**: is the service healthy, has the error rate breached the SLO, is latency increasing, or which instance is overloaded? In contrast, **Explore** is the right workspace when **you are not yet sure what data exists, what to ask, which filters to use, or whether a query is correct**. This is an important distinction in the **Explore and Drilldown** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module.

A panel can look convincing even when the query is wrong. For example, displaying “Error rate = 0%” from a nonexistent metric can be seriously misleading if missing values are coerced to 0. Exploring before creating a dashboard helps learners verify the data source, metric/log/trace semantics, and measurement boundaries instead of building views based on assumptions.

This module focuses on designing dashboards that query and visualize **metrics from Prometheus**, **logs from Loki**, **traces from Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal correlations, permissions, and provisioning** to analyze system incidents. Explore is where you validate those building blocks before turning them into a stable monitoring experience.

After this lesson, learners will be able to:

1. Distinguish situations that **require exploring first** from situations where **you can create a dashboard right away**.
2. Verify that a source has the expected data, labels, timestamps, units, and coverage.
3. Build queries incrementally from simple to complex in Explore, cross-referencing metrics–logs–traces without jumping to conclusions about root cause.
4. Use drilldown to narrow scope from service → component → specific request/trace.
5. Determine when exploration findings are stable enough to promote into panels, dashboards, and managed configuration.

> **Principle:** Explore serves **hypothesis exploration and validation**; dashboards serve **recurring observation and decision-making**. You do not have to use Explore before *every* minor tweak, but you should do so whenever there is uncertainty about the data, query, or meaning of a metric.

## 2. Distinguishing Explore, dashboards, and drilldown

| Concept | Primary function | Suitable questions | Typical outputs |
|---|---|---|---|
| **Explore** | Test queries, inspect labels/fields, change time ranges, view raw results, investigate hypotheses | “Which metrics does this source have? Which logs match the incident? Does this trace ID exist?” | Validated queries, notes on data behavior, investigation evidence |
| **Dashboard** | Arrange multiple panels for recurring monitoring; share common filter variables and time range | “Is the service meeting its SLO? Which signals need attention during an on-call shift?” | Panels with titles, units, thresholds, links, and access permissions |
| **Drilldown** | Move from an aggregated view into a more detailed scope | “Why did the error rate spike? Which pod, endpoint, or request is involved?” | Contextual observation trail: service → pod/route → log → trace |

**Drilldown** is both an investigative technique and, in Grafana deployments that include the corresponding features, a capability supported by dedicated UIs or apps such as Metrics/Logs/Traces Drilldown. Button names, accessibility, and available apps vary by version, plugins, permissions, and configuration. The workflow in this lesson can still be carried out using **Explore, data links, derived fields**, and manual time/filter selection when dedicated apps are not present.

```mermaid
flowchart LR
    Q[Question or symptom<br/>with unclear data]
    E[Explore<br/>form hypotheses, test queries]
    V{Data and measurement<br/>validated?}
    D[Dashboard<br/>recurring monitoring panels]
    R[Drilldown<br/>service → pod/log/trace]
    F[Adjust query, labels,<br/>time range, or telemetry]
    Q --> E --> V
    V -->|No| F --> E
    V -->|Yes| D
    D -->|Anomaly detected| R --> E
```

Going **from a dashboard back to Explore** is completely normal: a dashboard shows that *something is wrong*, but not every dashboard needs to hold every query used during root-cause investigation. Putting all ad-hoc queries into a dashboard clutters the UI and forces the backend to execute heavy queries continuously.

## 3. When should you use Explore before creating a dashboard?

### 3.1. Data is newly integrated or its schema is unclear

You have just connected Prometheus, Loki, or Tempo, or a new service has started emitting telemetry. Before building panels, you need to answer: is the data source reachable; which metrics/log streams/traces actually exist; are the label names accurate; over what time range does data appear?

For instance, application documentation might refer to a label as `service`, while telemetry sent to Loki actually uses `service_name`. Copying an old selector into a panel can return no logs, leading viewers to think the service has no errors. Explore lets you inspect actual labels and log lines before standardizing the dashboard.

### 3.2. The question is still vague or the right quantity has not been chosen

The team says “the dashboard should show that the system is slow.” “Slow” could mean **p95 HTTP duration**, **queue processing time**, **database call time**, or **the duration of a specific trace**. Explore helps determine which measurement actually answers the question.

If you only have text logs saying “slow query”, explore the fields and occurrence frequency first; **do not title a panel “p95 latency”** when you do not yet have duration data and a valid percentile calculation.

### 3.3. A query was copied without understanding its semantics

A query containing `rate()`, `increase()`, `histogram_quantile()`, or a join can execute cleanly while measuring the wrong quantity. Before putting it into a shared dashboard, run each part in Explore and ask:

- Is the metric a counter, gauge, classic histogram, or native histogram?
- Which labels are preserved or dropped after aggregation?
- Does the denominator cover the exact same set of requests counted in the numerator?
- Is the output unit seconds, requests/s, or a 0–1 ratio?
- How does the calculation window differ from the dashboard time range?

This checks the **metric definition**, not merely whether the query has syntax errors.

### 3.4. An existing dashboard returns No data, strange spikes, or conflicting signals

Explore is ideal when you need to distinguish **no data**, **value equal to 0**, **missing scrape/ingest**, **wrong label filter**, **missing permissions**, or **incorrect calculation rules**. For example, Prometheus error rate rises while Loki error logs do not: the two sources may be measuring at different layers, or the log pipeline may be filtering entries; neither should be assumed wrong by default.

### 3.5. Investigating an incident with an unknown cause

An on-call engineer spots a 5xx spike at 10:05. Instead of immediately adding ten fixed panels, they need to narrow down by service, route, pod, cluster, time, and specific request. Explore and drilldown are well-suited for shifting hypotheses flexibly; after the incident, only views with **recurring** value belong in a dashboard or runbook.

### 3.6. Validating query feasibility and cost

A panel refreshing every 10 seconds with a 30-day log scan can put heavy load on the backend. In Explore, test a small range first and observe response time, series/stream counts, and returned data. Validating the query upfront helps decide whether to **aggregate at the backend**, use a recording rule, tighten selectors, or adjust the refresh interval.

### Quick decision table

| Situation | Priority | Reason |
|---|---|---|
| Newly created data source, labels/fields unknown | **Explore first** | Must confirm data actually exists |
| New incident, affected route/pod/dependency unknown | **Explore + drilldown** | Need to iterate on hypotheses and filters continuously |
| Newly written complex query, unit/denominator unverified | **Explore first** | Avoid a syntactically valid panel with wrong semantics |
| Panel shows No data or wrong numbers | **Go back to Explore** | Separate query/backend issues from visualization issues |
| Need to track an SLI already agreed upon by the team | **Create/update dashboard** | Question and measurement are already stable |
| Only renaming a panel or adjusting layout, query unchanged | **Edit dashboard directly** | No new uncertainty about the data |
| Need to inspect a known trace ID | **Explore/trace view** | Single-request lookup fits better than an aggregate panel |
| Need to display a number for recurring on-call shifts | **Test query then create Stat/Time series** | Must align on definition, time range, unit, and No data handling |

## 4. What to verify before trusting exploration results

Explore returns **query results according to backend data**, but it does not automatically prove telemetry is complete or accurate. When working with an unfamiliar source, record at least these six factors:

| Component | Questions | Example for `checkout` service |
|---|---|---|
| **Source and measurement point** | Is the metric emitted by the server, ingress, or exporter? Which process generates the log? | HTTP counter on the checkout server |
| **Names and labels** | What are the metric, stream label, or resource/span attribute names? | Prometheus `service`; Loki might use `service_name` |
| **Scope** | Which environment, cluster, instance, route, and statuses are included? | `environment=prod`, all checkout instances |
| **Time** | From/To, timezone, `rate()` window, freshness, and retention? | Incident 09:50–10:20 Vietnam time |
| **Unit/calculation** | Requests/s, 0–1 ratio, seconds, log lines/s, or trace duration? | 5xx / total requests, displayed as percent |
| **Coverage/limits** | Any missed scrapes? Dropped logs? Trace sampling? | One unscraped pod will omit traffic |

In particular, **Prometheus metrics**, **Loki logs**, and **Tempo traces** often follow different label naming conventions; do not assume they align automatically just because they belong to the same service. A log line with `trace_id` can link to a trace, but only if instrumentation propagated the ID, Tempo still retains the data, and the link is configured.

## 5. Data exploration workflow in Grafana Explore

UI details and feature names may differ across Grafana versions or plugins, but the verification workflow can proceed in this order:

1. **Formulate a testable question.** For example: “Did the checkout HTTP 5xx ratio increase after deployment?” Avoid starting with “make a few nice charts.”
2. **Select the right data source for the environment.** Confirm Prometheus/Loki/Tempo, endpoint or source name, access permissions, and tenant if the backend is multi-tenant.
3. **Lock in the time range and timezone.** Use a relative range to observe the present; when investigating a past event, switch to an **absolute** range with padding around the timestamp.
4. **Run a minimal query.** Verify data exists before adding regexes, `group by`, division, or transformations.
5. **Add one condition at a time.** Filter by service → environment → route/pod; watch how series/stream counts and values change.
6. **Verify the result shape.** Metrics are numeric series, logs are event records, traces are sets of spans; do not mix up units.
7. **Test alternative hypotheses.** Compare 5xx errors against total traffic, timeout logs against dependency call duration, and traces with slow spans; note what is *not* observed as well.
8. **Inspect the executed query and errors.** Use Query inspector or request/result inspection when available; distinguish connection, permission, and syntax errors from valid queries matching no data.
9. **Save evidence.** Record the query, data source, From/To, timezone, labels, values, sampling/retention limits, and next verification step.
10. **Assess reusability.** Only promote a query to a panel if it answers a recurring question with stable math; if it only serves a one-off request, keep it in incident notes/runbooks instead of the main dashboard.

```mermaid
flowchart TD
    A[Operational question]
    B[Select source and time range]
    C[Minimal query in Explore]
    D{Results of expected type?}
    E[Check URL, permissions,<br/>labels, ingest, time]
    F[Add filters and calculations]
    G{Semantics, unit,<br/>scope clear?}
    H[Cross-check logs / traces<br/>or another source]
    I[Promote stable query to panel<br/>and document limitations]
    A --> B --> C --> D
    D -->|No| E --> C
    D -->|Yes| F --> G
    G -->|Not yet| F
    G -->|Clear| H --> I
```

**Note:** Do not try to fix every problem inside Grafana. If a metric is not instrumented, logs are not shipped, or traces have expired past retention, fix it in the **application, collector, pipeline, or backend**. Changing a panel visualization cannot recreate data that does not exist.

## 6. End-to-end example: investigating post-deploy checkout errors

Suppose an operational dashboard shows `checkout` error rate rising around 10:05. The system has Prometheus for metrics, Loki for logs, and Tempo for traces. The metric, label, and attribute names below are **illustrative placeholders**; verify them in Explore before applying to a real environment.

### Step 1 — Lock the time range to reproduce

The on-call engineer selects **09:50–10:20 on 08/12/2026, Asia/Ho_Chi_Minh (UTC+07:00)**. This corresponds to **02:50–03:20 UTC** on the same day. Using an absolute time range lets you compare metrics, logs, and traces over the same window even when reopening days later. If the incident start time is unknown, start with a wider range and narrow down once you spot the spike.

### Step 2 — Explore Prometheus: start by verifying the metric exists

In Explore, select the Prometheus data source. Start with:

```promql
up
```

`up` typically indicates target scrape status (1 for a successful scrape, 0 for failed) for targets present in the queried data. It **does not prove** all requests or all services are instrumented; if `up` has no series in the current scope/tenant, check the scrape configuration or actual source first.

After confirming the request metric `http_requests_total` and labels `service`, `environment` exist, run the request rate query:

```promql
sum(
  rate(
    http_requests_total{service="checkout",environment="prod"}[5m]
  )
)
```

The value is **requests/second** estimated over a 5-minute sliding window. Confirm the metric is a counter and does not double-count the same request across multiple layers. If you want a breakdown by route, first check that a stable `route` label exists and does not contain dynamic IDs.

### Step 3 — Test the rising HTTP 5xx ratio hypothesis

Run the **numerator and denominator separately** in Explore before dividing:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Once you confirm both queries share the same measurement point and matching scope, the error ratio is:

```promql
sum(rate(http_requests_total{
  service="checkout",environment="prod",status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",environment="prod"
}[5m]))
```

The result is a **0–1 ratio**, which can be formatted using the **Percent (0.0–1.0)** unit when placed in a panel. This ratio does not automatically include errors occurring before requests reach the metric emission point, and it is unreliable if the denominator is 0 or scrapes are missing data. Cross-check ingestion/scrape lag, deployed version, traffic changes, and labels.

### Step 4 — Narrow down using labels

If the metric has a `route` label with meaningful values such as `/checkout` and `/confirm`, split the query by route:

```promql
sum by (route) (
  rate(http_requests_total{
    service="checkout",environment="prod",status=~"5.."
  }[5m])
)
```

This is **5xx requests/s by route**, not yet **error ratio by route**. To get the ratio by route, you must divide by total requests for the **same route** and verify vector matching. If the `route` label is missing, uses dynamic values like `/order/123456`, or the metric comes from a different layer, revise your hypothesis; do not invent filters on uninstrumented labels.

Finding that only `/confirm` has rising errors gives you a **new drilldown scope** for logs/traces, not sufficient proof of root cause.

### Step 5 — Explore Loki: find events in the same window

Select Loki in Explore, keeping the **same absolute time range**. If the stream has `service` and `environment` labels, use LogQL:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

This query returns **log lines containing the string "timeout"**, not requests/second metrics. The `|=` filter is typically case-sensitive; if logs are JSON with `level`, `message`, or `trace_id` fields, inspect raw logs first before applying an appropriate parser. For example:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

In this example, `service`/`environment` are **stream labels** while `level` is a field extracted from JSON. If the actual label is `service_name`, adjust the selector to match the data. An illustrative record:

```json
{
  "service": "checkout",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4f2c8ab40ff14708a68237b613bad4d1"
}
```

Do not treat one ERROR log line as one HTTP 5xx request: a single request can produce multiple lines, zero lines, or logs from background tasks. The value of logs at this step is **suggesting the error category and a trace ID to inspect**.

### Step 6 — Explore Tempo: inspect the request execution path

Once you have a `trace_id`, use the **trace ID** lookup in Tempo. To search by service attribute during the incident window, an example TraceQL query is:

```traceql
{ resource.service.name = "checkout" }
```

Attribute-based search only works when traces carry that attribute and the backend supports the corresponding search. Open a found trace to inspect parent/child spans, durations, errors, and calls to `payment`. If the span calling `payment` is unusually long, that is **evidence to test a slow-dependency hypothesis**, not proof on its own of the root cause.

Traces can be missing due to **sampling, retention, unpropagated trace context, collector issues**, or an unsuitable query scope. Not finding a trace in Tempo does not mean the corresponding request never happened.

### Step 7 — Tentative findings and deciding which panels to keep

Example exploration findings:

| Observation | Source | Verifiable meaning | Action |
|---|---|---|---|
| 5xx ratio jumped from 0.2% to 3% | Prometheus | HTTP server recorded more 5xx responses in the window | Keep error ratio panel with clear definition |
| 5xx rise concentrated on route `/confirm` | Prometheus | Incident is narrowly scoped by route if labels are accurate | Add route breakdown panel if used regularly |
| `payment timeout` logs spiked in the same window | Loki | More timeout events were logged | Add data link to Logs/Explore |
| One trace shows slow payment call span | Tempo | Specific request experienced dependency wait time | Create trace link by ID; investigate further |

The values above are **simulated scenarios only**. If something occurs only once and the query is very expensive, you do not need a permanent panel; keep it in a runbook and run it in Explore when needed. If the issue recurs or affects an SLO, a route/dependency monitoring panel may deserve a place on the dashboard.

## 7. Designing drilldown from dashboard to detail

Drilldown should **narrow context step by step** while preserving time and identifiers so viewers know all signals refer to the same event.

```mermaid
flowchart TD
    A[Overview dashboard<br/>checkout: 5xx ratio rising]
    B[Breakdown by route/pod<br/>Prometheus Explore]
    C[Logs in same window<br/>Loki Explore]
    D[Specific Trace ID<br/>Tempo Explore]
    E[Root-cause hypothesis<br/>verify deployment / dependency]
    A -->|Select timestamp and service| B
    B -->|Filter route / pod| C
    C -->|Has trace_id| D
    D --> E
```

Components that typically support this path:

- **Panel data links:** create links from a data point/series to another dashboard or Explore when supported by the plugin, passing service, time, and filter variables.
- **Loki derived fields:** extract `trace_id` from logs and link to the configured Tempo data source.
- **Metrics exemplars:** if the pipeline and data source emit exemplars carrying trace IDs, you can open a trace directly from the metric point.
- **Dashboard variables:** preserve `service`, `environment`, `cluster`, and `route` selections across panels; each source must map to its actual label/attribute names.
- **Explore or Drilldown apps:** expand queries, inspect labels, and locate specific signals without modifying every production panel.

When implementing, check three things: **correct time range**, **correct entity** (service/route/pod/trace ID), and **correct access permissions**. A syntactically valid URL can still open to `No data` if the trace expired past retention, the user lacks Tempo permissions, or a variable name does not match the backend attribute name.

### What should a good drilldown preserve?

| Context | Why does it matter? | Common mistake |
|---|---|---|
| Absolute From/To and timezone | Two people view the exact same period | Link uses `now-1h`, drifting past the incident a day later |
| Service/environment | Avoid confusing production with staging | Variable not passed or backend uses a different label name |
| Pod/route/namespace when relevant | Narrow investigation scope accurately | Dynamic label values or label missing in one source |
| Trace ID | Correlate a log line with a specific request | ID not propagated/parsed, or trace past retention |
| Query and unit | Allow verifying the result | A 5xx requests/s chart gets labeled 5xx rate (%) |
| Permissions/tenant | Recipient can actually query the source | Link creator has access, recipient gets 403 |

Never place tokens, passwords, PII, or sensitive log content inside URLs, annotations, or dashboard JSON. Access control must be enforced in Grafana and the backend/gateway by architecture; dashboard variables are not a tenant security mechanism.

## 8. When is an Explore result ready to become a panel?

Not every query that runs successfully belongs on a dashboard. A recurring monitoring panel should satisfy these criteria:

| Criterion | Confirmation question |
|---|---|
| **Clear user and decision** | Who looks at the panel? When the value changes, what action should they take? |
| **Verifiable source** | Do we know the instrumentation, data source, tenant, and actual metric/label or log field? |
| **Accurate semantics** | Are the unit, numerator/denominator, aggregation, population, and statistical window right? |
| **No confusion between 0 and No data** | When scrape/ingest fails, does the panel visibly show missing data? |
| **Appropriate time range/refresh** | Does the panel intentionally use the shared range, an override, or a specific query step? |
| **Acceptable cost** | Can the query run at the expected refresh rate without overloading the backend? |
| **Noise reduction** | Does the panel answer a recurring question rather than serving a single trace? |
| **Drilldown capability** | Can users move from the aggregate metric to labels, logs, traces, or a runbook? |
| **Clear permissions and governance** | Which roles need access? How are the panel/dashboard stored in folders and provisioning? |

### Example: promoting an explored query into a dashboard

1. In Explore, confirmed `http_requests_total` is a counter and `service`/`status` exist.
2. Used `rate()` for the 5xx ratio with a matching denominator, replacing the test fixed window with the `$__rate_interval` macro if appropriate for the Prometheus configuration.
3. Created panel **Time series – Checkout HTTP 5xx ratio**, unit **Percent (0.0–1.0)**, with a description documenting measurement points and limitations.
4. Added `service` and `environment` variables; tested single value, multi-value, and “All” according to actual interpolation.
5. Added links to Explore/Logs with the same time range and service; added trace correlation when `trace_id` or exemplars are available.
6. Evaluated performance under the actual dashboard time range and refresh rate; verified on-call permissions.
7. Saved the dashboard in the appropriate folder. If the team uses **provisioning**, update the configuration-as-code through a review workflow so UI edits are not overwritten.

**Missing data cannot be fixed with transformations.** Turning `No data` into `0` may make a table look tidy, but when the pipeline loses scrapes, the panel will falsely signal “healthy.” If you need to represent ingest status separately, create a dedicated source-health signal and interpret it independently.

## 9. Exploring missing data and distinguishing common errors

| Symptom in Explore | Question to check | Next step |
|---|---|---|
| Cannot select data source | Does the data source exist and does the user have query permission? | Check connection, org/folder, data source permissions |
| `401` / `403` | Missing authentication or insufficient authorization/tenant? | Verify token/identity config and backend permissions |
| `No data` when querying `up` | Wrong source, tenant, time range, or no scrape targets? | Check backend/pipeline and labels first |
| Metric has data, adding filter empties it | Label name mismatch or wrong environment selected | Inspect actual label values, add one filter at a time |
| Error rate unexpectedly 0 | Missing counter/status labels, zero denominator, or missing data coerced to 0? | Inspect numerator/denominator separately, check scrapes |
| LogQL finds no `error` | Case sensitivity, wrong JSON field, not a stream label, wrong time range? | View raw logs first, then add parse/filters |
| Logs exist but trace link won't open | `trace_id` parsed wrongly, Tempo missing data, wrong permissions, retention? | Look up the trace ID directly in Tempo Explore |
| Trace search returns nothing | Missing attribute, sampling, search limit, wrong time? | Use a known trace ID, verify instrumentation/ingest |
| Panel and Explore show different results | Different query, time range, variable interpolation, reduce, transformation? | Compare actual sent queries and raw data |
| Slow query | Range too wide, high cardinality, heavy log scan, too many series? | Narrow filters/time, optimize aggregations |

### No data ≠ no incident

A missing metric may mean the application **is not emitting it**, **Prometheus failed to scrape**, **the backend dropped data**, **the label filter is wrong**, or **the query window is past retention**. Similarly, **no error logs** does not prove there are no errors; and **no visible trace** does not prove a request did not happen, because traces can be sampled.

Proper investigation records **coverage**: whether all instances are scraped, whether the log pipeline filters or lags, whether traces are sampled, and whether telemetry emission points cover the user behavior of interest.

### Explore alone does not prove causality

If a 5xx spike and `payment timeout` logs appear around the same time, that is **temporal correlation**. Confirming cause requires examining related spans, deployment changes, dependency metrics, load, retries, network errors, or controlled test results. Avoid labeling a single observation in Explore as “root cause.”

## 10. Practices that keep Explore useful and safe

1. **State a hypothesis before each query.** For example: “Is `/confirm` failing more than other routes?” Adjust the query to test that question, then record the result.
2. **Start narrow, widen as needed.** Pick the right data source, a modest time range, and stable labels before running broad scans.
3. **Separate measurement from visualization.** `rate` on a counter is requests/s; `count_over_time` is log lines in a window; one request's trace duration does not represent system-wide p95.
4. **Do not use high-cardinality labels to split metrics.** `trace_id`/`request_id` belong in log/trace correlation, not as per-request metric series.
5. **Inspect raw data shapes.** Check raw logs, labels, samples, spans, and query responses; transformations can hide labels/fields you need to verify.
6. **Keep timestamps and ranges concrete.** Use absolute time ranges when sharing incidents; state UTC or explicit timezone.
7. **Check permissions and data sensitivity.** Do not copy logs containing secrets/PII into public panels or public issues; restrict access by environment, tenant, and role.
8. **Keep ad-hoc investigation separate from on-call dashboards.** Multi-step or expensive queries belong in Explore/runbooks if they only serve one-off cases.
9. **Document conclusion limits.** When series are absent, spans are missing, or logs are dropped, note the data state so it is not mistaken for normal system behavior.

## 11. Practice exercise: deciding between Explore and creating a panel

**Scenario:** the `checkout` service in `prod` just deployed a new release. On-call sees the 5xx chart rising over the last 10 minutes. Prometheus metrics, Loki logs, and Tempo traces are configured, but label consistency and coverage are unverified. The team asks for a new “all checkout errors” dashboard.

### Tasks

1. **Classify the questions.** Identify what should be checked in Explore first (error definition, labels, units, scope, source, retention) vs. what belongs on a recurring dashboard (5xx ratio, throughput, p95).
2. **Explore metrics.** Use `up` and the actual request metric to inspect data; run numerator and denominator of the 5xx ratio separately in Explore. Explain why both need the same measurement point and why `No data` must not be read as 0%.
3. **Lock the time range.** Choose an absolute time range 15 minutes before and 15 minutes after the spike; record timestamps with timezone, then cross-check sources.
4. **Narrow scope.** If the metric has `route`, run a breakdown query to find the affected route; distinguish **5xx requests/s** from **5xx ratio**.
5. **Explore logs.** Fetch raw checkout logs, identify the right stream labels and JSON fields. State whether `trace_id` exists and whether logs are filtered or delayed.
6. **Open traces.** Using a log with a trace ID, look up the trace in Tempo; note slow or errored spans and give two reasons a trace might not be found.
7. **Propose drilldown.** Diagram the path Dashboard 5xx → Explore by route → Loki logs → Tempo trace. List the time, service, and trace ID that must be preserved.
8. **Select production panels.** Propose at most four genuinely useful long-term panels, specifying query, unit, labels, time range, refresh, and No data handling.
9. **Present evidence.** Write a conclusion distinguishing direct observations, hypotheses, unverified items, and next steps; do not claim causality solely because two lines rose together.

### Evaluation criteria

| Competency | Passing indicator |
|---|---|
| Tool selection | Clearly distinguishes uncertain exploration from recurring observation |
| Data accuracy | Checks source, labels, time, unit, numerator/denominator, coverage |
| Drilldown capability | Preserves context across metrics → logs → traces |
| Conclusion quality | Does not confuse correlation with causation; notes sampling/retention |
| Operational readiness | Promotes only stable queries to dashboards, with descriptions/links/permissions |

## 12. Key takeaways

**Explore before creating a dashboard** whenever you are unsure if metrics exist, labels/units are unclear, complex queries are unverified, signals conflict, or a new incident is unfolding. In Explore, start with a question, choose the right source and time range, run a minimal query, add filters incrementally, and cross-reference metrics–logs–traces. Once a measurement is stable and valuable for recurring monitoring, turn it into a panel with clear units, context, limitations, and access permissions. **Drilldown** takes you from aggregate indicators to specific events and requests; **dashboards** maintain long-term visibility; **Explore** is where you validate answers and discover the next question.
