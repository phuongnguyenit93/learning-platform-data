# Aggregating Multiple Series into Results with sum, avg, min, and max

Prometheus collects metrics as **time series**: a single metric may appear hundreds, thousands, or millions of times with different label sets such as **instance**, **service**, **zone**, **route**, **method**, and **status_class**. In operations, users often need a more concise picture: **total open connections**, **average value across replicas**, **the instance with the lowest utilization**, or **peak resource usage per zone**. PromQL's four aggregation operators — **sum**, **avg**, **min**, **max** — transform a set of series into aggregated values grouped by labels.

This lesson belongs to the **Aggregations** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, where learners operate Prometheus from scraping, discovery/relabeling, and labels through PromQL queries, recording/alerting rules, TSDB, and Grafana. This topic focuses on **aggregation along the label dimension at a single evaluation timestamp**, not to be confused with aggregation functions **over time** such as sum_over_time/avg_over_time.

**After this lesson, you will be able to:**

1. Accurately compute **sum**, **avg**, **min**, and **max** on an instant vector.
2. Use **by(...)** and **without(...)** to decide which labels remain on the result.
3. Distinguish between aggregating a Gauge, a Counter, and a Counter rate; always apply **rate before sum** when computing throughput.
4. Avoid pitfalls such as **average of averages**, missing data, HA double-counting, histograms, and inconsistent labels.
5. Write PromQL, recording/alerting rules, and dashboards verifiable against input data.

## 1. What Is Aggregation Along the Label Dimension?

### 1.1. One Metric, Multiple Series

Suppose checkout exposes the Gauge **checkout_inflight_requests**: the number of requests currently being processed at each instance and route. Here are the samples at **the same evaluation timestamp** in a hypothetical environment:

| ID | job | environment | service | instance | zone | route | Value |
|---|---|---|---|---|---|---|---:|
| A | checkout | production | checkout | checkout-1 | vn-a | /cart | 10 |
| B | checkout | production | checkout | checkout-1 | vn-a | /pay | 4 |
| C | checkout | production | checkout | checkout-2 | vn-b | /cart | 6 |
| D | checkout | production | checkout | checkout-2 | vn-b | /pay | 8 |
| E | checkout | production | checkout | checkout-3 | vn-b | /cart | 0 |
| F | checkout | production | checkout | checkout-3 | vn-b | /pay | 12 |
| G | checkout | staging | checkout | checkout-staging-1 | vn-a | /cart | 3 |
| H | payments | production | payments | payments-1 | vn-a | /pay | 7 |

Each row has **a different label set**, so each is a distinct time series. An instant-vector selector:

~~~promql
checkout_inflight_requests
~~~

returns eight series A–H if all eight have valid samples at query time.

Selecting production checkout:

~~~promql
checkout_inflight_requests{
  job="checkout",
  environment="production"
}
~~~

returns exactly **A–F** with the values **10, 4, 6, 8, 0, 12**.

For the problem to make business sense, assume each in-flight request is counted **exactly once** on one instance and one route. If an exporter counts a request in multiple groups simultaneously, summing across groups will cause double-counting; aggregation cannot automatically fix instrumentation semantic bugs.

### 1.2. Aggregation Turns Samples into Grouped Values

~~~mermaid
flowchart LR
  A["A: 10 /cart"] --> G["checkout production group"]
  B["B: 4 /pay"] --> G
  C["C: 6 /cart"] --> G
  D["D: 8 /pay"] --> G
  E["E: 0 /cart"] --> G
  F["F: 12 /pay"] --> G
  G --> S["sum = 40"]
  G --> V["avg = 6.667"]
  G --> N["min = 0"]
  G --> X["max = 12"]
~~~

The four operators answer different questions:

| Aggregation | Meaning on A–F | Result |
|---|---|---:|
| **sum** | Sum of the six values | **40** |
| **avg** | Arithmetic mean of the six values | **40/6 ≈ 6.667** |
| **min** | Minimum value | **0** |
| **max** | Maximum value | **12** |

They are not four ways to take an average or four ways to graph a metric. **sum** can represent total load if the series are non-overlapping parts; **avg** represents the mean **across the present series**; **min/max** represent the extrema in that set.

### 1.3. PromQL Aggregation Operates on an Instant Vector

Basic syntax:

~~~promql
sum(checkout_inflight_requests{job="checkout",environment="production"})
~~~

~~~promql
avg(checkout_inflight_requests{job="checkout",environment="production"})
~~~

~~~promql
min(checkout_inflight_requests{job="checkout",environment="production"})
~~~

~~~promql
max(checkout_inflight_requests{job="checkout",environment="production"})
~~~

Each expression takes an **instant vector**, i.e., the set of samples present at the evaluation timestamp. You cannot pass a range vector directly into the aggregations above:

~~~promql
sum(checkout_inflight_requests[5m])
~~~

**Invalid input type**: **[5m]** produces a range vector, whereas **sum** expects an instant vector. To aggregate over time, look at **sum_over_time(...)** first and then aggregate across labels if needed; they are two different aggregation dimensions.

### 1.4. Without Grouping, Results Collapse into One Group

With selector A–F:

~~~promql
sum(checkout_inflight_requests{job="checkout",environment="production"})
~~~

returns **one** sample with value **40**, and normally **does not preserve the metric name or any input labels**. Similarly, avg/min/max each return a single sample with values **~6.667 / 0 / 12**, respectively.

**Do not write "sum returns a scalar"**: PromQL **sum(v)** returns an **instant vector**, even when it contains only a single labelless element. A scalar like the pure number **40** is a different data type in PromQL; this matters when composing expressions and calling the HTTP API.

If the selector returns no elements, aggregation does not produce a default sum of **0**; see the missing data section in Section 9.

## 2. sum: Adding Series That Represent the Same Quantity

### 2.1. Summing Non-Overlapping Gauges

Input:

~~~text
checkout_inflight_requests{instance="checkout-1",route="/cart"} 10
checkout_inflight_requests{instance="checkout-1",route="/pay"} 4
checkout_inflight_requests{instance="checkout-2",route="/cart"} 6
checkout_inflight_requests{instance="checkout-2",route="/pay"} 8
checkout_inflight_requests{instance="checkout-3",route="/cart"} 0
checkout_inflight_requests{instance="checkout-3",route="/pay"} 12
~~~

In the exercise table, all have **job="checkout"** and **environment="production"**. Running:

~~~promql
sum(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

yields a hypothetical result of **40 in-flight requests** if each request is counted once. This is an **instantaneous Gauge sum**, not a request rate per second.

### 2.2. Forgetting to Filter environment/job Sums the Wrong Scope

If you run:

~~~promql
sum(checkout_inflight_requests)
~~~

across the eight series A–H, it returns:

~~~text
A–F checkout production = 40
G checkout staging       =  3
H payments production    =  7
Total across all         = 50
~~~

The value **50** is not wrong as an addition, but it answers **the wrong question** if you only want production checkout.

A less ambiguous expression:

~~~promql
sum(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

If using a centralized backend with multiple clusters, you also need to specify **cluster/tenant/region** or HA deduplication so you do not accidentally mix multiple environments sharing the same job label.

### 2.3. sum by(route): Grouping by Route

~~~promql
sum by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Result:

| route | Series summed | Sum |
|---|---|---:|
| /cart | A=10, C=6, E=0 | **16** |
| /pay | B=4, D=8, F=12 | **24** |

The output carries the **route label**; **instance, zone, job, environment, service** are dropped because they are not listed in `by`.

Note: this works cleanly when selecting **a single service/environment** as in the example. If you remove the filter while keeping **by(route)**, payments series with route `/pay` and staging series with route `/cart` will be summed into the same route groups. When querying across the whole infrastructure, preserve distinguishing labels:

~~~promql
sum by (job, environment, service, route) (
  checkout_inflight_requests
)
~~~

### 2.4. sum by(instance): Total Load per Instance

~~~promql
sum by (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Result:

| instance | Routes | Sum |
|---|---|---:|
| checkout-1 | /cart + /pay | **14** |
| checkout-2 | /cart + /pay | **14** |
| checkout-3 | /cart + /pay | **12** |

This is very useful when building an "In-flight requests by instance" panel in Grafana. However, if the same instance name exists in two different clusters, **by(instance)** is not enough to distinguish them; use **by(cluster, instance)** or an equivalent stable identifier.

### 2.5. sum of a Raw Counter Is Not Throughput

~~~promql
sum(http_requests_total{job="checkout"})
~~~

adds cumulative Counter values **at a single point in time**. It does **not** give requests/second; an instance restart causes the Counter to drop and the raw sum to fluctuate even when true traffic is steady.

To compute total requests/second:

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

This is the **rate first, sum second** rule. See Section 7 to understand why summing Counters before `rate` breaks reset detection.

### 2.6. sum Does Not Automatically Deduplicate HA Data

Two HA Prometheus servers A and B may scrape the same workload; a remote backend stores two copies of the series with different `replica` labels. Without HA deduplication enabled, **sum(...)** adds **both**, nearly doubling connection counts or request rates.

Do not use **without(replica)** expecting PromQL to recognize and drop a duplicate replica; **sum without(replica)** simply **sums the series after stripping the replica label from the grouping key**, so it still double-counts. You need HA deduplication at the query/backend layer or deliberate source filtering before summing.

## 3. avg: Arithmetic Mean of Present Samples

### 3.1. avg Is Not an Average Over Time

~~~promql
avg(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

On the six series A–F:

\[
\frac{10+4+6+8+0+12}{6}=\frac{40}{6}\approx 6.667
\]

This is **the mean value of the six series at one point in time**. It does not mean "over the last 5 minutes each request took 6.667 seconds", nor does it automatically give the mean latency across all requests.

If you want the time-based average of **a Gauge**:

~~~promql
avg_over_time(
  checkout_inflight_requests{job="checkout",environment="production"}[5m]
)
~~~

then that function computes over **the observed samples within 5 minutes for each series**. That operates on a different axis from **avg(...)**.

### 3.2. avg by(route)

~~~promql
avg by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Result:

| route | Values | Average |
|---|---|---:|
| /cart | 10, 6, 0 | **16/3 ≈ 5.333** |
| /pay | 4, 8, 12 | **24/3 = 8** |

Meaning: **the mean value of each present instance-route series**. In this table each route has one series per instance, so it also corresponds to the mean across three instances. If one instance does not instrument route `/pay`, `avg(/pay)` divides by **two** instead of three; the average does not treat missing series as 0.

### 3.3. avg by(instance)

~~~promql
avg by (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Result:

| instance | Routes | Average |
|---|---|---:|
| checkout-1 | 10 and 4 | **7** |
| checkout-2 | 6 and 8 | **7** |
| checkout-3 | 0 and 12 | **6** |

This is **the mean load per route within each instance**, **not the total in-flight requests on each instance**. If the goal is instance capacity/saturation, **sum by(instance)** is usually more appropriate in this example.

### 3.4. Do Not Take the Average of Averages When Groups Have Different Weights

Consider two instances handling request durations:

| Instance | Total duration (seconds) | Request count | Mean latency |
|---|---:|---:|---:|
| checkout-1 | 20 | 100 | **0.2 s** |
| checkout-2 | 90 | 10 | **9 s** |

Averaging the two means:

\[
\frac{0.2+9}{2}=4.6\,\text{s}
\]

**Wrong if the goal is mean latency across all requests**, because checkout-1 handled **100 requests** while checkout-2 handled only **10**.

Cluster-wide mean latency must be weighted by the number of observations:

\[
\frac{20+90}{100+10}=\frac{110}{110}=1\,\text{s/request}
\]

For a classic Histogram/Summary with **_sum** and **_count** Counters, use:

~~~promql
sum(
  rate(http_request_duration_seconds_sum{job="checkout"}[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
~~~

Here **sum** is applied to the rates of **total duration** and **observation count** before dividing. **Do not use avg(mean_latency_per_instance)** to report service-wide average latency when instances serve different request volumes.

### 3.5. avg of Per-Instance Error Ratios Is Not the Overall Error Ratio

Suppose:

| Instance | 5xx errors | Total requests | Error ratio |
|---|---:|---:|---:|
| checkout-1 | 1 | 1000 | **0.1%** |
| checkout-2 | 5 | 10 | **50%** |

~~~text
Average of the two ratios = (0.1% + 50%) / 2 = 25.05%
Cluster-wide error ratio  = (1 + 5) / (1000 + 10)
                          ≈ 0.594%
~~~

A panel labeled **"cluster error ratio"** using **avg(instance_error_ratio)** can be off by more than 40x. Aggregate **numerator and denominator separately**, then divide:

~~~promql
sum(rate(http_requests_total{job="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

The metrics must have consistent labels, status classes, and request sets. If the 5xx numerator series is completely absent, division may yield an empty result; do not assume it is 0% without examining metric initialization policy and data absence.

## 4. min and max: Finding Extreme Values in a Group

### 4.1. min and max Return *Values*, Not the Winning Instance Name

~~~promql
min(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

On A–F, the result is **0** (series E).

~~~promql
max(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

The result is **12** (series F).

However, the output **does not carry the label instance="checkout-3"** just because series F achieved the maximum. The four standard aggregators **drop labels not in the grouping key**; to find which instance leads by value, use **topk(1, ...)** or compare against the group maximum with properly designed vector matching.

### 4.2. min/max by(route)

~~~promql
min by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

~~~promql
max by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Result:

| route | Minimum value | Maximum value |
|---|---:|---:|
| /cart | **0** (E) | **10** (A) |
| /pay | **4** (B) | **12** (F) |

The actual PromQL result per route contains only **route** and the min/max value; **(E), (A)** in the table are annotations from the example dataset, **not labels preserved by min/max**.

### 4.3. min/max by(instance)

~~~promql
max by (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Result:

| instance | max across routes |
|---|---:|
| checkout-1 | **10** |
| checkout-2 | **8** |
| checkout-3 | **12** |

This answers "What is the load of the busiest route inside **each instance**?", not "What is the total load of each instance?". To find the highest total load across instances, first **sum by(instance)**, then:

~~~promql
max(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

The result is **14**, corresponding to both checkout-1 and checkout-2 having a sum of 14; because **max** is on the outside, **you cannot tell from this result which two instances tied**.

### 4.4. max Does Not Mean the Highest Value in Five Minutes

~~~promql
max(checkout_inflight_requests{job="checkout"})
~~~

finds the maximum **across the series present at a single evaluation timestamp**.

~~~promql
max_over_time(checkout_inflight_requests{job="checkout"}[5m])
~~~

finds the maximum **over time within each series**, with the result still preserving each series's labelset (subject to the function's rules).

If you need "the highest value ever observed in 5 minutes across all instances", combine them:

~~~promql
max(
  max_over_time(
    checkout_inflight_requests{job="checkout",environment="production"}[5m]
  )
)
~~~

Do not swap the meaning of **max across series** with **max over a time range** when reading dashboards or writing alerts.

### 4.5. Value Groups Where min/max Should Not Be Used Directly

For the Counter **http_requests_total**, a **max** over cumulative values may simply pick the longest-lived instance that has not restarted, rather than the instance currently receiving the most requests/second.

To find the **highest request rate per instance**:

~~~promql
max(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

The formula runs `rate` first, sums the Counter dimensions per instance, and then finds the maximum **across instances**. When you need to know which instance hit the maximum, use `topk` or a table of per-instance values instead of dropping labels with an outer `max`.

## 5. by and without: Deciding Which Labels Are Kept

General syntax of aggregation operators:

~~~promql
<aggr-op> [by (<label list>) | without (<label list>)] (<instant-vector>)
~~~

In some expressions, placing the clause **after** the vector expression is also valid:

~~~promql
sum(checkout_inflight_requests) by (service)
~~~

Common examples:

~~~promql
sum by (service, zone) (
  checkout_inflight_requests{environment="production"}
)
~~~

~~~promql
sum without (instance) (
  checkout_inflight_requests{environment="production"}
)
~~~

**by** and **without** are two ways of defining the **grouping key**. This determines not only the number of results but also **which labels remain** in a chart or alert.

### 5.1. by Keeps Only the Listed Labels

~~~promql
sum by (zone) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

With A–F, the result is:

| zone | Series | Sum |
|---|---|---:|
| vn-a | A, B | **14** |
| vn-b | C, D, E, F | **26** |

The output keeps only **zone**. The labels **job, environment, service, instance, route** are not kept even though some share the same value across the entire selector.

If you also want to keep `service`:

~~~promql
sum by (service, zone) (
  checkout_inflight_requests{environment="production"}
)
~~~

Now the groups carry both **service** and **zone** labels. Different services sharing the same zone will **not** be summed together.

### 5.2. without Drops the Listed Labels and Keeps the Others

~~~promql
sum without (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

With A–F, the grouping key still contains **job, environment, service, zone, route**. Thus the result is:

| zone | route | Series | Sum |
|---|---|---|---:|
| vn-a | /cart | A | **10** |
| vn-a | /pay | B | **4** |
| vn-b | /cart | C, E | **6** |
| vn-b | /pay | D, F | **20** |

This is **not equivalent to**:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

because **without(instance)** still retains **zone**, splitting `/cart` into `vn-a` and `vn-b`. To get the sum per route regardless of zone, you can write:

~~~promql
sum without (instance, zone) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

On dataset A–F, the result now carries **job, environment, service, route** with values **/cart=16**, **/pay=24**.

**Same numbers, but labels may differ:** **sum by(route)** returns two series with only the `route` label; **sum without(instance,zone)** returns two series that also carry `job/environment/service`. That affects dashboard legends, alert routing, and subsequent binary vector matching.

### 5.3. Placing the Clause Before or After the Expression

The following two forms have the same meaning:

~~~promql
sum by (job, route) (
  checkout_inflight_requests
)
~~~

~~~promql
sum(
  checkout_inflight_requests
) by (job, route)
~~~

Likewise for **avg**, **min**, **max**:

~~~promql
avg without (instance) (checkout_inflight_requests)
~~~

~~~promql
max by (service, zone) (checkout_inflight_requests)
~~~

This documentation prefers writing **by/without right after the aggregator name** for readability in nested expressions.

### 5.4. by Does Not Automatically Preserve Unlisted Labels

A common misconception:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Because the selector only matches production checkout, users often assume the output still keeps **job="checkout"** or **environment="production"**. **Incorrect**: **by(route)** keeps only **route**. If this recording rule is shipped to a multi-cluster aggregation backend, losing `job/environment` can make output series indistinguishable.

In real-world recording/alerting rules, keep the labels needed for classification and routing:

~~~promql
sum by (job, environment, service, route) (
  checkout_inflight_requests
)
~~~

Do not include every label just "to be safe"; **keeping instance/pod/request_id** defeats the cardinality reduction of aggregation.

### 5.5. by and without Behave Differently When New Labels Appear in the Schema

Suppose after a rollout an exporter adds a **deployment** label:

- With **sum by(service, route)**, **deployment** is excluded from the grouping key and does not exist in the output.
- With **sum without(instance)**, **deployment** is preserved and can create additional result groups.

Therefore **by** is suitable when you need an **explicit, stable output schema** for dashboards and APIs; **without** is convenient when you intentionally drop a few dimensions while keeping others (for example in recording rule conventions). The choice depends on your label contract, not on one form always being better.

### 5.6. When a Grouping Label Does Not Exist

Suppose series A and B lack **zone** while C has **zone="vn-b"**. When running:

~~~promql
sum by (zone) (
  checkout_inflight_requests
)
~~~

the series missing `zone` are grouped together into a group **without the zone label**, while C goes into `zone="vn-b"`. Do not assume a default value such as `zone="unknown"` or `""`: inspect present labels and relabeling rules.

If missing-zone groups should be displayed explicitly, standardize the label at target discovery/instrumentation or via metric conventions rather than adding assumptions in the dashboard.

## 6. Comparing the Four Aggregations on the Same Label Set

To avoid mixing up their mathematical meanings, run the following four expressions on A–F:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

~~~promql
avg by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

~~~promql
min by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

~~~promql
max by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Side-by-side comparison:

| route | Values | sum | avg | min | max |
|---|---|---:|---:|---:|---:|
| /cart | 10, 6, 0 | **16** | **5.333** | **0** | **10** |
| /pay | 4, 8, 12 | **24** | **8** | **4** | **12** |

### 6.1. Choosing an Aggregator Based on the Question

| Practical question | Use | Notes |
|---|---|---|
| Total open connections across all of checkout | **sum** | Series must measure non-overlapping parts |
| Average in-flight requests per replica | **avg** over **sum by(instance)** | If each replica has multiple routes, do not `avg` route-series directly |
| Lowest value of a Gauge across replicas | **min** | Does not automatically return the instance label achieving the min |
| Highest value of a Gauge across replicas | **max** | Does not mean the max over the entire day |
| Total requests/second | **sum(rate(counter[5m]))** | Must run `rate` before aggregating Counters that can reset |
| Mean latency across all requests | **sum(rate(_sum))/sum(rate(_count))** | Do not `avg(mean latency per instance)` |
| Maximum request rate of a single instance | **max(sum by(instance)(rate(...)))** | If you need the instance name, keep the intermediate vector or use `topk` |
| Peak value over 24 hours | **max_over_time(metric[24h])** | This is the time dimension, not `max` across labels |

### 6.2. Computing the Average of *Each Instance's Total Load*

With table A–F, the per-instance totals are **14, 14, 12**. The question "on average, how many requests is each instance currently serving?" must be written as:

~~~promql
avg(
  sum by (instance) (
    checkout_inflight_requests{
      job="checkout",
      environment="production"
    }
  )
)
~~~

Result:

\[
\frac{14+14+12}{3}=\frac{40}{3}\approx 13.333
\]

Clearly different from:

~~~promql
avg(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

which equals **40/6 ≈ 6.667**, because the second expression divides by **six instance-route series**, not **three instances**.

**The grouping choice in the first aggregation determines the unit of the second avg.** This is why intermediate expressions should be written clearly and explained step by step, especially when a dashboard panel is titled "average per node".

### 6.3. Computing the Spread Between max and min by Route

~~~promql
max by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
-
min by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Assuming both sides return the same **route** label, 1-to-1 vector matching subtraction yields:

| route | max - min |
|---|---:|
| /cart | 10 - 0 = **10** |
| /pay | 12 - 4 = **8** |

This is the spread **across series at the current timestamp**, not the change over time. If the two sides have different labels, PromQL binary matching may fail to match; see **on/ignoring/group_left** in dedicated vector matching lessons.

### 6.4. max of Per-Instance Sums Does Not Reveal Instance Identity

~~~promql
max(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

The result is **14**. Two instances hit 14, yet both lost their labels in the output.

If you need to see the highest-load instances:

~~~promql
topk(
  2,
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

The result on the sample dataset contains **checkout-1=14** and **checkout-2=14**, preserving the `instance` label because **topk** selects input elements rather than collapsing them into a labelless max value. **topk(1)** returns only one of the top results on a tie; do not use it to prove that only a single instance reached the maximum.

## 7. Counters: rate First, Then sum, avg, min, max

### 7.1. Why Not Sum Raw Counters Before Taking rate?

A Counter like **http_requests_total** increases with processed requests and can **reset** when a process restarts. If you sum Counter A and Counter B first and then take the rate of that sum, an individual reset of A can be masked by an increasing Counter B, or conversely cause reset detection to misinterpret the entire sum.

**Correct:**

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

**Semantically wrong:**

~~~promql
rate(
  (
    sum by (service) (
      http_requests_total{environment="production"}
    )
  )[5m:]
)
~~~

This uses a subquery to express **sum before rate**, but it prevents Prometheus from isolating resets per source Counter. Therefore, even though the subquery syntax evaluates, the result can produce false spikes or undercounts when some Counters reset.

### 7.2. Example with Two Counters, One Source Resetting

| Timestamp | Counter A | Counter B | Raw A+B |
|---|---:|---:|---:|
| t0 | 100 | 200 | 300 |
| t1 | 110 | 220 | 330 |
| t2 | 0 *(A resets)* | 240 | 240 |
| t3 | 10 | 260 | 270 |

Reset-adjusted observed increase:

~~~text
A: 100 -> 110: +10; reset to 0; 0 -> 10: +10   => 20
B: 200 -> 220 -> 240 -> 260                   => 60
Sensible total from observed segments         => 80
~~~

The raw A+B sequence **300, 330, 240, 270** drops from t1→t2. If treated as **a reset of the entire sum**, a reset-compensation algorithm can produce an inflated increase (via simplified illustration: **270 - 300 + 330 = 300**). Actual `rate` results also include extrapolation depending on timestamps; the core issue is that **you must know which Counter reset** before aggregating.

### 7.3. Sum and avg of Request Rate

Total HTTP requests/second by service:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Mean request rate **per instance**, after collapsing an instance's route/method/status dimensions:

~~~promql
avg(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Do not directly use:

~~~promql
avg(rate(http_requests_total{job="checkout"}[5m]))
~~~

and call it "average rate per instance" if the metric still carries **route/method/status** label combinations. The latter expression averages **per input Counter series**, not per instance.

### 7.4. Min/Max of Request Rate

Find the highest rate **across instances**:

~~~promql
max(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Find the lowest rate:

~~~promql
min(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

These expressions do not return instance identity. A **min rate=0** can occur when an instance is still scraped successfully but had no traffic during the window, and **does not mean** all broken or vanished instances have been detected.

### 7.5. Missing Labels and Error Ratio

Total 5xx error throughput:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx",environment="production"}[5m])
)
~~~

Total throughput:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

To compute the service error ratio, divide **total numerator** by **total denominator**:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx",environment="production"}[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

**Do not use avg of per-instance error ratios** when instances receive different request volumes. Likewise, do not use **max(error_ratio)** as "the service-wide error ratio"; `max` only represents the highest ratio of a single group, which is a different question.

When the 5xx series does not exist because instrumentation has not initialized it, the numerator may be absent: do not blindly assume error ratio = 0, because missing data can also be caused by scrape failure or vanished targets.

## 8. Histograms, Summaries, and Native Histograms Under Aggregation

### 8.1. Classic Histograms: Must Keep le When Summing Buckets

Example classic latency histogram:

~~~text
http_request_duration_seconds_bucket{instance="a",le="0.1"} 100
http_request_duration_seconds_bucket{instance="a",le="0.3"} 180
http_request_duration_seconds_bucket{instance="a",le="+Inf"} 200
http_request_duration_seconds_bucket{instance="b",le="0.1"} 120
http_request_duration_seconds_bucket{instance="b",le="0.3"} 170
http_request_duration_seconds_bucket{instance="b",le="+Inf"} 190
~~~

To compute p95 latency across all of checkout, aggregate **the rate of corresponding buckets**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
~~~

**le** is the bucket boundary label; never drop this label before **histogram_quantile** when using classic histograms.

When you want p95 by route:

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
~~~

Note that `histogram_quantile` estimates quantiles from bucket boundaries rather than returning an exact per-request p95. The **le** bucket labels are not a dimension to sum indiscriminately across all `le` values.

### 8.2. Mean Latency Must Be Computed from Total Duration and Observation Count

~~~promql
sum(
  rate(http_request_duration_seconds_sum{job="checkout"}[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
~~~

This is **the mean latency of all observations** provided the data is consistent and durations are non-negative. **_sum** and **_count** of a classic Histogram/Summary are Counter-like series; apply `rate` before `sum`.

Avoid:

~~~promql
avg(
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

The latter averages the per-series means without weighting by observation count. One low-traffic instance with huge durations can severely skew the result.

If observations can be negative, **_sum** of a classic histogram/summary can decrease without a reset; in that case `rate(_sum)` can be wrong. Design metrics with appropriate semantics.

### 8.3. Native Histograms and sum/avg

With a native histogram Counter:

~~~promql
rate(http_request_duration_seconds{job="checkout"}[5m])
~~~

can return **histogram samples** rather than float bucket series.

Summing native histograms across multiple instances:

~~~promql
sum by (route) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Computing p95 by route:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

**avg** on a set of histogram samples averages the histograms by the number of input series; **it does not mean the average latency across all requests**. If you want the mean observed latency from native histograms:

~~~promql
histogram_sum(
  sum(rate(http_request_duration_seconds{job="checkout"}[5m]))
)
/
histogram_count(
  sum(rate(http_request_duration_seconds{job="checkout"}[5m]))
)
~~~

Or:

~~~promql
histogram_avg(
  sum(rate(http_request_duration_seconds{job="checkout"}[5m]))
)
~~~

These examples require clients, Prometheus, and the backend/query engine to support native histograms with compatible schemas.

### 8.4. Float/Histogram Behavior to Remember

According to current Prometheus semantics:

| Aggregation | Float samples | Native histogram samples | Group mixing float + histogram |
|---|---|---|---|
| **sum** | Adds floats | Adds histograms whose bucket layouts can be reconciled | Invalid group, dropped from output with **warn annotation** |
| **avg** | Arithmetic mean | Averages histogram samples per group | Invalid group, dropped from output with **warn annotation** |
| **min** | Picks smallest float | Histogram samples are **ignored** | Considers floats only, may emit **info annotation** |
| **max** | Picks largest float | Histogram samples are **ignored** | Considers floats only, may emit **info annotation** |

If native histogram layouts **cannot be converted compatibly**, `sum`/`avg` may also fail to produce an output group and emit a warning. Do not assume every backend or version implements the exact same capabilities.

**Key point:** **min/max(native histogram)** does not mean "which histogram has the lowest/highest latency", because min/max ignore histogram samples. To compare mean/p95 across instances, **convert histograms into the float metrics to compare**, such as `histogram_avg(rate(...))` or `histogram_quantile(...)`, and then apply min/max if appropriate.

### 8.5. NaN and Non-Finite Values

For **float samples**, min/max follow IEEE 754 floating-point semantics. **NaN** is normally not chosen as min/max if valid float values remain in the group; only when all floats are NaN is the result NaN. `avg`/`sum` can be affected by NaN/Inf according to the corresponding arithmetic.

A division-by-zero error can turn ratios into **NaN** or **+Inf**. Do not use min/max as a tool to "auto-clean" anomalous data; investigate the denominator, source metrics, and data availability.

## 9. Missing Data, Zero Samples, Staleness, and Shifting Denominators

Aggregation only evaluates over **elements actually present in the instant vector** at the evaluation timestamp. Prometheus does not assume expected targets must exist, does not synthesize new zero-valued series for missing labels, and does not automatically distinguish "no requests" from "failed to collect".

### 9.1. A Zero Sample Is Still Counted

In table A–F, series **E** has value **0** and is still included in:

~~~promql
avg(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Because there are six series, the result is **40/6 ≈ 6.667**.

If series E **disappears completely** (target scrape fails or metric is dropped, assuming the remaining series are still present), the dataset now has only **five** values: 10, 4, 6, 8, 12. Then:

~~~text
sum = 40    (unchanged by coincidence because the lost series had value 0)
avg = 40/5 = 8
min = 4     (no longer 0)
max = 12
~~~

From the exact same real load, **avg rises** and **min rises** with no new requests, simply because **a zero-valued series vanished from the input set**. This clearly illustrates how data availability affects aggregation.

### 9.2. An Empty Selector Does Not Automatically Yield a "Sum of 0"

If the query:

~~~promql
sum(
  checkout_inflight_requests{environment="does-not-exist"}
)
~~~

matches no series, the result is an **empty vector**, not a sample with value 0.

Similarly:

~~~promql
avg(
  checkout_inflight_requests{environment="does-not-exist"}
)
~~~

does not return NaN or 0 from "dividing by 0 elements". There is no group to compute over.

The Prometheus API returning **result: []** is different from **result containing a sample with value "0"**. Grafana dashboards may, depending on configuration, display an empty line, connect old points, or convert null to 0, but that does not turn missing data into a real observation.

### 9.3. avg Does Not Track Expected Group Size

Suppose checkout should have 3 instances. When one instance disappears from discovery, **avg by(service)** over Gauges from the two remaining instances can still return a valid number. It sends no warning that the third instance is missing.

You can check the number of targets being scraped in Prometheus:

~~~promql
count by (job) (
  up{job="checkout"}
)
~~~

If the job has one target per instance, the result is the number of **present up series**, not the number of targets that ought to exist. To count targets whose scrapes succeeded:

~~~promql
sum by (job) (
  up{job="checkout"}
)
~~~

because **up=1** on success and **up=0** on failure. If a target disappears from discovery entirely, it **no longer contributes 0** to the sum and can keep statistics looking healthy.

A common calculation for the fraction of successful scrapes among present targets:

~~~promql
avg by (job) (
  up{job="checkout"}
)
~~~

However, this **is not an uptime SLA**: it evaluates only targets that have series at query time and depends on discovery configuration.

### 9.4. Counter Rates Are Also Affected When a Target Drops

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

can drop when an instance stops being scraped, even if real traffic continues and only telemetry from that instance was lost. Do not automatically interpret a drop in throughput as reduced user traffic.

Always cross-check:

~~~promql
up{job="checkout"}
~~~

~~~promql
count(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

and the expected target inventory. The count of rated Counter series does not necessarily equal the instance count, because the metric often carries method/route/status labels; use appropriate labels to evaluate coverage.

### 9.5. "or vector(0)" Is Not a Fix for All Missing Data

Some dashboards use:

~~~promql
sum(checkout_inflight_requests{job="checkout"}) or vector(0)
~~~

to display 0 when the entire selector is absent. This can be appropriate for **a count where absence is explicitly defined as 0**, but it is dangerous when data is lost due to a broken exporter.

If used in SLOs or alerting, viewers can mistake "unable to measure requests" for "no requests, system healthy". Prefer instrumenting mandatory Counters/Gauges consistently, checking scrape health, and modeling absence intentionally before zero-filling.

### 9.6. New Labels or Empty Values Can Split Groups

A metrics pipeline may attach **team**, **zone**, or **pod** labels via relabeling. After a rollout:

- **sum by(team)** can split one group into two if `team` changes.
- **sum without(instance)** can suddenly create many new groups if the source adds a `deployment` label.
- **avg by(zone)** can change the denominator because replicas move zones or lose the `zone` label.
- Series change identity when labels change, causing `rate` expressions to lack samples for the new series.

Aggregation does not normalize inconsistent labels. Design labels at instrumentation/service discovery and watch for schema changes when interpreting charts.

## 10. Difference Between Aggregation *Across Labels* and *Over Time*

The four operators **sum/avg/min/max** operate on an **instant vector** containing samples of **multiple series at the same evaluation timestamp**.

The four functions **sum_over_time/avg_over_time/min_over_time/max_over_time** take a **range vector** and compute over **multiple samples over time within each series**.

### 10.1. Two-Dimensional Diagram

~~~mermaid
flowchart TB
  A["Series A: t1, t2, t3"] --> TW["avg_over_time(A[5m])"]
  B["Series B: t1, t2, t3"] --> TU["avg_over_time(B[5m])"]
  C["Series C: t1, t2, t3"] --> TV["avg_over_time(C[5m])"]
  TW --> X["avg across series"]
  TU --> X
  TV --> X
  X --> R["Single value at query time"]
~~~

When you need an average across multiple series over 5 minutes, you must choose the order that matches the data's meaning. **avg(avg_over_time(...[5m]))** is the average **of per-series averages**, not necessarily equal to the average of all samples or a time-weighted average.

### 10.2. Query Comparison

**Across instances at a point in time:**

~~~promql
max(
  checkout_inflight_requests{job="checkout"}
)
~~~

**Peak per series over 5 minutes:**

~~~promql
max_over_time(
  checkout_inflight_requests{job="checkout"}[5m]
)
~~~

**Peak over 5 minutes across all instances:**

~~~promql
max(
  max_over_time(
    checkout_inflight_requests{job="checkout"}[5m]
  )
)
~~~

**Average per series over 5 minutes:**

~~~promql
avg_over_time(
  checkout_inflight_requests{job="checkout"}[5m]
)
~~~

**Average of per-series averages:**

~~~promql
avg(
  avg_over_time(
    checkout_inflight_requests{job="checkout"}[5m]
  )
)
~~~

The last form weights every series equally in the outer `avg`, even if each series has a different sample count. It is not automatically a "time-weighted" average if scrape intervals are uneven, nor is it the mean latency across all requests.

### 10.3. Do Not Confuse sum of a Counter with sum_over_time of a Counter

~~~promql
sum(http_requests_total{job="checkout"})
~~~

adds **raw Counter values at query time**.

~~~promql
sum_over_time(http_requests_total{job="checkout"}[5m])
~~~

adds **cumulative Counter values across multiple scrapes** in the window, a calculation that usually **has no business meaning for counting requests**. For instance, if a Counter grows 1000→1100→1200, summing them to 3300 does not mean 3300 requests were processed during that interval.

To compute **estimated total request increase in the window**:

~~~promql
sum(
  increase(http_requests_total{job="checkout"}[5m])
)
~~~

To compute **requests/second**:

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Both **increase** and **rate** handle Counter resets and window extrapolation per Prometheus semantics; those are the appropriate tools for Counters.

### 10.4. min/max Over Time and NaN

`min_over_time`/`max_over_time` are not identical to **min/max** on an instant vector. When float and histogram samples are present, time-range functions also follow specific rules depending on sample types and annotations. Do not assume **sum/avg** histogram support carries over identically to **min/max** or `_over_time` functions.

For multi-source Gauge dashboards, verify the data granularity/sample types returned by Prometheus before nesting both aggregation layers; if a metric only needs the highest current resource value, **max by(...)** over float Gauges is usually simpler and clearer.

## 11. Using sum/avg/min/max in Grafana, Recording Rules, and Alerting Rules

### 11.1. Total Load and Average Load Dashboards

A Grafana dashboard for checkout might contain:

| Panel | PromQL | Meaning |
|---|---|---|
| Total in-flight | **sum(checkout_inflight_requests{environment="production"})** | Sum of Gauge across selected series |
| Load by service | **sum by(service)(checkout_inflight_requests{environment="production"})** | Grouped by service |
| Load by zone | **sum by(service,zone)(checkout_inflight_requests{environment="production"})** | Total load per zone |
| Average per instance | **avg(sum by(instance)(checkout_inflight_requests{job="checkout",environment="production"}))** | Average of per-instance total load |
| Max by route | **max by(route)(checkout_inflight_requests{job="checkout",environment="production"})** | Largest series on each route |
| Request throughput | **sum by(service)(rate(http_requests_total{environment="production"}[$__rate_interval]))** | Requests/second by service |

**$__rate_interval** is a Grafana interpolated variable, not raw PromQL to paste verbatim into the Prometheus UI. The values from example table A–H can be used as reference numbers if a lab environment instruments the exact schema.

### 11.2. Recording Rules: Name Clearly and Keep Required Labels

A periodic rule:

~~~yaml
groups:
  - name: checkout-aggregates
    interval: 30s
    rules:
      - record: service:checkout_inflight_requests:sum
        expr: |
          sum by (service, environment) (
            checkout_inflight_requests{job="checkout"}
          )

      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

**Recording rules create new series**, allowing dashboards to query a precomputed metric; they **do not alter raw data** and do not automatically remove old samples from TSDB. They incur additional evaluation and storage cost, so avoid creating excessive label/time-window permutations without real need.

Do not give a **_total** suffix to a recording rule that already holds a **rate**. Likewise, do not name an **avg per-instance** result as a service total; the name must reflect the operation and grouping dimensions.

### 11.3. Alert for Total Load Exceeding Threshold

~~~yaml
groups:
  - name: checkout-capacity
    interval: 30s
    rules:
      - alert: CheckoutInflightHigh
        expr: |
          sum by (service, environment) (
            checkout_inflight_requests{
              job="checkout",
              environment="production"
            }
          ) > 1000
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High total in-flight requests: {{ $labels.service }}"
          description: "Check request queue, replica count, and scrape health."
~~~

The threshold **1000** is only an example. **for: 5m** requires the expression condition to hold continuously across evaluations, not that the aggregator itself looks back over all samples in five minutes.

This alert preserves **service/environment**, so Alertmanager can route by those labels. If the query uses plain **sum(...)** without **by**, `service/environment` information is lost unless reattached in rule labels.

### 11.4. Alert When One Instance Has High Total Load

~~~yaml
groups:
  - name: checkout-hot-instance
    rules:
      - alert: CheckoutInstanceOverloaded
        expr: |
          sum by (job, environment, instance) (
            checkout_inflight_requests{
              job="checkout",
              environment="production"
            }
          ) > 300
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Instance has high total load: {{ $labels.instance }}"
~~~

If replaced with:

~~~promql
max(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
) > 300
~~~

there is only **one labelless element** when the threshold is breached, leaving no **instance** label to display in the notification. To alert **per instance**, keeping **sum by(instance)** as the output and comparing against the threshold is the right structure.

### 11.5. An Alert Using avg That Still Needs Coverage Monitoring

~~~promql
avg by (job) (up{job="checkout"}) < 0.9
~~~

can fire when fewer than 90% of targets **with a present `up` series** scrape successfully. But if some targets are completely removed from discovery, the denominator shrinks and `avg` can remain 1. You must monitor expected target counts from a separate inventory, or use a separate discovery/availability check; never treat `avg(up)` as proof that every required endpoint still exists.

### 11.6. HA and Recording Rules

If two HA Prometheus instances run the same recording rule and both remote-write outputs to the same backend, aggregated series can still be duplicated by **replica labels**, depending on backend deduplication.

Do not assume that "since we already ran `sum by(service)`", HA data is automatically deduplicated. Correctness depends on **where aggregation runs**, **which source series are queried**, and **backend HA configuration**.

### 11.7. Grafana Legends and Label Changes

Grafana typically uses result labels to name series. If a panel uses **sum by(route)**, the legend may show only `route`; if it uses **sum without(instance)**, the legend may include `service`, `environment`, `zone`, and `route`.

Whenever changing **by/without**, evaluate not only the numbers but also:

- Dashboard variables and legend formats.
- Alert routing and Alertmanager grouping.
- Recording rule output names and labels.
- Downstream queries using vector matching.
- Remote/historical series identity when rule output labels change.

Output labels are part of the **data contract** in an observability system.

## 12. Performance and Cardinality Control for Aggregation

### 12.1. Aggregation Reduces Output Count, Not Necessarily Input Read Cost

Suppose Prometheus has 500 instances, each exposing 40 route-series:

~~~text
500 instances × 40 routes = 20,000 input series
~~~

A query:

~~~promql
sum by (service) (
  checkout_inflight_requests{environment="production"}
)
~~~

may return one or a few output series, yet Prometheus still has to **find/read/process many input series** to compute the sum. Fewer outputs **do not mean a query is always cheap**.

Broad regexes, long time ranges, dynamic labels, and high sample counts can cause high CPU/RAM load. If an expression is used across many auto-refreshing dashboards, consider a recording rule after verifying label-group correctness.

### 12.2. Number of Groups Determines Output Series Count

Assuming 20,000 input series:

- **sum(...)**: at most one result group for eligible floats.
- **sum by(service)**: one per service.
- **sum by(service, route)**: one per service-route combination.
- **sum by(instance, route)**: may still be close to 20,000 groups, **providing little cardinality reduction**.

These numbers assume eligible samples and no histogram type errors. Including a high-cardinality label like **request_id** in **by(...)** negates almost all compression benefit of aggregation.

### 12.3. Fixing Cardinality at the Source Still Matters

If instrumentation attaches **user_id**, **session_id**, **request_id**, or raw URLs, TSDB already has to ingest and manage huge series counts before any `sum`/`avg` query runs.

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

reduces output count, **without removing millions of input series** from TSDB. Unbounded labels must be eliminated at the application/exporter or cleanly before ingestion, alongside evaluating scrape/body/TSDB costs.

### 12.4. Do Not Aggregate Incompatible Units

A query like:

~~~promql
sum({__name__=~"http_.*"})
~~~

can accidentally add HTTP requests, duration seconds, body bytes, and other metrics just because they share a prefix. The result is syntactically valid but **meaningless in units**.

Rules:

- Add **bytes to bytes**, requests to requests, and Gauge counts across non-overlapping parts.
- Never add a **CPU seconds Counter** to a **CPU usage ratio Gauge**.
- Never sum metrics across replicas if they are merely **HA copies of the same workload**.
- Never use `avg` over unweighted ratios/means when the goal is an overall ratio/mean.
- With classic histograms, preserve bucket/counter semantics.

### 12.5. Estimating Cost and Choosing Rule Intervals

A recording rule running every 30 seconds over hundreds of thousands of input series can slow down Prometheus if infrastructure lacks capacity. Measure:

- Recording/alerting rule evaluation duration.
- Query timeouts and memory pressure.
- TSDB head series, churn, and ingestion rate.
- Cardinality by metric/job/labelset.
- New output series created by recording rules.
- Grafana refresh intervals and concurrent query volume.

Do not pick an arbitrary "safe" number for group count or evaluation interval; reasonable thresholds depend on Prometheus scale, retention, workload, remote backend, and system SLOs.

## 13. Runbook: When sum/avg/min/max Results Look Unexpected

### 13.1. Common Symptoms and Causes Table

| Symptom | Likely cause | How to investigate |
|---|---|---|
| Total requests/sec is way too high | Two HA sources both summed; no dedup | Check cluster/replica labels, backend HA query |
| Total includes staging | Missing **environment="production"** | Inspect full labelsets of input selector |
| **avg** rises after an instance disappears | Denominator is present series, not expected replicas | Compare **count(...)**, **up**, target inventory |
| **avg(mean latency)** differs from system mean | Average of averages, unweighted by observations | Use **sum(rate(_sum))/sum(rate(_count))** |
| **min/max** omits instance label | Aggregators drop labels outside **by(...)** | Use **topk(1, ...)** or keep intermediate series |
| **max** does not equal the day's peak | `max` checks series at query timestamp only | Use **max_over_time(...[1d])** per use case |
| **sum by(route)** misses job/environment | **by** keeps only listed labels | Use **by(job,environment,route)** |
| **without(instance)** yields unexpected groups | Other labels like zone/deployment remain | Check output labels; use explicit `by` or `without` |
| Group count jumps after a rollout | New/dynamic labels change grouping key | Audit instrumentation schema and relabeling |
| Aggregation query returns empty | Input selector has no series, metric dropped/stale | Run unaggregated selector, Targets UI, lookback |
| min/max on native histogram gives no value | Operates on float samples only | Compute `histogram_avg`/quantile, then min/max on floats |
| sum/avg on mixed float & histogram group disappears | Incompatible sample types in group | Inspect query annotations/warnings |
| Histogram p95 returns empty | Dropped `le` or incompatible histogram schema | Keep `le` for classic, omit `le` for native |
| Aggregated rule loses alert routing labels | Team/service labels dropped via `by` | Adjust grouping and annotations, check Alertmanager |
| Dashboard is slow despite 1 output series | Must read/process too many input series | Check cardinality, query cost, recording rules |

### 13.2. Step 1 — Run the Raw Selector

If:

~~~promql
sum by (service) (
  checkout_inflight_requests{environment="production"}
)
~~~

returns unexpected numbers, run:

~~~promql
checkout_inflight_requests{environment="production"}
~~~

and inspect **job**, **service**, **instance**, **zone**, **route** along with each value. If the selector already mixes multiple jobs or clusters, aggregation accurately sums **the wrong input set**.

### 13.3. Step 2 — Measure Series and Group Counts

~~~promql
count(
  checkout_inflight_requests{environment="production"}
)
~~~

~~~promql
count by (service, zone) (
  checkout_inflight_requests{environment="production"}
)
~~~

**count** counts instant vector elements rather than summing sample values. It shows how many series currently belong to each group; when using `avg`, the denominator is literally the number of input samples per group.

To know how many instances exist rather than how many instance-route series:

~~~promql
count(
  count by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

The inner expression counts **instance values that have at least one matching series**; it does not detect vanished instances or measure total expected targets across the cluster.

### 13.4. Step 3 — Check Output Labels

Compare:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

and:

~~~promql
sum without (instance) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Inspect **result labels** in the Prometheus UI/API, not just the numbers. If the output unexpectedly splits by zone/deployment, you likely used `without` and forgot those labels remain. If the output loses service/environment, `by` is likely missing required labels.

### 13.5. Step 4 — Verify Metric Type and Unit

Before aggregating:

- A Gauge counting in-flight connections can be summed if each connection is counted at only one source.
- A request Counter for throughput requires **rate then sum**.
- Weighted mean latency requires dividing total duration by count, not averaging per-instance means.
- Classic histogram p95 requires keeping buckets by **le**.
- Native histogram mean/p95 requires the appropriate histogram functions.
- Never sum metrics with different units just because they share a prefix.

Read **HELP/TYPE** on the exporter and verify the label schema. A misnamed metric or duplicated source labels can yield syntactically valid yet semantically wrong results.

### 13.6. Step 5 — Check Absence and Scrape Health

~~~promql
up{job="checkout"}
~~~

~~~promql
count by (job) (
  up{job="checkout"}
)
~~~

If a target leaves discovery, **up may disappear** rather than reporting 0. Aggregations over that target's metrics can then drop, or `avg` can rise as the denominator changes; do not assume this reflects business traffic changes.

If a job hits **sample_limit**, **label_limit**, or **body_size_limit**, scrapes can fail and application metrics are not ingested. Check **Status → Targets**, last scrape error, and scrape parameters before rewriting PromQL expressions.

### 13.7. Step 6 — Check Where Aggregation Runs

Results differ depending on whether you are:

- Querying local Prometheus (single scrape source).
- Querying federation from multiple Prometheus servers.
- Querying a remote backend with/without HA deduplication.
- Evaluating a recording rule on an upstream Prometheus and aggregating again downstream.
- Using a different datasource or cluster/environment variable in Grafana.

Never multiply/divide results by 2 to "fix" HA before knowing the duplicate source; identify each replica and deduplicate properly in the architecture.

### 13.8. Step 7 — Re-Verify After Fixing

A verification workflow:

1. Raw selector returns the right series set.
2. **count** and group count match expectations.
3. **by/without** preserves the right labels.
4. **sum/avg/min/max** match hand calculations on a few sample groups.
5. For Counters, **rate runs before aggregation** with no false reset spikes.
6. For ratios/means, weighted aggregation is used when required.
7. Recording rules/alerts/Grafana still work and routing labels remain intact.
8. Query performance, output series cardinality, and HA dedup introduce no new issues.

## 14. Hands-On Exercise: From Eight Series to a Monitoring Table

### 14.1. Context

Reuse dataset A–H from Section 1:

~~~text
A  checkout production checkout-1 vn-a /cart = 10
B  checkout production checkout-1 vn-a /pay  =  4
C  checkout production checkout-2 vn-b /cart =  6
D  checkout production checkout-2 vn-b /pay  =  8
E  checkout production checkout-3 vn-b /cart =  0
F  checkout production checkout-3 vn-b /pay  = 12
G  checkout staging    checkout-staging-1 vn-a /cart = 3
H  payments production payments-1 vn-a /pay =  7
~~~

All share the metric name **checkout_inflight_requests** and labels **job, environment, service, instance, zone, route**. Goal: write the right queries, compute results by hand, and explain which labels survive on the output.

### 14.2. Exercise 1 — Production Checkout Total

**Prompt:** calculate total in-flight requests for production checkout.

~~~promql
sum(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Answer:** **40**. Un-grouped aggregation keeps no outer labels. Neither staging G=3 nor payments H=7 is included.

### 14.3. Exercise 2 — Sum by Route

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Answer:** **/cart=16**, **/pay=24**; output preserves only the **route** label.

If you add **job** to the grouping:

~~~promql
sum by (job, route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

the values remain 16/24, while the output also keeps **job="checkout"**, which is important for dashboard/alert routing.

### 14.4. Exercise 3 — Sum by Zone

~~~promql
sum by (zone) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Answer:** **vn-a=14**, **vn-b=26**.

Do not confuse **vn-a=14** with the total across all services in `vn-a` (A–H also includes staging G and payments H). The selector already filtered to production checkout before grouping.

### 14.5. Exercise 4 — avg, min, and max by Route

~~~promql
avg by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Answer:** **/cart≈5.333**, **/pay=8**.

~~~promql
min by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Answer:** **/cart=0**, **/pay=4**.

~~~promql
max by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Answer:** **/cart=10**, **/pay=12**.

All three outputs keep the **route** label and drop `instance`.

### 14.6. Exercise 5 — Average of *Per-Instance Totals*

Another requirement: "How many in-flight requests does each production checkout instance handle on average, combining all its routes?"

~~~promql
avg(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

**Answer:** per-instance totals are 14, 14, 12; **avg=40/3≈13.333**.

Explain why **avg(checkout_inflight_requests{...})≈6.667** is not the answer: the second expression averages **across six instance-route series**, not across three instances.

### 14.7. Exercise 6 — Knowing Both Value and Identity of Highest-Load Instances

Requirement: list the **two** instances with the highest total in-flight requests.

~~~promql
topk(
  2,
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

**Answer:** checkout-1 and checkout-2 with a total of **14**. **max(sum by(instance)(...))** also returns 14 but drops the `instance` label, so it cannot list both names.

### 14.8. Exercise 7 — Checking Whether by and without Are Equal

Compare:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

and:

~~~promql
sum without (instance) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Answer:** **Not equivalent**. The first returns two groups: `/cart=16`, `/pay=24`. The second still keeps `zone`, splitting into four **zone+route** groups with sums 10, 4, 6, 20, while also retaining `job/environment/service`.

To produce the same route totals:

~~~promql
sum without (instance, zone) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

However, output labels may still be more numerous than with **by(route)**.

### 14.9. Exercise 8 — Replacing a 0 Sample with a Missing Series

If series E with value 0 vanishes while the rest of A–F remain present, predict the four un-grouped aggregations.

**Answer:**

~~~text
Before: sum=40; avg=40/6 ≈ 6.667; min=0; max=12
After:  sum=40; avg=40/5 = 8;     min=4; max=12
~~~

Lesson: **missing data can change avg/min even when sum does not change**. If a target has scrape issues, you need alerts/coverage checks to spot the cause.

### 14.10. Exercise 9 — Right Choice for a Counter

A system has two per-instance Counter series sharing the metric **http_requests_total**. Write a query for total requests/second by job that still handles per-instance resets.

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**Answer:** this is the right structure. Never take `rate` of a **raw Counter sum**. If the Counter also has `route/status` labels, `rate` runs on each labelset first and then `sum` groups by job.

### 14.11. Exercise 10 — Cluster-Wide Mean Latency

Two instances:

~~~text
A: total duration = 20 seconds across 100 requests => mean 0.2s
B: total duration = 90 seconds across 10 requests  => mean 9s
~~~

**Question:** is the cluster-wide mean latency 4.6 seconds or 1 second?

**Answer:** **1 second**:

~~~text
(20 + 90) / (100 + 10) = 110 / 110 = 1s
~~~

Computed from an appropriate Counter/histogram:

~~~promql
sum(rate(http_request_duration_seconds_sum{job="checkout"}[5m]))
/
sum(rate(http_request_duration_seconds_count{job="checkout"}[5m]))
~~~

**Do not** use `avg(per-instance mean)` when request counts differ.

### 14.12. Exercise 11 — min/max with Native Histograms

Suppose **http_request_duration_seconds** contains native histogram samples. Does:

~~~promql
max(http_request_duration_seconds)
~~~

help find the histogram with the highest p95 latency?

**Answer:** No. Per PromQL semantics, min/max only process **float samples** and ignore histogram samples. You must first convert histograms into floats measuring p95 or an appropriate mean:

~~~promql
max(
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

This example finds **the highest p95 among present histogram series**; if you want cluster-wide p95, **sum native histograms after rate before calling histogram_quantile** rather than taking `max` over per-instance p95s.

### 14.13. Self-Check Lab with Prometheus UI/API

In an authorized Prometheus environment, pick a Gauge metric with multiple instances, such as **process_resident_memory_bytes** if the exporter exposes it:

1. Run the raw selector and inspect **job** and **instance** labels.
2. Run **sum by(job)** and **avg by(job)**; record values for at least two jobs.
3. Use **count by(job)** to verify the denominator of `avg`.
4. Run **min by(job)** and **max by(job)**; note the extreme values without assuming which instance hit them.
5. Use **topk(1, process_resident_memory_bytes)** to see the series with the largest float value in the selected set.
6. Compare **sum without(instance)** with **sum by(job)** to see which remaining labels create different groups.
7. Run a query with a deliberately nonexistent metric/label in the lab and confirm the output is an **empty vector**.
8. With a real Counter, try **sum by(job)(rate(...[5m]))** and compare against summing raw Counters to observe the unit difference.
9. Evaluate a recording rule in a test environment and inspect the output name and labels.
10. Restore any configuration changes made in the lab; never edit production just to demonstrate an example.

API instant query for an aggregation expression:

~~~bash
curl -G \
  --data-urlencode 'query=sum by (job) (process_resident_memory_bytes)' \
  http://localhost:9090/api/v1/query
~~~

The result is always a **vector** containing one sample per present job; never a scalar even if a job produces only a single output series.

If testing recording rules:

~~~bash
promtool check rules /etc/prometheus/rules/aggregations.yml
~~~

The config check command does not verify whether total load semantics are right; you still have to verify labels and live figures in Prometheus.

### 14.14. Completion Criteria

Learners are complete when they can:

- Explain why the four aggregations take an **instant vector** and reduce it by label groups.
- Compute sum/avg/min/max by hand and verify them against PromQL.
- Distinguish which labels **by** keeps versus which labels **without** removes.
- Avoid confusing an average across series with a per-instance/per-request average or a time average.
- Compute throughput via **sum(rate(...))** and recognize Counter resets and HA double-counting.
- Avoid applying **min/max directly to native histogram samples** or dropping the **le** label from classic histograms.
- Distinguish **0 from missing** and understand how missing data affects avg/min/max.
- Build queries/dashboards/rules with proper output labels, conscious cardinality reduction, and a verification process.

## 15. Quick Checklist and References

### 15.1. Checklist Before Putting an Aggregation into a Dashboard/Alert

- [ ] Does the input metric have the right **name, type, unit, and scope**?
- [ ] Are staging, production, or multiple clusters/tenants accidentally mixed?
- [ ] Do the samples represent **additive parts** without double-counting?
- [ ] If it is a Counter, is **rate/increase applied before sum**?
- [ ] If an overall mean/ratio is needed, are **numerator and denominator summed separately** before dividing?
- [ ] Is **avg** dividing by the number of input series or by instances/requests as intended?
- [ ] Does **by(...)** preserve enough labels for dashboards, alert routing, and vector matching?
- [ ] Does **without(...)** accidentally retain a new label that multiplies group count?
- [ ] For min/max, do you need just the **value** or also the **instance achieving the extreme**?
- [ ] Have you separated label aggregation from **_over_time** functions?
- [ ] When there is no data, is the result absent rather than 0?
- [ ] Have you checked target inventory, **up**, staleness, and present series count?
- [ ] Has a centralized backend properly deduplicated HA replicas?
- [ ] For histograms, is **le** kept for classic and are native/mixed types handled properly?
- [ ] Have query load, cardinality, and newly created recording rule series been measured?
- [ ] Was it tested on a small group with expected values/labels documented?

### 15.2. Key Takeaways

- **sum(v):** sums present sample values in each group.
- **avg(v):** arithmetic mean of elements in each group; does not weight by request count or time.
- **min(v)** and **max(v):** select the smallest/largest float sample value in each group; do not preserve the winning series's identity.
- **by(...)** keeps only listed labels; **without(...)** drops listed labels and keeps the rest.
- **Aggregation across labels differs from aggregation over time**: `sum` does not replace `sum_over_time`, and `avg` does not replace `avg_over_time`.
- **Counters must use rate before sum**; summing raw Counters does not give requests/second and can break reset detection.
- **Cluster-wide ratios/means require weighted aggregation**: total numerator divided by total denominator, never averaging unweighted per-instance ratios/means.
- **A zero-valued series is counted; a vanished series is not.** Missing data can change avg/min while application load stays flat.
- **sum/avg support native histogram samples under compatibility rules, while min/max ignore histogram samples.** Do not treat histograms like float Gauges.
- **Reducing result count does not reduce ingested TSDB cardinality**; design metrics/labels at the source and manage HA dedup.

### 15.3. Official References

1. [Prometheus – Querying operators: Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): definitions of sum, avg, min, max, by/without, output labels, and histogram sample handling.
2. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, selectors, lookback, staleness, and float/histogram types.
3. [Prometheus – Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_avg, histogram_sum/count, and `_over_time` functions.
4. [Prometheus – Recording rules best practices](https://prometheus.io/docs/practices/rules/): recording rule naming conventions and aggregating numerator/denominator before dividing.
5. [Prometheus – Recording rules configuration](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule files, evaluation, and labels.
6. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, labels, and annotations for Alertmanager.
7. [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms, mean, quantile, and caveats with negative observations.
8. [Prometheus – Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): histogram sample structure, bucket layout compatibility, and reset semantics.
9. [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labels, and time series identity.
10. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): job, instance, `up`, and scrape metrics.
11. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query` and label/sample data in results.
12. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): metric naming, labels, and cardinality.
13. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention, and storage costs.

**Lesson scope:** the focus is using **sum, avg, min, max** to aggregate multiple series, manage label groups, and interpret quantities accurately. The sections on rate, histograms, recording/alerting rules, and query optimization are practical applications of these four aggregations and do not replace dedicated lessons on PromQL vector matching or storage architecture.
