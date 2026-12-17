# Linking Metrics with Logs to Assess Impact

## Learning Objectives

After this lesson, learners can:

- Explain why metrics reveal the **magnitude and scope of impact**, while logs provide **event-level evidence** for investigation.
- Detect anomalies using RED (Rate, Errors, Duration) and USE (Utilization, Saturation, Errors) signals appropriate for the system.
- Select the exact service, environment, cluster, namespace, route, and time range when pivoting from a metric panel to logs.
- Design **data links**, dashboard links, and Grafana variables to pass required labels and time ranges to the log explorer page.
- Write PromQL to measure request rate, error rate, and latency; write LogQL to filter and count log entries within the same scope.
- Cross-check metrics against logs without confusing **log lines**, **events**, **requests**, or **affected users**.
- Understand the differences between metric point timestamps, `rate()` windows, event timestamps, and log ingestion time.
- Standardize label names between Prometheus and Loki, handle Multi-value/All variables, and avoid high-cardinality labels.
- Verify data source, tenant, RBAC, URL encoding, and query limits when deploying drilldowns.
- Produce an evidence-backed impact assessment: which services/routes are affected, since when, to what degree, which logs support the hypothesis, and what remains undetermined.

## 1. Why Link Metrics with Logs?

When the checkout system slows down, a metrics dashboard might show rising request rates, increasing HTTP 5xx ratios, and p95 latency exceeding targets. These charts answer:

- Is an incident currently happening?
- Around what time did it start?
- Which service or route shows the largest anomaly?
- Is the impact growing or subsiding?

However, metrics are usually **aggregated by labels and time windows**. An error rate = 8% point does not tell you which requests failed, what the specific message was, or what message a dependency returned.

Logs add context:

- payment authorization timed out
- connection pool exhausted
- inventory reservation rejected
- retry attempt=2

When opening logs from a metric panel with the same service, environment, and time range, the on-call engineer can inspect events associated with the anomalous signal.

**Metrics and logs answer two different levels of questions.** Metrics measure scope/frequency; logs reveal specific events. Linking them reduces manual searching and preserves investigation context.

## 2. Investigation Model: From Aggregated Signals to Events

~~~mermaid
flowchart TD
    A["Prometheus metrics: rate, errors, latency"] --> B["Detect anomaly on Grafana panel"]
    B --> C["Select service, environment, route, and timestamp"]
    C --> D["Data link passes variables and time range"]
    D --> E["Loki Explore / Logs dashboard"]
    E --> F["Read log entries, parsed fields, and context"]
    F --> G["Cross-check metrics, logs, and impact scope"]
    G --> H["Document evidence, hypotheses, and unknowns"]
~~~

This is a conceptual investigation workflow. Data links may open another dashboard or Explore; URL generation and query state depend on the Grafana version. No link by itself proves that a metric and a log refer to the exact same request.

### 2.1. Role of Each Signal

| Signal | Primary Question | Example |
| --- | --- | --- |
| **Metrics** | Magnitude and trend of impact | HTTP 5xx rate rose to 8% |
| **Logs** | Which events and messages appeared | Timeout when calling payment |
| **Traces** | Where the request went and which operation was slow/failed | Payment client span lasted 1.4 seconds |

This lesson focuses on **metric → log**. Traces can be the next investigation step if logs contain trace IDs or the system provides suitable exemplars/correlations.

### 2.2. Correlation Does Not Equal Causation

Metric 5xx increasing at the same time payment timeout logs appear is evidence of two concurrent phenomena. That alone does not prove the database or payment provider is the sole cause. You must inspect service, route, time window, frequency, traces, and other possibilities such as connection pools, network, or retries.

## 3. Choosing Metrics as a Starting Point

For request-driven services, the RED signal set is usually helpful:

- **Rate:** number of requests per unit of time.
- **Errors:** ratio or rate of failed requests.
- **Duration:** processing latency.

For system resources, USE complements this:

- **Utilization:** usage level of CPU, memory, disk, network, or resource.
- **Saturation:** queueing or overload level.
- **Errors:** resource or operation errors.

### 3.1. Metric Panel Examples

Suppose Prometheus has counter `http_requests_total` with labels `service`, `environment`, `route`, and `status`.

**Request rate by service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
~~~

**HTTP 5xx rate by service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

**Error rate percentage:**

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
~~~

These are illustrative queries. Metric names and labels must match actual instrumentation. Numerator and denominator must share the same service/environment scope and window. If a metric does not emit error series when the value is 0, understand how series are created and how No data is handled before interpreting.

### 3.2. Latency Requires the Right Measurement Type

If you have classic histogram `http_request_duration_seconds_bucket`, p95 by service can be calculated:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

Do not average per-instance p95 values to infer service-wide p95. Aggregate histogram buckets properly; native histograms and other systems have their own syntax/semantics.

### 3.3. Choosing Panels That Support Drilldown

| Panel | Purpose | Information to Retain for Opening Logs |
| --- | --- | --- |
| **Time series** | Identify when errors/latency spiked | Service labels, point timestamp |
| **Table** | Compare service/route/cluster | Columns for service, environment, route |
| **Bar chart** | Rank affected groups | Group category and labels |
| **Stat** | Display aggregated signal | Variable scope and time range |

A panel with only a single aggregated number lacks enough information to open logs by service if the query dropped the `service` label. When drilldown is needed, keep appropriate dimensions in the query or create a dedicated detail panel/table.

## 4. Determining Impact Scope Before Opening Logs

Before clicking a metric panel, determine **what entity is being measured**.

| Dimension | Question | Example |
| --- | --- | --- |
| service | Which service is affected? | checkout |
| environment | Which environment? | production |
| cluster | Which cluster? | prod-ap-southeast |
| namespace | Which namespace? | commerce |
| route | Which endpoint? | /api/checkout |
| region | Which region? | ap-southeast-1 |
| status | Which outcome group? | 5xx |

Not every metric has all these labels. Use actual dimensions; do not create dashboard variables for a label that does not exist in the data source.

### 4.1. Service Total vs. Single Route Are Different Scopes

Query:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

returns one series per service, losing the `route` dimension. To open logs for a specific route, the query must preserve `route`:

~~~promql
sum by (service, route) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

If only `service` is passed to logs, users may see multiple routes. That may be desired when investigating the overall service; if you need the exact endpoint, pass `route` as well.

### 4.2. Do Not Infer Affected User Count from Request Rate

Request/error metrics measure request count/rate. One user can trigger many requests; one request can affect many users via batch or background jobs. Measuring affected users requires an appropriate definition and data source compliant with privacy rules.

## 5. Standardizing Labels Between Prometheus and Loki

A common reason data links open logs with no results is that **label names differ between the two sources**.

| Meaning | Prometheus | Loki |
| --- | --- | --- |
| Service | service | service_name |
| Environment | environment | environment |
| Cluster | cluster | cluster |
| Namespace | namespace | namespace or k8s_namespace_name |
| Pod | pod | pod or k8s_pod_name |
| Route | route | May be a parsed field, not a stream label |

The table above is only an example. Verify the actual schemas of each data source and pipeline.

### 5.1. Creating a Label Map

~~~text
Prometheus.service       -> Loki.service_name
Prometheus.environment   -> Loki.environment
Prometheus.cluster       -> Loki.cluster
Prometheus.namespace     -> Loki.k8s_namespace_name
Prometheus.route         -> Loki parsed field route
~~~

If `route` only resides in the JSON body, the Loki selector cannot use it as an indexed stream label. Filter after a parser instead:

~~~logql
{service_name="checkout",environment="production"}
  | json
  | route="/api/checkout"
~~~

Use only a pipeline parser matching the actual log format. If the `route` field does not exist in logs, the query cannot filter by that route.

### 5.2. Use Stable Labels, Avoid High Cardinality

Labels like `service`, `environment`, and `cluster` have bounded values and work well to locate streams. Nearly unique values such as `request_id`, `trace_id`, user ID, or event ID should not become indexed stream labels merely to support drilldown.

Keep trace/request IDs in the log body or structured metadata if supported by the pipeline. Then parse or search them in the appropriate stage.

## 6. Passing Time Range from Metrics to Logs

**Time range is part of query semantics.** If metrics are viewed over 30 minutes while the link to logs opens Last 5 minutes, the investigator may miss logs from the start of the incident.

### 6.1. Preserving the Dashboard Time Range

Grafana provides URL variables in data links, commonly:

- `__from` and `__to`: boundaries of the current dashboard time range.
- `__url_time_range`: query parameter string preserving the current time range.
- `__value.time`: timestamp of the selected data point, when the link context has a time value.

Example link to another logs dashboard:

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&${__url_time_range}
~~~

This is an illustrative template for a data link attached to a field/series with matching labels. Dashboard UID/slug, variable names, and macros must match actual configuration. Use the link editor to choose the exact field variables and test the URL generated by Grafana.

### 6.2. Using the Timestamp of a Metric Point

A Time series panel can let users click a specific point. When the link context provides `__value.time`, you can pass that timestamp to the destination page as a variable:

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-selected_time=${__value.time}&${__url_time_range}
~~~

The logs page can display `selected_time` so the on-call engineer knows which metric point triggered the drilldown. To narrow the time range around a single point, configure the link/time picker per your version's capabilities and test actual behavior; do not assume every Grafana version supports time arithmetic inside URL interpolation.

### 6.3. Mind the Rate Window

A `rate(counter[5m])` point at evaluation time `t` reflects samples in the 5-minute lookback window ending at `t`. Therefore, clicking a point at 13:05 means related logs could begin at 13:00, not only at 13:05.

During investigation, consider:

- Keeping the full dashboard range for context.
- Recording the clicked metric point timestamp.
- Opening logs over a window covering the rate window.
- Expanding before/after if needed to see the chain of cause and effect.

Do not treat the metric point's timestamp as the exact timestamp of every log event in the window.

### 6.4. Event Time and Ingestion Time

Logs are typically queried by the entry timestamp stored by Loki. If a collector delivers logs late, an event may have timestamp 13:00 yet arrive in Loki at 13:05. Refreshing a query does not guarantee the log appears in Last 5 minutes if its event timestamp already fell outside the range.

When correlation finds no logs:

1. Expand the time range or switch to an absolute range.
2. Check timezone and timestamp parsers.
3. Check collector buffers/retries and Loki ingestion limits.
4. Re-run the same query after confirming ingestion.

## 7. Creating Data Links from Metric Panels

Data links let you jump from a value/series in a panel to another URL or dashboard. You can use links to open a logs dashboard with variables populated from field labels.

### 7.1. Data Links on Time Series

General workflow:

1. Open the Time series panel editor.
2. Verify the query returns series with `service`, `environment`, and required dimensions.
3. Open the **Data links** section under field/standard options per your version.
4. Add a link to the logs dashboard or Explore.
5. Select the right variable interpolation for series labels.
6. Preserve the current time range using URL time range variables when appropriate.
7. Set a clear title such as “Open logs for this service”.
8. Preview/click the link to verify service and time range on the target page.

Menu names and Data links locations may vary across Grafana versions and visualization plugins. Configure a real link with your running version's editor rather than relying on unverified URL templates.

### 7.2. Data Links on Tables

A Table often has columns like `service`, `environment`, `route`, `error_rate`. Links can be attached to the `service` field or an appropriate field to open logs for the current row.

Target dashboard URL template:

~~~text
/d/logs-overview/log-explorer?var-service=${__data.fields.service}&var-environment=${__data.fields.environment}&var-route=${__data.fields.route}&${__url_time_range}
~~~

Field variable syntax may depend on how Grafana represents data frames and version. If fields fail to interpolate, choose variables from the **Data links variable picker** and check the URL preview. Do not replace with hardcoded values like `checkout`.

### 7.3. Linking to Loki Explore

Explore URLs typically encode query state/data source in query parameters. This structure can vary by version and query type. The safe approach is:

- Open Explore, select the Loki data source, and build the right query.
- Use **Share/Copy link** or the Explore link option provided by Grafana.
- If building a data link manually, obtain the URL structure from the exact Grafana version deployed.
- Replace fixed values with tested variables.
- Do not assemble a long URL-encoded JSON string by guessing.

Conceptual target query example:

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

When clicking from metric series `service=checkout`, the link must map to Loki selector `service_name=checkout`; do not assume both sources share the same label name.

## 8. Dashboard Variables on the Logs Page

A logs dashboard can declare variables:

| Variable | Type | Example |
| --- | --- | --- |
| environment | Query/custom | production |
| service | Query/custom | checkout |
| cluster | Query/custom | prod-ap-southeast |
| namespace | Query/custom | commerce |
| route | Query/custom | /api/checkout |
| selected_time | Text/custom | timestamp from metric link |

Source and target variables need **consistent names or explicit mappings**. If the link passes `var-service`, the destination page must have a variable named `service`.

### 8.1. Loki Query Using Single-Value Variables

~~~logql
{service_name="$service",environment="$environment"} |= "ERROR"
~~~

If variables are single-value, simple interpolation may work. Check escaping and label values containing special characters.

### 8.2. Multi-Value and All

If a variable allows selecting multiple services, the selector usually needs a regex matcher:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"} |= "ERROR"
~~~

All should be configured with an appropriate value, such as a regex covering allowed values. Do not use an exact matcher when a variable holds multiple values and expect it to automatically act as OR.

### 8.3. Dependent Variables

If the service list depends on environment, configure the query variable against the right data source and dependency. When a link passes an environment where that service no longer exists, the target page may display No data. Explain that behavior rather than silently switching to another service.

### 8.4. Do Not Pass Sensitive Variables

URLs can be stored in browser history, audit logs, or shared with others. Do not pass tokens, passwords, customer emails, session IDs, or sensitive data in query parameters. Enforce permissions at Grafana/data source/backend.

## 9. LogQL to Assess Impact

After opening logs, start with a narrow-scope selector:

~~~logql
{service_name="checkout",environment="production"}
~~~

Then add a content filter:

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

If logs are JSON:

~~~logql
{service_name="checkout",environment="production"}
  | json
  | level="ERROR"
~~~

These queries assume the log pipeline has corresponding labels and fields. If `level` is in a label or another field name, substitute the actual schema.

### 9.1. Counting Log Entries by Service

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

This is the **count of matching log entries** in a 5-minute window, not the number of distinct failed requests. One request can emit multiple log lines; duplicate ingestion can also inflate counts.

### 9.2. Comparing Log Patterns by Route

If `route` is a JSON field:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"}
      | json
      | route="/api/checkout"
      | level="ERROR" [5m]
  )
)
~~~

Verify syntax and parser pipelines in your running Loki version. If the `route` field is not logged, queries cannot classify routes based solely on metric labels.

### 9.3. Finding Dependency Messages

~~~logql
{service_name="checkout",environment="production"} |= "payment" |= "timeout"
~~~

The query finds entries containing both substrings in the filter pipeline. This is a manual narrowing method; unstandardized log messages might use different wording, so check both structured fields and related patterns.

### 9.4. Do Not Turn Log Count into Request Error Rate

If one request emits 4 ERROR log lines, the LogQL count increases by 4. If a collector sends duplicates, the count increases further. To calculate request error rate, prefer properly instrumented HTTP counters and use logs to understand **why** errors occurred.

## 10. Impact Assessment: From Signal to Scope

A metric panel can show rising error rates. Assessing impact requires multiple dimensions:

| Question | Metric to Check | How Do Logs Help? |
| --- | --- | --- |
| How many requests failed? | Error rate and request rate | Identify error types occurring |
| Which service is affected? | Group by service | Verify service/instance/route |
| Which route is affected? | Group by route | Find endpoint-related messages |
| When did it start? | Time series, change point | Cross-check event timestamps |
| How long did errors last? | Metric over time range | Inspect first/last logs and retries |
| Is a dependency involved? | Dependency metrics | Timeout/connection error messages |
| Is it widespread? | Environment/cluster/region | Compare logs across scopes |

### 10.1. Impact Assessment Example

Suppose over 15 minutes:

| Service | Requests | HTTP 5xx | Error Rate |
| --- | ---: | ---: | ---: |
| checkout | 18,000 | 1,440 | 8% |
| payment | 6,000 | 900 | 15% |
| inventory | 9,000 | 45 | 0.5% |

Metrics show payment has the highest 5xx ratio; checkout has more failed requests in absolute terms. Logs may show checkout frequently recording `payment authorization failed`, while payment logs `upstream bank timeout`.

An initial assessment can state:

- Both checkout and payment show anomalous signals.
- Payment has a higher error rate.
- Checkout has a larger absolute count of 5xx requests in the window.
- Log patterns suggest timeouts on the payment call path.

You cannot yet conclude the bank is root cause without cross-checking traces, network, provider metrics, and upstream logs.

### 10.2. Distinguish Impact from Root Cause

**Impact** answers who/what is affected and to what extent. **Root cause** explains why the incident happened. Metrics and logs help establish both, while keeping evidence separate:

- Metric: rate/speed/latency changed.
- Log: event or message appeared.
- Trace: request path and operations involved.
- Change/deployment record: system changes around the incident time.

Do not call a log message with a matching timestamp the root cause without proving the relationship.

## 11. Aligning Metric and Log Timestamps

Metric range queries evaluate points by step. Each `rate(counter[5m])` point is computed over the 5-minute window ending at the evaluation timestamp. Logs are queried by entry timestamps. Both time references must be aligned.

### 11.1. Example

| Metric Evaluation Point | 5m Rate Query Window | Meaning |
| --- | --- | --- |
| 13:05 | 13:00–13:05 | Rate at 13:05 |
| 13:06 | 13:01–13:06 | Rate at 13:06 |
| 13:07 | 13:02–13:07 | Rate at 13:07 |

If the 13:05 point spikes sharply, inspect logs starting before or at 13:00, not only at timestamp 13:05.

### 11.2. Dashboard Time Range and Query Window Are Not the Same

A dashboard may view 13:00–14:00 while each metric point uses a 5-minute rate window. A link preserving the dashboard time range opens logs for the full hour; the on-call engineer can narrow around the spike.

If using an Instant metric query or Stat panel, there is no per-point timestamp to pass via `__value.time`. In that case, pass the dashboard range and variables; do not assume field values carry timestamps.

### 11.3. Late Logs

An event occurs at 13:02 but reaches Loki at 13:08. If the 13:00–13:05 query ran earlier, it will not automatically update. After ingestion, re-run the same absolute range 13:00–13:05 to check.

If the dashboard is on Last 5 minutes at 13:08, the 13:02 event timestamp may fall outside the range. Refreshing cannot fix the difference between event time and arrival time.

### 11.4. Timezone

Grafana can display times in browser/local timezone or UTC. Log payloads may use `Z` or offsets like `+07:00`. Check Loki timestamp metadata and URL time ranges; do not compare displayed time strings if timezones differ.

## 12. Building a Logs Dashboard That Accepts Drilldown Parameters

A logs dashboard can be designed as a shared target for multiple metric panels.

### 12.1. Input Variables

~~~text
environment
service
cluster
namespace
route
selected_time
~~~

Declare only the variables genuinely needed. For instance, the logs page may default to:

- environment: requires selecting one environment.
- service: allows Multi-value if users need to compare multiple services.
- cluster: All or one cluster.
- route: All or specific route.
- selected_time: solely to display/mark the clicked timestamp if passed.

### 12.2. Panel Queries Using Variables

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  |= "ERROR"
~~~

If `service` only permits one value and has no special regex characters, an exact matcher may fit better. When using Multi-value/All, configure matchers and All values consistently.

### 12.3. Preserving Scope from Links

If a production metric panel passes `environment=production`, the logs dashboard must not reset to `All` or another default environment. Verify:

- Query parameter `var-environment`.
- Whether the variable allows URL values.
- Whether the value is in the allowed list.
- Whether dependent variables refresh after `environment` changes.
- Whether the final query in Explore has the right selector.

### 12.4. Empty/All Behavior

If a link omits `service`, the destination page may use a default value, potentially making queries overly broad. Pick one policy:

- Require the user to select a service before running queries.
- Use controlled All scoped to the environment.
- Display a “no service filter selected” warning on the dashboard.

Never silently query the entire Loki tenant if a user opens a link missing variables.

## 13. Data Links: Variables to Know

Grafana supports interpolation variables for data links. Common ones include:

| Variable | Used For |
| --- | --- |
| `__value.raw` | Raw value of the point/field |
| `__value.numeric` | Numeric value when available |
| `__value.text` | Displayed text value |
| `__value.time` | Timestamp of the data point when available |
| `__field.name` | Current field name |
| `__field.labels.LABEL` | Label value of the field/series |
| `__data.fields.FIELD` | Value of another field in row context, per data frame structure |
| `__from`, `__to` | Current time range boundaries |
| `__url_time_range` | Query parameters preserving current time range |

Variable names and scopes can vary by visualization type/context. Use the **variable picker** in the data link editor instead of guessing.

### 13.1. Example Data Link from Series Labels

~~~text
/d/logs-overview/log-explorer?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&${__url_time_range}
~~~

### 13.2. Example Data Link from Table Row

~~~text
/d/logs-overview/log-explorer?var-service=${__data.fields["service"]}&var-environment=${__data.fields["environment"]}&var-route=${__data.fields["route"]}&${__url_time_range}
~~~

If row context or field names are wrong, values may be empty. Preview the link and click on real data to confirm.

### 13.3. Link URLs Require Encoding

Values like route `/api/orders?type=fast`, services with spaces, or labels with special characters must be properly URL-encoded. Use Grafana's macros/URL builder and inspect results; avoid manual string concatenation that can break query parameters or selectors.

## 14. Link to Explore or a Logs Dashboard?

| Destination | When Appropriate | Caveats |
| --- | --- | --- |
| **Loki Explore** | Free-form investigation, editing LogQL, changing range | Explore URL state/query format depends on version |
| **Logs dashboard** | Standardized on-call workflow with fixed variables and panels | Requires source/target variable mapping |
| **Logs panel on same dashboard** | Want to view metrics and logs side by side | Must synchronize variables/time range |
| **Data source correlation** | Linking from one source's data to another per config | Capabilities depend on Grafana version and plugin |

### 14.1. Explore Suits Open-Ended Investigation

Users can edit selectors, add `|=`, parsers, and filters. This is flexible, though it may yield broad or inconsistent queries across on-call shifts.

### 14.2. Logs Dashboards Suit Standardized Workflows

A target dashboard can include:

- Raw logs.
- ERROR logs by service.
- Log count over time.
- Parsed fields like level, route, trace ID.
- Ingestion lag or parser error panels if metrics exist.
- Links to Tempo when trace IDs exist.

Standardized dashboards help multiple responders start from the same scope and queries.

### 14.3. Logs Panels Alongside Metrics

If the same dashboard contains both Prometheus and Loki panels, shared variables can drive both sources. Verify that both data sources interpret the variables identically; `service` in Prometheus may need mapping to `service_name` in Loki.

## 15. Correlations and Exemplars

Metric-to-log correlation typically relies on **labels, variables, time range, and data links**. Some Grafana versions also support data source correlations to pass field values from one source into another source's query.

### 15.1. Data Source Correlations

Data source correlations can configure:

- Source data source.
- Field/value extracted from results.
- Target data source.
- Target query or URL using that value.

For instance, mapping the `service` label from metrics into a Loki selector. Check correlation configuration in your deployed Grafana version; not every datasource plugin supports every correlation type.

### 15.2. Exemplars Typically Connect Metrics to Traces

Prometheus histograms can store exemplars with trace IDs when instrumentation, exporter, backend, and Grafana are configured. Clicking an exemplar lets Grafana open the corresponding trace. This is a **metric → trace** path, not directly metric → log.

After opening a trace, you can continue to logs if:

- Logs contain the same trace ID.
- Tempo/Loki data sources are configured.
- Derived fields or data links are set up.

Do not assume every metric point has an exemplar or every request has a trace.

### 15.3. Trace ID Should Not Be a Metric Label

Do not add `trace_id` to counter/histogram labels solely to build links. This can cause metric cardinality to explode. Exemplars are the appropriate mechanism when supported; otherwise, keep trace IDs in logs/traces and link accordingly.

## 16. Checking Whether Metrics and Logs Share the Same Scope

A link can open successfully yet return unrelated data if dimensions do not match.

| Metric Query | Log Query | Mismatch Risk |
| --- | --- | --- |
| service=checkout | service_name=checkout | Mapping must be accurate |
| environment=production | No environment filter | Staging logs mix in |
| Group by service | Query logs by cluster | Missing service filter |
| Route label | Route parsed from body | Parser/field may be missing |
| Metric range 30m | Logs range 5m | Misses start of incident |
| Metric status 5xx | Logs level=ERROR | Two sets are not equivalent |
| 5m rate at t | Logs only at t | Does not cover rate lookback window |

### 16.1. HTTP 5xx Does Not Equal Log Level ERROR

An HTTP 500 might not emit a log at level ERROR; an ERROR log might occur in a request that still returns HTTP 200 via fallback. Both datasets must be cross-checked rather than treated as interchangeable.

### 16.2. Service Labels Are Not Always Identical to Service Names

Prometheus may use `service`, Loki `service_name`, and Kubernetes metadata `app`, `container`, or `k8s_*`. Mappings must be explicitly documented and tested against real services.

### 16.3. Grouping Metrics Drops Dimensions

If a metric query `sum by (service)` drops `route`, the data link cannot pass the lost route. To drill down by route, keep it in the query or build a separate detail panel.

## 17. Measuring and Interpreting Log Counts Semantically

Log counts help identify anomalous pattern surges, though they are not request counts by default.

### 17.1. Counting Log Entries

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "timeout" [5m]
  )
)
~~~

The unit is **log entries containing timeout within a 5-minute window**, grouped by service name.

### 17.2. One Request Can Emit Multiple Logs

A single request might log:

~~~text
request received
payment attempt started
payment timeout
fallback selected
request completed
~~~

One request produces five log entries. A count of five does not mean five requests.

### 17.3. Duplicates and Multiline Affect Counts

Duplicate ingestion inflates log counts. Multiline collectors merging multiple physical lines into one entry reduce counts compared to physical lines. Therefore, recognize that queries count **entries stored by Loki**, not file lines or unique business events.

### 17.4. Use Metrics to Measure Request Impact

If the goal is failed request count, use a properly instrumented counter:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[15m]
  )
)
~~~

This is the estimated counter increase over 15 minutes, not a log entry count. Compare it with LogQL counts to spot patterns while keeping the two units distinct.

## 18. Security and Permissions When Opening Drilldowns

A data link does not grant data access. Users still need:

- Dashboard/folder view permissions.
- Query permissions for the Prometheus or Loki data source.
- Appropriate tenant/namespace access.
- Explore permissions if opening Explore.
- Access policies for logs that may contain sensitive data.

### 18.1. Do Not Pass Secrets in URLs

URLs can be stored in browser history, logs, or shared. Never put into query parameters:

- API keys, bearer tokens, passwords.
- Session cookies or signed credentials.
- Emails, phone numbers, customer identifiers unless authorized.
- Request payloads or sensitive log content.

### 18.2. Data Links Do Not Replace RBAC

Hiding panels or removing links does not stop users with datasource permissions from querying directly. Enforce authorization in Grafana, the datasource proxy/backend, and the tenant layer.

### 18.3. Restrict Link Scope

Do not create links defaulting to the entire Loki tenant when a metric panel represents a single service. Pass appropriate environment/service and ensure query selectors are scoped. If variable values are missing, show a prompt to select values rather than running unexpectedly wide queries.

## 19. Troubleshooting: Link Opens Yet Returns No Logs

When clicking from a metric panel and the target returns No data, check in order:

1. **URL:** were `var-service`, `var-environment`, `from`, `to` query parameters passed?
2. **Interpolation:** were macros replaced with actual values or left as literal strings?
3. **Variable names:** do variable names on the target dashboard match?
4. **Label mapping:** was Prometheus `service` mapped to Loki `service_name`?
5. **Regex/multi-value:** does the selector use `=~` when multiple values are needed?
6. **Time range:** do log timestamps fall within the range?
7. **Rate window:** does the selected metric point have a lookback window longer than a single timestamp?
8. **Timezone/late arrival:** do entries have older timestamps or delayed ingestion?
9. **Query filters:** did `ERROR`, `timeout`, or JSON parsers accidentally exclude data?
10. **Data source/tenant:** does the link open the right Loki datasource and tenant?
11. **Permissions:** does the user have permission to query logs?
12. **Limits:** did line limits, query limits, or retention truncate results?

### 19.1. Test the Query Independently

Copy the final selector into Loki Explore and run it before blaming the data link. If the standalone query is also empty, the issue lies in mapping/time range/data/permissions. If Explore returns results while the link does not, inspect URL interpolation and dashboard variables.

### 19.2. Check Links from Tables

If a link from a Table row opens the wrong service:

- Check whether the data frame actually has a `service` field.
- Check whether the link context targets the right row or another field/series context.
- Inspect `data.fields` or field labels with the variable picker.
- Preview the URL across at least two rows with different services.

### 19.3. Check All

If a single service works while All returns No data or query errors:

- Check the All value (e.g., regex `.*`).
- Use an appropriate regex matcher.
- Constrain environment/tenant before expanding.
- Inspect stream/series count and query duration.

## 20. Investigation Scenario: Checkout and Payment Errors Rising Together

**Hypothetical scenario:** Production dashboard shows over 15 minutes that checkout has 8% HTTP 5xx and payment has 15%. The on-call engineer clicks the payment series to inspect logs.

### Step 1 — Record Signals

~~~text
Environment: production
Time range: 13:00–13:15 UTC
Service: payment
Metric: HTTP 5xx rate
Observed value: 15%
Rate window: 5m
~~~

These values are illustrative. In a real incident, record the exact absolute time range, data source UID, and actual query/labels.

### Step 2 — Click Data Link

The link passes:

~~~text
var-service=payment
var-environment=production
from=now-15m
to=now
~~~

Real Grafana URLs typically use epoch milliseconds or relative time in query parameters; the relative range above is illustrative. With a chosen dashboard time range, use macros/the link editor to preserve exact boundaries instead of manually typing time strings.

### Step 3 — Query Logs

~~~logql
{service_name="payment",environment="production"} |= "timeout"
~~~

Hypothetical results show many `upstream bank timeout` entries in that window. Record entry count, timestamps, pods, and request/trace IDs if available.

### Step 4 — Compare with Metrics

Metric 5xx rising alongside timeout logs is a correlation signal. Check further:

- Are timeout logs concentrated in one cluster/pod?
- Did error rates rise in payment or only checkout?
- Did request rate spike abruptly?
- Are logs duplicated or showing repeated retries?
- Does the time range include the rate lookback window?

### Step 5 — Assess Scope

If only one cluster shows timeout logs and rising 5xx metrics, scope may be localized to that cluster. If all clusters rise, a shared dependency hypothesis needs investigation.

### Step 6 — Write a Measured Conclusion

“Between 13:00–13:15 UTC, payment metrics show an HTTP 5xx rate of roughly 15%. Loki contains upstream timeout entries for the same service/environment in the corresponding window. Traces/dependency telemetry and cluster/provider checks are needed before determining root cause.”

## 21. Testing Data Links Before Sharing a Dashboard

| Test Case | Expected Result |
| --- | --- |
| Click service checkout | Target receives checkout service |
| Click service payment | Target receives payment, not retaining checkout |
| Click production | Environment remains production |
| Multi-value service | Regex selector matches the exact service set |
| All services | Query runs within selected environment scope |
| Click a Time series point | Timestamp/metric context passed when available |
| Dashboard range 30m | Logs open with the same range |
| Rate window 5m | Investigator knows to check lookback window |
| Route field | Route passed if query retains dimension |
| Late log | Findable via absolute range post-ingest |
| Viewer role | Link only opens permitted data |
| URL encoding | Services/routes with special characters do not break URLs |
| Missing variable | Does not run unexpectedly broad queries |
| Loki No data | Standalone query can isolate the cause |

## 22. Guided Lab

**Prerequisites:** Grafana with Prometheus and Loki data sources; learners have permissions to edit lab dashboards and Explore. If real data is unavailable, use lab-provided mock metrics/logs and clearly note verification limitations.

### Part A — Create Metric Panels with Dimensions

1. Create a Time series for request rate by service.
2. Create an error rate panel by service and environment.
3. If route metrics exist, create a Table by service + route.
4. Confirm labels remain present in the data frame.
5. Record the time range and rate window.

### Part B — Create Target Logs Dashboard

6. Create variables `environment`, `service`, `cluster`, and `route` if data exists.
7. Configure Loki queries using actual labels.
8. Add a raw logs panel and a log entry count panel if appropriate.
9. Name titles to distinguish log entries from request counts.
10. Test single, Multi-value, and All.

### Part C — Add Data Links

11. From the metric Time series, add a data link to the logs dashboard.
12. Pass service/environment from series labels.
13. Preserve the current time range.
14. From the Table, add row-level links with service/route.
15. If linking to Explore, create query state via Grafana's UI feature and test the URL.
16. Click at least two services and verify variable values on the target page.
17. Test URL encoding and Viewer permissions.

### Part D — Cross-Check Signals

18. Pick a window where 5xx metrics spike.
19. Open logs with matching service/environment/time range.
20. Locate relevant messages and record timestamp, pod, route, and trace ID if present.
21. Compare LogQL count against metric error count; explain why they may differ.
22. If Tempo exists, open a trace from a real trace ID and verify dependencies.
23. Test a late log or absolute time range in the lab if possible.

### Acceptance Table

| Criterion | Required Evidence | Result |
| --- | --- | --- |
| Metric scope | Service/environment/route preserved accurately | PASS / FAIL / NOT TESTED |
| Data link | URL opens target dashboard/Explore | PASS / FAIL / NOT TESTED |
| Variable mapping | Service/Environment passed accurately | PASS / FAIL / NOT TESTED |
| Time range | from/to preserves exact range | PASS / FAIL / NOT TESTED |
| Rate window | Lookback explained accurately | PASS / FAIL / NOT TESTED |
| Loki selector | Labels map accurately to schema | PASS / FAIL / NOT TESTED |
| Multi-value/All | Regex and scope work | PASS / FAIL / NOT TESTED |
| Log semantics | Entries not mislabeled as requests | PASS / FAIL / NOT TESTED |
| Impact | Scope described via metrics and logs | PASS / FAIL / NOT TESTED |
| Permissions | Viewer sees only permitted data | PASS / FAIL / NOT TESTED |
| URL safety | No secrets/PII in parameters | PASS / FAIL / NOT TESTED |
| Troubleshooting | No data traced per checklist | PASS / FAIL / NOT TESTED |

## 23. Self-Assessment Questions

### Question 1

Metric error rate rose 8%, and logs show many timeout lines. Can we conclude timeout is the root cause?

**Hint:** Not yet. This is correlation. Cross-check service, time window, traces, dependencies, and other possibilities.

### Question 2

Prometheus uses label `service`, while Loki uses `service_name`. Is passing `var-service` via a data link enough for the Loki selector to work?

**Hint:** Not automatically. The `service` dashboard variable must be mapped to the `service_name` Loki selector.

### Question 3

Why shouldn't `trace_id` be passed as a metric label?

**Hint:** Cardinality grows dramatically. Use exemplars when supported or keep trace IDs in logs/traces.

### Question 4

What lookback window does a `rate(counter[5m])` point at 13:05 have?

**Hint:** Roughly 13:00–13:05. Log correlation should cover that window and may expand for context.

### Question 5

LogQL count returns 200 entries, while Prometheus `increase` returns 80 failed requests. Is one source necessarily wrong?

**Hint:** No. One request can emit multiple log lines; duplicates, retries, and different filters also cause differences.

### Question 6

The link opens the right dashboard yet shows No data. What should be checked first?

**Hint:** URL variables, label mappings, time range, standalone selector in Explore, tenant, and permissions.

### Question 7

A metric query already ran `sum by (service)`. Can `route` be passed to logs?

**Hint:** No, if the query dropped `route`. Retain the dimension in the query or build a detail panel.

### Question 8

Should a logs dashboard default to opening All services when a link omits `service`?

**Hint:** Only if scope and permissions are controlled. Otherwise, prompt for a service selection or display a missing-variable state.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Metrics and logs use different label names without mapping | Link opens No data | Build a mapping table (`service`/`service_name`, `namespace`, etc.) |
| Dropping `service` in PromQL aggregation | Unknown which service to open logs for | Retain labels needed for drilldown |
| Passing `service` while omitting `environment` | Staging logs mix with production | Pass and filter `environment` |
| Keeping dashboard range while ignoring rate window | Misses logs prior to point timestamp | Check lookback window |
| Searching only at exact metric point timestamp | Misses logs in relevant window | Open an appropriate time range |
| Using `=` for Multi-value variables | Selector fails to match multiple services | Use regex matcher and formatter |
| Invalid regex in All value | Empty or overly broad query | Configure controlled All value |
| Manually assembling broken Explore JSON URL state | Explore fails to open right query | Create links via Grafana UI/share link |
| Using field macros in wrong context | Empty variable | Use picker and URL preview |
| Calling LogQL count a request count | Inaccurate impact assessment | Explicitly note log entries; use request metrics |
| Equating HTTP 5xx with log ERROR | Datasets do not align | Check semantics and instrumentation |
| Treating correlation as causation | Premature root cause conclusion | Cross-check traces/dependencies/changes |
| Failing to check late arrival | Missed logs | Absolute range, timestamps, and ingest |
| Link missing variable opens entire tenant | Broad and costly query | Enforce scope selection or bound All |
| Putting secrets/PII in URLs | Leaks via history/logs | Pass only safe labels and enforce RBAC |
| Using trace ID as metric label | Cardinality explosion | Use exemplars or logs/traces |
| Testing only one service | Link retains stale value on other rows | Test at least two services and routes |
| Not testing with Viewer | Link may exceed permission expectations | Test RBAC/data source permissions |
| Using one aggregate metric to infer users affected | Wrong impact unit | Use appropriate user/session sources if permitted |

## 25. Checklist Before Handing Over Dashboard

- [ ] Metric panels clearly show rate, error, duration, or resource signals.
- [ ] Queries retain labels required for drilldown.
- [ ] Label mappings between Prometheus and Loki are defined.
- [ ] Data links pass accurate service, environment, and needed dimensions.
- [ ] Links preserve time range or selected metric point timestamp in the proper context.
- [ ] Rate/increase windows are explained when investigating by point timestamp.
- [ ] Logs dashboard has variables and selectors matching the schema.
- [ ] Multi-value/All operate within permitted bounds.
- [ ] Explore links are built/tested with the target Grafana version.
- [ ] URL encoding does not corrupt labels/routes.
- [ ] No data has a check procedure covering standalone queries, tenant, permissions, and late arrival.
- [ ] Log entry counts are not mislabeled as request counts.
- [ ] Correlation is presented as evidence, not claiming causation prematurely.
- [ ] Paths exist to open raw logs and traces when needed.
- [ ] RBAC and datasource permissions are tested as Viewer.
- [ ] No secrets or PII exist in URL parameters.
- [ ] Query limits and cardinality are reviewed.
- [ ] Multiple services, routes, environments, and time ranges have been tested.
- [ ] Unverified items are marked NOT TESTED.

## 26. References

- [Grafana: Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/) — creating links from fields/series and using interpolation variables.
- [Grafana: Data link variables](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/#data-link-variables) — value, field, label, and time range variables in data links.
- [Grafana: Correlations](https://grafana.com/docs/grafana/latest/explore/correlations/) — configuring links across data sources in Explore.
- [Grafana Loki: Log queries](https://grafana.com/docs/loki/latest/query/log_queries/) — stream selectors, line filters, and pipeline stages.
- [Grafana Loki: Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/) — counting log entries and computing metrics from logs.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, and PromQL functions.

Menu names, variable interpolation, URL state, and correlation capabilities may vary by Grafana/data source plugin version. Verify using the link editor, query preview, and deployed data sources.

## 27. Key Takeaways

**Metrics show the magnitude and scope of anomalies; logs show specific events occurring within that scope.** A useful link must pass the right service/environment/route, preserve time range, and map labels accurately between Prometheus and Loki. For rate metrics, a point's timestamp represents a lookback window; logs must be inspected across that corresponding interval while accounting for event time and ingestion delay.

Use data links or dashboard variables to open Loki Explore/Logs dashboards, verify queries independently, and cross-check log entries against metric signals. Log count is not automatically request count; HTTP 5xx is not automatically log level ERROR; correlation does not prove causation. When assessing impact, state scope, units, time window, metric/log evidence, and remaining unknowns. This forms the foundation for moving from anomaly detection to controlled investigation without distorting data meaning.
