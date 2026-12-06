# Combining Long Windows with Short Windows to Confirm Conditions

An SLO-based alert must distinguish an ongoing incident from a brief error burst that has already self-recovered. Using only a short window can cause a spike to trigger a page even when the impact does not last. Using only a long window can keep the system alarming after the service has recovered or detect incidents too slowly. Combining two windows evaluates both the severity of recent degradation and whether that condition still holds at the present moment.

In the DEVOPS_ALERTING_STRATEGY module, the multi-window alerting technique supports alerts grounded in SLIs, SLOs, and error budgets. The long window confirms that degradation is substantial over a meaningful duration; the short window confirms the condition is still active. When both cross the threshold, on-call engineers have stronger evidence to begin action.

## 1. Why Are Two Windows Needed?

An SLI is typically computed from data within a time range. A short window reacts quickly to fresh changes, but is sensitive to fluctuations and small sample sizes. A long window is steadier, revealing trends and cumulative impact, yet can retain the lingering effect of an incident that has already passed.

For example, an API's error rate spikes to 5% for 2 minutes and then returns to normal. The 5-minute window may cross the threshold while the 1-hour window remains low. If paging relies solely on the short window, on-call engineers may be woken up for a spike that has already ended. Conversely, if the past hour had a high error rate while the past 5 minutes have already recovered, a new page may be unnecessary; the team can still review the incident and the error budget lost.

The two windows answer two complementary questions:

- **Long window:** is the degradation large and sustained enough to matter for the SLO?
- **Short window:** is the bad condition still present right now?

The combined condition typically uses AND logic: both the long and short windows must exceed the threshold. This filters brief spikes and avoids paging on an already-recovered state. However, it does not replace standalone alerts for instantaneous incidents such as total service outage or risk of data loss.

## 2. Reviewing SLIs, SLOs, Error Budgets, and Burn Rates

To understand multi-window thresholds, align on these concepts:

- **SLI (Service Level Indicator):** actual quality measurement, such as the ratio of valid requests succeeding.
- **SLO (Service Level Objective):** quality target over a committed window, such as 99.9% of requests succeeding over 30 days.
- **Error budget:** the allowed margin of errors under the SLO. For a 99.9% SLO, the allowed error ratio is 0.1%.
- **Burn rate:** error budget consumption speed relative to the pace allowed by the SLO.

For a request-based availability SLI, the error ratio in a window is:

**error ratio = bad events / (good events + bad events)**

The allowed error ratio is:

**allowed error ratio = 1 - SLO**

And:

**burn rate = observed error ratio / allowed error ratio**

For example, a 99.9% SLO gives an allowed error ratio of 0.1% (0.001). If the observed error ratio in a window is 1.44% (0.0144), the burn rate is:

**0.0144 / 0.001 = 14.4**

This means the service is consuming its error budget 14.4 times faster than the pace corresponding to the SLO. Burn rate is not an error percentage; it is a multiplier compared to the allowed budget consumption speed.

For time-based SLOs rather than request-based ones, or SLIs based on latency, freshness, or completion, define bad events and denominators appropriately before applying the calculation. Do not take a request-based formula and apply it to every SLI type without checking the definition.

## 3. Relating Burn Rate to Budget Consumed

Burn rate helps compare windows of different lengths. For a fixed SLO period, the error budget fraction consumed over a duration can be estimated by:

**budget consumed = burn rate × alert window / SLO period**

Suppose the SLO period is 30 days, equivalent to 720 hours. If the burn rate is 14.4 for 1 hour:

**14.4 × 1h / 720h = 0.02 = 2%**

Thus, if that pace holds for one hour, the service consumes about 2% of the entire 30-day error budget. This is why a fast-burn threshold of 14.4 is commonly used as an example for paging alerts.

Note that the calculation assumes a relatively steady burn rate over the window. It is used to design policy and gauge severity, not as a guaranteed forecast that budget will continue burning at the exact same rate.

## 4. Common Short and Long Window Pairs

A reference policy for a 30-day SLO might pick the following tiers:

| Alert Tier | Target Budget Consumed | Burn Rate | Long Window | Short Window | Suggested Response |
|---|---:|---:|---:|---:|---|
| Fast burn | 2% in 1 hour | 14.4x | 1 hour | 5 minutes | Page on-call |
| Medium burn | 5% in 6 hours | 6x | 6 hours | 30 minutes | Page or high-priority ticket depending on service |
| Slow burn | 10% in 3 days | 1x | 3 days | 6 hours | Ticket, review during business hours |

These tiers are common starting points, not mandatory rules. Adjust based on service criticality, response time, on-call rotation, SLO period, and recovery capability. A payment service may demand a stronger response than an internal report; a system capable of safe automatic load shedding will make different choices than one needing manual intervention.

In these examples, the short window is typically around one-twelfth of the long window. The goal is a confirmation span close to the present that still contains enough samples to evaluate. Do not pick a short window so tiny that it sees only a few requests, or so long that it fails to confirm the condition is ongoing.

## 5. Interpreting Combined Window Results

Suppose both windows share the same burn-rate threshold:

| Long Window | Short Window | Interpretation | Suggested Action |
|---|---|---|---|
| Above threshold | Above threshold | Meaningful degradation and still ongoing | Trigger alert at defined severity |
| Above threshold | Normal | Likely recovered or recent impact subsided | Do not page on AND condition; log and review budget consumed |
| Normal | Above threshold | New spike, insufficient evidence of sustained impact | Monitor, wait for long window confirmation, or rely on standalone incident alerts |
| Normal | Normal | No evidence of threshold breach under this policy | Do not fire |

This table describes the logic of one specific rule. It does not mean a short spike is always harmless. If a single failed request can cause data loss, wrong transactions, or safety impact, a separate business-event alert is needed. Multi-window SLO alerting primarily optimizes responses to service degradation measured by SLIs over time windows.

When the long window exceeds threshold while the short window has returned to normal, the consumed error budget still needs review. A post-incident ticket or event record can be created for analysis. The goal of AND logic is deciding whether to page right now, not erasing impact history.

## 6. Prometheus Example: Fast Burn with 5-Minute and 1-Hour Windows

Suppose checkout has a 99.9% availability SLO, giving an allowed error ratio of 0.001. Metric `http_requests_total` is instrumented with labels `outcome="good"` and `outcome="bad"`. The rule below requires burn rate to exceed 14.4x in both the 5-minute and 1-hour windows:

~~~yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutFastBurn
        expr: |
          (
            (
              sum(rate(http_requests_total{
                service="checkout",
                outcome="bad"
              }[5m]))
              /
              clamp_min(
                sum(rate(http_requests_total{
                  service="checkout",
                  outcome=~"good|bad"
                }[5m])),
                0.000001
              )
            ) / 0.001 > 14.4
          )
          and
          (
            (
              sum(rate(http_requests_total{
                service="checkout",
                outcome="bad"
              }[1h]))
              /
              clamp_min(
                sum(rate(http_requests_total{
                  service="checkout",
                  outcome=~"good|bad"
                }[1h])),
                0.000001
              )
            ) / 0.001 > 14.4
          )
        for: 2m
        labels:
          severity: page
          service: checkout
          team: payments
        annotations:
          summary: "Checkout is burning error budget rapidly"
          description: "Burn rate exceeded 14.4x on both 5-minute and 1-hour windows."
          runbook_url: "https://runbooks.example/checkout/error-budget-burn"
~~~

Both branches compute the error ratio and divide by 0.001 to obtain burn rate. PromQL's AND operator retains left-hand time series only when matching right-hand series exist. Because the example aggregates each branch into a single unlabeled series, both sides match. If alerts must be scoped per region or cluster, preserve the exact same label set in both branches and verify vector matching.

The `for: 2m` field requires the combined expression to remain true for 2 minutes before firing. The two windows already smooth the data, so do not add an overly long `for` duration if fast response is the goal. Account for total latency across scrape interval, rule evaluation interval, short window, `for`, and notification delivery.

`clamp_min` in this example merely prevents division by a zero denominator. It does not turn zero traffic into evidence of health. If there are no requests, the expression may return no time series or statistically meaningless values. Separate alerts are needed for telemetry loss, scrape failures, missing heartbeats, or unexpected traffic drops on paths that should stay active.

## 7. Medium-Burn and Slow-Burn Examples

Not every degradation requires an immediate page. Longer windows detect budget consumption that may not cause immediate disruption yet still threatens the full-period target.

For a 30-day SLO:

- **Medium burn:** consuming 5% of budget in 6 hours equals a 6x burn rate. You can pair 30-minute and 6-hour windows, requiring both to exceed 6x.
- **Slow burn:** consuming 10% of budget in 3 days equals a 1x burn rate. You can pair 6-hour and 3-day windows, requiring both to exceed 1x.

One system might route medium burn to on-call if the business flow is critical and budget is falling fast; another might create a high-priority ticket. Slow burn usually suits tickets and business-hours review, unless the SLO or organizational policy requires a different response level.

Keep rules separate so each rule carries its own severity, owner, summary, and runbook. Merging everything into a single alert makes it hard for recipients to tell how budget burn rates and response deadlines differ.

## 8. Choosing Windows by SLO Period and Load Characteristics

You cannot copy a 5m/1h pair blindly to every service. Select windows based on:

- **SLO period:** 7 days, 30 days, or another cycle.
- **Impact speed:** do errors cause harm within minutes or only after several hours?
- **Traffic and sample count:** does the short window receive enough requests for a stable ratio?
- **Telemetry latency:** delayed metrics or sparse scrapes reduce fast-detection capability.
- **Response time:** how long does on-call need to receive, verify, and mitigate?
- **Budget to protect:** what percentage of budget does policy aim to catch before more is spent?

If traffic is low, a 5-minute window may lack enough samples. You can lengthen the short window, use synthetic monitoring, or track standalone business events. For batch jobs running once a day, request-rate multi-windowing may not fit; use job deadlines, completion, and freshness instead.

The long window must also be shorter than or compatible with the SLO period. An excessively long window may react only after most of the budget is already gone. Simulate budget loss across each burn rate and window before deploying.

## 9. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using only a short window | Pages from short spikes and low samples | Combine with a long window to confirm impact |
| Using only a long window | Slow detection or paging after recovery | Add a short window to verify current condition |
| Using AND with a short window that is too long | New incidents are not confirmed in time | Pick a short window matching impact speed |
| Using a short window with too few samples | Burn rate fluctuates wildly | Lengthen window, check traffic, or use synthetic checks |
| Using the wrong allowed error ratio | Burn rate off by multiples | Compute 1 - SLO accurately per the SLI definition |
| Treating burn rate as error ratio | Thresholds set in wrong unit | Document clearly that burn rate is a multiplier over allowed error ratio |
| Ignoring missing data | Lost telemetry can look healthy | Maintain separate alerts for data sources and heartbeats |
| Adding excessive `for` duration | Detection latency stacks up | Sum total latency from scrape to notification |
| Skipping vector matching checks | AND fails to match time series | Keep identical label sets on both branches and test PromQL |
| Using only one severity | Cannot distinguish fast, medium, and slow burn | Split rules and route by severity |

Another mistake is setting thresholds by budget percentage without checking time. For instance, "2% budget consumed" must specify a window. Spending 2% in 1 hour vs. 2% in 1 day represents vastly different degradation rates.

## 10. Testing Multi-Window Logic Before Paging

Before enabling production routing, verify the following scenarios with test data or rule tests:

1. **Normal:** both short and long windows are below threshold; alert does not fire.
2. **Short spike:** short window crosses threshold while long window stays below; AND alert does not fire.
3. **Sustained degradation:** both windows cross threshold and hold long enough; alert fires.
4. **Recovered:** long window still reflects past errors while short window is normal; alert stops firing per logic.
5. **Low load:** few or zero requests; results do not produce false conclusions about the SLI.
6. **Telemetry loss:** metrics disappear or scrapes fail; data-source alert fires independently.
7. **Regional errors:** one region crosses threshold; only that region's alert fires if regional partitioning is required.
8. **Notification:** firing alert routes to the right team, severity, and runbook.

With Prometheus, you can use `promtool check rules` to validate syntax and `promtool test rules` with simulated input data to verify firing/resolved timings. Also verify PromQL expressions directly in an environment with matching metrics, especially when adding labels or changing aggregations.

After deployment, compare when the SLI degraded, when both windows crossed threshold, when notifications reached on-call, and when the service recovered. If alerts arrive late, inspect the short window, evaluation interval, `for`, and notification latency. If there are too many pages, inspect burn-rate thresholds, good/bad event definitions, low traffic, and flows that do not require urgent response.

## 11. Process for Designing a Window Pair

You can use this sequence for each SLO alert:

1. Identify the SLI, SLO period, and allowed error ratio.
2. Choose the error budget fraction acceptable to consume over a time span.
3. Calculate the burn-rate threshold from that budget share and the long window length.
4. Choose a short window to confirm the condition is still active, balancing traffic and detection latency.
5. Combine both conditions with AND using the same threshold or an explicitly justified pair.
6. Choose severity, owner, notification route, and runbook according to impact speed.
7. Test short spikes, sustained degradation, recovery, low traffic, and missing data.
8. Measure real-world results and tune windows and thresholds to the SLO.

Document why the window pair was chosen, the corresponding budget share, actions when paged, and the review owner. Whenever the SLO period, traffic, telemetry, or response time changes, re-evaluate the policy.

Combining a long window with a short window helps SLO alerting balance sensitivity and reliability. The long window shows whether degradation matters to the error budget; the short window confirms the issue is still happening. When both conditions are tuned to the SLO, traffic, and response capacity, pages have a clearer justification and on-call engineers can focus on incidents requiring action.
