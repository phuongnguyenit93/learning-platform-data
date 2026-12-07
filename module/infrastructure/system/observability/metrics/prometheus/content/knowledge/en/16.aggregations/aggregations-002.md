# by and without Decide the Label Set of the Result

A Grafana dashboard displays traffic for the <code>checkout</code> service as **six lines** — one per instance or region — while the on-call engineer only wants **one line per service and environment**. You use <code>sum()</code> in PromQL and see the numbers added together, yet when you replace <code>by</code> with <code>without</code>, the result table unexpectedly contains extra series. Why do two expressions that both "aggregate" produce **different series counts and label sets**?

The reason is that **aggregation does not just compute values; it also determines the identity of every output time series**. In PromQL, <code>by (...)</code> and <code>without (...)</code> form different **label-based groups**. Choosing the wrong one mixes staging with production, merges regions that should be tracked separately, breaks alert routing labels, or creates recording rules with thousands of unexpected series.

In the **Aggregations** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson walks through reading an instant vector, forming label groups, applying <code>sum</code>/<code>avg</code>/<code>count</code>, and handling operational cases for Counters, histograms, recording/alerting rules, Grafana, service discovery, TSDB, and cardinality.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Read aggregation syntax and accurately explain the difference between **keeping labels** with <code>by</code> and **dropping labels** with <code>without</code>.
- Compute the output series list by hand from a sample table containing multiple <code>service</code>, <code>environment</code>, <code>region</code>, and <code>instance</code> values.
- Tell when <code>sum by (service, environment)</code> and <code>sum without (instance)</code> yield the same numbers, and when they differ completely.
- Predict whether labels like <code>job</code>, <code>region</code>, and <code>owner_team</code> survive or vanish after aggregation, even when every input shares the exact same value for that label.
- Apply <code>rate()</code> **before** <code>sum()</code> for Counters; aggregate histograms properly with the <code>le</code> label.
- Aggregate the numerator and denominator of a ratio along the **same labels**, avoiding unweighted averages.
- Write recording rules, alerts, and Grafana queries without unintentionally altering environment scope or cardinality.

## 2. An Instant Vector Can Contain Many Series

Suppose Prometheus has scraped metrics from multiple applications and you compute the request rate per second at a timestamp:

~~~promql
rate(http_requests_total{job="api",code="200"}[5m])
~~~

An illustrative result has six series, all carrying <code>job="api"</code> and <code>code="200"</code>:

| <code>service</code> | <code>environment</code> | <code>region</code> | <code>instance</code> | Rate (req/s) |
|---|---|---|---|---:|
| checkout | prod | ap-southeast-1 | pod-a | 5 |
| checkout | prod | ap-southeast-1 | pod-b | 7 |
| checkout | prod | eu-west-1 | pod-c | 3 |
| checkout | staging | ap-southeast-1 | pod-s | 2 |
| payments | prod | ap-southeast-1 | pod-p1 | 9 |
| payments | prod | ap-southeast-1 | pod-p2 | 4 |

For brevity, call the result of <code>rate()</code> **V**. In practice V is an **instant vector**: at each evaluation timestamp, every element carries **one value** and **one label set**.

A full series might look like:

~~~text
{job="api", code="200", service="checkout",
 environment="prod", region="ap-southeast-1", instance="pod-a"}  5
~~~

In Prometheus, a series's identity is defined by its **metric name and entire label set**. Two different instances create two series even when <code>job</code>, <code>service</code>, and <code>environment</code> are identical. To combine two values into one, the engine must know **which labels are used to partition groups**.

### One Diagram for Both Choices

~~~mermaid
flowchart TD
    A["6 input series<br/>job, code, service, environment,<br/>region, instance"] --> B{"Choose label set<br/>for grouping"}
    B --> C["by(service, environment)<br/>KEEP ONLY these 2 labels"]
    B --> D["without(instance)<br/>DROP instance, KEEP all other labels"]
    C --> E["3 groups<br/>checkout/prod = 15<br/>checkout/staging = 2<br/>payments/prod = 13"]
    D --> F["4 groups<br/>checkout/prod/ap = 12<br/>checkout/prod/eu = 3<br/>checkout/staging/ap = 2<br/>payments/prod/ap = 13"]
~~~

The key difference: <code>by</code> is an **allowlist**; <code>without</code> is a **denylist**. Both evaluate **only over the labels actually present** in the input vector.

## 3. Official PromQL Aggregation Syntax

PromQL allows placing the modifier before or after the expression:

~~~promql
# Form 1: modifier before.
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)

# Form 2: modifier after, identical meaning.
sum(
  rate(http_requests_total{job="api"}[5m])
) by (service, environment)

# Cannot use both by and without in the same aggregation.
sum without (instance) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

General form:

~~~text
<aggregation> [by|without (<label_list>)] (<instant_vector_expression>)

or

<aggregation> (<instant_vector_expression>) [by|without (<label_list>)]
~~~

Common aggregation operators: <code>sum</code>, <code>avg</code>, <code>min</code>, <code>max</code>, <code>count</code>, <code>group</code>, <code>topk</code>, <code>bottomk</code>, <code>quantile</code>, <code>stddev</code>, <code>stdvar</code>, <code>count_values</code>.

<code>by</code>/<code>without</code> belong to the **aggregation operator**, not to a metric selector. Invalid:

~~~promql
# SYNTAX ERROR: by is not a modifier of a range selector.
rate(http_requests_total by (service)[5m])
~~~

Correctly place the modifier on the aggregation:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

## 4. <code>by</code>: Keeping Exactly the Listed Labels

Consider:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

Prometheus executes the logic:

1. Run <code>rate(...[5m])</code> to obtain six values at the evaluation timestamp.
2. For each element, extract the **values of the two labels** <code>service</code> and <code>environment</code> as the grouping key.
3. Put series sharing the same grouping key into the same group.
4. Sum the values within each group.
5. Return **one series per group**, preserving only the two listed labels.

Result:

| Output label set | Value (req/s) | Calculation |
|---|---:|---|
| <code>{service="checkout",environment="prod"}</code> | 15 | 5 + 7 + 3 |
| <code>{service="checkout",environment="staging"}</code> | 2 | 2 |
| <code>{service="payments",environment="prod"}</code> | 13 | 9 + 4 |

<code>region</code>, <code>instance</code>, <code>job</code>, and <code>code</code> are **all gone** from the result, even though they appeared on every input element and even though <code>job="api"</code> and <code>code="200"</code> had the exact same values across all series.

### Why Is a Uniform Label Still Dropped?

<code>by</code> **has no rule to "auto-keep a label if every element shares the same value"**. Only explicitly listed labels are kept. For example:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",environment="prod"}[5m])
)
~~~

Even though you filtered <code>environment="prod"</code> in the selector, the output **does not keep the environment label** because the modifier specifies only <code>service</code>. This matters greatly if the expression is used in an alert or recording rule: recipients may no longer know which environment produced the result.

To keep the environment in the output, write:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",environment="prod"}[5m])
)
~~~

### <code>by</code> as a Label-Set Projection

You can picture the operation as:

~~~text
input labels : {job, code, service, environment, region, instance}
by(service, environment)
output labels: {service, environment}
~~~

Values are summed across **groups sharing the retained label set**. Dropped labels cannot be queried back from the result in a subsequent filtering step.

## 5. <code>without</code>: Dropping Listed Labels and Keeping the Rest

Consider:

~~~promql
sum without (instance) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

Here Prometheus removes <code>instance</code> from the grouping key and output labels while keeping **all other present labels**. On the sample dataset, the result is:

| Output label set (abbreviated) | Value (req/s) | Calculation |
|---|---:|---|
| <code>{job="api",code="200",service="checkout",environment="prod",region="ap-southeast-1"}</code> | 12 | 5 + 7 |
| <code>{job="api",code="200",service="checkout",environment="prod",region="eu-west-1"}</code> | 3 | 3 |
| <code>{job="api",code="200",service="checkout",environment="staging",region="ap-southeast-1"}</code> | 2 | 2 |
| <code>{job="api",code="200",service="payments",environment="prod",region="ap-southeast-1"}</code> | 13 | 9 + 4 |

This time only the two pods sharing service, environment, and **region** are summed into one group; the pod in <code>eu-west-1</code> does not merge with <code>ap-southeast-1</code>. Thus <code>without(instance)</code> returns **four** groups, whereas <code>by(service, environment)</code> returns only **three**.

### When Multiple Labels Represent an Instance

A Kubernetes setup may attach:

~~~text
instance="10.0.2.5:8080"
pod="checkout-7cddc9-abc12"
container="app"
endpoint="metrics"
prometheus="central"
replica="a"
~~~

If you only write <code>without(instance)</code>, the labels <code>pod</code>, <code>container</code>, <code>endpoint</code>, and <code>replica</code> **remain**. Whenever <code>pod</code> differs, series **cannot collapse together** just because <code>instance</code> was dropped.

For example, to drop both <code>instance</code> and <code>pod</code>:

~~~promql
sum without (instance, pod) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Yet the remaining labels still have to be inspected. No operator "guesses" that you want to group by service if another label still distinguishes instances.

## 6. When Are <code>by</code> and <code>without</code> Equivalent?

The two expressions:

~~~promql
sum by (service, environment, region, job, code) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

and:

~~~promql
sum without (instance) (
  rate(http_requests_total{job="api",code="200"}[5m])
)
~~~

produce the same labels/groups **on the stated sample dataset**, because every input has only the labels:

~~~text
{job, code, service, environment, region, instance}
~~~

Dropping <code>instance</code> leaves exactly <code>{job,code,service,environment,region}</code>. However, if tomorrow instrumentation or discovery adds a <code>pod</code> label, the two expressions **are no longer equivalent**:

- <code>by(service, environment, region, job, code)</code> **drops the new `pod` label**.
- <code>without(instance)</code> **keeps the new `pod` label**, potentially splitting into more groups.

That is the difference between:

| Property | <code>by (...)</code> | <code>without (...)</code> |
|---|---|---|
| Label policy | **Allowlist** of labels to keep | **Denylist** of labels to drop |
| Adding a new label to input | Output label set stays unchanged if new label is not listed | New label is kept automatically unless added to the drop list |
| Use for dashboards with strict label contracts | Usually predictable | Must audit emerging labels |
| Use for recording rules preserving unknown metadata | May drop unlisted metadata | Often retains useful labels |
| Risk | Over-aggregating and losing needed labels | Under-aggregating and inflating output series count |

Neither option is **always better**. Choose based on the label contract and operational intent, not by "whichever PromQL is shorter".

## 7. <code>by ()</code>, <code>without ()</code>, and No Modifier

Three easily confused expressions:

~~~promql
sum(rate(http_requests_total{job="api"}[5m]))

sum by () (rate(http_requests_total{job="api"}[5m]))

sum without () (rate(http_requests_total{job="api"}[5m]))
~~~

Their semantics are:

| Expression | Grouping key | Result |
|---|---|---|
| <code>sum(v)</code> | Keeps no labels | One overall sum across input elements when data is present |
| <code>sum by () (v)</code> | **Empty** keep list | Also aggregates into a single labelless group |
| <code>sum without () (v)</code> | **Empty** drop list | Keeps every input label except the metric name, typically not merging series with distinct labels |

**Caution:** <code>without ()</code> **does not mean "drop all labels"**; it means "drop no ordinary labels". If the input has 100 instances with distinct `instance` labels, <code>sum without () (...)</code> will normally still return 100 groups.

When running <code>sum()</code> on an empty vector, Prometheus returns **no series** rather than a single series with value 0. Never build alerts assuming every empty `sum` evaluates to 0.

## 8. Metric Name After Aggregation and Missing Labels

### 8.1. The <code>__name__</code> Metric Name

Under current aggregation semantics, for standard aggregators like <code>sum</code>, <code>avg</code>, and <code>count</code>, both <code>by</code> and <code>without</code> **remove the metric name from the output label set**. For example:

~~~promql
sum by (service) (process_resident_memory_bytes)
~~~

The result can be represented as:

~~~text
{service="checkout"}  1048576000
{service="payments"}   524288000
~~~

The name <code>process_resident_memory_bytes</code> is no longer present on the instant result elements. With a recording rule, you **explicitly assign a new name** via the <code>record</code> field.

**Notable exception:** <code>topk</code>/<code>bottomk</code> preserve the selected elements and their original labels; do not mechanically apply the "all aggregations strip labels" rule to them. A later section covers this separately.

### 8.2. A Listed Label That Is Missing on Some Series

Suppose service A has a <code>region</code> label while service B does not because exporter/discovery is not standardized:

~~~text
{service="checkout",region="ap-southeast-1",instance="a"} 5
{service="checkout",region="ap-southeast-1",instance="b"} 7
{service="payments",instance="p1"}                       9
~~~

The query:

~~~promql
sum by (service, region) (up)
~~~

is just a **grouping syntax example**; to run against the values above, replace <code>up</code> with a metric carrying those corresponding labels/values. Crucially: Prometheus **does not assign <code>region="unknown"</code>** when a source label is absent. The output for the group lacking `region` simply has no `region` label.

To catch missing metadata, inspect target labels/discovery, add source metadata validation rules, or inject controlled labels during scrape/relabeling. Do not manually fabricate <code>region="prod"</code> or guess values just to make a panel look complete.

### 8.3. Dropped Labels Cannot Be Recovered

~~~promql
# After this step, only the service label remains.
sum by (service) (rate(http_requests_total[5m]))
~~~

You **cannot** apply <code>sum by (service, region)</code> to that result expecting Prometheus to reconstruct the merged regions. Per-region data was already aggregated away in the previous step.

When chaining aggregations, specify all dimensions to keep **from the very start**, or recompute from the detailed-label vector.

## 9. Aggregating Counters: <code>rate()</code> First, <code>sum()</code> Second

A mistake that causes dashboard spikes:

~~~promql
# SYNTAX ERROR with standard range selector usage:
rate(sum by (service) (http_requests_total)[5m])
~~~

A range selector's <code>[5m]</code> cannot be attached directly to the output of <code>sum()</code>. You can use a subquery to turn an instant expression into a range vector, but for **Counters**, running <code>rate()</code> on an already-summed Counter still breaks reset semantics.

Correct:

~~~promql
# req/s rate by service and environment.
sum by (service, environment) (
  rate(http_requests_total{job="api"}[5m])
)

# Same, keeping all other dimensions and dropping only instance/pod:
sum without (instance, pod) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

### Why Does Order Matter?

Suppose pod A's Counter increases from 900 to 950, while pod B restarts and its Counter resets from 600 to 10. If you sum the two raw counters into one series first, the sum drops sharply, even though that was **pod B's reset**, not a negative event for the service. Computing <code>rate()</code> (or <code>increase()</code>) individually per Counter lets Prometheus detect resets per instance before summing rates.

<code>sum by(service)(rate(...))</code> has units of **requests/second**, while <code>sum by(service)(increase(...[5m]))</code> has units of **request increase over 5 minutes**. The two result types must not share the same alert threshold.

### Do Not Mix Different Semantics

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    job="api",code=~"2.."
  }[5m])
)
~~~

This sums only 2xx HTTP statuses. If you omit the <code>code=~"2.."</code> selector, the result includes 4xx/5xx as well. Using <code>by(service,environment)</code> drops the <code>code</code> label from the output, which **does not mean it filters to 2xx**. Filter **before** aggregation, and group labels **after** selecting series.

## 10. Other Aggregation Operators Are Also Governed by the Label Set

Given input <code>up{job="api"}</code>, where each target has value 1 if the last scrape succeeded and 0 if it failed:

~~~promql
# How many targets per service still have up=1 at evaluation time?
sum by (service, environment) (
  up{job="api"}
)

# How many up series are observed per service,
# including series with value up=0?
count by (service, environment) (
  up{job="api"}
)

# Number of DOWN targets per service, by filtering up==0.
count by (service, environment) (
  up{job="api"} == 0
)

# Worst health state: 0 if at least one target is down.
min by (service, environment) (
  up{job="api"}
)

# Ratio of successful scrapes in the last scrape cycle:
# (does not reflect business uptime; does not account for absent targets).
avg by (service, environment) (
  up{job="api"}
)
~~~

Comparison:

| Operator | Result value | When to use |
|---|---|---|
| <code>sum</code> | Sum of elements in the same group | Traffic, capacity, count of UP targets |
| <code>count</code> | **Number of elements** in the group, not sum of values | Counting present series/targets |
| <code>avg</code> | Arithmetic mean of elements in the group | Per-instance average when meanings match |
| <code>min</code>/<code>max</code> | Lowest/highest value in the group | Worst case, peak, limits |
| <code>group</code> | 1 if the group has at least one element | Checking group existence by labels |
| <code>stddev</code>/<code>stdvar</code> | Spread of values within the group | Analyzing imbalance across instances |
| <code>quantile</code> | Quantile **across current vector elements** | Analyzing value distribution across instances, not request p95 |

### <code>count(up)</code> Is Not <code>sum(up)</code>

If a service has three targets with <code>up</code> values 1, 1, 0:

~~~text
count by(service)(up) = 3
sum by(service)(up)   = 2
avg by(service)(up)   = 2 / 3
~~~

This is a calculation **at a single timestamp**, not a 24-hour scrape success ratio. For historical views, use a range query or properly designed `_over_time` functions.

**Missing target note:** if a replica disappears from discovery and no longer has an <code>up</code> series, <code>count(up)</code> may drop while <code>avg(up)</code> may rise to 1; never conclude the system is fully healthy without comparing against the expected replica inventory.

## 11. <code>topk</code>, <code>bottomk</code>, and <code>count_values</code> Are Special Cases

### <code>topk</code> Does Not Collapse Values Like <code>sum</code>

~~~promql
# Top 3 highest-memory instances across the entire selected environment.
topk(3, process_resident_memory_bytes{environment="prod"})

# Top 3 highest-memory instances WITHIN EACH service.
topk by (service) (
  3,
  process_resident_memory_bytes{environment="prod"}
)
~~~

For <code>topk</code>, <code>by(service)</code> partitions the input into service groups **to select the top 3 inside each group**, but the selected elements retain their **original labels**, such as <code>instance</code> and <code>region</code>. This differs from <code>sum by(service)</code>, which returns one sum per service and drops unlisted labels.

Do not assume <code>topk by(service)(3, v)</code> returns "one series per service"; if every service has at least three instances, you can get **three series per service**.

In a **range query**, the top 3 members can change at every evaluation timestamp; never assume a Graph will show only three lines across the entire window. <code>topk</code> evaluates each step independently, so lines appear and disappear as rankings shift.

### <code>count_values</code> Counts by **Sample Value**

~~~promql
# Count up series with value 0 or 1, by service.
count_values by (service) ("scrape_value", up{job="api"})
~~~

The result can contain:

~~~text
{service="checkout",scrape_value="1"} 2
{service="checkout",scrape_value="0"} 1
~~~

<code>scrape_value</code> is a **new label** created from the **sample value** (0 or 1), not from an existing label name. If you want to count instances by a <code>version</code> label already exposed on the series, use:

~~~promql
count by (service, version) (up{job="api"})
~~~

Do not use <code>count_values("version", up)</code> to count the <code>version</code> label; it will put the value of <code>up</code> into a new label named <code>version</code> rather than reading the target's version label.

## 12. Histograms: Keep <code>le</code> with Classic Buckets

A classic latency histogram has series like:

~~~text
http_request_duration_seconds_bucket{service="api",instance="a",le="0.1"}
http_request_duration_seconds_bucket{service="api",instance="a",le="0.5"}
http_request_duration_seconds_bucket{service="api",instance="a",le="+Inf"}
...
~~~

To compute **service-wide** p95 on a classic histogram, typically use:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Role of the labels:

- <code>instance</code> is dropped so buckets with the same boundary are summed across pods.
- <code>service</code> and <code>environment</code> are kept to return a separate quantile per group.
- <code>le</code> (**less than or equal**) **must be preserved** across aggregation so <code>histogram_quantile</code> receives the full classic histogram structure.

A critical error:

~~~promql
# SEMANTIC ERROR for classic histogram:
# le label was dropped, so histogram_quantile has no bucket boundaries.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

<code>by(service)</code> in the wrong example drops <code>le</code>; buckets with different boundaries get summed together, leaving no bucket structure to estimate p95.

You can write this using <code>without</code> when you know the exact labels to drop:

~~~promql
histogram_quantile(
  0.95,
  sum without (instance, pod) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

However, if the output still carries <code>job</code>, <code>region</code>, <code>method</code>, <code>code</code>, or other labels, you are still computing **quantiles along those dimensions**, rather than a single service-wide p95. Therefore <code>by(service,environment,le)</code> is usually easier to scope when building service-level dashboards.

### Native Histograms: No <code>le</code> Needed

If the metric is a **native histogram**, buckets are stored inside the histogram sample itself rather than as separate float series distinguished by <code>le</code>. A common expression is then:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment) (
    rate(http_request_duration_seconds{
      environment="prod"
    }[5m])
  )
)
~~~

**Do not apply a native histogram query to a metric emitting only classic histograms, or vice versa.** Check actual data, versions, warnings/annotations, and the histogram semantics exposed by your client library.

### Mean Latency: Sum `_sum` and `_count` Before Dividing

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

This is the **observation-weighted mean**. Never take <code>avg()</code> of per-pod mean latencies and assume it is the service-wide mean latency if pods handle different traffic volumes.

## 13. Ratios and Binary Vector Matching: Must Group on the Same Dimensions

Example computing the HTTP 5xx ratio per service/environment:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    code=~"5..", environment="prod"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Both sides produce the **exact same output label set** <code>{service,environment}</code>, so vector division matches elements with identical label keys. It returns a ratio in <code>0..1</code> when the denominator is positive and metrics are complete.

Not as intended:

~~~promql
# Two sides have different label sets: numerator has region, denominator lacks region.
sum by (service, environment, region) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

With default binary vector matching, elements with different label sets **do not automatically match**. The result may be empty or missing expected groups, rather than Prometheus automatically "broadcasting" the service denominator down to each region.

### <code>on</code>/<code>ignoring</code> Do Not Replace <code>by</code>/<code>without</code>

Distinguish them:

| Syntax | Stage | Role |
|---|---|---|
| <code>sum by (service)</code> | Aggregation | **Combines elements** and determines output labels |
| <code>sum without (instance)</code> | Aggregation | Combines elements after dropping `instance` from the grouping key |
| <code>on (service)</code> | Binary vector matching | Selects labels used to **match two vectors** in a binary operation |
| <code>ignoring (instance)</code> | Binary vector matching | Ignores specific labels when **matching** two vectors |
| <code>group_left/group_right</code> | Binary vector matching | Allows one-to-many or many-to-one matching where appropriate |

The modifiers <code>on</code>, <code>ignoring</code>, and <code>group_left</code> do not sum values. Vector matching must also satisfy cardinality constraints; an ambiguous many-to-many match causes Prometheus to return an error. When the task is simply a per-service ratio, the easiest pattern to verify is to **aggregate both numerator and denominator to the exact same label set before dividing**.

### Zero Denominator or Absent Series

If a service has no traffic yet, the ratio sample may be undefined or empty. Never conclude "0% error rate" when there are no observations. Add a minimum traffic threshold if an alert requires statistical significance, and monitor scrape availability / missing series separately.

## 14. Multi-Level Aggregation: Dropped Labels Cannot Be Recovered

Suppose you want both total throughput by region and total throughput by service:

~~~promql
# Per service/environment/region.
sum by (service, environment, region) (
  rate(http_requests_total[5m])
)

# Per service/environment, summed across all regions.
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

Both compute from the detailed source. Once you have aggregated into:

~~~promql
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

running:

~~~promql
sum by (service, environment, region) (
  sum by (service, environment) (
    rate(http_requests_total[5m])
  )
)
~~~

**cannot restore the region label**. It was stripped in the inner layer; the outer aggregation has no knowledge of each region's contribution.

One dimension that usually **should be dropped** at the service overview level is <code>instance</code>/<code>pod</code>; meanwhile, <code>region</code>, <code>environment</code>, or <code>owner_team</code> may be needed for dashboards, incident triage, and alert routing.

### Do Not Sum Percentages and Divide by Group Count

Example:

~~~text
Pod A: 90 successes / 100 attempts = 90%
Pod B:  1 success   /   1 attempt  = 100%

avg(90%, 100%) = 95%            # Wrong if you want overall attempts
(90 + 1)/(100 + 1) = 90.10%     # Correct when weighted by attempts
~~~

With metrics, keep the **additive components** (numerator, denominator) until you aggregate to the full scope, and only then compute the ratio.

## 15. Design a Label Contract Before Choosing <code>by</code>/<code>without</code>

An observability label convention might include:

| Label | Role | Keep in service-level output? |
|---|---|---|
| <code>service</code> | Stable service name | Usually **yes** |
| <code>environment</code> | prod/staging/dev | **Yes**, to avoid mixing environments |
| <code>region</code> | Deployment location | Yes, if comparing regional incidents |
| <code>owner_team</code> | Owning team | Yes, if needed for alert routing |
| <code>job</code> | Scrape job name | Keep when jobs have distinct semantics |
| <code>instance</code>/<code>pod</code> | Current replica | Usually **drop** when aggregating to service level |
| <code>container</code>/<code>endpoint</code> | Collection endpoint details | Depends on metric; avoid accidental splits |
| <code>code</code>/<code>method</code> | HTTP classification | Keep for breakdown; drop for total |
| <code>user_id</code>, <code>request_id</code> | Dynamic/sensitive IDs | **Should never be a label** in the first place |

**Principle:** a label's presence does not mean it should be preserved. With <code>by</code>, you explicitly choose **the meaningful dimensions at the display layer**. With <code>without</code>, you explicitly choose **the dimensions to collapse**, accepting that all other dimensions remain.

### Metadata Conflicts from Service Discovery

Prometheus can add labels via <code>relabel_configs</code>, and instrumentation may emit labels with the same names. If two sources populate <code>service</code>/<code>environment</code> inconsistently, aggregation can merge wrongly or split wrongly. Establish a source of truth:

1. Service catalog / deployment metadata defines <code>service</code>, <code>environment</code>, <code>region</code>.
2. Exporters define metric semantic labels like HTTP <code>code</code>, <code>method</code>, <code>outcome</code>.
3. Relabeling standardizes them in the scrape pipeline under a unified contract.
4. Queries and recording rules use verified labels observed on Targets and in raw metrics.

Never "fix" label mismatches by writing <code>sum(v)</code> to strip all labels: that mixes traffic across regions, environments, or services and produces numbers that are arithmetically valid but **operationally wrong**.

## 16. <code>by</code>/<code>without</code> and TSDB Cardinality

An aggregation at **query time** can shrink the number of returned elements, say from 50,000 series down to 10:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

However, that **does not delete the 49,990 raw series from TSDB**. Prometheus still must store the ingested metrics and generally must read the input series to compute the result. <code>sum by</code> keeps output compact and reduces Grafana rendering work; it does not replace low-cardinality label design in instrumentation, metric relabeling, or retention.

Conversely, <code>without(instance)</code> can retain volatile labels such as <code>pod</code>, <code>revision</code>, or <code>path</code>, leaving output series count nearly as large as input series count:

~~~promql
# May return many series if pod/path/version remain.
sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

### When Adding a Recording Rule

A recording rule writes **precomputed series** into TSDB on every evaluation cycle:

~~~yaml
groups:
  - name: api-aggregation
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="api"
            }[5m])
          )
~~~

Here the output may be just a handful of series by <code>service/environment</code>, making dashboard queries lighter. However, a recording rule **adds new series** rather than deleting raw ones; losing `instance/region` in the recorded output also means you cannot use the recorded series to drill down along those dimensions.

### Adding a New Label Is a Data Change

If a release adds <code>region</code>, <code>owner_team</code>, or <code>version</code> to instrumentation:

- With <code>sum by(service,environment)</code>, the output schema remains stable as long as those two labels are present and accurate.
- With <code>sum without(instance)</code>, new labels appear in the output and **increase group count**, changing per-series values and the labels seen by alerting/Grafana.

This explains why in recording rules requiring high stability, <code>by</code> provides an explicit label contract; conversely, Prometheus's official recording rule conventions recommend intentional use of <code>without</code> to preserve useful unlisted labels. Balance **schema extensibility** against **consumer stability**.

## 17. Recording Rules: Naming and Preserving Important Labels

Example rule for total service throughput:

~~~yaml
groups:
  - name: checkout-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region, owner_team) (
            rate(http_requests_total{
              job="api"
            }[5m])
          )
~~~

The <code>owner_team</code> label is preserved if present on input, letting alerting keep track of ownership. If <code>owner_team</code> is omitted from <code>by</code>, the output loses that label even though all raw metrics carry it.

An alternative:

~~~yaml
groups:
  - name: checkout-recordings
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum without (instance, pod) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

With the <code>without</code> approach, check which dimensions remain, such as <code>code</code>, <code>method</code>, <code>region</code>, <code>endpoint</code>. The record name <code>job:http_requests:rate5m</code> is an **illustrative suggestion**, valid only if semantics/labels are truly job-level and the result does not accidentally split along another dimension.

### Maintenance Guidelines

- State the aggregation level clearly in the recording rule name or contract documentation.
- Inspect output labels in the Prometheus expression browser before release.
- Never switch <code>by</code> to <code>without</code> without verifying its impact on series count and Alertmanager labels.
- When ratios are needed, record the **rate numerator** and **rate denominator** components along the exact same dimensions, then divide.
- Keep query/rule tests in CI when possible; the examples here are STEP 4 documentation only.

## 18. Alerting Rules: Output Labels Drive Routing

Alertmanager commonly uses <code>service</code>, <code>environment</code>, <code>region</code>, <code>severity</code>, or <code>owner_team</code> to route, group, and render alerts.

Example:

~~~yaml
groups:
  - name: api-alerts
    rules:
      - alert: ServiceHttp5xxRateHigh
        expr: |
          sum by (service, environment, region, owner_team) (
            rate(http_requests_total{
              job="api",
              environment="prod",
              code=~"5.."
            }[5m])
          ) > 2
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx in {{ $labels.service }} / {{ $labels.region }}"
          description: "Check instances, dependencies, and recent deploys."
~~~

This uses an illustrative threshold of **2 errors/second**, not a default SLO. The alert output preserves <code>service</code>, <code>environment</code>, <code>region</code>, and <code>owner_team</code> so routing/annotations have the necessary metadata **assuming those labels actually exist on the metrics**.

Common mistake:

~~~promql
# This alerts across the entire input set, losing service and environment.
sum(rate(http_requests_total{code=~"5.."}[5m])) > 2
~~~

It sums errors across every service and environment matched by the selector. When the alert fires, the result has no labels identifying which service has the problem; responders must dig back into raw data.

### When to Alert at Service Level, Region Level, or Instance Level?

| Alert goal | Suggested label set |
|---|---|
| Errors across the **entire service** | <code>by(service,environment)</code> |
| Errors **per region** of a service | <code>by(service,environment,region)</code> |
| Errors **per instance** | Do not aggregate, or use <code>by(service,environment,instance)</code> |
| Errors by **owner team** | Keep <code>owner_team</code> and ensure clean metadata |

Alert scope should mirror triage and ownership. Alerting on every individual pod creates noise; collapsing all regions can mask a failing region. No single modifier fits all alerts.

## 19. Grafana: Legends, Template Variables, and Display Semantics

Grafana can plot each output series as a line, typically using labels in the legend:

~~~promql
# One line per service/environment.
sum by (service, environment) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)

# One line per service/environment/region.
sum by (service, environment, region) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
~~~

<code>$__rate_interval</code> is a **Grafana Prometheus datasource variable**, not raw PromQL syntax that runs verbatim in the expression browser. When testing directly in Prometheus, substitute an explicit window like <code>[5m]</code>.

Legends can use:

~~~text
{{service}} / {{environment}}
{{service}} / {{region}}
~~~

If a query uses <code>sum by(service)</code> while the legend writes <code>{{region}}</code>, <code>region</code> **is no longer** in the result, and Grafana cannot "read it back". Update the query to preserve <code>region</code> if you need a regional split, rather than editing only the legend.

### Plotting Traffic vs. Plotting Latency Requires Two Aggregation Patterns

~~~promql
# Throughput: sum rates, units remain requests/second.
sum by (service) (
  rate(http_requests_total[5m])
)

# Mean latency: ratio of total duration-rate to count-rate.
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Writing <code>avg by(service)(http_request_duration_seconds_sum)</code> and calling it latency is wrong because <code>_sum</code> is a cumulative Counter of total durations, not instantaneous average request duration.

## 20. Practice A: Using an Existing Prometheus Without Modifying Applications

Assume Prometheus is running at <code>http://localhost:9090</code> with a self-scrape job <code>job="prometheus"</code>. If the job has a different name, substitute the actual label.

### Step 1 — Verify the Source

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

Querying <code>up</code> shows which targets have series at the current time. Do not assume <code>job="prometheus"</code> if the environment uses different job names.

### Step 2 — Compare Three Aggregation Forms

~~~promql
# Total UP targets across present series.
sum(up)

# Total UP targets by job.
sum by (job) (up)

# Drop instance, but keep all remaining labels such as job/cluster.
sum without (instance) (up)
~~~

Compare the <code>result</code> of all three queries in the expression browser or via the API. With a single self-scrape Prometheus target, there are very few elements, so differences may not stand out yet. To practice <code>by</code>/<code>without</code>, test on a job with multiple instances/regions or use the sample table in Section 21.

### Step 3 — Compare Present Targets vs. Healthy Targets

~~~promql
# Count all observed up series, including up=0.
count by (job) (up)

# Count series where up equals 1.
count by (job) (up == 1)

# Count series where up equals 0.
count by (job) (up == 0)
~~~

The result of <code>count(...)</code> on an empty group is absent rather than 0; do not build ratios by dividing missing groups carelessly.

### Step 4 — Verify Output Labels via API

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum without (instance) (up)'
~~~

In the JSON response, inspect <code>data.result[].metric</code> to see which labels **are retained on each result**, and <code>data.result[].value</code> for the aggregated value. This is better than just reading a chart because legends can hide labels.

### Step 5 — Test Against Application Values

If the system exposes <code>http_requests_total</code>:

~~~promql
sum by (service, environment) (
  rate(http_requests_total[5m])
)

sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

Record the series counts and label sets, comparing them against labels added by service discovery and metric instrumentation. If a query returns nothing, check raw metrics/labels and scrape health before blaming aggregation.

## 21. Practice B: Hand Calculation with a Data Table

Use the six rows from Section 2 (req/s: 5, 7, 3, 2, 9, 4).

| Expression on V | Expected result | Explanation |
|---|---|---|
| <code>sum(V)</code> | <code>{} 30</code> | Sum 5+7+3+2+9+4 |
| <code>sum by(service)(V)</code> | checkout 17; payments 13 | Merges prod/staging and regions |
| <code>sum by(service,environment)(V)</code> | checkout/prod 15; checkout/staging 2; payments/prod 13 | Drops region/instance |
| <code>sum by(service,environment,region)(V)</code> | checkout/prod/ap 12; checkout/prod/eu 3; checkout/staging/ap 2; payments/prod/ap 13 | Keeps region |
| <code>sum without(instance)(V)</code> | Four groups like above **plus job/code** | Drops only instance |
| <code>count by(service)(V)</code> | checkout 4; payments 2 | Counts series |
| <code>max by(service)(V)</code> | checkout 7; payments 9 | Takes max value per service |
| <code>avg by(service)(V)</code> | checkout 4.25; payments 6.5 | Mean across series, not per-request latency |

**Exercise:** if a unique <code>pod</code> label is added to every row, which expressions keep the same results and which increase group count?

**Answer:** <code>sum by(service,...)</code> keeps only listed labels so its grouping key does not change from the new <code>pod</code> label; <code>sum without(instance)</code> preserves <code>pod</code> and splits every pod into its own group. <code>sum(V)</code> still yields 30 when values are unchanged.

## 22. Troubleshooting by Symptom Table

| Symptom | Common cause | Remediation |
|---|---|---|
| Grafana shows many lines despite `sum` | <code>without(instance)</code> retains <code>pod</code>, <code>region</code>, <code>method</code> | Inspect <code>data.result[].metric</code>; use explicit <code>by</code> or drop more labels |
| Single line, but prod and staging are mixed | <code>by(service)</code> dropped <code>environment</code> | Keep <code>environment</code> and filter environments |
| Alert lacks <code>owner_team</code> label | Aggregation <code>by</code> omitted owner | Retain owner or attach verified metadata |
| <code>sum without(instance)(...)</code> returns 1 series/pod | <code>pod</code> label still distinguishes series | Add <code>pod</code> to `without` or use explicit `by` |
| <code>histogram_quantile</code> returns empty/nonsense | Classic histogram dropped <code>le</code> label | Keep <code>le</code> in <code>by</code> |
| 5xx ratio query is empty | Numerator/denominator have mismatched labels after aggregation | Aggregate both to the exact same label set; check missing samples |
| Topk still displays <code>instance</code> | <code>topk</code> preserves labels of selected elements | Normal semantics, unlike `sum` |
| <code>count(up)</code> exceeds healthy target count | <code>count</code> counts <code>up=0</code> as well | Use <code>sum(up)</code> or <code>count(up==1)</code> |
| New exporter release inflates recording series | <code>without</code> automatically retains new labels | Review output label set and contract changes |
| Reduced labels in query, yet TSDB stays heavy | Query aggregation does not reduce raw ingestion | Fix instrumentation/cardinality at the source |
| Service rate spikes after pod restart | Counters were summed before `rate`/`increase` | Compute per-series `rate` first, then `sum` |
| Some groups vanish after scrape failures | No input series at evaluation timestamp | Check Targets, staleness, `absent`, inventory |

### Three-Question Checklist Before Fixing

1. **What are you grouping by?** Write down the exact output label set rather than saying "by service" vaguely.
2. **What are you computing?** Total throughput, weighted average, present target count, request p95, or max across pods all have distinct semantics.
3. **What happens when a group disappears?** An absent series differs from a zero-valued series; monitor target presence and metadata separately.

## 23. Self-Assessment Exercises and Answers

### Exercise 1 — What Labels Does <code>by</code> Keep?

Input has <code>{job,service,environment,region,instance}</code>; what labels does <code>sum by(service,environment)(v)</code> return?

**Answer:** only <code>service</code> and <code>environment</code>; drops <code>job</code>, <code>region</code>, <code>instance</code>, and metric name.

### Exercise 2 — What Labels Does <code>without</code> Drop?

Same input as above; what labels does <code>sum without(instance)(v)</code> return?

**Answer:** keeps <code>job</code>, <code>service</code>, <code>environment</code>, <code>region</code>; drops <code>instance</code> and metric name.

### Exercise 3 — Are the Two Forms Equivalent?

Are <code>sum by(service)(v)</code> and <code>sum without(instance)(v)</code> equivalent when input has only <code>service,instance</code>?

**Answer:** for that label set, **yes**. As soon as <code>region</code>, <code>job</code>, or <code>pod</code> is added, they are no longer equivalent.

### Exercise 4 — <code>sum without ()</code>

Does <code>sum without () (up)</code> strip all labels and return a single number?

**Answer:** no. The drop list is empty, so it **retains all ordinary labels** (dropping only the metric name); typically one group per target remains if target labels differ.

### Exercise 5 — <code>sum by ()</code>

How many groups does <code>sum by () (up)</code> return when input has 20 series?

**Answer:** normally one labelless group containing the sum of the 20 <code>up</code> values. If all 20 are 1, the sum is 20; if 3 targets have <code>up=0</code>, the sum is 17.

### Exercise 6 — Counting DOWN Targets

Does <code>count by(job)(up)</code> count only DOWN targets?

**Answer:** no. It counts all present <code>up</code> series; to count DOWN targets, filter <code>up == 0</code> before <code>count</code>.

### Exercise 7 — Counter Reset

Why write <code>sum by(service)(rate(requests_total[5m]))</code> instead of summing Counters before `rate`?

**Answer:** per-instance resets must be handled before aggregation; summing raw Counters allows an increase on another instance to mask a reset.

### Exercise 8 — Classic Histogram p95

You want service-wide p95. Is <code>sum by(service)(rate(duration_bucket[5m]))</code> sufficient?

**Answer:** no. You must keep <code>le</code> in the output of classic buckets, e.g. <code>sum by(service,le)(rate(duration_bucket[5m]))</code>, before calling <code>histogram_quantile</code>.

### Exercise 9 — Error Ratio

Numerator keeps <code>region</code> while denominator has only <code>service</code>. Is automatic matching safe?

**Answer:** no. Define the ratio on the exact same dimensions, aggregate both numerator and denominator with the same key, and check sample/traffic volume.

### Exercise 10 — <code>topk</code>

Does <code>topk by(service)(3, v)</code> mean one series per service?

**Answer:** no. It can select up to three series **within each service**, keeping the original labels of those three elements.

### Exercise 11 — Recording Rule

A rule has <code>sum by(service,environment)(...)</code>; you want alerts to route by <code>owner_team</code> present in raw metrics. What should you do?

**Answer:** update the recording rule contract to keep <code>owner_team</code> where appropriate, then test output/alerts; dropped labels cannot be recovered after aggregation.

### Exercise 12 — TSDB and Cardinality

<code>sum by(service)(v)</code> returns 5 series instead of 200,000; does raw TSDB immediately drop by 199,995 series?

**Answer:** no. Query aggregation only changes **query output**; raw metrics are still ingested and stored. To reduce cardinality, fix instrumentation, label design, metric relabeling, and retention policies.

### Exercise 13 — New Label After Deploy

All targets get a new <code>version</code> label. What happens to <code>sum by(service)(v)</code> and <code>sum without(instance)(v)</code>?

**Answer:** <code>by(service)</code> does not retain <code>version</code>; <code>without(instance)</code> retains <code>version</code>, potentially splitting groups by version and changing output series count.

### Exercise 14 — Uniform Label

All inputs have <code>job="api"</code>. Does <code>sum by(service)(v)</code> automatically keep <code>job</code>?

**Answer:** no; only labels listed in <code>by</code> are retained, even when <code>job</code> is uniform.

## 24. Deployment Checklist and References

Before promoting an aggregation query to production:

| Check item | Acceptance question |
|---|---|
| Correct input data? | Are metric, job, environment, and selected labels right? |
| Correct unit? | Rate/sec, window total, bytes, seconds, or ratio? |
| Correct output label set? | Is every key to keep/drop explicitly listed? |
| No mixing of environments/regions? | Are <code>environment</code>/<code>region</code> accidentally collapsed? |
| Enough alert routing labels? | Are <code>service</code>, <code>owner_team</code>, <code>severity</code> retained? |
| Counter ordering correct? | Is <code>rate/increase</code> before <code>sum</code>? |
| Histogram structure correct? | Classic keeps <code>le</code>, native omits <code>le</code>? |
| Ratio weighted properly? | Numerator/denominator aggregated before dividing? |
| Missing data handled? | Distinguishes 0 from absent and vanished targets? |
| New labels controlled? | Tested <code>without</code> behavior under schema changes? |
| Cardinality and TSDB stable? | Checked input series, output series, recording overhead? |
| Grafana legend valid? | Legend uses only labels present in the output? |

Official documentation:

- [Prometheus — Aggregation operators and by/without](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): syntax, label sets, <code>sum</code>, <code>avg</code>, <code>count</code>, <code>topk</code>, and output labels.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): recording rule naming, properly weighted ratio aggregation, and using <code>without</code> to preserve metadata.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, label selectors, and evaluation timestamps.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code>, and native histogram handling.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): inspecting <code>data.result[].metric</code> and <code>/api/v1/query</code> results.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): labels and annotations used to route and format alerts.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): stable label design, units, and cardinality.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): using PromQL, legends, and rate interval variables on dashboards.

**Conclusion:** <code>by</code> and <code>without</code> are not merely two shorthands for <code>sum</code>. <code>by</code> defines **which labels must be kept**, while <code>without</code> defines **which labels are removed**. The remaining label set is the grouping key, governing series count, aggregated values, and the operational context visible to Grafana, recording rules, or Alertmanager. Design the output label set around the real operational question, compute <code>rate()</code> before <code>sum()</code> for Counters, keep <code>le</code> when aggregating classic histograms, and aggregate ratio components along identical dimensions. Only then does Prometheus yield reliable signals across instances, regions, and environments without hiding critical context during an incident.
