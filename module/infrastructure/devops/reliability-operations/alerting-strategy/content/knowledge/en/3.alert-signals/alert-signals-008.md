# Identifying Leading Signals and Confirming Signals for Incidents

When designing alerts, not every signal tells you the same thing. Some signals appear before users notice a problem, such as a fast-growing queue or a nearly exhausted connection pool. Other signals show that impact is already occurring, such as a rising failed transaction rate or a latency SLI breaching its target. Distinguishing these two groups helps operations teams spot risks early, verify incidents with appropriate evidence, and choose the right time to respond.

A **leading signal** indicates a condition that may lead to service degradation in the near future. A **confirming signal** provides evidence that degradation or impact is actually happening. A given signal can play different roles depending on a service's architecture, load, and dependency chain; never classify signals based solely on metric names.

After this lesson, you will be able to:

- Describe the causal chain from internal system changes to user impact.
- Distinguish leading signals, confirming signals, and context-only signals.
- Select signals based on lead time, correlation with SLIs, reliability, and actionability.
- Combine multiple signals without creating overly rigid AND conditions or masking incidents.
- Build examples of early-warning alerts and confirming alerts for a business flow.
- Validate signals using historical data, controlled tests, and real incidents.

## 1. Start from the causal chain

An incident often unfolds across multiple layers. For example, a slow worker causes a queue to grow, task wait times lengthen, and users eventually see slow or failing transactions.

~~~mermaid
flowchart LR
    A["Load rises or workers slow down"] --> B["Saturation and queue depth grow"]
    B --> C["Message age and wait time increase"]
    C --> D["Business flow latency rises"]
    D --> E["Transaction failure rate rises"]
    E --> F["SLI degrades, error budget consumed"]
~~~

In this example:

- Worker utilization, queue growth rate, and pending task counts can act as leading signals.
- Age of the oldest message shows how long tasks have been waiting; it can serve as an intermediate signal very close to impact.
- Transaction completion latency, failure rate, and SLO burn rate are confirming signals of service or user impact.

This chain is not always linear. A dependency can fail abruptly and break transactions immediately without prior signs of saturation. A logic bug can also corrupt business outcomes while CPU, memory, and latency all remain normal. Therefore, map critical failure paths rather than assuming every incident follows the same sequence.

### Three signal roles to distinguish

| Role | Question the signal answers | Examples | Common action |
|---|---|---|---|
| Leading | What is changing and could cause downstream impact? | Continuously growing queue, long connection pool waits, rapidly falling free disk space. | Inspect early, add capacity, shed load, or fix the cause before SLIs degrade. |
| Confirming | Are users or service targets already impacted? | Failed request rate, transaction latency, failed synthetic checks, high SLO burn rate. | Page or open an incident per impact severity and on-call policy. |
| Context | What event might explain the observed change? | New deployment, config change, traffic surge, dependency maintenance. | Include in notifications and use for investigation; usually does not page on its own. |

A confirming signal does not have to wait for catastrophic consequences. An SLI beginning to degrade is already evidence of impact, even if the system might still recover before breaching the SLO. Likewise, leading signals are not always infrastructure metrics; rising retry counts or processing rates falling behind intake rates can also warn of risk ahead.

## 2. Leading signals: detecting risk before users are affected

A leading signal is useful when it appears early enough for operations to intervene. Its value depends on three factors:

1. **Causal relationship:** does the signal plausibly lead to a specific degradation mode, or does it merely fluctuate at the same time?
2. **Lead time:** how much time elapses between the signal breaching its condition and the SLI becoming impacted?
3. **Actionability:** what can the team do upon receiving the alert, and can that action prevent or reduce impact?

A metric rising before an incident in one historical chart is not enough to declare it a good leading signal. Examine many scenarios—including times the metric rose without an incident—to learn whether the signal predicts risk accurately and consistently.

### Common leading signal categories

| Category | Example signals | Risk foreshadowed |
|---|---|---|
| Saturation | CPU, memory, file descriptors, connection pools, or thread pools nearing limits. | System loses headroom; requests start queuing or getting rejected. |
| Backlog | Queue depth, pending task count, oldest message age, dead-letter queue. | Tasks finish late, time out, or cannot be processed in time. |
| Throughput | Processing rate stays below intake rate over a sustained period. | Backlog will keep growing even if current counts look small. |
| Dependency | Connection wait, replication lag, pool wait, internal latency, or retry ratio. | Dependency may become a bottleneck for user flows. |
| Capacity trend | Disk space, quotas, IP addresses, workers, or available connections trending downward over time. | Resource may hit exhaustion before the next load cycle ends. |
| Change context | Deployments, config changes, migrations, or traffic shifts. | Focuses investigation when technical signals start changing. |

### Watch rate of change, not just current values

Instantaneous values can mislead. A queue of 500 messages may be normal when the system processes 10,000 messages per minute, yet dangerous if workers process only 5 messages per minute and the queue is growing fast.

For queues, observe simultaneously:

- **Depth:** how many items are waiting right now?
- **Ingress rate:** how many new items arrive per second?
- **Processing rate:** how many items complete successfully per second?
- **Oldest age:** how long has the oldest item been waiting?

If ingress rate exceeds processing rate long enough, backlog grows. A simple estimate for time to drain the current backlog, when net processing rate is positive, is:

\[
T_{\text{drain}} \approx
\frac{\text{current backlog}}
{\text{processing rate} - \text{ingress rate}}
\]

For example, a queue holds 12,000 items, workers process 150 items/second, and intake is 100 items/second. Net drain rate is 50 items/second, requiring roughly 240 seconds to drain if rates stay steady. If ingress rate equals or exceeds processing rate, the backlog will not drain on its own; add capacity, throttle intake, or fix the bottleneck.

This is only an estimate. Varying task durations, retries, priorities, concurrency limits, and backlog age distributions can cause actual drain times to differ significantly. Oldest message age usually tracks user experience more closely than raw depth.

### Using headroom and trends for resource signals

CPU at 85% does not automatically mean an incident is imminent. A service can run steadily at that level if enough headroom remains for bursts. Conversely, memory with 30% free but dropping rapidly from a memory leak may require early attention.

When evaluating resource signals, inspect:

- Current value relative to the real limit.
- Rate of increase or decrease across multiple windows.
- Load cycles, peak hours, and known events.
- Time needed to provision resources or shed load.
- Correlation with queue age, request latency, errors, and SLOs.

A disk capacity alert can combine remaining free percentage with data growth rate. If forecasts show the disk will fill before the team can intervene, the alert needs to fire earlier. Forecasts are reliable only over horizons where the current trend remains valid; do not extrapolate a straight line too far across seasonal or campaign-driven shifts.

## 3. Confirming signals: proving impact is occurring

Confirming signals usually sit close to user experience, service contracts, or business outcomes. They answer the question: is the system currently serving requests properly?

### Key confirming sources

- **Real-request SLIs:** request success ratio, p95/p99 latency, timeout ratio, or rejected request ratio.
- **Asynchronous task SLIs:** on-time completion ratio, time from acceptance to completion, failed job ratio.
- **Business signals:** successful payments, created orders, completed logins, or accurately persisted transactions.
- **Synthetic monitoring:** periodic checks of a user journey from outside or from a location independent of the service.
- **Dependency outcomes:** database query or downstream service call failure ratios when that dependency directly affects requests.
- **SLO burn rate:** error budget consumption rate showing whether degradation threatens period targets.

Prioritize signals that measure what users actually need. For example, HTTP 200 does not prove payment succeeded if the response merely acknowledged receipt while the transaction remains unprocessed. For multi-step business flows, include signals for final outcomes or full end-to-end completion time.

### Confirming signals need sufficient samples and scope

A 50% error rate can come from one failed request out of two. Before paging on a ratio, inspect the denominator, absolute error count, and traffic scope. For low-traffic services, a single error can matter, yet thresholds must reflect transaction criticality and how the SLI is defined.

A system-wide ratio can also mask an outage in a small region. For instance, 1% of users failing in one region can vanish inside a global aggregate. Segment signals by operationally meaningful dimensions such as region, cluster, tenant tier, or business flow, while avoiding high-cardinality labels like `user_id` and `request_id`.

Synthetic checks add an independent viewpoint but also have limits: a probe in one location does not represent all users, and probes can fail due to the test environment itself. Whenever possible, corroborate synthetic checks with real-request telemetry and test from multiple locations.

## 4. Confirming and leading signals complement each other

Do not require every alert to have both signal groups. If an SLI directly shows checkout failing broadly or SLO burn rate crosses the page threshold, on-call must respond immediately even with no prior leading signal. A software bug or abrupt dependency outage can strike without warning signs.

Conversely, a leading signal with short lead time and a clear remediation may need alerting before SLIs degrade. For instance, a filesystem is projected to fill in 15 minutes while expanding capacity takes 30 minutes. Waiting until write requests fail is too late.

### Common combination patterns

| Pattern | Logic | When appropriate | Risk to control |
|---|---|---|---|
| Standalone early warning | Leading signal exceeds threshold or rises rapidly over a set period. | Enough time to intervene and a clear preventive action exists. | False positives if the signal is not tightly linked to actual impact. |
| Direct confirmation | Confirming signal shows SLI or user flow degrading. | Impact needs immediate response or threatens SLO breach. | Delayed signals or low-sample ratios can slow or add noise. |
| Leading paired with confirming | Leading and confirming signals both point to the same issue. | Increases confidence when individual signals are noisy. | Overly strict AND logic can miss incidents when one source drops or lags. |
| Any of multiple confirming signals | Any critical SLI breaching threshold triggers the alert. | Independent symptoms each require action, e.g., failed payments or login unavailable. | Needs grouping so multiple alerts from one incident do not flood pages. |
| Graduated leading severity | Early warning as ticket; escalates to page if impact or growth rate crosses higher thresholds. | Wants lead time to resolve with risk-based escalation. | Needs clear escalation thresholds and must avoid repeat pages. |

A practical rule is to maintain an independent alert path for high-impact confirming signals. Signals can be combined to boost confidence for early warnings, but never let missing data in a leading metric block an alert on a critical SLI.

### Distinguishing independent confirmation from duplicate sources

Two charts are not necessarily two independent pieces of evidence. For example, error ratio and absolute error count may be derived from the exact same counter. If that counter drops or gets mislabeled, both fail in the same way.

When seeking corroboration, consider distinct data sources:

- Server-side metrics and external synthetic checks.
- Request acceptance and final state in the business system.
- Queue depth and oldest message age from the broker.
- Application latency and processing duration measured at the gateway.

You do not always need two independent sources to page. A well-defined, reliably measured SLI tied directly to impact can suffice. The goal is understanding the limits of your evidence, not piling on conditions.

## 5. Example: early incident detection in a checkout flow

Suppose checkout accepts payment requests, enqueues tasks, and workers call the payment provider. Users expect transactions to finish within an acceptable timeframe.

| Signal | Role | Interpretation | Response |
|---|---|---|---|
| Task intake rate exceeds processing rate | Leading | Backlog will likely continue growing. | Check load, worker concurrency, and dependencies. |
| Queue depth grows continuously | Leading | Work is piling up. | Check trend and estimated backlog drain speed. |
| Oldest task age exceeds expected processing time | Near-impact leading | Some transactions may soon miss business SLAs. | Investigate workers and payment provider; consider escalating severity. |
| Connection wait or retries to payment provider rise | Leading / diagnostic | Dependency may be slowing workers down. | Check connection limits, timeouts, and retry policies. |
| On-time payment completion ratio drops | Confirming | Users are already affected. | Page checkout team based on severity and scope. |
| Transaction failure or timeout ratio rises | Confirming | Business flow is degrading. | Open incident, identify affected region and dependency. |
| High SLO burn rate | Target-based confirming | Error budget is depleting quickly. | Prioritize restoration and assess SLO impact. |

A sensible design might raise an early warning when queue age climbs steadily for several minutes with enough backlog to cause delays. This alert can be a ticket or warning while time remains to act. If queue age nears the business deadline or the payment completion SLI degrades, severity escalates to a page. If the SLI confirms severe impact right away, the page must fire independently of the queue alert.

### Illustrative expression examples

The expressions below illustrate how to query data. Metric names, labels, and thresholds must be adapted to real instrumentation and SLOs.

~~~promql
# Leading signal: pending tasks by cluster
sum by (cluster) (checkout_queue_depth) > 1000
~~~

~~~promql
# Near-impact leading signal: age of oldest task
max by (cluster) (checkout_queue_oldest_message_age_seconds) > 120
~~~

~~~promql
# Confirming signal: 5xx error ratio on checkout requests
(
  sum by (cluster) (
    rate(http_requests_total{service="checkout", status=~"5.."}[5m])
  )
  /
  sum by (cluster) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
~~~

These examples omit minimum traffic conditions, persistence durations, severities, ownership labels, and annotations. In real configs, add conditions to avoid unstable ratios when request volume is too low, plus separate alerts for no-data or zero-traffic cases. Never use a fixed queue depth as the sole criterion: thresholds must reflect processing speed, task age, and business deadlines.

## 6. Process for selecting signals for a service

Select signals using a testable process:

1. **Identify critical user flows.** List operations users must finish and what counts as success.
2. **Define SLIs and SLOs.** Choose outcome-reflecting measurements, eligible units, evaluation windows, and targets.
3. **Enumerate failure modes.** Consider application errors, slow dependencies, capacity shortfalls, backlogs, observability loss, and deployment changes.
4. **Map causal chains.** For each failure mode, record initial conditions, intermediate indicators, and final impact.
5. **Assign signal roles.** Tag each as leading, confirming, or context; document the rationale and estimated lead time.
6. **Define actions.** Specify owners, first actions, and required response times.
7. **Choose thresholds and windows.** Use normal baselines, past incidents, load tests, and recovery times to set thresholds.
8. **Check missing-data handling.** Define behavior when metrics disappear, exporters stop, or traffic drops to zero.
9. **Test normal and abnormal scenarios.** Measure false positives, missed detections, and lead times.
10. **Review after incidents.** Adjust roles, thresholds, payloads, and routing based on new evidence.

### Signal inventory table template

| Field | What to record |
|---|---|
| Service / flow | Service and user journey being protected. |
| Failure mode | Failure mode the signal targets. |
| Signal name | Metric, event, or check name. |
| Role | Leading, confirming, or context. |
| Causal link | Why the signal relates to the failure mode. |
| Lead time | Estimated warning lead time, or explicitly note none. |
| Threshold / window | Trigger condition and evaluation window. |
| Data source | Source, latency, coverage, and data owner. |
| Action / owner | First action and responsible team. |
| Validation | Incidents, tests, or data used to verify the signal. |

## 7. Evaluating signal quality

A good signal must be technically sound and operationally useful. Evaluate these aspects:

- **Relevance:** does the signal tie to the failure mode and SLI being protected?
- **Lead time:** how early does the signal appear before impact, and is that enough time to act?
- **Coverage:** does the signal cover critical regions, clusters, tenants, or request types?
- **Data latency:** do metric pipelines, batch jobs, or exporters delay the signal too long?
- **Stability:** do metrics reset, drop samples, change units, or shift semantics after deployments?
- **Specificity:** when the signal triggers, how often does it actually indicate risk or impact needing action?
- **Sensitivity:** have incidents occurred without the signal changing or reaching threshold?
- **Actionability:** what concrete step can the recipient take?
- **Ownership:** who is responsible for maintaining the measurement and handling alerts?

For leading signals, track both lead time and the rate of early alerts that never turn into incidents. For confirming signals, track detection delay and how accurately they reflect user experience. Do not optimize one metric in isolation: suppressing false positives by over-extending windows can inflate detection delay and miss short, severe outages.

### Re-examining signals through incident history

After every incident, reconstruct the timeline:

- When did the first leading signal change?
- When did SLIs or business signals start degrading?
- When did the alert fire and reach on-call?
- How much time did on-call have to prevent impact?
- Which signals were noisy, missing data, or unowned?

If a leading signal only changes after the SLI has already degraded, it is a confirming or diagnostic signal rather than an early warning. If it fires repeatedly without impact, re-examine load conditions, thresholds, windows, or the causal hypothesis.

## 8. Common mistakes when combining signals

- Calling every infrastructure metric a leading signal without proving its link to impact.
- Treating a single instance where a metric rose before an incident as reliable predictive proof.
- Paging on high CPU or memory even when the service meets its SLO and retains sufficient headroom.
- Relying on error ratios without checking denominators, low traffic, or user segments.
- Using a single global aggregate that hides outages in a smaller region.
- Requiring both leading and confirming signals for every page, missing sudden outages.
- Treating two metrics derived from the same source as independent confirmation.
- Lacking alerts for missing metrics, dead exporters, or vanished traffic.
- Using static thresholds without accounting for rate of change and intervention time.
- Leaving early warnings without actions or owners, adding yet another notification to on-call.

## 9. Testing signal designs

Testing must prove both detection capability and behavior during normal operation. Use historical data replay, synthetic data, staging, or controlled load testing.

| Scenario | Expected outcome |
|---|---|
| Load increases while workers keep pace with intake | No page purely for rising traffic; dashboards show increased load. |
| Workers slow down and queue depth climbs steadily | Leading alert fires within the defined timeframe. |
| Queue depth is high while queue age stays low and shrinks | Do not escalate severity based on depth alone. |
| Queue age exceeds business deadline | Alert escalates appropriately, or late-task SLI confirms impact. |
| Payment provider stops responding abruptly | Error/timeout SLI pages even without prior leading alerts. |
| Confirming metric drops or exporter stops | Telemetry loss alert triggers according to policy. |
| One small region fails while global aggregate looks normal | Regional signal still catches the outage. |
| Deployment changes a metric name or unit | Tests catch the rule losing data or shifting semantics. |

During tests, record when leading signals trigger, when confirming signals change, when notifications arrive, and the outcome of actions taken. If an early warning does not give the team enough time to act, revisit lead times, thresholds, and response workflows.

## 10. Pre-production checklist for signal design

- [ ] Every signal maps to a specific user flow or failure mode.
- [ ] Roles (leading, confirming, or context) have clear justifications.
- [ ] Causal chains are documented and supported by data or tests.
- [ ] Lead time of leading signals suffices for planned actions, or is explicitly marked as none.
- [ ] Confirming signals reflect SLIs, business outcomes, or user experience.
- [ ] Thresholds consider current values, rates of change, sample counts, and evaluation windows.
- [ ] Signals are segmented across protected scopes without causing excessive cardinality.
- [ ] Mechanisms detect missing data, lost traffic, and stopped exporters.
- [ ] Critical confirming alerts still fire independently when leading signals lack data.
- [ ] Every alert has an owner, first action, and response severity.
- [ ] False positives, missed detections, and lead times have been tested.
- [ ] A review process exists to revisit signals after incidents and service changes.

## Conclusion

Leading signals indicate risk is building; confirming signals show the service or users are already impacted. Classify them by causal chain and timing, verify relationships with real data, and design alert paths suited to urgency. Early warnings buy operations teams time to intervene; confirming alerts ensure user-impacting incidents are still caught and resolved even when no warning signs appear beforehand.
