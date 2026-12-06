# The Four Golden Signals: Latency, Traffic, Errors, and Saturation

To know whether a service is healthy, operations teams must observe signals that reflect both user experience and the system's capacity to serve. A common approach is tracking the **Four Golden Signals**: **latency, traffic, errors, and saturation**.

For `DEVOPS_ALERTING_STRATEGY`, these four signals form the foundation for designing actionable alerts. They help answer four distinct questions:

- How fast or slow is the service responding?
- How much work is the service processing?
- How much work is failing?
- How much capacity does the service have left to keep processing?

No single signal fully describes service health. Rising traffic can be normal growth or a sign of overload; rising latency can appear before error rates increase; high saturation can warn of risk before users notice a problem. You must observe them together, tied to SLIs/SLOs and each service's context.

## 1. Latency

Latency is the time needed to complete an operation provided by the service. For a synchronous API, this is usually the time from receiving a request to sending a response. For a business operation, clearly define the start and end points—for example, from when a user confirms payment until they receive the final result.

### Measuring latency properly

Do not rely solely on average response time. A small number of very slow requests can severely impact users while being masked by a large volume of fast requests. Examine the latency distribution and percentiles such as:

- **p50:** half of all requests complete within this time or faster; reflects the typical experience.
- **p90/p95:** shows the group of requests slower than most of the rest.
- **p99:** helps observe the slow tail, often useful for critical APIs or business flows.

Histograms are a common choice when aggregating latency across multiple instances. With Prometheus, p99 can be calculated from histogram buckets:

```promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

The example above assumes the histogram metric has a `service` label and is collected consistently. Buckets must be granular enough around the SLO threshold; if buckets are too sparse, the estimated percentile will be inaccurate. Do not average per-instance p99 values to produce a service-wide p99. Aggregate the histogram buckets first, then calculate the percentile.

Latency should also be analyzed by request type or endpoint. A search API may tolerate a different latency than a payment confirmation API. Aggregating all endpoints into one number allows a high-traffic endpoint to mask a low-traffic but critical flow.

### Common pitfalls

- **Distinguish duration of successes vs. failures:** a request that fails quickly can make average latency look better while the actual experience worsens. Track latency alongside error rate and, when needed, separate successful and failed requests.
- **Choose the right measurement point:** duration at the gateway, application, and full user journey can differ. The SLI must reflect what the service commits to.
- **Account for load and sample size:** p99 at very low traffic can fluctuate wildly. Use a longer window or a minimum sample threshold to avoid alerting on a few isolated requests.
- **Distinguish processing latency from wait time:** in asynchronous systems, time spent in a queue can make up most of the total completion time. Measuring only worker processing time misses the wait experienced by users or downstream systems.

### When to alert?

Alert when latency of a critical flow exceeds an SLO-tied threshold for a sustained period, or when latency rises rapidly and risks consuming the error budget. Thresholds must reflect service commitments and impact; do not use one generic p99 threshold for every endpoint.

## 2. Traffic

Traffic is the volume of work a service must process per unit of time. For HTTP APIs, it is usually measured in requests per second (RPS). For other systems, appropriate units might be:

- Messages received or processed per second.
- Jobs enqueued or completed per minute.
- Transactions, events, or records processed within a period.
- Concurrent connections or active sessions, if that drives load.

For example, total RPS for a service over 5 minutes can be calculated as:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Traffic helps clarify current workload scale and provides the denominator for interpreting other signals. A 1% error rate at 100 requests/second corresponds to about one error per second; the same ratio at 100,000 requests/second corresponds to about 1,000 errors per second. The same percentage can represent vastly different absolute impacts.

### Both traffic spikes and drops need attention

Sudden traffic spikes can result from valid campaigns, seasonality, a large customer, retry storms, or abnormal traffic. If demand exceeds available capacity, latency and saturation typically rise as well. Check the rate of increase, distribution by endpoint/tenant/region, and serving capacity.

Unusual traffic drops can also indicate an incident. For example, a gateway failing to forward requests, misconfigured DNS, a stalled event stream, or users being unable to connect. If you only alert on high load, the operations team may miss situations where a service stops receiving work altogether.

Do not set naive alerts like "low RPS" for all hours. Traffic varies by hour, day of week, seasonality, and user behavior. Compare against an appropriate baseline, operating schedule, or independent source such as upstream call volume. For low-traffic systems, a synthetic check can be more useful than waiting for real requests to arrive.

### When to alert?

Alert on traffic when there is an operationally meaningful anomaly, such as a sharp drop during hours the service should be active, or a surge beyond tested capacity. Clearly define the baseline and applicable schedule. If there is no specific action to take when RPS changes, keep this metric on a dashboard for context instead of paging on-call.

## 3. Errors

Errors represent the ratio or count of operations that fail to complete as expected. Errors can be expressed as:

- Ratio of failed requests to total requests.
- Absolute error count within a time period.
- Ratio of incomplete business transactions.
- Counts of timeouts, exhausted retries, or messages routed to a dead-letter queue.

For HTTP APIs, the 5xx response ratio is often an important signal:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Metric and label names in the example are illustrative conventions; actual systems may name them differently. Ensure the numerator and denominator share the same service scope, endpoint, time window, and request classification. When the denominator is zero, the expression may not return a useful value; alerting rules must handle zero-traffic cases separately.

### Define errors by service behavior

Not every HTTP 4xx response is a service error. `400` may indicate invalid user input; `401` may indicate an unauthenticated user; `404` may be a valid result per the API contract. Conversely, a request returning `200` can still be a business failure if the payload indicates the transaction was rejected or processing did not complete.

Therefore, define errors according to each operation's contract and expectations. You may need separate metrics for:

- Technical errors caused by the service or dependencies.
- Business failures that the system commits to handling successfully.
- Valid rejections due to permissions, rate limits, or user input.
- Timeouts, retries, and final failures after exhausting retry attempts.

Do not let retries hide errors. If an operation has to retry three times before succeeding, the final response ratio may look fine while the system burns extra resources and increases latency. Track both retry counts and final success ratios when retries are operationally significant.

### Combine error ratio and absolute error count

Error ratio shows the relative severity of failures; absolute error count shows the scale of impact. At low traffic, a single error can spike the ratio without needing a page. At high traffic, a small ratio can still generate thousands of errors. Consider both alongside the criticality of the business flow and the SLO.

## 4. Saturation

Saturation describes how close a resource or component is to its serving capacity limit. It is a signal about remaining **headroom**: how much additional work the system can absorb before performance degrades or requests are rejected.

Resources and bottlenecks that commonly require observation include:

- CPU: utilization, CPU wait time, and allocated CPU limits.
- Memory: available capacity, memory pressure, swap, or risk of OOM kills.
- Disk: free space, read/write throughput, and I/O latency.
- Connections: connection pools, active connections versus limits.
- Queues: queue depth, age of the oldest message, and wait time before processing.
- Workers/threads: busy workers, idle workers, and wait time to acquire a worker.

For example, average CPU utilization per instance can be estimated from idle CPU time:

```promql
1 - avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
```

A value close to `1` means CPU is almost always busy during the measurement window. However, high CPU does not automatically mean an incident: compute-intensive tasks can legitimately use high CPU. Check latency, queues, throttling, and spare capacity at the same time.

For memory, `MemAvailable` is usually more useful than looking solely at used memory because the operating system can use free RAM for cache. For containers, check cgroup memory limits and the corresponding working set; node-level figures do not show whether an individual container is close to its own limit.

For disks, `rate(node_disk_io_time_seconds_total[5m])` signals the fraction of time the device was busy during the window. For networking, byte transmission rates can be compared against link capacity if the interface capacity is accurately known. These measurements depend on the exporter, hardware, storage type, and capacity calculation; do not apply one generic percentage threshold across all environments.

### Alert before hitting the limit

If you wait until a resource reaches 100% before alerting, the on-call team may not have enough time to respond. Choose thresholds based on estimated time to exhaustion, rate of load growth, and time required to scale or shed load. For disk space, you may care about both percentage remaining and data growth rate; for queues, care about backlog growth rate and message age.

No single saturation threshold fits every component. 85% CPU can be normal for a steady workload, whereas 85% connection pool usage can be risky if connections are held open for a long time and bursts occur frequently. Thresholds must be grounded in load testing, real limits, and service behavior.

## 5. Reading the four signals together

The four signals become most useful when placed side by side. The following table illustrates common interpretations:

| Observation | Possible interpretation | Investigation direction |
|---|---|---|
| Latency rising, errors rising, CPU or pool near saturation | Service may have hit its capacity limit | Identify the bottleneck resource, check load, limits, and dependencies |
| Traffic surges, then latency rises | Load growth may exceed spare capacity | Check traffic source, endpoint distribution, autoscaling, and queues |
| Traffic drops suddenly, CPU also drops | Requests may not be reaching the service | Check gateway, DNS, upstream, routing, and synthetic checks |
| Latency rising, errors not yet rising | System may be degrading before failing | Check queues, I/O, dependency latency, and tail percentiles |
| Errors rising while CPU is low | Possible application, config, auth, or dependency error | Inspect error types, logs, traces, deployments, and dependency status |
| Saturation rising while latency/errors are stable | Headroom may still remain or high load is normal | Check trend, time to limit, and spare capacity |

These correlations are investigative hypotheses, not conclusive proof of root cause. For instance, rising errors alongside low CPU does not rule out a CPU issue on one individual instance or a bottleneck in a downstream dependency. Break metrics down by service, instance, endpoint, zone, or dependency when needed, while avoiding excessively high-cardinality labels.

## 6. From signals to actionable alerting rules

An alerting rule must specify at least: the signal being measured, applicable scope, threshold, evaluation window, pending duration, severity, owning team, and remediation guidance. The following example illustrates how to structure four Prometheus rules. Metrics, thresholds, and baselines are examples only; replace them with actual figures and service SLOs before deployment.

```yaml
groups:
  - name: api-golden-signals
    rules:
      - alert: ApiHighTailLatency
        expr: |
          histogram_quantile(
            0.99,
            sum by (le, service) (
              rate(http_request_duration_seconds_bucket{service="api"}[5m])
            )
          ) > 0.8
        for: 10m
        labels:
          signal: latency
          severity: page
          team: api
        annotations:
          summary: "API p99 latency exceeds threshold"
          description: "p99 has been above 800 ms for 10 minutes. Check SLIs, endpoints, and dependencies."
          runbook: "/runbooks/api/high-latency"

      - alert: ApiTrafficDropped
        expr: |
          (
            sum(rate(http_requests_total{service="api"}[5m]))
            /
            sum(rate(http_requests_total{service="api"}[5m] offset 1d))
          ) < 0.5
          and
          sum(rate(http_requests_total{service="api"}[5m] offset 1d)) > 1
        for: 10m
        labels:
          signal: traffic
          severity: warning
          team: api
        annotations:
          summary: "API traffic dropped sharply compared to the same time yesterday"
          description: "Current RPS is below half of the reference baseline. Check upstream and operating schedule."
          runbook: "/runbooks/api/traffic-drop"

      - alert: ApiHighErrorRatio
        expr: |
          (
            sum(rate(http_requests_total{service="api", status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="api"}[5m]))
          ) > 0.02
          and
          sum(rate(http_requests_total{service="api"}[5m])) > 1
        for: 5m
        labels:
          signal: errors
          severity: page
          team: api
        annotations:
          summary: "API 5xx error ratio is elevated"
          description: "5xx ratio exceeds 2% with traffic greater than 1 request/second."
          runbook: "/runbooks/api/high-error-ratio"

      - alert: ApiHighCpuUtilization
        expr: |
          1 - avg by (instance) (
            rate(node_cpu_seconds_total{mode="idle", service="api"}[5m])
          ) > 0.9
        for: 15m
        labels:
          signal: saturation
          severity: warning
          team: platform
        annotations:
          summary: "CPU on API serving instance is near saturation"
          description: "CPU utilization exceeded 90% for 15 minutes. Correlate with latency, throttling, and load."
          runbook: "/runbooks/platform/cpu-saturation"
```

These rules show how attaching a `signal` label distinguishes intent, but that does not mean every system should page at the exact `severity` shown in the example. Latency and error alerts usually tie directly to user experience and can be routed to the service on-call team. Traffic drop alerts should be evaluated against operating schedules and baselines. CPU alerts may fit warning severity if there is no impact yet or no urgent action required.

Notes when applying these examples:

- Comparing traffic with `offset 1d` is only a simple baseline. Services with seasonality or day-of-week differences should use a better baseline; exclude maintenance windows and periods with no expected activity.
- A minimum RPS condition avoids error ratio spikes from tiny sample sizes, but does not fit every low-traffic flow. Critical low-traffic flows may need synthetic checks or absolute error counts.
- CPU metrics must be properly joined to instances and services. If the exporter lacks a `service` label, establish appropriate target/label mappings in the scrape configuration or use corresponding application metrics.
- The examples use classic histograms with `_bucket`. If your system uses native histograms or a different metric schema, adjust the queries accordingly.
- Duration and percentage thresholds must be validated with production data, load testing, and SLO targets; do not copy them verbatim into production.

## 7. Choose windows, thresholds, and priority levels

Signals can fluctuate naturally. A window that is too short makes alerts sensitive to spikes; a window that is too long delays detection for on-call. The `for` duration requires the condition to persist long enough before the alert fires, which also increases detection delay. Balance these based on how fast incidents unfold and the required response time.

For SLO-bound alerts, error budgets and burn rates can decide urgency rather than relying solely on a static metric threshold. Burn rate indicates how fast the error budget is being consumed relative to the rate allowed by the SLO. A sustained high burn rate may warrant an immediate page; a small, brief uptick may only need monitoring. Multiple time windows help catch both rapid failures and prolonged degradation while reducing false alarms from brief fluctuations.

Choose priority levels based on impact and action:

- **Page:** significant user impact or risk of violating the SLO in the short term; requires immediate on-call response.
- **Warning/ticket:** signs of risk or need for investigation during business hours, without waking the on-call team.
- **Dashboard:** useful for understanding trends and providing context, without a clear actionable condition yet.

Priority should not be determined solely by signal name. High CPU is not a page by default; a business flow whose latency exceeds its SLO may require a page even when CPU, RAM, and traffic all look normal.

## 8. Put signals into operation

Before enabling an alert, verify that the metric exists, units and labels are right, data is not missing, and the query returns sensible results under normal load. Test edge cases including zero traffic, disappearing instances, metric resets, and a component failing to emit metrics. An empty query result does not necessarily mean the system is healthy.

Every alert needs an owner and a runbook. The runbook should specify which dashboard to open, how to confirm impact, initial investigation questions, safe mitigations, rollback criteria, and how to verify recovery. For alerts spanning multiple components, route to the team responsible for taking the first action; dependent teams can be brought in during incident handling.

When multiple rules fire together, use stable labels such as `service`, `team`, `environment`, and `signal` to group notifications belonging to the same service or incident. Inhibition can suppress lower-severity alerts while a higher-impact alert is active, but it must be scoped strictly to the matching service and environment so unrelated incidents are not hidden. Reducing notifications must never hide data needed for investigation.

Finally, test the entire pipeline: induce the trigger condition in a test environment, confirm the rule transitions to firing, Alertmanager receives the alert, grouping/inhibition works as expected, the right team receives the notification, and the runbook link opens. Then restore normal conditions, confirm the alert resolves, and check that no unexpected repeat notifications occur. A rule with valid PromQL that never reaches the responsible person is not yet a complete operational alert.

## 9. Four-signal design checklist

For each critical service or business flow, verify:

- **Latency:** are you measuring the actual journey to protect; tracking p95/p99 and separating critical endpoints?
- **Traffic:** are you measuring the right unit of work; detecting both sudden surges and abnormal drops against an appropriate baseline?
- **Errors:** does the error definition match the service contract and business outcomes; reviewing error ratio, absolute counts, and retries?
- **Saturation:** have real bottlenecks, limits, and headroom been identified; do alerts trigger early enough to act?
- **Actionability:** does each alert have a clear threshold, window, owner, severity, runbook, and routing channel?
- **Testing:** have you verified end-to-end delivery from metric to notification, recipient, and resolved state?

The Four Golden Signals provide a balanced picture: latency and errors reflect serving quality, traffic describes workload volume, and saturation indicates remaining capacity to handle demand. When measured accurately, interpreted in context, and tied to concrete actions, these signals help operations teams detect degradation early, prioritize by SLO, and reduce noise for on-call engineers.
