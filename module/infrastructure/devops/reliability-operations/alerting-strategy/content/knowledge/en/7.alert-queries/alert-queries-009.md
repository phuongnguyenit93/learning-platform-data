# Handling Label Joins and Avoiding Time Series Multiplication

In Prometheus, a metric is typically exposed as multiple time series across `service`, `region`, `instance`, `pod`, and other labels. When you need to enrich alerts with metadata such as owning team or service tier, or compare two metrics with different label sets, queries must join matching series accurately. Incorrect joins can cause query errors due to multiple matching series, produce duplicated results, or assign metadata from one region to another.

In `DEVOPS_ALERTING_STRATEGY`, label joins must help alert queries preserve the right service and impact scope. This lesson explains vector matching in PromQL, how to use `on`, `ignoring`, `group_left`, and `group_right`, how to verify uniqueness on the metadata side, and ways to bound cardinality so alerts remain clear and operationally stable.

## 1. Why join time series?

Each Prometheus time series is identified by its metric name and complete label set. Two metrics can describe the same service while carrying different labels.

Example:

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  pod="checkout-7f8d",
  outcome="bad"
}

service_metadata_info{
  service="checkout",
  region="ap-southeast-1",
  team="payments",
  tier="critical"
} 1
```

The request metric varies by `pod` and `outcome`; the metadata metric describes the owning team and tier of the service within a region. When computing request rates per pod and enriching them with `team` and `tier`, the query must join on the shared keys `service` and `region`.

Common scenarios requiring vector matching:

- Enriching operational metrics with owner or tier metadata.
- Comparing error counts against total requests to calculate error ratios.
- Comparing current metrics against quotas or capacity by service/region.
- Filtering series based on the state of another metric.
- Correlating application status with health checks or dependency states.

If the source metric already includes the required labels, prefer using those labels directly. Join another metric only when the data genuinely resides in two separate sources.

## 2. Default vector matching

Arithmetic and comparison operators in PromQL match series on the left-hand side with series on the right-hand side based on their label sets. By default, matching is one-to-one: each series may match at most one corresponding series on the other side.

Example:

```promql
service:http_errors:rate5m
/
service:http_requests:rate5m
```

If both recording rules share the exact same `service` and `region` label sets, Prometheus matches corresponding series by those labels. If one side still carries `pod`, `instance`, or `route` while the other does not, default matching may fail to produce the expected results.

To avoid relying on all labels implicitly, specify join keys explicitly with `on(...)` or specify labels to exclude with `ignoring(...)`.

### `on(...)`: specifying join keys

`on(service, region)` requires both sides to match when `service` and `region` values are equal:

```promql
http_requests_total
* on (service, region)
service_metadata_info
```

Other labels do not participate in determining matching pairs. Therefore, `pod`, `instance`, `team`, or `tier` can differ between the two sides without altering the matching key.

### `ignoring(...)`: excluding specific labels

`ignoring(pod, instance)` matches on all remaining labels, excluding `pod` and `instance`:

```promql
service:http_errors:rate5m
/
service:http_requests:rate5m
  ignoring (pod, instance)
```

This is useful when both sides share the same primary schema and differ only in a few technical labels. However, if a new label is added to a metric later, that label will participate in matching and can alter results. For alert queries requiring an explicit contract, `on(...)` is usually easier to review because the join keys are declared directly.

Do not use `on(service)` when the same service spans multiple regions and the metric on the other side also has multiple series per region. An overly broad key can cause multiple series to match for the same service and trigger cardinality errors. Choose enough dimensions to uniquely identify an object—typically `service` together with `region` or `cluster`.

## 3. Recognizing one-to-one, many-to-one, and one-to-many

Vector matching depends on how many series share the same join key on each side:

| Match type | Left side | Right side | How to express |
|---|---|---|---|
| One-to-one | One series per key | One series per key | Default or `on(...)` / `ignoring(...)` |
| Many-to-one | Multiple series per key | One series per key | `group_left` |
| One-to-many | One series per key | Multiple series per key | `group_right` |
| Many-to-many | Multiple series on both sides | Multiple series on both sides | Allowed only with set operators such as `and`, `or`, `unless` |

For arithmetic and comparison operators, PromQL requires either one-to-one matching or a designated unique side via a group modifier. If both sides have multiple series for the same key, matching normally fails with a many-to-many matching error. Do not blindly try to fix the error by adding `group_left`; first determine which side genuinely represents the many-side and which side must be unique.

Set operators `and`, `or`, and `unless` have many-to-many matching semantics for existence checks or combining series sets. They do not perform cross-multiplication on numeric values and do not use `group_left`/`group_right`.

## 4. Using `group_left` to enrich with metadata

Suppose the request metric has multiple series by `route_group`, while `service_metadata_info` has one series per `service` and `region` pair. To keep each route while adding `team` and `tier`, this is a many-to-one relationship: multiple routes on the left match a single metadata series on the right.

```promql
sum by (service, region, route_group) (
  rate(http_requests_total{environment="production"}[5m])
)
* on (service, region) group_left (team, tier)
max by (service, region, team, tier) (
  service_metadata_info
)
```

In this example:

1. The left side produces one series for each `service`, `region`, and `route_group`.
2. The right side normalizes metadata and strips technical labels such as `instance` or `exporter`.
3. `on(service, region)` defines the join key.
4. `group_left(team, tier)` allows multiple left-hand series to match a single right-hand series and copies `team` and `tier` from the right side into the output.
5. `service_metadata_info` has a sample value of 1, so multiplication preserves the request rate value while adding metadata labels.

`group_left` does not allow multiple series on both sides. The right side must still have at most one series per `service`/`region` key pair. `max by` only collapses duplicates with identical retained labels; it does not resolve conflicting metadata such as two different `team` values for the same `service` and `region`.

The `(team, tier)` list specifies extra labels copied from the right side. Do not add high-cardinality labels such as `pod`, `request_id`, or `user_id` into metadata solely for enrichment.

## 5. Using `group_right` when the right side has multiple series

`group_right` is used for one-to-many relationships: the left side has a single unique series per key, while the right side has multiple series. For example, comparing a service-level quota against per-route usage:

```promql
service_quota_limit
  * on (service, region) group_right (route_group)
service_route_capacity_usage
```

This example assumes `service_quota_limit` has one series per `service`/`region`, while `service_route_capacity_usage` has multiple series by `route_group`. `group_right(route_group)` keeps the series on the right side and copies the `route_group` label from the left side if present; in practice, any copied label must exist on the one-side (here, the left side), so that syntax applies only if the quota metric carries corresponding `route_group` metadata. If the quota truly has only `service` and `region` without `route_group`, omit the extra label list:

```promql
service_quota_limit
  * on (service, region) group_right
service_route_capacity_usage
```

In many cases, `group_right` is less common than `group_left` because metadata is usually joined onto a detailed metric on the left side. Regardless of direction, identify the one-side clearly and check uniqueness before deploying.

## 6. Checking uniqueness of metadata metrics

Before joining, verify the metadata side has only one series per key. If the metric comes from multiple exporter replicas with identical metadata, normalize it using `max by`:

```promql
max by (service, region, team, tier) (
  service_metadata_info
)
```

Then check whether any `service`/`region` key appears with multiple `(team, tier)` combinations:

```promql
count by (service, region) (
  max by (service, region, team, tier) (
    service_metadata_info
  )
) > 1
```

If this query returns any series, the same `service`/`region` has multiple distinct metadata entries. Fix the metadata source or synchronization rules before joining. Do not use `topk(1, ...)` to arbitrarily pick one owner, as results can shift with sample values and hide conflicts.

To detect raw duplicate metadata entries per key, you can run:

```promql
count by (service, region) (
  service_metadata_info
) > 1
```

This query may also count multiple valid exporter replicas. Therefore, distinguish identical duplicates across replicas from conflicting values. Normalizing with `max by(service, region, team, tier)` collapses identical copies; the count query after normalization reveals multiple distinct metadata sets for the same key.

## 7. Avoid overly broad or overly narrow join keys

The join key must identify the right logical object:

- Too broad: using only `on(service)` when a service spans multiple regions causes series from different regions to compete for matches.
- Too narrow: using `on(service, region, pod)` when metadata lacks `pod` finds no matching pairs.
- Inconsistent: one metric uses `region="sg"` while another uses `region="ap-southeast-1"`, breaking matching.
- Missing labels: series lacking `region` cannot match metadata expecting a specific region.

Standardize label names and values in instrumentation or at the ingestion layer. Avoid scattering `label_replace` expressions across every alert to patch inconsistent schemas; that makes queries hard to read and hides upstream data issues.

When joining across multiple dimensions, check the series count on each side:

```promql
count by (service, region) (
  sum by (service, region, route_group) (
    rate(http_requests_total[5m])
  )
)
```

This query shows how many route groups exist per `service`/`region`. Compare against metadata series counts under the same key to verify the many-to-one relationship holds as expected.

## 8. Distinguishing joins from set operators

Multiplication or division is not always needed to combine metrics. When you only need to keep left-hand series where a corresponding key exists on the right, use `and`:

```promql
service:http_error_ratio:rate5m
and on (service, region)
service:traffic:rate5m > 1
```

This expression retains error ratio series whose matching `service`/`region` traffic exceeds 1 request/second. It does not multiply error ratio by traffic.

`unless` retains left-hand series that have no matching pair on the right. For example, finding service metadata without a heartbeat:

```promql
service_metadata_info
unless on (service, region)
service_telemetry_heartbeat
```

`or` combines series sets from both sides; if the same key exists on both sides, the result retains series according to set operator rules. Set operators are useful for existence checks and detecting missing data, but they do not replace arithmetic operators when computing ratios or differences.

## 9. Recognizing cardinality explosion risks

Cardinality grows when the number of label combinations or output series increases. A join can sharply inflate alert instance counts if unnecessary dimensions are kept or if the metadata side is not unique.

For example, if a request metric has 20 services, 5 regions, and 30 route groups, the output can reach 3,000 series. Adding `pod` with 10 replicas per route raises that to 30,000. If metadata also carries multiple versions or unstable labels, series and alert counts can continue multiplying.

Control principles:

- Aggregate metrics before joining if individual pods or instances are not needed.
- Retain only labels needed for owner, impact scope, or action.
- Normalize routes into templates or `route_group` with bounded values.
- Never join in user IDs, request IDs, session IDs, or dynamic URLs.
- Verify the one-side is unique on the join key.
- Use recording rules for repeated aggregations with clear, descriptive names.
- Monitor output series counts and alert instance counts after adding a new dimension.

Do not reduce cardinality by stripping `region` or `service` when those dimensions are required to determine impact and owner. Trim technical labels or unbounded identifiers first.

## 10. Complete example: joining metadata for per-route error alerts

Suppose request metrics have `service`, `region`, `route_group`, `outcome`, and `environment` labels. The metadata metric has `service`, `region`, `team`, `tier`, and a sample value of 1. The goal is to compute error ratios by route and enrich them with owner/tier for routing.

Recording rules computing request rates by route:

```yaml
groups:
  - name: service-route-recording
    rules:
      - record: service_region_route:requests:rate5m
        expr: |
          sum by (service, region, route_group) (
            rate(http_requests_total{
              environment="production",
              outcome=~"good|bad"
            }[5m])
          )

      - record: service_region_route:errors:rate5m
        expr: |
          sum by (service, region, route_group) (
            rate(http_requests_total{
              environment="production",
              outcome="bad"
            }[5m])
          )

      - record: service_region_route:error_ratio:rate5m
        expr: |
          service_region_route:errors:rate5m
          /
          clamp_min(service_region_route:requests:rate5m, 0.000001)
```

Then join metadata:

```promql
service_region_route:error_ratio:rate5m
* on (service, region) group_left (team, tier)
max by (service, region, team, tier) (
  service_metadata_info
)
```

And create the alert:

```yaml
groups:
  - name: service-route-alerts
    rules:
      - alert: ServiceRouteErrorRatioHigh
        expr: |
          (
            service_region_route:error_ratio:rate5m
            * on (service, region) group_left (team, tier)
            max by (service, region, team, tier) (
              service_metadata_info
            )
          ) > 0.02
          and on (service, region, route_group)
          service_region_route:requests:rate5m > 1
        for: 5m
        labels:
          severity: warning
          impact_scope: route_group
        annotations:
          summary: "High error ratio on {{ $labels.service }} / {{ $labels.region }}"
          description: "Route group {{ $labels.route_group }} error ratio exceeded 2%; owner {{ $labels.team }} needs to investigate."
          runbook: "/runbooks/service/route-error-ratio"
```

The 2%, 1 request/second, and 5-minute thresholds are illustrative. Verify the SLI matches the `outcome` label definition, traffic conditions are appropriate, and metadata is unique. If metadata is missing, multiplication yields no output series; maintain a separate alert to detect services/regions missing owner metadata instead of silently dropping them.

The alert above preserves `service`, `region`, `route_group`, `team`, and `tier` so dashboards or Alertmanager can use them. If you only need routing by team and alerts at the service/region level, aggregate routes before joining to reduce alert instance counts.

## 11. Common errors when using vector matching

- **Many-to-many matching not allowed:** both sides have multiple series for one key. Inspect the key, aggregate the metadata side, or fix source data.
- **Empty results:** inconsistent join labels, missing labels, or overly narrow `on(...)` keys.
- **Cross-region mismatch:** key contains only `service` in a multi-region system. Add `region` or the object-identifying dimension.
- **Multiplying alert counts:** join preserves unnecessary `pod`, `instance`, or routes. Aggregate first and keep only meaningful dimensions.
- **Inconsistent metadata:** the same `service`/`region` has multiple teams or tiers. Fix the data source instead of picking a random series.
- **Using `group_left` to hide errors:** group modifiers describe a many-to-one relationship; they do not validate duplicate data on the right side.
- **Using set operators for arithmetic:** `and`, `or`, and `unless` test series sets, not numeric division or multiplication.
- **Not checking output labels:** right math missing `team`, `region`, or `service` can break routing and grouping.

## 12. Testing queries before putting them into operation

Test the following cases:

1. Each `service`/`region` has exactly one metadata set: the join produces all expected series and adds the right labels.
2. Metadata has multiple replicas with identical values: normalization collapses duplicates properly.
3. Metadata has two different teams or tiers for the same key: the uniqueness query detects the conflict.
4. One service has multiple route groups: `group_left` keeps each route without cross-multiplication.
5. One service spans multiple regions: join keys preserve each region's metadata properly.
6. One series lacks `region` or `team`: verify missing results are detected and handled per policy.
7. Adding a new label to the source metric: verify `on` and `ignoring` still adhere to the contract.
8. Increasing route or replica count: measure output cardinality and alert instance count.
9. Alertmanager receives alerts: verify `team`, `service`, `region`, and `route_group` labels are preserved properly for routing/grouping.

Use the Prometheus expression browser to check each side individually, then check the join expression and output label set. You can use `promtool check rules` and `promtool test rules` to validate rules along with unique metadata, duplicate metadata, missing data, and multi-region scenarios. Inspect both values and series counts; an expression with no syntax errors can still produce semantically wrong results.

## 13. Checklist when designing joins

Before releasing a query that uses vector matching, confirm:

- Do the two metrics genuinely need a join, or can labels be standardized at the source?
- Does the join key have enough dimensions to uniquely identify one logical object?
- Is the relationship one-to-one, many-to-one, or one-to-many?
- Is the one-side unique on the join key?
- Were `on` or `ignoring` chosen intentionally?
- Are `group_left` or `group_right` pointing in the right direction and copying only needed labels?
- Are identical replica metadata normalized, and conflicting metadata detected?
- Are cardinality and alert instance counts within operational limits?
- Do output labels include `service`, `region`, `team`, and impact scope for routing?
- Have missing labels, multiple regions, multiple routes, and conflicting data been tested?

Vector matching combines telemetry perspectives to create context-rich queries. When join keys are chosen properly, the one-side is checked for uniqueness, and only needed labels are retained, queries add metadata without duplicating data or generating floods of unmanageable alerts.
