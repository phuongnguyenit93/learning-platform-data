# Choosing the Right Data Source and Evaluation Expression

A good alert starts from the operational question that needs to be answered. If you want to know whether users are completing checkout, request metrics and business outcomes are usually better suited than searching logs for error strings. If you want to know why requests are slow, traces and logs help pinpoint the slow dependency. If you want to detect that a batch job failed to publish data on time, a publish timestamp or heartbeat is usually clearer than job log volume.

Grafana Cloud can centralize multiple telemetry types such as metrics, logs, traces, and profiles. Choosing the right data source and evaluation expression ensures alerts reflect real impact, remain explainable, and stay stable when executed on a schedule. This lesson belongs to **DEVOPS_ALERTING_STRATEGY** and focuses on selecting the data source and turning that data into an actionable alert condition.

## 1. Start from the Question, Then Choose the Data Source

Before opening the query editor, write down a concrete operational question:

- Are users experiencing errors or timeouts?
- Is the good-request ratio violating the SLO?
- Has the p95 latency of a route spiked abnormally?
- Is a queue building up and processing slower than its deadline?
- Did a job publish new data on schedule?
- Are errors occurring only for a specific dependency, region, or user segment?

Each question needs a unit of measure, a scope, and an action. For example, "high CPU" is a resource signal; "checkout failing to complete transactions within the deadline" is a service impact. CPU may help explain the cause, but it is not necessarily the best condition to page on.

### Telemetry Source Types

| Source | Typical Data | Query Language | Best Suited For |
|---|---|---|---|
| Metrics | Counter, gauge, histogram, summary | PromQL or backend language | SLI/SLO, error rates, latency, saturation, queue age |
| Logs | Events with timestamp, severity, and attributes | LogQL for Loki; backend-specific query for others | Detecting event patterns, specific errors, diagnostic details |
| Traces | Spans, parent-child relationships, timing, and dependencies | TraceQL for Tempo | Investigating request paths, slow dependencies, span-level errors |
| Profiles | CPU, memory, and stack samples | Queries/filters of the profiling backend | Investigating resource consumption and code hotspots |
| Events / job state | Job runs, deployments, publishes, heartbeats | Data-source query or exported metrics | Deadlines, progress, batch status, and system changes |
| Cloud provider metrics | Load balancers, databases, queues, instances, and cloud services | PromQL-compatible or provider query | Health of cloud services and infrastructure dependencies |

In Grafana Cloud, Metrics are typically queried via a Prometheus-compatible backend, Logs via Loki/LogQL, and Traces via Tempo/TraceQL. Product names, features, and syntax may vary by integration or version. Verify the actual data source configured in your workspace before deploying a rule.

## 2. Choose Metrics for Quantitative Conditions

Metrics are the right default when the question can be expressed as numerical measurements over time. They support aggregation, rate calculation, percentiles, and threshold comparisons.

Common metric types:

- **Counter:** cumulative total of requests, errors, retries, or processed messages; typically used with `rate` or `increase`.
- **Gauge:** queue depth, active worker count, latest publish timestamp, open connection count.
- **Histogram:** distribution of latency or request size; percentiles can be computed from buckets.
- **Summary:** client-generated quantile statistics; requires understanding aggregation behavior before summing across instances.

Use counters for cumulative event counts, gauges for current state, and histograms when distribution analysis is needed. Do not use a gauge in place of a counter if you want to measure rate of occurrence; do not directly add quantiles from summaries across multiple instances as if they were histograms.

### Example: Request Error Ratio

Suppose metric `http_requests_total` has labels `service`, `route`, `environment`, and `status`. For production requests, the 5-minute error ratio is:

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    environment="production",
    status=~"5.."
  }[5m])
)
/
sum by (service, route) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Numerator and denominator must share the same measurement boundary, traffic type, and scope. If the SLI counts timeouts or certain 429s as bad requests, include those outcomes in the bad metric per contract rather than assuming all 5xx equals all errors.

Do not let a zero denominator be interpreted as a healthy service. Handle no-traffic or missing-telemetry conditions separately; if using a volume gate, keep an independent alert for critical low-traffic operations.

### Example: p95 Latency from Histogram

With histogram `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

This expression estimates p95 from buckets. The `le` label must be preserved when aggregating buckets; dropping it leaves the histogram without enough information to calculate quantiles. Keep only the labels needed for analysis to avoid creating excessive alert instances.

### Example: SLO Burn Rate

If the error budget ratio is 0.001 for a 99.9% SLO, burn rate equals the error ratio divided by 0.001. A rule can use a standardized recording rule:

~~~promql
service:checkout_error_ratio:rate5m / 0.001
~~~

Burn rate helps evaluate how fast the error budget is being consumed, but it must use the right SLI and SLO window. Do not apply a single hardcoded constant to every service.

## 3. Choose Logs When Detecting Specific Events

Logs are suitable when the alert condition is tied to a meaningful event, for example:

- A job emits a `publish_failed` message.
- A connector repeatedly rejects authentication.
- An application records schema or migration errors.
- A business operation fails with a specific cause category.

With Loki, LogQL typically starts with a stream selector using low-cardinality labels, then filters message content or parses structured logs.

### Example: Counting Failed Payment Events

~~~logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="production"}
    |= "payment_failed"
    [5m]
  )
)
~~~

If logs use stable JSON, you can parse fields:

~~~logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="production"}
    | json
    | event="payment_failed"
    [5m]
  )
)
~~~

This counts log events, not necessarily logical failed requests. One request can emit multiple logs; sampling or dropped logs can also make the count lower than reality. If you need an availability SLI, prefer request metrics instrumented at the proper boundary. Use log alerts to detect a specific class of events or failures and to enrich investigation context.

### Loki Labels and Cardinality

Use stable labels such as `service`, `environment`, `cluster`, or `region` for stream selection. Values such as request ID, user ID, order ID, or trace ID typically have very high cardinality; they belong in structured metadata or log content if supported by the backend, and should not be default stream labels.

Alerts from logs need count thresholds, time windows, and clear classification criteria. A single `ERROR` line may be a handled error or a client error with no service impact. Filter for operationally meaningful events and measure occurrences over a window.

## 4. Choose Traces to Understand Dependencies and Request Paths

A trace shows a request traversing services and child spans. It is useful for answering:

- Which service consumed the time?
- Which database, cache, or downstream API is slow?
- On which span in a trace did the error occur?
- Is a specific group of requests hitting an unexpected dependency?

With Grafana Tempo, TraceQL can filter traces by resource and span attributes. Illustrative example:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Syntax and attribute names depend on the Tempo version, instrumentation structure, and span schema. Check the data source's query editor to use the exact fields actually emitted.

### Traces Are Not Always the Best Source to Page On

Tracing commonly uses sampling. If only a subset of requests is retained, observed error trace counts do not equal actual failed requests. Tail sampling can prioritize error traces, but you still must understand the policy and retention limits. Therefore:

- Use request metrics or SLIs as the primary signal for availability and burn rate.
- Use traces to pinpoint dependencies, spans, and root causes.
- Use exemplars or links from metrics to traces to jump from an aggregate signal to concrete examples.
- Do not interpret trace counts as request counts when sampling is incomplete.

## 5. Profiles and Cloud Metrics Serve Different Questions

Profiles help locate code paths consuming CPU or memory; they are typically useful after latency or saturation has risen. Profiles do not directly prove users are experiencing errors. Use them as an investigative source or supporting signal.

Cloud provider metrics can measure connection counts, throttling, queue depth, storage latency, or load balancer state. They help monitor provider-managed dependencies. However, infrastructure metrics must be connected to service SLIs:

- High database connection count may indicate pressure, but a full pool does not automatically mean user impact.
- Increasing queue depth can be normal during peak hours; queue age or missed deadlines are usually closer to user experience.
- High instance CPU may not affect requests if headroom remains; low CPU also does not prove an API is available.

Choose metrics that show impact or an approaching limit, then use cloud metrics to identify the cause.

## 6. When Are Multiple Data Sources Needed?

An alert setup can have one primary source and multiple supporting sources. For example:

| Question | Primary Source | Supporting Sources |
|---|---|---|
| Is checkout failing beyond its SLO? | Request metrics | Logs, traces |
| Did a job publish before its deadline? | Publish timestamp/job state | Logs, queue metrics |
| Is the database slowing down the API? | API latency or error SLI | Database metrics, traces |
| Is a single region affected? | Region-partitioned SLI | Synthetic probes from multiple locations |
| Are new schema errors appearing after deploy? | Validation counter | Logs, deployment events |

You do not need to force every signal into one complex expression. A primary alert can fire on the SLI; dashboards and runbooks display the supporting sources for investigation. This keeps paging conditions understandable and avoids depending on too many backends.

### Combining Multiple Queries in Grafana

A Grafana-managed alert rule can query data sources and use expressions to process results. A common pipeline:

1. **Query A:** fetch error ratio by `service` and `route` from Prometheus.
2. **Expression B – Reduce:** extract a value to evaluate from the time series, such as Last or Max.
3. **Expression C – Threshold:** check whether value B exceeds the threshold.
4. **Alert condition:** choose C as the firing condition.

Choose the Reduce function based on the metric's semantics:

| Reduce Function | When Appropriate | Risk If Chosen Wrong |
|---|---|---|
| Last | Current state such as queue depth or a gauge | A noisy final sample can trigger an alert |
| Max | When you do not want to miss any spike in the window | A very brief spike can cause false positives |
| Min | Checking minimum values or availability probes | Can page on a single failed probe |
| Mean | Evaluating average level across the window | Can mask brief but severe spikes |
| Sum | Summing events or workload volume | Only valid when the query returns summable series |

If a query returns multiple series, Reduce is typically applied per series and labels are kept as alert dimensions. Do not drop important labels too early; collapsing every route/region into one number prevents on-call responders from seeing the scope of impact.

### Joins or Math Across Multiple Sources

Grafana expressions can perform arithmetic or join queries in supported cases. Before dividing or joining:

- Both queries must share the same units or be converted explicitly.
- Timestamps and time ranges must be compatible.
- Labels must match or be explicitly normalized.
- Do not join series on a non-unique label.
- Define behavior when one side has no data.

For example, dividing error count by request count from two different sources can be wrong if one counts logical requests and the other counts individual attempts. Prefer computing the SLI within a single source and measurement boundary; use a second source for cross-checking.

## 7. Choosing the Right Alert Rule Type

Grafana supports different alert rule management modes depending on the data source:

**Grafana-managed alert rule** is evaluated by Grafana Alerting. It can use queries from supported data sources and expressions to Reduce, Math, or Threshold. This fits when you need to combine data sources or use Grafana's notification policies and contact points.

**Data source-managed alert rule** is evaluated at a rule-capable backend, such as a Prometheus-compatible backend. Rules typically use that backend's query language and evaluation mechanism. This fits when you want rules managed close to the data, using recording rules or existing Prometheus workflows.

Not every data source supports both types. Provisioning capabilities, expressions, and no-data/error states depend on the Grafana version and plugin. Confirm which rule types are available before designing.

### Grafana-Managed Rule Example

A simple rule can have this structure:

~~~text
Query A: Prometheus
  Error ratio by service, route

Expression B: Reduce
  Input: A
  Function: Last

Expression C: Threshold
  Input: B
  Condition: Above 0.02

Alert condition: C
Pending period: 2m
Evaluation interval: 1m
~~~

This is a configuration outline, not a complete provisioning file. For multi-dimensional rules, inspect the preview to confirm each service/route produces the expected alert instance. Do not use dashboard variables or template variables that only exist when a user opens a dashboard; alert evaluation runs independently.

### Prometheus-Managed Rule Example

~~~yaml
groups:
  - name: checkout-sli
    interval: 1m
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum by (service, route) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                status=~"5.."
              }[5m])
            )
            /
            sum by (service, route) (
              rate(http_requests_total{
                service="checkout",
                environment="production"
              }[5m])
            )
          ) > 0.02
        for: 2m
        labels:
          severity: page
          owner_team: payments
        annotations:
          summary: "Checkout error ratio exceeds 2%"
          description: "Check checkout SLI, routes, and dependencies."
~~~

The example assumes the metric has the labels shown in the expression and all 5xx responses are considered bad. Thresholds, `for`, and evaluation interval must be calibrated to actual SLOs and traffic patterns.

## 8. Choosing Appropriate Query Ranges and Evaluation Intervals

A correct query with an inappropriate window can still produce poor alerts:

- Too short a window leaves `rate` with too few samples and causes oscillation.
- Too long a window delays detection.
- Too frequent an evaluation interval adds query load without improving signal quality.
- Insufficient query range lacks enough data to compute rates or percentiles.
- Mismatched dashboard ranges and alert evaluation ranges make preview results hard to compare.

For counters, `rate` needs enough samples within the range vector. Choose a window aligned with the scrape interval and traffic volume. For batch jobs, the window must cover the run schedule and allowed grace period. For per-minute synthetic checks, the alert must account for probe frequency and the desired consecutive failure count.

Consider:

| Component | Question |
|---|---|
| Scrape / ingest interval | How often does new data arrive? |
| Query range | Are there enough samples for a stable calculation? |
| Evaluation interval | How frequently does the rule need to be evaluated? |
| Pending period / `for` | How long must the condition persist before firing? |
| Recovery behavior | How long must conditions stay normal to resolve? |
| Data retention | Is there enough history for long windows and baselines? |

Do not set a pending period longer than the duration of errors users can tolerate. For severe incidents, use a separate fast guardrail rather than stretching the entire window.

## 9. Handling No Data and Error Properly

In Grafana Alerting, a query may return normal data, no data, or an execution error. These are distinct states:

- **Normal:** query returns results and the condition is not violated.
- **Pending/Firing:** condition exceeds threshold and persists for the configured duration.
- **No Data:** query runs but returns no matching series or data points.
- **Error:** query or evaluation fails.
- **Resolved:** condition has returned to normal per policy.

Never default No Data to Normal. If metrics vanish because an exporter died, an availability alert can go silent even though the system is broken. Conversely, a dataset with zero overnight traffic may not warrant paging.

### Designing No Data by Signal Type

| Signal | What No Data May Mean | Appropriate Action |
|---|---|---|
| Request metrics of a continuously active service | Exporter, scrape, or metric pipeline failure | Alert on telemetry health; cross-check ingress/synthetic probes |
| Scheduled batch metric | Job has not run, exporter missing, or no run scheduled | Compare against deadline and expected schedule |
| Synthetic check | Probe did not run or results were not ingested | Check probe runner and alert pipeline |
| Log query | No matching events or log ingestion interrupted | Check log volume/agent health and semantics |
| Trace query | No traces due to sampling or zero requests | Do not conclude the service is healthy solely from trace absence |

Separate "service is unhealthy" alerts from "unable to observe service" alerts. Both require attention, but they have different owners and runbooks.

### Checking for Missing Metrics

With a Prometheus-compatible data source, `absent_over_time` or the `up` metric can detect when telemetry is no longer scraped:

~~~promql
absent_over_time(
  http_requests_total{service="checkout"}[10m]
)
~~~

Or check target health:

~~~promql
up{job="checkout"} == 0
~~~

These expressions require real labels and targets. `up == 0` only catches targets that were scraped and failed; if a target disappears from service discovery, you must check series absence or discovery health.

## 10. Designing Consistent Labels and Units

Alert dimensions should be sufficient for routing and investigation:

- `service`: affected service.
- `environment`: production, staging, or other environment.
- `region`: geographic scope.
- `route` or `operation`: affected journey/API.
- `owner_team`: responsible team.
- `severity`: response level.

Labels must be stable, bounded, and free of sensitive data. Never put request IDs, user IDs, emails, raw URLs, or timestamps into labels. These fields increase cardinality and can generate excessive alert instances.

Units must also be consistent:

- Latency: seconds or milliseconds, converted explicitly.
- Throughput: requests/second or events/second.
- Queue age: seconds.
- Error ratio: ratio from 0 to 1 or percentage—do not mix both.
- Bytes/size: use consistent units between query and threshold.

If a query returns latency in seconds while the threshold is entered in milliseconds, the alert may never fire or always fire.

## 11. Using Recording Rules for Repeated Expressions

When multiple dashboards and alerts need the same SLI, consider a recording rule to compute it once and reuse it. This helps:

- Maintain a single canonical metric definition.
- Reduce repeated complex queries.
- Make comparisons between dashboards and alerts straightforward.
- Improve performance when the raw query is expensive.

Example recording rule:

~~~yaml
groups:
  - name: service-sli-recording
    interval: 1m
    rules:
      - record: service:request_error_ratio:rate5m
        expr: |
          sum by (service, route, region) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (service, route, region) (
            rate(http_requests_total[5m])
          )
~~~

The recorded metric name should describe the calculation and window. Document labels, units, traffic scope, and how errors are classified. Do not reuse a single recording rule if different services define "bad request" differently.

## 12. Process for Choosing a Source and Writing Expressions

Follow this sequence:

1. **State the impact:** describe what users or on-call responders need to know.
2. **Select the SLI:** request success, latency, freshness, queue age, or business outcome.
3. **Select the primary source:** metrics for continuous measurements; logs for specific events; traces for dependencies; events for job/deploy state.
4. **Verify schema:** metric/label names, log fields, span attributes, units, and owner.
5. **Write a small query:** filter to the right service/environment and inspect raw data first.
6. **Aggregate properly:** use `rate`/`increase`, histogram quantiles, `count_over_time`, or appropriate expressions.
7. **Check labels:** keep dimensions needed for routing and avoid high cardinality.
8. **Configure evaluation:** time range, interval, pending period, and recovery.
9. **Define No Data/Error:** explicitly set each state and telemetry alerting path.
10. **Test against history:** run the query across past incident windows and normal periods.
11. **Test delivery:** verify the alert reaches the right owner, contact point, and notification policy.
12. **Write the runbook:** list dashboards, queries, dependencies, and first actions.

## 13. Testing Expressions Before Enabling Paging

A query that looks good on a dashboard is not automatically fit for an alert. Before enabling a rule, verify:

- The query returns accurate series for each service, route, and region.
- Numerator and denominator share the same traffic scope and measurement boundary.
- Query units match the threshold.
- `rate` has enough samples and handles counter resets properly.
- Histograms retain the required bucket labels.
- Log queries count meaningful events, not every `ERROR` line.
- Trace queries are not misinterpreted as full request counts under sampling.
- The Reduce function matches the intent: Last, Max, Min, Mean, or Sum.
- Threshold direction and scale are right.
- No Data, Error, and metric absence are tested separately.
- Queries do not rely on dashboard variables or user sessions.
- Alert instances preserve labels required for routing and runbooks.

### Minimum Test Suite

| Scenario | Expected Outcome |
|---|---|
| Normal data | Rule stays Normal |
| Metric persistently above threshold | Transitions to Pending then Firing at the right times |
| Brief spike shorter than pending period | Does not page if policy requires persistence |
| Metric disappears | No Data or telemetry alert as designed |
| Data source error | Error state and appropriate notification channel |
| One route fails, others healthy | Only the affected route produces an alert instance |
| One region fails | Labels and routing preserve the right region |
| Data recovers | Resolved after recovery conditions |
| Query returns multiple series | Not mistakenly collapsed into a single alert |
| Receiver fails to deliver | Delivery failure is caught by a separate pipeline test |

## 14. Common Mistakes When Choosing Data Sources

| Mistake | Consequence | Improvement |
|---|---|---|
| Using log counts as request SLIs | One request logs multiple times or logs are sampled | Use request metrics at standard boundaries |
| Using trace counts as request counts | Sampling distorts ratios | Use metrics for SLIs, traces for investigation |
| Paging on CPU without impact | Many unactionable alerts | Tie saturation to latency, errors, or queue age |
| Query drops labels | Unknown which service/route/region is failing | Preserve necessary dimensions on alert instances |
| Joining two sources with different semantics | Wrong ratios or math | Normalize units, time, and measurement boundaries |
| Treating No Data as Normal | Telemetry loss silences alerts | Define No Data and telemetry health separately |
| Using raw IDs as labels | Cardinality and alert count explode | Use stable labels; keep IDs in logs/traces |
| Using dashboard variables in alerts | Standalone evaluation has no variable values | Write queries with explicit static labels and scope |
| Choosing Reduce Max for everything | A single brief spike triggers a page | Choose Reduce based on signal semantics |
| Not testing Error state | Data source outages go unnoticed | Simulate query errors and verify notifications |

## 15. Data Source and Expression Selection Checklist

### Data Source

- [ ] Operational question and user impact are clear.
- [ ] Data source provides telemetry at the right boundary and coverage.
- [ ] Metrics, logs, traces, profiles, and events are used in their proper roles.
- [ ] Sampling, retention, and ingest delay are understood.
- [ ] Schema, labels, fields, span attributes, and units are confirmed.
- [ ] Owner of the data source and ingestion pipeline is clear.

### Evaluation Expression

- [ ] Query covers the right service/environment/region scope.
- [ ] Formula and aggregations suit the metric type.
- [ ] No accidental division by zero or turning no data into zero.
- [ ] Labels needed for routing are preserved.
- [ ] Reduce, Math, and Threshold have clear semantics.
- [ ] Evaluation interval, time range, and pending period are appropriate.
- [ ] No Data and Error behaviors are defined.
- [ ] Recording rules exist if the calculation is reused repeatedly.

### Operations

- [ ] Replayed query against normal and incident historical data.
- [ ] Tested metric absence and data source errors.
- [ ] Alert has an owner, dashboard, and runbook.
- [ ] Contact point and notification policy are confirmed.
- [ ] Tested both firing and resolved notifications.

## 16. Self-Check Exercise

A checkout service has three signals:

- Prometheus metrics record 12,000 requests in 5 minutes, of which 240 returned bad results.
- Loki contains 600 log lines containing the string `payment_failed`.
- Tempo stores 150 error traces, but tracing samples 20% of requests.

**Question 1:** Which source is best suited to calculate the request error ratio?

**Suggested Answer:** Prometheus metrics, because they count requests at a defined measurement boundary. The error ratio is 240 / 12,000 = 2%.

**Question 2:** Can we conclude from the log count that 600 payment requests failed?

**Suggested Answer:** No. A single request may emit multiple log lines; logs may also be sampled or missing. Event semantics and correlation must be verified before treating logs as request counts.

**Question 3:** Can we divide 150 error traces by 12,000 requests to calculate the error ratio?

**Suggested Answer:** No. Tracing only samples 20%, so observed traces are not complete error request counts. Use traces to investigate spans and dependencies.

**Question 4:** If a Grafana query returns No Data, can we assume checkout is healthy?

**Suggested Answer:** No. Check real traffic, scraping/ingestion, the data source, and synthetic journeys. No Data is a distinct observability state.

**Question 5:** For a Grafana-managed rule, what should happen after Query A?

**Suggested Answer:** Reduce appropriately for the time series semantics, preserve needed labels, and apply a Threshold with matching units. Inspect the preview for each alert instance and test both No Data and Error states.

## Key Takeaways

Choose data sources based on the operational question: metrics for SLIs and quantitative measurements, logs for events, traces for paths and dependencies, profiles for resource investigation, and events for job state and changes. Choose expressions based on data semantics, keep units and labels consistent, understand sampling and ingest delay, and define No Data/Error as explicit states. An alert should rely on an explainable primary source, while other sources provide supporting evidence and runbook context. Test queries against normal data, incidents, metric absence, and data source failures before enabling paging.
