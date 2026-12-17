# Selecting Signals by Traffic, Errors, Latency, and Saturation

## 1. Why Choose Signals Before Building a Dashboard?

A useful Grafana dashboard starts from an operational question: **is the service serving users normally, and if not, where should we check first?** Having hundreds of metrics does not guarantee an answer. A dashboard containing only CPU, RAM, and pod counts can read "green" while customer payments repeatedly fail; conversely, high CPU may be a completely normal load-processing state.

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, we design dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. In the **Dashboard Design Thinking** chapter, the approach is to **select signals based on user symptoms and system capacity**, and only then decide on panels, queries, variables, and investigation paths. The four signal groups are commonly called the *Four Golden Signals*:

| Signal | Question to answer | Typical metrics | Units / display style |
| --- | --- | --- | --- |
| **Traffic** | How much work is the system receiving and processing? | Requests/second, messages/second, jobs/minute | `req/s`, `msg/s`; time series chart |
| **Errors** | How much work fails to achieve the desired outcome? | Failed request ratio, failed job count, timeout rate | `%` and errors/second; time series/stat |
| **Latency** | How long must users wait? | p50/p95/p99 response time, queue wait time | `ms`/`s`; time series, quantiles |
| **Saturation** | How close are resources or processing limits to full? | In-flight/capacity, queue depth/drain capacity, CPU throttling | `%` capacity, queue length; time series |

This is a **question-framing framework**, not a rule that every service has exactly four metrics. An HTTP API, a Kafka consumer, and a database can require very different representative measures. Rising latency does not guarantee saturation; rising errors can stem from a dependency or a new deployment. The four signals surface trends and seed hypotheses, while verification requires logs, traces, and system context.

## 2. Define Observation Scope and What "Work" Means

Before writing PromQL, write down:

1. **Subject:** user, business journey, endpoint, service, or infrastructure cluster? For checkout, successful payments may matter more than average cluster health.
2. **Unit of work:** an HTTP request, RPC call, processed message, or confirmed order? Distinguish "accepted," "in progress," and "completed successfully."
3. **Denominator:** count only eligible requests covered by the service commitment, or include health checks, synthetic traffic, and retries? The denominator of an error rate must be defined stably.
4. **Breakdown dimensions:** production/staging, region, cluster, service, normalized endpoint (`/orders/{id}` rather than raw IDs), operation, consumer group. Pick only labels with diagnostic value and bounded cardinality.
5. **Windows and baselines:** peak hours, normal baseline periods, SLIs/SLOs if present, plus deploy or traffic-shift events.

For example, for a checkout service, operational questions might be: is payment requests/sec fluctuating; what is the 5xx/timeout ratio; is p95 exceeding the user-experience target; are payment workers nearly out of concurrency slots? For a consumer, "traffic" is message ingestion/processing rate and "latency" may be **how long a message waits before being processed**, not HTTP latency.

**Rule:** select signals based on **observable symptoms and required decisions**, instead of putting every available metric onto a single screen.

## 3. Traffic: Workload Volume and Shape

Traffic shows the demand the system is serving. HTTP APIs usually use request rate (RPS); data pipelines use events/sec; batch systems use completed jobs/min. Several metrics carry distinct meanings:

| Signal | What does it help distinguish? |
| --- | --- |
| Incoming requests/sec | Inbound demand rising, dropping, or disappearing abnormally |
| Successful requests/sec | Actual ability to deliver outcomes, especially when errors spike |
| Requests by route/operation | Whether an abnormal business flow is masked by total traffic |
| Accepted/completed jobs/sec | Whether producers outpace consumer processing |
| In-flight requests | Tasks currently executing at an instant; this is a pressure signal, not throughput |

With Prometheus, counters like `http_requests_total` should be converted into rates via `rate()` rather than plotting cumulative counts. Assuming the metric has labels `service`, `environment`, `status`, and two Grafana variables `$service` and `$environment` select **one value** at a time:

```promql
sum(
  rate(http_requests_total{
    service="$service", environment="$environment"
  }[$__rate_interval])
)
```

`$__rate_interval` is the rate window suggested by Grafana based on query resolution and scrape interval; use it for Prometheus time series panels. The panel unit is **requests/second**. To compare routes, replace the total sum with `sum by (route) (...)`, provided `route` is a normalized, bounded-cardinality label.

**How to read it:** falling traffic can result from lost customers, gateway blocking, upstream outages, or simply the end of peak hours. Traffic rising alongside errors and latency tells a different story from traffic dropping alongside errors. Traffic is therefore essential context for the next two signals, rather than a standalone health verdict.

## 4. Errors: Measuring Impact on Outcomes

Errors must be defined from the standpoint of committed work. For APIs, 5xx codes typically represent server failures; timeouts, broken connections, invalid payloads, or wrongly rejected transactions can also degrade user experience without necessarily appearing in 5xx counters. 4xx codes are often expected client input errors, though cases like 429 may count against availability under a system's SLO. Hence there is no blanket rule that "all 4xx are fine" or "all 5xx are all errors."

Two charts answer different questions: **errors/sec** shows failure volume over time, while **error ratio** shows quality relative to traffic. Error count does not necessarily equal affected users because one user may issue multiple requests or retries. For instance, 10 errors/sec out of 10,000 requests/sec versus 10 errors/sec out of 20 requests/sec represent vastly different impact levels.

Example 5xx ratio (%) for a service, assuming the same counter and eligible request set in numerator and denominator:

```promql
100 *
(
  sum(rate(http_requests_total{
    service="$service", environment="$environment", status=~"5.."
  }[$__rate_interval]))
  or vector(0)
)
/
sum(rate(http_requests_total{
  service="$service", environment="$environment"
}[$__rate_interval]))
```

`or vector(0)` renders 0 when no 5xx series exist within the selected scope. When there is **no traffic at all**, the denominator is 0 or absent: display/read this as **insufficient data to determine error rate**, not as "0% healthy." If instrumentation uses `code`, `http_response_status_code`, or a business error definition, adapt the query to the actual metric.

For critical endpoints or tenants, include breakdowns along **operationally meaningful** groups; a service-wide error rate can mask a broken route. Never use `user_id`, request ID, or raw URLs as metric labels to prevent time-series explosion. For SLIs, specify the **eligible** request set and **good** criteria rather than inferring SLO compliance from a raw HTTP error panel alone.

## 5. Latency: Measuring User Wait Time

Latency must be measured between meaningful start and end points. HTTP server duration measures only server-side processing; client end-to-end latency also includes network, gateway, retries, and rendering. For consumers, queue wait time and processing time are distinct quantities. Panel titles should therefore state *which step's latency* is measured.

Averages (mean) often hide slow tails: a small fraction of very slow requests can frustrate users while the average looks fine. Quantiles p50/p95/p99 reveal the distribution, but are reliable only with enough samples. Avoid comparing the p99 of a low-traffic endpoint with the p99 of a high-traffic system as if they carry equal statistical certainty.

Suppose the application exports a **classic Prometheus histogram** `http_request_duration_seconds_bucket` with labels `le`, `service`, `environment`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="$service", environment="$environment"
    }[$__rate_interval])
  )
)
```

This query computes bucket-estimated p95, returning **seconds**; set the Grafana unit to the corresponding time unit (`s`, or auto-scaled to `ms`). Do not average per-pod p95 values: quantiles cannot be summed or averaged that way. To see which routes are slow, retain `route` in `sum by (le, route)` and display per route, provided the histogram includes that label and route count is bounded.

**Note on metric types:** this formula applies to *classic histograms*. Native histograms aggregate without `le`; client-side summary quantiles cannot be arbitrarily aggregated across instances. Verify the metric type and whether buckets match real latency ranges before finalizing the panel. Place traffic near p95 to spot low-sample windows where quantiles lose precision.

## 6. Saturation: Pressure Relative to Serving Capacity

Saturation indicates a resource or limit approaching the point where queues, latency, or errors increase. **High utilization is not automatically saturation**: 85% CPU can be fine if headroom remains, whereas 30% node CPU can accompany throttled pods hitting a CPU limit. Measure pressure **relative to actual limits**.

| System type | Pressure signals to consider | Related signs |
| --- | --- | --- |
| API or worker pool | In-flight requests / concurrency limit, queue waiting time | Latency rises before timeouts |
| Container CPU | Throttled time/periods, CPU usage vs. quota | CPU limit stretches processing duration |
| Memory | Memory working set vs. limit, OOM/restarts | Failed requests or pod restarts |
| Database | Active connections / max connections, pool wait time, lock waits | Query delays, timeouts |
| Message consumer | Backlog, oldest message age, consume rate vs. produce rate | Processing delay climbs steadily |
| Disk/network | I/O queue, latency, connection count, packet drops vs. capacity | Throughput stalls despite rising load |

Suppose an application exports two **illustrative gauges** with matching labels per instance: `app_worker_inflight` (active tasks) and `app_worker_capacity` (concurrent capacity):

```promql
100 *
app_worker_inflight{service="$service", environment="$environment"}
/
app_worker_capacity{service="$service", environment="$environment"}
```

The panel displays **% capacity per instance**; preserve the `instance` label when viewing multiple workers. These are example metrics, not default Grafana/Prometheus metrics. If both sides have different label sets, adjust vector matching after checking real data. Sustained 95% utilization alongside growing queues and rising p95 is much stronger saturation evidence than CPU utilization alone. A queue can also grow even when workers are not full due to a slow dependency or lock contention; inspect traces and logs in that case.

## 7. Combining All Four Signals to Form Hypotheses

Signals are most valuable when **aligned on the same time axis**. The table below offers investigative clues, not definitive diagnoses:

| Concurrent observations | Initial hypothesis | Check next |
| --- | --- | --- |
| Traffic ↑, p95 ↑, saturation ↑ | Processing capacity not keeping pace with load | Queues, concurrency, CPU throttling, connection pools |
| Traffic flat, errors ↑ sharply, saturation normal | Faulty deploy, config change, or dependency | Deployment annotations, error logs, errored traces |
| Traffic ↓ abnormally, few server errors | Requests may be blocked upstream or at gateway | Gateway, load balancer, client-side metrics |
| Traffic ↑, errors low, p95 steady, saturation has headroom | System may be absorbing load well | Keep monitoring trends and headroom |
| Traffic low, p99 jumps sharply, few samples | Statistical noise or a few genuinely slow requests | Histogram sample counts, exemplars, specific traces |
| Consumer input ↑, completed rate flat, backlog/age ↑ | Processing falling behind or slow dependency | Worker concurrency, retries, downstream latency |

An incident discovery flow can be expressed as:

```mermaid
flowchart TD
    A[Detect SLI shift or user report] --> B[Align traffic, errors, latency side by side]
    B --> C{Signs of saturation?}
    C -->|Yes| D[Check queues, quotas, pools, and dependencies]
    C -->|No or unclear| E[Check deploys, config, upstream, business errors]
    D --> F[Drill down to logs and traces]
    E --> F
    F --> G[Verify hypothesis, remediate, monitor recovery]
```

Do not infer causation from chart sequence alone. If p95 rises right after a deploy, that is a signal to inspect the deploy, not sufficient proof to roll back.

## 8. Turning Signals into an Actionable Grafana Dashboard

An initial **service** dashboard layout can consist of three panel groups:

| Section | Suggested panels | Purpose / next path |
| --- | --- | --- |
| **User symptoms** | RPS; error rate (%); errors/s; p50/p95/p99 latency | Spot shifts, weigh impact against traffic |
| **Probable causes** | Worker capacity; queue age/depth; CPU throttling; DB pool wait | Check saturation sources, locate involved components |
| **Investigation** | Top errored/slow routes table; links to Explore, Loki, Tempo; deploy annotations | Move from aggregated numbers to specific events and requests |

Follow this sequence:

1. **State the question before the panel.** E.g., "Is checkout failure rate rising relative to traffic?" → choose error ratio and errors/sec. If you cannot picture an action when a panel changes color, consider removing it from the main screen.
2. **Verify data sources and metrics.** Test queries in Grafana **Explore** against Prometheus; check series, labels, scrape gaps, counter/gauge/histogram semantics, and reconcile figures with instrumentation.
3. **Standardize time, units, and titles.** Time series share time range, timezone, and clear units (`req/s`, `%`, `ms`, `s`). Avoid putting two incompatible unit scales on one axis in misleading ways.
4. **Create bounded variables.** Prefer `environment`, `cluster`, `namespace`, `service`, `route` if labels actually exist; use single-select when sample queries assume one service. When multi-select is enabled, change `=` to `=~` and retain `by (service)` when comparing; avoid summing unrelated services and calling it "checkout p95."
5. **Add grounded thresholds.** Color thresholds and alerts should come from SLOs, capacity limits, or validated baselines—not 80% CPU or 500 ms for every service. Under sparse traffic, add minimum-sample or no-data checks before interpreting or alerting.
6. **Design drill-down paths.** From error or p95 panels, link to Explore preserving variables and time range; open Loki logs, find Tempo traces via trace ID/exemplar where configured. The dashboard should point to the next investigative step.
7. **Check cost and correctness.** Restrict high-cardinality labels; avoid overly broad series scans and excessively fast auto-refresh. For common heavy queries, consider metrics-backend recording rules before Grafana transformations.

**PromQL and transformations serve different purposes:** compute `rate`, histogram aggregations, and error denominators semantically at the query source. Grafana transformations suit renaming fields, sorting tables, combining display outputs, or formatting data; joining series with mismatched labels or scrape intervals can yield empty rows or wrong figures. Always verify results in Explore before trusting a panel for decisions.

## 9. Using Metrics, Logs, and Traces Together

Metrics typically answer **when, how much, where**; logs provide **specific messages/events**; traces show **which steps a request took and where time went**. They need consistent linking labels/context (`service`, `environment`, `route` in metrics; `service_name`/resource attributes in telemetry; `trace_id` in logs if available). Actual label names depend on the pipeline and do not automatically match across Prometheus, Loki, and Tempo.

For instance, when the dashboard shows rising checkout errors, open Loki Explore using the deployed pipeline's labels/fields. The following query is **illustrative only** for a log stream with label `service_name` and JSON logs containing `level`:

```logql
{service_name="checkout"} | json | level="error"
```

Filter logs by the incident window, route, request ID, or trace ID if those fields exist. To inspect a slow request, follow exemplars on histogram metrics or trace ID links in logs to open the Tempo trace; inspect spans, dependencies, retries, and wait times. An illustrative TraceQL query when Tempo receives service resource attributes and span status:

```traceql
{ resource.service.name = "checkout" && status = error }
```

Trace search results depend on instrumentation, sampling, and retention: **finding no trace does not prove the request did not happen**. Similarly, `error` log line count is not automatically the failed request rate; one request may emit many logs or none. Operational error rates should take their denominator from consistently measured metrics or business events.

## 10. Practice Scenario: Slow Checkout at Peak Hours

Suppose in an illustrative system, between 09:20 and 09:35, the dashboard records:

| Signal | Before 09:20 | After 09:20 |
| --- | --- | --- |
| Requests/sec | About 100 | About 260 |
| 5xx error rate | 0.2% | 2.5% |
| p95 server latency | 180 ms | 1.4 s |
| Worker concurrency | 45% capacity | 97% capacity, queue growing |

A sound investigation verifies which route drove the RPS increase, whether error rate shares the same scope as the traffic metric, and which workers are nearly out of slots. Next, inspect traces of slow requests to determine whether time is spent in queues, database, payment gateway, or in-service logic; check logs for timeouts/retries; check concurrent deploy and capacity changes. If traces show most time waiting for DB connections, blindly adding workers could exhaust the DB pool faster. After remediation, monitor **all four signals** to verify whether errors, latency, and pressure truly recovered.

Here, traffic provides context; errors/latency show user impact; saturation guides capacity investigation. **A hypothesis becomes a conclusion only after verification** with concrete metrics and traces.

## 11. Common Mistakes

| Mistake | Impact | How to avoid |
| --- | --- | --- |
| Watching only CPU/RAM, ignoring errors and latency | Blind to business incidents | Put user-facing signals at the top of the dashboard |
| Counting raw errors without traffic | Misjudges scale and impact ratio | Place errors/s next to error rate (%) and RPS |
| Plotting `http_requests_total` directly as rate | Monotonic counter and resets skew charts | Use `rate()`/`increase()` with an appropriate window |
| Averaging p95 across multiple instances | Invalid aggregated quantile | Sum buckets before `histogram_quantile()` |
| Relying on p99 with only a few requests | Noisy charts, weak conclusions | Check sample count, consider longer windows or trace data |
| Merging all routes/services into one line | Hides errors on critical flows | Provide bounded breakdown by route/service |
| Calling CPU utilization saturation | Easy to misdiagnose bottlenecks | Combine quotas, throttling, backlog, pool wait |
| Treating 0 traffic as 0% errors and declaring healthy | Masks lost connectivity or dropped requests | Include a traffic panel and handle no-data states |
| Using too many dynamic labels or panels | Expensive queries, hard to scan | Pick stable labels, focus on actionable questions |

## 12. Lesson Completion Checklist

A dashboard has well-chosen signals when an operator can:

- State **which user/work** is measured and which requests enter the denominator.
- Name an appropriate metric for each signal—**traffic, errors, latency, saturation**—and explain its unit/window.
- Read errors and latency **alongside traffic**, spotting low-sample or missing-data conditions.
- Choose useful breakdowns (`environment`, `service`, `route`) without creating high-cardinality labels.
- Use Explore to validate queries, pivot from panels to logs/traces to test hypotheses, and separate measured facts from unknowns.
- Connect thresholds, SLIs/SLOs, and actual capacity before applying colors or alerts.

**Self-check exercise:** For an active service, write four questions matching the four signals; choose metrics and PromQL for traffic, error rate, p95 (if a histogram exists), and one saturation signal with a clear limit. Build four panels sharing the same time range, and simulate a case where traffic rises while p95 holds steady, then a case where traffic is steady while errors rise. For each case, write down **the hypothesis, data to verify in Loki/Tempo, and the next action**, rather than concluding from one panel alone.
