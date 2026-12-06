# Designing Multi-Window and Multi-Burn-Rate Alerts

An SLO-based alert must answer two questions: how fast is the service consuming its error budget, and is that condition still occurring right now? Looking at only a long window can keep an alert firing after the issue is fixed. Looking at only a short window reacts too easily to transient fluctuations. Combining multiple windows and multiple error budget burn-rate levels distinguishes incidents requiring waking up an on-call engineer from degradations needing monitoring or a ticket.

In DEVOPS_ALERTING_STRATEGY, alerts must tie to service health, SLOs, and user impact. Multi-window, multi-burn-rate design turns SLO targets into concrete response conditions that can be tested, routed, and linked to runbooks.

## 1. From SLOs to Error Budgets

An SLO (Service Level Objective) is a quantitative target for service experience or outcomes over a period. For example, a 99.9% availability SLO over 30 days means at most 0.1% of eligible events may fail success criteria within that period.

Before creating alerts, define the SLI and eligible events:

- For availability SLIs, specify which requests or transactions count as good and which count as failed.
- For latency SLIs, specify which requests count as good, such as completing within 300 ms; requests exceeding the limit are bad events.
- For correctness or freshness SLIs, define incorrect outputs or stale data according to business criteria.
- Establish rules for handling valid canceled requests, invalid inputs, retries, timeouts, and external dependency errors. Rules must stay consistent with the agreed SLO.

The error budget is the allowed portion of bad events within the SLO period. If the SLO is 99.9%, the allowed error ratio is:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

If there are 1,000,000 eligible requests in the period, the corresponding budget is 1,000 failed requests. This conversion helps visualize scale; when traffic changes, the actual request-count budget changes as well.

A 99.9% SLO does not mean the service is allowed a 0.1% error rate every minute. The budget is calculated across the entire specified SLO window. An error burst concentrated in a few minutes can spend most of the budget and demand fast action, even if the monthly average remains close to target.

## 2. What Is Burn Rate and How Is It Calculated?

Burn rate measures error budget consumption speed relative to the pace permitted if the service were barely meeting its SLO. Formula:

\[
\text{Burn rate} = \frac{\text{Observed bad-event ratio}}{1 - \text{SLO}}
\]

With a 99.9% availability SLO, the allowed error ratio is 0.1%. If the observed error ratio in a window is 1.44%, the burn rate is:

\[
\frac{1.44\%}{0.1\%} = 14.4
\]

This means the service is consuming its error budget 14.4 times faster than the allowed pace. A burn rate of 1 corresponds to the error pace that drains the budget right at period end if maintained continuously. A burn rate above 1 means the budget is depleting faster than planned; below 1 means the current pace is lower than the average allowed rate.

For an SLO with an evaluation period of length (T), if burn rate (B) holds steady over a span (W), the fraction of budget consumed is approximately:

\[
\text{Budget consumed} = B \times \frac{W}{T}
\]

Example for a 30-day SLO period:

| Burn Rate | Duration Sustained | Approximate Monthly Budget Consumed |
|---:|---:|---:|
| 14.4x | 1 hour | 2% |
| 6x | 6 hours | 5% |
| 3x | 1 day | 10% |
| 1x | 3 days | 10% |

This formula helps choose thresholds based on how much budget the organization is willing to spend before taking action. It assumes relatively steady burn rate over the span evaluated; with fluctuating data, it serves as an estimate based on observed window ratios.

## 3. Why Are Multiple Windows Needed?

A long window and a short window offer two complementary views:

- **Long window** shows budget consumption over a span large enough to confirm the incident has meaningful impact.
- **Short window** confirms the bad condition is still occurring near the current moment.

Using only a long window allows a finished error burst to keep the average error rate elevated for the remainder of the window. Alerts can keep firing even after the service has recovered. Using only a short window allows a brief spike or a handful of bad requests to cross the threshold and cause unnecessary pages.

Multi-window alerting typically requires both conditions to hold:

```text
burn rate over the long window exceeds threshold
AND
burn rate over the short window exceeds the same threshold
```

The long window confirms significant budget has already been consumed; the short window confirms immediate response is needed. Once the short condition stops holding, the alert can resolve sooner instead of waiting for the entire long window to elapse.

Common pairs often size the short window at roughly one-twelfth of the long window:

| Long Window | Short Window | Purpose |
|---:|---:|---|
| 1 hour | 5 minutes | Detect very fast burn |
| 6 hours | 30 minutes | Detect multi-hour sustained degradation |
| 1 day | 2 hours | Track daily budget consumption |
| 3 days | 6 hours | Detect slow but persistent degradation trends |

These pairs are reference examples, not mandatory settings. Adjust them for SLO period, traffic, criticality, and the time on-call needs to resolve issues.

## 4. Multiple Burn-Rate Tiers to Categorize Actions

Not every accelerated budget burn warrants waking an on-call engineer. Multiple burn-rate tiers route alerts according to urgency and budget at risk.

A reference configuration for a 30-day SLO:

| Response Level | Burn Rate | Long/Short Window Pair | Approximate Budget Consumed if Sustained Over Long Window | Action |
|---|---:|---:|---:|---|
| Fast page | 14.4x | 1 hour / 5 minutes | 2% in 1 hour | Wake on-call, investigate immediately |
| Sustained page | 6x | 6 hours / 30 minutes | 5% in 6 hours | Page or escalate per on-call policy |
| Priority ticket | 3x | 1 day / 2 hours | 10% in 1 day | Create priority ticket, handle during business hours or per internal SLA |
| Tracking ticket | 1x | 3 days / 6 hours | 10% in 3 days | Investigate trend and plan to reduce budget burn |

The two page tiers cover fast budget consumption; the two ticket tiers cover slower degradation. A critical service may choose lower thresholds or faster ticket routing. A less critical service may pick different thresholds, though every adjustment must reflect agreed impact and response times.

Do not copy these numbers without checking the SLO period. If the SLO period is 7 days instead of 30 days, the same burn rate and duration will consume a different share of budget. Use the formula (B \times W/T) to recalculate.

## 5. Calculation Example for a 99.9% 30-Day SLO

Suppose the checkout service has a 99.9% successful-transaction SLO over 30 days. The allowed error ratio is 0.1%.

Over the last hour, the system observes a 1.44% error rate:

\[
\text{Burn rate}_{1h} = \frac{1.44\%}{0.1\%} = 14.4x
\]

Over the last five minutes, the error rate is also 1.6%:

\[
\text{Burn rate}_{5m} = \frac{1.6\%}{0.1\%} = 16x
\]

Both windows exceed 14.4x, so the fast-page condition can fire. If the 1-hour error rate remains 1.44% while the last five minutes dropped to 0.2%, the short burn rate is 2x. The `AND` condition no longer holds; the incident may have been mitigated and pages do not need to stay active merely because the long window still carries old errors.

Conversely, if the last five minutes exceed 14.4x while the 1-hour window is only at 2x, a brief spike may not yet have consumed enough budget to trigger a fast page. The system can still log the signal, though a separate alert should be considered if a specific journey or transaction carries severe impact.

## 6. Implementing Multi-Window, Multi-Burn-Rate in Prometheus

First, standardize recording rules to compute error ratios per window. The example below uses counter `http_requests_total`; metric names and labels must match actual instrumentation:

```yaml
groups:
  - name: checkout-slo-recording
    interval: 30s
    rules:
      - record: checkout:request_error_ratio:rate5m
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m]))
      - record: checkout:request_error_ratio:rate1h
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[1h]))
          /
          sum(rate(http_requests_total{service="checkout"}[1h]))
      - record: checkout:request_error_ratio:rate30m
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[30m]))
          /
          sum(rate(http_requests_total{service="checkout"}[30m]))
      - record: checkout:request_error_ratio:rate6h
        expr: |
          sum(rate(http_requests_total{service="checkout",code=~"5.."}[6h]))
          /
          sum(rate(http_requests_total{service="checkout"}[6h]))
```

These recording rules produce error ratios; burn rate is computed by dividing that ratio by the `0.001` allowed error ratio of a 99.9% SLO. Additional rules for 2h, 1d, 6h, and 3d can be added to support ticket tiers.

Illustrative fast-page alert rule requiring both 1-hour and 5-minute windows to exceed 14.4x:

```yaml
groups:
  - name: checkout-slo-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorBudgetBurnFast
        expr: |
          (
            checkout:request_error_ratio:rate5m / 0.001 > 14.4
          )
          and
          (
            checkout:request_error_ratio:rate1h / 0.001 > 14.4
          )
        labels:
          severity: page
          service: checkout
          slo: checkout-availability
        annotations:
          summary: "Checkout is rapidly burning its error budget"
          description: "Burn rate exceeded 14.4x across 1-hour and 5-minute windows. Check SLI and runbook."
          runbook_url: "https://runbooks.example/checkout-slo"
```

The sustained-page alert rule can use the 6-hour and 30-minute pair with a 6x threshold. Priority tickets use 1 day and 2 hours at 3x; tracking tickets use 3 days and 6 hours at 1x. Each tier should carry clear names, severities, and routes so Alertmanager or an equivalent system handles them properly.

This configuration snippet is an illustration for one service and one SLO. In real systems, keep labels consistent between recording rules across both windows so `and` matches time series accurately. When calculating across multiple services or regions, aggregate by required labels such as `service` and `region`, and intentionally use `on(...)` or `ignoring(...)` when matching vectors. Avoid accidentally matching alerts across two different services.

### The `for` Clause and Evaluation Interval

The rule evaluation interval (`interval`) sets how often Prometheus evaluates expressions. Windows like `[5m]` or `[1h]` determine the data span used. The `for` attribute holds an alert in pending state until the expression remains true for the required duration.

With multi-window alerts, the short window already confirms near-current status. Adding a long `for` duration can delay paging unexpectedly. Add a short `for` only if real data shows anti-flapping is needed; calculate total latency including scrape interval, evaluation interval, window, `for`, Alertmanager wait times, and notification delivery latency.

## 7. Low Traffic, Missing Data, and Edge Cases

Because burn rate is a ratio, it can grow very large with only a few bad requests. On low-traffic services, a single error can send the error ratio far above threshold even though very few users are impacted. However, do not blindly add a minimum sample count condition if a single transaction carries heavy consequences.

Consider these approaches:

- Display error ratio, absolute error count, and total request count together in the window.
- Set minimum traffic conditions for ratio alerts when SLI and business needs allow.
- Use separate alerts for critical transactions, unrecoverable business states, or security errors.
- For low-request flows, consider longer windows for representative sampling, but not so long that page-worthy impacts are missed.
- Distinguish valid zero traffic from uncollected metrics. Missing data does not mean the error ratio is 0.

In Prometheus, if the denominator is 0 or time series vanish, division may return no result. Alerts are needed for missing telemetry or a service emitting zero requests when traffic is expected. You can use the `up` metric, heartbeats, or synthetic signals to check the measurement path.

For latency SLOs, define bad events per request exceeding the latency threshold and then compute the bad-event ratio. Do not take p99 and divide it directly by the allowed error ratio; burn rate must use bad events over total eligible events per the SLI definition.

## 8. Choosing Thresholds and Windows by Business Criticality

Reference values are only starting points. Before applying them, consider:

1. **SLO period:** 7, 28, 30, or 90 days changes budget consumption rates.
2. **Journey criticality:** checkout, login, or transaction recording may need faster response than less critical features.
3. **Traffic and distribution:** services with seasonal, hourly, or regionally concentrated traffic need separate inspection.
4. **Desired detection time:** the time from impact start to page must be short enough to still mitigate damage.
5. **Remediation capacity:** whether the on-call team has the runbooks, permissions, and dependencies needed to act when paged.
6. **Data quality:** whether scrape intervals, event time, late data, sampling, and missing series distort calculations.

Replay historical data from known incidents to observe when each window pair would fire, which cases would be missed, and how many non-actionable alerts would trigger. Tune thresholds based on evidence, and document the rationale and decision owner.

## 9. Routing, Grouping, and Inhibition Across Alert Tiers

Different burn-rate tiers should drive different actions:

- **Page:** send to current on-call and service owner; payload needs impact, burn rate, both breached windows, start time, and runbook.
- **Priority ticket:** create work with an owner and SLA deadline per internal conventions; route to a tracking channel rather than waking on-call if immediate intervention is not required.
- **Tracking ticket:** provide trends, consumed budget level, and a recommendation to review in the next operational cycle.

Grouping should aggregate by stable labels like `service`, `slo`, `environment`, `region`, and `severity`. Do not group by `request_id`, `trace_id`, or high-churn labels. When a fast page is active, inhibition can suppress lower-tier ticket notifications for the same service and SLO, while keeping independent alerts for other regions or journeys intact.

Never allow a lower-tier alert to mask a separate severe page. Inhibition rules must specify exact source and target labels, service/region scope, and be tested when two incidents occur independently.

Notifications should help recipients understand which burn tier fired, which two windows met the condition, the corresponding SLO and error budget, and the expected action. A lone burn-rate number is insufficient to guide remediation.

## 10. Testing Multi-Window, Multi-Burn-Rate Alerts

Before enabling paging, test from SLI calculation through final notification:

1. **Verify SLI:** confirm good events, bad events, eligible events, and SLO period match approved definitions.
2. **Verify calculations:** generate data with a known error ratio and confirm burn rate equals error ratio divided by allowed error ratio.
3. **Short spike:** push the short window above threshold while keeping the long window below; confirm the fast page does not fire.
4. **Sustained incident:** push both fast-page windows above threshold; confirm the alert fires and routes to on-call.
5. **Recovery:** restore the error ratio so the short window drops below threshold while the long window stays elevated; confirm the page resolves as designed.
6. **Moderate burn:** simulate 6x, 3x, and 1x pairs; confirm each page/ticket tier fires on its exact window pair and threshold.
7. **Low traffic:** test one or a few bad requests, zero requests, and vanished metrics; confirm missing data is not interpreted as healthy.
8. **Multiple services/regions:** confirm vector matching does not mispair time series and one failing region does not mask another.
9. **Grouping and inhibition:** confirm related pages and tickets group or inhibit within the right scope, while independent alerts still reach recipients.
10. **Runbooks and escalation:** verify on-call can open dashboards, queries, and runbooks; verify escalation works when unacknowledged.

After drills, measure time from SLI degradation to rule firing, time for Alertmanager to deliver notifications, rate of non-actionable pages, and budget consumed before human response. Record missed cases and adjust window pairs or burn-rate tiers if needed.

## 11. SLO Alert Specification Template

The template below helps service owners, SREs, and on-call teams align before implementation:

```text
Service name and user journey:
SLI and good/bad/eligible event definitions:
SLO and evaluation period:
Allowed error ratio (1 - SLO):
Metric source and missing-data handling:
Burn rate = error ratio / allowed error ratio:
Response tier: page / priority ticket / tracking ticket
Burn-rate threshold:
Long window:
Short window:
Combination condition: AND / other approved rule
Evaluation interval and for duration:
Minimum traffic condition:
Recovery threshold and alert closure rules:
Severity, routing, grouping, and inhibition:
Dashboard, queries, and runbook:
Test scenarios for spike, sustained, recovery, and missing data:
Owner, approver, and next review date:
```

Before promoting to production, confirm every threshold maps to a specific SLO, the long window reflects meaningful budget consumption, the short window confirms current state, the alert tier leads to clear action, and the delivery path to on-call has been tested. Done right, burn rate ceases to be just a dashboard number and becomes a consistent basis for deciding when to page, when to file a ticket, and when to review service quality.
