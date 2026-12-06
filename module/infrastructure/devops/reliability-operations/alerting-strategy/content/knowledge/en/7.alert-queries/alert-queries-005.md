# Avoiding Direct Averages of Ratios Across Different Scales

A dashboard can display the success ratio of each region, endpoint, or instance. When you need a single number for the entire service, taking the arithmetic average of those ratios usually produces the wrong result. A region with 100 requests and a region with 10,000 requests do not contribute equally to the overall outcome. An aggregated ratio must be calculated from the event or request counts as the denominator—that is, a **sample-size-weighted average**.

In **DEVOPS_ALERTING_STRATEGY**, alert queries commonly aggregate ratios of successful requests, errors, requests meeting a latency SLO, or jobs completed on time. Averaging ratios across regions or instances while ignoring volume can misjudge service health and error budget consumption. This lesson explains how to compute aggregated ratios correctly, how to write the PromQL/SQL queries, and when to keep groups separate instead of combining them.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why taking the arithmetic mean of ratios with different denominators usually misrepresents the overall ratio.
2. Compute aggregated ratios by dividing the sum of numerators by the sum of denominators.
3. Write PromQL and SQL queries to aggregate ratios weighted by request volume.
4. Avoid distortion when aggregating across regions, instances, endpoints, and time windows.
5. Distinguish a service-wide ratio from the dedicated SLI of a critical user group or workload.
6. Test zero denominators, missing data, counter resets, and conditions that can skew alert queries.

## 1. Why can't you average ratios directly?

A ratio is always formed from two quantities:

\[
\text{Ratio} = \frac{\text{Numerator}}{\text{Denominator}}
\]

For example, the request success ratio is the number of successful requests divided by the total valid requests. The denominator indicates the size of the group that produced that ratio. When groups have different denominators, each ratio represents a different volume of observations.

Suppose a service runs in two regions:

| Region | Successful requests | Total requests | Success ratio |
|---|---:|---:|---:|
| Region A | 90 | 100 | 90% |
| Region B | 9,900 | 10,000 | 99% |

If you take the arithmetic mean of the two ratios:

\[
\frac{90\% + 99\%}{2} = 94.5\%
\]

However, across the whole service there were 9,990 successful requests out of 10,100 requests:

\[
\frac{90 + 9{,}900}{100 + 10{,}000}
= \frac{9{,}990}{10{,}100}
\approx 98.91\%
\]

The 94.5% figure significantly underestimates the overall request success ratio. The reason is that region A contributed only 100 requests but was assigned equal weight with region B, which had 10,000 requests.

The same distortion happens with error ratios. Region A has 10% errors, and region B has 1% errors. The arithmetic mean is 5.5%, whereas the aggregated error ratio is only:

\[
\frac{10 + 100}{100 + 10{,}000}
= \frac{110}{10{,}100}
\approx 1.09\%
\]

Depending on the size of each group, an unweighted arithmetic average can push the overall ratio higher or lower than reality. This is a common mistake when averaging dashboard figures across regions, pods, endpoints, or days.

## 2. The correct aggregation formula: sum numerators and denominators

For group (i), let:

- (n_i): the number of good events or events to count in the group.
- (d_i): the total number of eligible events in the group.
- (r_i = n_i/d_i): the group's ratio.

The aggregated ratio across all groups is:

\[
R = \frac{\sum_i n_i}{\sum_i d_i}
\]

If you already have each group's ratio and corresponding denominator, this can be rewritten as a weighted average:

\[
R = \frac{\sum_i r_i d_i}{\sum_i d_i}
\]

The weight of each group is its share of the total denominator:

\[
w_i = \frac{d_i}{\sum_j d_j}, \qquad R = \sum_i w_i r_i
\]

Groups with more requests contribute a larger weight. Only when every group has the exact same denominator does the arithmetic mean of the ratios equal the aggregated ratio. If denominators differ, preserve the original numerators and denominators or apply exact weights.

Using the two-region example above:

\[
R = \frac{0.90 \times 100 + 0.99 \times 10{,}000}{100 + 10{,}000}
\approx 98.91\%
\]

You cannot recover the exact aggregated ratio from percentages alone without their corresponding denominators or weights. If a system stores only rounded ratios without volume, that data is insufficient to compute a reliable service-wide ratio.

## 3. Aggregating request ratios in PromQL

With a request counter carrying an `outcome` label—such as `outcome="good"` for requests meeting the SLI and other values for those that do not—the 5-minute success ratio should be computed as the sum of good request rates divided by the sum of all request rates:

```promql
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    outcome="good"
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

Error ratios can be computed directly in the same way:

```promql
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

Here `rate()` is computed on each counter series before `sum()` aggregates across instances. This allows Prometheus to detect counter resets for each process prior to aggregation. The numerator and denominator must use the same environment, same service set, and same request definition, differing only in the `outcome` filter to select good or bad events.

If metrics are emitted as separate counters `http_server_requests_good_total` and `http_server_requests_total`, the query likewise divides the summed rate of the good counter by the summed rate of the total counter. What matters is that both metrics measure the same request set and follow the same rules for retries and exclusions.

### Preserving segmentation dimensions when needed

If you want the ratio by service and region, group both numerator and denominator by the same labels:

```promql
sum by (service, region) (
  rate(http_server_requests_total{
    environment="production",
    outcome="good"
  }[5m])
)
/
sum by (service, region) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

To get the service-wide ratio, drop `region` from `by(...)`. Do not calculate per-region ratios and then use `avg by(service)` to combine them. When both perspectives are needed, create two queries: one aggregated by service and one segmented by region.

## 4. Aggregating precomputed ratios

Sometimes a system only provides per-region or per-instance ratios along with their corresponding volumes. In that case, you can aggregate using a weighted average:

```promql
sum by (service) (
  region:request_success_ratio
  * on (service, region)
  region:request_rate
)
/
sum by (service) (
  region:request_rate
)
```

In this example, `region:request_success_ratio` and `region:request_rate` must share the same `service` and `region` identifiers; `request_rate` is the total request rate of the exact set used to compute the ratio. Multiplication produces the estimated good request rate for each region, which is then summed and divided by the total request rate.

Prefer computing from raw counters whenever possible. Aggregating precomputed ratios can introduce errors if the ratios were rounded, denominators used different definitions, volume was measured over a different window, or labels fail to match. If data contains only percentages without volume, weights cannot be inferred.

## 5. Aggregating ratios over time

The weighting issue does not appear only across regions. It also occurs when aggregating across minutes, hours, or days that have different traffic volumes.

Example:

| Time interval | Successful requests | Total requests | Success ratio |
|---|---:|---:|---:|
| 00:00–01:00 | 9 | 10 | 90% |
| 01:00–02:00 | 9,900 | 10,000 | 99% |

The average of the two hourly ratios is 94.5%. The ratio across the entire two hours is 9,909/10,010, roughly 98.99%. Using `avg_over_time()` on a per-minute ratio series can weight every minute equally even though the number of requests per minute differs greatly.

For request-based SLIs, compute the ratio from total good requests and total eligible requests over the same window. With counters, apply `rate()` or `increase()` over the same range to both numerator and denominator before aggregating. If an SLO is time-based rather than request-based, the denominator and calculation must follow the committed time units; do not substitute request volume on your own.

## 6. SQL example: do not use AVG on grouped percentages

Suppose the `request_summary` table has one row per region for a time period, with `good_requests` and `total_requests`:

```sql
-- Wrong when regions have different volumes:
SELECT AVG(100.0 * good_requests / NULLIF(total_requests, 0)) AS success_pct
FROM request_summary;

-- Correct: total good requests divided by total eligible requests:
SELECT
    100.0 * SUM(good_requests)
    / NULLIF(SUM(total_requests), 0) AS success_pct
FROM request_summary;
```

If the table only has `success_pct` without `total_requests`, there is not enough data to compute an overall ratio. Add the event counts or weights used to produce the percentages. `NULLIF` prevents division by 0; NULL results should be handled as missing samples or no data, not automatically replaced with 100% success.

## 7. Connecting to SLIs, SLOs, and error budgets

For a request-based SLO, good ratio and bad ratio must be calculated from the same eligible request set. For example, if the SLO requires 99.9% successful requests, the allowed bad ratio is 0.1%. The burn rate for a window is:

\[
\text{Burn rate} = \frac{\text{Observed bad ratio}}{\text{Allowed bad ratio}}
\]

If the service-wide bad ratio is calculated using an unweighted average across regions, the burn rate will be wrong as well. Compute bad requests over total requests first, and then divide by the allowed bad ratio. For latency SLOs, apply the same principle to requests exceeding the time threshold.

Example burn rate query for a 99.9% SLO:

```promql
(
  sum by (service) (
    rate(http_server_requests_total{
      environment="production",
      outcome="bad"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_server_requests_total{
      environment="production"
    }[5m])
  )
) / 0.001
```

The `0.001` threshold is the allowed error ratio for a 99.9% SLO; take it from the service's actual SLO. If different endpoints have different SLOs, do not combine them into one ratio unless there is a clearly designed service-level SLI definition.

## 8. Do not let global ratios mask affected groups

A weighted ratio answers questions about all requests overall. It does not fully answer whether each region, endpoint, or customer group is healthy. A low-volume region with a 50% error ratio may contribute very little to the service-wide ratio, even though users in that region are severely impacted.

Therefore, an alerting strategy should maintain two perspectives:

- **Aggregated SLI:** computed as total good events divided by total eligible events, used to evaluate service-level SLOs when the SLO is defined across all traffic.
- **Segmented SLI:** computed separately by region, operation, version, or critical workload to detect localized impact.

If each region has its own commitment, evaluate SLOs and alerts for each region. Do not use a global result to conclude all regions meet their targets. Similarly, a critical endpoint may need a dedicated alert even when its volume is low and barely affects the overall ratio.

When segmenting, select labels with finite value sets and operational meaning. Avoid placing user IDs, session IDs, or request IDs in metric labels due to high cardinality. When you need to analyze a specific user or request, use logs/traces with appropriate access controls and data policies.

## 9. Data conditions that must remain consistent

Before aggregating, verify:

- **Matching numerator and denominator:** the numerator is a subset of the denominator per the SLI definition.
- **Same scope:** service, environment, route, region, and traffic types are filtered consistently.
- **Same window:** numerator and denominator use the same range and evaluation timestamp.
- **Same units:** do not divide request counts by transaction counts or attempt counts by final transactions.
- **No double-counting:** retries, duplicate events, and fan-out do not count a single user action multiple times outside the definition.
- **Counter resets:** compute `rate` on each series before summing to handle process restarts.
- **Data completeness:** scrape failures, disconnected exporters, or missing series must not be treated as a 0% error ratio.
- **Zero denominator:** having no requests does not mean 100% of requests succeeded; handle no-data or no-traffic separately.

Do not arbitrarily use `or vector(0)` to hide empty denominators. Replacing missing data with 0 can cause dashboards or alerts to report false health. Create separate checks for metric absence, scrape health, or abnormal traffic drops.

## 10. Validating queries before using them for alerts

Test with data that has known counts. Using the two-region example:

| Region | Good | Total | Good ratio |
|---|---:|---:|---:|
| A | 90 | 100 | 90% |
| B | 9,900 | 10,000 | 99% |
| Total | 9,990 | 10,100 | 98.91% |

The aggregated query must return approximately 0.9891. If it returns 0.945, it may be taking an unweighted average of the two ratios. If the result differs significantly, check filters, labels, counter resets, volumes, and the good/eligible definition.

Test cases should include:

1. Two groups with identical denominators: arithmetic mean and aggregated ratio must match.
2. Two groups with heavily skewed denominators: the query must return a volume-weighted result.
3. One group with zero volume: do not divide by 0 or treat that group as 100% good.
4. One region missing metrics: detect missing data instead of silently ignoring it.
5. Counter reset on one instance: total rate remains accurate after restart.
6. Strong hourly traffic swings: ratios over long windows must be based on event totals, not averages of per-minute ratios.
7. One small region failing heavily: segmented alerts still detect it even if the aggregated SLI barely moves.
8. Numerator and denominator with mismatched labels or windows: tests must catch the inconsistency.

## 11. Example alert rule with aggregated ratio and volume guard

The following rule illustrates alerting when the service-wide error request ratio exceeds 1% over 5 minutes and there are at least 100 requests in the same window:

```yaml
groups:
  - name: service-error-ratio-alerts
    rules:
      - alert: ServiceErrorRatioHigh
        expr: |
          (
            sum by (service) (
              rate(http_server_requests_total{
                environment="production",
                outcome="bad"
              }[5m])
            )
            /
            sum by (service) (
              rate(http_server_requests_total{
                environment="production"
              }[5m])
            )
          ) > 0.01
          and on (service)
          (
            sum by (service) (
              increase(http_server_requests_total{
                environment="production"
              }[5m])
            ) >= 100
          )
        for: 2m
        labels:
          severity: page
          team: service-owner
        annotations:
          summary: "Error request ratio exceeds 1% on {{ $labels.service }}"
          description: "Ratio is calculated from total error requests divided by total eligible requests over 5 minutes."
          runbook: "<service-error-runbook-reference>"
```

This is an example configuration, not a universal threshold. The volume guard must fit the service's traffic and must not mask critical failures in a small group. If you need to detect a specific region, create segmented rules by `service, region` alongside the aggregated rule. Verify both sides of `and on(service)` share the same labels so series match properly.

## 12. Checklist for designing aggregated ratios

For each ratio query used in dashboards or alerts, confirm:

- The ratio is built from clearly defined numerator and denominator.
- The overall ratio is computed as total numerator divided by total denominator.
- If using precomputed ratios, accurate denominators or weights accompany them.
- Numerator and denominator share the same scope, units, labels, and window.
- Counters are converted to rates before aggregating.
- `avg` or `avg_over_time` is not used on ratios with varying volumes unless equal weights are proven.
- Zero denominators, no-data, and missing series are handled explicitly.
- Aggregated SLIs do not replace alerts for regions or endpoints with separate commitments.
- Volume guards do not hide severe impact on low-request groups.
- Tested with data of known counts and verified alert routing/runbooks.

## Conclusion

When groups have different sample sizes, taking the arithmetic average of ratios assigns equal weight to groups with vastly different volumes and usually distorts the overall result. Aggregate by dividing the sum of numerators by the sum of denominators, or use a weighted average based on the exact denominator. In PromQL, compute `rate()` on each counter series before `sum()`; in SQL, use `SUM(numerator) / SUM(denominator)` instead of `AVG(ratio)`. At the same time, maintain segmented alerts for important regions or workloads so a service-wide ratio does not mask localized outages.
