# Reading Vector Matching Step by Step and Distinguishing It from SQL Joins

## 1. Objective: Read a PromQL Expression as an Operation on Two Time-Series Sets

In SQL, we are used to writing `JOIN` to combine rows from two tables by a key like `service_id`. In PromQL, we also have two datasets and can match by labels, yet **vector matching is not a SQL JOIN**:

- Each side is an **instant vector**: a set of samples present at a single evaluation timestamp, at most one sample per time series.
- Prometheus **pairs samples with matching label sets**, applies an arithmetic, comparison, or set operator, and produces a result vector.
- In standard arithmetic and comparison operators, **samples without a partner are dropped from the result**. PromQL does not synthesize `NULL` rows like a SQL outer join.
- When one side has multiple series sharing a key and the other has one series, arithmetic/comparison operations require declaring `group_left` or `group_right` explicitly.
- Matching operates on **samples at evaluation time**, not by querying transactional tables with foreign keys, looking up rows at other timestamps, or generating arbitrary Cartesian products.

This lesson belongs to the **Vector Matching** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, supporting Prometheus operations from scraping, discovery, and relabeling through PromQL, label design, recording/alerting rules, TSDB, Grafana, and performance/cardinality optimization.

After this lesson, you will be able to:

1. Interpret a vector-vector operation step by step.
2. Identify matching keys by default and when using `on(...)` or `ignoring(...)`.
3. Recognize and handle one-to-one, many-to-one, and one-to-many matches.
4. Know when `group_left(label...)` and `group_right(label...)` can copy extra labels.
5. Distinguish value operators `+ - * / > ==` from set operators `and`, `or`, `unless`.
6. Avoid mistaking `bool` for a SQL `WHERE` clause.
7. Use inventory/info metrics to enrich labels or detect missing targets.
8. Debug `No data`, `many-to-many matching not allowed`, and mis-multiplied label results.
9. Write semantically accurate PromQL queries when comparing metrics by job/instance/route.

## 2. Visual Mental Model: Vector Matching Runs at One Evaluation Timestamp

Suppose two metrics have been aggregated into **float samples**:

~~~text
requests_per_second{job="checkout",instance="a"} 100
requests_per_second{job="checkout",instance="b"} 40
requests_per_second{job="checkout",instance="c"} 50

errors_per_second{job="checkout",instance="a"} 4
errors_per_second{job="checkout",instance="b"} 2
~~~

These are **hypothetical metrics** for learning matching; real systems typically compute them via `rate()` on HTTP request counters followed by `sum by(...)`.

To compute the **error ratio** per instance, we write:

~~~promql
errors_per_second / requests_per_second
~~~

Expected output:

~~~text
{job="checkout",instance="a"} 0.04
{job="checkout",instance="b"} 0.05
~~~

Instance `c` has requests but no errors; in default vector-vector division, **there is no matched pair for `c`**, so `c` **does not appear**, rather than automatically getting a 0 error ratio.

~~~mermaid
flowchart LR
    subgraph L["LHS: errors_per_second"]
      A1["a: 4"]
      B1["b: 2"]
    end
    subgraph R["RHS: requests_per_second"]
      A2["a: 100"]
      B2["b: 40"]
      C2["c: 50"]
    end
    A1 -->|"match a"| A2
    B1 -->|"match b"| B2
    C2 -.->|"no LHS"| X["No sample emitted"]
    A2 --> O1["4/100 = 0.04"]
    B2 --> O2["2/40 = 0.05"]
~~~

**How this differs from SQL:** in a SQL `LEFT JOIN` with the requests table on the left, you keep `c` with error columns set to `NULL`. In default PromQL vector-vector division, unmatched samples are dropped. A few recent PromQL versions offer **experimental fill modifiers**, but those require explicit opt-in and do not turn PromQL into SQL.

## 3. Seven-Step Process for Reading Any Vector-Matching Expression

Given any expression such as:

~~~promql
A / on(job, instance) group_left B
~~~

do not read it merely as “A divided by B by job and instance.” Follow this sequence:

1. **Identify each side's data type:** scalar, instant vector, or range vector? `rate(counter[5m])` returns an instant vector, whereas `counter[5m]` is a range vector and cannot be used directly as a vector-vector arithmetic operand.
2. **List series present at evaluation time:** inspect labels and sample values of A and B; samples can be absent due to staleness, lookback, scrape failure, or never having been emitted.
3. **Determine the matching key:** default uses all series labels excluding metric name; `on(...)` considers only listed labels; `ignoring(...)` excludes listed labels.
4. **Check sample count per key:** one-to-one, many-to-one, one-to-many, or many-to-many? For many-to-one or one-to-many, arithmetic/comparison operators require the matching group modifier.
5. **Pair samples:** elements without a counterpart are dropped under default semantics. Unpaired samples are not auto-filled with 0.
6. **Evaluate value operation:** divide, multiply, subtract, or compare; with `bool`, matched comparisons yield 0/1. Also check sample-drop rules when histogram types are invalid.
7. **Determine output labels:** the grouping key and group modifier decide surviving labels; vector arithmetic drops the metric name. Verify in Prometheus Table view rather than guessing from SQL `SELECT`.

If an earlier step lacks data or fails to match, later steps cannot “fix” it by renaming the expression.

## 4. One-to-One Matching: The Simplest Case

### 4.1. Default Label Matching

Two metrics:

~~~text
errors_per_second{job="checkout",instance="a"} 4
errors_per_second{job="checkout",instance="b"} 2

requests_per_second{job="checkout",instance="a"} 100
requests_per_second{job="checkout",instance="b"} 40
~~~

Query:

~~~promql
errors_per_second / requests_per_second
~~~

By default, Prometheus pairs elements with **matching label sets and label values**, without treating the `__name__` metric name as a regular matching key.

| Label key | Left value | Right value | Result |
| --- | ---: | ---: | ---: |
| `job=checkout,instance=a` | 4 | 100 | 0.04 |
| `job=checkout,instance=b` | 2 | 40 | 0.05 |

When every key has exactly one left sample and one right sample, it is **one-to-one**.

### 4.2. One Extra Label Can Break Pairing

Now the error side adds a `code` label:

~~~text
errors_per_second{job="checkout",instance="a",code="500"} 4
requests_per_second{job="checkout",instance="a"} 100
~~~

Default query:

~~~promql
errors_per_second / requests_per_second
~~~

**Cannot match** this pair because LHS has `code="500"` while RHS does not. The result can be an empty vector even though both metrics exist. Reading such `No data` as “0% error ratio” is a frequent mistake.

If you know the intended matching labels are `job` and `instance`, fix to:

~~~promql
errors_per_second
/
on(job, instance)
requests_per_second
~~~

With one series per side for each key, the expression matches and returns **0.04**.

Another option:

~~~promql
errors_per_second
/
ignoring(code)
requests_per_second
~~~

This excludes `code` when finding pairs. However, if series still differ on `namespace`, `pod`, or `region`, they still fail to match. That is the core difference between `on` and `ignoring`.

### 4.3. `on(...)` and `ignoring(...)`

| Modifier | Matching rule | Example |
| --- | --- | --- |
| No modifier | Compare all labels (except metric name) | `A / B` |
| `on(job,instance)` | Compare only `job` and `instance` | `A / on(job,instance) B` |
| `ignoring(code)` | Compare all remaining labels after dropping `code` | `A / ignoring(code) B` |
| `on(service,cluster)` | Compare only `service,cluster` | Used after aggregating per service/cluster |
| `ignoring(instance,pod)` | Drop `instance,pod` from key | Risky if multiple series collide on remaining keys |

**Use `on` when the business key is explicit**, and `ignoring` when only a few extra labels need excluding. Never use `on(instance)` if instance names appear across multiple clusters/jobs; a key missing `cluster` or `namespace` causes cross-environment joins or duplicate-key errors.

## 5. Matching Labels Is Not Enough: Key Cardinality Decides

Suppose you have error rates by HTTP status code:

~~~text
http_errors_by_code_per_second{job="checkout",instance="a",code="500"} 4
http_errors_by_code_per_second{job="checkout",instance="a",code="503"} 1
http_errors_by_code_per_second{job="checkout",instance="b",code="500"} 2
~~~

Total requests side:

~~~text
http_requests_per_second{job="checkout",instance="a"} 100
http_requests_per_second{job="checkout",instance="b"} 40
~~~

If you try:

~~~promql
http_errors_by_code_per_second
/
on(job,instance)
http_requests_per_second
~~~

then for key `job=checkout,instance=a`, there are **two series** on the left and only one on the right. This is a **many-to-one** relationship. In arithmetic division, PromQL does not automatically replicate the RHS sample like a SQL JOIN; you must declare the relationship with `group_left`.

### 5.1. Many-to-One Matching with `group_left`

~~~promql
http_errors_by_code_per_second
/
on(job,instance) group_left
http_requests_per_second
~~~

Reading step by step:

1. LHS has 3 samples: a/500=4, a/503=1, b/500=2.
2. RHS has 2 samples: a=100, b=40.
3. Matching key is `job,instance`.
4. LHS has multiple samples for key `a`; RHS has one sample per key.
5. `group_left` declares **the left side is the many side**.
6. Compute each pair: 4/100=0.04; 1/100=0.01; 2/40=0.05.
7. Output keeps `code` from the many side so series remain distinct.

Illustrative result:

~~~text
{job="checkout",instance="a",code="500"} 0.04
{job="checkout",instance="a",code="503"} 0.01
{job="checkout",instance="b",code="500"} 0.05
~~~

This is the **error ratio per status code out of each instance's total requests**, not the combined error ratio across all instances.

### 5.2. Why Can't `ignoring(code)` Replace It?

If you run:

~~~promql
http_errors_by_code_per_second
/
ignoring(code)
http_requests_per_second
~~~

Prometheus still sees **two left-hand series for one key**. `ignoring` only adjusts the **matching key**; it does not permit many-to-one.

Add `group_left`:

~~~promql
http_errors_by_code_per_second
/
ignoring(code) group_left
http_requests_per_second
~~~

These are two orthogonal choices:

- `on/ignoring`: **on which labels** do two samples qualify as a match?
- `group_left/group_right`: **which side may have multiple samples** sharing the same key?

### 5.3. When `group_left` Is Unnecessary

If the goal is **total error ratio per instance**, reduce the error side to one sample per instance first:

~~~promql
sum by (job, instance) (
  http_errors_by_code_per_second
)
/
on(job, instance)
http_requests_per_second
~~~

Now both sides have **one sample per key**, returning to one-to-one. This is usually simpler and safer when `code` breakdown is not needed in output.

**Principle:** aggregating to the target business grain **before matching** avoids complex `group_left` expressions and reduces output series.

## 6. `group_right`: One on Left, Many on Right

`group_right` is the mirror image of `group_left`: the **right side** has multiple series per key, while the left side has one.

Suppose CPU cost per core-hour is configured per host:

~~~text
cpu_core_cost_per_hour{job="compute",instance="node-a"} 0.20
~~~

And CPU usage rate has one series per Pod:

~~~text
pod_cpu_usage_cores{job="compute",instance="node-a",pod="api"} 2
pod_cpu_usage_cores{job="compute",instance="node-a",pod="worker"} 3
~~~

Question: what is the estimated hourly CPU cost for each Pod?

~~~promql
cpu_core_cost_per_hour
*
on(job,instance) group_right
pod_cpu_usage_cores
~~~

Result:

~~~text
{job="compute",instance="node-a",pod="api"} 0.40
{job="compute",instance="node-a",pod="worker"} 0.60
~~~

Example unit: currency/hour, when CPU price is currency/(core·hour) and usage measures average cores at evaluation time. This illustrates matching mechanics only, not real billing policies.

**Reading the syntax:** `group_right` does not mean “RIGHT JOIN keeping unmatched rows.” It means **allow the right side to have multiple series sharing the matching key**. If a Pod on RHS finds no matching cost on LHS, default multiplication still **emits no sample for that Pod**.

### 6.1. Swapping Sides Also Swaps Non-Commutative Operators

For multiplication, swapping sides and switching `group_right` to `group_left` preserves numeric values:

~~~promql
pod_cpu_usage_cores
*
on(job,instance) group_left
cpu_core_cost_per_hour
~~~

However, for division or subtraction, `A/B` does **not** equal `B/A` and `A-B` does not equal `B-A`. Never swap operands merely to clear an error while forgetting to preserve the business formula.

## 7. Copying Labels from the “One” Side with `group_left(label...)`

A very common use case is **metadata enrichment**, such as attaching `team` and `region` from an info metric.

Suppose CPU usage per instance:

~~~text
process_cpu_seconds_per_second{job="checkout",instance="a"} 0.65
process_cpu_seconds_per_second{job="checkout",instance="b"} 0.40
~~~

Metadata metric (hypothetical gauge **always equal to 1**):

~~~text
target_info{job="checkout",instance="a",team="payments",region="vn"} 1
target_info{job="checkout",instance="b",team="payments",region="sg"} 1
~~~

To pull metadata from RHS while keeping CPU usage values:

~~~promql
process_cpu_seconds_per_second
*
on(job, instance) group_left(team, region)
target_info
~~~

Each CPU sample is multiplied by 1, preserving its value. `team` and `region` from the **one side** (RHS) are added to the result:

~~~text
{job="checkout",instance="a",team="payments",region="vn"} 0.65
{job="checkout",instance="b",team="payments",region="sg"} 0.40
~~~

**Note:** this assumes `target_info` is designed with exactly one series per `(job,instance)` carrying `team/region` metadata. It is not a separate SQL lookup table; it is still a **numeric metric** enabling multiplication.

### 7.1. When Does This Fail?

If `(job=checkout,instance=a)` has **two** `target_info` series—e.g., metadata from two sources or a team label change leaving two series overlapping in lookback:

~~~text
target_info{job="checkout",instance="a",team="payments",region="vn"} 1
target_info{job="checkout",instance="a",team="legacy",region="vn"} 1
~~~

RHS is no longer unique for key `job,instance`. The query fails with **multiple matches for labels** or **many-to-many matching not allowed** rather than guessing a team label.

To fix:

1. Determine which source owns emitting `target_info`.
2. Inspect metadata transitions, rollouts, and label sets.
3. Filter or aggregate to **one true series** per matching key; never use arbitrary `max` to hide conflicting metadata.
4. If metadata is unnecessary, drop the join and query CPU usage directly.

### 7.2. Do Not Pull Dynamic Labels into Unbounded Series

Labels like `team` and `region` have bounded values, whereas `user_id`, `order_id`, or `request_id` grow per event. Pulling high-cardinality metadata with `group_left(...)` inflates label sets and recording/remote-write costs.

Evaluate dashboard/alert needs before copying extra labels; metadata used for cost attribution should be stable with clear ownership.

## 8. Why Is Many-to-Many Rejected for Arithmetic/Comparison?

Suppose errors are split by `code`:

~~~text
errors{job="checkout",instance="a",code="500"} 4
errors{job="checkout",instance="a",code="503"} 1
~~~

and requests are split by `method`:

~~~text
requests{job="checkout",instance="a",method="GET"} 100
requests{job="checkout",instance="a",method="POST"} 50
~~~

You write:

~~~promql
errors / on(job,instance) group_left requests
~~~

Both LHS and RHS have **two samples sharing key** `job=checkout,instance=a`. PromQL cannot know:

- Of the 4 `500` errors, how many were GET vs. POST?
- Of the 1 `503` error, how many were GET vs. POST?
- Should each code be paired with every method into four divisions?

SQL would emit **4 result rows** when joining on `job,instance` and leave interpretation to you. PromQL **does not perform automatic Cartesian products** for arithmetic/comparison. It rejects the match because results cannot be uniquely identified by declared label semantics.

### 8.1. Fix by Clarifying the Business Question

To get **overall error ratio per instance**, aggregate both sides to the shared key:

~~~promql
sum by (job,instance) (errors)
/
on(job,instance)
sum by (job,instance) (requests)
~~~

To get **error ratio per method**, the error metric must also carry a reliable `method` label, then aggregate both sides by `job,instance,method`.

Never guess how `code=500` splits across GET/POST if the raw error metric lacks `method`. That is **missing measurement data**, not a syntax problem solvable by adding `group_left`.

### 8.2. Key Error Signals

| Error / Symptom | Meaning |
| --- | --- |
| `many-to-many matching not allowed: matching labels must be unique on one side` | Matching key is not unique on the side required to be “one” or on both sides |
| `multiple matches for labels: grouping labels must ensure unique matches` | Result could produce indistinguishable output series |
| Query returns empty vector | Likely no matching pairs, not automatic value 0 |
| Query succeeds yet returns too few series | Unmatched samples due to differing labels or missing telemetry |
| Wrong ratios after label changes | Wrong matching key or duplicated input series |

Never add group modifiers by “trial and error until it runs.” Identifying the right **key and aggregation level** is the meaningful fix.

## 9. Differences Between Arithmetic/Comparison and Set Operators

PromQL has three set (*logical/set*) operators on instant vectors:

- `and`: intersection by **presence**.
- `or`: union, preferring LHS samples when matched.
- `unless`: keeps LHS samples **without** a matching RHS.

Differences from arithmetic:

1. They **perform no arithmetic on sample values**.
2. They allow **many-to-many matching** on labels to check presence.
3. They **never take `group_left`/`group_right`**.
4. They accept `on(...)` or `ignoring(...)` to determine label matches.

### 9.1. `and`: Keep LHS Sample When RHS Matches

Suppose:

~~~text
queue_depth{job="checkout",instance="a"} 87
queue_depth{job="checkout",instance="b"} 20

up{job="checkout",instance="a"} 0
up{job="checkout",instance="b"} 1
~~~

To find high queues **on targets failing scrapes**:

~~~promql
(queue_depth > 50)
and on(job,instance)
(up == 0)
~~~

LHS leaves `a=87`; RHS leaves `a=0`; output **keeps `a`'s `queue_depth` with value 87**. This is intersection by **sample presence**, never multiplying/dividing 87 and 0.

### 9.2. Beware `bool` Inside `and`

Logical bug when intending to filter only failing targets:

~~~promql
(queue_depth > 50)
and on(job,instance)
(up == bool 0)
~~~

`up == bool 0` emits **sample value 0 for healthy targets and 1 for failing targets**. `and` **does not read value 0 as false**; it sees a **present** sample and keeps high queues on healthy targets too.

The right way is `up == 0` (filter), or explicitly filtering the flag with `(up == bool 0) == 1`.

### 9.3. `or`: Supplement Series When LHS Is Missing

Suppose you want a label-less total traffic value for a single-stat panel:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m]))
or vector(0)
~~~

If the sum has no sample, `vector(0)` provides a 0 fallback. However, that is a **display policy**, not proof the service is healthy.

Across multiple services, `vector(0)` **lacks a `service` label**, so it cannot emit one 0 row for each missing service. Keyed zero-filling requires an expected identity source or anchor series.

### 9.4. `unless`: Detect Unobserved Entities

Suppose a management system emits an inventory metric:

~~~text
expected_target{job="checkout",instance="a"} 1
expected_target{job="checkout",instance="b"} 1
expected_target{job="checkout",instance="c"} 1

up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
~~~

Query:

~~~promql
expected_target
unless on(job,instance)
up
~~~

Result:

~~~text
expected_target{job="checkout",instance="c"} 1
~~~

`c` vanished from metrics, whereas `b` still has `up=0` so `unless` does **not** flag `b` as missing. Keep a separate `up==0` alert for scrape failures.

`expected_target` is an **illustrative inventory-derived metric**, not a built-in Prometheus metric. If the inventory itself disappears, this query cannot detect identities it does not know about.

## 10. Comparing PromQL Matching with SQL JOIN on the Same Data

### 10.1. Picturing Two SQL Tables

Suppose we have tables:

**errors_by_code**

| job | instance | code | value |
| --- | --- | --- | ---: |
| checkout | a | 500 | 4 |
| checkout | a | 503 | 1 |
| checkout | b | 500 | 2 |

**requests_total**

| job | instance | value |
| --- | --- | ---: |
| checkout | a | 100 |
| checkout | b | 40 |
| checkout | c | 50 |

SQL might read:

~~~sql
SELECT
    e.job, e.instance, e.code,
    e.value / NULLIF(r.value, 0) AS error_ratio
FROM errors_by_code AS e
INNER JOIN requests_total AS r
  ON e.job = r.job
 AND e.instance = r.instance;
~~~

A SQL `INNER JOIN` produces three rows from the three errors because SQL allows **one requests row to join many error rows** without requiring explicit group modifier syntax.

The PromQL query with the same **arithmetic goal**:

~~~promql
http_errors_by_code_per_second
/
on(job,instance) group_left
http_requests_per_second
~~~

Yet they are not equivalent languages, because **SQL tables are sets of rows** while PromQL operates on **time-series samples** with explicit matching cardinality.

### 10.2. Semantics Comparison Table

| Aspect | SQL JOIN | PromQL vector matching |
| --- | --- | --- |
| Data unit | Rows in tables | Samples at a single evaluation time in instant vectors |
| Key | Columns in `ON` clause | Labels by default or via `on`/`ignoring` |
| Post-match operation | `SELECT` expressions/columns | Arithmetic, comparison, trigonometric, or set operators |
| One-to-many | Supported natively by SQL JOIN | Arithmetic/comparison requires `group_left`/`group_right` |
| Many-to-many | Can produce Cartesian product | Arithmetic/comparison rejects unless one side is unique |
| Unmatched rows | Depends on INNER/LEFT/RIGHT/FULL JOIN; may emit `NULL` | Arithmetic/comparison normally drops unmatched |
| Empty values | Has SQL `NULL` | No sample means absent series, **not 0 or NULL** |
| Comparison result | Used in `WHERE` or returns boolean | Filters by default; `bool` returns 0/1 **only for matched samples** |
| Metadata enrichment | JOIN lookup table | Arithmetic with info metric + `group_left(label)` |
| Time | Arbitrary timestamp columns and conditions | Matches vectors at the same evaluation time; selectors may read differing windows |
| Result identity | Rows can share duplicate columns | Result series must have distinguishable label sets |

### 10.3. PromQL Does Not Have Arbitrary Columns Like SQL

A metric `target_info{job,instance,team,region} 1` is not a table with arbitrary string columns. Labels are **series identity strings**, while sample values are numbers/histograms. “Carrying `team`” via `group_left(team)` is not equivalent to selecting arbitrary string columns across relational tables.

Likewise, PromQL has no “join arbitrary entities” if both sides lack a shared key or if you want complex inequality joins like `A.time BETWEEN B.start AND B.end`. For event/transaction analytics, logs, traces, or SQL databases are more appropriate.

### 10.4. Notable Exception: Experimental Fill Modifiers

Modern Prometheus docs describe `fill(value)`, `fill_left(value)`, and `fill_right(value)` modifiers that substitute values when **one side of a binary match is missing**. They work only **when enabled via feature flag** `--enable-feature=promql-binop-fill-modifiers` on supporting versions, not as universal default semantics.

Even when enabled:

- They only fill when **one side has a sample and the other lacks one**, never creating entities absent on both sides.
- With `group_left/right` copying labels from an absent side, those labels cannot be guessed.
- They do not apply to set operators `and`/`or`/`unless`.
- Filling 0 into a division denominator yields `+Inf`; filling 0 **does not mean missing data actually measured zero**.

Therefore, in foundational lessons and production without experimental flags, assume **unmatched elements are dropped** in arithmetic/comparison, and build dedicated no-data signals where needed.

## 11. Production Example: 5xx Error Ratio per Service

HTTP server counters commonly have `service`, `instance`, `status`, `method`. To get the **5xx request ratio** per service:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Here:

1. `rate(...)` converts counters to requests/s per series.
2. LHS `sum by(service)` merges `status,method,instance` for 5xx requests only.
3. RHS `sum by(service)` sums total requests.
4. Each matching key has one series per service on each side.
5. Division is **one-to-one**; no `group_left` needed.
6. Result is a ratio in 0–1 if metrics and selectors are accurate.

**Pitfall:** if a service has no `status=5xx` series in the window while having total requests, LHS is empty; division yields nothing for that service rather than 0.

### 11.1. Deliberately Handling Missing 5xx Series

Assuming total requests/s exists for services you want displayed, anchor zeros from the total:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on(service)
  (
    0 * sum by (service) (
      rate(http_requests_total[5m])
    )
  )
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Key point: `0 * total` carries the **exact `service` label**, producing a 0 sample for services with traffic yet no 5xx series. Services lacking total traffic are still omitted. Zero denominators still need handling per SLO/traffic rules.

### 11.2. When You Need 5xx Ratio by Route

To retain the `uri` label:

~~~promql
sum by (service, uri) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on(service, uri)
sum by (service, uri) (
  rate(http_requests_total[5m])
)
~~~

Both sides aggregate to `service,uri`, keeping the match one-to-one. However, `uri` must be a **stable route template**, not raw URLs containing per-request IDs; otherwise cardinality explodes and SLOs become meaningless.

## 12. Debugging Vector Matching One Side at a Time

When a query returns No data or a many-to-many error, investigate **in order**, not by guessing modifiers.

### 12.1. Step A: Inspect LHS and RHS Independently

Example query:

~~~promql
http_errors_by_code_per_second
/
on(job,instance) group_left
http_requests_per_second
~~~

Run separately:

~~~promql
http_errors_by_code_per_second
~~~

~~~promql
http_requests_per_second
~~~

In Prometheus Expression Browser **Table** view, note:

- Which labels actually appear on each series.
- Whether `job`/`instance`/`cluster` match expectations.
- Whether series are missing, stale, or not yet emitted by exporters.
- Whether samples are 0, `NaN`, or native histograms.

### 12.2. Step B: Count Series per Matching Key

~~~promql
count by (job, instance) (
  http_errors_by_code_per_second
)
~~~

~~~promql
count by (job, instance) (
  http_requests_per_second
)
~~~

On our example:

~~~text
LHS checkout/a: 2, checkout/b: 1
RHS checkout/a: 1, checkout/b: 1
~~~

Thus **LHS is many and RHS is one**. `group_left` is valid.

To catch unexpected duplicate keys on the side meant to be unique:

~~~promql
count by (job, instance) (
  http_requests_per_second
) > 1
~~~

If this returns samples, inspect why RHS is no longer “one.” Count using the **exact key used by the query**; if the real query uses `on(cluster,namespace,job,instance)`, include all four labels in `count by(...)`.

### 12.3. Step C: Compare Differing Labels

If LHS has `pod` while RHS only has `instance`, default matching fails. Do not immediately write `ignoring(pod)` if `instance` is non-unique. Ask:

1. Do they genuinely represent the same instance?
2. Can one `instance` exist across two clusters?
3. Should metadata like `region`/`environment` be in the key?
4. Do we need per-Pod metrics or service-level totals?
5. When Pods roll over, do we want a stable service identity?

When the goal is **service-wide**, prefer aggregating:

~~~promql
sum by (cluster, service) (metric_a)
/
on(cluster, service)
sum by (cluster, service) (metric_b)
~~~

instead of forcing per-IP/Pod joins across mismatched schemas.

### 12.4. Step D: Inspect Unmatched Pairs Without Defaulting to Zero

If target `c` has `requests_per_second` without `errors_per_second`, determine:

- Does the exporter create error metrics only after the first error?
- Was the error metric dropped by `metric_relabel_configs`?
- Is an unemitted status code legitimately 0?
- Is the target `up=0` or gone from discovery?
- Is the query reading a timestamp with no sample or mismatched `offset`?

When you cannot distinguish “0 errors” from “lost telemetry,” state the limitation clearly on dashboards and maintain separate scrape/no-data alerts.

### 12.5. Step E: Inspect Sample Types and Annotations

In modern PromQL, vectors can hold **float samples** or **native histogram samples**. Arithmetic operators do not support all sample-type mixes:

- Float/float supports standard arithmetic.
- Histogram/float has restricted rules (multiplication; division with histogram on the left).
- Float/histogram or histogram/histogram have invalid operations; Prometheus drops samples with info/warn annotations.
- Histogram-histogram comparisons support `==`/`!=` but not ordering comparisons; float/histogram comparisons are invalid.

Thus **missing output is not always caused by label mismatches**. Check sample types and Prometheus annotations when working with native histograms.

## 13. Evaluation Time and Matching: Not a Temporal SQL Join

Suppose you want to compare current traffic with one week ago:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
-
on(service)
sum by (service) (
  rate(http_requests_total[5m] offset 1w)
)
~~~

At every evaluation time T:

- Left side evaluates the request rate near **T**.
- Right side evaluates the request rate near **T − 1 week**.
- Once both sides become instant vectors, Prometheus matches **by `service` label**, without requiring raw source timestamps to align.

If last week the service had `service="billing-old"` and today uses `service="billing"`, the two samples will not match. Maintain stable label schemas or transition recording rules rather than using `on()` to pretend two different names are identical.

In range queries, matching runs **repeatedly at every step**. There is no direct JOIN across every sample inside two range vectors; use `rate`, `increase`, `avg_over_time`, or subqueries first to compare windows/distributions.

## 14. Combining Labels and Alerting: Avoid Semantic Mistakes

### 14.1. Per-Service Error Ratio Alert

~~~yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{job="checkout",status=~"5.."}[5m])
            )
            /
            on(service)
            sum by (service) (
              rate(http_requests_total{job="checkout"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "5xx ratio on {{ $labels.service }} exceeds 5%"
          description: "5xx errors exceeded 5% of traffic for 10 minutes."
~~~

The final comparison **omits `bool`**, because Prometheus alerting treats **sample presence** as firing. With `> bool 0.05`, healthy series still emit sample 0 and trigger alerts.

### 14.2. Never Drop `cluster` When Matching

In multi-cluster setups, if `service="checkout"` exists in both `prod-a` and `prod-b`, grouping only by service **mixes clusters**:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

That may intentionally compute a global SLI, but if alerts must **isolate incidents per cluster**, keep the key:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on(cluster, service)
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
~~~

**Designing the matching key before writing alerts** ensures alerts never merge systems in different health states.

### 14.3. Having Matched Samples Does Not Guarantee Semantic Validity

If one side measures total traffic and the other is a gauge of active connections, PromQL still allows:

~~~promql
http_requests_per_second / on(job,instance) active_connections
~~~

Yet the output is requests/s per connection, **not an error ratio**. Proper label matching is only a technical prerequisite; business formulas also require matching **quantities, units, and time windows**.

## 15. Comparing Common Errors

| Symptom | Possible cause | Fix direction |
| --- | --- | --- |
| Both metrics have data, division empty | Labels differ, no matching pairs | Compare labels in Table view; apply `on/ignoring` deliberately |
| Used `ignoring(status)` yet still many-to-one error | LHS has multiple statuses per key | Add `group_left` for per-status or aggregate first |
| Used `group_left` yet duplicate RHS | One RHS key has two series | Fix RHS data/selector so key is unique |
| Many-to-many error | Both sides have multiple series per key | Aggregate to meaningful grain; no Cartesian product |
| Error ratio empty on service with no 5xx yet | 5xx Counter has not created a series | Add deliberate fallback anchored on total |
| `and` keeps healthy targets | RHS uses `up == bool 0` emitting sample 0 | Use `up == 0` to filter RHS |
| Used `or vector(0)` yet missing `service` label | `vector(0)` fallback lacks labels | Use labeled anchor/inventory or surface No data |
| Division yields `+Inf` | Zero denominator or zero-filled denominator | Check data, traffic guard, and division semantics |
| Mixed clusters | Key `on(instance)` or `on(service)` too narrow | Keep `cluster,namespace,job` as needed |
| `team` label flaps continuously | Two `target_info` series share key during rollout | Keep one valid metadata series; check staleness/lookback |
| Fewer output series than expected | Unmatched pairs, comparison filter, invalid sample type | Inspect each side, matching keys, and annotations |
| Group modifier errors with `and` | `group_left/right` unsupported on set operators | Use only `on/ignoring` with `and/or/unless` |
| Swapped `A/B` to `B/A` to silence error | Reversing operands flips division meaning | Keep right numerator/denominator order |
| Treated `No data` as 0 | Missing sample differs from value 0 | Check `up`, `absent()`, and expected data |
| Used `group_left` to attach user ID | High-cardinality metadata label | Use stable labels; avoid per-request dimensions |
| Metric name unexpectedly vanishes | Vector-vector arithmetic strips metric name | Name a clear recording rule; inspect in Table view |
| `bool` comparison still lacks lost target | `bool` outputs 0/1 only for matched pairs | Use inventory/`absent` for missing data |

## 16. Step-by-Step Practice Exercises

### Exercise 1 — Default Key

Given:

~~~text
A{job="api",instance="a",region="vn"} 20
B{job="api",instance="a"} 5
~~~

Does the query:

~~~promql
A / B
~~~

match?

**Answer:** No, label sets differ on `region`. If matching by `job,instance` is genuinely valid and each key is unique, use `A / on(job,instance) B`, yielding **4**.

### Exercise 2 — Many-to-One Relationship

Given:

~~~text
errors{job="api",instance="a",code="500"} 5
errors{job="api",instance="a",code="503"} 2

requests{job="api",instance="a"} 100
~~~

Write the error ratio per code.

**Answer:**

~~~promql
errors / on(job,instance) group_left requests
~~~

Result: code 500 = 0.05; code 503 = 0.02.

### Exercise 3 — Distinguishing `on` from `group_left`

Why can:

~~~promql
errors / on(job,instance) requests
~~~

still error even when the key is right?

**Answer:** `on(...)` only defines the matching key; when `errors` has multiple codes on the same key and `requests` has one sample, it remains many-to-one requiring `group_left` or pre-aggregating `errors`.

### Exercise 4 — Metadata Join

Per-instance CPU gauge, metadata `target_info` with value 1 and label `team`. Write a query adding `team` without changing values.

**Answer:**

~~~promql
process_cpu_usage
*
on(job,instance) group_left(team)
target_info
~~~

Condition: `target_info` has **only one series per `job,instance`**, and labels/values match assumptions.

### Exercise 5 — Counting Duplicate Keys

`target_info` must be unique by `job,instance`. Write an expression returning only keys with multiple series.

**Answer:**

~~~promql
count by (job,instance) (target_info) > 1
~~~

Outputs samples only for non-unique keys.

### Exercise 6 — Many-to-Many Cannot Match Automatically

Error side has multiple `code` values; total request side has multiple `method` values on the same `job,instance`. How do you get the overall error ratio?

**Answer:** aggregate both sides to one sample per key first:

~~~promql
sum by (job,instance) (errors)
/
on(job,instance)
sum by (job,instance) (requests)
~~~

Do not invent an error breakdown by method if the raw error metrics lack `method`.

### Exercise 7 — How Does SQL LEFT JOIN Differ from `group_left`?

Pod `c` has traffic yet no error metric. When dividing `errors/requests` with `group_left`, does the output automatically create `c=0`?

**Answer:** No. `group_left` only allows **multiple left series to match one right series**; unmatched series are still dropped under default semantics. Filling 0 requires clear business justification, an anchor series, and never equating missing telemetry with 0 errors.

### Exercise 8 — `unless` Detecting Lost Targets

Expected inventory has targets a, b, c; `up` has a=1, b=0. Which query returns `c`?

**Answer:**

~~~promql
expected_target unless on(job,instance) up
~~~

`c` lacks a matching `up` sample. `b` still has `up=0` so it is not flagged as missing.

### Exercise 9 — `bool` Pitfall

Why does this query not restrict to down targets' queues?

~~~promql
(queue_depth > 50)
and on(job,instance)
(up == bool 0)
~~~

**Answer:** RHS also emits a sample for `up=1` targets, just with flag value 0. `and` checks **presence**, never treating 0 as false. Use `up == 0`.

### Exercise 10 — Comparing Across Clusters

The same `service="checkout"` runs in two clusters. To compute error ratios per cluster, which labels must both sides retain?

**Answer:** aggregate by `by(cluster,service)` and use `on(cluster,service)` in division. Do not use `on(service)` alone if SLIs are per cluster.

## 17. Checklist Before Deploying Vector-Matching Queries

- [ ] Confirmed LHS/RHS are instant vectors and sample values share aligned time semantics.
- [ ] Ran both sides separately to inspect labels, values, and sample types.
- [ ] Selected a matching key distinguishing `cluster,namespace,job,instance` or `service` as needed.
- [ ] Know `on(...)` **includes only** listed labels; `ignoring(...)` **excludes** listed labels.
- [ ] Counted series per key on LHS/RHS before choosing a group modifier.
- [ ] Avoided `group_left/right` if aggregating to one-to-one answers the business question.
- [ ] Used `group_left` only when **LHS is many**, `group_right` when **RHS is many**.
- [ ] Labels in `group_left(label...)`/`group_right(label...)` come from the one side; verified uniqueness.
- [ ] Avoided confusing `group_left` with SQL LEFT JOIN keeping unmatched rows.
- [ ] Remembered arithmetic/comparison drops unmatched by default; No data != 0.
- [ ] Avoided forcing many-to-many matches by dropping critical identity labels.
- [ ] Used `and/or/unless` when the goal is **presence** filtering/union, not arithmetic calculation.
- [ ] Avoided `bool` on the RHS of `and` as if it were a boolean `WHERE` clause.
- [ ] When zero-filling, used a reliable labeled anchor and handled zero-division/no-data.
- [ ] Kept `rate()` before counter aggregation and matched compatible windows.
- [ ] Inspected results in Table view, verifying output labels and recording rule names.
- [ ] For native histograms, checked sample types and annotations if outputs vanish.
- [ ] Avoided adding high-cardinality metadata labels into series/recording rules.
- [ ] Alerted on scrape failures and missing targets/metrics separately from error ratios.
- [ ] Avoided experimental features like `fill` without explicit version/flag support.
- [ ] Ran `promtool check rules` and tested queries on live data before enabling production alerts.

**Key takeaway:** Read PromQL vector matching in order: **two sample sets → label key → samples per key → cardinality modifier → pair lookup → value operation → output label set**. `on/ignoring` answers “match on which labels?”, `group_left/right` answers “which side has many series?”, and `and/or/unless` checks presence only. Unmatched **does not mean sample equals 0**, and `group_left` is **not** a SQL LEFT JOIN.

## References

- [Prometheus — Operators: vector matching, group modifiers, set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Querying basics: instant/range vectors and sample types](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Functions: rate, absent, and sample functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Data model and time-series labels](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Vector matching examples](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching)
