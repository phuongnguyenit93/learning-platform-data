# count, count_values, and group to Observe Series Distributions

## Lesson Objectives

In the **Aggregations** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, we learn how to answer three seemingly similar questions that have distinct semantics:

- **`count`:** How many time series elements are **present** in an instant vector, per group?
- **`count_values`:** How many series carry the **same sample value**, and what is the distribution of those values under a chosen label?
- **`group`:** Which label groups **have at least one series**, regardless of count or sample value?

These three operators are useful when inspecting scrape outcomes, service discovery, relabeling, label/cardinality impact on TSDB, `up` status distribution, exporter health, and application version rollouts. They also support PromQL queries for recording rules, alerting rules, and Grafana dashboards. However, none of them, used alone, guarantees detection when a target vanishes from discovery.

After this lesson, you will be able to:

1. Distinguish **series count**, **series values**, **group presence**, and **observation count inside a histogram**.
2. Write `count(v)`, `count by (...) (v)`, and `count without (...) (v)`, and predict output sample count and surviving labels.
3. Write `count_values("label", v)` with `by` or `without` to build a frequency table of **sample values**, without confusing them with source label frequencies.
4. Write `group(v)` and its `by/without` variants to produce a **presence signal of 1** for populated groups.
5. Interpret results accurately for zero samples, `up=0`, empty vectors, stale samples, native histograms, and `bool` expressions.
6. Use these aggregations to investigate target distribution, version rollout distribution, scrape status, cardinality risks, and types of "No data".
7. Practice on Prometheus using `up`, hand-calculated sample datasets, and a PromQL lab without writing a custom exporter.

**Scope:** These are **aggregation operators on instant vectors**. This lesson is not intended to replace material on `rate`, vector matching, histogram quantile aggregation, or the full alerting pipeline.

## 1. Before Aggregating: What Does an Instant Vector Actually Contain?

Prometheus stores samples in time series identified by metric name and labels. At a single **evaluation timestamp**, a selector like:

```promql
up{job=~"api|node"}
```

returns an **instant vector** consisting of series with valid matching samples. Hypothetical example:

| Series | `job` | `instance` | `env` | `up` value |
| --- | --- | --- | --- | ---: |
| A | api | api-a:8080 | prod | 1 |
| B | api | api-b:8080 | prod | 0 |
| C | api | api-c:8080 | prod | 1 |
| D | node | node-a:9100 | prod | 1 |
| E | node | node-b:9100 | staging | 0 |

These are **five distinct elements** in the instant vector. An `up` value of 0 is still **a present sample**: it states that Prometheus knows the target and the most recent scrape failed. You cannot exclude B and E from the count merely because their sample value is 0.

```mermaid
flowchart LR
  D["Instant vector up<br/>A=1, B=0, C=1, D=1, E=0"] --> C["count<br/>count elements"]
  D --> V["count_values<br/>count by sample value"]
  D --> G["group<br/>mark group existence"]
  C --> O1["5 series total<br/>or grouped by job"]
  V --> O2["value=1: 3 series<br/>value=0: 2 series"]
  G --> O3["api: 1<br/>node: 1"]
```

On this sample set:

- `count(up{job=~"api|node"})` yields **5**.
- `count_values("scrape_value", up{job=~"api|node"})` returns two elements: frequency of `1` is **3** and `0` is **2**.
- `group by (job) (up{job=~"api|node"})` returns two elements: `{job="api"} 1` and `{job="node"} 1`.

**Counting elements**, **counting value frequencies**, and **marking group presence** are three separate goals.

### 1.1. "Series" in an Instant Query Does Not Equal All TSDB Series

`count(metric)` counts the elements present in **the instant vector result at evaluation time**. It does **not** measure every series ever stored in TSDB, old series still within retention, or every target that ought to exist per an inventory.

A series may not appear because:

- The selector does not match the metric name or labels.
- The target was removed from service discovery, dropped by relabeling, or never scraped.
- Data is no longer current due to staleness/lookback, with too much time elapsed since the last valid sample.
- A prior filtering operation removed the series.
- The query hit limits/cancellation or returned an error; in that case never treat a query error as a count of 0.

To inspect active TSDB head series, check internal metrics like `prometheus_tsdb_head_series` on the relevant Prometheus server, noting their own scope and caveats; they do not replace `count(metric)` for inspecting a specific metric family.

### 1.2. Input/Output Types of Aggregation Operators

Aggregation operators operate on an **instant vector** and return an **instant vector**. Output element count can be smaller because they group input elements.

```promql
count(up)
group(up)
count_values("observed", up)
```

By contrast, `up[5m]` is a **range vector**:

```promql
count(up[5m])
```

is not a valid way to count historical samples. To count scrape samples over 5 minutes **per series**, use:

```promql
count_over_time(up[5m])
```

`count_over_time` is a **range-vector function** returning an instant vector of sample counts within the window, distinct from the `count` aggregation.

## 2. General Syntax: `by` and `without`

PromQL supports the form:

```text
<aggregation> [by (<labels>) | without (<labels>)] (<vector-expression>)
```

`count_values` uniquely requires an extra **output label name** parameter as a string literal:

```promql
count_values("observed", up)
count_values by (job) ("observed", up)
count_values without (instance) ("observed", up)
```

Both modifier placements are valid, e.g.:

```promql
count by (job) (up)
count(up) by (job)
```

### 2.1. `by(...)` Keeps Exactly the Listed Labels

```promql
count by (job, env) (up)
```

Retains `job` and `env` in the result; drops `instance` and all other labels. Inputs sharing the same `(job, env)` pair are counted together.

With the five example series:

```text
{job="api",env="prod"}       3
{job="node",env="prod"}      1
{job="node",env="staging"}   1
```

### 2.2. `without(...)` Drops the Listed Labels

```promql
count without (instance) (up)
```

Drops `instance`, but **retains all other labels** present on the vector (except the metric name). In the example, `job` and `env` are ordinary labels, so the result groups by them—equivalent to `count by(job,env)(up)` only if inputs truly have nothing besides `job`, `instance`, and `env`.

In production, inputs may also carry `namespace`, `cluster`, `region`, `pod`, `service`, and other labels. Then:

```promql
count without (instance) (up)
```

is **not** equivalent to `count by(job,env)(up)`: every un-dropped label can still split groups further. That is why `by` is usually easier to control when building dashboards and recording rules with explicit label contracts.

### 2.3. What Happens Without `by` or `without`?

```promql
count(up)
group(up)
count_values("observed", up)
```

The aggregations run over **all input elements**, without splitting by `job`/`env`. For `count_values`, there is still one output **per distinct sample value**, carrying the added `observed` label.

### 2.4. Results Normally Drop the Metric Name

Aggregation operators like `count`, `group`, and `count_values` produce aggregated series that no longer carry the source metric's `__name__`. Labels preserved by `by/without` remain present; `count_values` adds the label representing the sample value.

Do not expect the output of `count by (job) (up)` to retain the name `up` and values 1/0. It is a new **unnamed** metric whose value is the series count, which can be named via a recording rule.

## 3. `count`: How Many Elements Are Present in Each Group?

Formal definition:

> `count(v)` returns the number of elements in the instant vector at evaluation time; if there are no elements, the result may have no samples.

Example with the five `up` series from Section 1:

```promql
count(up{job=~"api|node"})
```

Conceptual result:

```text
{} 5
```

Variants:

```promql
count by (job) (up{job=~"api|node"})
```

yields:

```text
{job="api"}  3
{job="node"} 2
```

And:

```promql
count by (job, env) (up{job=~"api|node"})
```

yields:

```text
{job="api",env="prod"}        3
{job="node",env="prod"}       1
{job="node",env="staging"}    1
```

### 3.1. `count` Counts Elements, Not Sample Values

Suppose two targets:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

Then:

```promql
count(up{job="api"})     # => 2
sum(up{job="api"})       # => 1
```

- `count`: **2 known series**, including the down target.
- `sum`: **1 successful scrape target** because `up` takes only 0 or 1.
- `avg` (outside primary focus): current scrape success ratio across the two known targets is 0.5, **not 50% uptime over time**.

If a target **vanishes from discovery**, it may no longer have an `up` series; `count` then drops from 2 to 1. There is not enough information in `count(up)` alone to determine whether the target removal was intentional without checking an expected inventory.

### 3.2. Counting Failed Targets

```promql
count by (job) (up == 0)
```

The `== 0` comparison (without `bool`) is a **filter**: it keeps only series where `up=0`. Then `count by(job)` counts them, giving the number of down targets **in each job that has at least one down target**.

With the initial input table:

```text
{job="api"}  1
{job="node"} 1
```

Conversely:

```promql
count by (job) (up)
```

counts all known targets, including down ones.

```promql
sum by (job) (up)
```

counts targets with `up=1`, given the 0/1 `up` metric.

### 3.3. Counting Series, Not Targets or Requests

Suppose an application exposes a Counter with `route` and `status` labels:

```text
http_requests_total{instance="a",route="/pay",status="200"} 2000
http_requests_total{instance="a",route="/pay",status="500"} 15
http_requests_total{instance="a",route="/cart",status="200"} 1800
```

```promql
count by (instance) (http_requests_total)
```

returns 3 for instance `a` because there are **three series with three distinct label sets**. It does **not** mean there were 3 HTTP requests; cumulative requests in this example total 3815 (assuming shared scope without resets or double-counting).

To measure requests/sec, use `sum(rate(http_requests_total[5m]))`; to get per-instance series count, use `count by(instance)(http_requests_total)`.

### 3.4. Without Input: Output Is Not 0

```promql
count(nonexistent_metric_for_this_lab)
```

When the selector is genuinely empty, the `count` aggregation returns an **empty vector**, not a sample with value `0`.

If you need a 0 signal for a known fixed group, design an expected-inventory supplement or handle display in the dashboard depending on the goal; never blindly treat "No data" as 0 when absence could indicate a critical failure.

## 4. `group`: Group Exists, Returned Value Is Always 1

`group(v)` emits a sample with **value 1** for **every group that has at least one element** at evaluation time. It ignores float/histogram values when determining the output value, yet **does not ignore the presence of a zero-valued sample**.

With the five sample series:

```promql
group by (job) (up{job=~"api|node"})
```

returns:

```text
{job="api"}  1
{job="node"} 1
```

Whether `api` has 3 instances and `node` has 2 instances, the result is still 1 per job. The 1 means "at least one element exists in this group", **not** "there is one instance" or "the job is healthy".

### 4.1. `group` Does Not Check Whether `up` Equals 1

```promql
group by (job) (up)
```

Returns `1` for any job with at least one `up` series, **even if all `up=0`**. To get groups **with at least one successfully scraped target**:

```promql
group by (job) (up == 1)
```

The `up == 1` filter drops down targets first, and then `group` returns 1 if any healthy target remains.

To get groups **with at least one down target**:

```promql
group by (job) (up == 0)
```

When a job has no down targets, that job **does not appear** in the output; it does not emit a 0 sample.

### 4.2. `group` Differs from `group_left` in Vector Matching

These two constructs have different jobs:

```promql
group by (job) (up)
```

```promql
# Vector matching example from another topic:
up * on(job) group_left(team) some_job_info
```

- `group(v)` is an **aggregation operator**, returning 1 when a group has elements.
- `group_left`/`group_right` are **matching modifiers** allowing many-to-one or one-to-many joins between two instant vectors.

Do not substitute `group_left` for `group by(...)` when you merely want to check whether a job has data.

### 4.3. When Is `group` Useful?

- Producing the set of `{job,env}` pairs currently emitting metrics, to compare active groups at a timestamp.
- Serving as a Grafana table signal: `1` means "group seen", without counting every target.
- Creating a pre-check condition for "at least one matching series exists".
- Avoiding large metric sample numbers in a display when only presence matters.

**Limitation:** `group` alone does not detect groups **that ought to exist but disappeared**. It only knows which groups **currently have data**. To monitor mandatory groups, compare against an expected list or write `absent(...)` checks for specific identities.

## 5. `count_values`: Frequency of Each **Sample Value**

`count_values(l, v)` returns **one series per distinct sample value** present in `v` at evaluation time. The new label has the name specified by `l`, and **the label value is the string representation of the sample value**. The numeric value of each resulting series is **the count of input elements carrying that sample value**.

Syntax:

```promql
count_values("observed", up)
count_values by (job) ("observed", up)
```

Here `"observed"` is **the output label name written as a string literal**, not a metric name and not an existing label name to read. Pick a fresh name that does not collide with the grouping labels you want to keep so readers are not confused.

With the five `up` series:

```text
up{job="api",instance="api-a:8080"}  1
up{job="api",instance="api-b:8080"}  0
up{job="api",instance="api-c:8080"}  1
up{job="node",instance="node-a:9100"} 1
up{job="node",instance="node-b:9100"} 0
```

Query:

```promql
count_values("scrape_value", up{job=~"api|node"})
```

Output:

```text
{scrape_value="1"} 3
{scrape_value="0"} 2
```

And:

```promql
count_values by (job) ("scrape_value", up{job=~"api|node"})
```

Output:

```text
{job="api",scrape_value="1"}  2
{job="api",scrape_value="0"}  1
{job="node",scrape_value="1"} 1
{job="node",scrape_value="0"} 1
```

**Explanation:** Prometheus partitions by `job` first, then counts the frequencies of **sample values** inside each job. The `instance` label is dropped because `by(job)` does not preserve it.

### 5.1. `count_values` Does Not Group by Series Label Values

Suppose a build-info metric:

```text
app_build_info{job="api",instance="a",version="1.2.0"} 1
app_build_info{job="api",instance="b",version="1.2.0"} 1
app_build_info{job="api",instance="c",version="1.3.0"} 1
```

Writing the following misses the goal:

```promql
count_values("version_seen", app_build_info)
```

All three sample values are **1**, so the output is merely `{version_seen="1"} 3`. It does **not** output frequencies of versions `1.2.0` and `1.3.0`, because the version is stored in a **label**, not in the sample value.

Correct way to count instances by the **version label**:

```promql
count by (version) (app_build_info)
```

Result:

```text
{version="1.2.0"} 2
{version="1.3.0"} 1
```

If both `job` and `version` matter:

```promql
count by (job, version) (app_build_info)
```

**Rule of thumb:**
- Values whose distribution you want are in the **sample value** → `count_values`.
- Values whose distribution you want are in a **label value** → `count by(label)`.

### 5.2. Use with Numeric Status and Version Codes

A Gauge taking only values **0, 1, 2** representing queue or readiness state:

```text
legacy_worker_state{instance="a",pool="email"} 0
legacy_worker_state{instance="b",pool="email"} 1
legacy_worker_state{instance="c",pool="email"} 1
legacy_worker_state{instance="d",pool="email"} 2
```

```promql
count_values by (pool) ("state_value", legacy_worker_state)
```

returns:

```text
{pool="email",state_value="0"} 1
{pool="email",state_value="1"} 2
{pool="email",state_value="2"} 1
```

The function **does not know** whether 0, 1, 2 mean offline/online/degraded; business meanings must come from metric docs or dashboard value mappings. Do not turn state codes into a `state_value` label if the values can grow unboundedly.

### 5.3. `count_values` Can Explode Output Series Count

On near-continuous metrics like `process_resident_memory_bytes`, every instance typically has a **different** float value. Running:

```promql
count_values("bytes_seen", process_resident_memory_bytes)
```

can produce nearly **one output series per instance**, with a `bytes_seen="..."` label changing continuously over time. If stored via a recording rule, each new float value creates a **new label and new series** in TSDB, causing high cardinality/churn.

`count_values` fits **values drawn from a small, discrete semantic set**: `up` (0/1), finite status codes, finite integer build numbers, or numeric enum states.

When you need the distribution of a continuous measurement, consider:
- Using proper histograms from instrumentation rather than converting every float into a label.
- Creating **bins** via rounding/bucketing **before** `count_values` if clearly defined for the domain (and verify sample type).
- Avoiding recording rules over distributions that change on every scrape if they generate too many series.

## 6. All Three Aggregations on the Same Data: Reading Output Correctly

Based on the five `up` series at the start of the lesson, compare:

| Expression | Conceptual result | Question answered |
| --- | --- | --- |
| `count(up)` | `{} 5` | How many target series are currently known? |
| `count by(job)(up)` | api:3, node:2 | How many series per job? |
| `count by(job)(up==0)` | api:1, node:1 | How many down targets per job **that has a down target**? |
| `sum by(job)(up)` | api:2, node:1 | How many successful scrapes per job? |
| `group(up)` | `{} 1` | Is there at least one `up` series? |
| `group by(job)(up)` | api:1, node:1 | Which jobs currently have `up` series? |
| `group by(job)(up==1)` | api:1, node:1 | Which jobs have at least one UP target? |
| `count_values("v",up)` | v="1":3, v="0":2 | Overall distribution of scrape values 1/0? |
| `count_values by(job)("v",up)` | api/1:2, api/0:1, node/1:1, node/0:1 | Distribution of 1/0 per job? |

These results are **hypothetical outputs** at a single evaluation timestamp; live environments may have extra labels or different target counts.

### 6.1. Cross-Checking with Three Questions

Before writing an aggregation query, ask yourself:

1. **What unit is being counted?** Series, targets, sample values, or group presence?
2. **Which labels partition the groups?** `job`, `instance`, `env`, `namespace`, `service`, or everything?
3. **Is the input filtered properly?** `up==0`, `up==1`, `{job="api"}`, `rate(...)`, or a selector that might return an empty vector?

A syntactically valid PromQL expression can still return the wrong number for the business question if the "unit of counting" is misunderstood.

### 6.2. Do Not Use `count_values` in Place of `count` When Value Distribution Is Unneeded

If you only want "how many series are present?", `count(metric)` is clearer, returns fewer elements, and creates no dynamic labels from sample values.

If you only want "which `job` groups exist?", either `group by(job)(metric)` or `count by(job)(metric)` tells you which groups are present, but:
- `group` outputs 1 with presence/absence semantics.
- `count` preserves the exact series count.
- `count_values` is unnecessary unless you truly want a **frequency histogram of sample values**.

## 7. Effect of `by` and `without` on Multi-Dimensional Distributions

Consider six series of an HTTP Counter:

```text
http_requests_total{job="api",instance="a",env="prod",route="/pay",status="200"} 1200
http_requests_total{job="api",instance="a",env="prod",route="/pay",status="500"} 20
http_requests_total{job="api",instance="a",env="prod",route="/cart",status="200"} 900
http_requests_total{job="api",instance="b",env="prod",route="/pay",status="200"} 1050
http_requests_total{job="api",instance="b",env="prod",route="/pay",status="500"} 15
http_requests_total{job="api",instance="b",env="prod",route="/cart",status="200"} 800
```

There are **six series**, whereas the cumulative HTTP request total illustrated is much larger. The queries:

| Expression | Result | Meaning |
| --- | --- | --- |
| `count(http_requests_total)` | 6 | Number of present time series |
| `count by(instance)(http_requests_total)` | a:3, b:3 | Number of series on each instance |
| `count by(route)(http_requests_total)` | /pay:4, /cart:2 | Number of series on each route |
| `count by(status)(http_requests_total)` | 200:4, 500:2 | Number of series carrying each status label |
| `group by(route)(http_requests_total)` | /pay:1, /cart:1 | Which routes have at least one series |
| `count without(instance,status)(http_requests_total)` | Grouped by all remaining labels | Prone to splitting when source labels change |

**Do not confuse:** `count by(status)(http_requests_total)` counts the number of **time series label sets** with status 200/500, not the number of HTTP responses.

To measure **request rate by HTTP status**, process the Counter values:

```promql
sum by (status) (
  rate(http_requests_total[5m])
)
```

### 7.1. `by` Creates a Predictable Output Label Contract

```promql
count by (job, env) (up)
```

retains only `job` and `env`, regardless of whether future service discovery adds `zone`, `team`, `namespace`, or `pod_uid`. This is helpful for recording rules that require a fixed output label set.

By contrast:

```promql
count without (instance) (up)
```

retains **every label not explicitly dropped**. A new label like `pod_uid` splits groups, altering dashboard row counts or adding unexpected distribution dimensions to a rule meant to count by `job`.

### 7.2. Nested Aggregations to Count Distinct Groups

Count the number of jobs **with at least one `up` series**:

```promql
count(group by (job) (up))
```

`group by(job)` produces one element with value 1 for each job that has samples, and then `count` counts those elements. That is **the number of distinct jobs present**, not the number of targets.

You could write:

```promql
count(count by (job) (up))
```

and get the same group count, though `group` expresses "presence only" more clearly.

Count distinct services with metrics in each namespace (assuming `up` carries both labels):

```promql
count by (namespace) (
  group by (namespace, service) (up)
)
```

The `group` step creates one element per `(namespace, service)` pair with samples; the `count by(namespace)` step counts those pairs per namespace.

### 7.3. Grouping Modifiers Are Not Filter Conditions

```promql
count by (job) (up)
```

does not filter to job `api`; it keeps the `job` label for grouping. To filter:

```promql
count by (job) (up{job="api"})
```

`{job="api"}` is the input filter condition.

## 8. The `bool` Trap When Counting UP/DOWN Targets

For `up`, **1** means the last scrape succeeded, and **0** means it failed. `up` is present for targets still tracked by Prometheus.

### 8.1. Normal Comparison: Filter First, Then Count

```promql
count by (job) (up == 0)
```

The `==0` comparison without `bool` drops `up=1` elements; it keeps only `up=0`. Then `count` counts DOWN targets. A job with **no DOWN targets** normally produces **no output row**, rather than a row with 0.

### 8.2. `bool` Comparison: Keeps Both True and False Elements

```promql
up == bool 0
```

returns sample value **1** for DOWN targets and **0** for UP targets, yet **both remain present elements**.

Consequently:

```promql
count by (job) (up == bool 0)
```

counts **every target with `up`**, not just DOWN ones.

If you want the DOWN count **plus a 0 row** for jobs that have targets and are all UP:

```promql
sum by (job) (up == bool 0)
```

Suppose job `api` has `up=[1,0,1]` and job `node` has `up=[1,1]`:

```text
count by(job)(up == 0):      api=1; node has no row
sum by(job)(up == bool 0):   api=1; node=0
count by(job)(up == bool 0): api=3; node=2
```

If a **job has no `up` series at all**, neither `sum` nor `count` produces a 0 sample for that job. "No data" differs from "has data with zero DOWN".

### 8.3. `group` and `bool` Share the Same Trap

```promql
group by (job) (up == 1)
```

returns 1 for jobs **with at least one UP target**; all-DOWN groups are filtered out.

However:

```promql
group by (job) (up == bool 1)
```

returns 1 for **every job with `up`**, even jobs where every target is DOWN, because the zero samples produced by `bool` still exist.

**Rule:** `group` and `count` care whether an element **exists**, not whether its value is 0 or 1.

## 9. Vanished Series: `absent`, Staleness, and Expected Inventory

### 9.1. `count` Observes Only What Is Present

Suppose service `checkout` has three declared targets:

```text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 1
up{job="checkout",instance="c"} 1
```

After target `c` is removed from service discovery, `c`'s time series becomes **stale** and disappears from instant queries. Then `count by(job)(up{job="checkout"})` drops from 3 to 2.

This could be:
- A valid scale-down from three to two replicas.
- A broken inventory that accidentally dropped a target that should still run.
- New selector/relabeling rules dropping the target.
- A newly rolled-out target not yet scraped.

You cannot determine the cause from a single `count` number alone. Compare against the source of truth for **expected replica count** or service inventory.

### 9.2. `absent` Detects Completely Empty Selectors

```promql
absent(up{job="checkout"})
```

returns one element with value 1 if the instant vector selector is empty; if any series remains, `absent` returns an empty vector. By contrast:

```promql
count(up{job="checkout"})
```

returns the count when series exist, yet **is also empty** when there is no input.

Therefore, if a job **must always have targets**, an alert using `absent(up{job="checkout"})` catches complete disappearance that `up == 0` misses.

If only one of three targets vanishes, `absent(up{job="checkout"})` stays empty because two targets remain. Detecting a missing single replica requires a reliable expected-count source and matching labels, such as `kube-state-metrics` when deployed.

### 9.3. Zero Sample vs. Stale Sample

| Condition | `up` in instant query | Effect on aggregation |
| --- | --- | --- |
| Target active, scrape succeeded | Sample 1 | `count` counts 1; `group` emits group |
| Target active, scrape failed | Sample 0 | `count` still counts 1; `group` still emits group |
| Target removed from discovery | May have no current series | Does not contribute to count/group/count_values |
| Job has no targets yet | Empty selector | Aggregations do not produce a 0 row |
| Input contains only zero samples | Elements exist | `count` still counts; `group` still returns 1 |

When `count` drops or a group vanishes, check **Service Discovery**, **Targets**, `/api/v1/targets?state=any`, and scrape logs—do not rely solely on a Grafana chart.

### 9.4. Do Not Use Zero Fallback to Mask Missing Status

You may encounter:

```promql
count(up{job="checkout"}) or vector(0)
```

This can be useful when a widget explicitly wants to show 0 for **a single known job** when no series exist. However, `or` is a set operator, not part of `count`, and the fallback output has a different label set unless you attach matching labels yourself.

If the scrape or Prometheus query pipeline breaks, defaulting missing results to zero can mislead viewers into reading "zero valid instances" instead of "unable to query data". Only use fallbacks when cases are clearly distinguished and independent source health monitoring exists.

## 10. Native Histograms and Classic Histograms: Counting Series vs. Counting Observations

Modern Prometheus supports **float samples** and **native histogram samples**. Per official docs, `count`, `group`, and `count_values` all support native histogram samples.

### 10.1. A Native Histogram Is One Instant Vector Element

A native histogram may summarize thousands of observations, yet at a single evaluation timestamp it is **one element** in the instant vector.

```promql
count(http_request_duration_seconds)
```

counts the number of present native histogram **series**, not the total requests recorded inside them.

To read the **observation count inside native histograms**:

```promql
histogram_count(http_request_duration_seconds)
```

To get observations/second of a native histogram Counter:

```promql
sum by (job) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
```

This formula works only if `http_request_duration_seconds` actually contains compatible native histogram Counter samples.

### 10.2. Classic Histograms Emit Multiple Float Series by `le`

Suppose:

```text
http_request_duration_seconds_bucket{job="api",le="0.1"}  20
http_request_duration_seconds_bucket{job="api",le="0.5"}  90
http_request_duration_seconds_bucket{job="api",le="+Inf"} 100
http_request_duration_seconds_count{job="api"}           100
http_request_duration_seconds_sum{job="api"}             18
```

```promql
count(http_request_duration_seconds_bucket{job="api"})
```

returns 3 because there are three float bucket series, **not 100 requests**.

To compute observation rate/second from a classic histogram:

```promql
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

Do not apply `count_values` to bucket values to compute latency quantiles. Use `histogram_quantile` on bucket rates according to histogram semantics.

### 10.3. `count_values` Supports Native Histograms, at High Cardinality Cost

With histogram samples, `count_values("shape_value", metric)` uses a compact string representation of the **histogram sample** as the output label value.

Continuously changing histograms produce highly variable label values. Storing the result in a recording rule is usually **inappropriate** because it generates many series with long, unstable labels. Use dedicated histogram functions for distribution statistics.

`group by(service)(native_histogram_metric)` merely returns 1 for each service **with at least one sample**, proving nothing about latency or throughput quality.

## 11. Cardinality: Measure by Scope and Avoid Creating Labels from Random Floats

A metric with four dimensions:

- 20 instances
- 15 routes
- 5 HTTP status groups
- 4 methods

can create up to **20 × 15 × 5 × 4 = 6,000 series**, if every combination occurs. Adding a `request_id` label with many values causes series counts to explode.

### 11.1. Inspecting with `count` and `group`

```promql
# Series count for a metric, per service.
count by (service) (
  http_requests_total{job="checkout"}
)

# Series count per instance, helping spot instances generating too many labelsets.
count by (instance) (
  http_requests_total{job="checkout"}
)

# Series count per route.
count by (route) (
  http_requests_total{job="checkout"}
)

# Number of distinct (service, route) pairs with data.
count(
  group by (service, route) (
    http_requests_total{job="checkout"}
  )
)
```

These expressions count **current series within the selected metric scope**, not every series in TSDB.

### 11.2. Do Not Use `count_values` on Continuously Varying Gauges

Example requiring caution:

```promql
count_values("memory_bytes_seen", process_resident_memory_bytes)
```

Each instance can have a different byte value on every scrape, causing the output to mint **new labels from memory values**. Storing that in a recording rule or using it in long-lived dashboards drives cardinality/churn and is hard to interpret.

To know how many process samples are present:

```promql
count by (job) (process_resident_memory_bytes)
```

To know average/peak memory usage:

```promql
avg by (job) (process_resident_memory_bytes)
max by (job) (process_resident_memory_bytes)
```

These are different questions; choose the aggregation matching your intent rather than applying `count_values` to every metric.

### 11.3. `prometheus_tsdb_head_series` Is Not `count(metric)`

`prometheus_tsdb_head_series` is an internal metric tracking the number of series in a Prometheus TSDB head. It has its own scope and lifecycle timing, and can include series no longer present in a specific instant-vector selector.

- `count(up)`: number of `up` series present at query time.
- `count(http_requests_total)`: number of `http_requests_total` series present in that selector.
- `prometheus_tsdb_head_series`: number of series in the server's TSDB head, not limited to one metric name.
- Targets list in Service Discovery: number of addresses from discovery, potentially including dropped unscraped targets.

Do not report "total Prometheus cardinality" using `count(up)`. For TSDB-wide profiling, use dedicated metrics/tools and state the scope clearly.

## 12. Applications in Service Discovery and Multi-Instance Systems

Counting operators become particularly useful alongside labels from static/file/HTTP/Kubernetes service discovery and target relabeling.

### 12.1. Observing Known Targets by Environment

```promql
count by (env, job) (up)
```

Produces one sample for each `(env, job)` pair with at least one target known to Prometheus. If a target is dropped via `drop` in `relabel_configs`, it has no `up` series and does not contribute to the count, though it may still appear in the dropped targets list via the API.

When suspecting missing targets, cross-check:

- HTTP SD response or file target list, if used.
- Service Discovery / Targets pages in Prometheus.
- `/api/v1/targets?state=any` to inspect both active and dropped targets.
- Per-instance `up` after scrape.

If you only need to know **which services have at least one target** carrying a non-empty `service` label, without counting targets:

```promql
group by (service) (up{service!=""})
```

The output returns one sample with value `1` per service with data, **even when all targets in that service have `up=0`**. It is a group-presence signal, not a health check. To find services with at least one successfully scraped target, add `up{service!=""} == 1` before `group`. If discovery does not attach `service`, the query finds nothing; verify actual labels via the API.

### 12.2. Scrape Status Distribution by Zone

```promql
count_values by (zone) (
  "scrape_value",
  up{job="node-exporter"}
)
```

When `zone` is present and `up` samples are 0/1, the output breaks down successful/failed target counts by zone. If a zone has **no targets at all**, there is **no row** for that zone.

`group by(zone)(up)` also lists only zones that have at least one series. To verify every required zone has an exporter, you need an expected zone list from an external source.

### 12.3. Distinct Services with Metrics per Namespace

```promql
count by (namespace) (
  group by (namespace, service) (
    up{namespace!=""}
  )
)
```

Condition: `up` must consistently carry `namespace` and `service`. If service identity lives under `app` or similar, adjust the selector to match real data.

The `group` step emits **one element for each `(namespace, service)` pair** with data. The `count` step counts those pairs per namespace. The result does **not** prove services are healthy; `up=0` targets still make the group appear.

To restrict to groups **with at least one successful scrape**:

```promql
count by (namespace) (
  group by (namespace, service) (
    up{namespace!=""} == 1
  )
)
```

All-DOWN groups have no elements after filtering and are excluded from the count.

### 12.4. Version Distribution After a Spring Boot Rollout

Suppose every Spring Boot instance exposes an info series:

```text
app_build_info{service="checkout",instance="a",version="2.4.0"} 1
app_build_info{service="checkout",instance="b",version="2.4.0"} 1
app_build_info{service="checkout",instance="c",version="2.5.0"} 1
```

To count series by the **version label**:

```promql
count by (service, version) (
  app_build_info{service="checkout"}
)
```

Result: version `2.4.0` has two series, `2.5.0` has one series.

Running `count_values("v", app_build_info)` sees only sample value 1 with frequency 3, **blind to the two versions** because version lives in a label. To check whether a rollout completed, compare this distribution against the release target and expected replica count.

### 12.5. Inspecting Series Count by Route, Not Request Rate

```promql
count by (route) (
  http_requests_total{service="checkout"}
)
```

counts the number of label sets containing each route. Meanwhile:

```promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

is the request rate per second. Both queries can share the exact same output label set yet have **completely different units and meanings**. Title and set units on Grafana panels so readers cannot confuse them.

## 13. Recording Rules, Alerting Rules, and Grafana

### 13.1. Recording Rules Storing Series Counts per Job

Example:

```yaml
groups:
  - name: scrape-target-inventory
    interval: 30s
    rules:
      - record: job:target_series:count
        expr: count by (job) (up)

      - record: job:targets_up:count
        expr: sum by (job) (up)

      - record: job:targets_down:count
        expr: sum by (job) (up == bool 0)

      - record: job:has_target:group
        expr: group by (job) (up)
```

These expressions cover targets that currently have `up`. `job:target_series:count` gives the `up` series count per job, while `job:targets_up:count` and `job:targets_down:count` leverage the 0/1 semantics of `up`.

**Costs and limitations:**

- Recording rules write new series into TSDB every group `interval`; do not create rules by default for trivial aggregations.
- Series for a job that vanishes from the input stop being emitted rather than producing a zero row for that job.
- Avoid vague names like `target_count` without scope and meaning; follow a consistent naming convention and document alerts/panels.

Validate rules with `promtool check rules <file>` in real deployments, and ensure the rule file is loaded in `prometheus.yml`. The snippet above illustrates only the YAML group structure, not a full Prometheus/Alertmanager configuration.

### 13.2. Alerting on a Down Target vs. Losing an Entire Job

```yaml
groups:
  - name: scrape-presence
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout target {{ $labels.instance }} failed to scrape"

      - alert: CheckoutJobMissing
        expr: absent(up{job="checkout"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "No checkout targets observed by Prometheus"
```

- `CheckoutTargetDown` produces an element only when **the target is still in discovery but fails scrapes**.
- `CheckoutJobMissing` fires when **no `up` series remain at all** for the job.
- One target out of three disappearing may escape both alerts above. That is an **expected inventory** problem, not something `count` alone immediately flags.

### 13.3. Alerting on a Minimum Count

If a service contract states `checkout` must have at least three known targets:

```promql
count(up{job="checkout"}) < 3
```

When one or two targets exist, the condition returns a matching element. However, when **zero targets remain**, `count` returns an empty vector, leaving **no element to alert on**.

You therefore also need a way to catch zero input:

```promql
absent(up{job="checkout"})
```

or compare against an expected inventory materialized as an appropriate metric. In this minimal setup, use **two complementary alert rules**: one for `count < 3` and one for `absent`. Real deployments must decide deduplication/routing and environment-specific conditions.

### 13.4. Grafana Dashboards: Table, Stat, or Time Series

| Display question | Suitable query | Visualization |
| --- | --- | --- |
| Known targets by job | `count by(job)(up)` | Table/Stat |
| UP targets by job | `sum by(job)(up)` | Table/Stat |
| DOWN targets including zero for present jobs | `sum by(job)(up==bool 0)` | Table |
| UP/DOWN distribution by job | `count_values by(job)("scrape_value",up)` | Table or stacked bar by `scrape_value` |
| List of services with metrics | `group by(service)(up)` | Table (value 1) |
| Series distribution by HTTP route | `count by(route)(http_requests_total)` | Top table |
| Request rate by route | `sum by(route)(rate(http_requests_total[5m]))` | Time series |

If a row vanishes from a table, do not rush to enable "No data → 0". Determine whether it is a valid state (no instances remain) or a sign of discovery/scrape/query trouble.

**Range queries:** Grafana may run the same expression across many timestamps. `count by(job)(up)` then becomes **the time series of known target counts over time**, not "total distinct targets seen over the whole window". A job's series can disappear and reappear across steps.

## 14. Minimal Lab Running Directly on Prometheus

This lab requires no new exporter. You can use a Prometheus server scraping itself or a few other targets.

### 14.1. Create a Self-Scrape Target if Needed

Example `prometheus.yml` for a lab environment—**do not overwrite a running configuration** that already has jobs:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

If Prometheus runs inside a container, `127.0.0.1:9090` refers to the **Prometheus container's own** network namespace. Self-scraping port 9090 in the same process works if the server binds to the right address; if running across separate VMs/containers, verify actual topology.

Validate the configuration with:

```bash
promtool check config prometheus.yml
```

Then start/reload Prometheus per lab procedures, open the Targets view, and wait for at least one successful scrape.

### 14.2. Practicing with `up`

Run each query in the Prometheus expression browser or Grafana Prometheus datasource:

```promql
up

count(up)

count by (job) (up)

sum by (job) (up)

group by (job) (up)

count_values("observed", up)

count_values by (job) ("observed", up)
```

If the lab has only one healthy `prometheus` target, you will see `up=1`, `count(up)=1`, `group by(job)(up)` showing one row `prometheus=1`, and `count_values` showing `observed="1"` with count 1. With multiple targets, results depend on all present targets.

### 14.3. Creating a Controlled DOWN Target

You can add a **lab loopback** address guaranteed to have no listening service, e.g.:

```yaml
scrape_configs:
  - job_name: demo-down
    scrape_interval: 15s
    static_configs:
      - targets:
          - "127.0.0.1:19999"
```

This illustrates **appending a job to the existing `scrape_configs` list**, not creating a second root key. Do this only in a lab environment, after verifying nothing listens on port 19999.

After reloading and letting the scrape fail:

```promql
up{job="demo-down"}

count by (job) (up{job="demo-down"})

count by (job) (up{job="demo-down"} == 0)

sum by (job) (up{job="demo-down"} == bool 0)

group by (job) (up{job="demo-down"})

group by (job) (up{job="demo-down"} == 1)
```

Expected behavior for `demo-down`:

- `up=0`, yet `count=1` because the target is still an element.
- `count(up==0)=1` and `sum(up==bool 0)=1`.
- `group(up)=1` even though the target is down.
- `group(up==1)` is **empty** because no healthy target exists.

Next, remove the `demo-down` job from the lab config and reload. Once the `up` sample is no longer current, `count(up{job="demo-down"})` becomes an empty vector, not a zero sample. That is the difference between a **DOWN target** and a **target removed from discovery**.

### 14.4. A Fully Synthetic Sample Set in Pure PromQL

If you prefer not to edit configs or rely on live `up`, use `vector()` and `label_replace()` to construct **three synthetic series** purely inside a query. These expressions write no metrics to TSDB.

Expression producing three `instance` series with values 1, 0, 1:

```promql
label_replace(vector(1), "instance", "demo-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "demo-b", "__name__", ".*")
or
label_replace(vector(1), "instance", "demo-c", "__name__", ".*")
```

Here `label_replace` sets the `instance` label to a constant by matching the empty string of the absent `__name__` label on `vector()`. The `or` set operator combines instant vectors with distinct label sets; when all three elements exist, the result has three series.

To inspect sample-value frequencies from that synthetic vector:

```promql
count_values(
  "observed",
  (
    label_replace(vector(1), "instance", "demo-a", "__name__", ".*")
    or
    label_replace(vector(0), "instance", "demo-b", "__name__", ".*")
    or
    label_replace(vector(1), "instance", "demo-c", "__name__", ".*")
  )
)
```

Expected two outputs: `{observed="1"} 2` and `{observed="0"} 1`. No Python, HTTP exporter, or external dataset needed.

To count elements in this set:

```promql
count(
  label_replace(vector(1), "instance", "demo-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "demo-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "demo-c", "__name__", ".*")
)
```

the result is **3**, not 2, because the element with value 0 is still counted.

### 14.5. Checking via HTTP API

With the lab Prometheus on port 9090:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by (job) (up)'
```

A successful response has `data.resultType="vector"`. Each entry in `data.result` contains `metric` (post-aggregation labels) and `value` (timestamp + count serialized as a string).

A successful query returning `result: []` **differs** from an HTTP/parse error or query timeout. Before turning API output into an alert, verify both response success status and empty results.

## 15. Hand-Calculation Exercises: Understanding Each Distribution Form

Suppose at **one evaluation timestamp**, metric `demo_instance_state` has seven series:

| `env` | `job` | `instance` | Sample value |
| --- | --- | --- | ---: |
| prod | api | api-a | 1 |
| prod | api | api-b | 1 |
| prod | api | api-c | 0 |
| staging | api | api-d | 2 |
| prod | db | db-a | 1 |
| prod | db | db-b | 0 |
| staging | db | db-c | 2 |

This is a **hypothetical dataset**, not a built-in Prometheus metric. Work through it with the table first before simulating via an exporter or PromQL expression.

### 15.1. Count Total Elements

```promql
count(demo_instance_state)
```

**Answer:** 7. Every row in the dataset is a series with a sample at evaluation time, whether its value is 0, 1, or 2.

### 15.2. Count by Job

```promql
count by (job) (demo_instance_state)
```

**Answer:**

```text
{job="api"} 4
{job="db"}  3
```

Sample values do not enter the count calculation, aside from establishing that the series has a present element.

### 15.3. Count by Environment and Job

```promql
count by (env, job) (demo_instance_state)
```

**Answer:**

```text
{env="prod",job="api"}      3
{env="staging",job="api"}   1
{env="prod",job="db"}       2
{env="staging",job="db"}    1
```

### 15.4. Mark Group Existence

```promql
group by (env) (demo_instance_state)
```

**Answer:**

```text
{env="prod"}    1
{env="staging"} 1
```

`prod` has five series and `staging` has two, yet `group` returns 1 for both groups.

### 15.5. Count by Sample Values

```promql
count_values("state", demo_instance_state)
```

**Answer:**

```text
{state="0"} 2
{state="1"} 3
{state="2"} 2
```

Value 0 appears twice, 1 appears three times, and 2 appears twice.

### 15.6. Sample Distribution by Job

```promql
count_values by (job) ("state", demo_instance_state)
```

**Answer:**

```text
{job="api",state="0"} 1
{job="api",state="1"} 2
{job="api",state="2"} 1
{job="db",state="0"}  1
{job="db",state="1"}  1
{job="db",state="2"}  1
```

### 15.7. Count Environments with at Least One Instance at state=1

```promql
count(group by (env) (demo_instance_state == 1))
```

**Answer:** 1, because only `prod` has series with value 1. `staging` has only two samples with value 2.

If you use `demo_instance_state == bool 1`, both `prod` and `staging` retain elements (some with value 0 after the comparison), turning the result into 2: a classic trap with `group`.

### 15.8. Advanced Question: When Both Staging Series Are Removed

Suppose service discovery drops both `api-d` and `db-c`, so neither has a current sample.

Predictions:

- `count(demo_instance_state)` drops from 7 to **5**.
- `group by(env)(demo_instance_state)` leaves only `{env="prod"} 1`; there is **no** `{env="staging"} 0`.
- `count_values("state", demo_instance_state)` drops the `state="2"` bucket because no sample has value 2; it does not keep a zero-frequency bucket.
- If `staging` **must** always be running, compare against an expected inventory/configuration rather than looking only at groups with samples.

## 16. Troubleshooting and Easily Misread Expressions

| Symptom | Common cause | Check or fix |
| --- | --- | --- |
| `count(up)` is higher than UP targets | `count` includes `up=0` samples | Use `sum(up)` to count UP targets among known series |
| `count by(job)(up==0)` has no row for healthy jobs | Standard comparison filters out non-DOWN series | Use `sum by(job)(up==bool 0)` if you want zero for jobs with targets |
| `count by(job)(up==bool 0)` counts all targets | `bool` emits both 0 and 1 samples | For DOWN count: `sum by(job)(up==bool 0)` |
| `group by(job)(up)` returns 1 even when all targets are DOWN | `group` checks **presence** only | Use `group by(job)(up==1)` if requiring an UP target |
| `group by(job)(up==bool 1)` still includes all-DOWN groups | `bool` keeps 0-valued elements | Remove `bool` to filter out failing elements |
| `count(metric)` does not return 0 on empty selector | Aggregation on empty vector produces no zero sample | Distinguish "No data" from zero; consider `absent(...)` or inventory |
| `count_values("version", build_info)` shows only `version="1"` | Actual version is a **label**, while `build_info` samples are all 1 | Use `count by(version)(build_info)` |
| `count_values("v", memory_bytes)` creates many strange rows | Every distinct float becomes a label | Avoid on continuous Gauges; use count/avg/max/histograms |
| `count by(job)(http_requests_total)` does not correlate with traffic | It counts labelsets, not Counter increments | Use `sum by(job)(rate(...[5m]))` |
| `count without(instance)(metric)` produces too many rows | Other labels are retained | Use `count by(job,env)(metric)` if only two dimensions are needed |
| Series count doubles after rollout | Labels changed, extra collectors added, or duplicate scrapes | Inspect labels, Targets, series counts, and job configs |
| `count` drops after scale-down, yet `up=0` never appears | Target left discovery, no longer scraped | Compare Service Discovery/Targets against expected replicas |
| `count(metric[5m])` raises type error | Range vector passed directly to aggregation | Use `count_over_time(metric[5m])` for sample counts, or an instant-vector expression |
| `count_values` on native histogram yields huge labels | Serializes histogram sample as a label | Use histogram functions; avoid recording rules of this form |
| `group` returns 1, Grafana says "Healthy" while service is DOWN | Misnamed panel or misread meaning of 1 | Rename to "Group present", pair with `up` queries |
| Very slow query using `count` across a whole metric | Overly broad selector, high cardinality | Scope to job/service/namespace, monitor query load |
| Data looks like 0 while API returns `result: []` | Zero was inferred by UI, not an actual sample | Inspect raw Prometheus query response |
| Target count in `count(up)` differs from discovery API | Dropped targets, unscraped targets, staleness, and scope differences | Reconcile active/dropped targets and query timestamp |

### 16.1. Ordered Investigation Runbook

1. **State the unit being counted:** targets, series, groups, sample values, HTTP requests, or histogram observations.
2. **Run the raw selector:** `up{job="..."}`, `app_build_info`, or the relevant metric to inspect labels and sample values.
3. **Check scope:** are `job`/`namespace`/`service`/`env` filtered properly? Do extra labels split groups?
4. **Distinguish operator types:** `count`/`group` check presence; `count_values` inspects sample value; `sum` adds sample values.
5. **Check comparisons:** `== 0` filters differently from `== bool 0`. Never put `count` after `bool` when trying to count true matches.
6. **Check zero, empty, and stale:** a DOWN target has `up=0`; a removed target has no series. Never patch an empty vector with "0" before finding the cause.
7. **Check sample types:** classic histogram bucket floats and native histogram objects mean different things when counting observations.
8. **Cross-check with source of truth:** expected Pod/replica counts, service discovery, target relabeling, and exporter health.
9. **Bound query load:** avoid huge wildcard selectors or recording `count_values` over continuous floats.
10. **Read raw output:** check labels, `value`, query errors/warnings, and evaluation timestamp before applying colors/statuses in Grafana.

### 16.2. Frequently Asked Questions

**Q:** Does `count by(job)(up)` tell me "how many instances are running"?

**A:** It tells you the number of **`up` target series known to Prometheus** per job at query time. A target may have `up=0`, a process may run undiscovered, or a job may scrape an endpoint twice. Confirming running instances requires backend/orchestrator checks as well.

**Q:** Is `group by(job)(up)` equivalent to `count by(job)(up)>0`?

**A:** For groups with samples, both return one series indicating group presence, but **their values differ**: `group` always returns 1, while default `count>0` keeps the group's count (e.g., 3) instead of turning it into 1. Use `count by(job)(up) > bool 0` if you want 1/0 for groups with input.

**Q:** Why does `count_values` create a new label whose name I choose?

**A:** That label holds the **string representation of the sample value** to distinguish output buckets, e.g., `observed="0"`, `observed="1"`. It does not read a source label named `observed`. For a **source label** distribution, use `count by(label)(metric)`.

**Q:** Can `count` count how many samples arrived in 1 hour?

**A:** Not directly. `count` processes an instant vector; `count_over_time(metric[1h])` counts samples within the window for each series. To get total samples across multiple series, you can aggregate `count_over_time` once more, which is a different question from "how many time series exist right now".

**Q:** Is `count(metric)` the TSDB cardinality?

**A:** No. It counts only the output of one instant-vector selector; old series, non-current series, and other metrics are excluded. Inspect TSDB with dedicated tools/metrics.

## 17. Pre-Use Checklist for the Three Aggregation Operators

- [ ] Confirmed whether the question asks to **count series**, **count sample-value frequencies**, or **flag group presence**.
- [ ] Verified source metric, instant vector type, and real label set.
- [ ] Understood that `count` includes zero-valued elements and native histogram samples.
- [ ] Understood that `group` returns **1** for populated groups, not count or health.
- [ ] Understood that `count_values` groups by **sample value**, not source label.
- [ ] Used `count by(version)` for version labels rather than `count_values` on an info metric whose value is always 1.
- [ ] Chose `by(...)` to keep exact desired output labels, or `without(...)` with full knowledge of surviving labels.
- [ ] Verified `up==0` vs. `up==bool 0` filtering so healthy targets are not accidentally counted.
- [ ] Did not call `count(up)` the number of UP targets; compared `sum(up)` or filtered `up==1`.
- [ ] Did not treat an empty vector as sample 0; established a policy for detecting missing targets/metrics.
- [ ] Used `absent(...)` or expected inventory checks for mandatory jobs rather than relying only on `group`/`count`.
- [ ] Distinguished counting classic histogram bucket series from observation count and native histogram `histogram_count`.
- [ ] Avoided using `count_values` on continuous floats or histogram representations in recording rules prone to churn.
- [ ] For Counters, avoided using `count` to estimate request rate; used `rate` before `sum` for throughput.
- [ ] Checked `/api/v1/targets?state=any`, Service Discovery, and `up` labels before concluding a target is missing.
- [ ] Inspected raw query output and tested 0 samples, empty inputs, down targets, and removed targets.
- [ ] Narrowed selectors to prevent high-cardinality queries and timeouts.
- [ ] Named Grafana panels accurately ("present series", "value frequency", "group present") without arbitrarily labeling them "Healthy".
- [ ] Evaluated TSDB cost, zero/missing behavior, and `for` semantics before deploying recording/alerting rules to production.

## 18. References

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): official definitions of `count`, `count_values`, `group`, `by`, `without`, and `bool`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types, staleness, lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `count_over_time`, `histogram_count`, `rate`, `absent`, and `label_replace`.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): examples of counting series by labels.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): aggregation semantics over histogram samples.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/targets`, and output format for empty vectors.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label design and cardinality impact.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): output naming and conditions for generating new time series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expressions, `for`, and alerts losing input.
