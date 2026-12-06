# Choosing Evaluation Intervals and Pending Durations

An alert condition can become true for a few seconds because of a brief load spike, a delayed scrape, or a real error that is spreading. If alerts react to every fluctuation, the on-call team receives unnecessary notifications. If you wait too long to confirm, users may suffer impact for an extended period before anyone responds. Therefore, alert design requires choosing the right **evaluation intervals** and **pending durations** for each type of risk.

In the **DEVOPS_ALERTING_STRATEGY** module, timing is part of alert quality. A threshold is only meaningful alongside its data window, evaluation interval, confirmation wait time, and response target. These choices must match service health signals, SLIs/SLOs, user impact, and the on-call team's ability to act.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish data range windows, evaluation intervals, pending durations, and notification timing.
2. Choose time windows long enough to stabilize data yet short enough to detect incidents promptly.
3. Use pending durations (`for`) to filter short fluctuations and understand their impact on detection latency.
4. Design recovery timing and handle flapping alerts.
5. Connect timing choices to SLOs, burn rates, and response targets.
6. Test rule timing behavior, including sparse data, missing data, and transient conditions.

## 1. Four Timing Concepts to Distinguish

An alerting system typically involves several timing parameters. They solve different problems and should not be collapsed into a single setting.

| Concept | Meaning | Example |
|---|---|---|
| **Range/query window** | The span of data used to compute a value or trend in one evaluation | Calculate error rate from the last 5 minutes of data |
| **Evaluation interval** | How often the rule runs to check the condition | Evaluate the rule every 30 seconds |
| **Pending duration (`for`)** | How long the condition must remain continuously true before the alert starts firing | Condition must hold continuously for 3 minutes |
| **Notification and repeat timing** | Wait times for grouping, sending updates, or repeating after the alert is firing | Wait 30 seconds to group alerts before the first notification |

For example, a rule calculates an error rate over 5 minutes, runs every 30 seconds, and requires the condition to persist for 3 minutes. The 5-minute window smooths the measurement; the 30-second interval sets check frequency; `for: 3m` filters brief breaches. Once the alert fires, the notification manager may still wait `group_wait` before sending. These four intervals serve distinct purposes.

## 2. Choosing the Data Window

The data window determines how much recent history goes into computing the signal. For example, `rate(request_errors_total[5m])` estimates the counter's rate of increase using samples from the last five minutes. Shorter windows react faster to new changes, but fluctuate more easily. Longer windows produce steadier results, but a new incident can be diluted by earlier healthy data.

### Short Windows

Suitable when:

- The service has enough traffic to produce plenty of samples in a short period.
- Incidents can cause rapid impact and require early detection.
- The signal has low noise or has complementary confirmation.

The risk is that a few isolated errors can spike the ratio, especially under low traffic. If the scrape interval is 30 seconds and the window is only 30 seconds, the calculation may lack samples or become sensitive to scrape timing. Enough samples are needed for `rate` or quantiles to be reliable.

### Long Windows

Suitable when:

- Traffic is low or varies cyclically.
- You want to track sustained trends and dampen brief spikes.
- The signal has seasonality or natural latency.

The risk is that severe new errors get averaged out with preceding good data. A long window can also keep an alert evaluating as true after the real-world condition has already begun recovering.

### Choosing Windows Based on Signal Nature

Do not pick one window for every metric. Consider emission frequency, scrape interval, traffic volume, target response time, and how quickly impact escalates. With high request rates, a short window can still contain many samples. For an hourly job, a one-minute window cannot prove the job succeeded or failed; track schedule adherence, completion timestamps, and lateness relative to schedule instead.

For latency histograms, understand how the backend computes quantiles and how many observations fall into the window. For asynchronous events, distinguish event time from arrival time. If events arrive late, an arrival-time window can paint a different picture from an event-time window.

## 3. Rule Evaluation Interval

The **evaluation interval** is the time between consecutive rule executions. A short interval catches changes sooner, but increases query frequency and load on the monitoring system. A long interval lowers evaluation cost, but increases detection latency and can miss short-lived conditions.

For example, if a rule runs every 30 seconds, once data meets the condition, the next evaluation can detect the new state within roughly 0 to 30 seconds, excluding collection and processing delays. This is the rule's sampling delay, not the pending duration.

When choosing an evaluation interval, consider:

- The scrape or event-emission cycle of the data source.
- Transport and processing latency.
- Query window length and how quickly the signal changes.
- Target detection time and the total number of rules to evaluate.
- Load capacity of Prometheus or the corresponding rule evaluation engine.

The evaluation interval should generally be noticeably shorter than the desired response time, though it does not need to be faster than the source's actual resolution. Running a rule every second does not improve detection if metrics are only scraped once a minute and the pipeline typically lags by two minutes.

## 4. Using Pending Duration (`for`)

In Prometheus alerting rules, the `for` attribute specifies how long a condition must stay continuously true before an alert transitions from pending to firing. If the condition holds for only one or two evaluations and then returns to normal, a pending alert will not send a page.

Example:

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: checkout:error_ratio:rate5m > 0.05
        for: 3m
        labels:
          severity: page
          team: commerce-platform
        annotations:
          summary: "Checkout error ratio sustained above 5%"
          runbook: "<checkout-runbook-reference>"
```

This example assumes the recording rule `checkout:error_ratio:rate5m` already computes the 5-minute error ratio properly, handles minimum traffic, and uses only valid data. The rule evaluates every 30 seconds; the condition must remain true for 3 minutes before firing. The `for` value does not replace the query window: a 5-minute window is still evaluated at every tick throughout the pending period.

`for` helps filter short fluctuations, but every wait has a cost. If users immediately suffer errors as soon as the ratio crosses the threshold, `for: 15m` may delay the response excessively. For signals needing immediate action, use a shorter window, a shorter pending duration, or a separate rule for higher severity.

## 5. Understanding End-to-End Detection Latency

The time from when an incident starts until the on-call responder receives a notification consists of multiple components:

1. **Source latency:** time for the event to occur and be recorded as a metric, log, or trace.
2. **Collection latency:** time for scraping, batching, transport, and storage.
3. **Window effect:** the signal needs enough samples or accumulated evidence to cross the threshold.
4. **Evaluation delay:** waiting for the next rule execution.
5. **Pending duration:** waiting for the condition to hold continuously for `for`.
6. **Notification delay:** grouping, routing, and delivery over the channel to the on-call responder.

Not all components add linearly in every situation. Sliding data windows update at each evaluation; actual impact depends on how the signal shifts, when samples arrive, and how the threshold is crossed. Measure latency through tests or real incident data rather than mechanically summing full window lengths.

One way to budget time is to determine the latest acceptable moment for the on-call responder to be paged, then allocate time across source, collection, evaluation, confirmation, and notification. Total latency must be less than the time the service can tolerate degradation before consequences become unacceptable.

## 6. Choosing Timing Based on SLOs and Burn Rate

SLOs provide a basis for deciding how long an issue can wait. With a 99.9% SLO, the error budget is 0.1% of valid requests in the compliance window. **Burn rate** compares the observed error rate to the error rate permitted by the SLO. A high burn rate means the error budget is being consumed rapidly.

A short window can detect fast burn, while a long window confirms the incident is not merely a spike. The multi-window, multi-burn-rate approach typically checks a short window and a long window simultaneously. Only when both exceed the threshold does a page fire; this balances detection speed with signal reliability.

Illustrative example for a 99.9% SLO:

- Allowed error rate is 0.1%.
- A burn rate of 14.4 corresponds to a 1.44% error rate in the evaluated window.
- The team can check whether both the 5-minute and 1-hour burn rates exceed 14.4 to catch rapid error-budget depletion.

This example only illustrates the math and window structure; actual thresholds must be based on the SLO period, the percentage of budget you allow to burn before paging, traffic volume, and response targets. Longer windows can fit slower burn rates and ticket alerts. Do not copy sample thresholds blindly across every service.

## 7. Combining Error Ratios with Minimum Traffic

For low-traffic services, one or two errors can make the error ratio jump sharply. For example, if there are only 10 requests in a window and 1 fails, the error ratio is 10%. That percentage is high, yet it may not indicate a widespread outage.

You can require both conditions:

- The error ratio exceeds the threshold.
- Request count or request rate reaches a minimum level so the ratio is meaningful.

Another option is using absolute error counts, synthetic checks, or multi-window analysis. For very low-traffic services, synthetic checks can provide independent proof that critical journeys are failing. Avoid letting a minimum traffic gate hide failures affecting a small but critical user group; when needed, split by region or capability and design dedicated checks.

## 8. Handling Recovery and Flapping Alerts

A condition can repeatedly cross a threshold and return to normal over a short span. This phenomenon is called **flapping**. If every state change triggers a notification, the on-call responder can get paged repeatedly for the same unstable incident.

Several controls help manage this:

- Choose an appropriate data window to dampen meaningless jitter.
- Use `for` to require persistence before firing.
- Use `keep_firing_for` (if supported by your platform and version) to hold an alert in the firing state briefly after the condition clears, avoiding rapid close/reopen cycles.
- Choose recovery thresholds with hysteresis if supported by tooling, so activation and recovery thresholds differ.
- Use grouping and notification policies to avoid sending excessive repeats for the same incident group.

For instance, `keep_firing_for: 2m` does not delay the first firing. It keeps a firing alert active for up to two minutes after the expression stops evaluating true, helping confirm stable recovery. Pick a duration just long enough to prevent flapping; too long a duration leaves alerts showing as firing after the service has already recovered.

Do not use keep-firing durations to mask a bad rule or an overly sensitive threshold. If a signal oscillates continuously, inspect data quality, traffic volume, window calculation, thresholds, and actual service behavior.

## 9. Separating Detection Timing from Notification Timing

After a rule starts firing, Alertmanager or your notification system can apply its own timers:

- **`group_wait`:** wait time before the first notification to batch related alerts in the same group.
- **`group_interval`:** minimum interval between updates sent for an already-notified changing group.
- **`repeat_interval`:** time before re-sending a notification for a group that is still firing.

These timers affect when responders receive notifications; they do not replace query windows or `for`. For example, raising `group_wait` helps bundle multiple alerts from one incident, but also delays the first notification. A longer `repeat_interval` reduces reminders, but does not replace acknowledgement or escalation mechanisms.

Set notification timing based on urgency, grouping strategy, and handoff requirements. For critical pages, ensure grouping delays do not push past response targets. Without acknowledgement, escalation policies must escalate independently of notification repeats.

## 10. Handling No-Data and Late-Arriving Data

A rule not crossing its threshold does not mean the service is healthy. Data may be missing because an exporter stopped, a collector lost connectivity, scraping failed, or a pipeline backed up. Therefore, design separate checks for:

- Targets or exporters no longer being scraped.
- Critical metrics failing to appear within the expected interval.
- Stale timestamps or pipeline latency exceeding freshness targets.
- Unusually low sample counts relative to traffic or operating schedules.
- Periodic jobs failing to start or finish within the allowed window.

For late-arriving data, distinguish event time from ingestion time. A job may finish on time while events reach the backend late; or data may flow steadily while the job itself ran late. These two cases require different signals and responses.

Do not treat no-data as always indicating a service outage. A service may receive no traffic overnight; track operating schedules or use heartbeat signals to distinguish "expected inactivity" from "collection pipeline stopped."

## 11. Testing Timing Choices

Before enabling a page, test at least these scenarios:

1. Condition crosses threshold for less than `for`: alert must not fire.
2. Condition persists longer than `for`: alert must fire within expected latency bounds.
3. Condition oscillates around threshold: verify pending resets and flapping behavior.
4. Recovery condition: confirm `keep_firing_for` or hysteresis behaves properly.
5. Late or missing data: verify no-data and freshness alerts.
6. Low traffic: confirm error ratios do not cause false pages or mask real failures.
7. Multiple alerts in one incident: confirm `group_wait` and grouping do not overly delay pages.
8. Unacknowledged alert: verify escalation runs independently of repeat notifications.

Measure the elapsed time from injecting the test signal to rule firing and notification delivery. Repeat across varied data patterns and load levels. Document the results in the runbook or rule docs so future maintainers know why the windows and pending durations were chosen.

## 12. Checklist for Choosing Windows and Pending Durations

For each rule, verify:

1. Does the data window contain enough samples and match the data emission rate?
2. Does the window react fast enough given how quickly impact escalates?
3. Does the evaluation interval align with the scrape interval and detection targets?
4. Does `for` filter short fluctuations without overly delaying response?
5. Are minimum traffic checks or synthetic signals in place for low-traffic services?
6. Is there a strategy for no-data and late-arriving data?
7. Does recovery timing avoid flapping without keeping alerts firing too long?
8. Are `group_wait`, `group_interval`, and `repeat_interval` separated conceptually from detection timing?
9. Is the total time from incident start to on-call page within the response target?
10. Have short breaches, sustained breaches, recovery, and missing data all been tested?

If an alert only works well when data is pristine and traffic is steady, it is not reliable enough for production. Test behavior under realistic conditions and tune timing based on evidence.

## Conclusion

The data window defines how much history computes the signal; the evaluation interval sets check frequency; `for` requires persistence before firing; and grouping/notification parameters control delivery and reminders. Short windows speed up reaction at the risk of noise, while long windows are steadier at the risk of slower detection. By choosing these intervals around data frequency, traffic, SLIs/SLOs, burn rates, and required response time, operations teams can cut down flapping while catching incidents in time.
