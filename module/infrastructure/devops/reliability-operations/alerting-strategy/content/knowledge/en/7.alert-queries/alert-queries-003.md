# Aggregating by Service, Region, and Impact Scope

An alert query can compute the system-wide error ratio accurately and still hide an outage in a specific service, region, or business flow. For example, most users in region A may still operate normally while region B is nearly unable to serve traffic. When all requests are combined into a single ratio, high traffic in region A can make the overall metric look healthy and cause the incident in region B to go unnoticed.

In the DEVOPS_ALERTING_STRATEGY module, alert queries need to tell responders which service is degraded, where the issue is located, and how large the impact scope is. This lesson focuses on aggregating metrics by service, region, and actionable impact dimensions; keeping calculations mathematically sound when combining data; and avoiding signal loss or excessive cardinality.

## 1. Define the operational question before writing a query

Before selecting a PromQL function, determine what the on-call engineer needs to know. A good query usually answers a specific question:

- Which service has an error rate or latency exceeding its target?
- Which region is experiencing the issue, or is it across all regions?
- Which endpoint or business flow is affected?
- How many requests or transactions failed during the time period?
- Are a few instances failing, or is the entire service/region degraded?
- Is the impact concentrated on a specific workload group or tenant cohort?

These questions correspond to different aggregation dimensions. Do not include every available label in a single query. Each added dimension should help the responder determine scope, owner, or next action.

An analysis model typically has several tiers:

1. **Platform-wide:** indicates overall health and broad trends.
2. **Service:** identifies which service shows symptoms.
3. **Deployment region:** identifies the affected region or availability zone.
4. **Flow or endpoint:** locates the specific user behavior that is degraded.
5. **Internal components:** instances, pods, dependencies, or queues to narrow down the root cause.

Paging alerts should generally sit at a level with a clear owner and action. Finer-grained levels can appear on dashboards or in the investigation steps of a runbook.

## 2. Standardize labels before aggregating

Prometheus aggregates time series based on labels. If the same concept is recorded with different label names or values, queries can miss data or produce unnecessary extra groups.

A commonly useful label set for service alerting:

| Label | Meaning | Notes |
|---|---|---|
| service | Logical service name | Use a stable name across replicas |
| region | Deployment or request-serving region | Standardize region codes; do not mix region with zone |
| environment | Environment such as production or staging | Do not combine different environments when calculating SLOs |
| route | Route template or business flow name | Do not use URLs containing dynamic IDs |
| team | Owning team | Must be consistent for routing |
| severity | Alert severity | Usually an alert label, not an SLI dimension |
| cluster | Infrastructure cluster | Keep only if actions are taken per cluster |

A request metric might look like this:

~~~text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  environment="production",
  route="/orders/{id}/pay",
  outcome="bad"
}
~~~

These names and values are illustrative. What matters is that good and bad metrics share the same label schema, `region` is attached at the right boundary, and `route` is a stable template. If one metric lacks the `region` label while another includes it, matching between the two results may not work as expected.

Do not put user IDs, session IDs, request IDs, emails, arbitrary IPs, or dynamic URLs into metric labels. Those values create high cardinality, increase storage costs, and can introduce sensitive data into telemetry. When investigating a specific request, use a trace ID or correlation ID in access-controlled logs/traces.

## 3. Understand by, without, and the output label set

In PromQL, the aggregation operator determines which labels remain on the result.

- `SUM BY (service, region)` sums series sharing the same `service` and `region`, keeping exactly those two labels.
- `SUM WITHOUT (instance, pod)` sums series after dropping `instance` and `pod`, keeping all remaining labels.
- `AVG BY`, `MAX BY`, `MIN BY`, and `COUNT BY` perform the corresponding calculation on each group.

For alerts requiring a stable structure, `BY` is usually easier to review because it explicitly states the retained dimensions. `WITHOUT` is useful when you want to drop a few infrastructure labels while preserving others. However, if instrumentation adds a new label, a `WITHOUT` query can automatically produce additional groups and change the number of alerts.

For example, total request rate by service and region:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

The result is one series per service/region pair. `instance` and `pod` are aggregated away. If you also need endpoint visibility, use `SUM BY (service, region, route)`, but only when `route` is a dimension the team can act on.

With counters, always apply `RATE` or `INCREASE` before aggregating. Summing raw counters across instances and then calculating `rate` can allow one instance's reset to corrupt the result. The correct pattern is:

~~~promql
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Do not replace this with `rate(sum(http_requests_total)[5m])`, as that is not a safe way to aggregate counters in PromQL.

## 4. Calculating error ratio by service and region

To find which service and region have a high error rate, the numerator and denominator must be aggregated over the same label set. Example:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

The result gives the error ratio for each service/region pair. The denominator includes only requests belonging to the `good` or `bad` set defined for the SLI. You must agree on how to classify timeouts, dependency errors, business errors, canceled requests, and internal requests.

Do not take a simple average of regional ratios to produce a system-wide ratio. For example:

- Region A has 1 error out of 10 requests: 10%.
- Region B has 10 errors out of 1,000 requests: 1%.

The arithmetic mean of the two ratios is 5.5%, whereas the true combined ratio is 11 errors out of 1,010 requests, approximately 1.09%. The overall ratio must be calculated from total errors divided by total requests—that is, a traffic-weighted ratio.

Service-wide error ratio query:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

The per-region query detects localized failures; the service-wide query reflects overall user experience. Both views complement each other. If the SLO is committed only at the service level, not every region with an elevated error ratio necessarily needs to page. If each region has its own commitment or user base, regional alerts may be independent conditions.

`clamp_min` only avoids division by zero. If the time series still exist but there are no requests in the window, the denominator is replaced by the minimum value and the ratio may show as 0; that is not proof of a healthy service, but rather that the SLI has insufficient samples to evaluate. For production alerts, add an appropriate minimum traffic condition or use synthetic checks for low-traffic services. It also does not solve missing data. Have separate alerts for scrape failures, lost telemetry, and abnormal traffic drops on flows expected to be continuously active.

## 5. Keep absolute error counts alongside ratios

An error ratio shows relative severity; an absolute error count shows the scale of impact. A 5% ratio over 20 requests might be a single small error in count, whereas 0.2% over millions of requests can affect a huge number of users.

Counting errors by service and region over 15 minutes:

~~~promql
sum by (service, region) (
  increase(http_requests_total{
    environment="production",
    outcome="bad"
  }[15m])
)
~~~

Ratio and volume can be combined in dashboards or rules. If paging only on ratio, consider low-traffic services and high-criticality operations. If paging only on absolute error counts, high-traffic services can generate noisy alerts even when the ratio is very low. The SLI and impact policy determine how to combine them.

To see the regions with the highest error counts:

~~~promql
topk(
  5,
  sum by (service, region) (
    increase(http_requests_total{
      environment="production",
      outcome="bad"
    }[15m])
  )
)
~~~

`TOPK` is useful for investigation dashboards and spotting where errors are concentrated. However, do not rely solely on `TOPK` as the alert source for all regions: a region can drop out of the top 5 when other regions worsen, even though it is still violating its SLO. Alerts should evaluate each group independently; `TOPK` is a ranking method to prioritize investigation.

## 6. Aggregating latency by service, region, and route

With histograms, the `LE` label must be preserved in the aggregation so `HISTOGRAM_QUANTILE` can compute quantiles. Example p95 latency by service and region:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

The result is p95 for each service/region. If you need breakdown by route, add `route` to the label list:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, route, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Do not drop `LE` before calling `HISTOGRAM_QUANTILE`. If you aggregate only by `service` and `region`, bucket boundaries are lost and quantile calculation is no longer valid. Also confirm the metric is a histogram with buckets suitable for the SLO threshold and verify whether the unit is seconds or milliseconds.

A quantile aggregated by service/region describes the combined request distribution in that group. It is not the average of per-instance or per-route p95 values. If you want an endpoint-level SLI, calculate the quantile separately per route and evaluate it against that endpoint's target. If a route has very low traffic, p95 can be unstable; check sample counts or use a different SLI.

## 7. Distinguish service, region, zone, and instance scopes

Infrastructure dimensions help narrow down issues, but not every dimension corresponds directly to user impact.

- **Service:** logical unit with an owner and an SLO.
- **Region:** traffic-serving or deployment region, often where traffic can be shifted or failover triggered.
- **Availability zone:** smaller fault domain within a region; useful when investigating infrastructure issues.
- **Cluster:** orchestration or infrastructure cluster that may have its own limits and owner.
- **Instance / pod:** execution unit; useful for diagnostics, generally should not be the primary paging level if other replicas still serve well.

For example, error rate by instance:

~~~promql
sum by (service, region, instance) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
~~~

This query helps find the failing instance. To assess regional scope, drop `instance` from the grouping:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
~~~

If only one pod has errors while the service and region still meet their SLO, automated remediation or an infrastructure ticket may be appropriate. If an entire region is degraded, consider paging the regional or service owner. The response level depends on remaining serving capacity, impact, and available actions.

## 8. Measure impact scope by endpoint or business flow

A service may serve multiple functions with different levels of criticality. Aggregating solely by service can allow successful read requests to mask failures in the payment flow.

Error ratio by service, region, and route:

~~~promql
sum by (service, region, route) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region, route) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

Use route templates such as `/orders/{id}/pay` or stable business names such as `checkout_submit`. Avoid actual paths containing order IDs, user IDs, or arbitrary parameters. If `route` has too many values, the query can generate thousands of series and thousands of alert instances.

Select an operationally meaningful set of routes: checkout, login, search, order creation, or report download. Secondary routes can be grouped into an "other" category. When dependency visibility is needed, use a `dependency` label or dedicated dependency-call outcome metrics; do not infer root cause solely from which route failed.

## 9. Identifying affected regions and groups while overall health looks fine

In a multi-region system, a global error ratio can hide regional failures. Build dashboards and rules by service/region to see the distribution clearly.

Regional error ratio:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{
      outcome=~"good|bad",
      environment="production"
    }[5m])
  ),
  0.000001
)
~~~

Service-wide error ratio:

~~~promql
sum by (service) (
  rate(http_requests_total{
    outcome="bad",
    environment="production"
  }[5m])
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total{
      outcome=~"good|bad",
      environment="production"
    }[5m])
  ),
  0.000001
)
~~~

Compare the two results to see whether a regional issue is degrading the service-wide SLO. If traffic automatically shifts to another region, also check failover ratio, saturation in the destination region, and post-failover latency. The source region may lose traffic so its error ratio drops or stops reporting samples; that does not mean the region has recovered.

When you need to know which region has traffic but fails to return successful requests, monitor request rate, multi-location health checks, and routing status. Avoid relying solely on the service's own request metrics to detect a completely unreachable region, because telemetry from that region may disappear as well.

## 10. Recording rules for repeated queries

Aggregations by service/region are frequently used across dashboards, alerts, and reports. You can create recording rules to standardize expressions and avoid repeating long queries.

Example:

~~~yaml
groups:
  - name: service-region-recording
    interval: 30s
    rules:
      - record: service_region:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{
              environment="production",
              outcome=~"good|bad"
            }[5m])
          )

      - record: service_region:http_errors:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{
              environment="production",
              outcome="bad"
            }[5m])
          )

      - record: service_region:http_error_ratio:rate5m
        expr: |
          service_region:http_errors:rate5m
          /
          clamp_min(service_region:http_requests:rate5m, 0.000001)
~~~

Recording rule names should follow team conventions and clearly describe the calculation, unit, and window. Ensure rules are evaluated in the same group or with appropriate ordering and intervals. When changing label schemas, inspect dependent recording rules and alerts.

Recording rules enable reuse, but they also introduce a new dependency layer. Verify that input data does not lack labels, metric meanings have not changed, and rule evaluation is not overly delayed. Do not use recording rules to hide flaws in SLI definitions.

## 11. Example alert by service and region

A rule alerting when the error ratio exceeds 2% for at least 5 minutes for each service/region can be written as:

~~~yaml
groups:
  - name: service-region-alerts
    rules:
      - alert: ServiceRegionHighErrorRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{
                environment="production",
                outcome="bad"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, region) (
                rate(http_requests_total{
                  environment="production",
                  outcome=~"good|bad"
                }[5m])
              ),
              0.000001
            )
          ) > 0.02
          and on (service, region)
          (
            sum by (service, region) (
              rate(http_requests_total{
                environment="production",
                outcome=~"good|bad"
              }[5m])
            ) > 5
          )
        for: 5m
        labels:
          severity: warning
          team: platform-oncall
        annotations:
          summary: "High error ratio on {{ $labels.service }} / {{ $labels.region }}"
          description: "Error ratio exceeded 2% for at least 5 minutes."
~~~

The expression output retains `service` and `region` labels, so Prometheus creates one alert instance for each matching pair. The `team` and `severity` labels are added for routing; ensure service owners can be mapped accurately. If all services are routed to a single platform team, treat that as an intentional policy with an escalation path to the owning team.

The 2% threshold and condition above 5 requests/second are illustrative. With a 99.9% availability SLO, 2% errors in a short window corresponds to a 20x burn rate, but you still need to consider traffic, long windows, and impact before selecting a `page` severity. The traffic condition uses the same `service, region` label pair to retain only groups with sufficient samples; actual values must be based on normal load and flow criticality. A regional alert may also serve as an investigation alert if the SLO is committed only at the service level.

## 12. Keep impact scope clear without creating excessive cardinality

Every label retained after aggregation can produce another output series and another alert instance. Grouping simultaneously by `service`, `region`, `route`, `tenant`, `instance`, and `pod` can cause the number of groups to grow rapidly.

Distinguish between:

- **Required dimensions:** `service`, `region`, or `environment` to identify owner and scope.
- **Useful dimensions during investigation:** `route`, `dependency`, `cluster`, or `zone`.
- **High-cardinality dimensions:** user ID, request ID, session ID, dynamic URLs, and unbounded tenant IDs.

An effective strategy is to page at the service/region level and provide dashboard links pre-filtered by route, instance, or dependency. For multi-tenant systems, group by cohort, plan, or tier instead of per tenant. If you need to detect a tenant impacting shared resources, use a separate analysis pipeline to identify top offenders and produce a cardinality-controlled signal.

Do not strip `region` from every aggregation just to reduce alert counts. If `region` is an actionable scope, keep it in the alert labels. Conversely, if individual instances lack separate owners or actions, aggregate instances to avoid paging per replica.

## 13. Check for missing data and inconsistent labels

A query can return fewer groups than expected because metrics are not emitted, labels are missing, or a region stops sending telemetry. Having no series does not mean the value is 0.

Checks should include:

- Comparing the count of service/region pairs with request metrics against the expected deployment inventory.
- Monitoring scrape health via the `up` metric.
- Checking whether `service` and `region` labels are attached consistently across all instances.
- Detecting regions that no longer have series while traffic or inventory indicates the region should be active.
- Separating missing telemetry alerts from SLI degradation alerts.

Example checking failed scrape targets by service and region:

~~~promql
count by (service, region) (
  up{environment="production"} == 0
)
~~~

This expression assumes targets have `service`, `region`, and `environment` labels. `COUNT BY` counts targets where `up` equals 0; using `SUM BY` here would sum zero-valued samples and fail to count failing targets. If all targets in a region disappear from service discovery, this query will also have no series for that region. To detect a completely missing region, compare against inventory or an expected metric emitted from an independent source.

If the `region` label is missing, Prometheus may collapse those series into a group without a `region` value. Fix the instrumentation or relabeling at the source; do not assign a synthetic dummy region just to make queries look complete.

## 14. Process for designing aggregation queries

When creating a new query, follow this sequence:

1. Define the operational question and required action.
2. Select the metric representing the SLI or diagnostic signal.
3. Verify counter, gauge, or histogram type and measurement units.
4. Choose valuable impact-scope labels: `service`, `region`, `route`, or `cohort`.
5. Apply `rate`/`increase` to counters before aggregating.
6. Use the same label set for numerator and denominator when computing ratios.
7. Preserve `le` when aggregating histograms before calculating quantiles.
8. Compare ratios alongside absolute counts and traffic volume.
9. Check cardinality, missing series, label mismatches, and zero-traffic cases.
10. Test with data across services, regions, and affected scopes before routing alerts.

A query needs an owner, metric definition, evaluation window, and clear meaning for every label. If an on-call responder cannot explain which group of requests a result row represents or what action to take, simplify the aggregation.

## 15. Testing queries and alerts before going on-call

Tests should cover the following cases:

- One healthy service, one failing service: only the failing group crosses the threshold.
- One failing region, other regions healthy: the alert preserves the right `region` label.
- One critical endpoint failing while others are healthy: the per-route query detects it.
- Uneven traffic across regions: the service-wide ratio is calculated as total errors divided by total requests.
- Counter reset on one instance: the post-aggregation rate remains accurate.
- Multi-instance histogram: `le` is preserved and p95 has the right value.
- A scrape target fails or disappears: missing telemetry is detected independently.
- A group with very few requests: quantiles or ratios with insufficient samples are not treated as definitive conclusions.
- A new label appears: `BY` queries do not create unexpected groups; `WITHOUT` queries are reviewed.

You can use the Prometheus expression browser to check individual parts, then use `promtool check rules` and `promtool test rules` to verify configurations and results with simulated data. When changing aggregation, also inspect alert labels because they govern grouping, inhibition, and routing in Alertmanager.

## 16. Turning query results into actionable notifications

Notifications should preserve the labels needed for recipients to understand the scope immediately upon reading. Example:

~~~yaml
annotations:
  summary: "High errors on {{ $labels.service }} in {{ $labels.region }}"
  description: "Error ratio exceeded threshold in the evaluation window. Check the service and region dashboard to identify affected routes."
  runbook_url: "https://runbooks.example/service-region/high-error-ratio"
~~~

If the query retains `route`, you can include `route` in the notification when cardinality is low and route names are meaningful. Avoid cramming every label into the message body. Dashboard links should open with the corresponding `service`, `region`, and time range pre-filtered; runbooks should explain how to confirm scope, compare other regions, and check routing/failover.

Alerts sharing the same `service` and `region` can be grouped in Alertmanager. Therefore, labels should be stable and meaningful. If alert instances carry unnecessary labels such as `pod` or `instance`, each replica can produce a separate notification. If `region` is dropped, incidents in different regions may be merged into one group and responders may miss the geographic scope.

Queries aggregated by service, region, and impact scope connect metric data to operational decisions. When labels are standardized, calculations are aggregated properly, and breakdown dimensions are chosen for actionability, alerts clearly point to which service has an issue, where it is occurring, and what level of impact needs handling.
