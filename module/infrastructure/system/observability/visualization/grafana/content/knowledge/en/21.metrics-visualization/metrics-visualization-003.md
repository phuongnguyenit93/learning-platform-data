# Preserving Service Labels and Aggregation Granularity in Prometheus Queries

> **Chapter:** Metrics Visualization  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. This lesson focuses on defining service identity with labels, selecting aggregation granularity suited to operational questions, preserving necessary dimensions when writing PromQL, and maintaining that semantics across panels, variables, transformations, and drill-downs.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **service**, **job**, **instance**, **pod**, **namespace**, **cluster**, **region**, **route**, and **version** in Prometheus data.
2. Identify stable label sets to represent logical services without confusing a service with a scrape target or a specific pod.
3. Explain how **sum**, **avg**, **min**, **max**, **count**, and aggregations using **by(...)** or **without(...)** alter the output label set.
4. Choose the right aggregation level: system-wide, environment, cluster, namespace, service, route, or instance.
5. Apply **rate()** and **increase()** on each counter series before aggregating to handle counter resets properly.
6. Compute error ratios across the same service/region/route set using compatible numerators and denominators.
7. Compute percentiles from histograms by preserving the bucket label **le** and comparison dimensions; avoid averaging precomputed percentiles.
8. Detect when a query drops labels, retains too many labels, causes high cardinality, or merges distinct services by mistake.
9. Use Grafana variables, legends, Tables, and transformations without losing group identity or altering metric semantics.
10. Verify queries with Explore, Query Inspector, baseline query comparisons, and total reconciliation checks.
11. Correlate Prometheus metrics with Loki logs and Tempo traces via matching attributes while checking each source's schema.
12. Complete the lab and explain why a chart with the right total value but the wrong breakdown granularity can still lead to wrong operational decisions.

**Core question:** "Which service and scope does this number represent, and which labels must be preserved so viewers do not merge unrelated entities?"

## 2. Why Do Service Labels and Aggregation Levels Matter?

Prometheus stores time series. A series is identified by its metric name and label set. The same metric can appear across multiple services, regions, pods, or status codes. An aggregate query can return a single number, but that number is meaningful only when the author knows **which groups were summed together**.

For example, a checkout system has:

- 3 environments: prod, staging, lab;
- 2 clusters in production;
- multiple namespaces;
- services such as checkout, payment, catalog;
- multiple pods/instances per service;
- multiple routes and HTTP status codes.

If the query is:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

then the result is the request rate of every series matching the metric selector, regardless of service, region, or status code. If the dashboard titles this "Checkout RPS", that title is wrong when the query does not filter for `checkout`.

Conversely:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

retains one series per `service` value in production. This is the right aggregation level for comparing services, provided instrumentation actually emits a consistent `service` label.

### 2.1. Same Data, Different Questions

| Question | Labels to keep | Example output |
|---|---|---|
| Total requests/s across all of production? | No grouping dimensions needed | One total |
| Requests/s per service? | `service` | One series per service |
| Each service per region? | `service`, `region` | One series per pair |
| Which service in cluster A has errors? | `service` after filtering cluster | One series per service |
| Which pod has high CPU? | `service`, `pod` or `instance` | One series per pod/target |
| Which route has many errors? | `service`, `route` | One series per route in service |
| 5xx ratio by version? | `service`, `version` | One ratio per version |

There is no single "right aggregation level for every dashboard". The aggregation level must answer the question the panel asks.

### 2.2. Aggregation Changes Meaning, Not Just Line Count

Suppose three services have request rates:

| Service | Requests/s |
|---|---:|
| checkout | 120 |
| payment | 30 |
| catalog | 250 |
| **Total** | **400** |

- **sum by(service)** produces three series: 120, 30, 250.
- **sum(...)** produces one series: 400.
- **max(...)** produces one series: 250.
- **avg(...)** produces one series: 133.33 requests/s.

If a dashboard displays 400 under the title "Top service", the query has dropped the `service` dimension and cannot identify the top service.

## 3. Understanding Common Observability Labels

Label names depend on instrumentation, exporters, relabeling, and organizational conventions. The following table describes common meanings, not a mandatory Prometheus schema.

| Label | Common meaning | Usage level |
|---|---|---|
| `service` or `service_name` | Logical service name | Compare, filter services |
| `job` | Scrape target group configured in Prometheus | Target and scrape health checks |
| `instance` | Scraped target address/identifier | Investigate a specific target |
| `pod` | Kubernetes Pod | Investigate workload instance |
| `namespace` | Kubernetes Namespace | Isolate workload |
| `cluster` | Cluster | Compare deployment environments |
| `region` | Geographic/infrastructure region | Analyze error/traffic distribution |
| `environment` | `prod`, `staging`, `lab`, or equivalent | Separate environments |
| `version` | Application version/revision | Compare rollout/canary |
| `route` | Route template/logical endpoint | Analyze errors and traffic |
| `method` | HTTP method | Analyze request types |
| `status_code` | HTTP status code or status group | Compute errors |
| `le` | Classic histogram bucket upper bound | Must be preserved when aggregating buckets |

### 3.1. `service` Is Not Synonymous with `job`

**`job`** typically describes a scrape configuration in Prometheus. One job can contain many instances. A logical service can be scraped across multiple jobs or endpoints; conversely, one job can group many targets.

Examples:

- `job="kubernetes-pods"` may include pods belonging to many services.
- `service="checkout"` describes the logical workload.
- `instance="10.0.2.17:8080"` identifies one target.
- `pod="checkout-7d9f..."` identifies one specific pod.

If a business dashboard defines a `service` variable but queries `job` without a verified one-to-one mapping, the dropdown can display a different set of entities than the panel title claims.

### 3.2. Service Identity Should Stay Stable Across Rollouts

If every deployment changes the service name from `checkout-v1` to `checkout-v2`, dashboards may treat them as two separate services and break historical trends.

Usually keep:

- `service` as the stable logical identity;
- `version` as the dimension changing with releases;
- `pod`/`instance` as short-lived dimensions;
- `environment`/`cluster`/`region` as deployment scopes.

Example query comparing versions:

~~~promql
sum by (service, version) (
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
~~~

If actual labels lack `version`, the query cannot synthesize version information. Confirm instrumentation or another metadata source.

### 3.3. Standardizing Label Names Across Sources

Prometheus metric labels, Loki stream labels, and Tempo resource/span attributes do not always share the same names:

| Concept | Illustrative Prometheus | Illustrative Loki | Illustrative Tempo |
|---|---|---|---|
| Service | `service` | `service_name` | `resource.service.name` |
| Environment | `environment` | `env` | `deployment.environment` or instrumented attribute |
| Region | `region` | `region` | `cloud.region` |
| Instance | `instance`/`pod` | `pod`/`host` | `service.instance.id` |
| Version | `version` | `version` | `service.version` |

Names in the table are examples. Check the actual schema of each datasource. Do not assume a `service` variable works identically across PromQL, LogQL, and TraceQL just because display names look similar.

## 4. Verify Labels Before Writing Queries

Before aggregating, inspect the source data in Explore.

### 4.1. Start from an Existing Metric

In Grafana Explore, select Prometheus and try a known metric, such as:

~~~promql
up
~~~

Observe:

- Metric name;
- `job`, `instance`;
- labels such as `cluster`, `namespace`, `pod`, `service` if present;
- number of series;
- timestamps and sample freshness.

`up` normally has `job` and `instance`; not every environment attaches `service`. Never assume a label exists just because you saw it on another dashboard.

### 4.2. Inspect an Application Metric

If the system exposes a request counter:

~~~promql
http_requests_total
~~~

Inspect the actual labels in the result. You can use a narrow selector:

~~~promql
http_requests_total{environment="prod"}
~~~

If the query returns empty:

1. Confirm metric name.
2. Confirm label keys and label values.
3. Confirm datasource/tenant.
4. Check time range and sample freshness.
5. Check target scraping and relabeling.
6. Distinguish No data from value 0.

Do not build a panel against an imagined schema and conclude the backend lacks data.

### 4.3. Missing Labels vs. Empty Labels

Prometheus has special semantics for empty-value matchers: a matcher like `service=""` matches both series without a `service` label and series with an empty label.

Example finding request series missing service identity:

~~~promql
http_requests_total{service=""}
~~~

To require a non-empty `service` value:

~~~promql
http_requests_total{service=~".+"}
~~~

PromQL regex matchers are anchored to the full label value. The query above finds series with a non-empty `service`, assuming the metric and label exist.

**Do not merge unlabeled series into valid services** without tracking them separately. An unlabeled group may indicate an instrumentation or relabeling bug.

## 5. `by(...)` and `without(...)`: Keeping the Right Grouping Dimensions

Two common aggregation forms:

- **`by(label1, label2)`** retains only the listed labels.
- **`without(label1, label2)`** drops the listed labels and retains all remaining labels.

### 5.1. Use `by(...)` When You Know Exactly Which Dimensions to Keep

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

The result retains `service`; other labels like `instance`, `pod`, `status_code`, and `route` are dropped from the aggregation output.

If comparing services by region:

~~~promql
sum by (service, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

The result has one series for each `(service, region)` pair with data.

**Advantage:** the author explicitly defines the output schema. When a new label is added to the metric, the query will not unexpectedly split series by that label.

### 5.2. Use `without(...)` When You Want to Keep Other Dimensions

~~~promql
sum without (instance, pod) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

The query removes `instance` and `pod`, while other labels remain. If the metric has `route`, `status_code`, `version`, or a newly added label, they continue to split the output into multiple series.

**Risk:** a new label added to instrumentation can increase series count or change the aggregation level unexpectedly.

### 5.3. Direct Comparison

Suppose the input has:

~~~text
service=checkout, region=ap-southeast-1, instance=pod-1, status_code=200
service=checkout, region=ap-southeast-1, instance=pod-2, status_code=500
service=checkout, region=eu-west-1, instance=pod-3, status_code=200
~~~

| Query | Output labels | Grouping result |
|---|---|---|
| `sum by (service)` | `service` | One group for `checkout` |
| `sum by (service, region)` | `service`, `region` | `checkout` per region |
| `sum without (instance)` | Every label except `instance` | May still split by `pod`/status/other routes |
| `sum without (instance, pod)` | Every label except those two | May still split by `region`/status/version |
| `sum(...)` | No grouping labels kept | One total for the entire input vector |

Choose **`by(...)`** when you want stable, easily explainable dashboards. Choose **`without(...)`** when you truly intend to preserve remaining dimensions and control the label schema.

## 6. Aggregation Hierarchy from Instance to Service

An observability flow often spans multiple levels:

~~~mermaid
flowchart TD
    A["Target / instance"] --> B["Pod or process"]
    B --> C["Logical service"]
    C --> D["Namespace / cluster"]
    D --> E["Environment / region"]
    E --> F["Entire system"]
~~~

This is a common conceptual model, though not every organization uses the exact same hierarchy. A service can run across multiple namespaces or clusters; a namespace can host multiple services.

### 6.1. From Instance to Service

Suppose `http_requests_total` is emitted per instance with label `service`:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

`rate()` computes the growth rate of each counter series; `sum by(service)` sums instances sharing the same `service`.

### 6.2. From Service to Region

~~~promql
sum by (region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

The result is request rate by region, no longer distinguishing services. To see which service generates traffic in each region, keep both labels:

~~~promql
sum by (region, service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

### 6.3. From Pod to Namespace

If a metric has labels `namespace` and `pod`:

~~~promql
sum by (namespace) (
  rate(container_cpu_usage_seconds_total{
    environment="prod"
  }[5m])
)
~~~

The example metric is a cumulative CPU seconds counter; `rate()` gives CPU usage in core-seconds/second (commonly interpreted close to cores in use). Verify actual exporter metric semantics and labels. To compare workloads within a namespace, keep `pod` or `container`:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    environment="prod"
  }[5m])
)
~~~

### 6.4. Avoid Over-Aggregating with No Drill-Down Path

A region-total panel is useful for an overview, but there should be a panel/table or data link to navigate to services within that region. If every query only does `sum(...)`, viewers cannot tell which group caused a spike.

Dashboards should pair overview levels with breakdown levels, using consistent variables and time ranges.

## 7. Choosing Aggregations Matching the Metric Type

Not every metric can be summed or should be averaged.

| Aggregation | Meaning | Common use case | Risk |
|---|---|---|---|
| `sum` | Sum of values in group | Request rate, bytes, error count, aggregatable CPU usage | Can double-count if series represent the same event |
| `avg` | Arithmetic mean of series | Compare average value across equivalent instances | Not automatically weighted |
| `min` | Minimum value | Lowest free disk, lowest replicas | A single outlier instance can dominate |
| `max` | Maximum value | Peak CPU/latency gauge, peak queue depth | Does not show distribution |
| `count` | Number of series in vector | Number of series/targets with data | Not request count or user count |
| `topk` | Top K series by value | Top services/routes/instances by a metric | Does not automatically compute an "Other" group |
| `bottomk` | Bottom K series | Nodes with lowest free space | Good/bad direction depends on metric |

### 7.1. `count` Is Not Total Request Volume

~~~promql
count by (service) (
  up
)
~~~

This query counts the number of `up` series per service, assuming `up` carries a `service` label. It does not count requests, running pods absolutely, or users. A target can vanish from the vector and stop being counted. If one target disappears while others remain, `count`/`min` on the remaining series does not guarantee full inventory; cross-check target discovery or an independent inventory source.

### 7.2. `avg` Is Not Always the Service-Wide Average

~~~promql
avg by (service) (
  rate(http_requests_total[5m])
)
~~~

This is the mean of the rate series within each service, not the total request rate. If instances handle uneven traffic, the series average does not represent total load.

To find total requests/s for a service, normally use:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

### 7.3. Gauges and Counters Have Different Semantics

- **Counter:** only increases or resets to 0 on process restart; e.g., `http_requests_total`. Use `rate()` or `increase()` to analyze growth.
- **Gauge:** can increase or decrease; e.g., `temperature`, `queue_depth`, `memory_bytes`. View `avg`, `max`, or `min` depending on the question.
- **Histogram:** represents a distribution via buckets (classic) or native histogram; percentiles require appropriate calculations.
- **Summary:** may provide client-calculated quantiles; those quantiles cannot be summed to form an aggregate percentile.

Choose aggregation based on measurement meaning, not on which operator makes a prettier chart.

## 8. `rate()` Before `sum()`: Essential Rule for Counters

### 8.1. Why Compute `rate` on Each Series Individually?

Each instance has its own counter. One instance can restart and reset its counter to 0. `rate()` detects resets on each individual series from that series's samples.

Recommended query pattern:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Order of operations:

1. Select each counter series.
2. Compute `rate` over the 5-minute window, handling counter resets.
3. Sum the rates of series belonging to the same service.
4. Keep the `service` label.

### 8.2. Why Not Sum Counters First, Then Compute `rate`?

Do not sum counters across multiple instances before taking `rate` of the sum. When one instance resets while others continue increasing, the summed counter can mask that instance's reset, distorting the growth estimate.

**Rule of practice:** `sum(rate(counter[window]))`, not summing raw counters first and taking `rate` of the total.

### 8.3. `rate()` and `increase()` Answer Different Questions

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Returns estimated average requests/second over the 5-minute window.

~~~promql
sum by (service) (
  increase(http_requests_total[5m])
)
~~~

Estimates total request gain over the 5-minute window. Because Prometheus interpolates/extrapolates boundary samples, `increase()` can yield fractional numbers, not necessarily integers.

Set the proper unit and panel title:

- Requests/s — rate 5m;
- Requests — increase 5m.

Do not label both as "Current request count".

## 9. Preserving Matching Labels When Computing Error Ratios

A common mistake is computing numerator and denominator at two different aggregation levels before dividing. The query may return data, yet the result no longer corresponds to a meaningful group.

### 9.1. Error Ratio by Service

Suppose `http_requests_total` has label `status_code` and every request is counted in the total counter:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Numerator is 5xx requests/second by service; denominator is all requests/second by the same service. Output keeps `service`, so each ratio matches its service.

### 9.2. Error Ratio by Service and Region

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Both sides must keep the same grouping labels. If the numerator has `service, region` while the denominator has only `service`, division may require explicit vector matching or yield semantically wrong results; do not assume PromQL infers your intent.

### 9.3. Do Not Average Per-Instance Ratios

Suppose:

| Instance | Requests | Errors | Error ratio |
|---|---:|---:|---:|
| pod-A | 1,000 | 10 | 1% |
| pod-B | 10 | 5 | 50% |
| **Total** | **1,010** | **15** | **1.485%** |

The arithmetic mean of the two ratios is 25.5%, far from the service-wide ratio. You must sum numerators and denominators first, then divide:

\[
\text{Service error ratio} =
\frac{\sum \text{Errors}}{\sum \text{Requests}}
=
\frac{15}{1010}
\approx 1.485\%
\]

**Do not use `avg` of per-instance error ratios** to represent the service-wide error ratio when traffic is unequal.

### 9.4. Handling Zero Traffic or Missing Series

If the denominator is 0, the ratio cannot be interpreted as a meaningful error rate. If the numerator has no series, that alone does not prove zero errors; instrumentation might only create error series after an error occurs.

Do:

- Display request rate/denominator alongside the ratio.
- Distinguish 0 traffic, No data, and query error.
- Use `or vector(0)` or zero-fill techniques only after verifying intended semantics and ensuring missing telemetry is not masked.
- Never color an empty ratio green as if availability were verified.

## 10. Histograms: Preserving `le` and the Right Aggregation Granularity

Classic histograms produce bucket series with label `le`, along with `_sum` and `_count` series. When computing percentiles, aggregate buckets across the right dimensions while keeping `le`.

### 10.1. p95 by Service

Suppose the classic histogram metric is `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

- `rate()` computes the growth rate of each bucket counter.
- `sum by(le, service)` sums buckets across instances of the same service while retaining `le` boundaries.
- `histogram_quantile(0.95, ...)` estimates p95 from each service's combined bucket distribution.

If you drop `le` from the aggregation, bucket boundaries are lost and `histogram_quantile` cannot calculate correctly from that vector.

### 10.2. p95 by Service and Region

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Keep `region` to compare each service per region. If `region` is dropped, regions are merged into a service-wide distribution.

### 10.3. Do Not Average p95 Values

If `pod-A` has p95 = 100 ms and `pod-B` has p95 = 900 ms, the average 500 ms is not necessarily the service's p95. Aggregate histogram buckets first and then calculate the quantile, provided bucket definitions are compatible and share units/semantics.

For native histograms, syntax and aggregation differ from classic histograms; check the histogram type and Prometheus version. Do not blindly apply `_bucket` queries when the datasource stores native histograms without classic bucket series.

## 11. Vector Matching and Operations Between Groups

When dividing two vectors in PromQL, the default operation pairs series with identical label sets (ignoring metric name) using one-to-one matching. If both sides have different label sets, results may be dropped, unmatched, or require explicit matching.

### 11.1. Simple Approach: Align Labels on Both Sides First

The error ratio examples in Section 9 use `sum by(service)` on both numerator and denominator. Both vectors share `service`, making matching clear and readable.

This is usually the easiest approach to verify for dashboards.

### 11.2. `on(...)` Specifies Matching Labels

Conceptual example:

~~~promql
errors_by_service
/
on (service)
requests_by_service
~~~

`on(service)` restricts matching to the `service` label. The metric names here are placeholders for existing recording rules/expressions, not default Prometheus metrics.

### 11.3. `ignoring(...)` Skips Specified Labels During Matching

~~~promql
errors_by_service
/
ignoring (status_code)
requests_by_service
~~~

Use this when two vectors differ by an extra label that should be ignored during matching. Understand cardinality on both sides before applying.

### 11.4. `group_left`/`group_right` Are Not Arbitrary Quick Fixes

These modifiers enable many-to-one or one-to-many vector matching when a defined cardinality relationship exists. Misuse can trigger many-to-many errors or unexpectedly duplicate values.

For basic dashboards, prefer aggregating both sides to identical label sets before dividing. Only use group modifiers when you know which side is unique and why extra labels from the other side must be carried over.

## 12. Label Cardinality and the Cost of Breakdown Granularity

Every `metric name + label values` combination is a time series. Retaining more labels multiplies series count.

For example, a metric with:

- 20 services;
- 5 regions;
- 10 versions;
- 50 routes;
- 6 status groups.

Theoretical combinations can reach:

\[
20 \times 5 \times 10 \times 50 \times 6 = 300{,}000
\]

Not all combinations exist in practice, yet the example illustrates how over-granular queries can overload dashboards.

### 12.1. High-Cardinality Labels to Avoid

Do not put values that change on nearly every request into metric labels:

- `request_id`;
- `trace_id`;
- `user_id` or email;
- session/token;
- raw URLs containing IDs like `/users/12345`;
- timestamps or random values;
- unbounded free-form error messages.

Use route templates like `/users/{id}` if instrumentation supports them, and keep trace IDs/request IDs in logs/traces or exemplars as appropriate.

### 12.2. `service` Labels Should Be Stable and Bounded

`service` is a valuable dashboard dimension, but do not assign each pod or request a new service name. Use a logical service identity; keep `version`, `pod`, `instance`, and `route` separate for actual drill-down needs.

### 12.3. Limiting Series on the Dashboard Does Not Fix Source Cardinality

`topk(10, ...)` reduces the series displayed in the expression output, but the backend still processes the input data to rank them. Limiting rows in Grafana transformations or Tables likewise does not prevent the backend from querying thousands of series.

Optimize instrumentation and query scope before adding panels or transforms.

## 13. Selecting Labels for Each Dashboard Question

A design matrix maintains consistency:

| Panel | Filter labels | Output labels kept | Labels usually dropped |
|---|---|---|---|
| Production-wide RPS | `environment` | None | `service`, `instance`, `route`... |
| RPS by service | `environment` | `service` | `instance`, `pod`, `route`, `status` |
| 5xx by service | `environment`, 5xx status | `service` | `instance`, `pod` |
| 5xx by region/service | `environment`, 5xx status | `region`, `service` | `instance`, `pod` |
| CPU by pod | `environment`, `cluster` | `namespace`, `pod` | unnecessary labels |
| p95 by version | `environment`, `service` | `version`, `le` in bucket step | `instance`, `pod` |
| Error ratio by route | `service`, `environment` | `route` (and `service` if multi-service) | `instance`, status code after aggregation |
| Scrape health by target | `job` or `service` | `job`, `instance` | Do not aggregate away target |

### 13.1. Filtering and Grouping Are Different Operations

- **Filter:** selects input data, e.g. `environment="prod"`.
- **Group:** decides which labels remain after aggregation, e.g. `sum by(service)`.
- **Legend/display name:** decides what names viewers see.
- **Transformation:** can alter data presentation after the query.

A query can filter `service="checkout"` and then `sum by(region)` to return one series per region within `checkout`. That is not a "by service" query because `service` was filtered to a fixed value and is no longer a grouping dimension.

### 13.2. Avoid Omitting Scope from Titles

If a query fixes `environment="prod"` but the title says only "Requests/s", consider writing "Checkout prod requests/s" or clearly showing variables/scope. A panel should not force readers to open the Query editor to see where data came from.

## 14. Common PromQL Patterns in Dashboards

### 14.1. Service-Wide Request Rate

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Unit: requests/s. Keeps `service`, sums instances and dimensions unnecessary for the overview question.

### 14.2. Request Rate by Service and Route

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Use when identifying high/low-traffic routes within each service. Requires normalized `route` labels to avoid raw-path cardinality.

### 14.3. Error Count/Rate by Service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
~~~

Unit: errors/s, not error ratio.

### 14.4. Error Ratio by Service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Unit is a 0–1 ratio before formatting as percent in Grafana. Requires non-zero traffic/denominator and No data handling.

### 14.5. CPU Usage by Service

Suppose the container CPU counter metric has labels `service`/`namespace`/`pod`:

~~~promql
sum by (service) (
  rate(container_cpu_usage_seconds_total{
    environment="prod"
  }[5m])
)
~~~

Unit interpretation depends on the exporter metric. Service totals generally correspond closely to cores in use if the metric is a per-container CPU seconds counter without double-counting parent/child cgroups. Check exporter/schema to avoid double counting.

### 14.6. Memory Usage by Service

If `container_memory_working_set_bytes` is a gauge:

~~~promql
sum by (service) (
  container_memory_working_set_bytes{
    environment="prod"
  }
)
~~~

Unit: bytes. Sum only containers actually belonging to the service and avoid double-counting container/cgroup levels.

### 14.7. Scrape Health by Service

If `up` has label `service`:

~~~promql
min by (service) (
  up{environment="prod"}
)
~~~

`min` returns 0 if at least one target present in the vector has value 0, and 1 when all present series in the group equal 1. If a target disappears completely from the vector, `min` cannot tell an expected target vanished; even if remaining targets are all `up=1`, the result may still be 1. Cross-check target discovery or an independent inventory source. `min` is not business health.

### 14.8. Top 5 Services by Request Rate

~~~promql
topk(
  5,
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  )
)
~~~

Top 5 are ranked by requests/s at each evaluation time. With a Range query, the Top 5 set can change at each timestamp; the total number of series appearing across the entire chart may exceed five.

## 15. Grafana Variables: Selecting Services Without Losing Label Semantics

Variables allow reusing dashboards across services/regions/environments. Queries must interpolate appropriately for the selection mode.

### 15.1. Query Variable for Service Options

A Prometheus Classic Query variable can use:

~~~text
label_values(http_requests_total, service)
~~~

Or the corresponding Query Builder/Label values option in your Grafana version. Check whether the metric covers all services; a service that has not received requests may not yet appear in a counter metric.

### 15.2. Using the `service` Variable in PromQL

Single-value example:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

When the variable supports multi-value, use a regex matcher with an appropriate formatter:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}"
  }[5m])
)
~~~

`${service:regex}` represents Grafana's regex-formatted interpolation of the `service` variable. In actual dashboards, choose a Grafana-supported formatter and inspect the interpolated query via Query Inspector/Explore, especially when Multi-value or Include All is enabled.

### 15.3. Parent-Child Variables

A chain might be:

~~~text
environment → cluster → namespace → service → instance
~~~

Child queries should reference parent variables and match exact datasource label keys. Order variables parent-first. When switching `environment`, verify `cluster`/`service`/`instance` options refresh and stale selections do not leak into panels.

### 15.4. Do Not Reuse One Variable Literally Across Different Schemas

Prometheus might use `service`, Loki `service_name`, and Tempo `resource.service.name`. You can have a logical `service` dashboard variable, but map it to the proper field in each datasource. Do not copy-paste a PromQL matcher mechanically into LogQL/TraceQL.

## 16. Legends, Display Names, and Post-Query Labels

Even if a query returns the right labels, dashboards can mislead viewers if legends or Tables drop grouping dimensions.

### 16.1. Legends Should Show Important Labels

With query:

~~~promql
sum by (service, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Legend should show both `service` and `region`, e.g., in the format supported by the panel/version:

~~~text
{{service}} / {{region}}
~~~

If only `service` is displayed, two regions produce two lines both named `checkout`; viewers cannot tell which line belongs to which region.

### 16.2. Tables Must Retain Group Key Columns

When switching a query to Table, preserve fields/labels serving as group identifiers:

- `service`;
- `region`;
- `version` or `route` when needed.

Do not keep only a single `Value` column titled "Requests by service". Keep the `service` column so viewers can trace values back.

### 16.3. Setting Display Name Does Not Change Underlying Data Labels

Display names alter how fields/series are labeled visually, but do not alter source labels or query semantics. If a legend displays "Checkout" while the series is `service="checkout-v2"`, document the mapping or intentionally fix instrumentation/aliasing.

### 16.4. Do Not Drop Labels Too Early

If an Organize fields transformation hides the `service` column before joining with an errors query, the subsequent Join by field step loses its join key. Retain identifying labels until all joins/groups finish, then hide secondary columns.

## 17. Transformations: Preserving the Same Group Key When Combining Queries

Grafana transformations process query results on the Grafana side. They are useful for presentation, not as a substitute for proper aggregation in Prometheus.

### 17.1. Example of Two Queries Sharing a Group Key

- Query A: request rate by service.
- Query B: 5xx rate by service.

After querying, the Table should join on the `service` field, not by row position.

~~~text
Query A: service | requests_per_second
Query B: service | errors_per_second
                  ↓
             Join by field: service
                  ↓
Table: service | requests/s | errors/s
~~~

If Query A is sorted alphabetically and Query B is sorted by error rate, joining by row position assigns wrong values to services.

### 17.2. Group by and Reduce

- **Group by** in transformations groups rows by fields in the result.
- **Reduce** collapses a series to Last/Mean/Min/Max as configured.
- **Organize fields** renames, reorders, or hides fields.
- **Join by field** merges frames by a key field.

Transformation names and UI vary by version. Always inspect the output frame after each step.

### 17.3. Query Aggregation vs. Transformation Aggregation

| Layer | Example | Impact |
|---|---|---|
| PromQL | `sum by(service)(rate(...))` | Backend returns an already-aggregated vector |
| Grafana Reduce | Last/Mean/Max | Reduces returned data as configured |
| Grafana Group by | Group rows by field | Frame processing inside Grafana |
| Organize fields | Hide `pod`, keep `service` | Presentation change only |

When the backend can properly aggregate by service, do it in PromQL to reduce series/points sent to Grafana. Still retain detailed data in Explore or drill-down dashboards for instance-level investigations.

### 17.4. Inspect Frames After Transformations

Before publishing:

1. Open the transformation debug/output inspection tab.
2. Verify `service` and necessary dimensions are still present.
3. Verify row count matches expected groups.
4. Compare values against a direct Explore query.
5. Test when one query returns no series or lacks a service.
6. Verify joins do not create duplicate rows or mismatched pairs.

## 18. Vector Labels, `label_replace`, and Data Normalization

Sometimes historical data uses different label keys or needs a temporary presentation label. PromQL provides `label_replace()` to create/modify labels using regex.

Illustrative example:

~~~promql
label_replace(
  up{job=~".+"},
  "service",
  "$1",
  "job",
  "(.*)"
)
~~~

This query creates a `service` label from `job`. It is valid only if system conventions guarantee `job` represents service identity in that dataset. If one `job` contains multiple services, renaming creates false identities.

`label_replace()` can help with temporary compatibility or verification, but does not replace fixing instrumentation/relabeling at the source. If every dashboard has to guess `service` from `job`, improve the schema.

## 19. Linking Prometheus Aggregation Levels to Loki and Tempo

A Prometheus panel shows 5xx by `service`/`region`. The investigator wants to open Loki/Tempo for that exact service and time.

### 19.1. Map Schemas Before Creating Links

| Dimension | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` | `service_name` | `resource.service.name` |
| Region | `region` | `region` | `cloud.region` or actual attribute |
| Environment | `environment` | `env` | `deployment.environment` or actual field |
| Version | `version` | `version` | `service.version` |
| Pod | `pod` | `pod` | Corresponding resource attribute if present |

Not every source carries all dimensions. If `region` is absent in Tempo, the link can filter by service/time, but cannot reliably filter by region.

### 19.2. Prometheus Query

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
~~~

### 19.3. Loki Query

Assuming actual stream labels are `service_name`, `env`, `region`:

~~~logql
{service_name="checkout", env="prod", region="ap-southeast-1"}
| json
| level="error"
~~~

These are logs with `level="error"`, not automatically equivalent to the 5xx request count. One request can emit multiple logs or none.

### 19.4. Tempo TraceQL

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

If Tempo has `region`/`version` resource attributes, add filters matching your version's TraceQL syntax. Verify in Explore before configuring data links.

### 19.5. Preserve Time Range and Permissions

Data links/correlations should carry:

- `service`;
- `region`/`environment` when supported by the target source;
- time range around the spike;
- `trace_id` if available;
- correct target datasource.

If a link opens with No data, check label mapping, time range, permissions, and ingestion delay before concluding no logs/traces exist.

## 20. Distinguishing Valid Aggregation from Double-Counting

A `sum by(service)` query is valid only when input series represent disjoint slices or additive contributions.

Common mistakes:

- The same request is instrumented at both gateway and application, then both metrics are summed into a single total.
- Container metrics include both parent and child cgroups; summing both double-counts.
- Two scrape jobs scrape the same endpoint and are summed together.
- Replica/shard labels are not handled properly.
- Histogram buckets from the same source are summed repeatedly across remote-write/HA replicas when deduplication is misconfigured.

### 20.1. Verify Series Origin

Before summing:

1. Identify which layer emits the metric: ingress, gateway, app, client, or exporter.
2. Inspect labels distinguishing replicas, clusters, jobs, and instances.
3. Verify series are not duplicate copies of the same data.
4. Compare totals in a narrow query against a verified baseline dashboard/source.
5. With HA Prometheus/remote write, understand the backend's deduplication behavior.

### 20.2. Summing Two Differently Named Metrics Does Not Guarantee a Valid Aggregate

For instance, `gateway_http_requests_total` and `app_http_requests_total` may count the same request at two layers. Summing them as "total requests" counts each request twice. Choose one canonical definition or display the two layers separately.

## 21. Common Mistakes When Preserving Labels and Aggregation Levels

| Symptom | Possible cause | Check/fix |
|---|---|---|
| All services collapse into one line | Used `sum(...)`, dropping `service` label | Use `sum by(service)` when per-service breakdown is needed |
| One service produces hundreds of lines | Kept unnecessary `pod`, `instance`, `route` | Adjust labels in `by(...)` |
| Service changes name after deploy | Using `version` as service identity | Keep `service` stable and `version` as a separate label |
| Job dropdown doesn't match services | Confused `job` with `service` | Check instrumentation/relabeling |
| Service error ratio too high/low | Numerator/denominator differ in grouping or scope | Align `by(...)` on both sides |
| Wrong average p95 | Averaged per-pod quantiles | Aggregate histogram buckets first, then compute quantile |
| Total CPU doubled | Parent/child cgroups or duplicate scrapes | Inspect source series and labels |
| `count` query called request count | `count` counts series | Rename properly and use a counter for requests |
| Low-traffic service vanishes from dropdown | Variable sourced from request metric | Use appropriate inventory/discovery metric |
| Series without `service` label get mixed | Never checked `service=""` | Monitor unlabeled series separately |
| Multi-value returns No data | Used `=` instead of `=~`, or wrong escaping | Use proper matcher/formatter |
| Duplicate legend names | Omitted `region`/`version` in display name | Include important dimensions |
| Join pairs wrong services | Joined by row position | Join by `service` field |
| `without(instance)` still splits by route | Other labels remain | Use `by(...)` allowlist when needed |
| Query slows after adding labels | Cardinality increased | Drop IDs/raw paths, aggregate early |
| Logs/Tempo fail to match service | Different label schemas | Map per datasource |
| Empty ratio colored green | No data/0 traffic unhandled | Show freshness, traffic, and Unknown |
| Unusually large total requests | Double-counted gateway/app or HA replicas | Verify source and dedup |
| p95 panel returns empty | Dropped `le` label in aggregation | Preserve `le` for classic histograms |
| Table shows only Value | Hid group key too early | Keep `service`/`region` until after transforms |

## 22. Lab: Building a Per-Service Request Rate and Error Ratio Dashboard

### 22.1. Prerequisites

Grafana connected to Prometheus. Prefer an application metric with a request counter and verified labels. If the lab only provides `up`, practice grouping by `job`/`instance`, without pretending it is a business request rate.

Do not create production metrics or alter instrumentation outside exercise permissions.

### 22.2. Step A — Explore Labels

In Explore:

~~~promql
up
~~~

Record `job`, `instance`, and actual labels. If `http_requests_total` exists, inspect:

~~~promql
http_requests_total
~~~

Record labels such as `service`, `environment`, `region`, `status_code`, `version` if present.

### 22.3. Step B — Determine Service Identity

Answer:

- Does `service` exist?
- Is it stable across pods and versions?
- Are there multiple jobs for the same service?
- Are there `service=""` series?
- Are there raw URLs/IDs inflating cardinality?

If `service` is absent, note the missing dependency and use a verified dimension (such as `job`) for the grouping exercise; state the limitation clearly.

### 22.4. Step C — Total Query by Service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Check:

- Each output series has a `service` label.
- `instance`/`pod` no longer split lines.
- Unit is requests/s.
- Sum across services matches the production-wide total query in the same scope, assuming all series are grouped properly.

### 22.5. Step D — Query by Service and Region

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Compare series count and explain why it is higher than Step C. Check whether `region` labels are complete or if some series lack labels.

### 22.6. Step E — Compute Error Ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Place alongside RPS. Verify both sides keep the same `service` and scope. If no errors exist in the data, output may be empty rather than 0; verify metric schema before zero-filling.

### 22.7. Step F — Create Panels and Legends

1. Time series panel for RPS by service.
2. Table panel for `service`, request rate, 5xx rate, and error ratio.
3. Legend includes `service`; if grouped by region, include both `service` and `region`.
4. Proper percent / requests per second units.
5. Data links to Explore where supported.
6. Do not hide group keys before joins complete.

### 22.8. Step G — Test `by` and `without`

Run both expressions:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

~~~promql
sum without (instance, pod) (
  rate(http_requests_total[5m])
)
~~~

Compare output labels and series count. Explain which labels remain in the second query. If the lab metric lacks these labels, record actual findings rather than guessing.

### 22.9. Step H — Check Counter Resets

If a historical counter series has a reset, use a Range query to inspect `rate()` per instance before and after the reset. Do not restart production services to induce a reset. Compare computing `rate` per instance then summing vs. summing raw counters then taking `rate`; explain why the second is inappropriate.

### 22.10. Step I — Reconcile Totals

Over the exact same time range, scope, and evaluation:

- Query production-wide total RPS.
- Query RPS by service.
- Sum the grouped services.
- Check for series missing the `service` label.
- Explain any discrepancy caused by filtering, missing data, double-counting, or metric coverage.

**Do not mark as passing until you have verified whether any data group was dropped from the total.**

## 23. Case Study: Dashboard Reports Doubled Checkout Traffic

### 23.1. Symptom

After a rollout, the "Requests/s by service" panel shows `checkout` jumping from 100 to 200. On-call suspects traffic genuinely doubled.

Initial query:

~~~promql
sum without (pod) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

The new metric added `version`, `route`, and `status_code` labels. Because the query used `without(pod)`, those labels kept splitting the output. The Table panel showed multiple rows, and viewers accidentally summed rows aggregated at a different layer; some series were also scraped by two jobs.

### 23.2. Investigation Sequence

1. Open Explore and inspect all labels on the metric.
2. Check for duplicate scrape jobs.
3. Confirm whether the metric is counted at gateway or application, and whether two layers are being summed.
4. Try `sum by(service)` to obtain a single series for the service.
5. Compare with per-instance rate queries before summing.
6. Compare over the same time range with a verified independent reference source.
7. Check whether variables select the same `environment`/`cluster` before and after rollout.

### 23.3. Clearer Queries

If the goal is total production checkout request rate:

~~~promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

If the goal is comparing traffic by version:

~~~promql
sum by (version) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
~~~

The first query yields one total; the second preserves `version`. Both still require checking for duplicate series and metric origin.

### 23.4. Lessons Learned

- `without(pod)` does not mean "by service only"; all other labels can remain.
- Adding labels can alter series count and grouping results.
- An increased number could be real traffic, duplicate scrapes, instrumentation changes, or scope changes.
- Legends/Tables must reveal remaining dimensions.
- Verify metric definition and scrape sources before declaring a traffic spike incident.

## 24. Self-Assessment Exercises

### Exercise A — Choosing Labels to Keep

For the following questions, write the appropriate output label set:

1. Production-wide total RPS.
2. RPS per service.
3. RPS per service and region.
4. CPU per pod in a namespace.
5. p95 per service and version.
6. 5xx ratio by route in checkout.

List filter labels and kept labels separately.

### Exercise B — Explaining `by` and `without`

The input has labels `service`, `region`, `instance`, `pod`, `route`, `status_code`.

- What does `sum by(service)` keep?
- What does `sum without(instance,pod)` keep?
- Which query is more stable if instrumentation adds a `version` label next week?
- When is `without` more convenient?

### Exercise C — Rate and Resets

Three instances of a service have normally incrementing counters; one instance restarts and resets its counter. Why does `sum(rate(counter[5m]))` handle this more accurately than taking `rate` of the summed raw counters? Describe what data to inspect to verify.

### Exercise D — Error Ratio

Two pods have 1,000 requests / 10 errors and 10 requests / 5 errors. Compute:

1. Per-pod ratio.
2. Arithmetic mean of the two ratios.
3. Service-wide ratio as total errors divided by total requests.

Explain why answer 2 does not represent the service.

**Answer:** 1%, 50%; mean 25.5%; service-wide ratio 15/1,010 ≈ 1.485%.

### Exercise E — Histograms

A per-service p95 query returns empty after a learner changes `sum by(le,service)` to `sum by(service)`. Explain the role of the `le` label and how to restore the correct classic histogram query.

### Exercise F — Joining Two Queries in Grafana

Query A sorts services alphabetically; Query B sorts by error rate. A learner joins by row order and sees `checkout` receiving `payment`'s error count. Why did this happen? Fix it using Join by field `service` and check for missing rows.

### Exercise G — Cardinality

A `route` metric label carries raw paths `/users/1001`, `/users/1002`, `/users/1003`. Explain the impact on series count and propose route templates. State why `trace_id`/`user_id` should not be placed in metric labels.

### Exercise H — Service and Job

A Prometheus job `kubernetes-pods` contains pods from 20 services. Why cannot `sum by(job)` substitute for `sum by(service)` on a service overview dashboard? What instrumentation/relabeling is needed for proper service identity?

### Exercise I — Missing Labels

Query `http_requests_total{service=""}` returns several series. What might this indicate? Why should you avoid assigning them to a service named `unknown` in every total without a panel tracking instrumentation quality?

### Exercise J — Cross-Signal

Prometheus uses `service`, Loki uses `service_name`, and Tempo uses `resource.service.name`. Design a data link from a 5xx panel to logs/traces and list the conditions for preserving scope/time range.

### Exercise K — Verifying Doubled Traffic

Based on the case study, propose at least five distinct hypotheses and one query/check for each: duplicate scrape, version change, label change, variable scope, gateway vs. app metric source, counter reset, or genuine traffic change.

## 25. Service-Scoped Query and Dashboard Acceptance Checklist

- [ ] Verified actual metrics and labels in Explore.
- [ ] `service` represents a stable logical service; not confused with `job`, `instance`, or `pod`.
- [ ] `environment`, `cluster`, `namespace`, `region`, and `version` labels are clearly understood.
- [ ] Defined the question and required aggregation level before writing the query.
- [ ] `by(...)` retains the exact output label allowlist.
- [ ] `without(...)` is used intentionally and remaining labels have been checked.
- [ ] Counters apply `rate()`/`increase()` per series before `sum`.
- [ ] Units for `rate` and `increase` are labeled accurately.
- [ ] Error ratio uses identical grouping and scope for numerator and denominator.
- [ ] Do not average per-instance ratios to represent the service when traffic varies.
- [ ] Classic histograms keep `le` in aggregation before `histogram_quantile`.
- [ ] Do not average separate p95/p99 values to produce a combined percentile.
- [ ] `count` is interpreted as series count, not request count.
- [ ] `avg`, `min`, `max`, and `sum` match metric semantics.
- [ ] Vector matching and labels across arithmetic operands are verified.
- [ ] Missing/empty `service` labels are inspected separately.
- [ ] No high-cardinality labels like `user_id`, `trace_id`, or raw URLs in metrics.
- [ ] No double-counting across gateway/app, parent/child cgroups, or HA replicas.
- [ ] Legends/Tables retain group keys needed to identify series.
- [ ] Transformations join on label fields, not row position.
- [ ] Single/multi/All variables use proper matchers and formatters.
- [ ] Prometheus/Loki/Tempo data links map accurately to each source's schema.
- [ ] No data, zero traffic, stale samples, and query errors are distinguished.
- [ ] Query Inspector/Explore confirms scope, labels, and results.
- [ ] Performed total reconciliation over the same time range and filters.
- [ ] Drill-down path exists from service to region/route/instance when needed.
- [ ] Title, description, and unit clearly state metric, service scope, and window.

## 26. Takeaways

**Labels define which groups are measured; aggregation determines which groups remain after the query.** A trustworthy Prometheus dashboard must maintain stable service identity, distinguish `service` from `job`/`instance`/`pod`, and choose `by(...)` or `without(...)` according to the specific question.

For counters, compute `rate()`/`increase()` per series before summing. For error ratios, aggregate numerator and denominator over identical labels. For classic histograms, retain `le` before computing percentiles. In Grafana, preserve group keys through legends, Tables, and transformations; join by label rather than row order. Finally, check for missing labels, cardinality, duplicate scrapes, and Prometheus–Loki–Tempo schemas. **An aggregate number is meaningful only when viewers know what it combined and can still trace back to the service/region/route needing investigation.**
