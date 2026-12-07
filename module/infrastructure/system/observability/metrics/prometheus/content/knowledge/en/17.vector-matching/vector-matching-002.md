# on and ignoring to Specify Labels Participating in Matching

PromQL does not only read individual metrics in isolation. When computing an **error ratio**, a **usage-to-limit ratio**, or joining a metric with workload metadata, Prometheus needs to combine **two instant vectors**. The hardest part is not the division or multiplication operator, but **determining which series on the left-hand side is allowed to match with which series on the right-hand side**.

The two keywords **on(...)** and **ignoring(...)** allow you to specify **which labels are used to find matching pairs**. If chosen incorrectly, an expression can return an **empty vector**, silently drop some series, mix environments, or fail with **many-to-many matching not allowed**. A query that looks syntactically sound can feed wrong results into Grafana, recording rules, or alerts.

This lesson belongs to the **Vector Matching** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Its learning scope connects scraping, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality handling. The focus is on **on and ignoring to specify labels participating in matching**; **group_left**, **group_right**, and set operators are introduced to the extent needed to avoid invalid combinations.

**After this lesson, you will be able to:**

1. Distinguish vector-vector matching from vector-scalar operations and from **sum by(...)** aggregations.
2. Predict default matching pairs from label sets, then fix them accurately using **on(label1, label2)** or **ignoring(label3)**.
3. Explain why element counts and per-key cardinality determine **one-to-one** versus **many-to-one** matching.
4. Understand that **no match found** differs from a “value of 0”, even when using **bool** comparisons.
5. Write and verify safe **error ratio**, **resource usage/limit**, metadata join, alerting, and recording rule queries.

## 1. What Is Vector Matching and When Does Prometheus Need It?

### 1.1. An Instant Vector Can Contain Multiple Series

For example, a metric that already computes request rate:

~~~text
http_requests:rate5m{service="checkout",instance="checkout-a",environment="production",method="GET"}  12
http_requests:rate5m{service="checkout",instance="checkout-a",environment="production",method="POST"}  6
http_requests:rate5m{service="checkout",instance="checkout-b",environment="production",method="GET"}  18
http_requests:rate5m{service="checkout",instance="checkout-b",environment="production",method="POST"}  4
http_requests:rate5m{service="payments",instance="payments-a",environment="production",method="GET"}  20
~~~

These are **five distinct series**, even though the metric name is the same. The metric name and the full label set identify a series in TSDB. At evaluation time, an instant-vector selector returns one present sample per series without automatically summing them.

Suppose another metric holds the desired requests-per-second limit on each instance:

~~~text
http_request_limit{service="checkout",instance="checkout-a",environment="production"}  30
http_request_limit{service="checkout",instance="checkout-b",environment="production"}  40
http_request_limit{service="payments",instance="payments-a",environment="production"}  80
~~~

We want to divide **actual rate by limit**. However, the left-hand side has the **method** label, while the right-hand side **does not**. Prometheus needs to know whether GET and POST series may match the same instance limit, and if so, which labels form the matching condition.

### 1.2. Vector Matching Occurs in Two-Vector Operations

Binary operators between two **instant vectors** use a pair-matching mechanism, such as:

~~~promql
metric_left / metric_right
~~~

~~~promql
metric_left > metric_right
~~~

~~~promql
metric_left and metric_right
~~~

Arithmetic operators **+**, **-**, **\***, **/**, **%**, **^** and comparison operators **==**, **!=**, **>**, **<**, **>=**, **<=** use matching when both operands are vectors. Set operators **and**, **or**, **unless** also use label sets to decide which series appear.

By contrast:

~~~promql
http_requests:rate5m * 100
~~~

multiplies **each sample of one vector by the scalar 100**, **without matching a second vector**; do not write **on(...)** in a vector-scalar multiplication expression.

**sum by(...)** is not vector matching either: it is a **single-vector aggregation**, merging multiple series into label groups before or after matching depending on the expression.

### 1.3. Evaluation Flow Diagram

~~~mermaid
flowchart LR
  L["Left instant vector (LHS)"] --> K["Build matching key using on/ignoring"]
  R["Right instant vector (RHS)"] --> K
  K --> U{"Valid matching key and multiplicity?"}
  U -->|"One valid pair"| O["Compute operation, emit result sample"]
  U -->|"No pair"| N["Drop unmatched element from default result"]
  U -->|"Invalid multiplicity"| E["Matching error: many-to-many / non-unique"]
~~~

All of these decisions happen **at a single evaluation timestamp**. When Grafana plots a graph, the engine evaluates repeatedly at different timestamps. Two series may match at one moment yet **fail to match at another** due to discovery changes, scrape errors, staleness, or label changes.

## 2. Sample Dataset for Reasoning About Matching Keys

We use two hypothetical metrics, each an **instant vector** at the same timestamp. All values are **floats** with clearly defined units.

### 2.1. Left Vector: Errors per Second

| ID | service | instance | environment | method | status | Value |
|---|---|---|---|---|---|---:|
| L1 | checkout | checkout-a | production | GET | 500 | **2** |
| L2 | checkout | checkout-b | production | GET | 500 | **3** |
| L3 | checkout | checkout-a | production | POST | 500 | **1** |
| L4 | payments | payments-a | production | GET | 500 | **4** |
| L5 | checkout | checkout-stage-a | staging | GET | 500 | **1** |

All L1–L5 have the hypothetical metric name **http_errors:rate5m**. They represent HTTP 500 rate by **service, instance, environment, method, status**.

### 2.2. Right Vector: Requests per Second

| ID | service | instance | environment | method | status label? | Value |
|---|---|---|---|---|---|---:|
| R1 | checkout | checkout-a | production | GET | Absent | **40** |
| R2 | checkout | checkout-b | production | GET | Absent | **60** |
| R3 | checkout | checkout-a | production | POST | Absent | **20** |
| R4 | payments | payments-a | production | GET | Absent | **80** |
| R5 | checkout | checkout-stage-a | staging | GET | Absent | **10** |
| R6 | checkout | checkout-b | production | POST | Absent | **30** |

All R1–R6 carry the metric name **http_requests:rate5m**. Values are request rates for the same service/instance/environment/method, but **without the status label**.

We want to compute the 500 error ratio:

\[
\text{error ratio}=\frac{\text{500 errors per second}}{\text{total requests per second}}
\]

Per instance/method, the logical pairs are L1/R1, L2/R2, L3/R3, L4/R4, and L5/R5. **R6 has no LHS** because there is no error series for checkout-b POST at this timestamp.

### 2.3. Expected Results If Matching Is Correct

| Pair | Division | Ratio |
|---|---|---:|
| L1 / R1 | 2 / 40 | **0.05 (5%)** |
| L2 / R2 | 3 / 60 | **0.05 (5%)** |
| L3 / R3 | 1 / 20 | **0.05 (5%)** |
| L4 / R4 | 4 / 80 | **0.05 (5%)** |
| L5 / R5 | 1 / 10 | **0.1 (10%)** |
| No LHS / R6 | No pair | **No sample produced from default division** |

**Warning:** the table does not say R6 has a 0% error ratio. It only states that the LHS error metric has no corresponding series. That could be because no errors occurred yet so the Counter was never initialized, or because data was lost due to instrumentation/scrape errors; drawing a conclusion requires source context.

## 3. Default: Matching the Entire Set of Normal Labels

### 3.1. Default Matching

The following query attempts to divide two instant vectors:

~~~promql
http_errors:rate5m / http_requests:rate5m
~~~

Under default one-to-one matching, Prometheus compares **all normal labels** of both series, **without requiring identical metric names**. In the sample table, L1 has **status="500"** while R1 **lacks status**. Hence the two label sets are not identical and **do not match**.

The result can be **empty**, even though both individual vectors contain samples. That is not evidence that the error rate or request rate is 0.

### 3.2. Inspect Both Sides Before Fixing the Query

Run:

~~~promql
http_errors:rate5m
~~~

and:

~~~promql
http_requests:rate5m
~~~

Inspect each label set. If left and right differ only by **status**, that is a cue to consider **ignoring(status)**. If they have multiple differing labels, or you want to define a stable key set, consider **on(service, instance, environment, method)**.

Do not immediately add **group_left** just because a division returns no results: the issue may simply be a **mismatched key**, not many-to-one multiplicity yet.

### 3.3. Different Metric Names Are Not the Main Cause

The two metric names **http_errors:rate5m** and **http_requests:rate5m** differ, yet they can still match if the label sets used for matching are identical. Metric name equality is not a default matching key in vector-vector operations, contrary to a common beginner misconception.

Vector-vector arithmetic operations normally **drop the metric name in the output**. Do not write a matching query expecting the output to retain the original metric name for Grafana legends; use appropriate labels or a recording rule name instead.

## 4. ignoring(...): Exclude Specific Labels from the Matching Condition

### 4.1. Syntax

~~~promql
<left_vector> / ignoring(status) <right_vector>
~~~

This means: **match all other normal labels, but exclude the status label from the matching key**.

Applying this to the sample dataset:

~~~promql
http_errors:rate5m
/
ignoring(status)
http_requests:rate5m
~~~

After ignoring `status` on LHS, each series L1–L5 finds its corresponding partner R1–R5 by **service, instance, environment, method**. The results are **0.05, 0.05, 0.05, 0.05, and 0.1**, respectively.

Written on a single line, the following is also valid:

~~~promql
http_errors:rate5m / ignoring(status) http_requests:rate5m
~~~

### 4.2. What Does the Matching Key Look Like?

For L1 and R1:

~~~text
L1 labels:
  service=checkout
  instance=checkout-a
  environment=production
  method=GET
  status=500

R1 labels:
  service=checkout
  instance=checkout-a
  environment=production
  method=GET

ignoring(status) -> key for both:
  (service=checkout, instance=checkout-a, environment=production, method=GET)
~~~

L2/R2 and the remaining pairs work the same way.

**ignoring(status) does not delete the status label from TSDB or alter the input metric.** It only changes how labels are evaluated **within the current operation**. In one-to-one arithmetic, the result label set typically consists of the grouping/matching labels; ignored labels do not automatically become distinct output dimensions.

### 4.3. When ignoring(status) Is Not Enough

Suppose RHS gets an additional label **scrape_cluster="central"**, while LHS does not have it. If the query remains:

~~~promql
http_errors:rate5m / ignoring(status) http_requests:rate5m
~~~

both sides **still differ on scrape_cluster**, so they will not match. You could add this label to `ignoring`:

~~~promql
http_errors:rate5m
/
ignoring(status, scrape_cluster)
http_requests:rate5m
~~~

However, that is only valid if dropping `scrape_cluster` **does not merge genuinely separate systems**. If `scrape_cluster` distinguishes production clusters or tenants, ignoring it can produce wrong results or trigger a many-to-many error.

A solution with a clearer data contract may be **on(service, instance, environment, method)**, provided that key is unique and does not mix clusters.

### 4.4. ignoring Is Not Aggregation

If LHS has:

~~~text
http_errors:rate5m{service="checkout",instance="a",method="GET",status="500"} 2
http_errors:rate5m{service="checkout",instance="a",method="GET",status="503"} 3
~~~

and RHS has:

~~~text
http_requests:rate5m{service="checkout",instance="a",method="GET"} 100
~~~

then using **ignoring(status)** gives **two LHS series the same key**, while RHS has only one. The **default one-to-one** operation will **fail with a duplicate/non-unique match error**, rather than automatically adding 2+3 into 5.

To compute the total error ratio, aggregate LHS first:

~~~promql
sum by (service, instance, method) (
  http_errors:rate5m
)
/
on(service, instance, method)
http_requests:rate5m
~~~

This assumes `environment` and cluster-isolating labels are not needed in the three-label example above. In production, preserve required **cluster/environment/tenant** isolation keys. If you want the **ratio per individual status**, use controlled **group_left** as shown in Section 7.

**Remember:** **ignoring removes labels from the matching key; it does not combine two series into one sample.** Summing values is the responsibility of aggregations like **sum by(...)**.

## 5. on(...): Use Only the Listed Labels as the Matching Key

### 5.1. Syntax

~~~promql
<left_vector> / on(service, instance, environment, method) <right_vector>
~~~

**on(...)** declares **the exact set of labels allowed to participate in matching**. Labels outside this list are not used to decide whether two series pair up.

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

For L1–L5 and R1–R6, the output matches the **ignoring(status)** example: five ratios **0.05, 0.05, 0.05, 0.05, 0.1**.

The difference is that **on** locks the matching key contract to exactly **service, instance, environment, method**. If a **scrape_cluster** label later appears on only one side, the query still uses the listed labels; however, if `scrape_cluster` actually separates two sources with the same service/instance, the query can mis-match or raise duplicate errors.

### 5.2. on and ignoring Can Yield the Same Result Yet Are Not Always Equivalent

With the current standard label set:

~~~promql
http_errors:rate5m / ignoring(status) http_requests:rate5m
~~~

and:

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

both match series with equal service/instance/environment/method and ignore `status` differences.

However, they behave differently when **label schemas change**:

| Schema change | **ignoring(status)** | **on(service,instance,environment,method)** |
|---|---|---|
| RHS gains label **exporter="a"** | `exporter` still participates in matching and may break matches | `exporter` does not participate in matching |
| Both gain differing **cluster** labels | `cluster` still participates, keeping sources separate | `cluster` does not participate, risking mixed sources |
| LHS gains **route** label absent on RHS | `route` still participates, potentially losing matches | `route` does not participate, potentially creating multiple LHS per key |
| `method` renamed on RHS to `http_method` | `method` differs/missing → may not match | `method` absent on RHS → may not match |
| New `zone` label on both sides with different values | Different zones so no match | `zone` is ignored; may match if other keys collide |

**Neither option is universally safer across all systems.** **on** states the relationship key explicitly and shields against irrelevant extra labels affecting matching, but requires guaranteeing that the key is **unique and does not mix tenants/regions/clusters**. **ignoring** fits when you know one or a few specific labels to exclude while requiring all remaining labels to match.

### 5.3. Warning When the on Key Is Too Narrow

Suppose there are four series:

~~~text
left_metric{service="checkout",instance="a",environment="production"}  2
left_metric{service="checkout",instance="b",environment="production"}  3
right_metric{service="checkout",instance="a",environment="production"} 20
right_metric{service="checkout",instance="b",environment="production"} 30
~~~

The following is too narrow:

~~~promql
left_metric / on(service) right_metric
~~~

Because both **two LHS** and **two RHS** series have `service="checkout"`, a single **service** key maps to multiple series on both sides; vector-vector arithmetic cannot perform arbitrary many-to-many matching and will error.

It is valid when **service + instance + environment** forms unique pairs:

~~~promql
left_metric
/
on(service, instance, environment)
right_metric
~~~

The result is two ratios **2/20** and **3/30**.

**Do not fix this error by automatically adding group_left.** In this example, both sides have multiple series for **service**, so there is **no unique “one” side** for `group_left`/`group_right` to legitimize. You must refine the key or aggregate one/both sides according to data semantics.

### 5.4. on() with an Empty List

PromQL allows **on()** to match without considering any normal labels. When one side has exactly one series and the other also has one series, this permits the two elements to match regardless of labels.

However, if either side has multiple series, an empty key forces all elements onto the same key and typically triggers a matching error. **Do not use on() as an all-to-all wildcard join**; PromQL does not offer an arbitrary Cartesian product between two vectors this way.

For the “single total used as denominator for all series” problem, you can sometimes use **scalar(...)**, or **group_left** with a carefully designed single-element side, while ensuring valid semantics and missing-data handling.

### 5.5. on Does Not Replace Label Selection in Selectors

Distinguish:

~~~promql
http_errors:rate5m{environment="production"}
/
on(service, instance, environment, method)
http_requests:rate5m{environment="production"}
~~~

- **{environment="production"}** **filters input data**, dropping any non-production series.
- **on(..., environment, ...)** **selects the matching key**, and does not itself filter series down to production.
- **Both matter** when a single Prometheus holds multiple environments.

For example:

~~~promql
http_errors:rate5m / on(service, instance, method) http_requests:rate5m
~~~

can mix staging and production if service/instance/method names overlap across environments. Even if no duplicate error occurs immediately, this remains a business logic hazard.

## 6. Comparing on and ignoring Through Practical Questions

### 6.1. Workflow for Choosing the Right Keyword

Before writing a query, answer:

1. **What is the unit of each series?** Request rate per instance, error rate per status, CPU usage per container, or quota per namespace?
2. **What unit must the output have?** Per service, per instance, per route, or per cluster?
3. **Which labels uniquely identify the shared entity between both sides?** Cluster, namespace, pod, container, instance, service, method?
4. **Which labels are secondary classifications on only one side?** `status`, `code`, `version`, `exporter`, `route`?
5. **How many times does each key appear on LHS/RHS?** One-to-one, many-to-one, one-to-many, or many-to-many?
6. **Are data-isolation semantics required?** Never drop cluster/tenant/environment just because service names match.
7. **Are enough output labels preserved for alerting, grouping, and dashboards?**

### 6.2. Decision Table

| Situation | Usually appropriate choice | Condition |
|---|---|---|
| Two vectors differ only by **status** on one side | **ignoring(status)** | After dropping `status`, remaining key must be unique per side |
| Match on **namespace, pod** when metrics have other auxiliary labels | **on(namespace, pod)** | `pod` needs `cluster` added if multi-cluster |
| Match on **service, environment, method** | **on(service, environment, method)** | Must aggregate or include `instance` if multiple series remain |
| One side has extra **route** with multiple routes, RHS is a per-service denominator | **on(service) group_left** | RHS must be unique per service; retain required isolation labels |
| Both sides have multiple series per service with no distinguishing key | **Aggregate or fix instrumentation** | `group_left/right` does not permit arbitrary many-to-many |
| Only keep LHS if RHS exists | **and on(...)** | Set operator; does not multiply/divide values |
| Keep LHS only if RHS does not exist | **unless on(...)** | Presence-based anti-join; does not count matched pairs |

### 6.3. Matching Keys Must Reflect the True Entity

The question **“Container CPU usage vs. CPU limit of the same container”** typically needs the key:

~~~text
cluster, namespace, pod, container
~~~

Using only **pod** is insufficient when two namespaces share pod names; it is also insufficient if source metrics are mixed across two clusters.

An illustrative example assuming both vectors are validly aggregated with **one sample per container**:

~~~promql
container:cpu_usage_cores:rate5m
/
on(cluster, namespace, pod, container)
container:cpu_limit_cores
~~~

The result is CPU usage relative to limit for each container. In real systems, limit metrics may come from `kube-state-metrics` with different labels and metric names; confirm both datasets/units are **cores** and that the matching key is unique.

### 6.4. Same Label Name with Different Semantics

Suppose LHS uses **instance** for the application endpoint, while RHS uses **instance** for the `kube-state-metrics` scrape endpoint. Despite sharing the name **instance**, they **do not represent the same entity**. Using **ignoring(status)** still leaves `instance` in the key, causing the two sides not to match.

**Do not fix this by unconditionally dropping `instance`.** Identify common entity labels like cluster/namespace/pod, aggregate, and normalize labels if necessary. **Identical label names do not guarantee identical semantics**; differing label names do not automatically convert into one another either.

## 7. Many-to-One and group_left/group_right: When on/ignoring Is Not Enough

### 7.1. Why Is on/ignoring Not Enough to Fan Out?

Consider the data:

~~~text
http_requests:rate5m{service="checkout",instance="a",method="GET"}   12
http_requests:rate5m{service="checkout",instance="a",method="POST"}   6

http_request_limit{service="checkout",instance="a"}                 30
~~~

Both GET and POST share **the same instance limit=30**. If you write:

~~~promql
http_requests:rate5m
/
on(service, instance)
http_request_limit
~~~

there are **two LHS** series for the key and **one RHS** series. Default one-to-one matching is invalid and can report **multiple matches for labels** or require a group modifier.

Instead, use:

~~~promql
http_requests:rate5m
/
on(service, instance)
group_left
http_request_limit
~~~

**group_left** means **LHS is the many side, RHS is the one side**. Each GET/POST request rate is divided by the same limit=30:

| method | Rate | Limit | Result |
|---|---:|---:|---:|
| GET | 12 | 30 | **0.4** |
| POST | 6 | 30 | **0.2** |

**These are per-method ratios against the shared limit**, not total utilization of the entire instance. If the limit is a shared quota for the whole instance, the true total utilization is **(12+6)/30=0.6**; aggregate by instance first.

### 7.2. Better Option When You Want One Ratio per Instance

~~~promql
sum by (service, instance) (
  http_requests:rate5m
)
/
on(service, instance)
http_request_limit
~~~

Assuming RHS is unique per service/instance, LHS after **sum by** is also unique, so `group_left` is unnecessary. The result for instance `a` is **0.6**.

**Before adding group_left to silence an error, ask whether the use case truly needs multiple output series or a single aggregated series.** If the output needs one ratio per instance, aggregating first is clearer and produces fewer series.

### 7.3. group_left Can Copy Labels from the One Side

Suppose RHS contains the **team** label:

~~~text
http_request_limit{service="checkout",instance="a",team="web"} 30
~~~

and LHS only has service/instance/method; you can write:

~~~promql
http_requests:rate5m
/
on(service, instance)
group_left(team)
http_request_limit
~~~

The result keeps labels from the multiple LHS series while **copying `team` from RHS** as listed in `group_left`. The **team** label is metadata **not used for matching** in this query; the query must still guarantee **one unique RHS per service+instance**.

When using **on(...)**, do not place the same label in both the **on** key list and the **group_left** copy list. Keep the roles of **matching labels** and **carried-over labels** separate.

### 7.4. group_right for One-to-Many on RHS

If **LHS** has exactly one sample per key while **RHS** has multiple samples by method, the form is:

~~~promql
http_request_limit
*
on(service, instance)
group_right
http_requests:rate5m
~~~

**group_right** means **RHS is the many side** and LHS is the one side. Each RHS element pairs with one LHS limit. However, multiplication here produces units of **limit × request rate**, which is not a useful metric without a specific need.

If you need to **divide request rate by limit**, the natural order is **request rate on the left** and **limit on the right**, using **group_left** as in Section 7.1. **Do not reverse division operands just to use group_right**, because a/b differs from b/a.

### 7.5. Group Modifiers Cannot Rescue Many-to-Many

Suppose both vectors have multiple samples sharing key **service="checkout"**:

~~~text
LHS: {service="checkout",instance="a"} 10
LHS: {service="checkout",instance="b"} 20

RHS: {service="checkout",zone="vn-a"} 30
RHS: {service="checkout",zone="vn-b"} 40
~~~

Using:

~~~promql
left_metric / on(service) group_left right_metric
~~~

still errors because RHS is **not unique by service**. Using `group_right` also errors because LHS is not unique. PromQL matching does not automatically perform a general 2×2 arithmetic division.

How to fix depends on the goal:

- If you want **total LHS / total RHS by service**, aggregate each side with **sum by(service)** first.
- If you want exact instance-zone comparisons, you need an explicit **instance↔zone relationship** from labels/metadata, not guesswork.
- If one side was supposed to have one sample per service, fix instrumentation or remove duplicates before matching.
- If you need an arbitrary business many-to-many join, model the data in another system; PromQL is not a general SQL join engine.

### 7.6. Scope of Group Modifiers

**group_left** and **group_right** apply to **arithmetic, comparison, and certain other binary operators supporting vector matching** per the docs; they **are not used with set operators and/or/unless**. Set operators already handle multiple series per key using **set presence semantics** without group modifiers.

## 8. Matching Key Multiplicity: Check with count Before Fixing Expressions

### 8.1. One-to-One, Many-to-One, Many-to-Many

| LHS count/key | RHS count/key | Case | Handling |
|---:|---:|---|---|
| 1 | 1 | **One-to-one** | `on`/`ignoring` may suffice |
| 2+ | 1 | **Many-to-one** | `group_left` if keeping multiple LHS; or aggregate LHS |
| 1 | 2+ | **One-to-many** | `group_right` if keeping multiple RHS; or aggregate RHS |
| 2+ | 2+ | **Many-to-many** | Cannot match arithmetically directly; fix key/model/aggregate |
| 1 | 0 | **No match** | Dropped from default arithmetic/comparison result |
| 0 | 1 | **No match** | Dropped from default arithmetic/comparison result |

Important: **one-to-one does not mean both vectors must have the same number of series**; it only means **no more than one element shares the same key on each side**. Some keys may exist on only one side and be dropped under no-match semantics.

### 8.2. Detecting Duplicate Keys with count by

When intending to match on service/instance/environment/method, run separately:

~~~promql
count by (service, instance, environment, method) (
  http_errors:rate5m
)
~~~

~~~promql
count by (service, instance, environment, method) (
  http_requests:rate5m
)
~~~

For tables L1–L5 and R1–R6, each key appears once per side, fitting **one-to-one**.

If LHS has multiple statuses per service/instance/method:

~~~promql
count by (service, instance, environment, method) (
  http_errors:rate5m
) > 1
~~~

displays keys with **multiple LHS series**, proving you must aggregate or design many-to-one before matching.

Check RHS duplicates similarly. **count by** must use the exact label set intended in **on(...)**; if using **ignoring(status)**, list all meaningful remaining keys, including cluster/tenant, rather than counting only by service and drawing overly broad conclusions.

### 8.3. Example of Running count to Spot a Wrong Key

Suppose RHS is meant to have one sample per service but actually has one per cluster:

~~~text
http_request_limit{service="checkout",cluster="cluster-a"} 30
http_request_limit{service="checkout",cluster="cluster-b"} 40
~~~

The query:

~~~promql
count by (service) (
  http_request_limit
)
~~~

returns **{service="checkout"} 2**.

Hence a query using **on(service)** is not unique. If the two clusters represent distinct entities, match by **on(service,cluster)** while ensuring LHS also carries the real `cluster` label. **sum by(service)** on RHS would yield one sample but could wrongly sum two limits belonging to separate clusters; fixing the key is safer than arbitrary aggregation.

### 8.4. Missing Labels Problem

When choosing the key:

~~~promql
on(cluster, namespace, pod)
~~~

if a series **lacks `cluster`**, its key value for that dimension has no label. Two series from different sources both missing `cluster` yet sharing namespace/pod can still collide on the same key.

**Adding a label name to `on` does not populate missing label values.** Ensure both vectors are properly instrumented/relabeled and carry source-distinguishing labels. If `cluster` was lost upstream, the query cannot infer the true cluster from the pod name.

### 8.5. Key Counting Does Not Replace Semantic Checks

Having one unique sample per key on each side **does not prove the match is valid**. For instance, both sides might have **instance="a"** from different systems, where one measures CPU usage and the other measures an unrelated organization's quota: PromQL will return valid numbers that are factually wrong.

Verify **units**, **label definitions**, **scrape locations**, **metric sources**, **tenant/cluster**, and **data meaning** before treating a division as a valid operational ratio.

## 9. on/ignoring in Comparisons: Filtering vs. Returning 0/1

Comparison operators **==**, **!=**, **>**, **>=**, **<**, **<=** can match two instant vectors using **on** or **ignoring**. By default, comparisons **filter for pairs satisfying the condition**, rather than returning Boolean 0/1. The **bool** modifier changes how results are returned **for matched pairs**, but does not generate results for keys missing on one side.

### 9.1. Without bool: Filter and Keep the Left-Hand Value

To see which instance/method pairs have HTTP 500 errors exceeding 5% of request rate:

~~~promql
http_errors:rate5m
> on(service, instance, environment, method)
(http_requests:rate5m * 0.05)
~~~

Checking L1–L5 and R1–R6:

| Pair | Errors/s | 5% of total/s | Condition > | Result |
|---|---:|---:|---|---|
| L1/R1 | 2 | 2 | False | Absent |
| L2/R2 | 3 | 3 | False | Absent |
| L3/R3 | 1 | 1 | False | Absent |
| L4/R4 | 4 | 4 | False | Absent |
| L5/R5 | 1 | 0.5 | True | **Present, keeps LHS=1** |
| R6 missing LHS | – | 1.5 | Unmatched | Absent |

The value 1 from L5 is **one error/second**, not a synthesized Boolean true. Without `bool`, pairs evaluating to false **disappear from the vector**, unlike keeping a 0 value.

### 9.2. With bool: Return 0/1 Only for Matched Pairs

~~~promql
http_errors:rate5m
> bool on(service, instance, environment, method)
(http_requests:rate5m * 0.05)
~~~

Results:

- L1/R1, L2/R2, L3/R3, L4/R4 match and evaluate to false → **0**.
- L5/R5 matches and evaluates to true → **1**.
- R6 lacks LHS → **no sample**, **not 0**.

Using **bool** does not solve absent numerators, scrape failures, label mismatches, or duplicate matches. **No sample is not the number 0.**

For error ratio alerts, a more direct expression is usually:

~~~promql
(
  http_errors:rate5m
  /
  on(service, instance, environment, method)
  http_requests:rate5m
) > 0.05
~~~

After vector-vector division, **> 0.05** is a vector-to-**scalar** comparison requiring no vector matching in the final step. Still check for zero denominators and data availability.

### 9.3. Metric Names and Output Labels

Under PromQL semantics:

- **Vector-vector arithmetic** drops the **metric name** from output, even if **__name__** is listed in `on()`.
- **Vector-vector comparison without bool** usually preserves the left-hand metric name, except cases such as **on(...)** which drops the metric name and **group_right** which has a rule keeping the right-hand name.
- **Comparison with bool** drops the metric name.
- Output labels depend on matching/grouping and operator type. Do not assume post-division results retain a **status** label that was excluded from a one-to-one key.

Inspect the output label set in the Prometheus UI/API, especially for Grafana legends and Alertmanager routing. A recording rule sets a new metric name via **record:** but does not restore labels dropped inside the expression.

### 9.4. bool Does Not Apply to Set Operators

~~~promql
left_metric and bool on(service) right_metric
~~~

is not valid syntax: **bool only applies to comparisons**, and does not turn `and`/`or`/`unless` into Boolean value conditions. For set operators, PromQL decides based on **element presence**, as shown next.

## 10. and, or, unless Use Matching Keys Without Numeric Arithmetic

The three operators **and**, **or**, **unless** also match two instant vectors by labels and accept **on/ignoring**. However, they operate on **series presence**, not dividing or multiplying samples.

### 10.1. and: Keep LHS If RHS Has an Element with the Same Key

~~~promql
http_requests:rate5m
and on(service, instance, environment)
service_ready
~~~

The result preserves LHS samples whenever at least one `service_ready` sample with the same key is found. **RHS does not need to equal 1** to count as present: an RHS value of 0 is still a present element.

To keep only when readiness=1:

~~~promql
http_requests:rate5m
and on(service, instance, environment)
(service_ready == 1)
~~~

The **== 1** comparison without `bool` filters out 0 samples from RHS before applying `and`.

### 10.2. unless: Keep LHS When Key Is Absent on RHS

~~~promql
http_requests:rate5m
unless on(service, instance, environment)
(service_ready == 0)
~~~

This keeps LHS elements that do not have an RHS flagged `readiness=0`. **Do not conclude all kept series are healthy**: if the readiness metric is missing, there is no RHS element to exclude LHS. When using this for alerting, check absence/scrape health too.

### 10.3. or: Combine Elements with Non-Overlapping Keys

~~~promql
left_metric or on(service, instance) right_metric
~~~

Keeps LHS elements and adds RHS elements whose keys are absent on the left. When keys match, the left-hand element takes precedence.

**or does not add two numeric values.** If LHS and RHS measure metrics with different units, combining them under a shared legend can mislead. Zero-filling via **or vector(0)** makes sense only when absence semantics are clearly defined, never as a default to hide scrape failures.

### 10.4. Set Operators Accept Multiple Series per Key

For example:

~~~text
errors_rate{service="checkout",instance="a",status="500"}  2
errors_rate{service="checkout",instance="a",status="503"}  3
requests_rate{service="checkout",instance="a",method="GET"} 40
requests_rate{service="checkout",instance="a",method="POST"} 20
~~~

The query:

~~~promql
errors_rate and on(service, instance) requests_rate
~~~

keeps **both `errors_rate` series**, because RHS has matching service/instance. It **does not raise a many-to-many error** the way arithmetic division would: it is purely a presence check.

Do not combine **group_left/group_right** with **and/or/unless**; group modifiers are only for supported operators like arithmetic/comparison.

### 10.5. Do Not Drop Data-Isolation Keys

A query:

~~~promql
target_probe_success and on(service) up
~~~

could retain a probe for cluster A simply because cluster B has an **up** metric for the same service. If both sources share label semantics, consider:

~~~promql
target_probe_success and on(cluster, environment, service) up
~~~

This is still only an example: **up** may belong to the exporter rather than the probed target. Verify the semantics of **instance**, **job**, and **probe_location** in your discovery/relabeling pipeline.

## 11. Operational Scenarios: Error Ratio, CPU Limit, and Metadata Joins

### 11.1. Aggregated Per-Service Error Ratio

An application instruments Counter **http_requests_total** with labels such as **service, environment, instance, route, method, status_class**. To get the 5-minute production HTTP 5xx ratio per service:

~~~promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="production",
      status_class="5xx"
    }[5m]
  )
)
/
on(service, environment)
sum by (service, environment) (
  rate(
    http_requests_total{environment="production"}[5m]
  )
)
~~~

Here:

1. **rate** computes Counter speed per series before summing, avoiding incorrect reset handling across replicas.
2. **sum by(service,environment)** creates one sample per service/environment on each side.
3. **on(service,environment)** makes the matching key explicit.
4. Division returns **error ratio**, without automatically multiplying by 100.

If a service has no 5xx series in the numerator, its result may be **absent**, not 0% by default. Design deliberate Counter initialization/zero-filling and monitor scrape health.

### 11.2. Why Is ignoring(status_class) Unnecessary Above?

After:

~~~promql
sum by (service, environment) (...)
~~~

both output vectors retain only **service** and **environment**. The **status_class** label has already been removed by aggregation. Therefore using:

~~~promql
on(service, environment)
~~~

is explicit about the label contract; using **ignoring(status_class)** here solves nothing extra. **on/ignoring operates on the labels of the two direct inputs at the operator site**, not on original raw sample labels already dropped by an earlier aggregation.

### 11.3. Container CPU Utilization vs. Limit

Suppose a Kubernetes cluster has standardized metrics:

- Counter **container_cpu_usage_seconds_total**, rated into **CPU cores in use**.
- CPU resource limit Gauge representing **allocated cores**.
- Container identity key: **cluster, namespace, pod, container**.

An illustrative PromQL query:

~~~promql
sum by (cluster, namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      container!="",
      image!=""
    }[5m]
  )
)
/
on(cluster, namespace, pod, container)
max by (cluster, namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  }
)
~~~

**Conditions:** both metrics exist with proper labels; `kube-state-metrics` metric names and limit representations may vary by version. This example uses **max** on limits to ensure one sample per key if duplicate identical values exist; **do not use `max` to hide two conflicting limit sources** without investigating.

If a container has no configured CPU limit or RHS is absent, there is no partner for division; the output may omit that container. If the limit is 0, division yields infinity/NaN; filter and validate conditions before plotting utilization.

### 11.4. Attaching Team Metadata via group_left

A metadata metric can be instrumented in info form:

~~~text
service_info{service="checkout",environment="production",team="web",owner="platform"} 1
service_info{service="payments",environment="production",team="payments",owner="billing"} 1
~~~

Per-service request rate metric:

~~~text
service:http_requests:rate5m{service="checkout",environment="production"} 60
service:http_requests:rate5m{service="payments",environment="production"} 80
~~~

To display `team` in Grafana or alerting labels:

~~~promql
service:http_requests:rate5m
*
on(service, environment)
group_left(team)
service_info
~~~

**on(service,environment)** specifies the key. **group_left(team)** carries `team` from RHS to LHS, provided RHS is **unique** per service/environment. Because **service_info** has value 1, multiplication preserves request rates.

If `service_info` has two owners/teams for the same service/environment, RHS is not unique and the query will error. Identify the authoritative metadata source; do not use `group_left` as a random owner picker.

**Warning:** if `service_info` temporarily disappears, the request rate metric may be dropped from the join output even though real traffic continues. Do not let non-essential enrichment drop critical alert signals; evaluate alerts on raw metrics and handle metadata separately.

### 11.5. Avoid Averaging Ratios with Different Weights

For example, checkout has 10 errors in 1,000 requests, while payments has 5 errors in 10 requests:

~~~text
Checkout error ratio = 10 / 1000 = 1%
Payments error ratio =  5 /   10 = 50%
Average of two ratios = (1% + 50%) / 2 = 25.5%
Overall request ratio = (10 + 5) / (1000 + 10) = ~1.485%
~~~

Even if matching with **on(service)** computes accurate per-service ratios, **avg(per-service ratios)** does not give the system-wide ratio. For an overall ratio, sum **numerators and denominators** across the same request population before dividing.

### 11.6. Matching in Multi-Prometheus HA Systems

Two HA Prometheus instances may remote-write the same metric with different **replica** labels:

- **ignoring(replica)** puts both copies on the same matching key, easily causing duplicate matches when the other side also has duplicates.
- **on(service)** further risks mixing clusters/tenants that share service names.
- **group_left/right** is not an HA source-selection algorithm.
- A backend/query layer with proper **HA dedup** is where duplicates should be resolved, or sources must be filtered deliberately.

Do not treat dropping the `replica` label from the key as deduplication. **on/ignoring only controls label matching**, not removing a replica source from TSDB.

## 12. Runbook: Empty Results, Duplicate Matching Errors, or Wrong Values

### 12.1. Typical Symptoms

| Symptom | Common cause | How to verify |
|---|---|---|
| Both vectors have data, division returns empty | Default label sets differ | Run LHS/RHS separately, compare labels |
| Adding `ignoring(status)` is still empty | Other labels differ, e.g., `exporter`/`cluster` | Compare labels beyond `status`; consider explicit `on` key |
| Adding `on(service)` reports duplicate series | `service` key is not unique | Run **count by(service)** on each side |
| Using `group_left` still errors | RHS is not unique per key | Inspect the one side; fix key or aggregate |
| Error ratio disappears when errors drop to 0 | Numerator metric not initialized | Check 5xx Counter and data availability |
| Query succeeds without error yet ratio makes no sense | Matched wrong entities across tenants/clusters | Audit isolation labels and metric contracts |
| Output missing `team` label | `on` does not copy RHS metadata | Need valid `group_left(team)` or source labeling |
| Output missing metric name | Vector-vector arithmetic drops metric name | Use recording rule name or appropriate legend |
| `bool` comparison does not emit 0 for an instance | Pair failed to match rather than evaluating false | Check presence on both sides |
| `and` keeps series even when RHS value is 0 | `and` checks presence, not value | Filter RHS with **== 1** first |
| Query after `on` edit runs slowly or loses groups | Key too broad/narrow, many series or churn | Inspect input/key cardinality |
| Grafana and local results differ | Remote backend/HA dedup/labels differ | Check datasource and cluster labels |

### 12.2. Step-by-Step Investigation

**Step 1 — Inspect both vectors independently:**

~~~promql
http_errors:rate5m
~~~

~~~promql
http_requests:rate5m
~~~

Verify label names, values, sample counts, and evaluation timestamp. If one side is empty, **on** cannot recreate missing series. Inspect **up**, target discovery, scrape errors, **metric_relabel_configs**, recording rule evaluations, or remote write.

**Step 2 — Define the expected key:**

~~~text
cluster + environment + service + instance + method
~~~

If a system lacks `cluster`, verify explicitly whether its data truly resides in a single cluster. Do not drop `cluster` if the other side spans multiple clusters.

**Step 3 — Check multiplicity per key:**

~~~promql
count by (service, instance, environment, method) (
  http_errors:rate5m
)
~~~

~~~promql
count by (service, instance, environment, method) (
  http_requests:rate5m
)
~~~

If either side has more than one sample per key, one-to-one may not fit. Decide whether **sum by(...)** is needed to produce one sample per key, or if fan-out via `group_left`/`group_right` is genuinely intended.

**Step 4 — Test the minimal valid match:**

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

Verify at least one pair manually by hand. Never check only “query didn't error” and ship to alerting.

**Step 5 — Verify output labels and values:**

- Do the ratio's units, time window, and request population match?
- Does output retain `service`, `environment`, `cluster`, `team`?
- Were samples lost due to no match?
- Is a 0 sample being confused with missing data?
- Is there HA double counting?
- Is there risk of 0 denominators or NaN/Inf?

**Step 6 — Cross-check before moving to recording/alerting:**

Record output series count, labels, and thresholds. If an alert routes on **team**, verify that label exists in output or is validly attached. Test on canary before enabling production alerts.

### 12.3. Querying via API and Checking warning/info

Example instant query via HTTP API:

~~~bash
curl -G \
  --data-urlencode 'query=http_errors:rate5m / on(service,instance,environment,method) http_requests:rate5m' \
  http://localhost:9090/api/v1/query
~~~

When successful, **data.result** shows each label set and sample value. If there are no matches, **result** may be an empty array; if cardinality is invalid, the API returns an error instead of a valid numeric ratio.

**warnings** or **infos** fields (when present) can help spot invalid sample-type combinations or dropped calculations. Do not add a new label to `on` to bypass an error before understanding the message.

### 12.4. Testing and Rollback

Before modifying a running recording rule/alert:

1. Record the old expression and critical output labels.
2. Run the new query on the same datasource/time range.
3. Count series per side and result count; check missing keys.
4. Pick representative production/staging/cluster keys and verify ratios by hand.
5. Inspect HA groups, instance labels, pod rollouts, and metadata ownership.
6. Compare firing alerts before/after on canary.
7. Roll back if the new query reduces coverage or mixes separate sources.
8. Never delete or overwrite TSDB data to work around PromQL matching bugs.

## 13. Recording Rules, Alerting, and Performance

### 13.1. Recording Rule with Explicit Service Key

A recording rule can persist an error ratio after aggregation:

~~~yaml
groups:
  - name: checkout-vector-joins
    interval: 30s
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              environment="production",
              status_class="5xx"
            }[5m])
          )
          /
          on(service, environment)
          sum by (service, environment) (
            rate(http_requests_total{environment="production"}[5m])
          )
~~~

Upon evaluation, the recording rule produces a new metric carrying only labels present in the expression output. It **does not backfill services missing a numerator** or restore labels dropped by aggregation.

### 13.2. Ratio and Threshold Alert

~~~yaml
groups:
  - name: checkout-ratio-alerts
    rules:
      - alert: ServiceHigh5xxRatio
        expr: |
          (
            sum by (service, environment) (
              rate(http_requests_total{
                environment="production",
                status_class="5xx"
              }[5m])
            )
            /
            on(service, environment)
            sum by (service, environment) (
              rate(http_requests_total{environment="production"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx on {{ $labels.service }}"
          description: "Check numerator, denominator, and scrape health."
~~~

**for: 10m** requires the condition to remain true across evaluations, not that PromQL computes a 10m window ratio beyond `[5m]`. If matching breaks, the alert may stop firing — so maintain independent alerts for **up=0**, missing required data, and target inventory.

### 13.3. Query Cost and Cardinality

Suppose each side has 200,000 series. Even if the output has only a few hundred services after aggregation, Prometheus still reads/computes over those input series; vector matching also builds a lookup key map at evaluation time.

Things to control:

- Keep metric names and selectors specific; avoid unbounded scans.
- Make **on** keys unique enough to avoid unintended fan-out.
- High-cardinality labels like **request_id/session_id/raw URL** must not be stored as per-request dimensions in TSDB.
- HA data must be deduplicated at the proper layer; `ignoring(replica)` does not replace dedup.
- Repeated recording rules across key variants need series and evaluation-duration budgets.
- Do not use `group_left` to force joins against metadata tables with duplicate rows per key.

Do not assume **on with fewer labels** is always faster: it can trigger duplicate/many-to-many errors or mix unrelated data. Prioritize **semantic correctness**, then measure performance on real workloads.

### 13.4. When to Use sum by Before Joining

If the goal is **error ratio of an entire service**, it is easier to maintain when you produce **one sample per service/environment** first, then apply `on`:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service, environment)
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

However, if a single backend holds multiple clusters, retain **cluster** in filters and keys. Trying to shrink query size with **sum by(service)** can merge multiple clusters into one invalid business service. Grouping labels and matching keys must share the exact same identity contract.

## 14. Practice Exercises: Predict Matched Pairs and Fix Queries

### 14.1. Hypothetical Dataset

Reuse tables L1–L5 and R1–R6 from Section 2:

~~~text
LHS http_errors:rate5m
L1 checkout checkout-a       production GET  status=500  2
L2 checkout checkout-b       production GET  status=500  3
L3 checkout checkout-a       production POST status=500  1
L4 payments payments-a       production GET  status=500  4
L5 checkout checkout-stage-a staging    GET  status=500  1

RHS http_requests:rate5m
R1 checkout checkout-a       production GET   40
R2 checkout checkout-b       production GET   60
R3 checkout checkout-a       production POST  20
R4 payments payments-a       production GET   80
R5 checkout checkout-stage-a staging    GET   10
R6 checkout checkout-b       production POST  30
~~~

Each row has labels **service, instance, environment, method**; LHS adds **status=500**. These are float samples representing per-second rates at the same evaluation time, not metrics guaranteed to exist on every Prometheus.

### 14.2. Exercise 1 — Explain Default Division

~~~promql
http_errors:rate5m / http_requests:rate5m
~~~

**Answer:** LHS has `status` while RHS does not. In the sample data, no pair has identical normal label sets, so division returns an empty vector. This does not prove both input vectors are empty: run each side separately to confirm.

### 14.3. Exercise 2 — Fix with ignoring

~~~promql
http_errors:rate5m
/
ignoring(status)
http_requests:rate5m
~~~

**Answer:**

~~~text
L1/R1 = 2/40 = 0.05
L2/R2 = 3/60 = 0.05
L3/R3 = 1/20 = 0.05
L4/R4 = 4/80 = 0.05
L5/R5 = 1/10 = 0.10
R6 has no LHS: no ratio emitted
~~~

**ignoring(status)** drops `status` from the key while still matching on service/instance/environment/method.

### 14.4. Exercise 3 — Fix with on

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

**Answer:** the same five pairs and five ratios as Exercise 2. **on** states the key contract explicitly. If identically named services/instances from two clusters appear later, expand the key with **cluster** per semantics to avoid mis-matching.

### 14.5. Exercise 4 — Error When Using on(service)

~~~promql
http_errors:rate5m
/
on(service)
http_requests:rate5m
~~~

**Answer:** service `checkout` has multiple LHS and RHS series under the same key; one-to-one arithmetic cannot find unique partners and throws a matching error. Prometheus does not pair the first series with the first series.

**Fix:** use a sufficiently granular key as in Exercise 3, or aggregate both sides by service if only the service-wide error ratio is needed.

### 14.6. Exercise 5 — Compute Total Error Ratio per Service

~~~promql
sum by (service, environment) (http_errors:rate5m)
/
on(service, environment)
sum by (service, environment) (http_requests:rate5m)
~~~

**Answer:**

| service/environment | Errors/s | Requests/s | Ratio |
|---|---:|---:|---:|
| checkout / production | 2+3+1 = **6** | 40+60+20+30 = **150** | **4%** |
| payments / production | **4** | **80** | **5%** |
| checkout / staging | **1** | **10** | **10%** |

R6 checkout-b POST has no errors in LHS, yet **R6's 30 requests/s are still included in the per-service total denominator**, provided the numerator metric validly records actual errors and all necessary data is present.

### 14.7. Exercise 6 — Does bool Return 0 for R6?

~~~promql
http_errors:rate5m
> bool on(service, instance, environment, method)
(http_requests:rate5m * 0.05)
~~~

**Answer:** No. `bool` returns 0 for L1–L4 (condition not exceeded) and 1 for L5 (1 > 0.5), but **R6 lacks LHS so it has no sample**. Missing-match differs from false.

### 14.8. Exercise 7 — group_left or Pre-Aggregate?

~~~text
requests_rate{service="checkout",instance="a",method="GET"}  12
requests_rate{service="checkout",instance="a",method="POST"}  6
instance_limit{service="checkout",instance="a"} 30
~~~

**Question A:** compute the ratio **per method** against the instance limit.

~~~promql
requests_rate / on(service, instance) group_left instance_limit
~~~

**Answer:** GET=12/30=**0.4**, POST=6/30=**0.2**.

**Question B:** compute the ratio of **all methods combined** against the limit.

~~~promql
sum by (service, instance) (requests_rate)
/
on(service, instance)
instance_limit
~~~

**Answer:** (12+6)/30=**0.6**. After aggregation, both sides have one sample per key, so `group_left` is unnecessary.

### 14.9. Exercise 8 — Carrying Over the team Label

~~~text
service_rate{service="checkout",environment="production"} 60
service_info{service="checkout",environment="production",team="web"} 1
~~~

~~~promql
service_rate
*
on(service, environment)
group_left(team)
service_info
~~~

**Answer:** output has value **60**, including `team="web"` and appropriate LHS labels. If RHS has two `service_info` series with different teams under the same service/environment key, the join cannot pick one team; fix the metadata source or key.

### 14.10. Exercise 9 — Does and Check RHS=0?

~~~text
requests_rate{service="checkout",instance="a"} 12
service_ready{service="checkout",instance="a"} 0
~~~

~~~promql
requests_rate and on(service, instance) service_ready
~~~

**Answer:** Still keeps `requests_rate=12` because RHS **exists**, even though its value is 0.

To keep only when ready=1:

~~~promql
requests_rate
and on(service, instance)
(service_ready == 1)
~~~

When ready=0, RHS is filtered out by the comparison first, so `and` finds no match.

### 14.11. Exercise 10 — Fixing Duplicate Keys

~~~text
errors_rate{service="checkout",instance="a",status="500"} 2
errors_rate{service="checkout",instance="a",status="503"} 3
requests_rate{service="checkout",instance="a"} 100
~~~

Running:

~~~promql
count by (service, instance) (errors_rate)
~~~

returns **2** for the same key. For the **combined error** ratio:

~~~promql
sum by (service, instance) (errors_rate)
/
on(service, instance)
requests_rate
~~~

**Answer:** (2+3)/100=**0.05**. If you want per-status ratios separately, use **ignoring(status) group_left** when RHS is unique on the key.

### 14.12. Exercise 11 — Bug When cluster Label Is Absent

If two clusters share service/instance names, yet one side lacks the `cluster` label, then:

~~~promql
errors_rate / on(service, instance) requests_rate
~~~

can mis-match or cause duplicate matching. **on** does not fill in missing `cluster` labels.

**Fix:** standardize the data pipeline so both sides carry accurate `cluster` labels, then match:

~~~promql
errors_rate / on(cluster, service, instance) requests_rate
~~~

While one side still lacks `cluster`, the mismatch is a signal to fix the source, not a reason to drop `cluster` from the key.

### 14.13. Practice Steps on a Real Prometheus

In an authorized environment:

1. Pick two metrics representing the same entity with a few differing auxiliary labels.
2. Run LHS/RHS separately; record label sets and timestamps of a few samples.
3. Predict default matching, execute the division/comparison, and compare outputs.
4. Add **ignoring(status)** if `status` is the appropriate difference.
5. Use **on(...)** with the business key list and inspect output labels.
6. Use **count by(key)** on each side to detect duplicate series.
7. If you need a per-service ratio, **sum by(service,environment)** on each side before dividing.
8. Compare **>** and **> bool** results; observe unmatched pairs stay absent.
9. Test **and on(...)** with readiness=0 to distinguish presence from value=1.
10. Cross-check output labels in the Prometheus UI and HTTP API.
11. Test recording/alerting rules in lab or canary.
12. Restore test configurations without disrupting production.

~~~bash
curl -G \
  --data-urlencode 'query=http_errors:rate5m / on(service,instance,environment,method) http_requests:rate5m' \
  http://localhost:9090/api/v1/query
~~~

If your real Prometheus lacks the exact metrics/labels from the exercises, substitute equivalent sources; **never assume all systems instrument the same schema**.

### 14.14. Practice Completion Criteria

Learners can accurately predict pairs L1/R1 through L5/R5, explain why R6 produces no output, write equivalent `on`/`ignoring` syntax for the sample dataset, distinguish duplicate from missing matches, and know when to pre-aggregate instead of using `group_left`. Learners also verify cluster/environment isolation and sample output semantics before alerting.

## 15. Checklist, Summary, and References

### 15.1. Checklist Before Deploying Vector Joins to Production Grafana/Alerts

- [ ] Are both sides **instant vectors**? If RHS is scalar, vector matching is not needed.
- [ ] Ran **LHS and RHS separately** and inspected actual labels and sample values?
- [ ] Identified the **shared entity** of both vectors: service, instance, pod, container, method, or probe URL?
- [ ] Does the matching key retain **cluster, tenant, environment, namespace** when needed to separate sources?
- [ ] Using **on(...)** to list the exact key, or **ignoring(...)** to exclude specific auxiliary labels intentionally?
- [ ] Are there identical label names with different meanings on LHS/RHS?
- [ ] Checked **count by(key)** on each side to know multiplicity (one-to-one, many-to-one, one-to-many, many-to-many)?
- [ ] If a service-wide total is desired, should you **sum by(...) before joining** instead of `group_left`?
- [ ] If using `group_left/right`, is the **one** side genuinely unique per key?
- [ ] Understood that **ignoring does not sum values** and **on does not synthesize missing labels**?
- [ ] Checked which series are dropped by **no match**?
- [ ] For **bool** comparisons, distinguished **false=0** from **no sample**?
- [ ] For **and/or/unless**, remembered they operate on presence, not multiplying/dividing values?
- [ ] Verified **output metric name and labels** so Grafana/Alertmanager routing remains intact?
- [ ] Do both metrics share compatible units and observation windows?
- [ ] For Counters, applied **rate before aggregation** to handle per-series resets?
- [ ] Checked whether the denominator can be **0**, **NaN**, **Inf**, or missing?
- [ ] Does backend/HA perform dedup at the proper layer instead of misusing `ignoring(replica)`?
- [ ] Tested on canary, checked query warnings/errors and cardinality, and prepared a rollback plan?

### 15.2. Core Takeaways

| Keyword / Mechanism | Meaning |
|---|---|
| **Default matching** | Compares all normal labels (does not require identical metric names) |
| **on(a,b)** | Uses only labels a and b as the matching key |
| **ignoring(c)** | Excludes label c from the key; all other labels still participate |
| **group_left** | Allows multiple LHS series to match one unique RHS per key |
| **group_right** | Allows one unique LHS to match multiple RHS series per key |
| **sum by(...)** | Aggregates a single vector into new values and keys; distinct from matching |
| **bool** | Returns 0/1 for **matched** comparisons; does not create series for absent keys |
| **and/or/unless** | Presence-based set operators; do not use `group_left/right` |
| **No match** | Default produces no result element for unmatched pairs |
| **Duplicate/many-to-many** | Prometheus will not pick a partner arbitrarily; fix the key or data model |

**Most important practical rule:** write down **the label set used as the matching key** and count samples per key **before trying `group_left` or dropping labels**. A division that throws no error can still mix environments or drop alertable series if the label contract is unverified.

### 15.3. Official Documentation

1. [Prometheus — Querying operators: Vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): `on`, `ignoring`, one-to-one, many-to-one, and group modifiers.
2. [Prometheus — Querying operators: Arithmetic](https://prometheus.io/docs/prometheus/latest/querying/operators/#arithmetic-binary-operators): vector-vector arithmetic, no-match, and metric names.
3. [Prometheus — Querying operators: Comparison](https://prometheus.io/docs/prometheus/latest/querying/operators/#comparison-binary-operators): `bool`, filtering elements, and absent pair behavior.
4. [Prometheus — Querying operators: Logical/set](https://prometheus.io/docs/prometheus/latest/querying/operators/#logical-set-binary-operators): `and`, `or`, `unless`, and series presence.
5. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant vectors, label sets, and staleness.
6. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, histogram functions, and `absent`.
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): creating precomputed metrics with explicit labels.
8. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, labels, annotations, and alert routing.
9. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity and label names.
10. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance`, and scrape status.
11. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): inspecting query results, labels, errors, and warnings.
12. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): choosing labels, cardinality, and consistency.
13. [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): aggregating numerators/denominators and designing recording rules.

**Lesson scope:** the core focus is **on and ignoring to specify labels participating in vector matching**. Scenarios involving group modifiers, aggregation, alerting, HA, and performance serve to support applying `on`/`ignoring` accurately; they do not replace dedicated deep dives into all PromQL operators or long-term storage architectures.
