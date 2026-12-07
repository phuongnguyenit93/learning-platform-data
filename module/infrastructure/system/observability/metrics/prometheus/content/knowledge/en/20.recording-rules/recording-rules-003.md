# Result Series Naming Conventions and Preserving Labels Needed by Downstream Queries

## Lesson Objectives

A **recording rule** is a PromQL computation evaluated periodically by Prometheus that **stores the result as one or more new time series**. It frees Grafana dashboards, alerting rules, and frequent queries from recomputing an entire expensive expression on every run.

However, recording rules can become a source of subtle bugs if:

- The output metric name fails to clarify the aggregation level, unit, or window duration.
- A `sum by(...)` expression accidentally drops `cluster`, `job`, `namespace`, or `instance` needed by downstream queries.
- A rule is named "job-level" while its output still contains many `route`, `method`, or `replica` dimensions.
- Two independent sources write **the same metric name and label set**, causing collisions or duplicate data.
- An alert or vector matching operation relies on a dropped label and thus returns wrong, empty, or cardinality-error results.

Therefore, when designing recording rules you must do **two things at once**: **name the result series meaningfully**, and **preserve the exact labels needed downstream**.

This lesson belongs to the **Recording Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Its contents connect Prometheus operations from scraping, discovery/relabeling, label design, and PromQL to recording/alerting rules, TSDB, Grafana, performance, and cardinality management.

After this lesson, you can:

1. Apply Prometheus's `level:metric:operations` convention and properly use `_total`, `rate5m`, `mean5m`, and `ratio_rate5m`.
2. Explain how the `record` metric is built from `expr` results and where the output label set comes from.
3. Accurately distinguish `sum by(...)` and `sum without(...)` in **keeping/dropping label dimensions**.
4. Select aggregation levels based on **downstream queries**: dashboards, service/instance/cluster alerts, and metadata joins.
5. Write multi-level recording rules, compute `rate` **before `sum`**, and compute ratios by summing numerators/denominators separately.
6. Prevent collisions, duplicate series, and misleading label overrides when rule-group or rule-level `labels` are applied.
7. Validate configurations with `promtool check rules`, API/PromQL, and before-and-after series counts and labels.

## 1. Why Must Names and Labels Be Designed Together?

Let us start with a Counter:

```text
http_requests_total{
  cluster="prod-a",
  environment="production",
  job="checkout",
  instance="10.0.1.11:8080",
  method="GET",
  status="200",
  route="/orders/{id}"
} 8200
```

Suppose there are multiple `instance`, `method`, `status`, and `route` values. A rule:

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

keeps only the **`job` label**. The result might be:

```text
{job="checkout"} 125
```

If Prometheus stores **two clusters** with the same `job="checkout"`, they have been **summed together**. A dashboard wishing to separate `cluster="prod-a"` and `cluster="prod-b"` **cannot recover** the cluster dimension from this result.

Another rule:

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

returns:

```text
{cluster="prod-a",environment="production",job="checkout"} 70
{cluster="prod-b",environment="production",job="checkout"} 55
```

This enables querying or alerting by cluster later. The **result series name** must also indicate that this is a **job-level request rate scoped per cluster/environment**, rather than a raw Counter.

> **Principle:** The metric name tells human readers "what quantity this is and how it was processed"; the preserved labels tell the engine "which entity and scope this quantity belongs to". Losing either can leave you with syntactically valid yet semantically wrong results.

## 2. What Does a Recording Rule Write to TSDB?

### 2.1. Lifecycle of a Rule

```mermaid
flowchart LR
    A["Exporter: http_requests_total"] --> B["Scrape and TSDB raw metrics"]
    B --> C["Rule group evaluates expr on interval"]
    C --> D["Instant vector result"]
    D --> E["Set __name__ from record, apply group/rule labels"]
    E --> F[("TSDB: recorded series")]
    F --> G["Grafana dashboards"]
    F --> H["Alerting rules"]
    F --> I["Vector matching / further aggregation"]
```

At each **evaluation**, Prometheus executes `expr` at the rule group's evaluation timestamp. The elements in the result become samples stored under the metric name declared in `record`.

**YAML structure example:**

```yaml
groups:
  - name: api-request-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
```

The result can be queried via:

```promql
job:http_requests:rate5m{
  cluster="prod-a",
  environment="production",
  job="checkout"
}
```

If the returned value is `70`, the unit is **requests/second**, not 70 total requests in five minutes. `rate(...[5m])` uses a 5-minute window, whereas rule group `interval: 1m` only determines that **a new recorded sample appears every minute** if evaluation succeeds and data is present.

### 2.2. Components Controlling the Result

| Component | Role | Effect on recorded series |
|---|---|---|
| `record` | New metric name | Assigns metric name to **every output element** of the rule |
| `expr` | PromQL expression | Determines values, element count, and initial labels |
| `groups[].interval` | Evaluation cadence | Nominal spacing between recorded samples |
| `groups[].labels` | Group-level added/override labels | Applied to output before saving |
| `rules[].labels` | Rule-level added/override labels | Takes precedence over group labels for the same key |
| `groups[].limit` | Limit on series per recording rule in the group | If exceeded, **all series of the rule** are dropped in that evaluation, with an error |
| `query_offset` | Shifts the rule query timestamp into the past | Helps handle delayed-ingestion sources; does not rename labels |

**Do not confuse** `record` with `alert`. A recording rule writes new series; an alerting rule manages pending/firing alert states and has separate `for` and `annotations` fields.

### 2.3. One Metric Name Can Hold Many Series

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, job) (
      rate(http_requests_total[5m])
    )
```

Prometheus can write:

```text
job:http_requests:rate5m{cluster="prod-a",job="checkout"} 70
job:http_requests:rate5m{cluster="prod-a",job="billing"} 35
job:http_requests:rate5m{cluster="prod-b",job="checkout"} 55
```

All share `job:http_requests:rate5m` yet **differ in label set**, making three distinct series. You do not create three separate `record` names like `job_checkout_prod_a_requests`. Using dimensional labels makes filtering, aggregating, and reusing queries far more flexible.

## 3. The `level:metric:operations` Naming Convention

Official Prometheus guidelines recommend:

```text
level:metric:operations
```

This is a **recommended convention**, not something every recording rule is syntactically forced to follow. The colon `:` is **reserved for metrics created by recording rules**, and should be avoided in metric names emitted directly by exporters.

### 3.1. `level`: Aggregation Level and Remaining Dimensions

`level` refers to the **output data granularity**, for example:

| `level` | Represented data | Commonly needed labels |
|---|---|---|
| `instance` | Each individual instance | `cluster`, `job`, `instance` |
| `instance_route` | Each route on an instance | `cluster`, `job`, `instance`, `route` |
| `job` | Each job/service in each scope | `cluster`, `environment`, `job` |
| `namespace` | Each namespace in a cluster | `cluster`, `namespace` |
| `cluster` | Each cluster | `cluster`, optionally `environment` |

The level name is **a promise about granularity**; it does not enforce the label set automatically. If you write:

```yaml
- record: job:http_requests:rate5m
  expr: |
    rate(http_requests_total[5m])
```

while the output still retains `instance`, `route`, `method`, and `status`, then **the name "job" is misleading**. It is better to aggregate properly to job level or choose a level name reflecting the unaggregated dimensions.

**You cannot deduce a unique label set from a single word like "job"** in multi-cluster/multi-tenant infrastructure. A name `job:...` usually means per job **in the context of** remaining scope labels like `cluster/environment/tenant`; clearly document the rule's label contract.

### 3.2. `metric`: Preserving Origin and Units

Prometheus conventions recommend **keeping the original metric name**, except **dropping the Counter `_total` suffix once `rate()` or `irate()` is applied**:

```text
Raw Counter:     http_requests_total
Rate expression: rate(http_requests_total[5m])
Recorded name:   job:http_requests:rate5m
```

This helps distinguish:

- `http_requests_total`: **cumulative Counter** from the process.
- `job:http_requests:rate5m`: **Gauge-like precomputed rate**, in requests/s; no longer a raw Counter.

For a metric with a unit:

```text
Raw Counter:      process_cpu_seconds_total
Rate result:      instance:process_cpu_seconds:rate5m
Result unit:      seconds/second ≈ CPU cores in use
```

Because `rate()` converts a Counter into a rate, keeping `total` in the output name can trick users into thinking it is still a Counter and **applying `rate` a second time**, breaking the semantics.

Do not strip `_sum`/`_count` suffixes blindly: those may be metric components needed to compute means or histograms, or metrics with distinct meanings. The naming convention must reflect the **final quantity**, not mere blind string replacement.

### 3.3. `operations`: Operations Applied, Outermost First

Operations are written with the **outermost/most recent operation first**, following Prometheus naming guidelines.

```text
job:http_requests:rate5m
job:request_latency_seconds:mean5m
job:request_failures_per_requests:ratio_rate5m
```

Interpretation:

- `rate5m`: rate computed over a five-minute window.
- `mean5m`: average per observation over a five-minute window, usually from corresponding sum/count.
- `ratio_rate5m`: ratio of two rates computed over a five-minute window.
- `_sum` can be omitted from the operations string when summation is inherent to aggregation and other operations remain, per official convention.

For example, a rule `sum by (job) (rate(metric_total[5m]))` has `sum` outermost and `rate` inside, yet the customary name can be `job:metric:rate5m` (no need for `sum_rate5m` just to restate summation). `level=job` already indicates the aggregation level.

### 3.4. Table of Good vs. Misleading Names

| Name | Assessment |
|---|---|
| `job:http_requests:rate5m` | Good for **total rate by job**, if labels match |
| `instance:http_requests:rate5m` | Good for instance-level rate |
| `job:request_latency_seconds:mean5m` | Good for mean latency (seconds), based on sum/count |
| `job:request_failures_per_requests:ratio_rate5m` | Shows ratio of errors to total requests |
| `requests_total_fast` | Unclear level, window, operation, and unit |
| `api_request_count` given to `rate(...[5m])` | Wrong meaning: rate/s is not a cumulative count |
| `job:http_requests:rate5m` that still has `instance` | Level name fails to reflect actual labels |
| `requests_per_minute` for `rate(...[5m])` not multiplied by 60 | Wrong unit: `rate` returns **per second** |
| `http_requests_total` used as a recorded rate name | Confuses raw Counter with precomputed series |

**Key invariant:** a recorded metric name must be a **valid metric name** for Prometheus; conventions may vary across organizations, but must remain consistent and avoid semantically wrong names.

## 4. Where Are Result Series Labels Kept or Dropped?

The label set of a recorded time series **is not copied verbatim from the source metric**. It is determined by the `expr` output, and can then be augmented or overwritten by group/rule `labels` fields.

### 4.1. Labels When Only Computing `rate`

Suppose input:

```text
http_requests_total{
  cluster="prod-a",job="checkout",instance="api-1",
  method="GET",status="200",route="/orders/{id}"
} 8000
```

Query:

```promql
rate(http_requests_total{job="checkout"}[5m])
```

returns **a separate rate for each label set**. It does not automatically drop `method`, `status`, or `route`. The output still distinguishes request rates across those dimensions.

If the recording rule is:

```yaml
- record: instance_route_method_status:http_requests:rate5m
  expr: |
    rate(http_requests_total{job="checkout"}[5m])
```

then the metric name changes while all example labels remain on each output series. That name form is long; in practice, keep many dimensions only if **downstream needs them** or a level name like `instance_route:...` has a specific label contract. To reduce recorded series count, aggregate deliberately.

### 4.2. `sum by(...)`: **Keep Only** the Listed Labels

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

If input contains `cluster, environment, job, instance, method, status, route`, the output retains only **`cluster` and `job`**. Other dimensions are **aggregated away**:

| Input label | Kept after `sum by(cluster,job)`? | Explanation |
|---|---|---|
| `cluster` | Yes | Grouping key |
| `job` | Yes | Grouping key |
| `environment` | **No** | Not listed in `by` |
| `instance` | No | Aggregated across instances |
| `method` | No | Aggregated across methods |
| `status` | No | Aggregated across statuses |
| `route` | No | Aggregated across routes |

In infrastructure with both `staging` and `production` sharing job/cluster, dropping `environment` even **sums both environments together**; once stored as a single series, later queries cannot split them back apart.

Fix:

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

**When should you use `by`?** When you want an **exact, stable label contract** (e.g., one series per `cluster,environment,job`), and do not want a new label from an exporter accidentally increasing the output series count.

### 4.3. `sum without(...)`: **Drop** the Listed Labels, Keep Everything Else

```promql
sum without (instance, method, status, route) (
  rate(http_requests_total[5m])
)
```

With the example label set, the result retains:

```text
cluster="prod-a",
environment="production",
job="checkout"
```

Any other regular labels not listed in `without` (if present) are also preserved; **the `__name__` metric name is not preserved across aggregation**, and `record` sets the new metric name when stored. Official Prometheus recording rule guidelines **recommend using `without` when aggregating** to avoid dropping important context labels like `job` and to prevent collisions.

Still, `without` is only safe if you **know the full set of dimensions you intend to strip**. If the exporter adds a new `pod_uid` label to every series, `sum without(instance,method,status,route)` will **retain `pod_uid`** and may no longer produce a unique series per job.

Thus there are two valid strategies:

- **Use `without` per Prometheus recommendations:** preserves context labels and unaggregated dimensions; good when guarding against accidentally merging distinct environments.
- **Use `by` with an explicit list:** locks down the label contract for the result series; good when downstream needs **stable join keys** and a well-defined label schema.

Do not use `without` or `by` out of habit without checking the **actual source label set** and **downstream requirements**.

### 4.4. Comparison on the Same Input Set

Suppose the input has three series:

```text
{cluster="prod-a",job="api",instance="a",route="/v1",status="200"} → 10/s
{cluster="prod-a",job="api",instance="a",route="/v1",status="500"} → 2/s
{cluster="prod-a",job="api",instance="b",route="/v2",status="200"} → 7/s
```

| Expression | Output series |
|---|---|
| `rate(metric[5m])` | 3 distinct series |
| `sum by(cluster,job,instance)(rates)` | a = 12/s, b = 7/s |
| `sum by(cluster,job)(rates)` | 1 series: 19/s |
| `sum without(route,status)(rates)` | 2 series: a = 12/s, b = 7/s |
| `sum without(instance,route,status)(rates)` | 1 series: 19/s |

The notation `rates` in the table stands for the result of `rate(metric[5m])`, **not a pre-existing metric named `rates`**. To run directly in PromQL, write the full expression such as:

```promql
sum without (instance, route, status) (
  rate(http_requests_total{cluster="prod-a",job="api"}[5m])
)
```

### 4.5. Aggregation Changes Arithmetic, Not Just Labels

Two series from two different clusters might share `instance="10.0.1.11:8080"`. Using `sum by(instance)` can **sum them together**, rather than merely "dropping the cluster label from output".

Conversely, if the goal is comparing **ratios** across instances, `sum by(cluster,instance)` may be needed, though not for every metric type:

- Counter: typically compute `rate` on each series **first**, then sum the rates.
- Gauge capacity: sum if the quantity is additive (available bytes of **two distinct volumes** can be summed depending on the goal; duplicate scrapes of the same volume cannot).
- Percent/ratio/quantile: never sum or average arbitrarily without proper weighting/semantics.

The name of a recording rule cannot rescue an **arithmetically invalid** aggregation.

## 5. Label Contract: Designing Backward from Dashboards and Alerts to the Rule

Before recording a metric, identify **which dimensions downstream queries still require**. The output label set is a **data interface** (*data contract*) between the recording rule and its consumers.

### 5.1. Label Requirements Table by Use Case

| Consumer | Needs to do what? | Labels to preserve on recorded metric |
|---|---|---|
| Service total request-rate dashboard | Filter cluster/env, compare jobs | `cluster`, `environment`, `job` |
| Instance comparison dashboard | Top 5 instances per job | `cluster`, `job`, `instance` |
| Service request-errors alert | Alert per job and cluster partition | `cluster`, `environment`, `job` |
| Route latency alert | Distinguish endpoint templates | `cluster`, `job`, `route` |
| Join with owner metadata | Match on service/cluster key | Identifying labels **present on both sides**; typically `cluster`, `namespace`, `service` |
| Cluster-wide summary dashboard | Sum by cluster afterward | Can keep `cluster`; `instance` not required |
| Multi-tenant query | Prevent mixing tenant data | `tenant` or corresponding partition label, if present |

You do not have to keep **every label on every rule**. If downstream only needs job level, preserving route/method/status inflates stored series and costs, defeating the optimization purpose.

### 5.2. One Recorded Metric Cannot Serve Every Granularity Level

Suppose the system simultaneously needs:

1. Total requests/s **by job**.
2. Requests/s **by instance**.
3. Error rate **by route/status**.

You cannot create **one** job-level series that dropped `instance`, `route`, `status` and expect later queries to "reopen" those dimensions. The right approach is creating **different-level recording rules**, each with its own name and label contract:

```yaml
groups:
  - name: api-rate-levels
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, job, instance) (
            rate(http_requests_total{job="checkout"}[5m])
          )

      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            instance:http_requests:rate5m{job="checkout"}
          )
```

Here **two rules in the same group** are evaluated sequentially at the same timestamp; the second rule uses series written by the first rule in the earlier step of the cycle if no error occurred. This chaining can save query cost, but keep in mind that if the upstream rule errors or lacks data, downstream outputs are affected too.

**Note:** `instance:http_requests:rate5m` is already a **rate**, not a Counter. The second rule is allowed to **sum rates** across instances; do not call `rate(instance:http_requests:rate5m[5m])` as if it were a Counter again.

### 5.3. Do Not Encode Label Values in Metric Names

Instead of:

```text
checkout_prod_a_requests_rate5m
checkout_prod_b_requests_rate5m
billing_prod_a_requests_rate5m
```

keep one metric described by labels:

```text
job:http_requests:rate5m{cluster="prod-a",job="checkout"}
job:http_requests:rate5m{cluster="prod-b",job="checkout"}
job:http_requests:rate5m{cluster="prod-a",job="billing"}
```

This makes dashboard templating by `job`/`cluster`, grouping, and alert rules consistent. If label counts grow out of control, the fix is not stuffing every combination into the metric name: fix high-cardinality labels in instrumentation/relabeling.

### 5.4. Do Not Drop Labels Used for Data Isolation

Labels such as `tenant`, `environment`, and `cluster` typically denote **scope**; dropping them can accidentally mix production/staging or different customers. However, keeping these labels in a recorded metric **does not replace query-layer authorization**. This is data modeling, not a security access-control mechanism.

Example:

```promql
# Risks accidentally summing the same job across two tenants.
sum by (job) (rate(http_requests_total[5m]))

# Preserves tenant and cluster partitioning if actually present in input.
sum by (tenant, cluster, job) (
  rate(http_requests_total[5m])
)
```

If raw data **lacks** the `tenant` label, writing `by(tenant)` will not reconstruct tenant identity: series missing `tenant` can still merge together. Fix missing labels at scrape/relabeling time, not solely in PromQL.

## 6. Creating Instance-Level and Job-Level Recording Rules Deliberately

### 6.1. Instance-Level Rule

```yaml
groups:
  - name: instance-throughput
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, environment, job, instance) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )
```

Output labels: `cluster`, `environment`, `job`, `instance`. The `status`, `method`, and `route` dimensions have been aggregated. Used for:

```promql
# Top 5 instances currently having the highest requests/s.
topk(
  5,
  instance:http_requests:rate5m{
    cluster="prod-a",
    job="checkout"
  }
)

# Requests/s per instance by cluster.
instance:http_requests:rate5m{cluster="prod-a"}
```

**Do not** use this rule for a `status`-breakdown error-rate dashboard if it already dropped `status`. You need a separate recorded series for errors or the raw metric to compute the numerator.

### 6.2. Job-Level Rule

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, environment, job) (
      rate(http_requests_total{
        job="checkout",
        environment="production"
      }[5m])
    )
```

Output labels: `cluster`, `environment`, `job`. Used for:

```promql
job:http_requests:rate5m{
  cluster="prod-a",
  environment="production",
  job="checkout"
}
```

If you want cluster-wide **job** totals:

```promql
sum by (cluster) (
  job:http_requests:rate5m{environment="production"}
)
```

These values are already requests/s rates, so summing rates across jobs gives total cluster throughput. However, if multiple jobs scrape **the same traffic stream** or the same request is counted at multiple layers, summing can double-count; confirm instrumentation relationships first.

### 6.3. When Should You Use `without`?

If the source has:

```text
cluster, environment, job, instance, method, status, route
```

then the job-level equivalent is:

```promql
sum without (instance, method, status, route) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

It preserves `cluster,environment,job` **and any other labels not listed in `without`**. That is the difference compared to `sum by(cluster,environment,job)`. If another component emits `service`, `namespace`, or `monitor`, evaluate whether they are dimensions worth keeping or need aggregating; otherwise, the recorded series may diverge from its level name.

## 7. Computing Ratios: Keep Matching Label Keys on Numerator and Denominator

An HTTP error ratio is computed as:

```text
error ratio = error request rate / total request rate
```

To yield **one ratio per job/cluster**, numerator and denominator must be aggregated over **the same label set**, with counts sharing the same workload definition.

### 7.1. Rule Chain with a Consistent Label Contract

```yaml
groups:
  - name: checkout-rates-and-ratio
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )

      - record: job:http_request_failures:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_requests_total{
              job="checkout",
              environment="production",
              status=~"5.."
            }[5m])
          )

      - record: job:http_request_failures_per_requests:ratio_rate5m
        expr: |
          (
            job:http_request_failures:rate5m
            or on (cluster, environment, job)
            0 * job:http_requests:rate5m
          )
          /
          on (cluster, environment, job)
          job:http_requests:rate5m
```

Meaning:

1. `job:http_requests:rate5m` keeps `cluster,environment,job` and computes **total requests/s**.
2. `job:http_request_failures:rate5m` keeps those exact labels, filtering only 5xx statuses to compute **errors/s**.
3. `or on(...) 0 * total` supplies a **0 numerator** for jobs that have a total rate but no error series in the window; without this step, jobs that have never emitted 5xx might lack a numerator series.
4. `/ on(...)` matches on the same label set; output is a **ratio between 0 and 1** under normal cases where numerator is a valid subset of denominator.

**Edge case to check:** if total rate equals 0, division can return `NaN` or a non-finite value; do not mark it "0% errors" when there is actually no traffic. Alerts can filter on total rate above a threshold before/after division as needed.

`status=~"5.."` is a regex matching **the entire label value** in PromQL, fitting three-character status codes like `500`, `503`. If the exporter uses `code` instead of `status`, adjust the selector accordingly.

### 7.2. Why Not Average Per-Instance Ratios?

Suppose in a window:

| Instance | Requests | Errors | Error ratio |
|---|---:|---:|---:|
| A | 10 | 1 | 10% |
| B | 990 | 10 | ≈1.01% |

Simple average of the two ratios:

```text
(10% + 1.01%) / 2 ≈ 5.51%
```

Yet the true **job-wide** error ratio is:

```text
(1 + 10) / (10 + 990) = 11/1000 = 1.1%
```

Therefore **do not** use:

```promql
# Wrong for this goal: averaging instance ratios is unweighted by request volume.
avg by (cluster, job) (
  instance:http_request_failures_per_requests:ratio_rate5m
)
```

when a job-level ratio is needed. **Sum numerators separately**, **sum denominators separately**, and then divide. This rule is especially critical when working with label-reduced recorded metrics.

### 7.3. Ratio Names Should State Both Sides

Per Prometheus convention, a ratio name should express **`numerator_per_denominator`** and the `ratio` operation:

```text
job:http_request_failures_per_requests:ratio_rate5m
```

A name like `job:failure_rate:mean5m` is ambiguous: "rate" can be read as errors/s rather than errors/requests; "mean5m" suggests averaging measured points. A clear name prevents confusion when rules are shared across many dashboards and alerts.

## 8. Mean Latency: Preserve Observation Counts and Units

Classic histograms have `_sum` and `_count`, both acting as Counters when observations are non-negative and instrumentation behaves accordingly. Mean latency from them is computed as **sum-duration rate / count rate**, not the average of instance means.

### 8.1. Record Sum Rate and Count Rate Separately

```yaml
groups:
  - name: checkout-mean-latency
    interval: 1m
    rules:
      - record: job:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_request_duration_seconds_sum{
              job="checkout"
            }[5m])
          )

      - record: job:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_request_duration_seconds_count{
              job="checkout"
            }[5m])
          )

      - record: job:http_request_duration_seconds:mean5m
        expr: |
          job:http_request_duration_seconds_sum:rate5m
          /
          on (cluster, environment, job)
          job:http_request_duration_seconds_count:rate5m
```

Both intermediate metrics share `cluster,environment,job`, so vector matching works properly if each label set has one series per side. The final metric:

```text
job:http_request_duration_seconds:mean5m{cluster="prod-a",job="checkout",...} 0.18
```

reads as **mean latency ≈ 0.18 seconds = 180 ms**.

**Note:** `_sum` in a histogram behaves like a Counter only when observed values are non-negative (latency in seconds is normally non-negative). For histograms containing negative observations, the sum can decrease and `rate(_sum)` loses Counter semantics; inspect the specific instrumentation.

### 8.2. Native Histogram: Keep Output Labels After `sum`

If `http_request_duration_seconds` is a **native counter histogram**:

```promql
histogram_avg(
  sum by (cluster, environment, job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

returns the **float mean** for each `(cluster,environment,job)` tuple. An appropriate recording rule:

```yaml
- record: job:http_request_duration_seconds:mean5m
  expr: |
    histogram_avg(
      sum by (cluster, environment, job) (
        rate(http_request_duration_seconds[5m])
      )
    )
```

**Do not** run both a classic rule and a native rule **simultaneously under the same name and label set** if they represent the same data and timestamp, as that can cause **output collisions** or double-counting. Pick the right pipeline or intentionally separate metric/label/record names during migration.

### 8.3. Downstream p95 Queries Differ from Mean

Mean is a **float** and retains no distribution shape. From `job:http_request_duration_seconds:mean5m`, you cannot derive the true **p95**.

If p95 is needed from a classic histogram, the recording rule must preserve **`le`** of the buckets in the intermediate series:

```yaml
- record: job:http_request_duration_seconds_bucket:rate5m
  expr: |
    sum by (cluster, environment, job, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
```

Then:

```promql
histogram_quantile(
  0.95,
  job:http_request_duration_seconds_bucket:rate5m
)
```

If the rule used `sum by(cluster,environment,job)` **dropping `le`**, the classic bucket distribution cannot be reconstructed from a single recorded float. This is a textbook example of how **a technical label can also be a mandatory label for downstream queries**.

For native histograms, buckets are stored inside the **histogram sample**, not in an `le` label; you can record `sum by(cluster,environment,job)(rate(native_histogram[5m]))` as a histogram if your Prometheus version supports it, then run `histogram_quantile` on that histogram sample.

## 9. Preserving Labels for Vector Matching with Metadata

A common use case: a recorded request rate by `service` needs to join with `service_owner_info` to display the owning `team`.

### 9.1. Both Sides Must Share a Real Identifier Key

Suppose the rate metric:

```text
service:http_requests:rate5m{
  cluster="prod-a",namespace="orders",service="checkout"
} 90
```

Metadata:

```text
service_owner_info{
  cluster="prod-a",namespace="orders",service="checkout",team="payments"
} 1
```

Label-enrichment query:

```promql
service:http_requests:rate5m
  * on (cluster, namespace, service) group_left(team)
service_owner_info
```

The right-hand side must be **unique per `(cluster,namespace,service)`**. `group_left(team)` pulls the `team` label from the "one" metadata side while the left-hand side keeps the labels identifying the rate series.

### 9.2. Mistake: The Recording Rule Dropped `namespace`

If the upstream rule is:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (cluster, service) (
      rate(http_requests_total[5m])
    )
```

then when calling:

```promql
service:http_requests:rate5m
  * on (cluster, namespace, service) group_left(team)
service_owner_info
```

the left-hand side **lacks `namespace`**, so it cannot match metadata per namespace. If two namespaces share `service="checkout"`, they were already **summed together** in the recording rule; you cannot "bring `namespace` back" after recording.

Correct design:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (cluster, namespace, service) (
      rate(http_requests_total[5m])
    )
```

**Precondition:** labels `cluster`, `namespace`, and `service` must actually exist on raw metrics; otherwise, specifying `by(namespace)` will not create proper namespace partitioning.

### 9.3. Another Mistake: Non-Unique Metadata Despite Preserving All Labels

```text
service_owner_info{cluster="prod-a",namespace="orders",service="checkout",team="payments",source="primary"} 1
service_owner_info{cluster="prod-a",namespace="orders",service="checkout",team="platform",source="legacy"} 1
```

With `group_left`, two series on the metadata side share `(cluster,namespace,service)` → **many-to-many / duplicate match group** error. Fix by selecting the authoritative owner source, e.g., `source="primary"` if confirmed as the canonical source, and verify:

```promql
count by (cluster, namespace, service) (
  service_owner_info{source="primary"}
) > 1
```

**Conclusion:** preserving enough labels on the recorded metric is a **necessary condition**, not a guarantee that the metadata side is unique.

### 9.4. If Joins Are Needed at Multiple Levels, Multiple Rules May Be Required

For example, a dashboard by `namespace,service`, yet an overall alert by `cluster,job`. Use **two distinct recorded metrics with different label contracts** instead of one metric that drops needed labels:

```promql
# Service level:
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)

# Job level:
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

The new metrics need **different level names**, following conventions and documentation on source metrics/units. Never reuse the same `record` name for two aggregation levels hoping labels will "distinguish them automatically".

## 10. Rule and Group `labels`: Adding, Overwriting, and Risks

In a rule file, Prometheus lets you declare labels at the **group level** and **rule level** to add or overwrite before storing results:

```yaml
groups:
  - name: checkout-production
    interval: 1m
    labels:
      environment: production
      source: recording_rule
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )
        labels:
          source: recording_rule_checkout
```

In this example:

1. `expr` produces series with `cluster` and `job` labels.
2. Group level adds `environment="production"` and `source="recording_rule"`.
3. Rule level overwrites `source` to `recording_rule_checkout`.
4. `record` sets metric name `job:http_requests:rate5m` on the output.

**Precedence rule:** if the same label key exists at both group and rule level, **rule level wins**. When a label also exists in the `expr` output, configured labels can **overwrite** the source value.

### 10.1. Stamping an Environment Label Can Be Valid, But Does Not Recover Lost Partitioning

If `expr` only reads production:

```promql
sum by (cluster, job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

then attaching `environment: production` at the rule/group level can document the output scope. However, if `expr` **already mixed production and staging**:

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

then adding:

```yaml
labels:
  environment: production
```

**does not fix the wrong formula**. The new series is still the **sum of both environments**, merely stamped as production, causing dashboards and alerts to draw false conclusions.

### 10.2. Overwriting a Key Label Can Cause Collisions

Suppose `expr` yields two series:

```text
{cluster="prod-a",job="checkout"} 70
{cluster="prod-b",job="checkout"} 55
```

If configured with:

```yaml
labels:
  cluster: prod-a
```

then both outputs can become **the same metric name and same label set**:

```text
job:http_requests:rate5m{cluster="prod-a",job="checkout"} ...
job:http_requests:rate5m{cluster="prod-a",job="checkout"} ...
```

This is a **collision**. Prometheus may report evaluation errors or append errors related to duplicate labelsets/samples; never use `labels` to force distinct series into one identity hoping the engine will sum them automatically.

To aggregate across clusters, change **`expr`** to aggregate properly and set the matching level name; do not overwrite `cluster` on multiple series to the same value.

### 10.3. A `team` Label Is Not a Universal Constant for All Services

A job-level rule attaching:

```yaml
labels:
  team: payments
```

is valid only if **every series produced by the rule** actually belongs to the payments team. If the output contains `checkout`, `billing`, and `shipping` with different owners, a hardcoded `team` corrupts metadata.

When ownership varies per service, join against uniquely keyed metadata in PromQL within `expr` **if** the data model is clear enough, or preserve `cluster,namespace,service` so downstream queries join properly later.

**Recording rule labels are static configuration data**, not a place that executes metadata lookups or alert annotation templates like `{{ $labels.team }}`. Avoid assuming they dynamically generate per-element values.

### 10.4. External Labels Do Not Replace Labels Stored in Local TSDB

Prometheus `external_labels` primarily identify the server/cluster when communicating with external systems like remote write/federation. Do not rely on them to guarantee that every series stored in **local TSDB** carries `cluster` for grouping in local PromQL.

If a recording rule needs to distinguish clusters **right on the local Prometheus**, check that the `cluster` label exists on input metrics, in target labels/relabeling config, or is scoped accurately at the rule level; do not assume external labels will always behave like regular query labels at every layer.

## 11. Result Labels and Cardinality Cost

One goal of recording rules is **reducing the cost of repeated queries**, yet recording rules themselves create **new time series written into TSDB**. That series count depends on the number of **label combinations remaining after `expr` and added labels**.

### 11.1. Estimating Series Count from Dimensions

Suppose:

| Dimension | Example value count |
|---|---:|
| `cluster` | 3 |
| `job` | 20 |
| `instance` per job | 10 |
| `method` | 5 |
| `status` | 6 |
| `route` | 100 |

If every combination existed, raw series could reach:

```text
3 × 20 × 10 × 5 × 6 × 100 = 1,800,000 series
```

This is a **hypothetical multiplicative upper bound**, not a guarantee that every system produces that exact count. If a recording rule keeps only `cluster,job`:

```text
3 × 20 = 60 series
```

If it keeps `cluster,job,instance`:

```text
3 × 20 × 10 = 600 series
```

Thus keeping only dimensions needed by downstream queries sharply cuts recorded series count, write rate, and query volume. Still, the rule must **read raw input data** to compute; emitting 60 output series does not turn reading 1.8 million series into zero cost.

### 11.2. Cardinality of a New Label Can Explode Unexpectedly

If an exporter suddenly adds a `request_id` label with a unique value per request, and a rule uses:

```promql
sum without (instance, route, method, status) (
  rate(http_requests_total[5m])
)
```

`request_id` **is not excluded**, so the rule still generates huge numbers of separate series. That is why `without` must go hand in hand with schema governance and watching for new labels.

In many systems, `by(cluster,environment,job)` keeps the output schema steadier. Conversely, forgetting `tenant` in `by` merges distinct tenants' data. **No syntax replaces understanding your data model.**

### 11.3. Observing Input and Output Series Counts with PromQL

```promql
# Number of raw series currently present for the job.
count(http_requests_total{job="checkout"})

# Number of series present in the rate instant vector.
count(rate(http_requests_total{job="checkout"}[5m]))

# Number of series created after job-level aggregation by cluster.
count(
  sum by (cluster, job) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)

# Number of recorded series currently present.
count(job:http_requests:rate5m{job="checkout"})
```

Compare **series counts and labels** between input and output at the same timestamp. A count of 0 vs. an empty vector must be distinguished: a scalar count or an instant vector having series somewhere do not mean the same thing.

### 11.4. Rule Group `limit` Is Not a Data Model Optimization

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    limit: 5000
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, job, instance) (
            rate(http_requests_total[5m])
          )
```

`limit` caps **how many series one recording rule is allowed to produce in a single evaluation**. If the limit is exceeded, Prometheus **drops all series generated by that rule in that evaluation** and reports an error; it does **not** select the 5,000 "most important" series. Do not set a low `limit` expecting the rule to throttle while still writing partial data.

`limit` is a **guardrail** to catch output explosions; proper optimization still relies on label choice, selector bounds, and sound rule structure.

## 12. Evaluation Order, Sample Timestamps, and Availability

### 12.1. Rule Group Interval vs. Query Window

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
rule_files:
  - /etc/prometheus/rules/*.yml
```

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total[5m])
          )
```

Suppose the target scrapes every 15 seconds and the rule group evaluates every minute:

- **15 seconds**: scrape cycle of raw Counters.
- **5 minutes**: length of the raw sample window inspected by `rate`.
- **1 minute**: nominal spacing between new **recorded samples**.
- **Grafana `step`**: query resolution requested by the dashboard; not necessarily 1 minute.

If a dashboard queries the recorded metric with `step=10s`, the engine may re-select the same most recent recorded sample across multiple evaluation timestamps; it does not rerun the rule every 10 seconds.

### 12.2. Two Rules in the Same Group Are Evaluated Sequentially

```yaml
groups:
  - name: staged-rates
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, job, instance) (
            rate(http_requests_total[5m])
          )

      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            instance:http_requests:rate5m
          )
```

Prometheus evaluates rules **in order within the same group at the same evaluation time**. The second rule consumes results written by the first rule. This avoids re-running `rate` over raw Counters for some chains.

**Do not** assume two different rule groups will evaluate in a specific dependency order just because one is written earlier in the file. If downstream needs upstream data in the same cycle, place them in the same group in explicit order, or design cadence/offsets independently to tolerate the race.

### 12.3. When Sources Lag, Rules Can Miss Recent Samples

If a remote write receiver or metrics pipeline has ingestion lag, a rule running "right now" may lack the newest raw samples. Rule groups support `query_offset` in Prometheus versions offering this feature:

```yaml
groups:
  - name: delayed-ingest-rates
    interval: 1m
    query_offset: 2m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total[5m])
          )
```

`query_offset` shifts group evaluation to a timestamp **further in the past** to increase the chance samples have fully arrived. Choose the offset based on **actual measured ingestion lag**, not arbitrarily; it shifts the point in time that the rule sees.

### 12.4. A Missed Rule Evaluation Is Not 0

If a rule group does not finish before its next scheduled evaluation, the next evaluation may be **skipped**. The recorded series then shows gaps on charts. Prometheus exposes metrics like `rule_group_iterations_missed_total` to monitor missed group iterations; use selectors/labels matching your running version.

Never fill `0` and claim "request rate dropped to 0" when the recording rule **failed to evaluate**. Distinguish **missing recorded samples**, **absent raw Counter data**, and **an actual 0 request rate**.

### 12.5. Recording Rules Cannot Fix Counter Resets Through Naming

Wrong:

```yaml
- record: job:http_requests:rate5m
  expr: |
    rate(
      sum by (cluster, job) (http_requests_total)[5m:]
    )
```

Here raw Counters are summed first and rated afterward; if one instance resets while another rises, the reset can be masked or misinterpreted. Subquery syntax may be valid, yet **the computation violates Counter semantics**.

Right:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, job) (
      rate(http_requests_total[5m])
    )
```

`rate` first, `sum` second. The name recording the result **is not** mathematical proof of correctness; execution order inside `expr` decides.

## 13. Testing: Names, Labels, Values, and Series Counts

### 13.1. Syntax Checking with `promtool`

After preparing a real rules file, check:

```bash
promtool check rules /etc/prometheus/rules/checkout-recording.yml
```

`promtool check rules` catches YAML/PromQL errors and structural issues statically. A **PASS** result only proves syntax and structure are valid; it **does not** prove the name follows conventions, labels fit downstream queries, or ratio/mean math matches business logic.

Prometheus usually loads rule files via:

```yaml
# prometheus.yml: illustrative configuration.
rule_files:
  - /etc/prometheus/rules/*.yml
```

When deploying, verify file glob matching, read permissions, container paths, and reload mechanism. Prometheus applies rule updates only when files are valid; check **Status → Rules**, the **Rules** page, or `/api/v1/rules` depending on UI/version.

### 13.2. Comparing Direct Output Against the Source Expression

Suppose the recording rule:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, environment, job) (
      rate(http_requests_total[5m])
    )
```

In Prometheus Expression Browser or the instant query API:

```promql
# Source query:
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)

# Recorded query:
job:http_requests:rate5m
```

Choose **the same evaluation timestamp** and account for delay between raw scraping and rule evaluation. Do not expect both values to be **exact matches** if the source query is evaluated at a different time (e.g., tens of seconds after the last rule run) or if raw samples changed.

Check every series by full label set `cluster,environment,job`; never compare results merely by output line order.

### 13.3. Checking the Label Contract with Count Queries

```promql
# Count job-level recorded series per cluster/environment.
count by (cluster, environment) (
  job:http_requests:rate5m
)

# Find job keys having more series than expected.
count by (cluster, environment, job) (
  job:http_requests:rate5m
) > 1

# Find series still carrying the instance label, even though the rule is named job-level.
job:http_requests:rate5m{instance=~".+"}

# Check for series missing cluster or with empty cluster.
job:http_requests:rate5m{cluster=""}
```

`count by(cluster,environment,job)(recorded)>1` is a useful check, though it normally **cannot** happen for a single metric name + exact three-label set because TSDB cannot store two series with the same metric name and identical full label set. It catches cases where **the recorded metric still carries extra labels** (such as `route`/`instance`), causing multiple series to collide on the **logical key**, not TSDB identity.

If the same metric name is emitted by two different recording rules with identical final label sets, that is a **duplicate output/collision** risk at write time, not something detectable by "counting two series with the exact same name and labels" post-ingestion.

### 13.4. Verifying Labels Needed for Vector Matching

If downstream plans to join:

```promql
job:http_requests:rate5m
  * on (cluster, job) group_left(team)
service_owner_info
```

then before going to production, check:

```promql
# Each key on the "one" side must have at most one metadata series.
count by (cluster, job) (service_owner_info) > 1

# Which recorded series lack corresponding metadata?
job:http_requests:rate5m
  unless on (cluster, job)
service_owner_info
```

Adjust these queries to match the **true entity key** (`namespace`, `service`, or `tenant` may be needed), not merely because the metric name contains `job`.

### 13.5. Unit Testing with `promtool test rules`

Prometheus supports testing rules with synthetic data and verifying outputs at an evaluation timestamp. The example below consists of **two sample configs for learners to create in a lab**, not files written into the repository during this lesson.

**Illustrative file `recording-example.yml`:**

```yaml
groups:
  - name: queue-aggregation
    interval: 1m
    rules:
      - record: job:queue_depth:sum
        expr: |
          sum by (cluster, job) (example_queue_depth)
```

**Illustrative file `recording-test.yml`:**

```yaml
rule_files:
  - recording-example.yml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'example_queue_depth{cluster="prod-a",job="checkout",instance="a"}'
        values: '2 3 4'
      - series: 'example_queue_depth{cluster="prod-a",job="checkout",instance="b"}'
        values: '5 6 7'
    promql_expr_test:
      - expr: job:queue_depth:sum
        eval_time: 1m
        exp_samples:
          - labels: 'job:queue_depth:sum{cluster="prod-a",job="checkout"}'
            value: 9
```

Run in a directory containing **both files**:

```bash
promtool test rules recording-test.yml
```

At minute 1, `instance=a` has value 3 and `instance=b` has value 6. The recording rule aggregates them to **9** and output retains only `cluster`, `job`. The unit test checks **both value and resulting labels**, catching accidental edits that alter the label contract.

If testing Counter rates, provide enough sample points across the window and remember `rate` applies extrapolation; avoid calculating expected values by raw subtraction if timestamps/intervals are uneven.

### 13.6. Post-Deployment Checks

Once the rule is active, verify:

1. The rules list shows the new rule with **healthy** status and no evaluation errors.
2. The recorded metric appears in instant queries with **exact expected label keys**, neither accidentally missing `cluster` nor carrying high-cardinality labels.
3. Values align with the source expression at appropriate timestamps; `rate` is not applied again to a precomputed rate series.
4. Data arrives close to present without unusual gaps from missed group iterations.
5. Downstream Grafana panels and alerting rules still yield valid results.
6. Recorded series counts and write rates fit within the capacity plan.

## 14. Common Pitfalls and Troubleshooting Table

| Symptom | Cause | How to inspect/fix |
|---|---|---|
| Recorded metric named `*_total` yet values are requests/s | Used raw Counter naming for a `rate` result | Follow convention: drop `_total` and use `rate5m` |
| Dashboard filtering `cluster` shows no data | `sum by(job)` dropped `cluster` | Keep `cluster` in `expr`; dropped labels cannot be filtered |
| Production/staging summed together | `environment` was not preserved in grouping | Filter environment and keep proper scope labels |
| Rule named job-level yet output has multiple series per job | `without` did not exclude route/instance or new label added | Use `count by(...)>1`; inspect actual labels |
| Job-level error ratio differs from total errors/total requests | Averaged instance ratios | Sum numerator and denominator separately before dividing |
| Mean latency computed too low or too high | Averaged replica means with unequal traffic | Sum `_sum` and `_count` by the same group then divide |
| `histogram_quantile` cannot use recorded classic buckets | Rule dropped `le` | Keep `le` when recording classic bucket rates |
| Vector matching returns empty | Rule dropped `namespace`/`service`/`cluster` needed for join key | Redesign label contract, keep keys from the start |
| Vector matching N:M error after adopting recorded metric | Output has leftover labels or metadata side has multiple series per key | Count `count by(match_labels)>1` on both sides |
| Wrong `team` label on every series | Static group label applied across multiple teams | Remove wrong label, use proper metadata source |
| Metric turns into two series with same identity | Two rules/sources emit same name and final labels, or label override collides | Rename rule/scope, fix grouping and ownership |
| After deploy, some jobs vanish from results | Group `limit` exceeded or rule evaluation errored | Check Status/Rules, `rule_group_iterations_missed_total`, and logs |
| Recorded metric stops updating even though raw exists | Rule group skipped when running slowly | Check evaluation duration, query cost, interval |
| Too many series written | Rule keeps `route`, `user_id`, `request_id` in recorded output | Drop unneeded dimensions, improve instrumentation |
| `rate(recorded_rate[5m])` produces strange charts | Applied rate twice to an already Gauge-like rate series | Query recorded rate directly or use proper aggregation |
| Grafana has fewer points than expected `step` | Rule evaluates at longer interval than dashboard step or lost samples | Compare recorded sample timestamps and lookback |
| `sum by(job)` returns an accurate sum for the wrong service | `job` is reused across multiple clusters or tenants | Add proper scope labels and verify data model |
| One metric name used for multiple aggregation levels | Name does not encode level or inconsistent label contract | Create level-specific series with distinct names |

## 15. A Recording Rule Design and Review Workflow

### Step 1 — Write the Downstream Question in Business Terms

For example: "The dashboard must show requests/second per service in each cluster, allow filtering production, and alerts must compute 5xx ratio per service." That is a stronger constraint than "we want a fast rate".

### Step 2 — Document Granularity and Key Labels

Example:

```text
Entity: one job in one cluster and environment
Required output labels: cluster, environment, job
Optional labels: none
Discarded labels: instance, method, status, route
Recorded sample: requests/second from rate(counter[5m])
```

If downstream needs `namespace`, add it to the contract **before** creating the rule. If a metric lacks labels needed to satisfy the contract, fix upstream or pick a different calculation.

### Step 3 — Pick a Name Matching the Contract

```text
level:      job
metric:     http_requests    (from http_requests_total after rate)
operations: rate5m
=> job:http_requests:rate5m
```

### Step 4 — Write `expr` and Verify Arithmetic

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

Ask yourself:

- Should `job` or `environment` be filtered?
- Is `rate` computed **before `sum`**?
- Do summed jobs/counters measure the same workload or overlap?
- Are preserved labels genuinely present on the raw time series?

### Step 5 — Check Uniqueness and Dimensionality

```promql
count by (cluster, environment, job) (
  sum by (cluster, environment, job) (
    rate(http_requests_total[5m])
  )
)
```

Normally each output label set has a count of **1** when data is present. If an upstream aggregation leaves other dimensions intact, counting by the contract keys at the end detects multiple series sharing the same logical key.

### Step 6 — Preview Downstream Queries

```promql
# Use recorded metric directly:
job:http_requests:rate5m{cluster="prod-a",job="checkout"}

# Sum within a cluster:
sum by (cluster) (
  job:http_requests:rate5m{environment="production"}
)

# Join metadata when key matches and RHS is unique:
job:http_requests:rate5m
  * on (cluster, job) group_left(team)
service_owner_info
```

Whether a `group_left` query is valid also depends on the right-hand-side metadata; run `count by(cluster,job)(service_owner_info)>1` before declaring it safe.

### Step 7 — Review Name and Label Changes Like API Changes

Changing:

```text
job:http_requests:rate5m{cluster,environment,job}
```

to:

```text
job:http_requests:rate5m{job}
```

is not just "tidying up labels": you have **changed grouping semantics and the data contract**. That can be a breaking change for dashboards, alerting rules, metadata joins, or rule chains.

A migration process should include:

1. Inventorying consumers using the old recorded metric.
2. Creating the new metric with a **new name** or intentional scope if both definitions must run side by side.
3. Testing both values, labels, and uniqueness; never create two rules with the same name/output labels.
4. Updating dashboards/alerts and observing in parallel in a test environment.
5. Retiring the old rule only after consumers have switched and retention/recorded history implications are understood.

## 16. Practice Exercises with Solutions

### 16.1. Exercise 1 — Naming After Counter `rate`

Raw Counter:

```text
http_requests_total{cluster="prod-a",job="checkout",instance="api-1"} ...
```

The rule should record requests/second per `job`, over a 5-minute window, preserving `cluster`. Propose `record` and `expr`.

**Solution:**

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, job) (
      rate(http_requests_total[5m])
    )
```

`_total` is dropped from the recorded metric name because this is a **rate**, not a cumulative Counter. `cluster,job` are kept so two same-named jobs in two clusters are not merged.

### 16.2. Exercise 2 — What Does `sum by(job)` Drop?

Input has:

```text
{cluster,environment,job,instance,method,status,route}
```

What labels remain in the output of:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

**Solution:** only **`job`**. The other labels were aggregated away and lost. If raw data from multiple clusters or environments shares the same job, values may have been summed together and cannot be split back via selectors later.

### 16.3. Exercise 3 — Fix to Keep `cluster` and `environment`

Building on Exercise 2, downstream needs to query:

```promql
job:http_requests:rate5m{
  cluster="prod-a",
  environment="production",
  job="checkout"
}
```

Fix `expr`.

**Solution:**

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

This is a three-label output contract. These labels must exist with accurate values on the raw series.

### 16.4. Exercise 4 — What Does `without` Keep?

Input has `cluster,environment,job,instance,method,status,route`. Query:

```promql
sum without (instance, method, status, route) (
  rate(http_requests_total[5m])
)
```

Which labels remain?

**Solution:** `cluster`, `environment`, and `job`. Unlike `sum by(...)`, if the exporter adds a `service` label in the future, it will also be **kept** unless added to the `without` list.

### 16.5. Exercise 5 — Recording Rule Named "job" Still Retaining `instance`

A rule:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum without (method, status, route) (
      rate(http_requests_total[5m])
    )
```

with input having `instance`. What is the problem?

**Solution:** `instance` remains in the output. The rule has not actually aggregated to job level, so the `job:...` name is misleading. If you want one series per `cluster,environment,job`, use `sum by(cluster,environment,job)` or `sum without(instance,method,status,route)` once remaining labels are known.

### 16.6. Exercise 6 — Error Ratio and Traffic Weighting

Instance A has 10 requests, 1 error. Instance B has 990 requests, 10 errors. Compute the **job-wide** error ratio; should you average the two instance ratios?

**Solution:** total errors = 11, total requests = 1000, ratio is **1.1%**. The average of 10% and ~1.01% is **~5.51%**, wrong for the goal because the two instances have very different traffic volumes.

Principled PromQL:

```promql
sum by (cluster, job) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on (cluster, job)
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

When there is no error series, the numerator may be absent; in production, design how to represent 0 and handle denominator=0.

### 16.7. Exercise 7 — Metric Already a Rate

Given recorded metric `job:http_requests:rate5m`. Should you call:

```promql
rate(job:http_requests:rate5m[5m])
```

to view requests/second?

**Solution:** no. The series is already **rate/second**. Applying `rate` again computes the rate of change of a rate value and misapplies Counter semantics. Query `job:http_requests:rate5m` directly or compute an appropriate aggregation over it.

### 16.8. Exercise 8 — What Does Overwriting `cluster` Do?

`expr` produces:

```text
{cluster="prod-a",job="checkout"} 70
{cluster="prod-b",job="checkout"} 55
```

Group labels:

```yaml
labels:
  cluster: prod-a
```

**Solution:** both outputs get assigned `cluster="prod-a"`, becoming **the same metric name and label set**, causing a collision. Data from `prod-b` is also mislabeled. Do not use label overrides to aggregate; design `expr` properly or keep the original cluster.

### 16.9. Exercise 9 — Label Precedence Order

Group declares:

```yaml
labels:
  source: common
```

Rule declares:

```yaml
labels:
  source: checkout_rules
```

What is the final value of `source`?

**Solution:** `source="checkout_rules"` because rule-level labels **take precedence over** group-level labels for the same key.

### 16.10. Exercise 10 — Keep `le` for Classic Histograms

Rule:

```yaml
- record: job:http_request_duration_seconds_bucket:rate5m
  expr: |
    sum by (job) (
      rate(http_request_duration_seconds_bucket[5m])
    )
```

Why can a downstream query `histogram_quantile(0.95, recorded_metric)` fail or give wrong results?

**Solution:** classic histograms require the **`le`** label to know bucket boundaries. The rule dropped `le` and summed all bucket values into a single float per job. Fix with `sum by (cluster, job, le)` (preserving any needed scope labels as well).

### 16.11. Exercise 11 — Choosing Metadata Join Keys

The recorded metric keeps `cluster`, `namespace`, `service`; the owner metric also has those three labels plus `team`. Write a join to enrich `team`, assuming each service has only **one owner record**.

**Solution:**

```promql
service:http_requests:rate5m
  * on (cluster, namespace, service) group_left(team)
service_owner_info
```

The right-hand side must be unique:

```promql
count by (cluster, namespace, service) (
  service_owner_info
) > 1
```

If duplicates exist, clean up metadata; `group_left` does not allow N:M joins.

### 16.12. Exercise 12 — Missing Metadata After Recording

Some services have a recorded rate but do not show up when joining owner metadata. Which query finds those services?

**Solution:**

```promql
service:http_requests:rate5m
  unless on (cluster, namespace, service)
service_owner_info
```

`unless` keeps left-side series **without a match** on the right side. Do not assume they have a 0 request rate; metadata may simply be missing or labels mismatched.

### 16.13. Exercise 13 — `limit: 200` on a Rule Producing 250 Output Series

What happens when group `limit` is 200 and a recording rule produces 250 series on an evaluation?

**Solution:** Prometheus **drops all 250 output series of the rule for that evaluation** and reports a limit error; it does not arbitrarily retain 200 series. `limit` is a safety guardrail, not a `topk` operator.

### 16.14. Exercise 14 — Division by Zero in Ratio

A job has zero requests over a 5-minute interval; numerator and denominator are both 0 or one side is absent. Can you unconditionally report a 0% error rate?

**Solution:** no. `0/0` is undefined; absence or NaN does not equate to "0% errors" or "100% success". Define an SLO policy for zero-traffic windows and combine minimum request volume conditions where appropriate.

### 16.15. Exercise 15 — Choosing Recording Level for an Instance Dashboard

A panel needs Top 5 instances by request rate, yet the recorded metric has only `cluster,job`. Can you run `topk by(instance)` on it to recover instances?

**Solution:** no. The `instance` label and per-instance request breakdown were aggregated away. Create an instance-level rule keeping `cluster,job,instance`, such as `instance:http_requests:rate5m`, and apply `topk` to that result.

### 16.16. Exercise 16 — Comparing Source Query and Recording Rule

`expr` uses `rate(metric_total[5m])`, and the rule evaluates at 12:00. A learner runs the same expression directly at 12:00:45 and sees a different number. Can we conclude the rule computed wrongly?

**Solution:** not necessarily. Two different evaluation timestamps mean different `[5m]` windows, and new raw samples may have entered TSDB. Compare at the same timestamp (e.g., instant query with `time` matching the rule's write timestamp) against the same data source.

### 16.17. Exercise 17 — What Unit for `rate(process_cpu_seconds_total[5m])`?

What quantity does `rate(process_cpu_seconds_total[5m])` return, and how should it be named at instance level?

**Solution:** the unit is **CPU seconds/second**, commonly interpreted as equivalent active CPU cores. Suggested name: `instance:process_cpu_seconds:rate5m`. If the raw metric still has `cpu` and `mode` labels, choose an aggregation matching the CPU usage question; do not blindly sum `idle` and `busy` and call it CPU utilization.

### 16.18. Exercise 18 — Unit Testing Output Labels

Two input Gauges:

```text
example_queue_depth{cluster="prod-a",job="checkout",instance="a"} 3
example_queue_depth{cluster="prod-a",job="checkout",instance="b"} 6
```

Rule:

```promql
sum by (cluster, job) (example_queue_depth)
```

Expected output?

**Solution:** one series with value **9**, carrying only `cluster="prod-a"` and `job="checkout"` (with the new metric name specified by `record`). The `instance` label is aggregated away. The `promtool test rules` example in Section 13.5 can verify this.

### 16.19. Exercise 19 — Keep Technical Labels Without Keeping All Labels

Classic histogram `http_request_duration_seconds_bucket` has `cluster,job,instance,route,le`. Downstream wants p95 **per job/cluster**, without needing route. Choose output labels.

**Solution:** keep **`cluster,job,le`** in recorded bucket rates; aggregate away `instance` and `route`:

```promql
sum by (cluster, job, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

Then `histogram_quantile(0.95, recorded_bucket_rate)` returns p95 by cluster/job. The `le` label is an essential technical dimension for **classic histograms**; if the source is a **native histogram**, a different aggregation approach is needed.

### 16.20. Exercise 20 — Is Changing the Label Contract a Breaking Change?

Old version recorded:

```text
job:http_requests:rate5m{cluster,environment,job}
```

New version keeps only:

```text
job:http_requests:rate5m{job}
```

Is this purely a cosmetic change?

**Solution:** **no**. This is a change in aggregation semantics, loses cluster/environment filtering, can mix data, and breaks alerts/joins. Review consumers, test, use a new name or proper migration plan. Never treat this as a "harmless" rename.

### 16.21. Lab on Prometheus/Grafana

1. Pick a real Counter (e.g., `http_requests_total`) and inspect all its labels with an instant query.
2. List the **mandatory labels to preserve** for the planned dashboards/alerts.
3. Compare `sum by(...)` and `sum without(...)` on the same input; use `count(...)` and `count by(...)` to observe series counts.
4. Design one instance-level rule and one job-level rule, named per `level:metric:operations`.
5. Use `promtool check rules` to validate the syntax of the sample lab file.
6. Write `promtool test rules` with two input series sharing `job` with different `instance`; verify output labels and values.
7. Deploy in a test environment, inspect the Rules page, and query the recorded metric.
8. Create a Grafana panel by `cluster,environment,job` and an alert using a ratio of **separately aggregated numerator/denominator**.
9. Test joining with a uniquely keyed `*_info` metric, using `unless` to find unmatched items.
10. Observe recorded series count and rule cadence; confirm no unexpected cardinality growth.

**Completion criteria:** learners can verbally describe the **recorded metric's quantity, unit, window, aggregation level, retained labels, aggregated-away labels, and valid downstream queries**, and verify them with a unit test or PromQL validation.

## 17. Review Checklist Before Accepting a Recording Rule

- [ ] Name follows a consistent convention, preferring `level:metric:operations`.
- [ ] `level` matches the actual output label granularity; do not use job-level naming for data still at instance detail without clear reason.
- [ ] For Counter `rate`/`irate`, do not mislead users into treating output as a raw `_total` metric.
- [ ] `operations` states window `5m`/`1h` and actual operation clearly, avoiding `/s` vs `/min` unit confusion.
- [ ] Correct **entity** identified: instance, job, service, namespace, cluster, or tenant.
- [ ] **Mandatory labels** agreed upon for dashboards, alerts, joins, and data partitioning.
- [ ] Inspected every output label after `sum by` or `sum without`, not just the metric name.
- [ ] Does not accidentally merge production/staging, different clusters, or tenants.
- [ ] If vector matching is needed, recorded metric keeps the **exact match key**, and the "one" side of joins is unique.
- [ ] If classic histogram quantiles are needed, rule preserves `le`; if native, histogram sample storage is understood.
- [ ] If error ratio/mean is needed, **numerator and denominator are computed separately**, not averaging ratios/means across unequally weighted groups.
- [ ] For Counters, `rate` precedes `sum` so resets are not masked.
- [ ] Rule-level/group-level `labels` do not overwrite identifying labels or attach wrong metadata.
- [ ] No two rules/sources produce the same record name + final labels in the same evaluation cycle.
- [ ] Estimated **recorded series count** and query performance; do not rely on `limit` to arbitrarily truncate series.
- [ ] `[5m]` window, group `interval`, and Grafana `step` are clearly distinguished.
- [ ] Syntax checked with `promtool check rules`, and tests created for both values and labels with `promtool test rules` where possible.
- [ ] Compared outputs against the source expression at matching timestamps and inspected rule group health.
- [ ] If changing names/labels, a migration plan exists for consumers and history.

## 18. Core Takeaways

**A recording rule turns a PromQL expression into a new metric with its own identity and label contract.** Once aggregated and stored, dropped labels and lost granularity **cannot be reconstructed via downstream queries**.

Three mandatory questions before recording:

1. **What does the name accurately state?** `level:metric:operations` reads as "aggregation level – source metric – operation applied", e.g., `job:http_requests:rate5m`.
2. **What does the result retain?** `sum by` keeps only listed labels; `sum without` drops listed labels and retains all others. Choose based on the label contract and data model.
3. **What is still needed downstream?** Filtering dashboards by `cluster`, alerting by `job`, vector matching by `namespace/service`, or percentiles via `le` all require those dimensions **at recording time**.

Optimizing recording rules **does not mean stripping as many labels as possible**; the goal is **reducing repeated computation cost** while retaining essential dimensions for accurate math and system troubleshooting.

## 19. Reference Documentation

- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): `level:metric:operations` convention, operations order, naming rates/ratios/means, and why `without` is preferred when aggregating.
- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): structure of `groups`, `record`, `expr`, `labels`, `interval`, `limit`, `query_offset`, rule loading, and syntax validation.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules` syntax, `input_series`, `promql_expr_test`, `exp_samples`, and evaluation timestamps.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`/`without`, `on`/`group_left` vector matching, `and`/`unless` set operations.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, and Counter/histogram operations.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): valid metric naming, measurement units, labels, and high-cardinality risks.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series identity by metric name and label set, meaning of `:` in recording rules.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant queries, range queries, and rule inspection endpoints.
