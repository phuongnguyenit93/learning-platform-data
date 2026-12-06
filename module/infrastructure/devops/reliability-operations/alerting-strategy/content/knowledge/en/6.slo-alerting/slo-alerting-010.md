# Designing Latency Alerts by Target-Compliance Request Ratio

A service can show low average latency while still making a subset of users wait far too long. Therefore, when quality commitments are expressed as the percentage of requests completing within a time limit, alerts must measure the target-compliance request ratio directly. This shows what share of requests are meeting the committed experience and how fast degradation is consuming the error budget.

In **DEVOPS_ALERTING_STRATEGY**, SLO-based alerting connects service health signals to user impact. This lesson focuses on ratio-based latency SLIs: for example, "at least 99% of requests must complete within 300 ms." It covers SLI/SLO definitions, measuring compliance ratios with histograms, calculating burn rates, choosing alert windows, routing, and testing.

## 1. Expressing Latency Targets as an SLI

Before writing rules, translate the experience commitment into a measurable condition. A ratio-based latency SLI typically takes the form:

\[
\text{Latency SLI} = \frac{\text{requests with latency within threshold}}{\text{total eligible requests}}
\]

For example, if the target is 99% of requests completing within 300 ms, a request counts as **good** when latency is less than or equal to 300 ms; requests exceeding 300 ms count as **bad**. The good ratio is good requests divided by total eligible requests. The bad ratio is the remainder:

\[
\text{Bad ratio} = 1 - \text{Good ratio}
\]

An illustrative SLO:

| Component | Value |
|---|---|
| Service | checkout-api |
| SLI | Ratio of HTTP requests completing in at most 300 ms |
| SLO target | 99% of requests meet threshold |
| SLO window | Rolling 30 days |
| Good event | Request with duration ≤ 300 ms |
| Bad event | Request with duration > 300 ms |
| Error budget | 1% of requests in the 30-day window may exceed 300 ms |

These figures are examples. The 300 ms threshold must be grounded in user experience, business journeys, load analysis, and service commitments. An internal API, a payment operation, and a reporting query may require different targets.

### Selecting the Right Request Set

The denominator must represent the exact set of requests covered by the SLO commitment. Decide clearly:

- Are successful and failed requests included in the same SLI, or is availability tracked separately?
- Are health checks, metric scrapes, synthetic traffic, or internal requests excluded?
- Do all routes share one latency target or need separate SLOs?
- How are client-canceled requests, timeouts, and retries counted?
- Are all production regions, versions, and replicas included, or only a specific scope?

Exclusion rules must be defined upfront and applied consistently to both numerator and denominator. Never drop slow or failed requests from the denominator just to make the SLI look better. If route groups have different targets, split SLIs by route or workload rather than merging unequal objectives.

## 2. Target-Compliance Ratio vs. Percentiles

Target-compliance ratios and percentiles are related, yet differ in how they are expressed and aggregated.

| Measurement | Question Answered | Key Caveats |
|---|---|---|
| Ratio of requests ≤ threshold | What percentage of requests meet the commitment? | Directly matches SLOs phrased as "x% of requests under y ms" |
| p95/p99 latency | What is the 95th/99th percentile latency? | Useful for inspecting tail shape; requires care when aggregating |
| Average latency | What is the mean latency? | Can hide a subset of very slow requests |

If the SLO is "99% of requests within 300 ms," the target-compliance ratio is the direct measurement. p99 can describe a closely related property when distributions and estimation match, yet percentiles do not directly tell you the bad-request ratio that spent error budget in a window. Furthermore, you cannot average p99 across multiple replicas to derive service-wide p99. With classic histograms, you can sum bucket counts across replicas and compute the ratio over all requests.

Never rely solely on average latency to alert on a ratio-based SLO. For instance, 99 requests taking 100 ms and one request taking 5 seconds yield an average around 149 ms; the average looks low even though one request severely breached the 300 ms threshold. Good/bad ratios preserve information about requests falling outside the target.

## 3. Collecting Latency Data with Histograms

To calculate the ratio of requests not exceeding a fixed threshold, the histogram metric needs a bucket at that exact threshold or one matching the SLI definition. With Prometheus classic histograms, series typically look like:

- `http_request_duration_seconds_bucket`: count of requests with duration less than or equal to bucket boundary `le`.
- `http_request_duration_seconds_count`: total number of observed requests.
- `http_request_duration_seconds_sum`: total duration across requests, useful for calculating averages.

Buckets are cumulative. If bucket `le="0.3"` has value 950 and `_count` is 1,000 in the same scope, then 950/1,000 = 95% of requests completed in at most 300 ms. The bad ratio is 5%.

Illustrative PromQL for good ratio over 5 minutes:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3", environment="production"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

Bad ratio in the same window:

~~~promql
1 - (
  sum by (service) (
    rate(http_request_duration_seconds_bucket{
      le="0.3", environment="production"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count{
      environment="production"
    }[5m])
  )
)
~~~

This calculation applies to classic histograms. Ensure bucket `le="0.3"` is actually configured and both numerator and denominator apply identical filters for service, environment, route, and request type. If the bucket does not exist, the query cannot measure the exact threshold. With native histograms or other telemetry systems, query syntax may differ; verify semantics before using them as an SLI.

### Choosing Buckets and Labels

Having a bucket right at the SLO threshold makes ratios direct and easy to explain. You do not need too many buckets, but boundaries must align closely with key experience thresholds. Labels such as `service`, `environment`, and `route` should remain stable. Avoid `user_id`, `request ID`, or URLs with dynamic values because high cardinality inflates storage and query costs.

When aggregating across multiple replicas, sum bucket rates and counts first, then divide. Never calculate per-replica ratios and take an unweighted average, as each replica can handle different request volumes. If routes have different targets, preserve `route` in grouping and define separate SLOs.

## 4. From SLO to Error Budget

The error budget is the allowed portion of requests failing the SLI during the SLO window. If the SLO requires 99% of requests within 300 ms, the allowed bad ratio is:

\[
\text{Allowed bad ratio} = 1 - 0.99 = 0.01
\]

That means 1% of requests over the 30-day window may exceed 300 ms. With 10 million eligible requests in the window, the error budget corresponds to roughly 100,000 bad requests. This is a request-count budget, not service downtime minutes.

Good/bad ratios in a short window show current state. To understand budget consumption speed, use **burn rate**:

\[
\text{Burn rate} = \frac{\text{Observed bad ratio}}{\text{Allowed bad ratio}}
\]

Example for a 99% SLO:

| Observed Bad Ratio | Burn Rate | Interpretation |
|---:|---:|---|
| 0.5% | 0.5x | Consuming budget at half the average allowed speed |
| 1% | 1x | Consuming at the exact average budget speed |
| 3% | 3x | Consuming budget 3 times faster |
| 10% | 10x | Consuming budget 10 times faster |

A burn rate above 1 does not automatically require paging. Weigh speed, duration, request volume, user impact, and response policy together. A tiny spike across a few requests may not justify waking on-call; a high sustained burn rate under heavy traffic may need immediate paging.

## 5. Using Short and Long Windows to Detect Burn Rate

A short window reacts rapidly to new incidents, yet is prone to spikes or sparse samples. A long window is steadier and shows whether the issue persists, yet can delay detection. Combining both makes alerts responsive while confirming the issue is still occurring.

For a 99% SLO over a 30-day window, you can reference two illustrative tiers:

| Alert Type | Long Window | Short Window | Burn Rate in Both Windows | Approximate Budget Meaning |
|---|---:|---:|---:|---|
| Fast burn | 1 hour | 5 minutes | 14.4x | 1 hour at 14.4x consumes about 2% of 30-day budget |
| Slow burn | 6 hours | 30 minutes | 6x | 6 hours at 6x consumes about 5% of 30-day budget |

Budget consumed over a span can be estimated by:

\[
\text{Budget consumed} \approx \text{Burn rate} \times \frac{\text{Alert window}}{\text{SLO window}}
\]

The 14.4x and 6x tiers are common starting points for 30-day SLOs, not mandatory thresholds. Owning teams should select levels based on service criticality, response time, traffic, and acceptable budget consumption before paging or ticketing.

### Why Both Windows Are Necessary

Suppose the slow-request ratio spikes for 5 minutes and recovers quickly. The 5-minute window shows the spike, while the 1-hour window likely stays below the fast-burn threshold. Combining both conditions prevents paging on a brief spike that is no longer ongoing. When both 5-minute and 1-hour windows show very high burn rates, there is evidence the issue is severe and sustained enough to warrant action.

Do not replace the short window with a very long `for` clause. The long window already confirms the trend; adding a long `for` can delay paging unnecessarily. A short `for` can be used to prevent state flips from a single evaluation once total detection latency is checked.

## 6. Creating Recording Rules for Latency SLIs

Recording rules enable reusing good/bad ratio calculations, cut down repetitive long expressions, and keep SLI logic identical across dashboards and alerts. The example below calculates the ratio of requests exceeding 300 ms per service across multiple windows:

~~~yaml
groups:
  - name: latency-sli-recording
    interval: 30s
    rules:
      - record: service:latency_bad_ratio:rate5m
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[5m])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[5m])
            )
          )
      - record: service:latency_bad_ratio:rate1h
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[1h])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[1h])
            )
          )
      - record: service:latency_bad_ratio:rate30m
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[30m])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[30m])
            )
          )
      - record: service:latency_bad_ratio:rate6h
        expr: |
          1 - (
            sum by (service) (
              rate(http_request_duration_seconds_bucket{
                le="0.3", environment="production"
              }[6h])
            )
            /
            sum by (service) (
              rate(http_request_duration_seconds_count{
                environment="production"
              }[6h])
            )
          )
~~~

Metric names `http_request_duration_seconds_*`, the 300 ms bucket, labels, and windows are all examples. If multiple services use different latency thresholds, do not share one recording rule hardcoding `le="0.3"`; separate by SLO or emit configured SLI metrics. Ensure rules evaluate only after source metrics have data and handle zero-request cases explicitly.

## 7. Fast-Burn and Slow-Burn Alert Examples

With a 99% SLO, the allowed bad ratio is 0.01. A fast-burn alert can require burn rate above 14.4 in both 1-hour and 5-minute windows. A slow-burn alert can require burn rate above 6 in both 6-hour and 30-minute windows.

~~~yaml
groups:
  - name: latency-slo-alerts
    rules:
      - alert: LatencySloFastBurn
        expr: |
          (
            service:latency_bad_ratio:rate1h / 0.01 > 14.4
          )
          and on (service)
          (
            service:latency_bad_ratio:rate5m / 0.01 > 14.4
          )
          and on (service)
          (
            sum by (service) (
              increase(http_request_duration_seconds_count{
                environment="production"
              }[5m])
            ) > 100
          )
        for: 1m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Latency SLO burning fast on {{ $labels.service }}"
          description: "Bad ratio exceeded 14.4x budget in both 1-hour and 5-minute windows."
          runbook_url: "https://runbooks.example/slo/latency"

      - alert: LatencySloSlowBurn
        expr: |
          (
            service:latency_bad_ratio:rate6h / 0.01 > 6
          )
          and on (service)
          (
            service:latency_bad_ratio:rate30m / 0.01 > 6
          )
          and on (service)
          (
            sum by (service) (
              increase(http_request_duration_seconds_count{
                environment="production"
              }[30m])
            ) > 600
          )
        for: 2m
        labels:
          severity: ticket
          team: checkout
        annotations:
          summary: "Latency SLO experiencing sustained burn on {{ $labels.service }}"
          description: "Bad ratio exceeded 6x budget in both 6-hour and 30-minute windows."
          runbook_url: "https://runbooks.example/slo/latency"
~~~

In this example, `increase(...) > 100` and `> 600` are illustrative minimum-traffic filters. They prevent a handful of requests from generating a huge ratio that does not represent meaningful impact. Traffic thresholds must be tuned per service; for low-request workloads, longer windows or supplementary synthetic-check SLIs may be needed. Never treat zero requests as 100% good; maintain a separate availability or no-traffic alert when the service should have traffic.

Recording rules and alert rules must share exact label scope, SLO target, and request definitions. If `service` alone cannot distinguish policies, add `route` or `workload` to both recording rules and matching conditions. Receivers for `checkout` must be configured in real routing; examples do not create receivers automatically.

## 8. Selecting Actions and Severity by Budget Consumption Speed

SLO alerts should trigger proportional actions. Fast burn usually means the service is losing budget very fast and needs immediate response. Slow burn indicates sustained quality decline; it may warrant a ticket, business-hours investigation, or mitigation planning before the budget runs dry.

| Situation | Typical Appropriate Action |
|---|---|
| Fast burn on production service with sufficient traffic | Page on-call, identify slow route/dependency, and mitigate impact |
| Sustained slow burn without major immediate impact | Create priority ticket, analyze trends, and schedule remediation |
| Low burn rate within budget | Monitor dashboards and trends |
| Zero requests while service should have traffic | Check availability, ingress, routing, or synthetic checks |
| Latency rising on a critical route | Route to owner of that route or workload |

Never define severity from a single burn-rate number alone. Evaluate remaining SLO margin, burn rate, time of day, journey criticality, and whether on-call can reduce impact. An alert should page only when the recipient has an actionable step that needs immediate execution.

## 9. Handling Low Traffic and Insufficient Data

Ratios over small denominators fluctuate sharply. If 5 minutes see only 2 requests and one exceeds 300 ms, the bad ratio is 50%, yet that rarely signals a broad outage. Conversely, zero requests does not mean every request met target.

Common remedies:

- Set minimum traffic thresholds on short windows, tuned per service.
- Use longer windows for low-request services to gather sufficient samples.
- Split SLOs by route or traffic group with matching behavior.
- Use synthetic checks on critical journeys when real traffic is low or sporadic.
- Create separate alerts for no traffic, scrape failures, missing histograms, and stale telemetry.
- Track request counts alongside ratios so on-call engineers understand measurement confidence.

Do not substitute a tiny arbitrary denominator merely to avoid `NaN`, as that fabricates fake ratios when requests are absent. In PromQL, `0/0` yields `NaN`; handle no-data via traffic gates, absence alerts, or explicit rules rather than treating it as a valid good/bad ratio.

## 10. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Alerting only on average latency | Hides a group of very slow requests | Measure target-compliance request ratio or latency distribution |
| Averaging p99 across replicas | Produces wrong aggregate result | Sum buckets/counts first, then compute ratios or quantiles from aggregated histogram |
| Lacking a bucket at the SLO threshold | Cannot compute exact good ratio | Configure a bucket right at the SLO boundary |
| Numerator and denominator use different filters | Skewed SLI | Align service, route, environment, and request set |
| Merging routes with different SLOs | One route masks degradation on another | Separate SLIs by target and workload |
| Using only a short window | Prone to paging on sparse samples or spikes | Combine short and long windows |
| Using only a long window | Slow detection | Add a short window to spot fast burn |
| Ignoring no-traffic/no-data | Fails to detect downtime or lost telemetry | Maintain separate alerts for traffic, scrapes, and missing data |
| Setting burn-rate thresholds without volume | Pages from a couple of requests | Add minimum sample gates or suitable windows |
| Using one latency threshold for all services | Target misses actual user experience | Define SLOs per service and journey |

## 11. Investigation Runbook for Latency SLO Burn

When a fast-burn or slow-burn alert fires, on-call engineers can proceed in sequence:

1. Verify service, environment, route, SLO target, windows, and start time.
2. Open dashboards for good ratio, bad ratio, burn rate, request volume, and p50/p95/p99.
3. Identify the route, version, region, or client group with the highest slow-request ratio.
4. Inspect traces to locate spans or dependencies inflating latency; correlate with logs and timeout errors.
5. Check recent changes such as deployments, configuration, database queries, caches, connection pools, or traffic surges.
6. Execute approved mitigations: roll back, shed load, disable faulty features, or adjust capacity.
7. Monitor bad ratio across both short and long windows; confirm latency returns to target and abnormal budget burn stops.
8. Update the incident, record root cause, and create long-term remediation tasks.

Do not close an incident merely because p50 or average latency dropped. Confirm the target-compliance request ratio has recovered, volume is large enough to conclude, and critical routes are clear. If telemetry or histograms went missing, verify the data pipeline before declaring the SLO healthy.

## 12. Testing Latency SLO Alerts

Testing must cover normal conditions, mild breaches, fast burn, slow burn, sparse samples, and missing data. Use synthetic data or staging environments to verify rules and routing.

| Scenario | Expected Outcome | Verification Point |
|---|---|---|
| 99.5% of requests within 300 ms on 99% SLO | Bad ratio below budget | No false burn alerts fire |
| 95% of requests within 300 ms briefly | Short window reflects rising bad ratio | Alert fires only if multi-window condition holds |
| Sustained high bad ratio | Fast burn or slow burn fires per threshold | Accurate severity and receiver |
| Short spike then recovery | Long window does not confirm sustained decay | Unnecessary pages avoided |
| Low traffic | Volume filter or long window applies properly | No pages triggered from a few requests |
| Zero requests | No-traffic/availability rule evaluated separately | No-data not treated as 100% good ratio |
| Missing bucket at threshold | Metric config validation catches bug | Unmeasurable SLIs rejected |
| One replica slow, others normal | Service-wide ratio weighted by request count | No unweighted averaging across replicas |
| Good ratio recovers | Burn rate drops and alert resolves per policy | Both long and short windows return to normal |
| Lost histogram or scrape | Telemetry alert detects gap | Missing data not mistaken for SLO compliance |

Verify query outputs using a dataset with known request counts. For example, 1,000 requests comprising 990 requests ≤ 300 ms and 10 requests > 300 ms must produce a 99% good ratio, 1% bad ratio, and 1x burn rate for a 99% SLO. This test dataset confirms buckets, denominators, aggregations, and burn-rate math.

## 13. Pre-Release Checklist

- [ ] SLI clearly describes eligible requests and latency threshold.
- [ ] SLO target, SLO window, and allowed bad ratio are defined.
- [ ] Request set, routes, environment, and exclusions are consistent.
- [ ] Histograms include a bucket at the SLO threshold and matching `_count`.
- [ ] Good/bad ratios are calculated after properly summing request counts.
- [ ] Low traffic, no traffic, no data, and stale telemetry are handled.
- [ ] Burn rate equals observed bad ratio divided by allowed bad ratio.
- [ ] Short and long windows catch both fast burn and slow burn.
- [ ] Burn-rate thresholds, volume gates, and severities fit the budget and response policy.
- [ ] Routing, owner, dashboard, and runbook are verified.
- [ ] Short spikes, sustained breaches, sparse samples, recovery, and lost histograms are tested.
- [ ] Alert effectiveness tracking and post-incident SLO review processes exist.

A solid SLO-based latency alert reveals the ratio of requests meeting commitments, error budget consumption, and degradation velocity across time windows. When SLIs are defined consistently, histograms aggregated correctly, burn rates paired with traffic volume, and alerts routed to teams able to act, on-call engineers can prioritize by actual user impact rather than staring at a lone latency number.
