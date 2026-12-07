# Causes of many-to-many Errors and How to Inspect Label Sets Before Matching

## Lesson Objectives

In Prometheus, many queries do more than read a single metric and aggregate it. They also **match two instant vectors** to compute ratios, compare utilization against capacity, or attach metadata labels onto business series. For example: dividing a host's HTTP error rate by total HTTP rate on that same host; or attaching a `team` label from a `*_info` metric onto application metrics.

When evaluating an operation between two vectors, PromQL **does not pair elements by their position in results**, nor does it infer “these belong to the same Pod” just because names look similar. It builds a **matching key from labels**, pairs elements, and enforces **one-to-one** or **many-to-one** rules as declared. When both sides contain multiple series sharing the same matching key, learners commonly encounter:

```text
many-to-many matching not allowed:
matching labels must be unique on one side
```

This message **does not mean TSDB stores exact duplicate time series**. Two series may differ clearly on `method`, `status`, `team`, or `replica`, yet **collide on the matching key** after the query applies `on(job, instance)` or drops labels via `ignoring(...)`.

This lesson belongs to the **Vector Matching** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The material links scraping, service discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality optimization. The focus is on **determining the relationship between two label sets before matching**, finding the true source of duplication, and fixing it on solid grounds rather than masking errors with arbitrary aggregations.

After this lesson, you will be able to:

1. Explain the **match key** under default matching, `on(...)`, and `ignoring(...)`.
2. Distinguish **1:1**, **N:1**, **1:N**, and **N:M** cardinalities for a matching key.
3. Use `count by (...) (...) > 1` to prove which side is non-unique on the key.
4. Use `group_left` and `group_right` in the right direction and understand why they **do not allow N:M** for arithmetic operations.
5. Distinguish **multiple valid series in TSDB** from **duplicate series under matching labels**.
6. Fix errors by adjusting labels, filtering metadata sources, aggregating on the proper dimensions, or fixing data at the source.
7. Recognize errors caused by a missing `cluster` label, multiple scrape jobs, HA replicas, stale data, and changing membership during range queries.

## 1. TSDB Labels and Matching Keys Are Two Different Concepts

### 1.1. A Time Series Is Identified by Its Full Label Set

An HTTP metric can export multiple series:

```text
http_requests_total{cluster="prod-a",job="api",instance="api-1:8080",method="GET",status="200"} 840
http_requests_total{cluster="prod-a",job="api",instance="api-1:8080",method="POST",status="500"} 12
http_requests_total{cluster="prod-a",job="api",instance="api-2:8080",method="GET",status="200"} 710
http_requests_total{cluster="prod-b",job="api",instance="api-1:8080",method="GET",status="200"} 930
```

This is **illustrative** data, not a live environment. These lines are valid time series because their full label sets differ: distinct `method`, `status`, or `cluster`. In Prometheus, each metric name plus label combination is a distinct series.

If we care only about `(job,instance)` as the matching key:

| Series | Key `(job,instance)` |
|---|---|
| prod-a, api-1, GET/200 | `(api,api-1:8080)` |
| prod-a, api-1, POST/500 | `(api,api-1:8080)` |
| prod-a, api-2, GET/200 | `(api,api-2:8080)` |
| prod-b, api-1, GET/200 | `(api,api-1:8080)` |

Three distinct series now **share the same key** `(api,api-1:8080)`. Under `on(job,instance)`, they fall into **one match group** despite remaining distinct in TSDB.

### 1.2. The Matching Key Is Not the Metric Name

A match commonly takes the form:

```promql
<instant_vector_left>
  / on (job, instance)
<instant_vector_right>
```

Here, both sides match when **both `job` and `instance` are equal**. Differing metric names are normal, for example:

```promql
node_filesystem_avail_bytes
/
node_filesystem_size_bytes
```

Vector operations normally use **labels** for matching, without requiring identical metric names. For arithmetic operations, output has specific rules for metric names and labels; do not infer the output metric name solely from the left-hand name.

## 2. Default Matching, `on`, and `ignoring`

### 2.1. Default: All Normal Labels Must Match

```promql
node_filesystem_avail_bytes{job="node-exporter"}
/
node_filesystem_size_bytes{job="node-exporter"}
```

Without a matching modifier, Prometheus applies **one-to-one vector matching** across normal series labels (without using the metric name as a default key). Series with identical label sets pair up—e.g., matching `job`, `instance`, `device`, `mountpoint`, `fstype`.

If the left side has an extra `environment` label absent on the right, they **fail to match**, dropping some series from the output. When a series has no matching partner, arithmetic between vectors **does not auto-fill 0** by default.

### 2.2. `on(...)`: Use Only Specified Labels

```promql
left_metric
  * on (cluster, instance)
right_metric
```

Only `cluster` and `instance` form the match key. `job`, `method`, `status`, `team`, `source`, and any other labels **are excluded from the key** unless listed.

This is convenient when two exporters have differing label sets, yet it can also **collapse multiple series into one match group**.

### 2.3. `ignoring(...)`: Exclude Specified Labels

```promql
left_metric
  / ignoring (status)
right_metric
```

This builds the matching key from **each series's labels excluding the ignored labels and metric name**. Do not treat `ignoring(status)` as “automatically match only on the intersection of labels present on both sides”; if both sides still carry differing extra labels like `endpoint` or `service`, they still **fail to match**.

An important distinction:

- `on(job,instance)` explicitly states the **only two labels participating in the key**.
- `ignoring(status)` only excludes **status** and still requires all remaining labels to match.

When remaining labels are numerous or originate from disparate systems, `on(...)` is usually easier to audit, provided the key is specific enough to preserve proper cardinality.

### 2.4. Missing Labels During Matching

If a series lacks `cluster` while the query uses `on(cluster,instance)`, its key component for `cluster` is empty/absent. Other series also missing `cluster` can **collide** on that key.

For example, two environments both using `instance="api-1:8080"` without `cluster` become indistinguishable. Do not add `on(cluster)` by intuition if one or both sides **do not actually store `cluster`** in TSDB.

Check label presence via a selector:

```promql
some_metric{cluster=~".+"}
```

This selector requires `cluster` to have a **non-empty** value; use it to audit how extensively metrics are labeled, not to synthesize labels for series lacking them.

## 3. Four Cardinality Cases When Matching Two Vectors

For a matching key `K`, denote:

- `L(K)`: number of series on the **left** side with key `K`.
- `R(K)`: number of series on the **right** side with the same key `K`.

Imagine multiplication `L * on(cluster,instance) R`:

| L(K) | R(K) | Relationship | What to do? |
|---:|---:|---|---|
| 1 | 1 | **One-to-one (1:1)** | Default arithmetic can match if matching labels align. |
| 3 | 1 | **Many-to-one (N:1)** | Use `group_left` if keeping all three left series. |
| 1 | 3 | **One-to-many (1:N)** | Use `group_right` if keeping all three right series. |
| 3 | 2 | **Many-to-many (N:M)** | Forbidden in vector arithmetic; fix key/source/aggregation. |
| 3 | 0 | No partner on right | Left series do not contribute output at this key by default. |
| 0 | 2 | No partner on left | Right series do not contribute output by default. |

This is **per-key cardinality at an instant**, not total series count system-wide. A query can have 20,000 series per side and still be 1:1 if **all match keys are unique**.

### 3.1. One-to-One

```promql
http_requests_error_rate5m
/
on (cluster, instance)
http_requests_total_rate5m
```

If each side has **at most one series per `(cluster,instance)`**, the result is pairwise division. The metric names above are **illustrative recording rules** that must actually exist in your system.

### 3.2. Many-to-One and `group_left`

```promql
http_requests_by_status_rate5m
/
on (cluster, instance) group_left
http_requests_total_rate5m
```

Suppose the left side has multiple `status` series for one `(cluster,instance)`, while the right side has exactly one total request rate per instance. `group_left` lets **one right series** pair with **multiple left series**, preserving the many side's granularity.

**Mandatory condition:** the right side must be **unique** by `(cluster,instance)`. `group_left` is not a “allow arbitrary combinations” command.

### 3.3. One-to-Many and `group_right`

```promql
http_requests_total_rate5m
/
on (cluster, instance) group_right
http_requests_by_status_rate5m
```

Here the left side has one total rate per instance while the right has many statuses. `group_right` lets one left element match many right elements. However, division is **non-commutative**: `total/status` differs from `status/total`. This snippet illustrates matching direction only, not a recommended error-ratio formula.

### 3.4. Many-to-Many Has No “group_both”

If both sides have multiple series sharing `(cluster,instance)`, Prometheus **forbids** pairwise Cartesian matching in vector arithmetic or comparisons. Identify an additional proper join dimension or make one side **unique** per key.

There is no `group_both`/`group_many` modifier to allow arbitrary N:M. Allowing Cartesian products would trigger series explosions, ambiguous output labels, and unclear business semantics.

## 4. Real Error Example: Attaching Owner Labels from Metadata Metrics

Suppose a system has a request-rate metric:

```text
api_requests_per_second{cluster="prod-a",instance="api-1",route="/pay"} 80
api_requests_per_second{cluster="prod-a",instance="api-1",route="/refund"} 20
api_requests_per_second{cluster="prod-a",instance="api-2",route="/pay"} 50
```

This is an assumed **derived Gauge rate** to focus on vector matching. The left side has **two series sharing key `(prod-a,api-1)`** because `route` differs.

Another exporter emits owner metadata:

```text
service_owner_info{cluster="prod-a",instance="api-1",team="payments",source="primary"} 1
service_owner_info{cluster="prod-a",instance="api-1",team="platform",source="legacy"} 1
service_owner_info{cluster="prod-a",instance="api-2",team="payments",source="primary"} 1
```

The right side also has **two series for key `(prod-a,api-1)`** because both `primary` and `legacy` metadata sources emit data. A query author tries to keep each route and add `team`:

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info
```

**Result: many-to-many error.** `group_left(team)` allows **multiple routes on the left**, yet **requires exactly one owner info on the right** per `(cluster,instance)`. For `api-1`, both sides are many:

```text
K = (prod-a, api-1)
L(K) = 2: /pay and /refund
R(K) = 2: team=payments/source=primary and team=platform/source=legacy
```

Prometheus cannot decide which owner belongs to each route. Randomly picking `payments` or `platform` produces misleading dashboards. So the engine **rejects the match** instead of multiplying all combinations.

### 4.1. Other Valid Groups Do Not Hide a Failing Group

For `api-2`:

```text
K = (prod-a, api-2)
L(K) = 1
R(K) = 1
```

This group could match. However, just **one other group** violating uniqueness causes **the entire expression evaluation to fail**, rather than Prometheus returning partial results and silently skipping the bad group. That is why specific colliding keys must be diagnosed.

### 4.2. What Does the Error Message Usually Contain?

An illustrative message (not guaranteed identical across versions):

```text
found duplicate series for the match group
{cluster="prod-a",instance="api-1"}
on the right hand-side of the operation:
...
many-to-many matching not allowed:
matching labels must be unique on one side
```

Read three pieces:

1. **`match group`** reveals the **labels and values forming the colliding key**.
2. **`right hand-side`** (or `left hand-side`) identifies which side was expected to be unique yet actually had multiple series sharing that key.
3. The label sets printed in the diagnostic show **which labels differ**, such as `team`, `source`, `service`, `endpoint`, or `replica`.

Do not just copy the error and blindly re-apply `group_left`; the root cause is usually a **non-unique matching key** or inconsistent metadata.

## 5. Check Uniqueness with `count by` **Before Matching**

Using the exact intended key `on(cluster,instance)`, run **two independent queries** to count elements on each side:

```promql
# Count left-hand series per match key.
count by (cluster, instance) (
  api_requests_per_second
)

# Count right-hand series per match key.
count by (cluster, instance) (
  service_owner_info
)
```

On the sample data:

| Key `(cluster,instance)` | Left count | Right count |
|---|---:|---:|
| prod-a, api-1 | 2 | 2 |
| prod-a, api-2 | 1 | 1 |

To find **only colliding keys**:

```promql
# Left keys with more than one series.
count by (cluster, instance) (
  api_requests_per_second
) > 1

# Right keys with more than one series.
count by (cluster, instance) (
  service_owner_info
) > 1
```

The second query returns `{cluster="prod-a",instance="api-1"} 2`. This is direct proof that **the right side is not unique** for `group_left` on these labels.

### 5.1. Why Must You Count the **Exact Expression** Entering the Join?

Suppose the left side of the real query is:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
```

When diagnosing, count the **output of this expression**, not just raw `http_requests_total`:

```promql
count by (cluster, instance) (
  sum by (cluster, instance, status) (
    rate(http_requests_total{job="api",status=~"5.."}[5m])
  )
)
```

Because `rate()` may return no value for series lacking samples, `sum by(...)` collapses dimensions, and selectors filter series. **Cardinality must be measured on the instant vector at the point where the join actually runs.**

For example, on the right side:

```promql
count by (cluster, instance) (
  service_owner_info{source="primary"}
) > 1
```

This check is more accurate than `count by(...)(service_owner_info)` if the join query actually filters `source="primary"`.

### 5.2. Decision Table for Which Side to Check

| Intended join | Required unique | Primary check query |
|---|---|---|
| Standard `L * on(K) R` | **Both left and right** for matched keys | `count by(K)(L)>1` and `count by(K)(R)>1` |
| `L * on(K) group_left(...) R` | **Right** is the one side | `count by(K)(R)>1` |
| `L * on(K) group_right(...) R` | **Left** is the one side | `count by(K)(L)>1` |
| `L and on(K) R` | Does not require arithmetic “one” uniqueness | May count to understand cardinality, though this is **set filtering** |

Notation `K` stands for the **actual matching label list**, e.g. `(cluster,instance)`, not a label literally named “K.” When using `ignoring(...)`, identify the **remaining labels participating in matching** and count over that exact set.

### 5.3. Check for Missing Labels Before Counting

Suppose `cluster` might be missing on some series:

```promql
# Series with non-empty cluster.
service_owner_info{cluster=~".+"}

# Series with empty or missing cluster.
service_owner_info{cluster=""}
```

If both environments lack `cluster`, `api-1` series from both can group together under `(cluster="",instance="api-1")`. Never trust `on(cluster,instance)` to keep two clusters apart when `cluster` does not actually hold values.

### 5.4. Inspect Which Label Causes Duplication

Once key `(cluster="prod-a",instance="api-1")` is identified as colliding on the right, inspect details:

```promql
service_owner_info{
  cluster="prod-a",
  instance="api-1"
}
```

Then observe which labels **differ across series**: `team`, `source`, `endpoint`, `service`, `prometheus_replica`, or `uid`. These are merely **distinguishing dimensions** in TSDB, not necessarily dimensions suitable for the match key. Verify business semantics first.

A helpful helper query:

```promql
count by (cluster, instance, source) (
  service_owner_info
)
```

Shows which sources emit each instance, though it **does not replace** the initial uniqueness check `count by(cluster,instance) > 1`.

## 6. Fixing the Root Cause, Not Just Silencing the Error

### 6.1. Approach A — Filter to the Authoritative Metadata Source

In the `service_owner_info` example, `primary` and `legacy` report conflicting owners. If operational docs define `primary` as the **authoritative, single source of truth**, filter it:

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info{source="primary"}
```

Assuming each `(cluster,instance)` has exactly **one** `source="primary"` series, the result is:

```text
{cluster="prod-a",instance="api-1",route="/pay",team="payments"}    80
{cluster="prod-a",instance="api-1",route="/refund",team="payments"} 20
{cluster="prod-a",instance="api-2",route="/pay",team="payments"}    50
```

Multiplying by `1` from the info gauge **does not alter left-hand metric values**; it attaches the `team` metadata label from the right side via `group_left(team)`.

**Mandatory check:**

```promql
count by (cluster, instance) (
  service_owner_info{source="primary"}
) > 1
```

must return **no violating keys** across the matched set. Also confirm `primary` is **business-accurate**, not just coincidentally having cardinality 1.

If `primary` omits some instances, default numeric matching **drops unmatched left series**, hiding data. Monitor coverage using `unless`:

```promql
api_requests_per_second
  unless on (cluster, instance)
service_owner_info{source="primary"}
```

This lists active business series **lacking corresponding `primary` metadata**; it does not itself fix missing metadata.

### 6.2. Approach B — Expand the Match Key When Both Sides Have a Real Distinguishing Dimension

Suppose two clusters both have `instance="api-1"`:

```text
L:
  {cluster="prod-a",instance="api-1",route="/pay"} 80
  {cluster="prod-b",instance="api-1",route="/pay"} 40

R:
  {cluster="prod-a",instance="api-1",team="payments"} 1
  {cluster="prod-b",instance="api-1",team="billing"}  1
```

Joining with:

```promql
api_requests_per_second
  * on (instance) group_left(team)
service_owner_info
```

places both metadata series under `instance="api-1"` on the right: **duplicate right-hand side**.

When `cluster` **genuinely exists on both sides with the same meaning**, fix to:

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info
```

Now each cluster has one owner per `(cluster,instance)` key. This is a proper fix because **the new key matches entity relationships**, not because adding random labels silenced the error.

**Counterexample:** if the left side lacks `cluster`, or cluster values differ between sides, adding `on(cluster,instance)` causes **zero series to match**. Inspect actual labels and fix target relabeling or instrumentation to establish a reliable shared key.

### 6.3. Approach C — Aggregate When Series Represent Addable Parts

Suppose the goal is **total request rate per instance**, without needing `route`. Instead of expecting the join to collapse routes, aggregate:

```promql
sum by (cluster, instance) (
  api_requests_per_second
)
```

The result now has **one left element per `(cluster,instance)`**. If the right side is also unique, 1:1 matching works:

```promql
sum by (cluster, instance) (
  api_requests_per_second
)
  * on (cluster, instance)
max by (cluster, instance) (
  service_owner_info{source="primary"}
)
```

Here `max` on the info gauge of `1` grouped by key yields one value on the right; the result stays the summed rate on the left. **It does not attach `team`**, because `team` was dropped from the right side during aggregation by `(cluster,instance)`.

`sum` makes sense for **per-route rates** when groups are additive and not double-counted; never `sum` an info metric with conflicting owner sources and treat `2` as “twice the business metric.”

### 6.4. Approach D — Choose Existence Checks If Multiplication/Division Is Unneeded

When the question is merely:

> “Which request series belong to instances having at least one owner record?”

Without needing the owner label or numeric arithmetic, use a **set operator**:

```promql
api_requests_per_second
  and on (cluster, instance)
service_owner_info
```

`and` keeps **left-hand series** having at least one match on the right. Multiple series on both sides sharing a key **are permitted** for set operators `and`, `or`, `unless`.

However, `and` **does not transfer `team` from the right** to the left and **does not multiply values**. It filters solely by **existence**. If you need to know which team owns the service, this cannot replace a metadata join.

### 6.5. Approach E — Fix the Source When Metadata Conflicts

If `service_owner_info` emits simultaneously:

```text
{instance="api-1",team="payments"} 1
{instance="api-1",team="platform"} 1
```

and both records claim to be “primary owner,” **no PromQL operator can guess the true team**. You must:

- Establish the source of truth: inventory, deployment metadata, owner registry, or org configuration.
- Update the exporter/metadata pipeline so each entity has one clear owner.
- Drop deprecated source labels/records via relabeling **only after knowing which value to keep**, never arbitrarily.
- If the system intentionally allows **multiple teams to co-own a service**, the “single owner label” model is wrong; redesign the problem (e.g., separate ownership relations) instead of forcing N:M into 1:N.

**Rule:** fixing uniqueness is **not just about counts**, it must preserve **post-join data semantics**.

## 7. Another Error: “many-to-one matching must be explicit”

Not every matching error is N:M. Suppose:

```text
L:
  {instance="api-1",status="500"} 2
  {instance="api-1",status="503"} 3

R:
  {instance="api-1"} 100
```

Query:

```promql
http_errors_by_status_rate5m
  / on (instance)
http_requests_total_rate5m
```

Each left series can match the same right series. This is **2:1**, not N:M. Yet default one-to-one does not enable many-to-one automatically:

```text
multiple matches for labels:
many-to-one matching must be explicit (group_left/group_right)
```

Fix:

```promql
http_errors_by_status_rate5m
  / on (instance) group_left
http_requests_total_rate5m
```

Now the right side is the **one** side, shared across left statuses. The output expresses per-status error ratios, provided both metrics share requests/second units and consistent instrumentation.

**Distinguishing the errors:**

| Error | Interpretation | Right fix direction |
|---|---|---|
| `many-to-one matching must be explicit` | One side has multiple series, the other is unique; missing group modifier | Use `group_left` / `group_right` in the proper direction. |
| `many-to-many matching not allowed` | The side expected to be unique still has colliding keys | Check `count by`, fix match key/source, or aggregate validly. |
| `multiple matches for labels: grouping labels must ensure unique matches` | After group matching, output series would not be uniquely distinguishable | Check output labels, group direction, and labels copied from one side. |

Messages vary by operator type, labels, version, and dataset. Never pick a fix from a phrase alone while ignoring the actual expression and cardinality.

## 8. `group_left`, `group_right`, and Extra Labels

### 8.1. Visualizing the Right Direction

```mermaid
flowchart TB
    A["Left: multiple routes of instance A"] --> C["group_left: many Left → one Right"]
    B["Right: one owner_info of instance A"] --> C
    C --> D["Output: keeps route, can copy team from Right"]

    E["Left: one total requests of instance B"] --> G["group_right: one Left → many Right"]
    F["Right: multiple statuses of instance B"] --> G
    G --> H["Output: keeps status details from Right"]
```

`group_left` and `group_right` apply only to **arithmetic**, **comparison**, and in supporting PromQL versions, **trigonometric binary operators**. They **do not** apply to set operators `and`, `or`, `unless`.

### 8.2. Label List in Parentheses After a Group Modifier

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info{source="primary"}
```

Here:

- `on(cluster,instance)` specifies the **matching key**.
- `group_left` lets **multiple left series** share one unique right series.
- `group_left(team)` copies `team` **from the one side (right)** into output.

Do not place `team` simultaneously inside `on(...)` and inside `group_left(team)`: the same label cannot appear in both lists under `on` with a group modifier.

For `group_right(...)`, the direction reverses: listed labels are copied from the **one side (left)**.

### 8.3. Still Ensure **Each Output Series Is Unique**

Even when the one side is unique, check final output labels. If matching drops too many distinguishing labels or copies conflicting ones, PromQL can still fail with:

```text
multiple matches for labels:
grouping labels must ensure unique matches
```

Do not solve this by flipping `group_left` to `group_right` to make the error go away: determine **which side is truly many** on the match key and whether output series remain uniquely identifiable.

## 9. Typical Pitfalls When Combining Kubernetes Metrics

Prometheus Kubernetes service discovery can attach:

- `cluster`, `namespace`, `pod`, `container`, `node`, `job`, `instance`.
- Deployment/scrape labels like `service`, `endpoint`, `prometheus_replica`, or `monitor`.
- Version metadata like `uid`, `owner_kind`, `owner_name`.

However, **not every metric has all of these labels**. `*_info` metrics may differ from application metrics; relabeling may rename or drop labels before ingestion.

### 9.1. Joining Only by `pod` Can Fail

Two namespaces both have a Pod named `api-0`:

```text
pod_cpu_usage{cluster="prod",namespace="payments",pod="api-0"} 0.2
pod_cpu_usage{cluster="prod",namespace="orders",pod="api-0"}   0.4

pod_owner_info{cluster="prod",namespace="payments",pod="api-0",owner="billing"} 1
pod_owner_info{cluster="prod",namespace="orders",pod="api-0",owner="orders"}   1
```

If you join:

```promql
pod_cpu_usage
  * on (pod) group_left(owner)
pod_owner_info
```

the right side has **two series sharing `pod=api-0`**. Use:

```promql
pod_cpu_usage
  * on (cluster, namespace, pod) group_left(owner)
pod_owner_info
```

**Valid only when** all three labels exist on both sides and one Pod has **one** owner record on this exact key at evaluation time. For complex controller/owner metadata with multiple owner types or recreated Pods, verify uniqueness further.

### 9.2. Pod Recreation and `uid`

A Pod named `api-0` can be recreated with a different UID over a longer lifecycle. During replacement or historical queries, different series can share `(cluster,namespace,pod)` while differing in `uid`.

If targeting the **same physical Pod by UID**, adding `uid` to the match key makes sense **if both sides accurately carry UID**. If the left side **lacks UID**, adding `on(uid)` breaks matches or drops series into an empty-label group.

Do not blindly pick `uid` or `pod` as a universal key for every metric; identify the **exact entity unit** both vectors represent.

### 9.3. Multiple `ServiceMonitor` or `PodMonitor` Scraping the Same Endpoint

An endpoint discovered by two scrape jobs/monitor configurations can emit metrics differing in `job`, `service`, `endpoint`, or other monitoring labels. After joining only `on(instance)`, those two series collapse onto **one match key** even though they originated from two separate scrape configs.

Example:

```text
{instance="10.0.0.7:10250",service="monitor-a",endpoint="https"} 1
{instance="10.0.0.7:10250",service="monitor-b",endpoint="https"} 1
```

Neither is necessarily wrong on its own, but if the intent is one unique metadata record per instance, you must:

1. Audit which `ServiceMonitor`/`PodMonitor`/scrape jobs are actually active.
2. Pick the trusted metric source or remove duplicate scrapes per operational design.
3. Merge semantically identical info series only under clear rules; never sum two `1` info gauges and treat `2` as a valid business value.
4. If HA replicas are merged in a remote backend, verify **HA deduplication** before running multi-metric joins.

### 9.4. `cluster` Label Easily Missing in Aggregated Query Layers

In a single local Prometheus, `instance` can sometimes seem unique. Yet in a query layer spanning multiple clusters, identical `instance` values appear repeatedly (especially private network IPs).

Check:

```promql
count by (instance) (
  kube_node_info
) > 1
```

If present, inspect `cluster`, `namespace`, `job`, and `replica`:

```promql
kube_node_info{instance="10.0.0.7:10250"}
```

Metric names and addresses here are illustrative; use real metrics present in TSDB. A query layer can inject external labels beyond raw metric labels. To join across sources, **the key must be unique in the data space visible to the query engine**, not just inside one isolated Prometheus.

## 10. Federation, Remote Write, and HA Replicas: Hidden Causes of “Duplicates”

### 10.1. Two Replicas Scraping the Same Target

Two HA Prometheus replicas can scrape the same endpoint and ship metrics to one backend. If the backend preserves:

```text
{cluster="prod-a",instance="api-1",replica="prom-a"} ...
{cluster="prod-a",instance="api-1",replica="prom-b"} ...
```

those are **two valid distinct series by labels**, yet an `on(cluster,instance)` join treats them as the **same key**. When both join sides have two replica copies, cardinality easily becomes **2:2**.

Do not add `replica` to the match key just because you see two series. Doing so can accidentally pair replica A of application metrics with replica A of a separate metadata system with a different lifecycle, or lose data if one side lacks `replica`.

### 10.2. Three Ways to Handle HA

1. **Query-layer deduplication**: use your backend's HA dedup feature where available so queries see one logical copy per series.
2. **Intentionally select one source** when a query only needs one replica, recognizing that replica could go down.
3. **Label aggregation/dedup** only when values and semantics allow. For info gauges always equal to `1` with identical metadata labels, `max by(...)` can retain one logical copy; still verify omitted labels do not hold conflicting info.

Example checking HA copy count:

```promql
count by (cluster, instance) (
  service_owner_info
) > 1
```

Then inspect:

```promql
count by (cluster, instance, replica) (
  service_owner_info
)
```

If the query layer already dedups replicas, neither query shows HA duplicates, yet duplicates from `source`/`team`/`endpoint` can still exist.

### 10.3. Impact on Recording and Alerting Rules

A recording rule with an N:M binary join **fails to produce new data** during failing evaluations. Alerting rules using that join also fail to evaluate, creating gaps or rule-group evaluation errors. Never look at missing series on a dashboard and assume the service is healthy.

Monitor rule evaluation status in Prometheus, configure rule-evaluation-failure alerts, and inspect logs on join failures. In multi-replica setups, understand that recording rules execute against **the data visible to each engine**, and will not see other shards without a higher-level aggregation layer.

## 11. An N:M Diagnostic Workflow Before Fixing

Follow this sequence when a query errors and you do not yet know which label caused it.

### Step 1 — Split the Expression into Two Instant Vectors

Suppose the failing query is:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api"}[5m])
)
/
on (cluster, instance) group_left(team)
service_owner_info{job="inventory"}
```

Label them mentally:

```text
L =
  sum by (cluster, instance, status) (
    rate(http_requests_total{job="api"}[5m])
  )

R =
  service_owner_info{job="inventory"}

K = (cluster, instance)
```

Run **L alone** and **R alone** at the failing timestamp. Inspect labels of at least one sample on each side; ensure inputs are valid instant vectors with data.

### Step 2 — Confirm the Exact Match Key

Because the query uses `on(cluster, instance)`, all other labels like `status`, `job`, `endpoint`, `source`, `team` **are excluded from the match key**.

Do not judge by **total query series count**: a side with 5,000 series is still a valid one side if all 5,000 keys are distinct. Check **series count per key**.

### Step 3 — Count Both Expressions by K

```promql
# L: measure series count per match key.
count by (cluster, instance) (
  sum by (cluster, instance, status) (
    rate(http_requests_total{job="api"}[5m])
  )
) > 1
```

```promql
# R: check the one side required by group_left.
count by (cluster, instance) (
  service_owner_info{job="inventory"}
) > 1
```

With `group_left`, **R must be unique on K**. Left counts greater than 1 are **expected** when preserving `status` details; right counts greater than 1 are what you must investigate.

### Step 4 — Expand the Violating Key and Inspect Distinguishing Labels

If R reports:

```text
{cluster="prod-a",instance="api-1"} 2
```

run:

```promql
service_owner_info{
  job="inventory",
  cluster="prod-a",
  instance="api-1"
}
```

Read the full label sets. Do they differ by `source`, `team`, `endpoint`, `replica`, `uid`, or `namespace`? Differing labels **must not automatically be added to `on`**. Determine whether they are:

- **Part of entity identity** belonging in the match key?
- **Duplicate data sources** needing removal/dedup?
- **Conflicting metadata** needing a fix at the source?
- **Legitimately multiple elements** because the business relationship is genuinely N:M?

### Step 5 — Choose the Minimal Semantically Sound Fix

| Cause | Justified action | What not to do |
|---|---|---|
| Same instance across clusters | Match on `(cluster,instance)` when both sides carry compatible labels | Use only `on(instance)` and force `group_left`. |
| Multiple statuses/routes on one side | `group_left`/`group_right` in proper direction, or aggregate to key if details unneeded | Use one-to-one and blame extra series on exporter bugs. |
| Metadata from `primary` and `legacy` | Pick source of truth, verify uniqueness, then join | `sum` two different owner infos together. |
| One instance genuinely has multiple owners | Revisit relationship model; needs custom design | Pick an arbitrary owner with Top 1. |
| Duplicate HA replicas | Dedup at query layer / deliberately pick one source | Blindly drop `replica` and sum duplicate data. |
| Only need series where metadata exists | Use `and on(K)` when checking existence | Use N:M multiplication to filter. |
| Missing labels | Fix instrumentation/target relabeling and check real label values | Add missing label to `on` and assume the join works. |

### Step 6 — Check Both “Uniqueness” and “Coverage”

Even after R is unique:

```promql
count by (cluster, instance) (
  service_owner_info{job="inventory",source="primary"}
) > 1
```

returns empty, **not all L series necessarily have metadata**. Check unmatched entries:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api"}[5m])
)
unless on (cluster, instance)
service_owner_info{job="inventory",source="primary"}
```

If `unless` returns results, those left groups **lack a `primary` metadata record**. Decide whether missing info is acceptable or an instrumentation/discovery bug.

Conversely, check metadata records lacking business metrics:

```promql
service_owner_info{job="inventory",source="primary"}
unless on (cluster, instance)
sum by (cluster, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

In real environments, both sides might not have data at the exact same timestamp due to exporter restarts, scrape lag, or stale samples; do not mark every unmatched result as a business error without checking timestamps.

### Step 7 — Re-Query at the Same Timestamp and Monitor Post-Fix

Verify:

1. The join no longer errors.
2. Output series count matches the **intended number of entities/dimensions**, with no unexpected explosion.
3. Values make sense: multiplying by info gauge `1` preserves rates, dividing rate by total keeps proper units, no division by 0.
4. Any unmatched series are accounted for.
5. No duplicates reappear when `source`, `replica`, or `namespace` changes in subsequent ticks.

## 12. When Errors Appear Only Over Time

### 12.1. Instant Query Works Yet Dashboard Range Query Errors

An instant query at 14:00 can succeed while a range query from 13:00–14:00 fails if at 13:25 **two metadata records temporarily shared a key** (e.g., during a rolling update).

Range queries evaluate the expression repeatedly at `start + n × step`. Even one evaluation timestamp in the range violating uniqueness causes the range query to **fail**; a passing instant query “right now” does not prove no past duplicates existed.

To inspect at a specific timestamp:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=count by (cluster,instance) (service_owner_info{job="inventory"}) > 1' \
  --data-urlencode 'time=2026-12-01T13:25:00Z'
```

The timestamp is illustrative. Use the real timestamp from logs/range queries in the appropriate timezone. Check multiple timestamps around the failure, especially before/after deployments, discovery changes, or HA failovers.

### 12.2. Counting Over Time to Spot Spikes

```promql
count by (cluster, instance) (
  service_owner_info{job="inventory"}
) > 1
```

Run **this diagnostic expression** as a range query with an appropriate `step`: series with count > 1 appear only at violating timestamps, showing how long a duplicate overlap lasted.

To avoid missing short overlaps with a coarse step, reduce step while investigating or issue an instant query at the failing timestamp logged. A duplicate lasting a few seconds may slip past a wide-step range query.

### 12.3. Lookback, Stale Markers, and Delayed Discovery

Series selected at an evaluation timestamp follow PromQL **lookback** and **staleness** semantics. An old metadata series still visible within the lookback window can overlap with a new record; a stale marker can terminate old-record selection sooner.

Therefore:

- Never assume “the Pod was deleted, so the old series is definitely gone at historical timestamps.”
- Do not treat every past duplicate as two active exporters running simultaneously right now.
- Do not attempt to fix duplicates by picking an arbitrary `[5m]` threshold; understand the event that produced overlapping series.

### 12.4. Query Raw Labels on the Exact Query Layer Used

If Grafana queries Thanos, Mimir, or an aggregated query layer, run diagnostic queries **on that exact datasource**. Inspecting only a local Prometheus can miss duplicates created when merging multiple clusters/replicas.

Conversely, if an error only triggers inside a recording rule on one Prometheus, inspect the exact series visible to that rule engine; do not switch datasources and assume no duplicates exist.

## 13. Other Data Errors Easily Confused with Many-to-Many

| Symptom | Meaning | How to distinguish |
|---|---|---|
| **N:M error** | Multiple series share a key on a side required to be unique | `count by(K)(side) > 1`. |
| **No results** | No matching labels, absent metric, or binary op dropped unmatched | Inspect each side and `unless on(K)`. |
| **Fewer results than expected** | Overly strict key, differing label names/values | Compare real labels, e.g. `cluster`/`namespace`. |
| **Values doubled** | Possible duplicate replicas or multiple sources summed pre/post join | Inspect raw duplicates, `sum`, and dedup. |
| **`many-to-one matching must be explicit`** | One side is many without a declared group modifier | Add `group_left`/`group_right` in proper direction. |
| **Duplicate result labels** | Output labels no longer uniquely identify series after group matching | Check output labels and labels included from one side. |
| **Vector/scalar type error** | Wrong data type, e.g., range vector inside an instant binary op | Wrap with `rate`/`sum_over_time` to obtain an instant vector. |
| **NaN/Inf** | Division by zero or non-finite inputs | Inspect denominators, source data, arithmetic rules. |
| **Native histogram type mismatch** | Operator does not support that float/histogram sample mix | Check warnings/infos and compare sample types. |

Multiple errors above can co-exist in a large expression. Debug **the vector matching layer first**, then verify comparisons, label filters, or outer aggregations.

### 13.1. `bool` Does Not Cure N:M

```promql
metric_a
  == bool on (cluster, instance)
metric_b
```

`bool` changes how **comparison** returns results (true/false as 1/0 for valid matched pairs); it **does not lift vector matching uniqueness requirements**. With invalid duplicate keys, `bool` comparisons still error. **Unmatched** series are not returned as 0 via `bool` either.

### 13.2. Empty `on()` Easily Creates One Giant Match Group

```promql
metric_a * on() group_left metric_b
```

`on()` lists no labels, placing all series into **one empty match group**. If the right side has **more than one** series, `group_left` immediately violates uniqueness on that group.

Use `on()` only when intentionally constructing a label-less operation with known cardinality, such as one side having exactly **one** globally aggregated sample. In nearly all host/service metric joins, use an explicit entity-identifying match key.

### 13.3. Never Rely on Output Ordering

Two vectors are not matched “first row with first row.” How Prometheus or Grafana orders series in display has zero impact on matching.

Two vectors can have identical element counts and still be N:M on a key; conversely, vastly different total counts can still be valid under `group_left` if the one side is unique. Always inspect **labels**, never row order.

## 14. Practice Exercises with Solutions

### 14.1. Exercise 1 — Determine Cardinality from Data

Suppose:

```text
L:
  {job="api",instance="a",method="GET"}  10
  {job="api",instance="a",method="POST"} 20
  {job="api",instance="b",method="GET"}  15

R:
  {job="api",instance="a",team="red"} 1
  {job="api",instance="b",team="blue"} 1
```

**Question:** Under key `on(job,instance)`, what are the per-side series counts? Which group direction fits?

**Solution:** at `a`, L=2, R=1 so **N:1**; at `b`, L=1, R=1. `group_left(team)` fits if keeping both methods and attaching `team` from R. `group_right` is wrong for this overall structure because L is not unique at `a`.

### 14.2. Exercise 2 — Adding a Conflicting Metadata Record

Add to R from Exercise 1:

```text
{job="api",instance="a",team="green"} 1
```

**Question:** For key `(job="api",instance="a")`, how do cardinality and `group_left` behavior change?

**Solution:** L=2, R=2; this is **N:M** and `group_left` errors because R is not unique. Investigate why two owners `red`/`green` exist, pick the right source or revise the owner model; do not pick a team arbitrarily.

### 14.3. Exercise 3 — Find Violating Keys with PromQL

Write a query finding `(job,instance)` keys in `service_owner_info` with more than one series.

**Solution:**

```promql
count by (job, instance) (
  service_owner_info
) > 1
```

Run against the **exact datasource and timestamp** where the error occurred; an empty result now does not prove historical data never collided.

### 14.4. Exercise 4 — Missing `cluster` in the Match Key

```text
R:
  {cluster="east",instance="api-1",team="a"} 1
  {cluster="west",instance="api-1",team="b"} 1
```

L also has two corresponding `instance="api-1"` series in east and west. Why does `on(instance)` fail with `group_left(team)`, and how should it be fixed?

**Solution:** R has 2 series sharing key `instance="api-1"`; use `on(cluster,instance)` to distinguish them **if `cluster` truly exists on both sides and identifies the same environments**. If one side lacks `cluster`, fix the schema or data first rather than just adding the label to the query.

### 14.5. Exercise 5 — Selecting the Primary Source

Metadata:

```text
{instance="a",source="primary",team="payments"} 1
{instance="a",source="legacy",team="platform"}  1
```

**Question:** How should you verify before joining on `primary`?

**Solution:** first confirm `primary` is the **business-authoritative** owner, then run:

```promql
count by (instance) (
  service_owner_info{source="primary"}
) > 1
```

If there are no colliding keys and instances have complete metadata, use:

```promql
api_requests_per_second
  * on (instance) group_left(team)
service_owner_info{source="primary"}
```

This assumes `instance` is sufficiently distinct; in multi-cluster environments, include `cluster`.

### 14.6. Exercise 6 — Valid 1:1 After Aggregation

The left side contains request rates by `status`, and the right side is total rate per `instance`. To compute **5xx error ratio per instance**, propose an expression without `group_left`:

**Solution:**

```promql
sum by (cluster, instance) (
  rate(http_requests_total{status=~"5[0-9]{2}"}[5m])
)
/
on (cluster, instance)
sum by (cluster, instance) (
  rate(http_requests_total[5m])
)
```

After `sum by`, each side has at most **one series per `(cluster,instance)`**. Thus 1:1 works cleanly. Check **denominator > 0** and consistent label filters on both sides; instances without 5xx series will omit ratio results unless intentional zero logic is added.

### 14.7. Exercise 7 — Why Must `count by(...)` Use the Exact Expression?

Actual query:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Question:** Can you use `count by(cluster,instance)(http_requests_total)` to prove this side's cardinality?

**Solution:** insufficient. `rate` can drop series lacking samples and `sum by` merges other labels. Count **after both steps**, on the exact instant vector entering the join.

### 14.8. Exercise 8 — When Does `and` Permit Many-to-Many?

L has 3 series by route, R has 2 metadata records for the same instance. Query:

```promql
api_requests_per_second
  and on (instance)
service_owner_info
```

**Question:** Is there an N:M error, and is `team` added?

**Solution:** **no error because `and` is a many-to-many set operator**; it keeps L series if at least one R series matches. However, it **does not copy `team`** onto L and **creates no Cartesian product**.

### 14.9. Exercise 9 — Does `bool` Fix a Duplicate RHS?

Query:

```promql
metric_a == bool on(instance) metric_b
```

If the side required to be unique has multiple series for `instance`, does `bool` fix it?

**Solution:** no. `bool` changes how **valid matched pairs** report comparison results, without lifting vector matching constraints.

### 14.10. Exercise 10 — Missing Key and Empty Result

L has `cluster="east"`, R only has `instance`. After changing `on(instance)` to `on(cluster,instance)` to avoid duplicates, the query returns empty.

**Solution:** R lacks `cluster`, so keys no longer overlap with L. Inspect real metadata, fix exporter/label schemas, or pick a semantically valid join; **never** treat an empty query as a sign that the error was resolved.

### 14.11. Exercise 11 — HA Replicas

A backend holds two series per `(cluster,instance)` differing by `replica="prom-a"` and `replica="prom-b"`; metric R has two similar copies.

**Question:** Why can `on(cluster,instance)` become 2:2, and should `replica` be added to `on(...)`?

**Solution:** because `replica` is excluded from the key, each side has 2 series per key. Adding `replica` to the key is valid only if **both sides share the exact same replica definition** and you deliberately want per-replica joins. Usually, check **HA deduplication** and logical series identity in the backend instead of patching syntax.

### 14.12. Exercise 12 — Checking Coverage After Dedup

After filtering R with `source="primary"`, `count by(cluster,instance)(R)>1` returns empty. What can still be wrong?

**Solution:** some L series may **lack** a `primary` record. Check:

```promql
api_requests_per_second
  unless on (cluster, instance)
service_owner_info{source="primary"}
```

If results appear, those are L series missing R matches. Decide whether that is acceptable per inventory and owner systems.

### 14.13. Exercise 13 — Many Series Does Not Necessarily Mean N:M

L has 10,000 time series with distinct instance keys, and R has 10,000 info series with matching unique instance keys. What is the relationship?

**Solution:** **1:1**, even with 10,000 series per side. Join cardinality is determined by **series per match key**, not total series count.

### 14.14. Exercise 14 — Error Appearing Only in History

A 1-hour dashboard range query hits N:M, yet an instant query at `now()` (the current time) succeeds. Is the engine or API necessarily broken?

**Solution:** no. A historical timestamp may have had overlapping duplicate metadata during a rollout or HA failover. Query at the failing timestamp via `/api/v1/query?time=...`, run `count by(K)(R)>1`, and check staleness/discovery. Note PromQL has no standard `now()` function used here; the phrase refers to an **instant query at the current timestamp**.

### 14.15. Exercise 15 — Is Fixing with `max by` Always Valid?

Two differing owner records `team="payments"` and `team="platform"` both have value `1`. Does:

```promql
max by (cluster, instance) (
  service_owner_info
)
```

produce a unique vector per key, and does it resolve ownership?

**Solution:** it produces one series per `(cluster,instance)` with value 1, **but drops the `team` label**. It **does not determine the true owner**. If multiplied into an app metric afterward, it only acts as an info-presence check rather than owner metadata enrichment.

### 14.16. Short Lab with Prometheus/Grafana

1. Pick a real join in your system; write down **L**, **R**, and the label list **K** in `on(...)` or remaining labels from `ignoring(...)`.
2. Run `count by(K)(L)` and `count by(K)(R)` at a specific timestamp. Confirm the **one** side has count at most 1 per key.
3. Filter keys with count >1; inspect raw series to identify differing labels.
4. Explain the semantics of each colliding label: environment, cluster, namespace, UID, scrape endpoint, job, replica, or owner.
5. Choose a **justified fix**: change key, filter source, aggregate, or switch to a set operator if only existence matters.
6. Use `unless on(K)` to inspect **unmatched** elements after fixing.
7. Re-run at the old failing timestamp; then run a range query spanning rollouts/HA failovers if applicable.
8. If the join feeds alerts, verify rule outputs, labels, and violated entities; never use arbitrary `topk`/`limit` to hide extra series.

**Completion criteria:** learners do not merely “silence the error” but accurately explain the **matching key**, **which side must be unique**, **real distinguishing labels**, and **post-fix coverage**.

## 15. Checklist Before Using Vector Matching

- [ ] Both sides are **instant vectors** at match time, or sub-expressions return valid binary-op inputs.
- [ ] Clearly identified the **entity to match**: instance, Pod, node, service, namespace, or cluster.
- [ ] Chose `on(...)` key or `ignoring(...)` list based on **labels present and semantically identical on both sides**.
- [ ] Ran `count by(K)(L)>1` and `count by(K)(R)>1` as needed to verify cardinality.
- [ ] If using `group_left`, **the right side is unique by K**.
- [ ] If using `group_right`, **the left side is unique by K**.
- [ ] If both sides have count >1 for the same K, **did not** treat group modifiers as an N:M fix.
- [ ] If copying labels from the one side, verified `group_left(extra)`/`group_right(extra)` semantics and output uniqueness.
- [ ] Considered **missing/empty labels** and `cluster`/`namespace`/`uid`/`replica` labels.
- [ ] If multiple metadata sources exist, selected the authoritative source instead of arbitrary dedup.
- [ ] If join output loses series, inspected unmatched elements with `unless on(K)`.
- [ ] For dashboards/rules, checked historical timestamps and cardinality changes during rollouts/HA failovers.
- [ ] Avoided using `count`, `sum`, `max` solely to “make the query run” if it discards critical business info.
- [ ] Verified output series count, values, output labels, and cardinality/query cost after fixing.

## 16. Key Summary

**A many-to-many error is a matching-key uniqueness error at evaluation time, not necessarily exact duplicate time series in TSDB.** Certain label dimensions make input series completely distinct yet merge them into the same match group under `on(...)` or `ignoring(...)`.

Three rules to remember:

1. **Count before matching:** run `count by (match_labels) (expression) > 1` on the **exact expressions on both sides**, at the same timestamp. Do not count raw metrics if the join input uses `rate`, `sum`, or filters.
2. **Match the group direction:** `group_left` for **many left, one right**; `group_right` for **one left, many right**. Arithmetic/comparison operators forbid arbitrary many-to-many matching.
3. **Fix according to real data:** inspect match groups, locate distinguishing labels, verify source/cluster/namespace/UID/replica, and pick the right fix. **Preserving accurate semantics and coverage** matters more than making the error message vanish.

When you only need to **filter by existence**, set operators `and`, `or`, `unless` support many-to-many semantics and do not require one-side uniqueness like arithmetic; however, they **do not enrich metadata labels from the right vector**.

## References

- [Prometheus — Operators / Vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): `on`, `ignoring`, one-to-one, many-to-one, `group_left`/`group_right`, and cardinality limits.
- [Prometheus — Operators / Logical and set binary operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#logical-set-binary-operators): `and`, `or`, `unless`, and why set operators allow multiple matches.
- [Prometheus — Operators / Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): `count by`, `sum by`, `max by`, and label roles during aggregation.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, evaluation timestamps, lookback, stale series, and absent labels.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `time`, `/api/v1/query_range`, and timestamp-based debugging.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule evaluation and impact when queries fail.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): designing stable identity labels and avoiding unnecessary cardinality.
- [Red Hat — Prometheus many-to-many matching example](https://access.redhat.com/solutions/6041261): diagnosing duplication from multiple metadata sources in OpenShift environments.
