# Distinguishing Absolute, Ratio, and Rate-of-Change Thresholds

A good alert threshold helps the operations team recognize when a signal has become concerning and requires action. There are several ways to define thresholds: comparing a value against a fixed number, comparing a ratio between two quantities, or tracking how fast a quantity is changing. Each approach answers a different question and fits different kinds of risk.

In the operational alerting strategy `DEVOPS_ALERTING_STRATEGY`, choosing the right threshold type keeps alerts aligned with service health, SLOs, and user impact. An absolute CPU threshold can detect resource exhaustion. An error ratio can reflect request quality. A backlog growth rate can warn that a queue is about to outpace processing capacity. Evaluation windows and pending durations determine which signals are sustained enough to wake up the on-call responder.

After this lesson, you will be able to:

- Distinguish absolute thresholds, ratio thresholds, and rate-of-change thresholds.
- Choose a threshold type suited to the metric, unit, and risk being detected.
- Compute ratios properly, including when traffic is low or the denominator is zero.
- Use PromQL to express conditions based on values, ratios, and slopes.
- Select query windows, pending durations, and recovery conditions to reduce noisy alerts.
- Combine multiple threshold types to detect incidents early while keeping alerts actionable.

## 1. Three Threshold Approaches, Three Different Questions

The three threshold types can be summarized as follows:

| Threshold type | Question | Example |
|---|---|---|
| Absolute | Has the current value crossed a specific limit? | Free disk space below 10 GB |
| Ratio | How much does one quantity represent out of a related total or limit? | 5xx request ratio above 3% |
| Rate of change | How fast is the quantity increasing, decreasing, or approaching a limit? | Backlog growing faster than 20 messages per second |

No single threshold type is always best. One service may need all three:

- Absolute thresholds detect when a disk is running out of space.
- Ratio thresholds detect request quality degradation even as traffic fluctuates.
- Rate-of-change thresholds detect a rapidly growing backlog before it hits a hard limit.

Start with the risk you need to detect and the action the on-call responder needs to take. Only then choose the metric, formula, window, and threshold value.

## 2. Absolute Thresholds: Comparing Against a Specific Limit

An absolute threshold compares a metric value to a predefined number. The condition can be greater than, greater than or equal to, less than, or less than or equal to.

Examples:

- Available filesystem space below 10 GB.
- Queue depth exceeding 20,000 messages.
- Active connections reaching 450.
- p95 latency exceeding 800 ms.
- Hardware temperature exceeding the manufacturer's operating limit.

An illustrative Prometheus query for available filesystem space:

    node_filesystem_avail_bytes{
      mountpoint="/var/lib/app",
      fstype!~"tmpfs|overlay"
    } < 10 * 1024 * 1024 * 1024

This condition compares available bytes against 10 GiB. You must target the right filesystem and exclude irrelevant virtual or temporary mounts. On a system with multiple volumes, you can group by `instance` and `device` to route alerts to the proper owner.

### When Are Absolute Thresholds Appropriate?

Absolute thresholds work well when the value itself has a clear operational limit:

- Remaining space must not fall below the minimum required to write logs or create temporary files.
- Active worker count must not fall below the minimum needed to process work.
- Queue depth must not exceed memory limits or configured bounds.
- Available connections must remain sufficient for expected peak load.
- An SLI has a specific agreed limit—for example, p95 not exceeding 500 ms.

Absolute thresholds are easy to explain: what is the current value, what is the limit, and how much headroom remains. They are a strong choice when limits stem from physical capacity, quotas, configuration, or explicit commitments.

### Limitations of Absolute Thresholds

A single fixed number may not fit every instance or every point in time:

- 10 GB free may be plenty for a 20 GB volume, but far too little for a 10 TB volume.
- 90% CPU may be normal for a short batch job, but dangerous for a latency-sensitive API.
- A queue of 5,000 messages may be normal with fast workers, but alarming with slow workers and time-sensitive messages.
- A fixed latency limit may overlook the difference between interactive endpoints and background tasks.

When capacity or workloads differ, normalize thresholds per resource group or use a ratio relative to capacity. Do not lump targets with different characteristics under one threshold just because they share a metric name.

## 3. Ratio Thresholds: Putting Values in Context

A ratio threshold compares one quantity against a related total, denominator, or capacity. The common formula is:

\[
\text{Ratio}=\frac{\text{Numerator}}{\text{Denominator}}\times 100\%
\]

Examples:

- Failed requests over total requests.
- Busy CPU time over total CPU time.
- Memory in use relative to the container limit.
- Active connections relative to pool capacity.
- Used disk space relative to total disk space.

Ratios often help compare targets of different scales. 5 GB free means something very different on a 10 GB volume versus a 10 TB volume; the percentage of space used shows how close each volume is to filling up.

### Request Error Ratio

For an API, an error ratio can be calculated from the error request rate divided by the total request rate:

    (
      sum by (service) (
        rate(http_server_requests_total{
          service="checkout",
          status=~"5.."
        }[5m])
      )
      /
      sum by (service) (
        rate(http_server_requests_total{
          service="checkout"
        }[5m])
      )
    ) > 0.03

This illustrative expression detects a 5xx error ratio above 3% over a 5-minute window. Metric names and `status` labels depend on application instrumentation. You must clearly define which responses count as failures under the service contract; not every 4xx response is an operational error.

A high ratio from very few requests may not represent meaningful impact. For instance, one failed request out of one total request yields a 100% error rate, yet only one user was affected. Conversely, a 1% error rate on a service handling millions of requests per minute can be a major incident.

Therefore, an error ratio can be combined with a minimum traffic condition:

    (
      (
        sum by (service) (
          rate(http_server_requests_total{
            service="checkout",
            status=~"5.."
          }[5m])
        )
        /
        sum by (service) (
          rate(http_server_requests_total{service="checkout"}[5m])
        )
      ) > 0.03
    )
    and on (service)
    sum by (service) (
      rate(http_server_requests_total{service="checkout"}[5m])
    ) > 5

In this example, the alert only evaluates a 5xx ratio above 3% when the request rate exceeds 5 requests per second. The minimum traffic threshold must match the service; a low-traffic API or a scheduled job may require a different evaluation approach.

### Percentage vs. Percentage Points

Distinguish percentages from percentage points:

- An error rate rising from 1% to 2% is an increase of 1 percentage point.
- The relative increase is 100%, because the new rate is double the old rate.

This distinction matters when describing rate of change or comparing against a baseline. Saying "the error rate increased by 1%" can be ambiguous: did it rise by one percentage point, or by 1% relative to the prior rate? Alerts and dashboards should display the calculation clearly.

### Zero Denominators and Low Traffic

If the denominator is 0, the ratio is undefined. Never automatically treat this case as 0% errors or a healthy service. At least three states must be distinguished:

1. Traffic is present and the error rate is low.
2. There is no traffic, as expected.
3. There is no data because scraping, the exporter, or the telemetry pipeline failed.

For a service expected to receive continuous requests, a zero-traffic state may require its own alert. For a batch job that only runs on a schedule, having no requests most of the time is normal; monitor whether the job starts and finishes on schedule instead.

## 4. Rate-of-Change Thresholds: Detecting Trends Before Limits Are Hit

Rate-of-change thresholds focus on the direction and speed at which a metric changes over time. Instead of asking "how many messages are in the queue right now?", they ask "how many messages per second is the queue growing by?" Instead of only looking at used capacity, they ask "how fast is space being consumed?"

A simple form is the slope:

\[
\text{Rate of change}=\frac{\Delta \text{Value}}{\Delta \text{Time}}
\]

For example, a backlog grows from 2,000 to 5,000 messages in 60 seconds:

\[
\frac{5,000-2,000}{60}=50\text{ messages/second}
\]

If processing speed does not scale up accordingly, the queue may soon exceed its limit. Rate-of-change thresholds let the on-call team spot the trend before the absolute threshold is reached.

### Using the Right Function for Each Metric Type

For monotonically increasing counters such as total requests or total errors, use `rate()` to calculate the average per-second rate of increase over the window:

    sum by (service) (
      rate(http_server_requests_total{service="checkout"}[5m])
    )

For gauges representing current state such as queue depth, you can use `deriv()` to estimate the slope:

    deriv(queue_depth{queue="orders"}[10m]) > 20

In this example, the condition detects when queue depth is growing faster than 20 messages per second based on the estimated slope over a 10-minute window. The unit of the result is metric units per second. Verify that `queue_depth` is a gauge and has sufficiently regular samples before using `deriv()`.

Do not use `deriv()` on cumulative counters like `requests_total`. Counters can reset when a process restarts; `rate()` is designed to handle counter resets within a window. Conversely, `rate()` is not appropriate for calculating the slope of a gauge representing a current value.

### Relative Growth Rate

Sometimes relative growth compared to a baseline is more useful than absolute slope. For example, errors rising from 1 to 10 per second is a 10x increase, whereas rising from 10,000 to 10,009 per second is nearly negligible relative to total traffic.

You can compare the current average against an earlier average:

    (
      avg_over_time(queue_depth{queue="orders"}[5m])
      /
      clamp_min(
        avg_over_time(queue_depth{queue="orders"}[5m] offset 1h),
        1
      )
    ) > 1.5

This condition detects when the current 5-minute average exceeds 1.5x the 5-minute average from one hour ago. `clamp_min()` prevents division by zero when the baseline is 0; however, it does not replace understanding what the baseline means. If a queue is normally 0, a small change can produce a huge ratio. Combine this with an absolute threshold or a minimum growth-rate threshold.

### Predicting Time to Limit

When you know the current value, the limit, and the rate of change, you can estimate the time remaining before reaching the limit:

\[
\text{Time to limit}=
\frac{\text{Limit}-\text{Current value}}
{\text{Growth rate}}
\]

For example, a volume has 30 GB free, the operational limit is 5 GB, and disk usage is growing by 1 GB per hour. The estimated time to the limit is 25 hours if the growth rate holds steady.

This estimate is helpful for scheduling cleanup or capacity expansion. It is only reliable over intervals where the growth rate is relatively stable. A log burst or batch job can change the rate sharply; surface the underlying assumptions and update the estimate as new data arrives.

## 5. Choosing Threshold Types by Risk

| Risk to detect | Usually appropriate threshold type | Complementary signals |
|---|---|---|
| Filesystem running out of space | Absolute: remaining bytes | Used ratio and space growth rate |
| API experiencing elevated errors | Error ratio | Minimum request rate and SLO |
| CPU nearing capacity | Busy CPU ratio or quota used | Run queue, throttling, latency |
| Queue nearing overflow | Absolute: backlog vs. limit | Backlog growth rate and drain rate |
| Connections nearing pool limit | Absolute or pool utilization ratio | Waiters, acquire timeouts, and connection growth rate |
| Service degrading rapidly after deploy | Rate of change vs. baseline | Error ratio, latency, and deploy markers |
| SLO burning quickly | Burn rate vs. error budget | Multiple time windows and user impact |

A useful rule of thumb is to use absolute thresholds for hard limits, ratios for quality or relative utilization, and rates of change for trends. If a risk needs multiple perspectives, combine conditions to raise signal confidence.

For example, a queue alert might page only when the backlog is both significantly high and steadily growing:

    queue_depth{queue="orders"} > 10000
    and
    deriv(queue_depth{queue="orders"}[10m]) > 20

The first condition confirms the backlog is already large; the second confirms it is still growing rapidly. If the queue is large but draining steadily, the on-call team may only need to observe. If the queue is growing fast while still very small, you can send a low-priority alert or track the trend.

## 6. Choosing Time Windows and Pending Durations

A threshold is only meaningful when you know over what period the data is evaluated and how long the condition must persist. Distinguish these concepts:

- **Evaluation interval:** how often the system evaluates the rule, e.g., every 30 seconds.
- **Range window:** the span of data used to compute the metric, e.g., a 5-minute rate.
- **Pending duration:** how long the condition must remain continuously true before the alert transitions to firing; in Prometheus, usually configured with `for`.
- **Recovery behavior:** how the system confirms the condition has cleared and handles resolved notifications.
- **Notification timing:** when and how often notifications are sent after an alert reaches the routing system.

These intervals solve different problems. The range window smooths data. The evaluation interval determines check frequency. The pending duration filters brief breaches. Notification timing controls alert delivery and repeats.

### Short Windows vs. Long Windows

Short windows catch fast changes but react easily to noise. Long windows are more stable but can delay detection.

| Window | Pros | Cons | When to use |
|---|---|---|---|
| Short, e.g., 1–5 minutes | Fast incident detection | Prone to fluctuation, sensitive to low samples | Immediate-impact incidents with abundant data |
| Medium, e.g., 5–15 minutes | Balances speed and stability | May miss or delay very short incidents | General operational alerts |
| Long, e.g., 30–60 minutes | Identifies sustained degradation | Can miss brief spikes or detect slowly | Trends, tickets, and confirming persistence |

Window length must match traffic volume and metric resolution. An API handling thousands of requests per second has enough samples to evaluate error ratios within a few minutes. A service receiving only a few requests per hour needs a longer window or a dedicated synthetic signal.

### Pending Duration and Flap Prevention

Pending duration requires the condition to stay true for a period before the alert transitions to firing. Example:

    groups:
      - name: service-thresholds
        rules:
          - alert: CheckoutHighLatency
            expr: |
              histogram_quantile(
                0.95,
                sum by (le, service) (
                  rate(http_server_request_duration_seconds_bucket{
                    service="checkout"
                  }[5m])
                )
              ) > 0.8
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout p95 latency is above the threshold
              description: Verify request volume, affected routes and dependencies.

This example illustrates alerting when p95 exceeds 0.8 seconds over a 5-minute window and stays above threshold for 5 minutes. Actual total detection time also depends on the evaluation interval, when the breach began, and how metrics are collected. If a 5-minute window already smooths the signal, adding an overly long pending duration can make the alert arrive late.

Pending duration does not replace hysteresis. Hysteresis uses different activation and recovery thresholds to avoid rapid on/off flapping when a metric oscillates around a threshold. For example, an alert activates when free space drops below 10 GB and only recovers when free space exceeds 12 GB. That gap creates a stability band.

### Multi-Window: Confirming Both Speed and Persistence

For incidents that can impact users, you can require a condition to hold across both a short and a long window. For instance, the error ratio exceeds the threshold over 1 hour and still exceeds it over the last 5 minutes. The long window confirms meaningful degradation; the short window confirms the condition is still active.

This combination works well for SLO burn rates and error ratios. However, do not pile on windows and conditions without a clear hypothesis. Each added condition should improve confidence or help distinguish a specific failure mode.

## 7. Hysteresis and Recovery Thresholds

If the same threshold is used for both activation and recovery, a metric oscillating around the limit can cause the alert to continuously cycle between firing and resolved. Hysteresis sets two distinct levels:

- Activation threshold: a condition severe enough to start alerting.
- Recovery threshold: a condition that must improve past a certain level before being considered stable.

Example with hardware temperature:

- Activate when temperature exceeds 80°C.
- Recover when temperature drops below 75°C.

Example with disk capacity:

- Activate when free space drops below 10 GB.
- Recover when free space rises above 12 GB.

The gap between the two thresholds should reflect metric noise, rate of change, and risk. Too small a gap fails to filter oscillations; too large a gap keeps alerts open even after the issue is resolved.

In Prometheus, an alert condition typically returns to inactive once the expression stops returning matching time series. You can design expressions or external logic to create a recovery band; also check `keep_firing_for` behavior if your Prometheus version supports it. Do not assume every alerting system implements hysteresis the same way.

## 8. Building Thresholds from Real Data

Do not pick a threshold simply because it is a popular number on the Internet. An appropriate threshold should be grounded in:

1. **Service objectives:** relevant SLOs, SLAs, and critical user journeys.
2. **Technical limits:** capacity, quotas, timeouts, connection pools, hardware limits, and needed headroom.
3. **Baselines:** normal behavior by hour, day, season, and workload type.
4. **Mitigation capability:** how long the on-call team takes to receive the signal and act.
5. **Cost of false alerts:** unnecessary wake-ups and the risk of ignoring real alerts.
6. **Test data:** simulated load, incident drills, and observed traffic surges.

A practical workflow:

- Collect data across multiple representative operational cycles.
- Classify normal periods, planned high-load periods, and actual incidents.
- Identify the point where the service starts degrading—for instance, where latency climbs steeply or queues stop draining.
- Choose an initial threshold with enough headroom to act before hitting hard limits.
- Run the alert in observation mode or send it to a test channel to measure frequency and detection delay.
- Adjust windows, pending durations, and recovery thresholds based on evidence.
- Re-evaluate after changes to capacity, traffic patterns, or SLOs.

A baseline is not always a fixed constant. A service may have different daytime and nighttime loads. If using dynamic thresholds based on seasonality or the same hour of previous days, ensure the baseline model does not learn from prolonged incidents or normalize degraded performance.

## 9. Combining Multiple Threshold Types While Keeping Alerts Understandable

A rule can combine multiple conditions, but the on-call responder needs to understand why the alert fired. Each condition should have a clear purpose:

- Primary condition confirms the risk.
- Secondary condition filters out low-impact cases.
- Trend condition confirms the situation is worsening.
- Time condition filters out brief spikes.

Example for an API:

- 5xx ratio exceeds 3%.
- Request rate exceeds a minimum floor.
- Condition persists for 5 minutes.
- Optionally add SLO burn rate to determine severity.

Example for a filesystem:

- Free space below 10 GB.
- Or used percentage above 90% for sufficiently large volumes.
- Disk growth rate indicates reaching the minimum threshold within 2 hours.
- Ticket or page depending on time remaining and auto-expansion capability.

Avoid creating one long expression that is hard to explain. If conditions represent distinct risks, create separate alerts with appropriate names, severities, and runbooks. A single alert driven by many unrelated causes can leave the recipient unsure where to begin investigating.

## 10. Testing Thresholds and Timing

Before putting a rule into on-call rotation, test both activation and recovery timing:

| Case | How to test | Expected result |
|---|---|---|
| Value just below threshold | Feed test data below the limit | Alert does not fire |
| Value above threshold briefly | Create a spike shorter than pending duration | Alert does not page if policy requires persistence |
| Value above threshold persistently | Keep condition true longer than pending duration | Alert transitions to firing on time |
| Ratio at low traffic | Send a few requests and one error | Volume guard prevents noisy ratio alert |
| Zero denominator | Stop test traffic or simulate missing data | No traffic and telemetry failure are distinguished |
| High rate of change at low value | Create an upward trend from a low baseline | Low-severity or trend alert per policy |
| Large value that is decreasing | Create a large backlog and let workers drain it fast | Trend condition stops paging once risk decreases |
| Recovery around threshold | Oscillate metric inside the hysteresis band | Alert does not flap on and off |
| Data stops updating | Temporarily pause scraping in test environment | System flags missing data per policy |
| Routing and runbook | Trigger a test alert and trace receiver | Right team receives actionable message and guidance |

Use a test environment or bounded synthetic data. Do not exhaust resources or intentionally inject errors in production just to test thresholds.

## 11. Common Mistakes

- **Using absolute thresholds across systems with different capacities.** The same value may be safe for a large instance yet dangerous for a small one.
- **Using ratios without checking the denominator.** One error in one request gives a 100% rate; inspect volume and impact alongside it.
- **Confusing percentages with percentage points.** Specify clearly whether a change is relative or an absolute difference.
- **Applying rate of change to the wrong metric type.** Counters require `rate` or `increase`; gauges are suited to `deriv` where appropriate.
- **Alerting on trends from a zero baseline.** Relative growth can be infinite or huge even when the absolute value is trivial.
- **Windows that are too short.** Low-sample or noisy metrics can trigger constant pages.
- **Windows or pending durations that are too long.** Alerts arrive after users have already suffered major impact.
- **Missing recovery thresholds.** Alerts oscillate around a single limit and generate repeated notifications.
- **Combining multiple causes into one obscure rule.** Responders cannot tell which condition fired or what to check.
- **Not testing no-data cases.** Missing telemetry can be misinterpreted as zero errors.
- **Failing to recalibrate after system changes.** Capacity, traffic, SLOs, and application behavior change over time.

## 12. Self-Check

1. When should you use an absolute threshold instead of a ratio?
2. Why does a 100% error rate from a single request not necessarily warrant a page?
3. How do you distinguish an increase of 2 percentage points from a 2% relative increase?
4. Why use `rate()` for counters and `deriv()` for gauges?
5. A queue depth is at 2,000 and growing by 100 messages per second. Why might rate of change be more useful than an absolute threshold?
6. How do range window, evaluation interval, and pending duration differ?
7. What problem does hysteresis solve when a metric oscillates around a threshold?
8. Which states should be tested before enabling an alert for on-call?

**Answer hints:** Absolute thresholds fit hard limits and units with direct meaning; ratios fit comparisons against a total or capacity, provided the denominator is checked. A 100% error rate from one request may have minimal impact, so volume or user-scope conditions are needed. A 2 percentage point increase is the direct difference between two percentages; a 2% relative increase is proportional to the initial value. Cumulative counters need `rate` or `increase`; gauges representing current values can use `deriv` to estimate slope. A fast-growing queue signals it may soon hit its limit even if the current value is not large yet. Range window is the data used to calculate the metric, evaluation interval is how often the rule runs, and pending duration is how long the condition must hold before firing. Hysteresis creates separation between activation and recovery thresholds. You should test threshold boundaries, pending duration, low traffic, no data, upward/downward trends, recovery, and routing.

Absolute, ratio, and rate-of-change thresholds complement one another. When chosen to match the risk, paired with suitable windows and pending durations, verified for recovery behavior, and tested end-to-end across the notification path, the operations team can detect incidents early while keeping signals clear and actionable.
