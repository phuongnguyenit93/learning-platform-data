# Per-instance metrics vs. service-wide aggregation

One slow replica does not mean the entire service shares the same latency. Conversely, a healthy-looking service-wide chart can hide one replica absorbing an excessive share of errors. When operating Spring Boot applications with Actuator and Prometheus, you need both an instance view for diagnostics and a service view for assessing user impact.

Switching between the two views is not just dropping the `instance` label. Aggregation must fit the metric type: counters need increases computed first, averages need traffic weighting, percentiles need mergeable distributions, and gauges must make business sense when summed. This lesson covers choosing scopes and formulas so charts answer the right questions.

## 1. Instance and service are two distinct scopes

An **instance** is a single scraped application unit, typically corresponding to a process, container, or pod. Prometheus's `instance` label usually derives from the target and can be altered by relabeling. It is not guaranteed to match a pod name or a fixed business ID.

A **service** is the group of instances performing one shared function you want to evaluate together. This scope must be defined via labels and deployment conventions. No `sum` automatically knows which targets belong to the same service.

Example:

```text
Service orders-api, environment prod, cluster cluster-a
    |
    +--> instance 10.0.1.11:8080
    +--> instance 10.0.1.12:8080
    +--> instance 10.0.1.13:8080
```

Two typical questions:

- **Per-instance:** which replica has high error rates, deep queues, or divergent processing durations?
- **Service-wide:** what error ratio and latency distribution are users experiencing across all replicas in the selected scope?

If `orders-api` runs in both prod and staging, summing both environments merely because they share a service name rarely answers operational questions accurately. Likewise, multiple clusters or regions may need to be kept separate or merged intentionally.

## 2. Define a label contract before writing queries

A label contract might include:

| Label | Intended meaning |
|---|---|
| `service` | Logical service name, such as `orders-api`. |
| `environment` | Environment such as `prod` or `staging`. |
| `cluster` | Deployment cluster. |
| `instance` | Specific scraped application target. |
| `uri` | Request route template. |
| `method` | HTTP method. |
| `status` | HTTP status code. |

These names are illustrative conventions. Real systems may use `application`, `namespace`, `pod`, or another schema. Always inspect actual series in Prometheus instead of guessing from application names.

Spring Boot can attach common tags to meters, for example:

```yaml
spring:
  application:
    name: orders-api

management:
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

Labels like `cluster` or `namespace` may also be attached by the collection system. Assign clear ownership for each label so the app and service discovery do not emit conflicting meanings under one label name.

`job` is a Prometheus scrape configuration group, not automatically a service name. One job may scrape multiple services, or one service may span multiple jobs. Check collection design so you neither miss nor double-count data.

Queries below assume services carry `service`, `environment`, and `cluster` labels, scoped to `orders-api`, `prod`, and `cluster-a`.

## 3. `by` and `without` control which dimensions stay

Example of an HTTP timer counter with multiple labels:

```text
http_server_requests_seconds_count{
  service="orders-api",
  environment="prod",
  cluster="cluster-a",
  instance="10.0.1.11:8080",
  uri="/orders/{id}",
  method="GET",
  status="200"
}
```

### Use `by` to state desired output dimensions explicitly

```promql
sum by (service, environment, cluster, instance) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

Output produces one series per instance inside the selected scope. Labels like `uri`, `method`, and `status` are aggregated away.

Dropping `instance` from the keep-list yields the service view:

```promql
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

The result is requests/second across all instances sharing that `service`, `environment`, and `cluster` triplet.

### Use `without` when preserving all remaining dimensions

```promql
sum without (instance) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

This query aggregates solely along the `instance` dimension. If data still carries `pod`, `uri`, `method`, `status`, or deployment labels, those remain intact. It may not produce a single service-wide series.

Specifically, if `pod` also distinguishes replicas, dropping only `instance` does not truly aggregate replicas. For stable dashboards, `by` usually makes preserved dimensions explicit. `without` fits when you intentionally want to keep remaining dimensions and know the label schema well.

## 4. Counters: compute `rate` per series before aggregating

### 4.1. Why not sum cumulative snapshots for throughput?

An instance running for three days may hold a huge count, while a brand-new replica starts small. Summing raw counters describes cumulative totals across selected series, not current requests per second.

To evaluate traffic over five minutes, use `rate(...[5m])`. To estimate requests over an interval, use `increase(...)` appropriately.

### 4.2. Why does order matter?

Each instance can restart independently. Instance A's counter may reset while B keeps climbing. Prometheus needs to inspect each series individually to detect resets before aggregating.

Correct pattern for service throughput:

```text
Per-series counter
       |
       v
Windowed rate per series
       |
       v
sum over service scope
```

Do not build a pre-summed snapshot series via a recording rule and then run `rate` over that sum expecting it to always handle per-instance restarts properly. Pre-summing can mask or distort individual reset signals.

### 4.3. Requests per route across the whole service

```promql
sum by (service, environment, cluster, uri, method) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

This query preserves route and method while merging instances and statuses. If you need successes separated from errors, preserve or filter the status dimension intentionally. A small change to the grouping label list can alter the dashboard's question substantially.

## 5. Service-wide averages must be weighted

Consider the same time interval:

| Instance | Requests | Average latency |
|---|---:|---:|
| A | 1,000 | 100 ms |
| B | 10 | 2,000 ms |

Averaging the two averages gives:

```text
(100 + 2,000) / 2 = 1,050 ms
```

Yet this gives an instance serving 10 requests equal weight with an instance serving 1,000 requests. The average across the service's request set must be:

```text
(1,000 × 100 + 10 × 2,000) / (1,000 + 10)
≈ 118.8 ms
```

With cumulative Prometheus timers, divide total duration increase rate by total observation count rate:

```promql
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_sum{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
/
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

The result is in seconds for this timer family. Multiply by 1,000 or set panel display units if milliseconds are desired.

Both sides must share identical scope and preserved dimensions. For per-route averages, add `uri` and `method` to both `sum by` clauses. If considering only successful requests, the success filter must appear in both numerator and denominator.

An average of averages can still answer a different question, such as "arithmetic mean of per-replica average latencies." Label it accurately as that question; never call it the average latency of all requests.

## 6. Error ratios must also aggregate numerator and denominator

Example:

| Instance | Total requests | Error requests | Error ratio |
|---|---:|---:|---:|
| A | 1,000 | 10 | 1% |
| B | 10 | 5 | 50% |

Averaging the two ratios yields 25.5%, whereas the service-wide error ratio is:

```text
(10 + 5) / (1,000 + 10)
= 15 / 1,010
≈ 1.49%
```

Illustrative query:

```promql
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a",
    status=~"5.."
  }[5m])
)
/
sum by (service, environment, cluster) (
  rate(http_server_requests_seconds_count{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }[5m])
)
```

The result is a ratio in `[0,1]` when valid series and non-zero denominators exist. Multiply by 100 or pick an appropriate percentage unit in the dashboard.

Two cases need deliberate handling:

- No requests in window: denominator is 0 or missing, so ratio no longer represents real traffic.
- No matching error series yet: numerator may be missing rather than returning a 0 sample.

Never blindly replace all missing data with 0. If you want to render zero errors while successful traffic exists, fill zeros aligned with the denominator's labels alongside collection health checks. "Zero errors recorded" is different from "metrics failed to collect."

The 1.49% service view still does not tell the whole story: replica B suffers 50% errors and may need targeted debugging. Keep per-instance panels alongside service totals.

## 7. Percentiles: never average per-instance p95s

Each replica's p95 is a threshold from its own local distribution. Those thresholds do not hold enough information to compute p95 of the combined request set, even if each replica's request count is known.

None of the following yields a service p95:

```text
avg(per-instance p95)
request-count-weighted average of per-instance p95
sum(per-instance p95)
```

`max(per-instance p95)` can help spot the replica with the worst p95, yet it is still not the service-wide p95.

### Aggregate histograms before computing percentiles

If applications export classic histograms with matching quantity, units, and compatible boundaries, sum buckets by `le` first:

```promql
histogram_quantile(
  0.95,
  sum by (service, environment, cluster, le) (
    rate(http_server_requests_seconds_bucket{
      service="orders-api",
      environment="prod",
      cluster="cluster-a"
    }[5m])
  )
)
```

For per-route p95 across the service:

```promql
histogram_quantile(
  0.95,
  sum by (service, environment, cluster, uri, method, le) (
    rate(http_server_requests_seconds_bucket{
      service="orders-api",
      environment="prod",
      cluster="cluster-a"
    }[5m])
  )
)
```

Keeping `le` is mandatory for classic histograms. These examples are not universal query templates for every histogram type; native histograms or backend-specific distributions require matching handling.

During rollouts, avoid mixing incompatible bucket boundaries across aggregated replicas. Buckets must represent identical thresholds over the same observation semantics for sums to be meaningful.

## 8. Gauges: whether summing makes sense depends on the quantity

There is no rule that "for gauges, always take `avg`" across every metric.

### 8.1. Gauges are summable when each instance owns a disjoint slice

If each worker owns an independent local queue, summing `worker_queue_depth` across workers represents total queued tasks:

```promql
sum by (service, environment, cluster) (
  worker_queue_depth{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }
)
```

The prerequisite is that each queue is counted once and gauges share the same unit. If every replica reads and exports the same shared external queue, summing duplicates of that value double-counts it. Data ownership matters as much as metric type.

### 8.2. Ratio gauges usually cannot be summed arbitrarily

CPU utilization or memory percentage does not make sense summed across instances. Two replicas each at 50% do not mean the service uses 100% of unified capacity.

For shared utilization ratios, aggregate used resource and total capacity on a common basis, then divide. Averaging ratios only works under narrow assumptions like equal capacity and consistent measurement. When instances have differing quotas or sizes, weight properly.

Similarly, a pool reporting undefined or unbounded capacity should not be summed like normal finite capacity. Check the metric contract before building service-level ratios.

### 8.3. Max across instances shows the extreme view

```promql
max by (service, environment, cluster) (
  worker_queue_depth{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }
)
```

This query returns the deepest local queue, helpful for spotting skewed load distribution. It is not the service's total queue depth.

For timer-exported max gauges, `max` across instances picks the largest currently retained max sample. Understand each instance's window expiration; it does not automatically yield an exact maximum across a shared historical window.

## 9. Aggregation selection table by goal

| Question | Data needed | Typical aggregation |
|---|---|---|
| How many requests/sec does the service handle? | Request counter or timer count | `sum(rate(...))`. |
| Which replica receives the most traffic? | Rate per instance | Keep `instance`, optionally rank. |
| Average latency across all requests? | Timer sum and count | Total sum increase rate divided by total count increase rate. |
| Service-wide error ratio? | Error count and total count | Aggregate both quantities before dividing. |
| Service-wide p95? | Mergeable distribution | Sum matching buckets first, then compute quantile. |
| Replica with highest p95? | Per-instance percentile | Take max of p95 and label clearly. |
| Total waiting tasks in per-worker queues? | Queue gauge by ownership | Sum gauges if no double-counting. |
| Instance with largest queue? | Queue gauge per instance | Take max or display per instance. |
| Total used capacity? | Same-unit gauge, disjoint parts | Sum over intentional scope. |
| Overall resource utilization ratio? | Used amount and capacity | Aggregate usage and capacity, then divide. |

Always preserve safety-boundary labels like environment and cluster unless intentionally merging them. Avoid bare `sum(...)` without `by` over an org-wide dataset and labeling the output as a single service.

## 10. Replicas change over time

### 10.1. Scaling out and scaling in

When scaling from three to six replicas, per-instance traffic drops even when service-wide traffic stays constant. Looking only at an instance panel could mislead you into thinking user traffic dropped. The service view separates total load shifts from load distribution shifts.

When scaling in, old series stop receiving new samples. Windowed historical queries can still evaluate valid prior samples within the window. Thus, current replica count and the set of instances contributing to a five-minute window need not match.

### 10.2. Restarts and target identity

If the same `instance` is reused after restart, counters drop and `rate` detects resets. If each new pod gets a new identity, the backend sees a new series. Both cases must be interpreted through target lifecycle.

Never invent per-request random IDs or version labels to work around this. Instance identity should reflect the scraped unit, while deployment labels should stay purposeful with controlled value counts.

### 10.3. Rollouts can mix two behaviors

A rolling deployment can run old and new versions simultaneously. Service totals reflect combined user experience, yet can mask regressions on the new version. Keep drill-down views by instance or version for diagnostics, while avoiding version labels that fragment service-scope consistency.

## 11. Missing data and double-counted data

### 11.1. Losing scrapes on an instance does not mean zero traffic

A replica may still serve requests while Prometheus cannot reach its metrics endpoint. Service totals will then miss observations from that replica. A dip in requests/second does not prove user traffic dropped.

Place collection health metrics beside business metrics. If targets carry matching scope labels, check successful scrapes:

```promql
sum by (service, environment, cluster) (
  up{
    service="orders-api",
    environment="prod",
    cluster="cluster-a"
  }
)
```

`up` is generated by Prometheus. Common tags exported by the application do not guarantee `service`, `environment`, and `cluster` exist on `up`; those labels must be attached at the target or collector layer to use the query above.

Active targets in discovery also do not equal desired deployment replica count. A target removed from discovery may leave no active `up=0` series. To detect missing replicas, compare against desired-replica metrics or deployment inventory.

### 11.2. The same data collected multiple times

If an application is scraped by two jobs, or two HA Prometheus servers push to one backend, a naive `sum` can add two copies of the same observations. Some systems support deduplication, which must be configured and verified rather than assumed.

When service traffic appears to double while business volume hasn't changed, check:

- Does the same instance appear under multiple jobs or targets?
- Are both direct scrapes and federated/forwarded metrics being merged?
- How does the backend handle HA Prometheus replica labels?
- Do service filters accidentally match two sources of the same quantity?

Do not use `avg` as a default workaround for double-counting. It breaks when copies are partial or out of sync and distorts valid multi-instance metrics.

## 12. Recording rules for the service view

When multiple dashboards share an aggregation, recording rules standardize formulas and reduce query cost. The example below assumes job `spring-apps` represents a single chosen collection path carrying full scope labels:

```yaml
groups:
  - name: service-http-traffic
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, cluster) (
            rate(http_server_requests_seconds_count{
              job="spring-apps",
              service!="",
              environment!="",
              cluster!=""
            }[5m])
          )
```

The new series is already a per-second rate. Do not apply `rate()` again just because the original source was a counter. Recording rule names should state operation and window per your operations team's convention.

Because the rule aggregates away `instance`, you cannot use that summary series to pinpoint which replica misbehaved. Retain raw sources per storage policy and maintain instance dashboards for drill-down.

Do not store only a pre-computed average expecting to re-aggregate it across other scopes later. To keep averages aggregable, store additive components such as rate of sum and rate of count. For histograms, keep bucket structure with needed labels so quantiles remain computable at target scopes.

## 13. Designing two linked dashboard layers

A service dashboard should answer overall user experience and impact:

- Request rate.
- Error ratio.
- Average latency and percentiles for defined request sets.
- SLO threshold pass rates if matching buckets exist.
- Collection status and replica counts from proper sources.

An instance dashboard helps explain root cause:

- Traffic balance across replicas.
- Per-replica errors and latency.
- Local queues, connection pools, or local resources.
- Restart times, deployed versions, and relevant config differences.

Keep service, environment, cluster, and window filters aligned when switching between the two dashboards. If window or outcome filters shift silently, comparisons invite false conclusions.

For instance, if the service panel aggregates all requests over five minutes while the instance panel shows only successful requests over one minute, the two numbers measure different observation sets. Panel titles and template variables must make such differences obvious.

## 14. Practice scenario

Service `orders-api` runs three replicas. After a rollout, total traffic remains steady while one replica starts returning a high error ratio.

A systematic investigation:

1. Lock in `service`, `prod`, and `cluster`; verify there are no duplicate scrape sources.
2. View total requests/sec via `sum(rate(count))` to confirm overall load.
3. Preserve `instance` in the rate query to check for traffic skew.
4. Compute service-wide error ratio, then preserve `instance` in both numerator and denominator to inspect per-replica divergence.
5. Compare latency via total sum rate divided by total count rate at each scope; never average instance panels.
6. If histograms exist, compare service p95 against per-replica p95 by summing buckets properly at each scope.
7. Inspect queues, resources, versions, and logs or traces on the anomalous replica.
8. Check `up` and target discovery to avoid confusing missing data with a recovered replica.

The finding might read: "service error ratio 1.5%, concentrated on replica B which has 50% errors while receiving a small share of traffic." That statement preserves both overall impact and where to act, rather than reporting a misleading average across machines.

## 15. Check your understanding

**Does dropping only `instance` with `sum without(instance)` guarantee a single series for the service?**

No. Labels such as pod, route, method, status, version, or cluster can still split data into multiple series. Define which dimensions to keep and pick the matching aggregation.

**Can you average two replicas' average latencies to derive the service average?**

Only under special conditions like identical observation counts over the exact same timeframe. The general method is summing total durations and total observations respectively, then dividing.

**Why can service p95 remain low even when one replica has a very high p95?**

That replica may handle very few requests or a tiny fraction of the observation set. Service p95 is the quantile of the merged distribution, not the average or maximum of local p95s.

**When a service's summed queue depth is triple the actual queue size, what should you check?**

Check whether replicas are all reading the same shared queue. If each replica exports the same source value, summing them triple-counts it. Verify measurement ownership.

**If one replica loses scrapes and the service error ratio drops, can you conclude recovery?**

No. Error data may simply be missing. Check collection health, targets, and other observability signals before concluding recovery.

A trustworthy service view starts from per-instance metrics sharing one contract, one unit, and one business scope. Aggregate additive components before computing ratios, averages, or percentiles, while retaining the path back to individual replicas to explain what is happening.
