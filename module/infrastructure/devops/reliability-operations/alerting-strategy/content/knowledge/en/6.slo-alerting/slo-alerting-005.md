# Relating Burn Rate to SLO Windows and Budget Exhaustion Time

Burn rate indicates how many times faster a service is consuming its error budget compared to the rate allowed by the SLO. This metric links degradation observed over a short interval to the reliability objective across the entire SLO period. Understanding that relationship allows operations teams to distinguish a brief error burst from a trend threatening the budget, estimate the time left before budget exhaustion, and choose suitable alert thresholds.

A high burn rate does not automatically mean paging; you must evaluate duration, eligible event volume, user scope, flow criticality, and ability to intervene. Conversely, a lower burn rate can still warrant attention if it persists and steadily drains the budget.

After this lesson, you will be able to:

- Calculate error budgets from SLO targets and define the measurement denominator.
- Calculate burn rate from the bad-event ratio within an evaluation window.
- Explain why the same burn rate carries different meaning when the SLO window changes.
- Estimate time to exhaustion based on burn rate and remaining budget.
- Design multi-window, multi-burn-rate alerts to balance detection speed and stability.
- Identify calculation limits when traffic is low, data is missing, or SLOs are regionally scoped.

## 1. SLOs, Error Budgets, and Measurement Windows

An SLO (Service Level Objective) is a quantitative target for an SLI over a period. For event-based SLIs, clearly define:

- **Good event:** an event counted as successful.
- **Bad event:** an event failing success criteria.
- **Eligible event:** an event within scope included in the measurement.
- **SLO target:** minimum good-event ratio required over the period.
- **SLO window:** the time range used to compute results, such as 7 days or 30 days.

For example, a checkout service has an SLO of 99.9% eligible requests succeeding over 30 days. The allowed bad-request ratio is:

\[
\text{Allowed error ratio} = 1 - 0.999 = 0.001 = 0.1\%
\]

This 0.1% is the proportional error budget. If there are 10,000,000 eligible requests in the period, the corresponding budget is:

\[
10{,}000{,}000 \times 0.001 = 10{,}000
\]

That allows at most 10,000 bad requests in the period under the selected SLI definition. If the SLI excludes requests like health checks or valid user cancellations, those events must stay out of the denominator. Eligibility definitions must remain consistent between SLO reporting and alerting.

### SLO Windows Are Not Evaluation Windows

The two window types serve different roles:

| Window | Meaning | Example |
|---|---|---|
| SLO window | The period used to evaluate reliability targets and budgets. | Last 30 days. |
| Evaluation window | The data span used to calculate burn rate during an alert evaluation. | 5 minutes, 1 hour, 6 hours, or 1 day. |

A 30-day SLO can be alerted using multiple shorter evaluation windows. A 5-minute alert detects new degradations; a 1-hour or 6-hour window indicates whether burn has lasted long enough to threaten the objective.

An SLO window can be a rolling window (sliding continuously) or a calendar window (fixed calendar period). With rolling windows, older events gradually age out of the calculation over time. With calendar windows, the budget resets upon entering a new period according to policy. When forecasting budget exhaustion time, you must know the exact window type and how the organization calculates remaining budget.

## 2. How Is Burn Rate Calculated?

Burn rate compares the actual error ratio against the allowed error ratio:

\[
\text{Burn rate} =
\frac{\text{Observed error ratio}}
{\text{Allowed error ratio}}
\]

Where:

\[
\text{Observed error ratio} =
\frac{\text{Bad eligible events}}
{\text{All eligible events}}
\]

And:

\[
\text{Allowed error ratio} = 1 - \text{SLO target}
\]

If the SLO target is 99.9%, the allowed error ratio is 0.1%. If the observed bad-request ratio in an evaluation window is 2%, then:

\[
\text{Burn rate} = \frac{0.02}{0.001} = 20
\]

The service is consuming its error budget 20 times faster than the steady pace assumed across the entire SLO period.

### Interpreting Burn Rate

| Burn Rate | Meaning |
|---:|---|
| 0 | No bad events observed in the window, provided data is complete and valid. |
| 0.5 | Consuming budget at half the steady pace of the full SLO period. |
| 1 | Consuming budget at the exact steady pace that exhausts the budget at period end if maintained continuously. |
| 2 | Consuming 2 times faster than the steady pace. |
| 10 | Consuming 10 times faster than the steady pace. |
| 20 | Consuming 20 times faster than the steady pace. |

A burn rate of 1 does not mean the budget is exhausted. It describes the current speed relative to the allowed pace. Budget consumed is a separate cumulative quantity that should be viewed alongside burn rate.

### Example for a 99.9% 30-Day SLO

Suppose observed bad-request ratios in measurement windows are:

| Observed Error Ratio | Burn Rate | Interpretation |
|---:|---:|---|
| 0.05% | 0.5 | Consuming budget slower than the steady pace. |
| 0.1% | 1 | Exact steady pace of the SLO period. |
| 0.5% | 5 | Consuming budget 5 times faster. |
| 1% | 10 | Consuming budget 10 times faster. |
| 2% | 20 | Consuming budget 20 times faster. |

The observed error ratio must be computed over the exact same set of eligible events as the SLI. If one calculation includes excluded requests and another does not, burn rate will no longer reflect the true SLO budget.

## 3. Relating Burn Rate to the SLO Window

Burn rate is a relative ratio, yet the amount of budget consumed also depends on the evaluation window length relative to the SLO window.

If burn rate remains roughly constant over a duration \(t\), the fraction of error budget consumed during that span is approximately:

\[
\text{Budget consumed fraction}
\approx
\text{Burn rate} \times \frac{t}{W}
\]

Where \(W\) is the SLO window length and \(t\) is the observation duration. Both must use the same time unit.

With a 30-day SLO window, a burn rate of 10 lasting 1 day consumes approximately:

\[
10 \times \frac{1}{30} = 0.3333
\]

That is roughly 33.3% of the entire error budget. If a burn rate of 10 lasts only 1 hour:

\[
10 \times \frac{1}{30 \times 24} \approx 0.0139
\]

That is roughly 1.39% of the budget. The same burn rate sustained for different durations consumes vastly different amounts of budget.

### Same Burn Rate, Different SLO Windows

Suppose burn rate equals 6 and lasts 6 hours:

| SLO Window | Approximate Budget Consumed |
|---|---:|
| 7 days | \(6 \times 6 / 168 = 21.43\%\) |
| 30 days | \(6 \times 6 / 720 = 5\%\) |
| 90 days | \(6 \times 6 / 2160 = 1.67\%\) |

Therefore, you cannot take one burn-rate threshold and apply it across all SLO windows without examining duration and the budget share the organization is willing to consume before responding.

## 4. Estimating Time to Error Budget Exhaustion

Time to exhaustion estimates when the remaining error budget will run out if the current burn rate persists.

If starting with a full budget and a steady burn rate:

\[
\text{Time to exhaust} \approx \frac{W}{B}
\]

Where:

- \(W\): SLO window length.
- \(B\): current burn rate.

If only a fraction \(R\) of the initial budget remains:

\[
\text{Time to exhaust} \approx \frac{W \times R}{B}
\]

Here \(R\) is the remaining budget ratio, between 0 and 1. For example, if 40% of the budget remains, \(R = 0.4\).

### Step-by-Step Calculation Example

The SLO is 99.9% over 30 days. The allowed error ratio is 0.1%. Current burn rate is 20.

If the entire budget remains untouched:

\[
\frac{30\ \text{days}}{20} = 1.5\ \text{days} = 36\ \text{hours}
\]

If only 40% of the budget remains:

\[
\frac{30 \times 0.4}{20} = 0.6\ \text{days} = 14.4\ \text{hours}
\]

If the burn rate drops to 5 while 40% of the budget remains:

\[
\frac{30 \times 0.4}{5} = 2.4\ \text{days}
\]

| Burn Rate | Remaining Budget | Estimated Time to Exhaustion |
|---:|---:|---:|
| 20 | 100% | 36 hours |
| 20 | 40% | 14.4 hours |
| 10 | 40% | 28.8 hours |
| 5 | 40% | 2.4 days |
| 2 | 40% | 6 days |

This calculation assumes constant burn rate and accurate measurement of remaining budget. In practice, error rates vary with traffic, incidents get mitigated, and rolling windows gradually expire older events. Thus, time to exhaustion is a conditional forecast based on current state, not a guaranteed exhaustion timestamp.

### Do Not Confuse the Three Quantities

| Quantity | Question Answered |
|---|---|
| Burn rate | How many times faster than the steady pace is the budget being consumed? |
| Budget consumed | What portion of the budget has already been spent in the SLO window? |
| Time to exhaustion | If the current pace continues, how long until the remaining budget runs out? |

A service may have a high burn rate from an incident that just started, leaving cumulative budget spent still low. Another service may have a moderate burn rate yet have nearly exhausted its budget from earlier incidents. The two cases must be assessed differently.

## 5. Choosing Evaluation Windows for Timely Detection

A short window catches changes rapidly but fluctuates easily at low traffic. A long window is steadier but can mask a fresh error burst or stay elevated after an incident is resolved.

| Characteristic | Short Window | Long Window |
|---|---|---|
| Detection speed | Fast | Slower |
| Sensitivity to bursts | High | May smooth out brief bursts |
| Stability | Prone to fluctuation | Usually more stable |
| Suitable for | Confirming current state, supporting fast paging | Evaluating sustained burn trends and affected budget volume |
| Risk | Noise from low samples or transient issues | Delayed detection or lingering alerts after recovery |

No single window length fits every service. Choose based on traffic, impact speed, data latency, and the time on-call needs to respond. An SLI with thousands of requests per second can use shorter windows than an SLI with only dozens of transactions per hour.

## 6. Multi-Window, Multi-Burn-Rate Alerting

A common approach checks a long window and a short window simultaneously. The long window confirms substantial burn over a broad enough span; the short window confirms the condition is still active near the present moment.

Logic example:

~~~text
PAGE if:
  burn_rate(1h) > 14.4
  AND
  burn_rate(5m) > 14.4
~~~

Checking only the 1-hour window means an incident that ended 50 minutes ago can keep the average high for some time. The 5-minute window confirms errors are still ongoing. Checking only 5 minutes means a brief burst can page even when total budget consumed is negligible. The two windows complement each other.

### Reference Tiers for a 30-Day SLO

An illustrative threshold set commonly used for 30-day SLOs:

| Tier | Burn Rate | Long Window | Short Window | Approximate Budget Consumed Over Long Window |
|---|---:|---:|---:|---:|
| Fast page | 14.4x | 1 hour | 5 minutes | 2% |
| Slower page | 6x | 6 hours | 30 minutes | 5% |
| Ticket / slow alert | 3x | 1 day | 2 hours | 10% |

Calculation for the first row:

\[
14.4 \times \frac{1}{30 \times 24}
= 0.02 = 2\%
\]

Calculation for the second row:

\[
6 \times \frac{6}{30 \times 24}
= 0.05 = 5\%
\]

Calculation for the third row:

\[
3 \times \frac{24}{30 \times 24}
= 0.10 = 10\%
\]

These are reference starting points, not mandatory policy. Adjust according to service criticality, error budget policy, traffic, response capacity, and risk tolerance. With a 7-day or 90-day SLO window, corresponding budget consumption differs if burn rate and evaluation windows stay unchanged.

### Why Are Both Windows Needed?

- The long window avoids overreacting to a very short spike in errors.
- The short window avoids paging based on a stale long-term average after the service recovers.
- Applying the same threshold across both windows signals that the burn rate is both substantial over a wider span and still high right now.
- Different tiers create fast-response, slower-response, and ticket paths scaled to budget consumption.

Do not apply AND logic between every unrelated signal in the system. Here, the long/short window pair measures the same SLI and detects the same degradation pattern; that provides a clear rationale for requiring both. A separate alert confirming widespread payment failure still needs its own paging route when it represents a severe symptom.

## 7. Burn-Rate Calculation and PromQL Examples

Suppose metric **http_requests_total** has **service** and **outcome** labels, where **outcome="bad"** indicates a bad request per the SLI definition. With a 99.9% SLO, the allowed error ratio is 0.001.

Burn rate over a 1-hour window:

~~~promql
(
  sum by (cluster) (
    rate(http_requests_total{service="checkout", outcome="bad"}[1h])
  )
  /
  sum by (cluster) (
    rate(http_requests_total{service="checkout"}[1h])
  )
) / 0.001
~~~

Burn rate over a 5-minute window uses the same calculation, replacing [1h] with [5m].

An illustrative multi-window condition:

~~~promql
(
  (
    sum by (cluster) (
      rate(http_requests_total{service="checkout", outcome="bad"}[1h])
    )
    /
    sum by (cluster) (
      rate(http_requests_total{service="checkout"}[1h])
    )
  ) / 0.001 > 14.4
)
and
(
  (
    sum by (cluster) (
      rate(http_requests_total{service="checkout", outcome="bad"}[5m])
    )
    /
    sum by (cluster) (
      rate(http_requests_total{service="checkout"}[5m])
    )
  ) / 0.001 > 14.4
)
~~~

Both branches retain the cluster label, so the `and` operator compares results for the same cluster. If the system requires partitioning by region or service, retain identical label sets on both sides or use explicit vector matching.

This example illustrates the calculation. In real configurations:

- Verify outcome="bad" truly represents SLI bad events; do not rely on an undefined error code.
- Ensure numerator and denominator share the same scope, labels, and units.
- Establish a policy for low traffic and zero denominators.
- Check how metrics are initialized before any bad requests occur; an absent counter can prevent the expression from returning series.
- Add `for`, labels, severity, and annotations per organizational alerting conventions.
- Test rules with normal data, error data, missing data, and a cluster receiving zero traffic.

Do not add an arbitrary minimum traffic condition if doing so can hide errors on a low-volume yet critical transaction flow. If a sample count threshold is needed, base it on the SLI and add separate checks for no traffic or missing telemetry.

## 8. Turning Burn Rate into Operational Action

Burn rate is useful only when paired with an action and an owner. A policy table might include:

| Condition | Recommended Action | Example Routing Target |
|---|---|---|
| High burn rate, rapid budget depletion, ongoing impact | Page on-call and open incident per procedure. | Service owner's on-call rotation. |
| Moderate but sustained burn rate, budget projected to exhaust within period | Create priority ticket or alert during business hours. | Service owning team. |
| High budget already spent, but current burn rate is low | Review prior incidents, monitor remaining budget, and consider curbing risky changes. | Service owner and reliability lead. |
| Burn rate equals 0, but telemetry is incomplete | Do not conclude the service is error-free; alert on telemetry health. | Observability team. |
| High burn rate limited to one region or transaction group | Page scoped to the affected region/group while retaining partition labels. | Service on-call plus dependency team if needed. |

Time to exhaustion can help determine severity. If remaining budget is projected at 30 minutes while typical response and recovery take 2 hours, urgency must be high. If projected time remaining is 10 days and the team can fix it during business hours, a ticket may fit better. Always consider impact scope and transaction criticality; a critical transaction may need paging even before overall budget is threatened.

### Combining Burn Rate with Error Budget Policy

Organizations can define governance actions once budget consumption hits specific milestones, such as:

- Reviewing root causes and remediation plans at 25% budget consumption.
- Pausing high-risk changes at 50% budget consumption.
- Requiring reliability approval or slowing release velocity at 75% budget consumption.

These milestones are policy examples. They differ from burn-rate alerts: percentage of budget spent is a cumulative state, whereas burn rate is consumption speed within a window. Do not treat a budget-percentage milestone as if it measured current velocity.

## 9. Cases Requiring Careful Interpretation

### Low Traffic

With few requests, one or two errors can spike the error ratio sharply. Examine absolute error counts, the denominator, transaction type, and criticality alongside the ratio. Longer windows may be needed, though not stretched so far that critical flow incidents go missed.

### Zero Traffic

If the denominator is 0, burn rate may be undefined or return no series. This does not mean burn rate equals 0. Check gateway traffic or synthetic probes and detect missing telemetry separately. For services expected to always receive requests, zero traffic may itself be a symptom needing an alert.

### Missing or Late Data

If one region stops sending metrics, global aggregation can show an artificially low error ratio. The true status may be unknown or unobservable. Monitor freshness, coverage, and pipeline health alongside SLIs.

### Incident Already Ended

A long window can keep reporting high burn rates after an error is fixed because past errors still sit in the averaging range. The short window helps verify current state. Nevertheless, budget already consumed still counts toward the SLO window.

### Rolling SLO Windows

With a rolling window, old error events age out over time. Remaining budget can rise again as older error events fall outside the period. The time-to-exhaustion formula is a simple forecast; simulating the rolling window against historical data is more accurate when needed for governance projections.

### Time-Based Uptime SLOs

For time-based SLIs (e.g., percentage of minutes the service is available), the denominator may be eligible minutes or time units. Burn-rate calculation remains observed error ratio divided by allowed error ratio, but you must clearly define what constitutes a bad time unit and how partial outages are handled. Do not mix event-based SLIs and time-based SLIs in the same calculation.

## 10. Process for Designing SLO Burn-Rate Alerts

1. **Confirm the SLI:** define good, bad, and eligible events; identify data sources and scope.
2. **Confirm the SLO window:** rolling or calendar, its length, and when the budget refreshes.
3. **Calculate allowed error ratio:** subtract the SLO target from 1, keeping full precision.
4. **Select evaluation windows:** pick a long window to measure meaningful budget loss and a short window to verify ongoing errors.
5. **Select burn-rate thresholds:** tie thresholds to acceptable budget consumption ratios and response times.
6. **Estimate time to exhaustion:** factor in remaining budget assuming the burn rate holds; document forecast limits.
7. **Assign severity and owner:** specify page, ticket, or dashboard along with the accountable team.
8. **Handle no-data and low traffic:** define behavior for zero denominators, vanished metrics, failed scrapes, and zero requests.
9. **Test:** replay data to verify firing, recovery, and multi-window handling.
10. **Review post-incident:** compare forecasted burn rate against actual budget consumed and response time.

## 11. Calculation Exercise

A service has a 99.95% SLO over 30 days. Currently, the bad-request ratio over the last 2 hours is 0.5%. The system has already consumed 30% of its error budget.

Calculate:

1. What is the allowed error ratio?
2. What is the burn rate over the 2-hour window?
3. If the burn rate holds steady, roughly how long until the remaining budget runs out?
4. If the burn rate drops by half, how does time to exhaustion change?

**Solution**

Allowed error ratio:

\[
1 - 0.9995 = 0.0005 = 0.05\%
\]

Burn rate:

\[
\frac{0.005}{0.0005} = 10
\]

Remaining budget is 70%, so:

\[
\text{Time to exhaust}
= \frac{30 \times 0.7}{10}
= 2.1\ \text{days}
\]

If burn rate drops by half to 5:

\[
\frac{30 \times 0.7}{5}
= 4.2\ \text{days}
\]

This result is a linear projection assuming the burn rate persists. In real evaluations, account for the SLO window, rolling budget, traffic, aging-out of prior error events, and remediation capacity.

## 12. Pre-Production Checklist for Burn-Rate Alerts

- [ ] SLI clearly defines good, bad, and eligible events.
- [ ] SLO target and SLO window are accurately specified.
- [ ] Allowed error ratio is derived from the true SLO target.
- [ ] Burn rate uses the same data scope and event definitions as the SLI.
- [ ] Evaluation windows are clearly distinguished from the SLO window.
- [ ] Time to exhaustion accounts for remaining budget rather than assuming a full budget.
- [ ] Thresholds map to acceptable budget consumption and response times.
- [ ] Multi-window checks evaluate both long trends and near-current status.
- [ ] Alerts confirming severe impact still work when one window or secondary signal is missing.
- [ ] Low traffic, zero denominator, missing data, and no traffic have explicit handling.
- [ ] Labels preserve required routing dimensions such as service, team, env, cluster, or region.
- [ ] Notifications include burn rate, windows, SLO target, remaining budget, and runbook.
- [ ] Historical data replay verified both firing and recovery.
- [ ] Budget policy distinguishes consumption speed from cumulative budget spent.

## Conclusion

Burn rate is the ratio between the observed error ratio and the error ratio allowed by the SLO. Evaluation windows show consumption speed over short intervals; the SLO window establishes budget size and how much budget that speed can consume. When estimating time to exhaustion, account for remaining budget and treat the result as a conditional forecast. Combining long and short windows ensures alerts both reflect substantial budget drain and confirm the incident is still active, helping on-call teams act at the right moment.
