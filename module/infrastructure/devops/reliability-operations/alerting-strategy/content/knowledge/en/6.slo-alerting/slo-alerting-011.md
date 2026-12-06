# Applying Alerting to Time-Based and Request-Based SLOs

In **DEVOPS_ALERTING_STRATEGY**, SLO-based alerting must mirror how service quality is evaluated. Two SLI models are common: measuring the fraction of time a service stays in a good state, and measuring the fraction of requests or events handled well. Both can use error budgets and burn rates to decide when to wake an on-call engineer, yet their counting methods, data interpretation, and low-traffic handling differ.

Pick the right model before writing rules. If the SLI counts time while the alert divides by request count, or if the SLI counts requests while the alert averages minute-level status, the alert may stop representing the committed SLO.

## 1. Two Ways to Measure SLOs

### Time-Based SLOs

A time-based SLI evaluates a service over fixed-length time intervals, such as every 1 minute. Each interval is classified as **good** or **bad** according to a defined condition. The SLO is the fraction of good intervals over the evaluation period.

For example, a minute counts as good when critical endpoints can serve users and the error rate during that minute does not exceed the allowed threshold. If the condition fails, that minute counts as bad. With equal-weight intervals:

\[
\text{Time good ratio} = \frac{\text{number of good intervals}}{\text{total eligible intervals}} \times 100\%
\]

This model suits commitments like "service available 99.9% of the time" or "batch system processes on time in 99.5% of measurement intervals." Clearly specify bucket length and what makes a bucket good. A single failed probe does not necessarily turn the whole minute bad; rules can require multiple consecutive failed checks, multi-point confirmation, or an error threshold within the bucket.

Because every interval carries equal weight, a bad minute during low-traffic midnight consumes the same amount of time-based error budget as a bad minute during peak hours. That makes sense when the commitment truly concerns continuous uptime. If the goal is measuring individual request experience, use a request-based SLI.

### Request- or Event-Based SLOs

A request-based SLI counts each eligible request or event and classifies its outcome as good or bad. Each request is counted once under the chosen unit. The SLO is the ratio of good requests over the period:

\[
\text{Request good ratio} = \frac{\text{number of good requests}}{\text{total eligible requests}} \times 100\%
\]

For instance, a request is good when it returns an accurate result and finishes within 300 ms. Requests that time out, return service errors, or exceed the latency limit are bad. Out-of-scope requests like internal health checks can be excluded from the denominator as agreed.

This model suits commitments like "at least 99.9% of valid API requests succeed" or "99% of transactions complete within 2 seconds." Each request carries equal weight, so high-traffic periods contribute more heavily to the ratio than quiet periods.

### Quick Comparison

| Characteristic | Time-Based SLO | Request-Based SLO |
|---|---|---|
| Counting unit | Fixed time interval | Eligible request or event |
| Good/bad | Status of each interval | Outcome of each request/event |
| Weighting | Equal weight per time interval | Equal weight per request/event |
| Best suited for | Time-based availability, batch schedules, continuous readiness services | APIs, transactions, message processing, user actions |
| Measurement risks | Coarse buckets can hide brief outages; probes may not represent all users | Low traffic causes volatile ratios; retries or double-counting skew denominators |

Do not pick a model solely because an existing metric is convenient to query. Choose based on the service commitment and user behavior being measured.

## 2. Defining Error Budgets for Each Model

The error budget is the allowed margin of failure over the SLO period. Given a target good ratio (S), the allowed bad ratio is:

\[
\text{Allowed bad ratio} = 1 - S
\]

In this formula, (S) is expressed as a ratio between 0 and 1. For a 99.9% SLO, the allowed bad ratio is 0.1% or 0.001.

Example over a 30-day period:

- **Time-based:** 30 days contain 43,200 minutes. A 99.9% SLO allows at most 43.2 bad minutes if each minute is one eligible bucket.
- **Request-based:** with 10,000,000 eligible requests, a 99.9% SLO allows at most 10,000 bad requests.

These two budgets share the same percentage allowance yet use different units. You cannot equate 43 bad minutes to 10,000 bad requests. A brief outage at peak traffic can generate thousands of bad requests while consuming little time budget; a bad minute at low traffic consumes the same time budget as a peak minute while producing only a few bad requests.

Before configuring alerts, document the SLO target, SLO period, counting unit, event scope, and rules for excluding maintenance or out-of-scope traffic. Never alter exclusion rules just to make an error budget look better after an incident has happened.

## 3. Calculating Burn Rate to Gauge Budget Depletion Speed

Burn rate compares the observed bad ratio to the allowed bad ratio:

\[
\text{Burn rate} = \frac{\text{Observed bad ratio}}{\text{Allowed bad ratio}}
\]

A burn rate of 1 means the service is consuming its error budget at the exact average rate permitted in the period. A burn rate of 10 means consumption is 10 times faster than that pace. If high burn rates persist, the error budget will deplete before the SLO period ends.

Example: a 99.9% SLO has an allowed bad ratio of 0.1%. If the bad ratio in the latest window is 1.44%:

\[
\text{Burn rate} = \frac{1{,}44\%}{0{,}1\%} = 14{,}4
\]

For a 30-day SLO, if a 14.4 burn rate lasts one hour, the fraction of error budget consumed is roughly:

\[
14{,}4 \times \frac{1}{30 \times 24} = 2\%
\]

The burn-rate math is identical for both models. The difference lies in how observed bad ratio is computed: time-based uses bad time slices over total eligible time slices; request-based uses bad requests over total eligible requests.

## 4. Choosing Short and Long Windows for Alerting

A short window detects newly emerging incidents. A long window confirms the incident is persistent enough to matter for the error budget. Using both together avoids paging on brief error spikes while catching ongoing degradation.

For a 30-day SLO, these burn-rate threshold pairs are common starting points:

| Reference Budget Consumption | Burn Rate | Long Window | Corresponding Short Window | Meaning |
|---|---:|---:|---:|---|
| Roughly 2% of budget in 1 hour | 14.4 | 1 hour | 5 minutes | Very fast incident, requires early paging |
| Roughly 5% of budget in 6 hours | 6 | 6 hours | 30 minutes | Sustained degradation, still requires response during on-call shift |
| Roughly 10% of budget in 3 days | 1 | 3 days | 6 hours | Persistent degradation, usually triggers a ticket or page depending on severity and on-call policy |

These are reference thresholds for a 30-day SLO period, not mandatory defaults. For 7-day or 90-day periods, recalculate budget consumption and pick matching thresholds. Also consider flow criticality, mitigation capability, and acceptable noise levels.

A multi-window condition typically requires both short and long windows to exceed the same burn-rate threshold. The long window confirms meaningful impact; the short window ensures the incident is still active. When the long window stays over threshold after the short window recovers, log the incident or open an investigation ticket instead of continuing to page.

## 5. Designing Alerts for Time-Based SLOs

### Building Time-Slice Metrics

Choose a fixed bucket, such as one minute, and emit counters for good/bad buckets or an equivalent metric. Every eligible bucket must be classified exactly once. Metric example:

```text
service_sli_time_slices_total{service="checkout", environment="production", outcome="good"}
service_sli_time_slices_total{service="checkout", environment="production", outcome="bad"}
```

Bucket conditions can combine synthetic checks from multiple regions, actual error rates, or completion of a critical task. For example, a bucket is bad when at least two of three regions fail synthetic checks, or an endpoint's error rate crosses a threshold within that bucket. Document this logic clearly so on-call engineers know what one bad minute signifies.

### Computing Bad Ratio and Burn Rate

With monotonically increasing counters, calculate the bad ratio in a window using `increase`:

```promql
sum(increase(service_sli_time_slices_total{
  service="checkout", environment="production", outcome="bad"
}[5m]))
/
sum(increase(service_sli_time_slices_total{
  service="checkout", environment="production", outcome=~"good|bad"
}[5m]))
```

For a 99.9% SLO, the bad-ratio threshold at a 14.4 burn rate is 1.44%. You can create recording rules for bad ratios across windows and then define alert rules:

```yaml
groups:
- name: checkout-time-slo
  rules:
  - record: service:time_sli_bad_ratio:rate5m
    expr: |
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome="bad"
      }[5m]))
      /
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[5m]))
  - record: service:time_sli_bad_ratio:rate1h
    expr: |
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome="bad"
      }[1h]))
      /
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[1h]))
  - alert: CheckoutTimeSLOBurnRateHigh
    expr: |
      service:time_sli_bad_ratio:rate5m > 0.0144
      and
      service:time_sli_bad_ratio:rate1h > 0.0144
    labels:
      severity: page
      slo_type: time
    annotations:
      summary: "Checkout is burning time-based error budget rapidly"
      runbook_url: "https://runbooks.example.invalid/checkout-slo"
```

This is an illustrative example; replace metrics, labels, thresholds, and runbook URLs to match the real system. In practice, initialize both `outcome="good"` and `outcome="bad"` counter series at 0 so calculations still return 0 before any bad events happen. Before production rollout, add minimum bucket-count conditions to avoid ratios built on one or two samples, and add separate alerts for missing data. Never allow division by a zero denominator to be interpreted as a healthy SLO.

## 6. Designing Alerts for Request-Based SLOs

### Emitting Good and Bad Counters

Each eligible request must increment exactly one counter. Example:

```text
service_sli_requests_total{service="checkout", environment="production", outcome="good"}
service_sli_requests_total{service="checkout", environment="production", outcome="bad"}
```

A request may count as good when the transaction completes, returns accurate results, and stays within 500 ms. Timeouts, 5xx errors, or responses slower than 500 ms are bad. If a request violates multiple criteria, still count it as bad only once. Out-of-scope requests are excluded per agreed rules.

### Computing Bad Ratio and Burn Rate

Request-based bad ratio over 5 minutes:

```promql
sum(rate(service_sli_requests_total{
  service="checkout", environment="production", outcome="bad"
}[5m]))
/
sum(rate(service_sli_requests_total{
  service="checkout", environment="production", outcome=~"good|bad"
}[5m]))
```

For a 99.9% SLO, a 14.4 burn rate over the 5-minute/1-hour pair also corresponds to a bad ratio exceeding 1.44% in both windows:

```yaml
groups:
- name: checkout-request-slo
  rules:
  - record: service:request_sli_bad_ratio:rate5m
    expr: |
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome="bad"
      }[5m]))
      /
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[5m]))
  - record: service:request_sli_bad_ratio:rate1h
    expr: |
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome="bad"
      }[1h]))
      /
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[1h]))
  - alert: CheckoutRequestSLOBurnRateHigh
    expr: |
      service:request_sli_bad_ratio:rate5m > 0.0144
      and
      service:request_sli_bad_ratio:rate1h > 0.0144
    labels:
      severity: page
      slo_type: request
    annotations:
      summary: "Checkout is burning request-based error budget rapidly"
      runbook_url: "https://runbooks.example.invalid/checkout-slo"
```

With counters, `rate` suits computing velocity ratios within a window; `increase` can also be used when comparing raw growth across the full window. Crucially, numerator and denominator must share the same metric family, service/environment filters, and window. Initialize both good and bad counter series at 0 so zero bad events yield a 0 ratio rather than missing series. Under very low traffic, do not page on a bare ratio without minimum request counts or corroborating signals.

## 7. Handling Low Traffic, Missing Data, and Anomalous Data

Request-based SLIs can swing wildly with just a few requests. For example, one bad request out of two total requests yields a 50% bad ratio, yet rarely indicates a broad outage. Apply one or more safeguards:

- Require a minimum number of eligible requests in the window before paging on a ratio.
- Use longer windows for low-traffic services.
- Pair with multi-region synthetic checks to catch failures when real traffic is absent.
- Maintain separate alerts for critical errors with clear impact, such as all transactions timing out.
- Display good, bad, and total counts alongside ratios so on-call engineers can judge sample size.

Time-based SLIs also carry data risks: if the job emitting time slices stops running, having no new buckets does not mean every bucket is good. Distinguish three states: good bucket, bad bucket, and missing data. Never automatically convert missing data into good.

Create dedicated telemetry alerts for:

- Counters or exporters stopping updates.
- Failed scrapes or vanished targets.
- Rising unclassified event ratios.
- Zero denominators when the service is expected to be active.
- Late-arriving data exceeding acceptable pipeline latency.

"No data" alerts should route appropriately to the team owning telemetry or the monitoring platform. If telemetry loss prevents assessing service health, severity can be high; however, clearly state it is an observability failure rather than asserting the service itself is definitely down.

## 8. Combining SLO Alerts with Impact and Actionability

High burn rate signals budget consumption speed, yet paging decisions also depend on impact and actionability. When designing routing, weigh:

1. **Impact scope:** error ratio, affected users or transactions, regions, and business flows involved.
2. **Budget burn speed:** burn rate and percentage of error budget consumed in the window.
3. **Continuity:** whether both short and long windows confirm the incident.
4. **Intervention capability:** whether on-call has concrete mitigations or needs another team's help.
5. **Ownership:** route to the team accountable for that service and SLO, with a runbook.

A triage pattern to apply:

| Condition | Action |
|---|---|
| Very high burn rate across short and long windows, production service, user impact | Page on-call team immediately |
| Moderate sustained burn rate, no signs of urgent outage yet | High-priority ticket or business-hours notification |
| Low burn rate steadily consuming budget | Monitor trends, schedule reliability improvement work |
| Missing telemetry or insufficient samples to conclude | Measurement-quality alert, investigate pipeline, and verify via other signals |

Never fire multiple separate pages for the same incident just because time-based and request-based SLIs react to one root cause. Keep both SLIs to observe both dimensions, while grouping by service, incident, or cause so on-call receives one context-rich notification.

## 9. Examples of Choosing Models and Reading Alerts

Suppose checkout has a 99.9% SLO over 30 days.

**Scenario A – Service goes down for one peak-hour minute.** The time-based SLI records one bad minute. The request-based SLI records thousands of bad requests. If the core commitment is completed user requests, the request-based budget reflects the impact better. If the commitment is continuous uptime, the time-based budget still records one minute of lost availability.

**Scenario B – One bad minute during off-peak hours.** The time-based SLI still records one bad minute. The request-based SLI may see only a few bad requests with minimal impact on the overall ratio. That does not automatically make the outage unimportant; check business flows, user accessibility, and synthetic checks.

**Scenario C – Request bad ratio climbs to 2% over 5 minutes while the 1-hour window stays normal.** The short window crossed the 1.44% threshold, but the long window has not confirmed. If the rule uses two-window AND logic, paging does not trigger yet. The system can still surface a low-level investigation alert or dashboard view to track progression.

**Scenario D – Request-based SLI receives zero requests for one hour.** With a zero denominator, you cannot conclude the good ratio is 100%. If checkout normally receives continuous traffic, this may signal broken routing or telemetry; check synthetic checks, gateway, and metric pipeline.

## 10. Rule Testing and Post-Deployment Operations

Before enabling production paging, verify both measurement logic and alert delivery:

- [ ] SLI matches its type: time-based uses time slices; request-based uses eligible requests/events.
- [ ] Each unit is counted only once and classified good/bad by clear rules.
- [ ] Numerator, denominator, labels, and windows share the same service/environment scope.
- [ ] SLO target and allowed bad ratio match the actual SLO period.
- [ ] Burn rate and budget consumption are tested with synthetic data or historical queries.
- [ ] Short and long windows behave as expected; brief incidents do not keep paging after recovery.
- [ ] Handling exists for low traffic, zero denominators, and lost telemetry.
- [ ] Alerts carry severity, service owner, dashboard, and runbook.
- [ ] Notifications reach the right on-call rotation; acknowledgment and unacknowledged escalation are verified.
- [ ] Clear resolution rules exist and alerts are verified not to loop endlessly.

Post-deployment, track page counts, non-actionable page ratios, acknowledgment time, mitigation time, and error budget spent. If request-based alerts are frequently noisy under low traffic, adjust minimum samples or windows. If time-based alerts miss brief outages, review bucket length and classification rules. When both models yield different conclusions, check whether it reflects genuine weighting differences or an instrumentation bug.

Effective SLO alerting starts with choosing the right measurement unit. Time-based SLOs answer how much of the time the service stays good; request-based SLOs answer how many requests are served well. Preserving that definition across burn-rate math, alert windows, and routing delivers signals aligned with service commitments so on-call teams can act in time.
