# Choosing Confirmation Durations Aligned with Evaluation Cycles

In Prometheus, a query condition evaluating to true does not necessarily mean an alert should be sent immediately. A rule can hold an alert in the `pending` state for a duration before transitioning to `firing`. This waiting period is configured with `for` and helps filter out brief fluctuations, though it also increases detection time. If set too long, alerts arrive after users are already impacted; if set too short, on-call engineers are woken up by transient blips.

With `DEVOPS_ALERTING_STRATEGY`, confirmation durations must be designed alongside scrape intervals, rule evaluation intervals, query windows, SLOs, and the time the on-call team needs to act. This lesson explains how `for` works, how to estimate alert detection latency, how to distinguish it from Alertmanager's `group_wait` and an on-call platform's acknowledgement timeout, and how to test timing choices.

## 1. Lifecycle of a Prometheus Alert

An alert rule evaluates a PromQL expression periodically. When the expression returns one or more series satisfying the condition, Prometheus creates an alert instance for each matching label set. The state of each instance typically moves through three stages:

| State | Meaning | What happens next |
| --- | --- | --- |
| `inactive` | Expression returns no series satisfying the condition | Wait for the condition to appear |
| `pending` | Expression is true, but the `for` duration has not elapsed | Continue evaluating in subsequent cycles; if the condition clears before the threshold, the instance returns to `inactive` |
| `firing` | Condition has persisted continuously for the `for` duration | Alert is sent to Alertmanager per Prometheus configuration |

Basic flow:

```mermaid
flowchart TD
    A[Rule is evaluated] --> B{Does expression return an alert instance?}
    B -- No --> C[Inactive]
    B -- Yes --> D[Pending: start tracking for]
    D --> E{Is condition still true at next evaluation?}
    E -- No --> C
    E -- Yes, for not yet elapsed --> D
    E -- Yes, for elapsed --> F[Firing]
    F --> G{Is expression still true?}
    G -- Yes --> F
    G -- No --> H[Resolved or kept firing per keep_firing_for]
```

`for` is a continuous elapsed duration, not a number of evaluations. For example, `for: 5m` means the condition must remain true for five minutes from the time Prometheus first observes the alert instance in `pending`. If the condition disappears before the duration completes, the pending timer resets. If the expression produces a different label set, Prometheus treats it as a distinct alert instance, and the new instance starts its own pending timer.

If `for` is omitted, an alert can transition to `firing` on the first evaluation where the condition is true. That suits signals requiring immediate reaction, but should be weighed against noise likelihood and metric reliability.

## 2. Distinguishing Time Cycles and Intervals

An alert can incur latency across multiple layers. Do not treat `for` as the entire duration from when an incident starts to when the on-call engineer receives a page.

| Component | Configuration or time source | Role |
| --- | --- | --- |
| Scrape interval | `scrape_interval` | How often Prometheus samples metrics from targets |
| Rule evaluation interval | Global `evaluation_interval` or rule group `interval` | How often Prometheus executes alert expressions |
| Query window | E.g., `[5m]` in `rate()` or `avg_over_time()` | Data span used to compute the signal; can delay or smooth threshold crossings |
| Pending duration | `for` in alert rule | How long a condition must persist before the alert fires |
| Keep-firing duration | `keep_firing_for` if supported by Prometheus version | Keeps an alert firing for a period after the expression stops evaluating to true |
| Initial notification wait | Alertmanager `group_wait` | Waits to batch additional alerts into a group before the first notification |
| Notification repeat | Alertmanager `repeat_interval` | Repeats notifications while a group still has active alerts |
| Acknowledgement timeout | Paging/on-call platform policy | Deadline for a responder to acknowledge after a notification is sent |

These durations serve distinct purposes. `for` verifies that the alert condition persists long enough. `group_wait` batches related alerts before sending a notification. Acknowledgement timeout checks whether someone has taken ownership. Do not use one parameter as a substitute for another.

### Scrape interval and evaluation interval

Suppose Prometheus scrapes metrics every 15 seconds and evaluates rules every 30 seconds. New data can only appear after the next scrape; then the rule must wait for the next evaluation to observe it. Thus, a condition starting right after a scrape can go unseen for up to nearly one scrape interval plus one evaluation interval, before accounting for network or ingestion delay.

If the evaluation interval is shorter than the scrape interval, the rule may repeatedly evaluate the exact same latest sample. That creates no new observation data and does not make metrics fresher. If the evaluation interval is much longer than the scrape interval, data is sampled frequently, but rules detect conditions more slowly.

Generally, choose an evaluation interval aligned with detection goals and Prometheus capacity. There is no need to lower every interval to a few seconds if metrics, queries, or scraping cannot provide reliable data at that cadence. Overly high frequencies increase Prometheus load and can cause rule groups to miss evaluations.

### Query window is not `for`

The expression `rate(http_requests_total[5m])` uses data from the last five minutes. If `rate()` only crosses the threshold after errors accumulate across that window, the alert may appear later than with a shorter-window expression. If you also configure `for: 5m`, the system waits an additional five minutes after the computed expression first crosses the threshold.

Therefore, answer two separate questions:

1. **Query window:** how much data is needed for the signal to be stable and meaningful?
2. **Pending duration:** once the signal exceeds the condition, how long must it persist to be considered an actionable anomaly?

Do not blindly add the two durations together in every case, because the query window is a sliding window and may already include data prior to the rule entering `pending`. However, measure actual expression lag when budgeting for detection deadlines.

## 3. How `for` Is Calculated in Real Time

Prometheus only knows whether an expression is true at evaluation timestamps. When it first sees an alert instance, it sets the state to `pending` and records the start time. Subsequent evaluations verify that the condition remains true. Once the pending duration reaches `for`, the alert transitions to `firing` at the next qualifying evaluation.

Suppose a rule group runs every 30 seconds with `for: 2m`:

| Example timestamp | Evaluation result | State |
| --- | --- | --- |
| 10:00:00 | Expression first evaluates to true | Enters `pending` |
| 10:00:30 | Expression still true | Pending 30 seconds |
| 10:01:00 | Expression still true | Pending 1 minute |
| 10:01:30 | Expression still true | Pending 1 minute 30 seconds |
| 10:02:00 | Expression still true, 2 minutes elapsed | Transitions to `firing` |

In this aligned example, the alert fires two minutes after first being observed. If the true condition began at 10:00:01 but Prometheus first saw it at the 10:00:30 evaluation, the time from actual onset to firing will be longer. If an evaluation is delayed or skipped due to load, firing can happen later than expected.

Consequently, `for: 2m` does not mean Prometheus will fire an alert exactly two minutes after an incident starts. It means the alert instance must be observed in the true state for at least that duration, and state transitions can only occur during a rule evaluation.

### Estimated detection latency

You can draft an approximate time budget:

\[
T_{page} \approx D_{data} + D_{eval-start} + F + D_{eval-end} + D_{notify}
\]

Where:

- \(D_{data}\): delay from event occurrence until data is queryable, including scraping, transport, and ingestion.
- \(D_{eval-start}\): wait until the first evaluation that observes the condition, typically at most close to one evaluation interval under healthy rule group operation.
- \(F\): the `for` duration.
- \(D_{eval-end}\): time from completing `for` until the next evaluation, typically up to roughly one evaluation interval.
- \(D_{notify}\): Alertmanager and receiver latency, which can include `group_wait`, webhook dispatch, or paging provider processing.

This is a budgeting model, not a guaranteed upper bound. Query windows, scrape timeouts, network lag, rule group load, and integration failures can lengthen actual latency. Measure from a controlled test event to notification arrival on an on-call device to calibrate.

## 4. Choosing `for` Based on Urgency and Detection Budget

`for` should be long enough to filter routine brief fluctuations, yet shorter than the time remaining before user impact becomes unacceptable. Start with three questions:

1. How long does this signal normally fluctuate before recovering on its own?
2. If the condition persists, how soon do users or SLOs experience significant impact?
3. After adding scrape, evaluation, query, and notification delays, does the on-call team still have enough time to act?

### Initial selection matrix

| Signal type | Reference starting `for` | Rationale and notes |
| --- | --- | --- |
| Critical target unscrapeable | 0–1 evaluation cycle | Often needs fast detection; also check `up`, service discovery, and missing-telemetry alerts |
| Sharp error ratio spike on core user journeys | 0–2 minutes or multi-window SLO-based | Do not wait long if burn rate is high and users are failing |
| p95 latency briefly exceeding SLO | 1–3 minutes | Filters very brief spikes, but account for histogram window and user deadlines |
| Gradually rising CPU or memory | 5–10 minutes | Usually needs persistence to distinguish short bursts from sustained saturation; adjust by exhaustion rate |
| Disk filling up | 2–5 minutes for threshold alerts; separate forecast alert | If growth is rapid, a long `for` may leave too little time to act |
| Rising backlog or message age | 1–5 minutes depending on job deadline | Use message age and drain rate, not queue depth alone |
| Certificate nearing expiry | Often 0–5 minutes or no long `for` needed | Remaining-time thresholds are already predictive; ticket early by days/weeks and page closer to expiry |

These ranges are illustrative starting points only. Each service's SLO, user tolerance, growth rate, and on-call schedule must determine the final value. A payment-impacting alert should not use `for: 10m` merely because another team uses that value for CPU.

### Do not set `for` longer than your response budget

Suppose an SLO requires detecting payment failures within at most 3 minutes. Scrape interval is 15 seconds, evaluation interval is 30 seconds, notification `group_wait` is 20 seconds, and the receiver needs a few seconds. If you configure `for: 3m`, the pending duration alone consumes the entire detection budget, and the page arrives past the target.

In that scenario, reduce `for`, optimize queries or scrapes, lower `group_wait` for urgent pages, and inspect delivery paths. If the signal is noisy, use multi-window conditions or combine error ratios with a volume floor instead of increasing `for` until alerts lose operational value.

## 5. Choosing `for` Relative to Evaluation Interval

Because Prometheus only transitions states at rule evaluations, pending time resolution depends on the evaluation interval. If the evaluation interval is 1 minute, `for: 10s` does not guarantee firing after 10 seconds. After 10 seconds pass, the rule must wait for the next evaluation; rounding delay can be nearly one full minute.

A practical rule of thumb is choosing `for` in terms of how many evaluation cycles the team wants the condition to persist:

| Evaluation interval | `for` | Approximate interpretation |
| --- | --- | --- |
| 15 seconds | 30 seconds | Require condition to hold across roughly two cycles |
| 30 seconds | 2 minutes | Roughly four evaluation cycles |
| 1 minute | 5 minutes | Roughly five evaluation cycles |
| 2 minutes | 10 minutes | Roughly five evaluation cycles |

This is an easy-to-explain and testable approach, not a requirement that `for` always be an exact integer multiple of `interval`. If `for` is shorter than the evaluation interval, it still works, but the transition to `firing` rounds up to the next evaluation. If `for` spans multiple intervals, Prometheus gets multiple opportunities to confirm persistence; however, evaluation count does not change the wall-clock meaning of `for`.

Do not shorten the evaluation interval solely to make a short `for` appear more precise. First inspect the scrape interval, data latency, and rule group load. Evaluating a rule every 5 seconds when the metric is only scraped once per minute repeatedly checks the same stale sample.

### When changing intervals

If you change `evaluation_interval` or a rule group's `interval`, review:

- Maximum acceptable detection latency.
- `for` values on critical alerts.
- Query costs and rule group execution time.
- Number of pending observations in test scenarios.
- Whether dashboards or SLOs assume the previous evaluation cadence.

Changing the interval does not necessarily change the configured `for` duration, but it alters the resolution at which Prometheus observes condition start and end times. Record baseline timestamps before and after changes to spot new latency.

## 6. Configuring `for` in a Prometheus Rule Group

The example below uses a 30-second evaluation interval and sets `for` on an API error ratio alert:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - "rules/*.yml"
```

```yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      - alert: ApiHighErrorRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{environment="production",status=~"5.."}[5m])
            )
            /
            sum by (service, region) (
              rate(http_requests_total{environment="production"}[5m])
            )
          ) > 0.05
        for: 2m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "API error ratio exceeds 5%"
          description: "Service {{ $labels.service }} in {{ $labels.region }} sustained a high error ratio for at least 2 minutes."
          runbook_url: "https://runbooks.example.invalid/api/high-error-ratio"
```

In this example, `interval: 30s` is the rule group's own evaluation cadence. The expression uses a `rate(...[5m])` window; `for: 2m` requires the computed error ratio to remain above 5% throughout the pending period. `.example.invalid` URLs are placeholders and must be replaced with real runbooks before deployment. The 5% threshold is also illustrative and should be grounded in each service's SLO and traffic.

### Note on labels in alert rules

Each alert instance is identified by its final label set after applying rule labels to series labels. If a label changes between evaluations, Prometheus may treat it as a new identity, and the old identity's pending time will not carry over to the new one. Avoid placing values that change per evaluation into labels—such as timestamps, request IDs, or current metric values.

Dynamic details such as current error ratios, request counts, or timing descriptions belong in annotations. Labels should be stable and support routing, grouping, and inhibition, such as `service`, `team`, `environment`, `region`, and `severity`.

## 7. Combining `for` with PromQL Conditions

`for` cannot fix a broken expression or a poorly defined SLI. Before increasing pending duration to cut noise, verify that the expression measures the right behavior.

### Using a volume floor for error ratios

On low-traffic services, a single error can push the error ratio past a threshold. You can require a minimum request volume within the same window:

```promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
) > 0.05
and
sum by (service) (
  increase(http_requests_total[5m])
) > 100
```

This condition alerts only when the error ratio exceeds 5% and there are more than 100 requests in the five-minute window. Calibrate `100` to your traffic. A volume floor prevents alerts caused by tiny sample sizes; it does not replace `for`, because sustained error bursts still need time-based confirmation.

### Using multi-window for SLO burn rates

For burn rate alerts, expressions can combine a short window and a long window to react quickly while confirming meaningful error budget consumption. When both windows exceed the threshold, `for` often only needs to be brief to avoid firing on a single flappy evaluation.

```yaml
- alert: ApiFastBurnRate
  expr: |
    (
      error_budget_burn_rate_5m > 14.4
    )
    and
    (
      error_budget_burn_rate_1h > 14.4
    )
  for: 1m
  labels:
    severity: page
```

The burn rate metrics in this example are hypothetical recording rules. Verify vector matching and ensure both metrics share the same `service`/`region` identifying labels before combining with `and`. Do not set an overly long `for` on fast-burn alerts, as the short and long windows already handle part of the trend confirmation.

### Using `for` with hysteresis conditions

If a metric frequently oscillates around a threshold, you can use distinct trigger and recovery thresholds in rule logic or monitoring rules. `for` requires the trigger condition to hold long enough, but does not create hysteresis on its own. If you need to prevent an alert from toggling on and off around a single threshold, design appropriate thresholds, state tracking, or recovery rules.

## 8. What Is `keep_firing_for` Used For?

`keep_firing_for` serves the opposite timing purpose of `for`:

- `for`: delays when an alert starts firing until the condition persists long enough.
- `keep_firing_for`: keeps an alert firing for a period after the expression stops evaluating to true, preventing premature resolution when a signal recovers only briefly.

Example:

```yaml
- alert: WorkerUnavailable
  expr: up{job="background-worker"} == 0
  for: 1m
  keep_firing_for: 3m
  labels:
    severity: page
```

Here, the worker must fail scrapes for one full minute before firing. After the expression becomes false, the alert remains firing for up to three minutes per the `keep_firing_for` policy, if supported by the deployed Prometheus version. That avoids sending a resolved notification right after a single successful scrape.

Do not use `keep_firing_for` to delay initial alerting or as a substitute for `for`. It extends the firing state after recovery, meaning responders continue to see the alert active for a period. Choose a value just large enough to absorb recovery flapping while ensuring resolved notifications still arrive within an acceptable timeframe.

## 9. Distinguishing `for` from `group_wait` and Acknowledgement Timeout

This is a frequent point of confusion when configuring Prometheus and Alertmanager. A page reaches a device only after passing through several stages:

```mermaid
flowchart LR
    A[Metrics scraped] --> B[Rule evaluated]
    B --> C[Alert pending per for]
    C --> D[Alert firing]
    D --> E[Alertmanager group_wait]
    E --> F[Notification sent]
    F --> G[Paging platform]
    G --> H[On-call acknowledges]
```

| Setting | When does it start? | When does it end? | What is it for? |
| --- | --- | --- | --- |
| Prometheus `for` | When the alert instance is first observed as `pending` | Once sustained duration elapses and is confirmed by rule evaluation | Filtering brief fluctuations before firing an alert |
| Alertmanager `group_wait` | When the first alert of a group arrives at Alertmanager | Once the batching wait expires | Waiting for related alerts before the first notification |
| Alertmanager `group_interval` | Last notification sent for the group | Next cycle to send updates when the group changes | Rate-limiting group update notifications |
| Alertmanager `repeat_interval` | Successful notification sent for the group | Reminder interval elapses while alerts remain firing | Re-notifying on unresolved alerts |
| On-call acknowledgement timeout | Paging platform dispatches page to responder | Responder acknowledges or timeout expires | Escalating when nobody claims ownership |

For instance, with `for: 2m`, `group_wait: 30s`, and a 5-minute acknowledgement timeout, an on-call engineer may receive the page more than 2 minutes after Prometheus enters `pending`, and then have up to roughly 5 minutes to acknowledge per on-call policy. Acknowledgement timeout does not make alerts fire faster; it only governs when the paging platform escalates.

Do not increase `group_wait` to filter noisy signals; fix the expression or `for`. Do not increase `for` to batch related alerts; use grouping. Do not rely on `repeat_interval` to ensure acknowledgement; configure acknowledgement and escalation in the paging system.

## 10. Example Detection Budget Calculation

Suppose an API requires paging within 4 minutes of the error ratio genuinely crossing the threshold. Current configuration:

| Component | Value |
| --- | ---: |
| Scrape interval | 15 seconds |
| Evaluation interval | 30 seconds |
| Query window | 5 minutes |
| `for` | 2 minutes |
| Alertmanager `group_wait` | 20 seconds |
| Receiver delivery | 5 seconds (tested target) |

Even with `for` at just two minutes, a five-minute query window can delay when the error ratio expression reflects a change, depending on the formula and traffic. Adding scrape, evaluation, pending, group wait, and delivery can exceed the four-minute objective. Test the expression with controlled synthetic data and measure when it first returns a series, rather than merely summing config timers.

If the query window aligns with the SLO and testing shows the signal surfaces early enough, you can keep the five-minute window and lower `for` to 30–60 seconds. If faster reaction is needed, you can pair a paging rule using a shorter window with a warning rule using a longer window. Both rules need distinct severities, runbooks, and purposes so they do not trigger duplicate pages for the same action.

### Example timeline with a 30-second rule group

Suppose metrics have enough data for the expression to cross the threshold at the 14:00:30 evaluation:

| Timestamp | Event |
| --- | --- |
| 14:00:00 | Real errors begin rising |
| 14:00:15 | Prometheus scrapes new sample containing errors |
| 14:00:30 | Rule sees condition true; alert enters `pending` |
| 14:01:00 | Condition still true |
| 14:01:30 | Condition still true |
| 14:02:00 | `for: 90s` satisfied; alert transitions to `firing` |
| 14:02:20 | `group_wait: 20s` expires; Alertmanager sends notification |
| 14:02:25 | Paging provider receives notification (example) |

This timeline illustrates an ideal path with specific timestamps. Actual timings depend on scrape phase, evaluation timing, query latency, Prometheus load, and receiver behavior. Measure p50/p95 latency from signal onset to page arrival to verify whether the configuration meets objectives.

## 11. When Should You Avoid Long `for` Durations?

Certain signals should not wait through many cycles:

- Widespread unavailability of a critical service.
- Rapidly climbing transaction failures where burn rate shows imminent error budget exhaustion.
- Security signals or risk of irreversible data corruption.
- Queues where message age exceeds business deadlines and backlog continues growing.
- Critical dependency outages causing multiple user journeys to fail.

In these cases, fire immediately or use a very short `for`, paired with volume guards, multi-window checks, or synthetic checks. The goal is filtering noise via signal quality rather than introducing open-ended delays.

Conversely, trend-oriented signals like disk capacity, slow backlog growth, or resource utilization can use a longer `for` to distinguish brief bursts. However, pair them with separate predictive or rate-of-change alerts so responders still have time to act before limits are hit.

## 12. Checking for Missing Data and Delayed Evaluations

An alert not firing may mean the condition is false, or it may mean the expression no longer returns series or the rule failed to evaluate. Distinguish among:

- **Condition recovered:** metric has fresh samples and values are below threshold.
- **Target unscrapeable:** the `up` series for an existing target turns `0`; an `up == 0` alert can catch this.
- **Target missing from service discovery:** series may vanish completely, so `up == 0` will not necessarily catch it; consider `absent()` or target inventory checks.
- **Exporter or scrape pipeline data loss:** many series disappear; alert on telemetry and Prometheus scrape health.
- **Rule evaluation errors or lag:** expressions do not evaluate on schedule; monitor rule group status and evaluation errors.

Do not let a metric gap be mistaken for a healthy system. For critical signals, maintain dedicated alerts for missing data or unmonitored targets. When evaluation intervals are short but rule groups take long to execute, actual cycles can slip; monitor Prometheus operational metrics such as rule group duration, missed iterations, and evaluation errors for your deployed version.

If expressions use `absent()` or `absent_over_time()`, check vector semantics and output labels. These functions help detect missing series, though they do not inherently know whether a target ought to exist unless an expected inventory is provided.

## 13. Testing `for` Across Evaluation Cycles

Testing must cover condition onset, persistence duration, clearing, and notification latency. You can use test data or Prometheus rule unit tests with timestamped sample sequences.

| Scenario | Test data or action | Expected result |
| --- | --- | --- |
| Spike shorter than `for` | Condition true for one cycle, then returns to false | Alert does not fire; pending timer resets |
| Condition persists for `for` | Condition true continuously across evaluations | Alert fires on the first evaluation after duration elapses |
| Condition clears just before limit | Condition true almost until `for`, then false before next evaluation | Does not fire if evaluation does not confirm full duration |
| `for` shorter than evaluation interval | Set `for: 10s`, evaluation interval `1m` | Alert transitions only on next evaluation; measure rounding lag |
| Label change | An identifying label changes between evaluations | New alert identity starts its own pending timer; does not inherit old time |
| Long query window | Expression uses `rate(...[5m])` or `avg_over_time(...[5m])` | Measure when condition actually surfaces; do not confuse window with `for` |
| Missing data | Stop scraping or drop series | Telemetry/target absence alert fires per policy; missing data is not treated as recovery |
| Overloaded rule group | Run test rules with heavy queries in test environment | Detect rising evaluation duration or delayed iterations |
| `keep_firing_for` | Flip expression false briefly then true again | Alert stays firing for configured duration if feature is supported |
| Notification delay | Use group wait and test receiver | Measure firing-to-notification and notification-to-acknowledgement separately |

With Prometheus, `promtool test rules` validates alert states against defined sample timestamps. Ensure test timestamps match your evaluation interval and desired `for`. Rule unit tests do not replace end-to-end delivery testing to Alertmanager and the paging provider.

### Measuring end-to-end latency

In staging, generate a signal with a known start timestamp and observe these milestones:

1. Time the metric is scraped.
2. Time the alert transitions to `pending`.
3. Time the alert transitions to `firing`.
4. Time Alertmanager sends the notification.
5. Time the receiver receives the notification.
6. Time the on-call engineer or tester acknowledges.

Separate these intervals to pinpoint whether delay comes from scraping, evaluation, `for`, group wait, or paging. Measuring only when the responder receives the page makes it hard to tell which parameter to tune.

## 14. Workflow for Choosing and Reviewing Confirmation Durations

When creating a new alert rule or modifying evaluation intervals, follow this sequence:

1. **Define the detection objective:** what incident needs alerting, what is the user impact, and what is the maximum time before the on-call team must act.
2. **Verify SLI and expression:** confirm metrics have sufficient samples, correct units, right labels, and missing-data handling.
3. **Choose scrape/evaluation intervals:** match metric resolution, latency target, and Prometheus capacity.
4. **Choose the query window:** enough data for signal stability without hiding rapid regressions.
5. **Choose `for`:** base on normal fluctuation and remaining detection budget after data/evaluation latency.
6. **Choose `keep_firing_for` if needed:** reduce flapping during brief recoveries, never to delay initial firing.
7. **Choose Alertmanager timings:** configure `group_wait`, `group_interval`, and `repeat_interval` per urgency and grouping model.
8. **Choose acknowledgement/escalation:** set responder deadlines and escalation paths if unacknowledged.
9. **Test and measure:** run sample tests, staging checks, and end-to-end drills; measure p50/p95 event-to-page latency.
10. **Review post-incident:** compare impact start time against firing time; adjust if alerts arrive too late or generate noisy pages.

Every alert rule should have an owner, rationale for its `for` value, linked SLO, evaluation interval, query window, and runbook link. When a service's traffic or SLO changes, review confirmation timings instead of copying values verbatim from another service.

## 15. End-to-End Example: Choosing `for` for a Payment Alert

A payment service has a 99.9% success SLO over a 30-day window. The on-call team wants to page when the transaction failure rate rises sharply and persists, without paging on an isolated spike during upstream retries.

Initial design:

| Component | Illustrative value | Rationale |
| --- | --- | --- |
| Scrape interval | 15 seconds | Sufficient resolution for transaction metrics |
| Evaluation interval | 30 seconds | Rule evaluates twice per minute |
| Fast query window | 5 minutes | Reflects recent errors with enough samples for current traffic |
| Long query window | 1 hour | Confirms sustained error budget consumption trend |
| `for` | 1 minute | Allows a couple of confirmation evaluations without delaying paging excessively |
| `group_wait` | 10 seconds | Batches related alerts briefly |
| Ack timeout | 3 minutes | Escalates if unacknowledged per on-call policy |

The page rule fires only when burn rate in both fast and slow windows exceeds the threshold alongside sufficient request volume. With `for: 1m`, the condition must hold for at least roughly one minute after first evaluating to true. If errors only occur for 20 seconds and recover, the alert does not fire. If burn rate stays high, the alert fires on the next qualifying evaluation, and Alertmanager dispatches the notification after `group_wait`.

During a drill, the team notices the five-minute expression takes roughly two minutes to reflect the spike fully due to low traffic. Total time to page risks exceeding the detection target. The team refines the SLI calculation and volume floor, while adding a synthetic transaction to detect broken payment flows even during low traffic. After the change, they re-measure time from failed test transaction to page and confirm it stays within budget.

This example shows that raising or lowering `for` is not the only lever. If input data arrives late, query windows are too wide, or receivers are slow, adjusting `for` alone may not meet end-to-end objectives.

## 16. Checklist Before Promoting Confirmation Durations to Production

- [ ] Identified when alert instances enter `pending`, recognizing `for` is continuous wall-clock time rather than evaluation count.
- [ ] Documented `scrape_interval`, `evaluation_interval`, or rule group `interval`.
- [ ] Distinguished query window from pending duration.
- [ ] Calculated detection budget including data latency, evaluation, `for`, and notification.
- [ ] `for` is shorter than the time remaining before impact exceeds acceptable thresholds.
- [ ] Urgent alerts are not overly delayed; noisy signals are addressed with appropriate SLIs, volume floors, or multi-window logic.
- [ ] Alert labels are stable so pending timers do not reset due to unintended identity changes.
- [ ] Considered `keep_firing_for` separately if needed to reduce recovery flapping.
- [ ] `group_wait`, `group_interval`, `repeat_interval`, and acknowledgement timeouts are configured for their intended roles.
- [ ] Separate alerts exist for telemetry loss or missing targets if missing data could hide incidents.
- [ ] Tested short spikes, sustained conditions, missing data, delayed evaluations, and slow notifications.
- [ ] Measured p50/p95 event-to-page and acknowledgement latencies in staging or drills.
- [ ] Owner and runbook explain the `for` rationale, related SLO, and review cadence.

Confirmation durations are only effective when aligned with how Prometheus collects data, evaluates rules, and meets service detection commitments. `for` filters brief conditions before firing; query windows govern how signals are aggregated; `group_wait` batches notifications; acknowledgement timeouts verify human response. When each interval is designed for its proper role and the entire pipeline is measured, alerts reduce noise while arriving early enough to protect users and SLOs.
