# group_left and group_right for Many-to-One or One-to-Many Relationships in PromQL

## 1. The Problem: One Service Has Many Detailed Series and One Summary Series

In Prometheus operations, data is split into **time series by label set**. For example, an HTTP service has a counter per `method` and `status`, whereas a capacity limit metric or aggregated recording rule has only **one series per service**. When dividing error requests by total requests, or multiplying per-instance throughput by a shared service factor, PromQL needs to know **which series matches which series**.

An illustrative case:

| Metric | Labels | Value |
| --- | --- | ---: |
| `demo_http_rps` | `service="checkout", instance="a", code="200"` | 80 |
| `demo_http_rps` | `service="checkout", instance="a", code="500"` | 20 |
| `demo_instance_capacity_rps` | `service="checkout", instance="a", tier="gold"` | 100 |

If you want to compute each status's share of instance `a`'s capacity:

- 80/100 = 0.80 for code 200.
- 20/100 = 0.20 for code 500.

The issue: **two series on the left** both match **one series on the right** when considering only `service` and `instance`. This is a **many-to-one** relationship, requiring `group_left` with an appropriate binary operator.

This lesson belongs to the **Vector Matching** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. We move from PromQL label-matching rules to production examples, duplicate errors, labs, and impacts on recording/alerting rules, Grafana, and cardinality.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish default one-to-one vector matching from many-to-one and one-to-many relationships.
2. Use `on()`, `ignoring()`, `group_left`, and `group_right` accurately.
3. Identify which side is “many” and which side must be unique per matching key.
4. Understand that parentheses in `group_left(label)`/`group_right(label)` **bring labels from the one side into the result**, not define the matching key.
5. Write PromQL to compute per-status request ratios or enrich metrics with metadata.
6. Diagnose `many-to-many matching not allowed`, `multiple matches for labels`, and empty-query cases.
7. Distinguish vector matching from `sum by` aggregations and the set operators `and`, `or`, `unless`.
8. Avoid cardinality blowups, cross-cluster mixing, and missing metrics on dashboards/alerts.

## 2. Foundations: What Is an Element of an Instant Vector?

PromQL has multiple data types. In an **instant vector**, at a single evaluation timestamp, each element consists of:

- A label set identifying the series.
- The sample value at the chosen timestamp (float, or native histogram where supported).
- The sample timestamp per Prometheus mechanics.

Example:

```text
http_requests_total{job="api",instance="a",method="GET",status="200"}  1200
http_requests_total{job="api",instance="a",method="GET",status="500"}    40
http_requests_total{job="api",instance="b",method="GET",status="200"}   850
```

The three lines above are **three series** because their label sets differ. PromQL does not match series by line position or exporter output order.

When performing an operation between **two instant vectors**, PromQL pairs elements using a **matching key** built from labels before computing operations on values.

An expression:

```promql
left_vector / right_vector
```

is not equivalent to dividing line 1 on the left by line 1 on the right. Without matching series pairs, the default result **contains no corresponding element**.

### 2.1. Metric Names and Labels Do Not Automatically Guarantee a Valid Join

Two differently named metrics are commonly joined:

```text
demo_http_rps{service="checkout",instance="a",code="200"} 80
demo_instance_capacity_rps{service="checkout",instance="a",tier="gold"} 100
```

To match on `service` and `instance`, declare it explicitly in PromQL because the two sides have differing labels (`code` vs. `tier`).

Binary arithmetic operators such as `+`, `-`, `*`, `/` strip the **metric name** from the output under current PromQL semantics. Do not rely on output metric names to distinguish series that have identical result label sets.

## 3. Default Matching, on(), and ignoring()

### 3.1. Default: One-to-One by Labels

Example:

```text
LHS:
demo_errors_rps{service="checkout",instance="a"} 5

RHS:
demo_requests_rps{service="checkout",instance="a"} 100
```

When both sides share the same label set used for matching, the division:

```promql
demo_errors_rps / demo_requests_rps
```

produces one element with value `0.05`. This is **one-to-one**: one element on the left matches one element on the right.

In the multi-status and `tier`-labeled capacity example above, default matching is insufficient because the label sets differ.

### 3.2. on(): Use Only the Listed Labels to Find Pairs

```promql
demo_http_rps
  / on(service, instance)
demo_instance_capacity_rps
```

`on(service, instance)` tells Prometheus to **consider only `service` and `instance`** when matching. It does not specify which side may have multiple series per key.

In the `demo_http_rps` example, the left side has two series for key `checkout/a` while RHS has one. Without a group modifier, the query errors on matching cardinality instead of dividing both lines automatically.

### 3.3. ignoring(): Exclude the Listed Labels When Finding Pairs

Suppose two vectors differ only on `status`:

```text
LHS: {service="checkout",instance="a",status="500"} 5
RHS: {service="checkout",instance="a"} 100
```

You can write:

```promql
errors_by_status
  / ignoring(status)
total_requests
```

but if LHS has **multiple statuses per key**, a group modifier is still required.

**Caution:** `ignoring(status)` does not mean “match only on service and instance.” If RHS also has `tier`, `namespace`, or `cluster` absent on LHS, those labels still affect matching. When an exact key is needed, `on(service,instance)` is usually easier to control.

### 3.4. on/ignoring Do Not Aggregate

`on()` and `ignoring()` only choose labels participating in **matching**; they do not invoke `sum()` or reduce series count. If you need a single series per service, aggregate with `sum by(service)` or eliminate duplicates at the source rather than hoping `on(service)` merges data.

## 4. Matching Key Cardinality: One-to-One, Many-to-One, One-to-Many

Define a **match group** as the set of series sharing the same values for all labels in `on(...)`, or equivalently after excluding labels in `ignoring(...)`.

| Relationship within each group | Left side | Right side | What is needed? |
| --- | ---: | ---: | --- |
| One-to-one | 1 | 1 | Standard vector matching |
| Many-to-one | 2 or more | **1** | `group_left` |
| One-to-many | **1** | 2 or more | `group_right` |
| Many-to-many with arithmetic operators | 2 or more | 2 or more | **Invalid**; fix/aggregate data |
| No matching partner | 1 or more | 0 | Unmatched elements dropped from default result |

This relationship is **per matching key**, not a comparison of total vector lengths.

For example, the left vector may have 10,000 series and the right vector 100 series; that **does not automatically make `group_left` valid**. For a specific key, if RHS has 2 series, the “one” side is no longer unique and the expression will fail.

### 4.1. Quick Mnemonic Rules

- `group_left`: **left is the many side**. Right is the **one** side.
- `group_right`: **right is the many side**. Left is the **one** side.
- Only one side may have multiple series for the same matching key when using group modifiers.
- Output series must remain distinguishable by a **unique output label set**.

```text
group_left:

LHS:  a/code=200  ─┐
                    ├──> RHS: a/capacity=100
LHS:  a/code=500  ─┘

group_right:

LHS:  service=checkout/scale=2
                      ├──> RHS: checkout/instance=a
                      └──> RHS: checkout/instance=b
```

## 5. Exact Syntax of group_left and group_right

Common PromQL forms:

```promql
<left_expr> <operator> on(label_a, label_b) group_left <right_expr>

<left_expr> <operator> on(label_a, label_b) group_left(extra_label)
  <right_expr>

<left_expr> <operator> on(label_a, label_b) group_right <right_expr>

<left_expr> <operator> ignoring(label_c) group_right(extra_label)
  <right_expr>
```

Placeholders like `<left_expr>` above are syntax placeholders, not runnable metric names.

| Part | Role |
| --- | --- |
| `<left_expr>` / `<right_expr>` | Two instant-vector expressions |
| `+`, `-`, `*`, `/`, comparison operators | Operation between matched samples |
| `on(service,instance)` | **Matching key** includes only `service`, `instance` |
| `ignoring(code)` | Excludes `code` from matching key; other labels still checked |
| `group_left` | Allows multiple LHS series to match one RHS series |
| `group_right` | Allows one LHS series to match multiple RHS series |
| `group_left(tier)` | Copies `tier` from the **RHS one side** into the output |
| `group_right(owner)` | Copies `owner` from the **LHS one side** into the output |

**Do not confuse the two label lists:**

- Labels inside `on(...)` or `ignoring(...)` determine **who matches whom**.
- Labels inside `group_left(...)` or `group_right(...)` determine **which extra metadata is pulled from the one side**.

With `on(...)`, a label must not appear simultaneously in the `on` list and the group modifier's label list. For example, `on(instance) group_left(instance)` is an invalid overlapping label list.

### 5.1. Omitting Labels in the Group Modifier Is Allowed

```promql
demo_http_rps
  / on(service, instance) group_left
demo_instance_capacity_rps
```

This allows each detailed series on the left to use the shared capacity on the right. There is no requirement to write `group_left()` or `group_left(tier)` if no extra labels need to be copied from the “one” side.

### 5.2. Operator Scope

Under PromQL semantics, group modifiers apply to **binary arithmetic, comparison, and supported trigonometric binary operators**. Do not combine `group_left`/`group_right` with `and`, `or`, `unless`; set operators have their own existence-based matching semantics.

Group modifiers also **do not apply** to vector-scalar operations like `metric / 100`, since scalars have no series cardinality to resolve.

## 6. Complete group_left Example: Two Statuses Sharing One Capacity

Suppose at one point in time we have:

**Left vector — multiple series per instance:**

| service | instance | code | `demo_http_rps` |
| --- | --- | --- | ---: |
| checkout | a | 200 | 80 |
| checkout | a | 500 | 20 |
| checkout | b | 200 | 45 |
| checkout | b | 500 | 5 |

**Right vector — one series per instance:**

| service | instance | tier | `demo_instance_capacity_rps` |
| --- | --- | --- | ---: |
| checkout | a | gold | 100 |
| checkout | b | silver | 50 |

### 6.1. Mistake: Using Only on()

```promql
demo_http_rps
  / on(service, instance)
demo_instance_capacity_rps
```

For key `checkout/a`, there are **two** left-hand series. Prometheus does not allow one RHS to match multiple LHS in arithmetic by default. Depending on query and version, you may get an error like *many-to-one matching must be explicit*.

### 6.2. Correct: Add group_left

```promql
demo_http_rps
  / on(service, instance) group_left
demo_instance_capacity_rps
```

Result:

| service | instance | code | Value |
| --- | --- | --- | ---: |
| checkout | a | 200 | 0.80 |
| checkout | a | 500 | 0.20 |
| checkout | b | 200 | 0.90 |
| checkout | b | 500 | 0.10 |

Each status on the left is divided by the **exact matching instance's** capacity on the right. The `code` label keeps output series distinct.

### 6.3. Retaining the tier Label from the One Side

```promql
demo_http_rps
  / on(service, instance) group_left(tier)
demo_instance_capacity_rps
```

Result adds the `tier` label:

```text
{service="checkout",instance="a",code="200",tier="gold"}   0.8
{service="checkout",instance="a",code="500",tier="gold"}   0.2
{service="checkout",instance="b",code="200",tier="silver"} 0.9
{service="checkout",instance="b",code="500",tier="silver"} 0.1
```

**Why is `tier` allowed to be copied?** It lives on RHS, which is the **one side**. Prometheus does not let you use `group_left(...)` to copy labels arbitrarily from either side; extra labels in parentheses must belong to the “one” side of the match.

### 6.4. Division Does Not Validate Unit Semantics

The example divides “requests/s” by “capacity requests/s,” yielding a dimensionless ratio, which makes sense. If you divide bytes by requests or a cumulative counter by an instantaneous capacity gauge, the resulting number will not answer the operational question.

**Vector matching only resolves series identity; it does not fix mismatched units or metric calculations.**

## 7. group_left in Real Request-Rate Queries

Replace the synthetic gauges with an application request counter:

```text
http_requests_total{
  job="checkout-api",
  instance="api-1",
  method="GET",
  code="200"
}

http_requests_total{
  job="checkout-api",
  instance="api-1",
  method="GET",
  code="500"
}
```

Goal: compute the **share of requests by status out of total requests for the same job, instance, and method**.

### 7.1. Numerator: Rate by Status

```promql
sum by (job, instance, method, code) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

The result set can contain multiple `code` values for the same `job,instance,method`.

### 7.2. Denominator: Total Rate Without Splitting by Status

```promql
sum by (job, instance, method) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

After `sum by(...)`, RHS has **at most one series per `job,instance,method`** if the expression is valid.

### 7.3. Match on the Shared Key with group_left

```promql
sum by (job, instance, method, code) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
/
on(job, instance, method) group_left
sum by (job, instance, method) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Example values:

| method | code | Status RPS | Total method RPS | Ratio |
| --- | --- | ---: | ---: | ---: |
| GET | 200 | 90 | 100 | 0.90 |
| GET | 500 | 10 | 100 | 0.10 |
| POST | 200 | 18 | 20 | 0.90 |
| POST | 500 | 2 | 20 | 0.10 |

The result `0.10` means 10%, not 0.10%. In Grafana, select the percent unit on a 0–1 scale or multiply by 100 and use a 0–100 scale.

### 7.4. Why Must rate() Come Before sum()?

Counters reset when applications restart. PromQL `rate()` handles resets **per underlying series**. Only after that do you apply `sum by(...)`. Never sum counters across instances first and then take `rate`, because doing so obscures individual instance resets.

### 7.5. If You Only Need Overall 5xx Ratio per Method, group_left Is Unnecessary

```promql
sum by (job, instance, method) (
  rate(http_requests_total{
    job="checkout-api",
    code=~"5.."
  }[5m])
)
/
sum by (job, instance, method) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Both vectors have one series per `job,instance,method`, so **one-to-one is enough**. Use `group_left` only when you genuinely want to preserve finer-grained series (such as each `code`) on the many side.

**Principle:** if both sides can be aggregated to the same label set without losing the question being asked, a group modifier is usually unnecessary.

## 8. group_right Example: One Service Factor, Many Instances on the Right

Suppose we have:

**Left vector — one series per service:**

```text
demo_service_scale{service="checkout",owner="commerce"} 2
demo_service_scale{service="billing",owner="payments"} 3
```

**Right vector — multiple series per service:**

```text
demo_instance_rps{service="checkout",instance="a"} 10
demo_instance_rps{service="checkout",instance="b"} 20
demo_instance_rps{service="billing",instance="c"}  5
```

The goal is to **multiply** each instance's throughput by a predefined service scaling factor while adding the `owner` label to the result.

### 8.1. Correct: Many Is on RHS So Use group_right

```promql
demo_service_scale
  * on(service) group_right(owner)
demo_instance_rps
```

Result:

```text
{service="checkout",instance="a",owner="commerce"} 20
{service="checkout",instance="b",owner="commerce"} 40
{service="billing",instance="c",owner="payments"} 15
```

- `service` is the matching key.
- RHS has multiple instances per service.
- LHS has exactly one factor per service.
- `group_right` allows one LHS to match multiple RHS.
- `group_right(owner)` copies `owner` from the **LHS one side**.

### 8.2. Do Not Swap Operands Just to Switch Group Modifiers Under Division

`a * b` equals `b * a` for valid floats, whereas `a / b` does **not** equal `b / a`. If you swap sides of a division merely to write `group_right` instead of `group_left`, you will silently invert numerator and denominator.

For example:

```promql
demo_instance_rps
  / on(service) group_left(owner)
demo_service_scale
```

is throughput / scale. By contrast:

```promql
demo_service_scale
  / on(service) group_right(owner)
demo_instance_rps
```

is scale / throughput. The two results have completely different meanings. **Place LHS/RHS according to the mathematical operation first, then choose the group modifier matching the cardinality.**

## 9. Comparing group_left and group_right Side by Side

| Aspect | `group_left` | `group_right` |
| --- | --- | --- |
| Many side | **LHS** | **RHS** |
| Unique side per matching key | RHS | LHS |
| Whose detailed labels are kept? | Usually left side | Usually right side |
| Where do extra labels in parentheses come from? | **RHS** | **LHS** |
| Example | Status breakdown / instance total | Service metadata × instance values |
| Mnemonic | `many_L * on(key) group_left one_R` | `one_L * on(key) group_right many_R` |
| When one-side has duplicates on key | Error | Error |

### 9.1. Group Modifiers Are Not a General SQL JOIN

There is no concept of “cross-joining every row sharing a service” with `group_left`. PromQL requires the **one side to be genuinely unique** and output label sets to distinguish every series.

For example:

```text
LHS:  {service="checkout",code="200"} 80
      {service="checkout",code="500"} 20

RHS:  {service="checkout",tier="gold"} 100
      {service="checkout",tier="silver"} 200
```

Both sides have **2 series for service checkout**. In an arithmetic operation with `on(service)`, neither `group_left` nor `group_right` can produce all 4 combinations. First answer: *which tier should each status match?* Then fix labels/sources or aggregate so one side is unique.

## 10. Enriching Metrics with Info Metrics

A familiar use case: a performance metric has multiple series per machine, while an info metric has one series per machine carrying slow-changing metadata such as hostname.

Example:

```text
node_cpu_seconds_total{job="node",instance="node-a:9100",cpu="0",mode="user"} ...
node_cpu_seconds_total{job="node",instance="node-a:9100",cpu="1",mode="user"} ...

node_uname_info{
  job="node",
  instance="node-a:9100",
  nodename="payments-node-a",
  sysname="Linux"
} 1
```

We want to compute CPU usage per mode while preserving `nodename` for Grafana display.

### 10.1. Example Query with group_left(nodename)

```promql
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",
    mode!="idle"
  }[5m])
)
*
on(job, instance) group_left(nodename)
node_uname_info{job="node"}
```

Output may look like:

```text
{job="node",instance="node-a:9100",mode="user",nodename="payments-node-a"}   ...
{job="node",instance="node-a:9100",mode="system",nodename="payments-node-a"} ...
```

- Left side: multiple modes per `job,instance`.
- Right side: one `node_uname_info` per `job,instance`, assuming the exporter is not duplicated.
- `group_left(nodename)` attaches the label from the one side to left-hand series.
- The info metric's value here is `1`, so multiplication preserves the CPU rate magnitude.

**Important condition:** if the info metric is **not 1**, multiplication alters the metric values. Only use the “multiply by info metric” enrichment pattern when you know the info metric carries value 1 and unique identity. When duplicate info scrapes exist, normalize/deduplicate first.

### 10.2. Do Not Join Metadata Only on instance Across Multiple Clusters

In multi-cluster environments, the same `instance="10.0.0.7:9100"` can appear in two different clusters. A query:

```promql
... * on(instance) group_left(nodename) node_uname_info
```

risks mixing metadata or hitting duplicate errors if `instance` collides.

Use a sufficiently strong identity key, such as `on(cluster,job,instance)`, provided both sides consistently carry the `cluster` label. **Do not add `cluster` to the key if one side lacks that label**: the query will fail to match any series.

### 10.3. Kubernetes Metadata: Watch Real Labels

When using `kube_pod_info` or `kube_pod_labels`, depending on `kube-state-metrics`, identifying labels may include `cluster`, `namespace`, `pod`, `uid`, or additional labels.

Before writing:

```promql
pod_cpu_usage
  * on(namespace, pod) group_left(label_team)
kube_pod_labels
```

verify that:

1. Both metrics share the exact same `namespace`/`pod` semantics.
2. RHS has exactly **one series per namespace/pod** within the query scope.
3. The `label_team` label actually exists on RHS.
4. No duplicates exist from scraping two `kube-state-metrics` replicas with differing labels.
5. Pod names do not collide across clusters; include `cluster` in the key if needed.

This is an illustrative pattern, not a query guaranteed to run as-is on every Kubernetes setup.

## 11. Choosing the Right Matching Key: Neither Too Few Nor Too Many Labels

A matching key with **too few labels** can mix distinct entities. A matching key with **too many labels** can make the query return empty because both sides lack identical metadata.

### 11.1. Too Few: Only on(service)

Suppose:

```text
LHS: requests{cluster="east",service="checkout",instance="a",code="500"}
RHS: capacity{cluster="east",service="checkout"} 100
     capacity{cluster="west",service="checkout"} 200
```

Using `on(service) group_left`, RHS has 2 series for key `service="checkout"`; Prometheus reports a duplicate on the one side. Arbitrarily dropping one cluster to silence it also risks matching across regions.

Instead consider:

```promql
requests
  / on(cluster, service) group_left
capacity
```

Provided RHS is unique per `cluster,service`.

### 11.2. Too Many: Matching on a Label Present on Only One Side

```text
LHS: {service="checkout",instance="a",code="500"}
RHS: {service="checkout",instance="a",tier="gold"}
```

If you specify `on(service,instance,code)`, RHS lacks `code` and **fails to match**. Fix it to `on(service,instance)`; `code` is preserved as a detail label on the many side.

### 11.3. Both Options: on vs. ignoring

Given LHS labels `{service,instance,code}` and RHS labels `{service,instance,tier}`:

- `on(service,instance)`: exact key.
- `ignoring(code)`: **insufficient** because RHS still has `tier`.
- `ignoring(code,tier)`: can match by `service/instance` when labels are purely descriptive as shown.
- `on(service,instance)` is usually safer if one side later gains another metadata label outside the matching key.

However, `on(...)` also carries the risk of omitting an important label like `cluster`; confirm true entity identity before locking the key.

## 12. Diagnosing Duplicate Errors on the One Side

A common error looks like:

```text
found duplicate series for the match group {service="checkout"}
on the right hand-side of the operation:
many-to-many matching not allowed:
matching labels must be unique on one side
```

Exact wording depends on version and error type. **Common thread**: for the chosen matching labels, the side expected to be “one” actually has **multiple series**.

Example:

```text
demo_instance_capacity_rps{service="checkout",instance="a",tier="gold"}   100
demo_instance_capacity_rps{service="checkout",instance="a",tier="silver"} 120
```

With:

```promql
demo_http_rps
  / on(service, instance) group_left(tier)
demo_instance_capacity_rps
```

RHS contains two series for key `checkout/a`, so `group_left` is **invalid**, even though the two series differ by `tier`.

### 12.1. Using count by() to Spot Duplicate Keys

```promql
count by (service, instance) (
  demo_instance_capacity_rps
) > 1
```

If any series returns with a value greater than 1, the one side is not unique by that key.

When preserving `cluster` and `service`:

```promql
count by (cluster, service) (
  demo_service_scale
) > 1
```

**Note:** diagnostic queries must use the same selector scope as the RHS of the original join. If the original query filtered `job="kube-state-metrics"`, the `count` query must apply the exact same filter.

### 12.2. Fixing Duplicates According to Data Semantics

Valid fixes depending on the situation:

1. **Fix duplicate scrapes/discovery**: avoid multiple targets emitting a single-entity info metric.
2. **Add a distinguishing key**: e.g., `cluster` or `namespace`, if they truly represent separate objects and both sides carry that label.
3. **Select an authoritative source**: filter metadata by job/instance/replica with clear criteria.
4. **Aggregate RHS** using `max by(...)`, `sum by(...)`, or an appropriate operator **only when aggregation makes semantic sense**. For example, total capacity may warrant summing; for metadata like `owner`, summing two info series turns value 1 into 2 and breaks multiplication.
5. **Design a recording rule** to expose one unique series per matching key if the business requires it.

**Do not use `topk(1, ...)` or `max by(...)` as a trick to suppress errors** before understanding what the duplicate represents. It can hide dual-cluster monitoring bugs or conflicting metadata.

## 13. Errors When Results Lose Uniqueness After Matching

Even when the one side is unique, Prometheus still requires **each output series to be uniquely identifiable by its labels**. If post-arithmetic series collapse onto identical output label sets, the query is rejected with a message like:

```text
multiple matches for labels:
grouping labels must ensure unique matches
```

Cases to watch for:

- LHS has multiple series differing only by **metric name**, while arithmetic drops the metric name.
- An `on()`/`ignoring()` rule matches distinct series whose output labels are no longer distinct.
- Copying a label from the one side collides with an identically named label on the many side or muddles identity.

**Safety rule:** before executing a join, write down the expected output label sets and confirm distinct rows remain differentiated by at least one valid label.

### 13.1. Never Fix This with Dynamic Labels

If hitting duplicate outputs, adding `request_id` or a timestamp to “make them distinct” is dangerous: cardinality explodes, metric semantics break, and pressure shifts onto exporters/TSDB.

Fix the **matching key**, **data scope**, or **aggregation**; never invent unbounded labels.

## 14. When No RHS Match Exists: Output Is Dropped, Not Turned into 0

Suppose:

```text
LHS: demo_http_rps{service="checkout",instance="c",code="200"} 30
RHS: no demo_instance_capacity_rps{service="checkout",instance="c"}
```

The query:

```promql
demo_http_rps
  / on(service,instance) group_left
demo_instance_capacity_rps
```

**returns no series for instance c** under default matching. Do not interpret an empty vector as “capacity is 0” or “RPS is 0.” **No match is a missing-data condition.**

Recent Prometheus versions may offer experimental modifiers to fill missing values, but do not assume that feature is enabled or fill 0 for capacity in a division: dividing by 0 destroys ratio meaning.

### 14.1. Finding Many-Side Series Without a Partner

Use a set operator to find LHS series lacking a matching key on RHS:

```promql
demo_http_rps
unless on(service, instance)
demo_instance_capacity_rps
```

This is a data-quality check: it returns HTTP RPS series whose `service,instance` lack a corresponding capacity metric.

### 14.2. Detecting Missing Data for an Expected Key

```promql
absent(
  demo_instance_capacity_rps{
    service="checkout",
    instance="c"
  }
)
```

`absent` is useful for fixed targets, but cannot detect one missing replica in a dynamic list without an expected inventory source. With dynamic discovery, use an independent inventory list or metric of expected entities.

### 14.3. Do Not Confuse Missing Data with Division by 0

If RHS exists with value `0`, that is a **mathematical/data-meaning** issue, distinct from an absent RHS. The query can yield `+Inf` or `NaN` for floats, causing unexpected panel or alert behavior. Define a policy for invalid denominators rather than inferring from unmatched gaps.

## 15. group_left/group_right with Comparison Operators

Group modifiers also work with **vector-vector comparisons**, e.g., when a metric has multiple routes while one threshold is configured per instance.

Data:

```text
http_active_requests{service="checkout",instance="a",route="/pay"}  25
http_active_requests{service="checkout",instance="a",route="/cart"}  8

http_active_requests_limit{service="checkout",instance="a"} 20
```

Filter routes exceeding the threshold:

```promql
http_active_requests
  > on(service, instance) group_left
http_active_requests_limit
```

Only `route="/pay"` is kept because 25 > 20; the preserved value under default filtering comparison is the LHS value (25), not 1.

### 15.1. What Does bool Do?

```promql
http_active_requests
  > bool on(service, instance) group_left
http_active_requests_limit
```

For elements **with a valid match**, the result becomes 1 if true and 0 if false.

However, `bool` **does not add missing-match series**. If a route has no RHS limit, that route **does not appear**, rather than becoming 0.

In vector-vector comparisons, the output metric name depends on `on`, `group_right`, and `bool`. When persisting as a recording rule or using in dashboards, rely on the output label set and operator semantics rather than assuming the metric name stays intact.

### 15.2. Alerting When a Threshold/Limit Disappears

An alert relying solely on comparison results can **go silent** if the RHS limit metadata disappears. Maintain a data-quality alert for missing RHS, such as `unless on(...)` above, when a service requires full coverage.

## 16. Group Modifiers Are Not Used with and, or, unless

The set operators:

- `and`: keeps LHS series when a matching RHS series exists.
- `or`: unions series based on labels.
- `unless`: keeps LHS series with no matching RHS series.

They **do not combine numeric values pairwise** like `+`, `*`, `/`. They already operate with many-to-many matching under **label existence semantics**, not Cartesian multiplication.

For example, keeping CPU rates of targets where `up=1`:

```promql
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{job="node"}[5m])
)
and on(job, instance)
(up{job="node"} == 1)
```

Here one target `up` series can match multiple `mode` series from LHS. `and on(job,instance)` performs **membership filtering** and retains left-hand values; it does not require `group_left`.

Invalid syntax/concept:

```promql
node_cpu_seconds_total
and on(job, instance) group_left
up
```

Set operators do not accept group modifiers. To combine numeric values or copy metadata, use an arithmetic operator with a group modifier; to filter solely by existence, use a set operator.

## 17. Group Matching with Histograms: Understand the Math First

A classic histogram such as `http_request_duration_seconds_bucket` creates multiple series along the `le` label. Suppose you want the **CDF at each bucket** (share of observations less than or equal to the bucket bound) per instance:

```promql
sum by (job, instance, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
/
on(job, instance) group_left
sum by (job, instance) (
  rate(http_request_duration_seconds_count[5m])
)
```

- LHS has multiple `le` buckets per `job,instance`.
- RHS has exactly one total count rate per `job,instance`.
- `group_left` preserves individual buckets while dividing by the shared denominator.
- The output is the cumulative fraction per bucket, not a computed percentile.

If you want overall p95:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This case **does not need `group_left`**: `histogram_quantile` consumes the aggregated bucket rates directly. When using native histograms, arithmetic operators on histogram samples have **specific restrictions** (not every multiplication/division is valid). The CDF example above applies to classic histograms with float samples.

### 17.1. Do Not Drop `le` and Expect to Recover It

With classic histograms, `le` distinguishes buckets. If you run `sum without(le)` before computing CDF or p95, you destroy the distribution information. Group modifiers cannot reconstruct buckets lost during aggregation.

## 18. Do Not “Bloat” Results and TSDB with Joins

A `group_left` does not multiply every LHS by every RHS: it requires **one RHS per key**. Therefore, in a valid join, output series count does not exceed the number of matched many-side series, absent other issues in the expression.

However, queries can become very expensive when:

- LHS has hundreds of thousands of series from `status`, `route`, `pod`, `container`, or dynamic labels.
- RHS is a duplicated, non-unique info metric causing failures.
- Label enrichment adds extra analytical dimensions and users persist detailed outputs into recording rules.
- Every dashboard refresh recomputes large `rate()`/`sum by(...)` expressions and complex joins.
- Unstable `owner`/`team` metadata changes output label sets over time, creating series churn.

**Vector matching does not fix high cardinality at the source.** If an exporter attaches `user_id` or `request_id` to every request, fix instrumentation. Never use joins to “rescue” metrics with unbounded labels.

### 18.1. Checking Series Counts Before and After

Before matching:

```promql
count(demo_http_rps)
```

```promql
count(demo_instance_capacity_rps)
```

Count output series:

```promql
count(
  demo_http_rps
    / on(service,instance) group_left
  demo_instance_capacity_rps
)
```

Measuring element counts reveals unexpected match losses. However, if the query **errors on duplicates**, `count()` cannot salvage the join; diagnose first with `count by(key)` on the one side.

### 18.2. When Are Recording Rules Helpful?

For expensive joins shared across many dashboards, a recording rule can precompute the output:

```yaml
groups:
  - name: checkout-vector-matching
    interval: 30s
    rules:
      - record: job_instance_method_code:http_requests:ratio5m
        expr: |
          sum by (job, instance, method, code) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
          /
          on(job, instance, method) group_left
          sum by (job, instance, method) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
```

This rule produces output series keyed by `job,instance,method,code`. Before operating it, verify non-zero denominators, label semantics, and new series count, as recording rules consume additional CPU, memory, and TSDB storage. Rules only evaluate per `evaluation_interval`/group interval and **do not perform extra scrapes against exporters**.

## 19. Lab: Simulated Exporter with Many Side and Unique Side

To practice without needing a Kubernetes cluster or Java application, build a local metrics endpoint using the **Python standard library**. Workers do not execute this script inside the repository; the snippets below are for learners to run in an authorized lab environment.

### 19.1. Create a Static Metrics Endpoint

Save as `vector_matching_exporter.py` in your lab directory:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer

METRICS = """# HELP demo_http_rps Synthetic requests per second, for vector matching lab
# TYPE demo_http_rps gauge
demo_http_rps{service="checkout",instance="a",code="200"} 80
demo_http_rps{service="checkout",instance="a",code="500"} 20
demo_http_rps{service="checkout",instance="b",code="200"} 45
demo_http_rps{service="checkout",instance="b",code="500"} 5

# HELP demo_instance_capacity_rps Synthetic per-instance capacity
# TYPE demo_instance_capacity_rps gauge
demo_instance_capacity_rps{service="checkout",instance="a",tier="gold"} 100
demo_instance_capacity_rps{service="checkout",instance="b",tier="silver"} 50

# HELP demo_service_scale Synthetic scaling factor
# TYPE demo_service_scale gauge
demo_service_scale{service="checkout",owner="commerce"} 2
"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return

        body = METRICS.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

HTTPServer(("127.0.0.1", 9821), Handler).serve_forever()
```

Start it:

```bash
python3 vector_matching_exporter.py
```

Verify from another terminal:

```bash
curl -fsS http://127.0.0.1:9821/metrics
```

These gauges are **synthetic static** numbers, not live request counters. Therefore, run instant-vector arithmetic in the lab, not `rate(demo_http_rps[5m])`: static gauges are not counters. For production data, use counters and `rate()` as in Section 7.

### 19.2. Scrape Configuration

Add the job to your lab Prometheus configuration:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: vector-matching-lab
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:9821"]
```

Check syntax:

```bash
promtool check config ./prometheus.yml
```

Run/reload Prometheus in your lab environment. Confirm:

```promql
up{job="vector-matching-lab"}
```

Once `up=1`, run the queries below.

### 19.3. Lab A: group_left

```promql
demo_http_rps
/
on(service,instance) group_left(tier)
demo_instance_capacity_rps
```

Expect four result elements:

```text
a, code=200, tier=gold    0.80
a, code=500, tier=gold    0.20
b, code=200, tier=silver  0.90
b, code=500, tier=silver  0.10
```

If the query lacks `tier` while values are right, check whether you wrote `group_left(tier)`. If values are wrong, check label matching and exporter payload.

### 19.4. Lab B: group_right

```promql
demo_service_scale
*
on(service) group_right(owner)
demo_http_rps
```

Expected values:

```text
checkout/a/code=200, owner=commerce  160
checkout/a/code=500, owner=commerce   40
checkout/b/code=200, owner=commerce   90
checkout/b/code=500, owner=commerce   10
```

RHS has four checkout series; LHS has one checkout series. `group_right` keeps the detailed series on RHS and copies `owner` from LHS.

### 19.5. Lab C: Intentionally Omit the Group Modifier

Try:

```promql
demo_http_rps / on(service,instance) demo_instance_capacity_rps
```

Expect a many-to-one error because the left side has two `code` series on the same instance. Put `group_left` back to fix it.

### 19.6. Lab D: Intentionally Create a Duplicate on the One Side

In the lab exporter, if you add a line:

```text
demo_instance_capacity_rps{service="checkout",instance="a",tier="silver"} 120
```

Note this is a **distinct series** because `tier` differs. Yet under key `on(service,instance)`, RHS now has two series for `checkout/a`, making `group_left` invalid.

Diagnostic query:

```promql
count by(service,instance)(demo_instance_capacity_rps) > 1
```

The fix is not `group_right`: LHS also has multiple `code` values, so both sides are many under that key. Restore a single authoritative capacity or adjust the data model/matching key properly.

After fixing the exporter, wait for Prometheus to scrape again before rechecking. Removed series may take a scrape/staleness interval before disappearing from instant queries.

### 19.7. Lab E: Missing RHS

Remove the capacity line for instance `b` in the exporter and wait for a scrape to reflect the change. The query:

```promql
demo_http_rps unless on(service,instance) demo_instance_capacity_rps
```

will then return the two `code` series for instance `b`, because they have no RHS partner. This is the missing-data signal that `group_left` alone does not surface.

### 19.8. Cleanup

Stop the lab HTTP server with Ctrl+C; restore your environment-managed `prometheus.yml`; run `promtool check config` and reload/restart per standard procedure. Do not leave lab jobs in production Prometheus or put synthetic metrics onto real dashboards.

## 20. Debugging Workflow for a Failing group_left/group_right Query

When a complex query errors, reduce it layer by layer.

### Step 1 — Inspect Each Side Independently

```promql
demo_http_rps
```

```promql
demo_instance_capacity_rps
```

Confirm:

- Both vectors have series at query time.
- `service` and `instance` labels share identical values and definitions.
- One-sided labels such as `code` and `tier` are understood.
- Samples are not stale/missing due to scraping or metric relabeling.

### Step 2 — State the Matching Key Explicitly

List the labels needed to **identify the exact same entity**. Do not pick just the minimal key that returns output. If `cluster`, `namespace`, or `tenant` matter, include them in the key and ensure both sides carry them.

### Step 3 — Check Uniqueness of the One Side

For `group_left`:

```promql
count by (service, instance) (demo_instance_capacity_rps) > 1
```

For `group_right`, run the equivalent check on **LHS** using the query's matching key:

```promql
count by (service) (demo_service_scale) > 1
```

### Step 4 — Test the Join Without Copying Labels

```promql
demo_http_rps
/
on(service,instance) group_left
demo_instance_capacity_rps
```

Once that works, add `group_left(tier)` and inspect output labels. Do not add multiple metadata labels at once before verifying their source and uniqueness.

### Step 5 — Find Unmatched Series

```promql
demo_http_rps unless on(service,instance) demo_instance_capacity_rps
```

If many series are unmatched, check for wrong matchers, missing RHS, differing instance naming, or stale scrape sources.

### Step 6 — Count Output Series and Check Units

Count output elements, compare against matched many-side series, and check values to confirm addition/multiplication/division makes sense.

### Step 7 — Move to Recording/Alerting Rules Last

Only after the query works properly in the Prometheus expression browser should you add it to recording/alerting rules and Grafana. Evaluate query latency, series cost, and behavior when RHS vanishes. A `for` clause will not recover an alert expression returning an empty vector due to a missing join.

## 21. Common Anti-Patterns

| Anti-pattern | Why it is wrong | Correct approach |
| --- | --- | --- |
| Using `group_left` on every division | Unnecessary if already one-to-one; can mask data misunderstandings | Check cardinality first |
| Omitting `group_left` when LHS has multiple statuses | Default one-to-one forbids one RHS matching multiple LHS | Add the proper modifier or aggregate |
| Choosing `group_right` just to keep the right metric | Depends on which side is many, not metric-name preference | Choose operands and cardinality properly |
| Using `on(service)` across multiple clusters | Mixes or duplicates cluster data | Include identifying labels like `cluster`/`namespace` |
| Using `ignoring(code)` while RHS has `tier` | `tier` still participates in matching | Use `on(service,instance)` or ignore all differing metadata |
| Putting `code` inside `group_left(code)` when `code` is on many side | Group modifier list copies labels from the one side | `code` is already kept from the many side; only copy `tier` from RHS |
| Adding `group_left` to fix duplicates on both sides | Many-to-many arithmetic is invalid | Fix sources, refine key, or aggregate meaningfully |
| Using `sum by(service)` on duplicated value=1 info metrics | Summing turns value into 2, breaking multiplication | Remove scrape duplicates at source or select authoritative source |
| Using `topk(1)` to hide duplicate metadata | Can pick the wrong owner/cluster | Diagnose root cause and design proper keys |
| Treating no-match as value 0 | Default vector matching drops unmatched elements | Track missing RHS via `unless`/`absent` |
| Swapping division operands to change `group_left` into `group_right` | Inverting numerator/denominator changes the quantity | Preserve math, choose matching modifier |
| Adding `group_left` to `and` | Set operators do not support group modifiers | Use `and on(key)` by itself |
| Using `request_id` as a join key | Extreme cardinality growth | Use stable service/instance/route template/metadata |
| Computing p95 via an arbitrary `_bucket` ratio | Bucket ratio is CDF, not p95 quantile | Use `histogram_quantile` or proper SLO bucket |
| Ignoring TSDB/scrape failures when RHS is empty | Target may be down or relabeling dropped metrics | Check `up`, Targets, and RHS query first |

## 22. Self-Assessment Questions

**Question 1.** LHS has 5 status series per `instance`, RHS has one total series per `instance`. Which modifier should you use?

*Answer:* `group_left`, because left is many and right is one; match using `on(instance)` or a fuller identity key if needed.

**Question 2.** Which side does `group_left(tier)` take the `tier` label from?

*Answer:* The one side, i.e., RHS. `on(...)` defines the matching key; `group_left(tier)` only requests copying metadata `tier` into the output.

**Question 3.** With `group_right(owner)`, which side may have multiple series and where does `owner` come from?

*Answer:* RHS may have multiple series sharing the matching key; `owner` must exist on the one side, i.e., LHS.

**Question 4.** Why does `A / on(service) group_left B` error when B has two series for the same service?

*Answer:* B is the one side of `group_left` yet is not unique on `service`. Fix the key, metadata source, or aggregate B semantically.

**Question 5.** Is `ignoring(code)` equivalent to `on(service,instance)` when RHS also has a `tier` label?

*Answer:* No. `ignoring(code)` still checks `tier` and all other labels; `on(service,instance)` checks only the two listed labels.

**Question 6.** If an instance lacks RHS capacity, is the ratio result 0?

*Answer:* No. By default, unmatched elements vanish from the result. Use `unless on(...)` to find unmatched series and build separate missing-data alerts.

**Question 7.** To keep node CPU metrics when `up=1`, is `group_left` required?

*Answer:* No. `and on(job,instance) (up==1)` is existence-based filtering, which works for many CPU series per target.

**Question 8.** Why does `service_scale / instance_rps` differ from `instance_rps / service_scale` even when modifiers are flipped properly?

*Answer:* Division is non-commutative. Modifiers only allow matching; they do not alter arithmetic meaning.

**Question 9.** Can you multiply a CPU vector by `node_uname_info` to fetch `nodename` if the info value is 1?

*Answer:* Yes, when there is one info series per key and label sets align. `* on(job,instance) group_left(nodename) node_uname_info` is a valid enrichment pattern.

**Question 10.** Why can a query still be expensive despite using `group_left`?

*Answer:* It does not reduce LHS cardinality, must scan many series, and may recompute large `rate()/sum()` expressions. Recording rules or instrumentation improvements may be needed depending on cost.

## 23. Key Points to Remember

- **`group_left` is many-left/one-right; `group_right` is one-left/many-right.**
- `on(...)` and `ignoring(...)` define the **matching key**. The `group_left(...)`/`group_right(...)` list specifies extra labels **copied from the one side**.
- **The one side must be unique per matching key.** If both sides are many, arithmetic and comparison operators do not allow arbitrary many-to-many joins.
- Do not equate `group_left` with `sum by`; one matches series, the other aggregates values.
- Choose operands according to mathematical semantics first, especially for `/` and `-`, then pick the group modifier matching cardinality.
- When no match exists, series do not default to 0. Use `unless on(...)` or inventory checks to detect missing metadata/metrics.
- `and`, `or`, `unless` do not take `group_left`/`group_right`; they have their own set semantics.
- Metadata enrichment via multiplication with an info metric is valid only when the info value and uniqueness are guaranteed.
- Use `count by(keys) > 1` to find one-side duplicates before writing complex joins.
- Keep strong identity keys such as `cluster`, `namespace`, `job`, `instance` when needed to avoid mixing distinct sources.
- For production, measure cardinality, query latency, missing-data behavior, and test recording/alerting rules before publishing to official dashboards.

### References

- [Prometheus — Operators: vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): `on`, `ignoring`, `group_left`, `group_right`.
- [Prometheus — Operators: many-to-one and one-to-many](https://prometheus.io/docs/prometheus/latest/querying/operators/#many-to-one-and-one-to-many-vector-matches): syntax and many-to-one examples.
- [Prometheus — Operators: logical/set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#logicalset-binary-operators): `and`, `or`, `unless`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, labels, and selectors.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): persisting PromQL results, rule group intervals.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric/labels forming time series identity.
