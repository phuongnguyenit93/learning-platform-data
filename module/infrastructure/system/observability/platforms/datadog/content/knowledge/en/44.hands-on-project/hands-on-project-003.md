# Designing Dashboards Around RED, USE, and User Journeys

A useful dashboard helps an on-call engineer answer three sequential questions: where are users affected, which service changed, and which resource needs investigation. Many CPU charts placed next to a request count do not form that reasoning flow. Signals must be selected, measured consistently, and arranged around the decisions the reader needs to make.

In this hands-on lab, you design a Datadog dashboard for a checkout journey. RED describes API request behavior, USE checks the resources serving those requests, and the user journey reveals impact across purchasing steps. The dashboard also provides paths into logs, traces, and RUM to verify hypotheses.

The service names, custom metrics, tags, and figures below are the data contract of a sample system. They do not exist by default in a Datadog account. When applying them, generate data in a learning environment or map to real telemetry with the same semantics; do not rename metrics while keeping the same formulas if measurement semantics differ.

## 1. Identifying the audience and the decisions to support

The primary reader is the on-call engineer for checkout. In the first few minutes, they need to know:

- Are users or transactions impacted, and at which step?
- When did API error rates and latency change?
- Is the issue concentrated in a specific route, instance, or version?
- Is there evidence of resource saturation or queuing?
- Which data source should be opened next for further evidence?

Product managers can use the journey row to see how a change affects conversion. Infrastructure operators use the USE row to isolate bottlenecks. Neither role needs every detail crowded at the very top.

### 1.1. Three complementary perspectives

| Perspective | What it measures | Question | Example in checkout |
| --- | --- | --- | --- |
| RED | Service requests | How many requests, how many errors, how long do they take? | RPS, server error rate, p95 request duration |
| USE | Bounded resources | How much is used, is work waiting, are there resource errors? | Connection pool usage, pending acquisitions, pool timeouts |
| Journey | Meaningful user steps | How far do users get, where do they drop, how do they complete? | Start checkout, submit payment, see order confirmation |

RED stands for Request Rate, Errors, and Duration; Tom Wilkie presented this method as a consistent service instrumentation pattern. [RED Method Talk at CNCF](https://www.youtube.com/watch?v=TJLpYXbnfQ4).

USE stands for Utilization, Saturation, and Errors for every resource. Brendan Gregg also discusses applying it to software resources and software-imposed limits. [Brendan Gregg's USE Method](https://www.brendangregg.com/usemethod.html).

A low HTTP error rate does not prove users can complete purchases: the frontend might fail before calling the API. Low CPU does not rule out connection pool exhaustion either. A dashboard must retain all three perspectives and let readers compare them over the same time window.

### 1.2. Dashboard success criteria

A dashboard meets its goal when someone who did not build it can read the scope, understand the denominators, pinpoint what changed, and open the appropriate detailed data. A chart merely having data is only the starting condition.

In this lab, the deliverables are the dashboard layout, queries mapped to the right sources, documented definitions, and a brief investigation record from a test scenario. You do not need to break production or enable public sharing to complete the lab.

## 2. Sample system and boundaries of each signal

```mermaid
flowchart LR
    U[Web user] --> W[shop-web]
    W --> A[checkout-api]
    A --> P[Connection pool]
    P --> D[Database]
    W --> R[RUM views actions errors]
    A --> T[Request metrics logs traces]
    P --> M[Pool gauges and timeout counts]
    H[API host] --> S[System metrics]
    R --> B[Checkout dashboard]
    T --> B
    M --> B
    S --> B
```

The selected user flow is opening checkout, submitting payment, and seeing order confirmation. The API receives and processes requests; the database is accessed through a connection pool. The sample infrastructure is a Linux host with an Agent sending system metrics.

Sample names:

```text
env:lab
team:storefront
API service: checkout-api
Web service: shop-web
Host: lab-node-a
Journey: checkout
Normalized business route: checkout_confirm
Pool: orders
```

The diagram represents the lab architecture. Systems with payment providers, message queues, or multiple services must add the corresponding relationships and telemetry rather than lumping them into one block and blaming the database for every error.

### 2.1. Data prerequisites before building widgets

You need permissions to create or edit dashboards and read the data sources used. The Agent must send system metrics from the sample host; the application or a learning generator must emit custom metrics matching the contract in the next section.

If building the journey section with RUM, you need a RUM application with the relevant views/actions and appropriate access permissions. Without RUM, you can still complete the RED and USE sections, provided you mark the journey section as lacking real observation data; backend request counts cannot substitute for a user funnel.

Before adding many widgets, open Metrics Explorer and verify each metric appears with the right type, unit, tags, and time window. Choose a window with known sample traffic for reconciliation. Do not use green styling to mask queries that have no data.

### 2.2. Choosing primary measurement sources and avoiding double-counting

This lab uses custom request metrics as the primary RED source to define scope explicitly. If your environment already has appropriate APM request metrics, you can map to them and omit redundant custom metrics.

Do not sum APM hits with custom request counts if both describe the same requests. Likewise, do not use the number of spans found in Trace Explorer as a default proxy for total traffic; aggregate statistics and detailed trace storage follow separate sampling and scope contracts.

A single request can generate multiple spans or downstream retries. API ingress rate, database call counts, and completed orders are three distinct quantities.

## 3. Writing a data contract for every displayed number

### 3.1. Lab custom metrics

| Sample metric | Submission/type | Unit and semantics |
| --- | --- | --- |
| `shop.requests` | DogStatsD COUNT, incremented when request finishes | Completed requests at API ingress, exactly once per request |
| `shop.request.duration` | DISTRIBUTION | Seconds, from API receipt to request completion |
| `shop.pool.in_use` | GAUGE | Number of connections currently in use in a pool instance |
| `shop.pool.capacity` | GAUGE | Maximum configured connections for the same pool instance |
| `shop.pool.pending` | GAUGE | Number of requests waiting to acquire a connection on the same pool instance |
| `shop.pool.timeouts` | DogStatsD COUNT | Incremented once per acquisition timeout |
| `shop.checkout.started` | DogStatsD COUNT | Incremented once when the backend accepts the start of a checkout attempt |
| `shop.checkout.completed` | DogStatsD COUNT | Incremented once when an order is confirmed, deduplicated |
| `shop.checkout.duration` | DISTRIBUTION | Seconds from start to confirmation, for completed attempts only |

COUNT metrics submitted via DogStatsD may be stored as RATE in Datadog, so check the submission type and in-app type instead of guessing from the metric name. [DogStatsD Metric Submission](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/).

Pool gauges must share the same observation cadence, scope, and instance identifiers. `capacity` is the current configured maximum, not the cumulative number of connections ever created. When `capacity` is 0 or unknown, utilization percentage is undefined and should be noted clearly.

### 3.2. API error and duration conventions

For `shop.requests`, choose tags with bounded value domains:

```text
env:lab
service:checkout-api
version:demo-v1
route:checkout_confirm
outcome:ok | error
```

In this lab's contract, `outcome:error` means a request returning a server error or ending in an unhandled exception. Remaining responses fall under `outcome:ok`; this convention does not claim all 4xx responses are good user experiences. A payment decline or validation failure needs analysis in the business journey if it affects users.

Every completed request increments exactly one outcome branch. Request duration—including error requests—is recorded in the distribution. If duration is recorded only for successful requests, the widget title must state that restriction and must not be interpreted as latency for the entire API.

Pseudocode describing the contract, not directly runnable SDK code:

```text
when API request finishes:
    outcome = classify_using_documented_rule(result)
    increment shop.requests with outcome and normalized route
    observe elapsed_seconds in shop.request.duration
```

In-flight requests that have not finished do not yet appear in completion counts. Therefore, rate here is the completed request rate; when a system hangs, completion rate can drop while pending work climbs. Read RED alongside queues and ingress signals to distinguish missing traffic from stalled processing.

### 3.3. Tags for querying and investigation

| Scope | Required lab tags | Notes |
| --- | --- | --- |
| API RED | `env`, `service`, `version`, `route`, `outcome` | `route` is a normalized name, containing no order ID |
| Pool | `env`, `service`, `pool`, `host`, `instance` | Align gauges on the exact same instance |
| System metrics | `env`, `host`, `team` per host tagging | May lack the application's `service` tag |
| Checkout metrics | `env`, `service`, `journey` | Deduplication definition lives at the emission source |
| RUM | Application, environment, views/actions, and verified attributes | Web service name may differ from API service name |

Do not add `request_id`, `order_id`, email, raw URL, or session ID as metric tags for convenient drill-down. Use bounded tags on dashboards; look up detailed identifiers in sources governed by the team's data policy.

Datadog identifies a custom metric by the combination of metric name and tag values, including `host`. Adding high-cardinality dimensions changes the number of combinations you must manage. [Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

### 3.4. Contract for journey events

Three sample RUM events:

| Event/action | Emission timing | What must not be inferred |
| --- | --- | --- |
| `checkout_started` | User starts checkout per agreed rule | Does not prove backend received the attempt |
| `payment_submitted` | User performs payment submission step | Does not prove payment was accepted |
| `order_confirmed` | UI reaches confirmation state per app rule | Not automatically reconciled against the business ledger |

Stable names and consistent semantics matter more than auto-capturing every click. Double-clicks or re-renders must not inflate business events unexpectedly.

RUM shows the portion of experience observed under the current collection configuration. Account for sampling, consent, blockers, and device scope before interpreting coverage. Observed journey counts and backend confirmed order counts can differ without any bug in the formulas.

## 4. Sketching the layout in question order

Suggested layout for the lab:

```text
[Title, owner, scope, error definition, data notes]
[env] [api_service] [host] [journey] [global time]

A. Impact and journey
   Checkout started | Confirmed orders | Funnel link / funnel result
   Completed checkout duration | Frontend errors in checkout step

B. API RED
   Completed RPS | Error count + error % | p50/p95 duration
   Routes/versions to inspect next

C. Resource USE
   Pool in-use / capacity | Pending | Acquisition timeouts
   Host CPU user+system | Normalized host load, with limit note

D. Evidence and next actions
   Links to logs / traces / RUM / host | Change timeline | Runbook and limits
```

This is a layout to implement using appropriate widgets, not a directly importable JSON template. Keep the top row concise so readers see impact and scope before scrolling down to resources.

### 4.1. Every widget must answer one question

| Widget | Question | Suitable visualization |
| --- | --- | --- |
| Checkout started/completed | How did business volume change over the period? | Counts over time or period-total Query Value |
| Funnel | Where are observed users dropping off? | Funnel if supported, or link to saved analysis |
| Completed request rate | How many requests per second is the API completing? | Timeseries |
| Errors | How many errors occurred and what percentage do they represent? | Count and percentage in separate widgets or panels with explicit units |
| Request duration | Did the latency tail shift? | p50 and p95 timeseries |
| Pool utilization | Which instance is near its limit? | Timeseries by instance or table |
| Pending/timeouts | Is there evidence of waiting and connection acquisition failures? | Gauge timeseries and count bars |
| Host CPU/load | Which host needs further investigation? | Timeseries by host |

Do not merge unrelated units onto a single axis just to reduce widget count. If placing request rate beside error percentage, keep units and scales explicit; two lines at the same visual height do not mean equal severity.

### 4.2. Titles must convey full meaning

A title like `Errors` fails to state whether it is a count or percentage, for which scope, and over what interval. Use titles like `API server errors / completed requests (%)` or `Pool acquisition timeouts (count per bucket)`.

Top notes should state the default `lab` environment, owner, error definition, source metrics, and any uncollected signals. For duration, explicitly state units (seconds) and scope (requests vs. completed checkouts), rather than letting readers guess from number magnitudes.

## 5. Creating the dashboard and scoping filters clearly

Create a dashboard in the learning workspace with a purposeful name such as `Checkout — Journey, RED, USE`. Add the header description and groups matching your sketch. Button names may vary by UI version; what matters is preserving the query source, aggregation, and scope of each widget.

Datadog lets you configure visualization, metric, filter, time aggregation, space aggregation, and functions in the graph editor. [Dashboard Querying](https://docs.datadoghq.com/dashboards/querying/).

### 5.1. Creating template variables from actual tags

| Variable name | Source tag | Lab default | Widgets using it |
| --- | --- | --- | --- |
| `env` | `env` | `lab` | All sources with matching mapped field/tag |
| `api_service` | `service` | `checkout-api` | API RED, pool, backend checkout metrics |
| `host` | `host` | `*` | System metrics and host-level investigation group |
| `journey` | `journey` | `checkout` | Backend journey metrics; RUM when matching attribute exists |

In query examples, `$env` and `$api_service` are template variables created on the dashboard. The variable `api_service` uses the `service` tag; the variable name is not a new tag.

Datadog supports template variables to filter/group widgets and save selections as saved views. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Do not apply the exact same filter to every source out of habit. Host system metrics may lack `service:checkout-api`; web RUM carries a different service name. Forcing the API tag onto those two sources can make them disappear even while the system is emitting data.

### 5.2. Test a fixed query first, add variables afterward

Start with a fixed-scope query:

```text
sum:shop.requests{env:lab,service:checkout-api}.as_rate()
```

Once data is verified, replace filters with template variables recognized by the graph editor:

```text
sum:shop.requests{$env,$api_service}.as_rate()
```

In the UI, select the variable in the filter box and inspect the rendered query. The example uses `$env` as a complete template filter; do not manually turn it into a string with repeated tag keys if the editor already handles tag and value substitution.

Create a saved view for `lab / checkout-api / all hosts`, then test selecting a specific host. Changing `host` affects only widgets designed to use `host`; note that explicitly near the filters or relevant group.

### 5.3. Keeping time windows consistent

Use global time for widgets that must be compared during an incident. Any widget with a custom time override must state that window in its title or description. When capturing evidence, record absolute timestamps and timezone instead of writing only "last 15m".

Switching from 15 minutes to one day can change resolution and bucket size. Datadog applies automatic rollup based on the timeframe; custom rollups cannot force finer resolution than the query allows. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Do not conclude an error spike shrank just because the line looks smoother after zooming out. Keep a short window to see dynamics and a long window for context, with units and aggregations clearly understood.

## 6. Building the API RED row

### 6.1. Rate: total completed requests per second

Query:

```text
sum:shop.requests{$env,$api_service}.as_rate()
```

Select timeseries, unit `request/second`, and title `API completed requests / second`. Do not divide additionally by 60 just because the X-axis displays minutes.

`as_rate()` shows per-second rate of change; `as_count()` shows quantity per interval, with behavior depending on metric type and interval metadata. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

If the sample source steadily completes 120 requests per minute, expect an average rate around 2 requests/second. Use this simple sanity check before reading complex fluctuations.

When you need to identify which route changed, add a separate widget:

```text
sum:shop.requests{$env,$api_service} by {route}.as_rate()
```

Limit the number of series and focus on meaningful routes. Do not put hundreds of routes onto one chart and rely on the legend for investigation.

### 6.2. Errors: keeping count and ratio on the same denominator

Create two queries in the ratio widget:

```text
a = sum:shop.requests{$env,$api_service}.as_count()
b = sum:shop.requests{$env,$api_service,outcome:error}.as_count()
```

In the formula box, enter:

```text
100 * b / a
```

Here `a = ...` and `b = ...` denote the query names and their expressions; in the editor, name each query separately instead of pasting the assignment into the metric field. The formula unit is percent.

Both queries must share the same scope and time buckets. `b` is a subset of `a`, using the same completed-request definition. If grouping by route, both must share the same `by {route}`; do not divide a per-route vector by an ungrouped total and call it per-route error rate.

Add an error count widget using query `b`, unit `requests per bucket`. A 50% rate from 2 requests and a 5% rate from 100,000 requests describe two very different levels of impact.

When the denominator is 0, the rate is undefined. When data is missing, the rate is also unknown. Keep an appropriate display such as `no data` / `N/A` and document it; do not convert either into "0% errors" via an unsupported default fill.

### 6.3. Do not average ratios to compute a period total

Example with two buckets of different traffic volumes:

| Bucket | Requests | Errors | Error percentage |
| --- | ---: | ---: | ---: |
| A | 1,000 | 10 | 1% |
| B | 10 | 5 | 50% |
| Total | 1,010 | 15 | About 1.49% |

The overall error rate is `100 × 15 / 1,010`, not the average of `1%` and `50%` (`25.5%`).

The timeseries formula above computes per-bucket ratios. If adding an overall period figure, compute it from total error count and total request count over the same period before dividing. Do not pick the `avg` reducer on a percentage line and label it `Overall error rate`.

To make the lab easy to verify, you can use two Query Value widgets showing total requests and total errors, then check the overall ratio from those two totals. If configuring a formula for the overall figure, use the A/B dataset to verify the widget's actual aggregation order before sign-off.

Query Value offers reducers such as `avg`, `sum`, `max`, and `last`; choose based on the meaning of the number you want to show. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

### 6.4. Duration: using distributions and percentiles on the right dataset

Sample queries:

```text
p50:shop.request.duration{$env,$api_service}
p95:shop.request.duration{$env,$api_service}
```

Use two series with clear legends and unit `seconds`. If displaying in milliseconds, adjust the display unit in the widget; do not both multiply by 1,000 in the formula and apply a unit conversion on top.

Distributions support percentiles over aggregated datasets, and percentile computation must be enabled in Metrics Catalog. Do not submit the same metric name under different types. [Distributions](https://docs.datadoghq.com/metrics/distributions/).

`p95` indicates the threshold not exceeded by roughly 95% of values in the evaluated set. It is not the duration of the "95th request" by arrival order, not the maximum, and not the percentage of error requests.

If each host precomputes a p95 and emits it as a gauge, averaging those gauges does not yield the service-wide p95. For service-wide percentiles, use a source capable of proper distribution aggregation. Similarly, the average of per-minute p95s is not the daily p95.

When traffic is low, p95 can swing widely based on a few samples. Read it alongside request count and open representative traces to inspect which requests are slow.

### 6.5. Separating route and version when investigating

A low-traffic but very slow route can be hidden inside an aggregate total. Add a table/top list by `route` for latency or errors, then drill down into the selected scope.

Version comparisons require matching route, environment, and traffic mix. A new version serving different traffic is not a natural A/B comparison. Add deployment markers to pinpoint timestamps, but do not conclude causality solely because two lines changed around the same time.

## 7. Building the USE row for the connection pool and host

A connection pool is a resource with explicit limits, making it ideal for seeing the difference between utilization and saturation. Host metrics provide a parallel infrastructure view; they do not replace connection wait measurements.

### 7.1. Per-instance pool utilization

Two queries:

```text
a = max:shop.pool.in_use{$env,$api_service,pool:orders} by {host,instance,pool}
b = max:shop.pool.capacity{$env,$api_service,pool:orders} by {host,instance,pool}
```

Formula:

```text
100 * a / b
```

Title `Orders pool in-use / configured capacity (%)`, grouped by the same instance identifiers. Under this contract, each group has one measurement source; `max` in space aggregation must not be used to merge duplicate sources or mask conflicting data.

For example, if instance A uses 18/20 connections, utilization is 90%. If instance B uses 1/20, it is 5%. A fleet-wide average could hide instance A, so keep a per-instance table or timeseries.

If a fleet ratio is needed, `sum(in_use) / sum(capacity)` answers a different question than the hottest instance. State the scope clearly and use samples from the same window; do not divide `max in_use` at one moment by `min capacity` at another and call it a simultaneous measurement.

### 7.2. Saturation: pending acquisitions

Query:

```text
max:shop.pool.pending{$env,$api_service,pool:orders} by {host,instance,pool}
```

The unit is pending acquisitions, not percent. Use a timeseries to see start time, duration, and which instance is affected. If a pool wait duration metric is available, add it to see how long waiting requests block.

High utilization with zero pending does not prove requests are waiting. Rising pending counts are more direct evidence of unmet demand at the measured pool. Even then, traces/logs or database metrics are needed to see why connections are not being returned.

### 7.3. Resource errors: acquisition timeouts

Query:

```text
sum:shop.pool.timeouts{$env,$api_service,pool:orders} by {host,instance,pool}.as_count()
```

Title `Orders pool acquisition timeouts (count per bucket)`. This represents resource acquisition failures under the contract, not the API error percentage.

A pool timeout may be retried by the application or turned into an error response. Pool timeout counts and failed request counts do not necessarily match; do not add them together into a "total system errors" number.

### 7.4. Adding host CPU and load

For the sample Linux host, create:

```text
a = avg:system.cpu.user{$env,$host} by {host}
b = avg:system.cpu.system{$env,$host} by {host}
```

Formula `a + b`, title `Host CPU user + system (%)`. Both metrics are already in percent; do not multiply by 100 again. This sums two selected CPU states and does not describe all states such as steal or I/O wait.

Add widget:

```text
avg:system.load.norm.1{$env,$host} by {host}
```

Datadog defines `system.load.norm.1` as the one-minute load average normalized by CPU count (available on Linux only); `system.cpu.user`/`system.cpu.system` are percentages of those respective CPU states. [System Check](https://docs.datadoghq.com/integrations/system/).

Label load as a supporting signal requiring interpretation rather than a direct CPU run-queue length measurement. Load shifts may warrant checking other wait sources; a single numeric threshold does not prove CPU is the bottleneck.

System widgets use `$env` and `$host`, not necessarily `$api_service`. If a host runs multiple services, host CPU alone does not show how much checkout consumed. Attributing to containers/processes requires the corresponding sources and measurements.

### 7.5. Noting USE cells without measurements

The lab covers full U/S/E for the pool and partial signals for the host. It is not a full checklist for CPU, memory, disk, network, and every dependency. For resources lacking reliable saturation or error metrics, mark `not measured` and document the next investigation path.

Do not put HTTP server errors into the CPU Errors cell just to make a USE table look complete. An application error does not describe hardware or resource-allocation failures.

## 8. Building the user journey row

### 8.1. Displaying backend business flow

Queries:

```text
sum:shop.checkout.started{$env,$api_service,$journey}.as_count()
sum:shop.checkout.completed{$env,$api_service,$journey}.as_count()
```

Use bars over time or a Query Value with `sum` for the period total, unit `attempts/orders`. Clarify that `completed` counts orders confirmed within the period, not necessarily attempts that started within that exact same period.

For example, the current 15-minute window might have 100 starts and 110 completions because some attempts started before the window began. `completed / started` can exceed 100%; that is not cohort conversion.

If you want per-attempt conversion, you must track the same starting cohort, completion rules, deduplication, and outcome wait horizon. Do not cap the ratio at 100% and keep calling it conversion.

### 8.2. Building a funnel from RUM steps

In RUM Explorer, select the right web application, environment, and time range. Confirm the three defined actions exist before building the funnel:

```text
checkout_started → payment_submitted → order_confirmed
```

RUM supports funnel analysis from views/actions to show progression through a workflow. [RUM Visualize — Funnels](https://docs.datadoghq.com/real_user_monitoring/explorer/visualize/#funnels).

Read the counting unit, step-linking rules, and conversion window used by the tool. If the analytics tool cannot express the exact business cohort you need, document the limitation rather than relabeling the result as per-attempt completion.

When the UI/account supports adding the funnel visualization to the dashboard, re-verify its scope after adding. If direct embedding is unavailable, place a link to the saved analysis and record the conditions to keep. A properly scoped link is more useful than a bar chart of three unrelated event counts labeled as a funnel.

### 8.3. Finding actions and frontend errors for the checkout step

With event type `Action` and sample data present, an illustrative filter is:

```text
env:lab @action.name:payment_submitted
```

Custom action names appear in `action.name`; select the right application and inspect an actual event before using the filter. [Browser RUM Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/#action-attributes).

To view frontend errors, choose event type `Error` and scope to checkout views/steps using verified attributes. Do not copy action filters blindly onto errors if the source schema lacks those fields. Custom attributes used for analysis may need facet/measure declarations. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

An event-count widget tells you how many errors were observed. For "percentage of sessions with errors," the numerator must be sessions with errors and the denominator must be the same set of observed sessions; dividing error events by pageviews measures something else.

### 8.4. Duration of completed checkouts

Query:

```text
p95:shop.checkout.duration{$env,$api_service,$journey}
```

Unit `seconds`, title `Completed checkout duration p95`. The metric only contains samples from completed attempts, so it excludes wait times of attempts still hanging or abandoned.

Duration of completed attempts can drop even while conversion drops because the slowest attempts never finish. Read duration alongside the funnel and throughput; a prettier latency curve does not prove overall user experience improved.

## 9. Linking the dashboard to logs, traces, and deployment changes

### 9.1. Every row has a next investigation path

| Starting point | Next source to open | Context to preserve |
| --- | --- | --- |
| Error percentage spikes on a route | API logs and traces | `env`, `service`, `route`, time |
| p95 increases on a version | Representative traces for that version | `route`, `version`, and duration range |
| Pool pending increases on instance A | Pool/application logs, traces, database data | `host`/`instance`/`pool`, time |
| Host A CPU shifts | Appropriate host/process/container view | `host` and time |
| Funnel drops at payment step | RUM events/views/errors | Application, environment, step, and time |

Datadog context links connect widgets to other data pages while passing filters and time ranges where supported; clicking a timeseries can carry the selected bucket's timeframe. [Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/).

After adding a link, test-open it from a specific series and inspect the actual filters on the destination page. If the bucket timeframe is too narrow to see events before/after the error, widen it deliberately and note the new range. Do not assume a link named `Logs` automatically includes all required filters.

### 9.2. Preserving context without leaking sensitive data

Include only necessary scope fields in links; avoid placing tokens, emails, raw user query parameters, or configuration secrets into URLs. Links can be copied along with the dashboard or saved in browser history.

A static link to a runbook needs an owner and content matching the symptom. A link to all of Log Explorer with no scope is a weaker starting point than a verified link scoped to the current `env`/`service`/`route`.

Logs and traces link deeply only when instrumentation and correlation are in place. If logs lack a trace ID or the matching trace is gone, document the limit and use timestamps and reliable attributes; never claim two events belong to the exact same request merely because they happened close together.

### 9.3. Placing the change timeline next to evidence

Add events/annotations for deployments, configuration changes, or test milestones when a reliable event source exists. Record timestamp, scope, and version; avoid putting one global marker across all services if rollouts happen in stages.

Two signals changing near each other help form a hypothesis. Concluding a deployment caused an error requires additional evidence such as cohort differences, slow traces, specific errors, or controlled reproduction.

Do not use a deployment marker as a substitute for `version` tags in data when the goal is comparing requests between old and new versions.

## 10. Formatting choices for accurate incident reading

### 10.1. Units, axes, and reducers must be consistent

A rate series uses `requests/second`, a count uses `requests/bucket`, and a gauge uses its point-in-time unit. Do not slap the label `requests` on all three and expect readers to guess from line shapes.

For Query Value widgets, state whether it shows the period sum, last value, or max. `Last` does not replace sum, and `max` does not tell how long the system stayed at that level. When showing a period-wide duration percentile, use a supported distribution calculation over the period rather than averaging per-bucket percentiles.

When placing a reference line, state its unit and source. For example, a `0.5 seconds` line is an illustrative lab target, not a universal standard for every checkout API. Real targets must be based on user needs and service characteristics.

### 10.2. Color supports meaning

Use a consistent palette: neutral colors for traffic, a clear accent for latency, warning colors for errors. Keep legends and labels so content stays readable without relying on color alone.

Never color widgets green when they have no data. Do not color utilization red just because it crosses an arbitrary number without context and goals. A connection pool at 90% briefly may warrant watching, while pending acquisitions and timeouts reveal actual user impact.

Coloring on a Query Value does not create a monitor. Alerting requires separate definitions for measurement, window, minimum denominator, and actions; a dashboard provides observational context.

### 10.3. Top lists and group-bys have limits

Use top lists to pick which group to inspect next, not to represent the whole system. The sum of displayed rows may not equal the total of all groups if only top entries are shown.

A route missing a tag or an instance not emitting a metric may be absent from the list. When using group-by, check for missing-dimension data and provide an obvious path back to the aggregate view. Increasing the displayed group limit until the chart is unreadable does not fix missing data.

### 10.4. Distinguishing zero, no traffic, and no data

| State | Meaning to check | Presentation |
| --- | --- | --- |
| Requests present, confirmed zero errors | System processed traffic in scope and recorded no errors per rule | May display `0` per source contract |
| Zero requests in period | Error rate has an undefined denominator | Do not present as 100% success |
| Metric missing or filter mismatch | No evidence for the current scope | `No data` / `N/A` and source-check guidance |
| Requests present, no error series | Series may never have been emitted, or telemetry is missing | Verify emission before zero-filling |
| RUM does not observe a group | Journey of that group is unknown | Note coverage limits; do not assume zero users |

If a count source needs explicit zeros, design emission and check collection cadence accordingly. Replacing gaps with zero in widgets is acceptable only when the data contract and collection state support that interpretation.

## 11. Practicing with controlled scenarios

Run these in the lab environment using synthetic data. You can use a sample metric emitter matching the contract or a demo app with fault simulation. You do not need to break real infrastructure to learn how to read the dashboard.

For each scenario, record start/end timestamps, scope, hypothesis, and expected evidence before running. Afterward, restore the environment to its initial state and keep a baseline window for comparison.

### 11.1. Baseline: numbers easy to verify by hand

Choose a complete window with known request volume. Example lab synthetic data over 10 minutes:

```text
Completed requests: 1,200
Server errors per contract: 12
Average completion rate: 2 requests/second
Period-wide error rate: 1%
Pool instance A: 4/20 connections in use, pending 0
Pool timeouts: 0 per confirmed source data
```

Reconcile total count and rate units. Do not expect every bucket to show exactly 2 if traffic is uneven; what matters is distinguishing the period average from individual bucket values.

Latency requires its own sample distribution and cannot be derived from request and error counts. Do not write down an expected p95 without defining the emitted duration set.

### 11.2. Pool waiting rises while CPU stays low

Create a sample scenario where the pool has many connections in use, pending rises, and some acquisition timeouts occur. You can simulate the metrics directly to test the dashboard; if generating real load, enforce scope and stop conditions in the lab.

Expected reading flow:

1. Check journey: did confirmed orders or the funnel change?
2. RED: when did latency/errors change and on which route?
3. USE: which instance is near capacity, and how did pending and timeouts behave?
4. Did host CPU change at the same time?
5. Open traces/logs to distinguish a slow DB, long-held connections, or a misconfigured pool.

Do not conclude you need a bigger pool size from high utilization alone. A larger pool can push pressure onto the database; remediation decisions require evidence from downstream resources and operational goals.

### 11.3. Frontend errors before submitting payment

Use a controlled demo error or sample event set where users start checkout but never reach `payment_submitted`. The backend API may still report a low error percentage because those users never sent requests to it.

The journey row must reveal the step drop alongside related frontend errors or events. The RED row should be read strictly against traffic actually received, not used to deny a frontend symptom.

Open a representative journey within observed RUM scope and inspect views, actions, and error timestamps. If you only have disconnected event counts, note that there is insufficient evidence to stitch a single user/attempt's entire journey.

### 11.4. One troubled instance hidden in the aggregate

Create or emit data for two pool instances: A near capacity with high pending, B with plenty of spare capacity. A fleet view may look relatively calm while A is bottlenecked.

The per-`host,instance,pool` widget must pinpoint A. Switch the host filter and follow the link to A's data; verify scope on the destination page. Never use the average utilization of two instances to draw conclusions for every request.

### 11.5. Testing data disappearance

Stop the sample emitter or select a scope guaranteed to have no data, and observe how the dashboard behaves. This exercise verifies that gaps do not turn into "zero errors, zero latency" and that readers know the next source-checking step.

Then resume data emission and confirm fresh telemetry appears. Never broaden a query to the whole environment just to make a line show up on a widget at the expense of the chosen scope.

## 12. Verifying the lab dashboard

### 12.1. Checking scopes with a small verification matrix

| Action | What to observe |
| --- | --- |
| Select `env=lab` | Widgets read the lab sources; unmapped parts are annotated |
| Select API service | RED/pool/backend journey update scope; RUM is not forced onto API name |
| Select one host | Host widgets update; remaining service-wide panels are clearly described |
| Select one route in drill-down | Error numerator/denominator and latency share the same route |
| Switch 15m to 1h | Counts, rates, and resolution remain properly interpreted |
| Open logs/traces from a series | Destination scope and timeframe match, or limits are noted |
| Select a no-traffic interval | Ratio is not presented as assured 100% success |

These are the learner's criteria to sign off on the lab deliverable. If a cell lacks data, mark it not executed and note what needs preparation; do not mark PASS based on configuration guesses.

### 12.2. Minimum handoff record

A short note should include:

```text
Dashboard and owner:
Purpose / primary reader:
Environment and saved view used for verification:
Absolute time window, timezone:
RED source, error definition, duration unit:
USE sources and unmeasured resources:
Journey steps, funnel source, counting rules:
Count/rate/ratio reconciliation results:
Scenarios tested and observed evidence:
Investigation links test-opened:
Limits, missing parts, next steps:
```

If including screenshots, keep the dashboard title, scope, and timeframe legible. Screenshots do not replace links to the dashboard or source queries; a screenshot with cropped-out filters easily misleads readers about scope.

### 12.3. Deliverable evaluation criteria

| Area | Met when |
| --- | --- |
| User impact | Clear journey steps; API health is not equated with checkout completion |
| RED | Rate, error count/ratio, and duration have exact definitions and units |
| USE | Resources are explicit; utilization is separated from saturation; errors fit the resource |
| Aggregation | Distinctions between count/rate/gauge, per-bucket vs. period ratios, and percentiles are clear |
| Filters | Each source has accurate scope; missing tags are not masked by overly broad queries |
| Investigation | Verified paths to logs/traces/RUM or resource views exist |
| Missing data | Zero, no traffic, and no data are distinguished |
| Cost and data | Tags are bounded; no personal identifiers in metrics |
| Handoff | Others know how to open views, read limits, and choose next steps |

Do not judge a dashboard by widget count alone. A compact board with accurate semantics and clear investigation links supports responders better than a sprawling screen with unclear denominators or scopes.

## 13. Maintaining the dashboard after initial practice

Assign an owner to the dashboard and update descriptions whenever metrics, routes, services, or business steps change. An instrumentation change shifting errors from "5xx" to "all non-2xx responses" is a semantic change and must be marked so readers do not compare two periods as if definitions were identical.

When adding a widget, document the question it answers and the required source. If it does not inform a specific decision or duplicates an existing chart, review the layout before adding a new group-by dimension.

Watch for high-cardinality tags and metrics that no longer answer any question. Keep request/order identifiers in appropriate detailed sources rather than inflating metric cardinality for one-off investigations. Never raise log/trace/RUM collection just to make a dashboard look fuller before knowing what question needs an answer.

After every lab scenario or incident, note where readers lost scope, misunderstood a unit, or had to hunt outside the dashboard. Use those findings to refine investigation paths and definitions. A good dashboard bridges user impact to service and resource evidence while staying honest about what current telemetry cannot yet prove.
