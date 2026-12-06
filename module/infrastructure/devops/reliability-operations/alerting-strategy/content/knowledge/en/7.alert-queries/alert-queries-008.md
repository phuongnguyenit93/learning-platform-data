# Preserving Essential Data Dimensions to Detect Localized Failures

A service can be healthy across most deployment regions while failing severely in a single region, a specific group of endpoints, or a particular workload group. If a query aggregates all data too early, localized signals disappear inside global figures. Conversely, keeping every label from every instance can create thousands of groups and fragmented alerts that on-call teams struggle to handle.

In the DEVOPS_ALERTING_STRATEGY module, alert queries must preserve data dimensions that identify the service, location, and actionable impact scope. This lesson focuses on choosing the right granularity, preserving labels across aggregation steps, avoiding SLI distortion, and designing recording rules to detect localized failures while keeping cardinality under control.

## 1. Localized failures can be masked by aggregate metrics

Suppose a service runs in three regions. Two regions have very low error rates, while the third region is almost unable to serve requests. If you calculate only a service-wide error ratio, high traffic from the two healthy regions can keep the overall ratio below threshold. The on-call engineer sees a green dashboard while a segment of users cannot use the service.

Another scenario occurs at the endpoint level. An API serves product browsing, search, and checkout flows. If you calculate only the service-wide error ratio, high volumes of successful product-read requests can mask failures in the checkout flow. When on-call receives a page, they know the service has a problem but not which functionality is affected.

Therefore, an alert query needs to answer three questions:

1. **Which service?** Identify the unit with an SLO and an owning team.
2. **Where or in which flow?** Identify the affected region, zone, cluster, or functional group.
3. **What scope requires action?** Distinguish a single failing replica from an entire degraded region, or one workload group from the whole platform.

Preserving dimensions does not mean keeping every label. Keep only dimensions that help classify impact, assign work, or choose mitigations.

## 2. Choose granularity based on operational questions

Each label preserved after aggregation creates a new analysis dimension. Select them in order from user-facing scope down to infrastructure detail:

| Dimension | Operational question | When to keep |
|---|---|---|
| service | Which service is violating its SLI/SLO? | Most service-level alert queries |
| region | Which region is affected by the incident? | When regions have separate routing, capacity, or owners |
| availability_zone | Which zone are errors concentrated in? | When the team can shift load or remediate per zone |
| route_group | Which service function is impacted? | When flows have different SLOs or criticality levels |
| environment | Does the data belong to production or another environment? | When measurement scopes must be separated and SLOs must not mix |
| cluster | Which cluster is degraded? | When the cluster is an actionable operational unit |
| tenant_cohort | Which workload group or service tier is affected? | When there are dedicated policies and a bounded number of groups |

For example, an API availability alert typically needs `service` and `region`. A latency investigation query might add `route_group`. If you page per pod when individual pods have no separate owner or action, notifications multiply without helping resolve issues faster.

Write down the question before writing PromQL. If you cannot explain why an on-call responder needs a label in the output, that label probably belongs only on detailed dashboards or in logs/traces.

## 3. Treat labels as a telemetry contract

Data dimensions are useful only when attached consistently at the source. Applications, exporters, collectors, recording rules, and alert rules must interpret the same concept in the same way.

An example schema for a request metric:

~~~text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  environment="production",
  route_group="payment",
  outcome="bad"
}
~~~

Where:

- `service` is the logical service name, independent of pod or instance names.
- `region` is the request-serving region or deployment region per the chosen convention.
- `environment` specifies the measurement environment.
- `route_group` is a functional group with a bounded set of values.
- `outcome` classifies results per the SLI definition.

These values are illustrative. Before using them, standardize label names and meanings across all instances. If one replica emits `region="sg"` while another emits `region="ap-southeast-1"` for the same region, queries will create two separate groups. If the error metric carries `route_group` while the total request metric does not, division by `route_group` will not match as intended.

Do not put user IDs, session IDs, request IDs, emails, dynamic URLs, or free-form user values into metric labels. They rapidly inflate cardinality and can introduce sensitive data into telemetry. When investigating a specific request, use a trace ID or correlation ID in access-controlled logs/traces.

## 4. Preserve service and region when calculating error ratios

To calculate the error ratio by `service` and `region`, aggregate the numerator and denominator over the same label set before dividing:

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

The result yields one series per `service`/`region` pair. `instance`, `pod`, and `container` labels are aggregated away; `service` and `region` remain to distinguish error scope.

Do not average error ratios computed separately on individual pods or regions to form an overall ratio. A proper request-based ratio must be calculated from total bad events divided by total good and bad events. For instance, one pod with 1 error out of 10 requests and another pod with 10 errors out of 1,000 requests should not receive equal weight.

To compute a service-wide SLI, drop `region` from both the numerator and denominator:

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

These two queries answer different questions: the service-level query evaluates overall health, while the `service`/`region` query detects localized failures. If the SLO is committed only at the service level, a regional alert may still serve as a diagnostic signal or warning. If each region has its own SLO or traffic cannot be shifted away, it may require higher severity.

`clamp_min` prevents division by a zero denominator, but it does not turn missing data into a healthy state. When there are no requests, use a minimum traffic condition, synthetic checks, or a separate alert for missing telemetry depending on the service type.

## 5. Preserve route_group to detect failures in critical functions

A service may serve multiple user journeys with different quality targets. Aggregating by `service`/`region` can hide failures in a low-traffic yet critical flow.

Example error ratio by `service`, `region`, and `route_group`:

~~~promql
sum by (service, region, route_group) (
  rate(http_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region, route_group) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

You can use `route_group` values such as `payment`, `login`, `search`, or `order_create`. These should be stable functional groups, not full paths containing order IDs or user IDs.

Not every route needs an independent alert. One way to organize this is:

- Keep `service`/`region` for service-level symptom alerts.
- Keep `route_group` in dashboards or warnings to detect specific degraded functions.
- Page by `route_group` only when it has a separate SLO, owner, and action.
- Include pre-filtered dashboard links in runbooks so on-call responders can narrow down issues quickly.

If a `route_group` has low request volume, the error ratio can fluctuate sharply. You can combine a minimum sample condition, a longer window, or synthetic transactions for critical flows. Never let a minimum traffic condition suppress an alert for a critical business event that matters even on a single occurrence.

## 6. Apply a minimum traffic condition while preserving dimensions

When adding a traffic condition, the label set in vector matching must match the granularity of the error ratio. The following example keeps only `service`/`region`/`route_group` groups with a request rate above 5 requests/second:

~~~promql
(
  sum by (service, region, route_group) (
    rate(http_requests_total{
      environment="production",
      outcome="bad"
    }[5m])
  )
  /
  clamp_min(
    sum by (service, region, route_group) (
      rate(http_requests_total{
        environment="production",
        outcome=~"good|bad"
      }[5m])
    ),
    0.000001
  )
) > 0.02
and on (service, region, route_group)
(
  sum by (service, region, route_group) (
    rate(http_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ) > 5
)
~~~

The `and on (service, region, route_group)` operator keeps results for the exact groups with sufficient traffic. If the traffic condition aggregates only by `service`/`region` while the error expression retains `route_group`, you must explicitly specify the vector matching behavior and determine whether a regional traffic threshold makes sense for each route.

The 5 requests/second and 2% error ratio thresholds are illustrative. Actual values must reflect load distribution, SLOs, and failure consequences. For low-traffic services, use a dedicated rule or synthetic checks rather than raising sample thresholds so high that alerts never fire.

## 7. Preserve the le label when aggregating histograms

When calculating percentiles from Prometheus histograms, the `le` label holds bucket boundaries and must be preserved until `histogram_quantile` is called.

p95 by `service` and `region`:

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

p95 by `service`, `region`, and `route_group`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, route_group, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

If `le` is dropped before calculating quantiles, bucket boundaries are lost and the result becomes invalid. Also do not average per-pod p95 values to produce a regional p95; sum the buckets across pods within the group first, and then compute the percentile.

If a `route_group` has low traffic, percentiles can be unstable. Check request counts and choose an appropriate window. A histogram whose buckets do not cover the SLO threshold can also yield poor quantile estimates; instrumentation must be designed alongside measurement targets.

## 8. Distinguish dimension preservation from metric aggregation

Not every metric uses `sum`. The aggregation operator must match the semantics of the data:

| Metric type | Common aggregation | What to preserve |
|---|---|---|
| Request/error counter | `rate` or `increase` first, then `sum` | `service`, `region`, `route_group` if needed |
| Histogram | `sum` buckets across retained dimensions | Must preserve `le` until quantile calculation |
| CPU utilization | `avg` for mean load, `max` to find hot instances | Can keep `instance` for diagnostics |
| Disk free | `min` to find lowest-space node; `sum` for pool total | `service`, `cluster`, or `volume group` |
| Queue age | `max` to find the oldest pending work | `queue`, `service`, `workload`, or `partition` |
| Health status | `min`/`max` depending on 0/1 semantics | `service` and deployment scope |

For example, if queue age is a gauge representing the oldest message age per partition, use `max` by `service`/`region` to find the partition with the oldest backlog:

~~~promql
max by (service, region) (
  queue_oldest_message_age_seconds
)
~~~

If the metric is per-instance CPU utilization, `avg` by `service`/`region` can hide a hot instance. Add `max` to detect hotspots:

~~~promql
max by (service, region) (
  instance_cpu_utilization_ratio
)
~~~

An average query and a maximum query answer two different questions. Do not rely on a single aggregation operator for every dashboard or alert.

## 9. Avoid losing dimensions in recording rules

Recording rules enable query reuse, but if a rule aggregates too early, downstream alerts cannot recover labels that were stripped away.

Example recording rule preserving `service` and `region`:

~~~yaml
groups:
  - name: service-region-sli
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

This rule keeps one series per `service`/`region`. If you later need alerts by `route_group`, you must create a recording rule with `route_group` from the raw data or calculate it directly in the alert rule. You cannot add `route_group` back after aggregating it away.

A good practice is to define the needed analysis tiers up front: `service`, `service`/`region`, and `service`/`region`/`route_group`. Create only recording rules that are actually used; do not generate every label combination, as series counts and rule evaluation costs will grow.

Recording rule names should reflect the metric, calculation, and window. When changing label schemas, inspect dependent alerts and dashboards to avoid rules continuing to run while silently dropping groups.

## 10. Understand the risks of sum by and sum without

`sum by (service, region)` keeps only the two listed labels. This is an easy-to-review choice when you need a fixed set of output dimensions.

`sum without (instance, pod)` drops the two listed labels and keeps all remaining labels. This is convenient when you want to retain new dimensions automatically, but it carries a risk: when instrumentation adds `route`, `container`, or `tenant_cohort` labels, output can unexpectedly split into far more groups.

For production alerts, prefer `by` when you know the exact dimensions to keep. Use `without` when you have checked the schema and deliberately want to retain remaining dimensions. After any instrumentation change, inspect series counts and alert instance counts to catch unintended cardinality growth.

Do not use `without` to retain high-cardinality labels. The fact that a query currently runs fast does not guarantee it stays safe when a new label is added at the source.

## 11. Detect missing labels and disappearing series

A region missing from query results can have several causes:

- The region has no traffic per schedule.
- Targets exist but scrapes are failing.
- All targets disappeared from service discovery.
- Metrics are not instrumented or the `region` label is not attached.
- Metrics are emitted but delayed or dropped in the pipeline.

No series does not mean the value is 0. For instance, `up == 0` detects targets that exist but fail scrapes; it does not detect a target that has vanished completely from discovery. To detect that case, compare against inventory or an expected metric from an independent source.

A check for failed scrapes by `service`/`region`:

~~~promql
count by (service, region) (
  up{environment="production"} == 0
)
~~~

Here `count` counts targets with `up` equal to 0. Using `sum` on zero-valued samples would not count failed targets. If a region disappears completely, this `count` query will also return no group for it; an independent signal is needed to detect missing series.

Also check for missing or non-standard label values. If some metrics lack `region`, Prometheus may group them into an output lacking that label. Fix it at the source or relabeling layer; do not assign a synthetic fake region just to make dashboards look complete.

## 12. Keep impact dimensions in alert labels and routing

Labels preserved in the expression output become part of the alert instance. If the expression has already aggregated away `region`, downstream label configuration cannot infer which region is actually affected.

Example alert by `service` and `region`:

~~~yaml
groups:
  - name: service-region-alerts
    rules:
      - alert: ServiceRegionErrorRatioHigh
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
        for: 5m
        labels:
          severity: warning
          impact_scope: region
          team: service-owner
        annotations:
          summary: "High errors on {{ $labels.service }} / {{ $labels.region }}"
          description: "Check SLI and traffic for the affected region."
~~~

The `team` label in the example is an illustrative value; real environments must map specific owners. Alertmanager can use `service`, `region`, `severity`, and `team` for routing or grouping. If separate notifications per region are required, include `region` in `group_by`. If multiple regions are grouped into a single notification, templates must explicitly list all regions so on-call responders do not lose impact information.

Notification grouping does not replace aggregation. PromQL decides which alert instances exist and which labels remain; Alertmanager only groups alert instances that have already been generated.

## 13. Control cardinality when preserving dimensions

Keeping too few dimensions hides localized failures; keeping too many dimensions overloads telemetry and alerting systems. Combining `service`, `region`, `route_group`, `environment`, and `cluster` can create many series, especially when route or cluster counts are large.

Control principles:

- Keep only dimensions that help determine scope, owner, or action.
- Use bounded `route_group` values instead of full URLs.
- Use `tenant_cohort` instead of tenant IDs whenever possible.
- Keep `instance`/`pod` on diagnostic dashboards, not as the default paging level.
- Use logs/traces to investigate specific requests.
- Monitor series counts and alert instance counts when adding labels.
- Review recording rules using `without` after schema changes.

If a dimension does not change remediation decisions, remove it from alert rules and surface it on dashboards. If a dimension detects impact on a user group with its own SLO, keep it at a controlled aggregation tier.

## 14. Process for choosing and preserving dimensions in alert queries

When building a query, proceed in order:

1. Identify the SLI or symptom to detect.
2. Determine the level at which failures can occur: `service`, `region`, `zone`, `route_group`, or `cohort`.
3. Select stable labels present on both numerator and denominator.
4. Apply `rate`/`increase` to counters before aggregating.
5. Aggregate numerator and denominator over the same label set before dividing.
6. For histograms, keep `le` until calculating quantiles.
7. Choose the aggregation matching metric semantics: `sum`, `max`, `min`, or `avg`.
8. Check sample counts, low traffic, missing labels, and missing series.
9. Preserve needed labels on the alert instance for routing and grouping.
10. Test the scenario where one group fails while the rest stay healthy.

Document the definition of each label, measurement unit, evaluation window, owner, and rationale for keeping each dimension. When a service expands to new regions, endpoints, or workloads, revisit queries to verify new dimensions are handled properly.

## 15. Testing localized failures before enabling paging

A minimum test suite should include:

- One region failing, other regions healthy: the `service`/`region` query detects the failing region.
- One `route_group` failing, other flows healthy: the functional query preserves the affected group.
- One pod failing while remaining replicas are healthy: service-level alerts do not page individually per pod unless required.
- Varying traffic across regions: the service-wide error ratio is weighted by total requests.
- Counter reset: post-aggregation rate remains accurate.
- Multi-instance histogram: `le` stays intact and quantiles are computed after summing buckets.
- One region stops sending metrics: missing-series checks detect it against inventory.
- A new label appears: queries do not produce unexpected cardinality.
- Alertmanager grouping: notifications still clearly display the `service` and `region` needing attention.

You can use the Prometheus expression browser to verify individual queries, `promtool check rules` to validate rules, and `promtool test rules` with sample data to verify firing/resolved states. Inspect both values and output label sets. Even a right number missing `region` or `route_group` can route alerts to the wrong team or obscure scope.

Preserving the right data dimensions enables alert queries to catch localized failures that global metrics cannot show. When dimensions are chosen around operational questions, labels are standardized, and aggregations respect SLI semantics, on-call responders know exactly which service, region, and function has an issue. Controlling cardinality and testing output label sets sustains localized detection as systems scale.
