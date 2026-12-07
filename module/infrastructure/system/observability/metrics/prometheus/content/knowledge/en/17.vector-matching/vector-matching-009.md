# Effect of Operators on Metric Names and Output Label Sets

## 1. Why Can the Right Numeric Value Still Be the Wrong Query Output?

When operating **OBSERVABILITY_METRICS_PROMETHEUS**, we regularly match instant vectors to compute request error ratios, CPU utilization, filesystem capacity, latency, or to enrich metrics with metadata before feeding Grafana and recording/alerting rules. Every PromQL operation acts simultaneously on **three components**:

1. **Sample values:** add, divide, compare, retain, or drop elements.
2. **Metric name:** the special `__name__` label may be preserved, stripped, or taken from one side.
3. **Output label set:** `job`, `instance`, `cluster`, `method`, `status`, `team`, etc. may be preserved, removed, or attached depending on vector matching and grouping.

An expression can compute `0.05` accurately yet **lose `service`**, preventing Grafana from grouping by service. Another keeps the old metric name even after converting into Boolean flags, misleading readers into thinking it is still the raw Counter/Gauge. Matching on the wrong labels can return an **empty vector** or raise **many-to-many matching not allowed**.

**Core objective of this lesson:** given an operator, predict **which elements remain**, **what value is computed**, **what the output metric name is**, and **which labels appear**. This is not just a lesson about `+`, `>`, or `and`, but about the **identity of resulting time series**.

### Skills Gained

- Distinguish **matching keys** from **output label sets**; understand `on` and `ignoring`.
- Explain metric-name behavior across **arithmetic**, **comparison**, **set operators**, and **aggregations**.
- Use `bool` and `group_left`/`group_right` with the right semantics and direction.
- Track metadata through ratios, enrichment, histograms, and recording/alerting rules.
- Spot “right number, wrong labels,” “No data,” collisions, and cardinality bugs.

## 2. Metric Names Are Actually the Special `__name__` Label

A Prometheus sample is identified by **metric name + label set**:

```text
http_requests_total{job="api",instance="api-1",method="GET",status="200"} 1200
http_requests_total{job="api",instance="api-2",method="GET",status="200"} 900
```

In the data model, the metric name is stored as the **internal `__name__` label**. Thus you can select metrics via:

```promql
http_requests_total

# Equivalent selector on metric name
{__name__="http_requests_total"}

# Select multiple metric names with a regex matcher
{__name__=~"http_.*",job="api"}
```

**However, `__name__` is not treated like a normal label in all operator contexts.** PromQL has explicit rules when generating outputs for arithmetic, comparisons, and aggregations. Even if an expression includes `on(__name__)`, **vector arithmetic** still strips the output metric name.

### Value, Name, and Labels Are Three Things to Inspect Separately

```text
Metric name:    http_requests_total
Normal labels:  job="api", instance="api-1", status="200"
Value:          1200

After an arithmetic operation, you may have:
  {job="api", instance="api-1", status="200"} 60
but NO __name__="http_requests_total".
```

This does not modify the original metric in TSDB. **PromQL builds a result instant vector at query time**; ingested scrape data remains intact. To persist outputs under a **stable new metric name**, use a recording rule.

## 3. Hypothetical Dataset Used Throughout This Lesson

Suppose Prometheus scraped these samples at the same evaluation timestamp. These are **hypothetical learning values**, not series required to exist in your live setup:

```text
# Counter incrementing per replica and HTTP status
http_requests_total{job="api",instance="a",method="GET",status="200"} 1000
http_requests_total{job="api",instance="a",method="GET",status="500"} 20
http_requests_total{job="api",instance="b",method="GET",status="200"} 900
http_requests_total{job="api",instance="b",method="GET",status="500"} 10

# Total requests/s, rated individually before aggregating
api_requests_rate5m{instance="a",job="api",service="orders"} 20
api_requests_rate5m{instance="b",job="api",service="orders"} 10

# Errors/s by HTTP status; LHS has multiple series for one instance
api_errors_rate5m{instance="a",job="api",service="orders",status="500"} 2
api_errors_rate5m{instance="a",job="api",service="orders",status="503"} 1
api_errors_rate5m{instance="b",job="api",service="orders",status="500"} 1

# Metadata: one unique series per instance, value=1
api_build_info{instance="a",job="api",service="orders",team="checkout",region="ap-southeast-1"} 1
api_build_info{instance="b",job="api",service="orders",team="checkout",region="ap-southeast-1"} 1
```

For readability, some tables below show `{...} -> value` and omit irrelevant labels. **Labels shown in examples matter**: they determine whether vectors match and whether resulting series stay distinguishable.

### Two Questions to Check in Order

1. **Do they match?** Does each left-hand element find a matching right-hand element per the matching key?
2. **Which labels remain after matching?** What metric name and labels did the operator attach to the result vector?

Never assume matching succeeds just because two vectors have **the same element count**. Two vectors with two series each can still yield an empty vector if labels mismatch.

## 4. Overview of Each Operator Group's Effect

| Group | Example | Output value | Output metric name | Output labels |
| --- | --- | --- | --- | --- |
| Arithmetic vector/scalar | `up * 100` | Computed value | **Dropped** `__name__` | Usually preserves each vector element's labels |
| Arithmetic vector/vector | `a / on(instance) b` | Value of matched pair | **Dropped** `__name__` | Determined by matching/grouping |
| Default comparison | `up == 0` | **Filters** elements, preserves original value | **Preserves left-hand name** by default | Labels of qualifying elements |
| Comparison + `bool` | `up == bool 0` | 0 or 1 on matched elements | **Dropped** `__name__` | Determined by matching/grouping |
| Comparison + `on` | `a > on(job) b` | Filters | **Dropped** `__name__` | Per `on` and grouping |
| Comparison + `group_right` | `a > ignoring(x) group_right b` | Filters | **Preserves right-hand name** (without `bool`) | Per right-side many grouping |
| Set `and` | `a and on(instance) b` | Keeps **left value** on match | **Preserves left-hand name** | Keeps left label set |
| Set `unless` | `a unless on(instance) b` | Keeps **left value** if unmatched | **Preserves left-hand name** | Keeps left label set |
| Set `or` | `a or b` | Union of elements, left preferred on collision | Preserves **original name of selected element** | Preserves labels of selected element |
| Standard aggregation | `sum by(job)(a)` | Sum/count/... value | Usually **drops** name | Only preserved grouping labels |
| `topk`/`bottomk` | `topk(3,a)` | Selects input elements | **Preserves original name** of selected elements | Keeps full selected label set |

*Metric-name rules above follow current Prometheus Operators docs; when using experimental features or a different Prometheus version, verify actual outputs in Table/API. Note `bool` and `on` are **not synonymous**: one alters comparison output values, the other alters the matching key.*

## 5. Arithmetic: Numeric Calculations Drop the Metric Name

PromQL arithmetic operators are `+`, `-`, `*`, `/`, `%`, `^`. Whenever they act on a **vector**, the metric name is dropped from the output, even for trivial math.

### A. Vector Multiplied by Scalar

```promql
up{job="api"} * 100
```

Given input:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

Output:

```text
{job="api",instance="a"} 100
{job="api",instance="b"} 0
```

**`up` is gone**, while `job`/`instance` remain. Values 100 and 0 are transformed numbers; calling them the raw `up` metric just because they came from `up` is misleading.

### B. Adding a Scalar Also Drops the Name

```promql
up{job="api"} + 0
```

Even though values remain numerically identical, **`__name__` is still dropped**. This proves metric name removal is a property of **operator semantics**, not whether values changed.

### C. Vector Divided by Vector

```promql
node_memory_MemAvailable_bytes{job="node"}
/
node_memory_MemTotal_bytes{job="node"}
```

Assuming both vectors share `{job="node",instance="node-1"}`, the result is available RAM ratio, e.g.:

```text
{job="node",instance="node-1"} 0.25
```

It **no longer carries `node_memory_MemAvailable_bytes` or `node_memory_MemTotal_bytes`**. That makes sense: a ratio is not a byte gauge of either input metric.

### D. Scalar / Scalar

```promql
1 / 4
```

Returns a **scalar** `0.25`, with no series identity and no labels to keep or drop.

### E. Unmatched Samples Are Dropped

When dividing two instant vectors, **only valid matched pairs** survive by default. An instance present on the left yet absent on the right **produces no result element**, nor is its denominator assumed to be 0.

## 6. Matching Key Is Not the Same as Output Label Set

Suppose two series:

```text
left_rate{job="api",instance="a",service="orders",status="500"} 2
right_rate{job="api",instance="a",service="orders"} 20
```

Visually, we can match by `instance="a"`. Yet **default matching** compares all identity-relevant labels, so `status` on the left absent on the right prevents **matching**.

```promql
left_rate / right_rate
```

The output is **empty**, even though the intended arithmetic is `2/20 = 0.1`.

Two keywords select the matching key:

- `ignoring(status)`: ignores `status` when finding pairs; all other labels must still match.
- `on(job,instance,service)`: uses **only these three labels** to match; other labels stay out of the key.

```promql
left_rate
/
ignoring(status)
right_rate

left_rate
/
on(job, instance, service)
right_rate
```

These illustrate a **unique pair** when LHS has only one status. With **multiple statuses per instance**, `on(...)`/`ignoring(...)` alone triggers a many-to-one error, requiring `group_left` or pre-aggregation.

**Warning:** adding `on(instance)` does not mean “automatically keep all labels from both sides.” It changes only the **pair-finding key**. The output label set still depends on operator and group modifier.

## 7. `on(...)`: Explicit Matching Key That Can Reduce Output Labels

For example, `on(job,instance)` requires matching values for `job` and `instance`; remaining labels **are ignored when finding matches**.

```promql
api_errors_rate5m{status="500"}
/
on(job, instance, service)
api_requests_rate5m
```

Assuming instance `a` has only status `500`, an arithmetic result looks like:

```text
{job="api",instance="a",service="orders"} 0.1
```

Because `status` is **not in the `on` key**, under default 1-to-1 matching it is omitted from the result grouping label set. The metric name is stripped by `/`.

### Risk of Overly Broad `on(job)`

If two replicas share `job="api"` on both sides:

```promql
api_errors_rate5m{status="500"}
/
on(job)
api_requests_rate5m
```

multiple LHS and RHS elements share key `job`. Prometheus **cannot tell which instance pairs with which** and fails with:

```text
many-to-many matching not allowed: matching labels must be unique on one side
```

**Right fix:** include `instance` in `on` when comparing per replica, or aggregate each side to one element per `job` before dividing for a job-wide ratio.

## 8. `ignoring(...)`: Exclude Labels from Key, Without Always Keeping Them

`ignoring(status)` only means “`status` does not participate in matching.” In one-to-one arithmetic, the matching/grouping labels determine the output label set; ignored labels **may disappear** from the output.

Example:

```promql
api_errors_rate5m{status="500"}
/
ignoring(status)
api_requests_rate5m
```

When each instance has only one `500` error series after selection, output is:

```text
{job="api",instance="a",service="orders"} 0.1
{job="api",instance="b",service="orders"} 0.1
```

Both `0.1` values come from the hypothetical dataset: `a` is 2/20 and `b` is 1/10.

### Multiple Statuses Require a Group Modifier

Removing `{status="500"}` leaves instance `a` with two error series (`500`, `503`), both matching one total series after ignoring `status`:

```promql
# Errors on many-to-one because left side has multiple statuses.
api_errors_rate5m
/
ignoring(status)
api_requests_rate5m
```

To return **per-status ratios** while keeping `status`, add `group_left`:

```promql
api_errors_rate5m
/
ignoring(status) group_left
api_requests_rate5m
```

The next section explains the exact output label set.

## 9. `group_left`: Many Left Series, Copy Labels from Right

`group_left` handles **many-to-one matching**, when multiple **left-hand** elements match one **right-hand** element. It preserves the distinguishing labels of the **many side**, and can copy labels from the **one side** via `group_left(label, ...)`.

On the example dataset:

```promql
api_errors_rate5m
/
ignoring(status) group_left
api_requests_rate5m
```

Expected output:

```text
{instance="a",job="api",service="orders",status="500"} 0.10
{instance="a",job="api",service="orders",status="503"} 0.05
{instance="b",job="api",service="orders",status="500"} 0.10
```

Here:

- `instance="a"` has **two status-level errors**, both divided by A's total 20 req/s.
- `status` **is kept** because it belongs to the many side (LHS).
- Metric name `api_errors_rate5m` **is dropped** due to `/`.
- You do not list `status` inside `group_left(...)`; the list in the modifier names labels from the **one side** (RHS) to copy over.

### Enriching Instance Metadata with `group_left(team,region)`

Suppose we have Gauges:

```text
api_requests_rate5m{instance="a",job="api",service="orders"} 20
api_build_info{instance="a",job="api",service="orders",team="checkout",region="ap-southeast-1"} 1
```

Query:

```promql
api_requests_rate5m
*
on(job, instance, service) group_left(team, region)
api_build_info
```

Result:

```text
{job="api",instance="a",service="orders",
 team="checkout",region="ap-southeast-1"} 20
```

Multiplying `* 1` **attaches metadata labels** without changing `20`. The output metric name is stripped; `team` and `region` are copied from RHS (`api_build_info`).

### Validity Condition: Each RHS Key Must Be Unique

With `on(job,instance,service) group_left(team,region)`, RHS must have **at most one info series** per `job,instance,service` key. If two RHS series differ by `build_version` or duplicate sources exist, the query fails with:

```text
multiple matches for labels: grouping labels must ensure unique matches
```

Do not blindly add more labels to `on` to bypass this. Verify **true entity identity** and metadata sources, filter info series to the active version, or standardize labels at instrumentation.

## 10. `group_right`: Many Right Series and the Comparison Metric-Name Exception

`group_right` handles **one-to-many matching**, when the **right** side has more elements per key than the left side.

### Multiplying Left Metadata with Right Details

Swapping the two expressions from Section 9:

```promql
api_build_info
*
on(job, instance, service) group_right(team, region)
api_requests_rate5m
```

Produces rates carrying `team`/`region` (since RHS is many), **still with no metric name**, because multiplication is arithmetic.

**`group_left` and `group_right` do not merely change output labels:** they specify **which side may have multiple elements** per matching key. Picking the wrong side causes uniqueness errors or unintended output.

### Memorable Exception: Non-`bool` Comparison with `group_right`

In **default comparisons**, Prometheus normally keeps the **LHS** metric name, yet with `group_right` it **keeps the RHS metric name** to avoid name collisions when the right side has multiple elements.

Syntactic illustration where one side has one series and the other has multiple series by `endpoint`:

```promql
service_latency_budget_seconds
>
ignoring(endpoint) group_right
service_latency_observed_seconds
```

Use this match only when remaining labels establish **one unique budget** per group and RHS has multiple endpoints; this illustrates **metric-name effects**, not a complete SLO alert. Under default comparison, **RHS's metric name** is preserved by the `group_right` rule. Adding `bool` drops the metric name per `bool` rules.

**Never rely on output metric names to assume which values represent “observed latency.”** In default comparisons, filtering and operator direction still depend on LHS/RHS order; to test “observed > budget,” put operands in the right order or flip the operator while checking real output.

## 11. Default Comparison: Filters Elements, Keeps Values, Usually Keeps LHS Name

Comparison operators are `==`, `!=`, `>`, `<`, `>=`, `<=`. On vectors, they **filter** elements by the condition when `bool` is absent.

Suppose:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

Query:

```promql
up{job="api"} == 0
```

Output:

```text
up{job="api",instance="b"} 0
```

Points to remember:

- `instance="a"` **vanishes** because the condition is false.
- `instance="b"` stays with its **original value 0**, **not 1** for true.
- Metric name `up` is preserved in this vector-scalar comparison because neither `bool` nor exceptions apply.

Similarly:

```promql
up{job="api"} > 0
```

returns `up=1` targets with their **value 1**. With another metric:

```promql
node_load1{job="node"} > 2
```

keeps the **actual load value** (e.g., `3.5`) on series exceeding the threshold, without turning it into 1.

## 12. `bool`: Turns Matched Elements into 0/1 and Drops Metric Name

`bool` changes filtering comparison into **numeric Boolean value** comparison:

```promql
up{job="api"} == bool 0
```

On the same two targets:

```text
{job="api",instance="a"} 0
{job="api",instance="b"} 1
```

Here `instance="a"` has `up=1` so `== 0` is false; `instance="b"` has `up=0` so it is true. **Metric name `up` is dropped**.

### `bool` Does Not Fabricate Elements for Missing Series

If `instance="c"` was removed from service discovery, `up{instance="c"}` is no longer selected at the current timestamp. `== bool 0` **does not synthesize `c=1` or `c=0`**. It only transforms values of **selected and validly matched elements**.

In vector/vector comparisons, elements **without a matching partner** on the opposite side do not receive 0 either, even with `bool`.

### Two Similar-Looking Comparisons with Different Schemas

| Query | Output for `up{instance="b"}=0` | Metric name |
| --- | --- | --- |
| `up == 0` | `up{instance="b"} 0` | Keeps `up` |
| `up == bool 0` | `{instance="b"} 1` | Drops `up` |

If a Grafana panel uses legend `{{__name__}}`, these two queries yield completely different legends despite both relating to target down status.

## 13. Vector/Vector Comparisons: `on` and `group_right` Alter Identity Too

Between two instant vectors with differing metric names, default comparison matches on labels to filter. The **output metric name** follows specific exceptions.

### Without Special Modifiers

```promql
node_memory_MemAvailable_bytes
<
node_memory_MemTotal_bytes
```

If both label sets match exactly, output normally keeps **LHS** name `node_memory_MemAvailable_bytes` and the original available bytes value, since comparison only filters.

### With `on(instance)`

```promql
node_memory_MemAvailable_bytes
<
on(instance)
node_memory_MemTotal_bytes
```

When `instance` yields a **one-to-one** match, comparison using `on` **drops the metric name**. Using only `instance` can also drop `job` or `cluster` from the one-to-one grouping output and risk mixing clusters.

In production, you usually need `on(job,instance,cluster)` or **no `on` at all** when both sources already share identical label sets and are one-to-one.

### With `group_right`

In non-`bool` comparisons with `group_right`, the **right-hand name** is kept (an exception to the left-hand name rule). When `bool` is added, **no metric name** remains.

**Do not assume `on`, `ignoring`, and `group_right` share the same name rules:** `on` alters the matching key, `group_right` flips the many side and has a name exception, and `bool` changes comparison value semantics.

## 14. Set Operators: `and`, `or`, `unless` Do No Arithmetic

The three set operators run on **instant vectors**:

- `and`: keeps LHS elements **when matched** on RHS.
- `unless`: keeps LHS elements **when unmatched** on RHS.
- `or`: keeps **all LHS**, adding RHS elements **not yet matched** by LHS.

They test **series existence per key**, never multiplying/dividing/adding sample values.

### A. `and`: Filter by Presence, Keep LHS Intact

```promql
up{job="api"}
and on(instance)
api_build_info
```

If `api_build_info` has a series for `instance="a"` but not `instance="b"`:

```text
up{job="api",instance="a"} 1
```

**Keeps `up` name, `up` value, and LHS `job`/`instance` labels.** RHS's `team` label is **not copied** just because `on(instance)` was used.

### B. `unless`: Filter Out Matched Series

```promql
up{job="api"} == 1
unless on(instance)
api_build_info
```

If A has info, B lacks info, and both are UP, the output keeps `up{instance="b"} 1`. Output name and labels originate from the left side.

### C. `or`: Pull Elements from Both Sources When Needed

```promql
up{job="api"} or on(instance) api_build_info
```

If A appears on both sides and B appears only on RHS, A's LHS takes precedence and B's RHS is appended. **Output can contain elements from two different metric names.** Do not call this addition, and do not expect RHS labels to attach onto LHS.

### Value 0 Is Still “Present”

`up=0` is an **existing element**; in set operators, it still matches. `and` does not check whether RHS equals 1; it only checks **whether RHS has a series**. To filter RHS for `=1`, write an explicit comparison:

```promql
some_metric
and on(instance)
(up{job="api"} == 1)
```

### Never Use `group_left`/`group_right` with Set Operators

`and`, `or`, `unless` operate on presence and natively match multi-element sets via `on`/`ignoring`; never write group modifiers like:

```text
# Invalid: set operators do not support group_left.
a and on(instance) group_left b
```

## 15. Matching Keys of `and/or/unless` Are Not Output Labels

```promql
up{job="api"} and on(instance) api_build_info
```

`on(instance)` means “each LHS series counts as matched when RHS shares the same `instance`”; **it does not strip output down to only `instance`**. The `and` output preserves the **metric name and full label set of LHS**.

Compare with arithmetic:

```promql
api_requests_rate5m
*
on(instance) group_left(team)
api_build_info
```

Arithmetic:

- Uses `on(instance)` to find pairs.
- Uses `group_left(team)` to allow RHS to supply one metadata series and carry `team` into output.
- Drops the metric name.
- Multiplies numeric values rather than ignoring RHS values like `and` (relying on info=1).

Both expressions use `on(instance)`, yet **output label sets differ**. Never apply a blanket “`on` always drops label X from output” rule across all operator categories.

## 16. Aggregation: `sum by` and `sum without` Change Both Name and Labels

Aggregation operators like `sum`, `avg`, `min`, `max`, `count`, `group`, `stddev` aggregate instant vectors by label keys.

### A. `sum by(job)`

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Typical result:

```text
{job="api"} 35
```

`instance`, `status`, and `method` are dropped; **the metric name is also gone**. `35` is an illustrative number, not a claim about any real cluster's rate.

### B. `sum by(job,service)`

```promql
sum by (job, service) (
  api_requests_rate5m
)
```

Retains `job` and `service`, returning one series per distinct pair. Illustrative result:

```text
{job="api",service="orders"} 30
```

### C. `sum without(instance)`

```promql
sum without (instance) (
  api_requests_rate5m
)
```

Drops `instance` **and the metric name**, while keeping normal labels **other than `instance`** (e.g., `job`/`service`; if `pod`, `region`, `version` exist, those continue partitioning groups).

**Tip:** `by(...)` defines a clear output schema; `without(...)` is handy when preserving all remaining labels, though newly introduced labels will unexpectedly split groups.

### D. Intentionally Grouping by `__name__`

Because `__name__` is a special label, explicitly placing `__name__` in `by(...)` groups by metric name. However, that is an **intentional special case**, not a safe naming pattern for general aggregations. For recording rules, assign a **new name reflecting the calculation** rather than expecting original metric identities to “survive” operator chains.

## 17. `topk` and `bottomk` Differ from `sum`: Keep Original Series

`topk(k,v)` and `bottomk(k,v)` select a **subset of input elements** by value instead of merging them into one element/group. Thus they **preserve the original label sets, including metric names, of selected elements**.

```promql
topk(2, node_load1{job="node"})
```

Example input:

```text
node_load1{instance="node-a",job="node"} 5.0
node_load1{instance="node-b",job="node"} 3.0
node_load1{instance="node-c",job="node"} 1.0
```

Output:

```text
node_load1{instance="node-a",job="node"} 5.0
node_load1{instance="node-b",job="node"} 3.0
```

### `topk by(job)` Does Not Drop Remaining Labels

```promql
topk by (job) (2, node_load1)
```

`by(job)` here **partitions groups for picking top 2**, while selected elements retain **all source labels** like `instance`. Never confuse `topk by(job)` with `sum by(job)`: the former selects original series; the latter **synthesizes aggregated series** with a new schema.

### `count_values()` Adds a Label

```promql
count_values("state", up{job="api"})
```

Returns series counts per sample value, storing that value in label `state`. Output does not retain individual `instance` labels; it is an aggregation creating new groups. Do not confuse `"state"` with `group_left` metadata copying.

## 18. Output Metric Name Is Not a Data Type or New Unit

Because operators drop metric names, users sometimes try recovering the “old name” for legends:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

This is **non-idle CPU (%)** per instance, **not** `node_cpu_seconds_total`. Losing `__name__` reflects the change in physical meaning: Counter seconds became a percentage.

### Do Not Rely on `__name__` as the Sole Panel Label

In Grafana:

- If a query uses arithmetic/aggregation, `{{__name__}}` legend is empty.
- Use surviving labels like `{{instance}}`, `{{service}}`, `{{cluster}}`, or meaningful panel titles.
- If a fixed series name is needed across dashboards and alerts, create a **recording rule** with a clear `record:`.

### Functions Differ from Operators

Some PromQL functions alter values, while others preserve or transform labels (e.g., `label_replace`, `label_join`). **Do not blindly apply “every function drops the name.”** This lesson focuses on **operators**; for specific functions, check signatures and official docs or inspect outputs in Table/API.

## 19. Recording Rules Assign New Names and Create New Series

Recording rules persist expressions as **new metrics** with explicit label schemas:

```yaml
groups:
  - name: api-derived-metrics
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors_5xx:ratio5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )
          /
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

Key points:

1. `sum by(cluster,service)` produces series with only those grouping labels.
2. Division drops the metric name in intermediate results.
3. `record: service:http_errors_5xx:ratio5m` **assigns the new name** for the recording rule series written to TSDB.
4. For two distinct services, output keeps two series because `service` differentiates them; dropping `service` in aggregation would merge them.

**Never name a rate recording rule `*_total`** as if it were a cumulative Counter. Rates/ratios need names and units matching the new quantity so nobody mistakenly calls `rate()` again on an already-rated series.

### Attaching Extra Labels on a Recording Rule

```yaml
groups:
  - name: host-derived-metrics
    rules:
      - record: instance:node_cpu_non_idle:ratio5m
        expr: |
          1 - avg by (cluster, instance) (
            rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
          )
        labels:
          owner: platform
```

`labels` on a recording rule adds/overrides configured labels, but **cannot rescue identity keys already merged incorrectly**. Here ensure `cluster` and `instance` still distinguish real hosts.

## 20. Native Histograms and Operators: Elements Can Drop, Not Just Names

In Prometheus supporting native histograms, samples in an instant vector can be **floats** or **histograms**. The same operator may be valid or invalid depending on sample types, independent of **keeping/dropping metric names**.

| Operation on native histograms | Result / note |
| --- | --- |
| `histogram * scalar` | Valid; scales bucket populations, count, sum |
| `histogram / scalar` | Valid when histogram is **on the left** |
| `scalar / histogram` | Invalid; element dropped with info annotation |
| `histogram + histogram` | Valid on compatible samples; warns on counter resets/layout when relevant |
| `histogram - histogram` | Valid when compatible; result has gauge histogram semantics |
| `histogram * histogram` | Invalid; element dropped |
| `histogram == histogram` | Valid comparison when matched samples are compatible |
| `histogram > histogram` | Invalid; element dropped |
| `float == histogram` | Invalid; element dropped |

When dropped for incompatible sample types, a series **vanishes from output** even with valid matching labels. API responses may include `warnings`/`infos`; inspect them before assuming a label mismatch.

### Histogram Aggregation Is Not Unconditional Label Dropping

```promql
# Classic histogram: each bucket is a separate float Counter
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)

# Native histogram, valid only when source emits native histogram samples
histogram_quantile(
  0.95,
  sum by (cluster, service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Classic histograms must retain `le` for bucket boundaries, whereas native histograms do not use separate `le` series. Both expressions **lack the original metric name** in output. Even without the name, `cluster`/`service` must be kept for per-service p95.

## 21. What Happens When No Pair Matches?

In default vector/vector arithmetic and comparisons, **no matching pair = no result element**.

```text
LHS:
  a{instance="api-1",job="api"} 10
  a{instance="api-2",job="api"} 20

RHS:
  b{instance="api-1",job="api"} 2
  # no api-2
```

```promql
a / b
```

Result:

```text
{instance="api-1",job="api"} 5
# No element for api-2
```

### `bool` Does Not Fill Missing Matches

```promql
a > bool b
```

For `api-1`, output is 1 or 0 per comparison. For `api-2` **lacking RHS**, it still disappears. No `bool` formula creates an element for a series that has no partner.

### `or vector(0)` Does Not Fill 0 for Every Instance

```promql
a / b or vector(0)
```

`vector(0)` is **one unlabeled element**. It lacks `instance="api-2"` so it cannot restore missing schemas; worse, it appends a misleading unlabeled 0 element.

### Experimental Fill Modifiers: Check Version First

Current Prometheus docs describe **experimental** modifiers `fill(v)`, `fill_left(v)`, `fill_right(v)`, requiring `--enable-feature=promql-binop-fill-modifiers`. They can supply substitute values when **one side of a match is missing**, yet:

- Do not work when **both sides lack series**.
- Do not apply to set operators `and`/`or`/`unless`.
- Have limits with native histograms; fill values are float literals.
- Can produce `+Inf`/`NaN` if filling 0 into a division denominator.
- Do not replace `up`, discovery/inventory, or missing-data alerts.

Enable experimental features only after verifying version support and production risk; **never assume every Prometheus understands these modifiers**.

## 22. How to Detect Collisions and Many-to-Many?

Two frequent mistakes:

1. **One side has multiple series matching one key**, while the query expects one-to-one.
2. **The side treated as “one” is not unique**, even after adding `group_left` or `group_right`.

### A. Count Groups by Key Before Matching

```promql
# How many error series per instance?
count by (job, instance, service) (
  api_errors_rate5m
)

# Does each instance have exactly one total series?
count by (job, instance, service) (
  api_requests_rate5m
)

# Is metadata genuinely unique on the intended key?
count by (job, instance, service) (
  api_build_info
)
```

If metadata count returns `> 1` for a key, `group_left(team,region)` cannot pick “which metadata entry to keep.” Fix duplicate sources, rollout overlap, or identity keys.

### B. Inspect Labels Before and After

In the Prometheus expression browser:

```promql
# Left side
api_errors_rate5m

# Right side
api_requests_rate5m

# After matching
api_errors_rate5m / ignoring(status) group_left api_requests_rate5m
```

Use **Table** view to compare metric names, labels, and values; **Graph** view helps spot membership shifts across rollouts, whereas Table view exposes dropped labels immediately.

### C. Do Not Force Many-to-Many with Modifiers

There is no `group_both` allowing every A element to pair with every B element in arithmetic. If both sides have multiple series per key, **aggregate at least one side to the proper grain** or define a finer matching key.

Example for per-service error ratio:

```promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

Both sides are aggregated to **one series per cluster/service**. Neither `group_left` nor `group_right` is needed; output retains `cluster` and `service`, dropping the original metric name.

## 23. Operational Query Templates: Tracking Exact Label Sets

### A. Non-Idle CPU per Host

```promql
100 * (
  1 - avg by (cluster, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Output is a percentage carrying `cluster`/`instance` if present at source; **no longer carries `node_cpu_seconds_total`**.

### B. Available RAM Ratio per Host

```promql
node_memory_MemAvailable_bytes{job="node"}
/
node_memory_MemTotal_bytes{job="node"}
```

Output drops metric names; if the two sides differ on labels like `exported_instance` or `source`, normalize schemas or choose matchers carefully instead of matching on `instance` alone across clusters.

### C. Attach `team` onto Instance CPU Series

Suppose `node_host_info` has **one series per host** with value 1 and label `team`.

```promql
rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
*
on(cluster, instance) group_left(team)
node_host_info
```

Multiplying by 1 keeps CPU idle rates intact; results still break down per `cpu` and gain `team`. The metric name is dropped; record aggregated outputs under a new name for long-term reuse.

### D. Select Only Hosts with Valid Metadata

```promql
up{job="node"}
and on(cluster, instance)
node_host_info
```

Unlike multiplication, `and` **only filters** and **keeps LHS `up` name/contents**, without attaching `team`.

### E. Filter Down Exporters

```promql
up{job="node"} == 0
```

Output **keeps `up`**. For 0/1 across all scraped targets:

```promql
up{job="node"} == bool 0
```

output drops `up` and assigns 0/1 per comparison result, still **without synthesizing elements for targets gone from discovery**.

## 24. Debugging Labels and Names in Grafana, Recording Rules, and API

### Step 1 — Run Both Sides Independently

```promql
api_errors_rate5m
api_requests_rate5m
```

Check whether both share the **same cluster/job/instance source**, and whether `status`, `team`, or post-deploy labels exist.

### Step 2 — Use Simple Operations to See Names Disappear

```promql
up{job="api"}
up{job="api"} + 0
up{job="api"} == 0
up{job="api"} == bool 0
```

Compare label sets and `__name__` in Table view. Do not compare results solely by “row count” since filters drop elements failing conditions.

### Step 3 — Test Matching with Explicit Keys

```promql
api_errors_rate5m{status="500"}
/
on(job, instance, service)
api_requests_rate5m
```

If empty, inspect `job,instance,service` labels on both vectors. If many-to-many errors appear, check per-key counts as in Section 22.

### Step 4 — Verify `group_left` and New Schema

```promql
api_requests_rate5m
*
on(job, instance, service) group_left(team, region)
api_build_info
```

Expect `team`/`region` added and **metric name dropped**. If metadata is missing, the corresponding element **vanishes** from multiplication by default rather than keeping its raw value.

### Step 5 — Inspect JSON via API

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api"} + 0' \
  'http://127.0.0.1:9090/api/v1/query'
```

Inside `data.result[*].metric`, check whether `__name__` remains. Repeat with `up{job="api"} == 0` and `up{job="api"} == bool 0` to compare.

### Step 6 — Build Grafana Legends Using Useful Labels

If the query computes error ratio by `service`:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Set the legend to `{{cluster}} / {{service}}` (in your panel/plugin syntax) instead of `{{__name__}}`. Ratios normally **have no metric name** after division.

## 25. Common Mistakes: Right Formula, Wrong Schema

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Assuming `up + 0` stays named `up` | Empty `__name__` legend | Use label-based legends or a recording rule |
| Assuming `up == 0` returns value 1 when true | Table shows `up=0` | Remember default comparison **filters**, not Boolean conversion |
| Assuming `up == bool 0` keeps `up` | Metric name disappears | `bool` converts to 0/1 and drops the name |
| Assuming `on(instance)` keeps all labels from both sides | Loses `job`/`service` in 1-to-1 arithmetic | Choose appropriate key and output schema |
| Assuming `ignoring(status)` preserves `status` | `status` absent in one-to-one match | If LHS has multiple statuses to keep, use `group_left` |
| Assuming `group_left(team)` pulls `team` from LHS | Label missing or query errors | `group_left` copies from **RHS (the one side)** |
| Using `group_right` when LHS is many | Uniqueness error | Pick the true many side; swap operands & fix op if needed |
| Assuming `and on(instance)` copies RHS labels | `team` metadata not attached | Use arithmetic `* on(...) group_left(team)` with value-1 info |
| Using `and` when RHS has value 0 | LHS still retained | Set ops check **presence**, not value |
| Assuming `or` adds two metrics | Output mixes two series sets | `or` is union, left-biased, not addition |
| Running `sum by(job)` then looking for `instance` | `instance` missing | `sum by` keeps only grouping labels |
| Running `topk by(job)` thinking `instance` is lost | Still multiple series/instance | `topk` picks original series so source labels remain |
| Overly broad `on(instance)` key | Cross-cluster mixups or many-to-many | Retain `cluster`, `job`, `instance` per true identity |
| Duplicate info metric on RHS of `group_left` | `multiple matches` error | Ensure 1 info series per matching key |
| Invalid native histogram operand types | Dropped elements, query annotations | Check sample types/operators and API warnings |
| Thinking `bool` restores lost targets | No entry for dropped instance | Check `absent`, `up`, and inventory |
| Using `or vector(0)` for all No data | Unlabeled 0 series misleads viewers | Keep No data explicit; alert missing metrics separately |
| Naming rate/ratio rules `*_total` | Someone runs `rate()` again | Name according to new quantity and unit |

## 26. Exercises with Answers

### Exercise 1 — Name of `up + 0`

**Prompt:** `up{job="api",instance="a"}=1`. What is the name of `up + 0`'s result?

**Answer:** No metric name; value stays 1 and `job`/`instance` labels stay. Vector/scalar arithmetic drops `__name__` even when adding 0.

### Exercise 2 — Filtering with `== 0`

**Prompt:** A has `up=1`, B has `up=0`. Which elements does `up == 0` emit?

**Answer:** Only B, with **original value 0** and **metric name `up`**. A is filtered out.

### Exercise 3 — Same Data with `bool`

**Prompt:** What does `up == bool 0` return?

**Answer:** A is 0, B is 1, **with no metric name**. If C lacks an `up` series in input, no row exists for C.

### Exercise 4 — `on(instance)` and Source Labels

**Prompt:** `a{instance="x",env="prod"} 10` and `b{instance="x",env="dev"} 2`. What does `a / on(instance) b` return?

**Answer:** With these inputs and no duplicate keys, the result is **`{instance="x"} 5`**. `env` is not used for matching and is not preserved in one-to-one `on(instance)` arithmetic output; metric name is dropped. Weigh the risk of mixing two environments.

### Exercise 5 — `ignoring(status)` with Multiple Statuses

**Prompt:** LHS has errors `500` and `503` on one instance; RHS has one total. Why does `LHS / ignoring(status) RHS` error?

**Answer:** After excluding `status` from the key, both LHS elements match the same RHS element. To **keep both statuses**, use `/ ignoring(status) group_left RHS`. For **overall error ratio**, aggregate error rates on the same key first and then divide.

### Exercise 6 — Metadata from RHS

**Prompt:** `api_requests_rate5m * on(job,instance,service) group_left(team) api_build_info`, with info value 1 and `team="checkout"`.

**Answer:** Rate values remain unchanged, `team="checkout"` is copied from RHS, and the metric name is dropped. If the info series is absent, the rate element is not retained automatically.

### Exercise 7 — Does `and` Attach `team`?

**Prompt:** What does `up and on(instance) api_build_info` return when `team` exists only on RHS?

**Answer:** Keeps left-side `up` for instances having info; does **not** attach `team`. `and` only checks presence.

### Exercise 8 — What Is `or`?

**Prompt:** Does `a or b` add two values sharing a matching key?

**Answer:** No. `or` is union; when matched, the LHS element is kept and the matching RHS element is ignored. Unmatched RHS elements are added retaining RHS's original name and labels.

### Exercise 9 — `sum by(job)` vs. `topk by(job)`

**Prompt:** Given `node_load1{job="node",instance="a"}` and `{instance="b"}`, how do the two differ?

**Answer:** `sum by(job)` produces **one summed value per `job`**, dropping `instance` and metric name; `topk by(job)(1,node_load1)` selects **one highest source series per `job`**, keeping `node_load1` and `instance`.

### Exercise 10 — Comparison with `group_right`

**Prompt:** When a non-`bool` comparison uses `group_right`, which side's metric name is kept?

**Answer:** **The right-hand side (RHS)** as an exception per Prometheus docs; when `bool` is added, the name is dropped. Do not confuse this with arithmetic `group_right`, which always drops the name.

### Exercise 11 — Why Does a Rated Error Ratio Lose Its Name?

**Prompt:** Both numerator and denominator are `sum by(service)(rate(...))`, then divided.

**Answer:** Aggregation created service-aggregated series; division is vector/vector arithmetic, so output **has no `__name__`** while keeping `service`. Set a recording rule name such as `service:http_errors:ratio5m` for reuse.

### Exercise 12 — Native Histogram Losing Series

**Prompt:** Two series share a matching key, one a float sample and the other a native histogram sample; `+` is applied.

**Answer:** That operation is invalid for float/histogram combinations; the element is **dropped** and an info annotation is emitted. Do not jump immediately to blaming mismatched labels.

### Exercise 13 — Two Clusters Sharing an Instance Name

**Prompt:** `on(instance)` matches `instance="node-1"` across two clusters, triggering many-to-many or wrong outputs.

**Answer:** Use a discriminating key such as `on(cluster,job,instance)`, fix metadata/target labels if needed, and verify uniqueness before matching.

## 27. Review Checklist for Vector Matching Queries

1. Is this **arithmetic, comparison, set operator, or aggregation**?
2. After the operator, are values **newly computed**, **filtered originals**, or **0/1 flags**?
3. Does arithmetic drop `__name__` as expected?
4. For comparisons, do `bool`, `on`, or `group_right` alter metric-name rules?
5. For `and/or/unless`, are **LHS/RHS** sources preserved properly?
6. Is the **matching key** all compatible labels, `on(...)`, or `ignoring(...)`?
7. Which labels appear **in the output**, distinct from labels used only to match?
8. Does the matching key distinguish `cluster`/`job`/`instance` sufficiently?
9. Does each key have **exactly one element** on the side required to be unique?
10. With `group_left`, is the left side truly many and are copied labels from RHS?
11. With `group_right`, is the right side truly many and are copied labels from LHS?
12. With set operators, did you avoid `group_left`/`group_right` and avoid equating presence with value 1?
13. With `sum by(...)`, did you retain labels essential for dashboards/alerts like `service` and `cluster`?
14. With `topk`, did you remember it **keeps original series** rather than summing into one series per group?
15. If native histograms are present, does the operator support those sample types without warnings/infos?
16. When one side lacks series, is **No data** distinguished from 0, knowing `bool` does not backfill missing data?
17. Does the info metadata metric have **one series per matching key** without exploding series counts?
18. After arithmetic, do Grafana legends use useful labels instead of `__name__` alone?
19. If reused, does the recording rule have a name and labels matching the **new quantity**?
20. Did you verify output in Table/API, checking **metric name, labels, and values**, instead of only glancing at a Graph line?

**Summary:** In PromQL, **the operator is part of the output schema**. Arithmetic transforms values and drops metric names; default comparisons filter and usually preserve the left name with exceptions for `bool`/`on`/`group_right`; `and`/`unless` keep left elements while `or` unions elements across sides; `sum by` groups and drops non-key labels while `topk` keeps original series. `on`, `ignoring`, `group_left`, and `group_right` govern not only **whether series match** but also which labels appear in results. Mastering these rules prevents missing Grafana legends, colliding recording rules, and misrouted alerts as systems scale.

### Official Documentation

- [Prometheus – Operators: arithmetic, comparisons, bool, sets, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Querying basics: data types and label matchers](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Query functions: label_replace, label_join, and native histograms](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Data model: metric name, labels, and time series](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Naming of metrics and labels](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
