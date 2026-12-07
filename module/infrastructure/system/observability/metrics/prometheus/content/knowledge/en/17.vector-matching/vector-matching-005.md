# Adding Labels from Info Metrics into Computed Results

## Lesson Objectives

A request-rate chart may accurately show traffic by `job` and `instance`, yet lack `cluster`, `team`, `region`, or `version` for grouping in Grafana. Those labels sometimes reside in a separate info metric, such as `target_info` or `kube_pod_info`, rather than on the counter being calculated.

PromQL lets you **match two instant vectors by a label key** to carry descriptive labels from an info metric onto computed results. A common pattern is:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster, team)
target_info
~~~

This expression is valid only when the data structure satisfies its contract: the rate on the left carries `job` and `instance`, `target_info` has **at most one series** per key pair at evaluation time, `target_info` has value **1**, and `cluster`/`team` are labels to attach rather than anomalous data sources.

This lesson belongs to the **Vector Matching** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting metric collection, scrape/discovery, relabeling, PromQL, recording/alerting rules, Grafana, and cardinality control. After this lesson, you will be able to:

1. Explain the nature of an **info metric** and distinguish identifying labels from descriptive labels.
2. Choose appropriate `on(...)` matching keys, and understand `group_left(...)` and `group_right(...)`.
3. Predict exact before/after join outputs, including values, metric names, and label sets.
4. Enrich `rate()`, `increase()`, or aggregation outputs with metadata without breaking counter-reset semantics.
5. Detect duplicate-key info series, stale/outdated metadata, data loss from missing matches, and label changes driving cardinality growth.
6. Distinguish traditional joins from the experimental `info()` function in modern Prometheus.
7. Verify joins with PromQL, query APIs, recording/alerting rules, and dashboards against operational criteria.

**Principle:** Only “borrow labels” via a join when **the identity key is exact, the info side is unique per key, arithmetic values are preserved unaltered, and metadata is genuinely present**.

## 1. Why Do Computed Metrics Often Lack Descriptive Labels?

For example, an application exports a counter:

~~~text
http_requests_total{job="payment-api",instance="10.0.1.10:8080",method="GET",code="200"} 12000
http_requests_total{job="payment-api",instance="10.0.1.10:8080",method="POST",code="500"} 180
http_requests_total{job="payment-api",instance="10.0.1.11:8080",method="GET",code="200"} 15000
~~~

After `rate(http_requests_total[5m])`, Prometheus returns rates by `job`, `instance`, `method`, `code`. However, operators want to group:

- By **`team`** to route alerts to owners.
- By **`cluster`** or **`region`** to compare regions.
- By **`version`** to check whether a deploy increased errors.
- By **`node`** to see which host a Pod runs on.

Not all of these labels need to be attached to every application metric at scrape time. An information source may already emit a dedicated metadata metric. You can then **enrich at query time** instead of changing instrumentation/relabeling.

### 1.1. What Is an Info Metric?

An info metric normally carries value **1**; the real payload resides in **labels**:

~~~text
# HELP target_info Metadata about a scrape target.
# TYPE target_info gauge
target_info{
  job="payment-api",
  instance="10.0.1.10:8080",
  cluster="prod-east",
  team="payments",
  version="v1.8"
} 1
~~~

In actual Prometheus text format, one sample must sit on **a single line**. The complete sample line is written as:

~~~text
target_info{job="payment-api",instance="10.0.1.10:8080",cluster="prod-east",team="payments",version="v1.8"} 1
~~~

The idea behind an info metric:

- **`job` and `instance`** are labels used for **identification/matching** in this example.
- **`cluster`, `team`, `version`** are **descriptive** labels to copy into the result vector.
- Sample value **1** ensures multiplying by the rate **does not change numeric values**.
- The name `target_info` is common in OpenTelemetry/Prometheus contexts, though **never assume every target emits it** or that it always has these exact example labels.

In the standard Prometheus data model, **all labels belong to series identity**, including `team`/`version`. Calling them “data labels” of an info metric is a **logical convention** for metadata joins, not a signal that TSDB excludes them from series identity.

### 1.2. When Should You Use an Info Metric?

| Need | Approach | Trade-off |
|---|---|---|
| Every query and alert needs stable `cluster` | Attach label via `relabel_configs` or `external_labels` | Easy to query, though label exists across all series |
| Only some dashboards need `team`/`version` | Join with info metric in PromQL | Saves labels at ingest, adds query cost/complexity |
| Dynamic metadata per pod/node | Info metric with stable target key | Must handle staleness, label changes, and duplicates |
| Cross-system resource metadata | Resource metadata via OpenTelemetry/`target_info` | Can use experimental `info()`, subject to version/feature flag |
| Ultra-high-cardinality labels like request ID | **Do not put into metric labels** | Use logs/traces for per-event data |

A join does not magically make metadata accurate or free. It only combines **existing series** under PromQL rules.

## 2. Two Layers of Identity to Distinguish

### 2.1. Time Series Identity in TSDB

A series is identified by **metric name and all label pairs**. Two series:

~~~text
target_info{job="payment-api",instance="a:8080",team="payments"} 1
target_info{job="payment-api",instance="a:8080",team="platform"} 1
~~~

are **two distinct time series** from Prometheus's viewpoint because `team` differs, even though a learner might view both as describing `job="payment-api",instance="a:8080"` during two periods.

### 2.2. Matching Key Defined by on/ignoring

In the query:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (team)
target_info
~~~

PromQL uses only `job` and `instance` as the **matching key**. Although the info metric also has `cluster` and `version`, they **do not participate in this matching key**.

That is what allows carrying labels from the info series onto rate outputs. However, if two `target_info` series simultaneously share `job,instance` with different `team` values, the right side becomes **multiple elements per key**, causing a matching error.

### 2.3. Avoid Matching Wrong Objects

If `job="payment-api"` appears across multiple clusters while `instance` is `service:8080` in all of them, the key `on(job,instance)` is **not unique in a multi-cluster system**. Include an identifying label like `cluster_id`/`tenant` if **both sides** carry it and it truly separates entities.

Do not put `cluster` into `on(...)` merely because you want to carry `cluster` from the info side: if the rate lacks `cluster`, the matcher will miss keys, causing no-data or bad matches.

### 2.4. Data Transformation Flow

~~~mermaid
flowchart LR
    A["HTTP counter<br/>job, instance, method, code"] --> B["rate([5m])<br/>instant vector"]
    I["target_info<br/>job, instance, cluster, team, version<br/>value=1"] --> J["Unique key<br/>job + instance"]
    B --> M["* on(job,instance)<br/>group_left(cluster,team)"]
    J --> M
    M --> O["preserved rate<br/>+ cluster,team labels"]
    O --> Q["sum by(cluster,team)<br/>Grafana / alerts"]
~~~

**Sequence:** compute the business metric first, select the right info vector, multiply with the matching key, and then aggregate by the newly attached metadata.

## 3. Standard Syntax for Enriching Labels

Common template:

~~~promql
<computed instant-vector>
* on (<identifying labels>)
  group_left (<descriptive labels to add>)
<info metric>
~~~

Concrete example:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster, team)
target_info{job="payment-api"}
~~~

Each component has an independent role:

| Component | Role |
|---|---|
| `rate(http_requests_total[5m])` | Left side, many series; value is requests/second |
| `*` | Float multiplication with info value `1`; **preserves measurement** |
| `on(job, instance)` | Matches only on these two labels |
| `group_left` | Declares **left side has multiple elements** per key |
| `group_left(cluster, team)` | Also copies these two labels from the **one** side (right) to output |
| `target_info` | Right side; each target should have **one series** with value 1 |

Under current vector-vector arithmetic semantics, the `__name__` metric name is normally **dropped from output**. That is expected PromQL operator behavior; do not confuse losing the metric name after multiplication with losing `job`/`instance` labels. To store output under a stable name, use a **recording rule**.

### 3.1. Difference Between group_left and the Label List

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left
target_info
~~~

This expression has `group_left` **without listing labels**, so it permits many-to-one matching **without copying `cluster`/`team`** from info. To add metadata, list them explicitly:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster, team)
target_info
~~~

Labels in `group_left(cluster,team)` come from the **one side**; they do not strictly have to exist on every info series, though if absent there is no value to copy. You cannot put `cluster` in `on(cluster)` for matching and also put `cluster` in `group_left`; with `on`, the two lists must be disjoint.

### 3.2. Why Use Multiplication Instead of or or and?

- `*` on float samples with info value=1: preserves rate and copies labels from info via `group_left`.
- `and on(...)` is **set intersection**, keeping left-side elements but **copying no labels** from the right.
- `or` is **set union**, not a metadata join; it can inject info series directly into the output as data points.
- `+` with info value=1 adds 1 to every value, breaking units and exact rates.
- `==` is a comparison/filter; using it instead of multiplication can unexpectedly drop series.

**The info value must be exactly 1.** If a custom info metric has value 0 or 3, multiplication turns the rate into 0 or triples it. Never blindly trust that every `*_info` metric equals 1; check HELP/TYPE and inspect raw queries.

## 4. Worked Example by Hand: Preserve Rate, Add cluster and team

Consider a snapshot at time T. Suppose `rate()` yielded (in requests/second):

| `job` | `instance` | `method` | `code` | Rate |
|---|---|---|---|---:|
| payment-api | a:8080 | GET | 200 | 120 |
| payment-api | a:8080 | POST | 500 | 5 |
| payment-api | b:8080 | GET | 200 | 80 |
| payment-api | b:8080 | POST | 503 | 2 |
| payment-api | c:8080 | GET | 200 | 50 |

Info side:

| `job` | `instance` | `cluster` | `team` | `version` | `target_info` |
|---|---|---|---|---|---:|
| payment-api | a:8080 | prod-east | payments | v1.8 | 1 |
| payment-api | b:8080 | prod-east | payments | v1.8 | 1 |
| payment-api | c:8080 | prod-west | payments | v1.7 | 1 |

Query:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster, team)
target_info{job="payment-api"}
~~~

### 4.1. Step 1: Determine Matching Keys

- GET/200 and POST/500 rows of `a:8080` both share key `(payment-api,a:8080)`.
- Only one info series has that key, so **both** receive the same metadata.
- Both rows of `b:8080` match b's info.
- Row c matches c's info.

Because the left side has multiple elements per key, `group_left` is required; omitting it triggers a cardinality matching error.

### 4.2. Step 2: Multiply Values and Attach Labels

| `instance` | `method` | `code` | Original rate | Rate after `*1` | Attached labels |
|---|---|---|---:|---:|---|
| a:8080 | GET | 200 | 120 | **120** | cluster=prod-east, team=payments |
| a:8080 | POST | 500 | 5 | **5** | cluster=prod-east, team=payments |
| b:8080 | GET | 200 | 80 | **80** | cluster=prod-east, team=payments |
| b:8080 | POST | 503 | 2 | **2** | cluster=prod-east, team=payments |
| c:8080 | GET | 200 | 50 | **50** | cluster=prod-west, team=payments |

Label `version` is **not** carried over because it is omitted from `group_left(cluster,team)`. To include `version`:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster, team, version)
target_info{job="payment-api"}
~~~

### 4.3. Step 3: Aggregate by Cluster

~~~promql
sum by (cluster) (
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster, team)
  target_info{job="payment-api"}
)
~~~

From the table:

- `prod-east` = 120 + 5 + 80 + 2 = **207 requests/second**.
- `prod-west` = **50 requests/second**.

Output:

~~~text
{cluster="prod-east"} 207
{cluster="prod-west"} 50
~~~

This is the **sum of observed series rates at T**, not cumulative request counts. Aggregation is valid only when source series do not double-count the same workload.

### 4.4. Order of rate, join, and sum Determines Correctness

Standard query:

~~~promql
sum by (cluster, team) (
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster, team)
  target_info{job="payment-api"}
)
~~~

Common mistake:

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
* on (job, instance) group_left (cluster, team)
target_info{job="payment-api"}
~~~

The left side already had `sum by(job)` strip `instance`, leaving no `(job,instance)` key to join per-target metadata. The query fails to match or yields wrong results. To group by metadata, **enrich on target identity before dropping that key**.

You may pre-aggregate partially **provided you retain the key labels**. Example:

~~~promql
sum by (cluster) (
  sum by (job, instance) (
    rate(http_requests_total{job="payment-api"}[5m])
  )
  * on (job, instance) group_left (cluster)
  target_info{job="payment-api"}
)
~~~

This reduces series count entering the join when each target has many `method` and `code` combinations while the dashboard only needs cluster totals. Always compute `rate()` on individual counters **before** `sum` to catch per-series resets.

## 5. Rules for on, ignoring, group_left, and group_right

### 5.1. on: Match Only on Selected Labels

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster)
target_info
~~~

`on(job,instance)` ignores differences in `method`, `code`, and descriptive info labels when comparing keys. This is appropriate if those two labels **accurately identify the target on both sides**.

`on` does not itself prove the key is strong enough. If multiple clusters share `job,instance` in one TSDB, use a key that genuinely distinguishes entities on both sides or fix instrumentation/relabeling.

### 5.2. ignoring: Exclude Specific Labels from Matching

`ignoring(label_list)` uses all remaining labels as the key. For metadata joins, the workload side has `method`/`code`, while the info side has `team`/`version`/`cluster`; using `ignoring` requires listing all differing labels.

Example valid only when **no other differing labels exist outside the listed ones**:

~~~promql
rate(http_requests_total[5m])
* ignoring (method, code, cluster, team, version)
  group_left (cluster, team)
target_info
~~~

If the info metric later gains a new metadata label absent from `ignoring`, the query will stop matching. For info joins, `on(job,instance)` is usually clearer and easier to maintain.

### 5.3. group_left Indicates the Left Side Is Many

~~~text
Left side:  many HTTP series by method/code for one instance.
Right side: one target_info for that instance.
~~~

`group_left` declares **many-to-one**; it does not allow the right side to have arbitrary duplicate series per key. Every output element must still have a unique label set.

Syntax:

~~~promql
LHS * on (key1, key2) group_left (extra_from_RHS) RHS
~~~

`extra_from_RHS` are labels copied from the **one** side, namely the right side.

### 5.4. group_right When Swapping Sides

With info value=1, multiplication can be reversed:

~~~promql
target_info{job="payment-api"}
* on (job, instance) group_right (cluster, team)
rate(http_requests_total{job="payment-api"}[5m])
~~~

Now the **right** side has multiple series per method/code, so `group_right` is used. `cluster`/`team` labels are copied from the **one** side (left side, `target_info`). Arithmetic output remains the original rate since it multiplies by 1.

Placing the measured metric on the **left** and the info metric on the **right** with `group_left` is usually more readable. Never swap sides for **non-commutative** operators like division or subtraction.

### 5.5. Group Modifiers Do Not Apply to Set Operators

~~~promql
# Filter by presence of info:
rate(http_requests_total[5m])
and on (job, instance) target_info
~~~

~~~promql
# Enrich labels:
rate(http_requests_total[5m])
* on (job, instance) group_left (cluster)
target_info
~~~

`and` preserves **left-hand labels and values**, without copying `cluster` from info. `group_left`/`group_right` belong to arithmetic/comparison operators (and related ones like `atan2`), **not `and`, `or`, `unless`**.

## 6. Minimum Conditions for a Safe Join

| Condition | Reason | Check |
|---|---|---|
| Info metric has value 1 | Preserves quantity on multiplication | Query `target_info` and review metric contract |
| Matching key exists on both sides | Avoids no-match / bad matches | Query both sides independently; compare `job`/`instance` |
| Info side is unique per key | Prevents duplicate-series matching errors | `count by(job,instance)(target_info) > 1` |
| Extra labels exist without conflict | Preserves metadata meaning | Inspect label sets on both sides |
| Metadata is present at T | Avoids silently dropping series post-join | Inspect `target_info`, `up`, timestamps |
| Sub-expressions return instant vectors | Binary operators require instant vectors | `rate(metric[5m])`, not a range vector |
| Counters rated before `sum` | Does not mask counter resets | Check per-series rates |
| Output has unique label sets | Every element remains individually identifiable | Inspect labels/aggregations post-join |

### 6.1. Do Not Multiply Range Vectors Directly

Type error:

~~~promql
http_requests_total[5m]
* on (job, instance) group_left (cluster)
target_info
~~~

`http_requests_total[5m]` is a range vector. Apply a function such as `rate` or `increase`:

~~~promql
increase(http_requests_total[5m])
* on (job, instance) group_left (cluster)
target_info
~~~

Output here is the **estimated request increase over 5 minutes**, not requests/second.

### 6.2. Do Not Use info value=0 to Attach Labels

If a custom info metric reports 0 when a backend is failing, multiplication zeroes out the real measurement on the left. To copy labels while preserving numbers, use an info metric adhering to the value-1 contract or redesign the pattern. Never silently turn a 0 failure flag into 1 and treat the backend as healthy.

## 7. When Matches Are Missing: Data Loss After Joining

In vector-vector multiplication, a left-hand element **that finds no matching info series** is dropped from the result. PromQL does **not** automatically keep it with `cluster="unknown"` or assign 0.

For example, the left side has three rated series:

~~~text
{job="payment-api",instance="a:8080",method="GET"} 120
{job="payment-api",instance="b:8080",method="GET"} 80
{job="payment-api",instance="c:8080",method="GET"} 50
~~~

Yet the info side has only `a` and `b`. The query:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster)
target_info{job="payment-api"}
~~~

returns only **a and b**. Rate `c = 50` **is missing from output**. If you then run `sum by(cluster)`, the total also misses 50 requests/s; do not assume c's cluster has zero traffic.

### 7.1. Finding Series Lacking Metadata

Use the `unless` set operator to find workload elements **without a matching `target_info`**:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
unless on (job, instance)
target_info{job="payment-api"}
~~~

This query **copies no labels**; it simply returns left-side series lacking an info key match.

Count workload series missing metadata:

~~~promql
count(
  rate(http_requests_total{job="payment-api"}[5m])
  unless on (job, instance)
  target_info{job="payment-api"}
)
~~~

Note: `count(...)` on an empty vector should not automatically be interpreted as a 0 gauge in all contexts. And “no rate” can result from missing samples even while the target exists; when auditing full target inventory, check both `up` and `target_info`.

### 7.2. Fallback with or When Retaining Un-Enriched Series Is Truly Needed

You can construct a fallback:

~~~promql
(
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster, team)
    target_info{job="payment-api"}
)
or on (job, instance, method, code)
rate(http_requests_total{job="payment-api"}[5m])
~~~

Under the label contract, enriched results are kept, while series lacking info fall back to raw rates **without `cluster`/`team`**. This assumes HTTP series are uniquely identified by `job, instance, method, code`. If the metric also has `route`, `provider`, or other labels, **update the matching key** so matches remain accurate.

**Do not write `enriched or rate` with default matching.** Because enrichment added `cluster`/`team`, PromQL sees two different label sets and outputs **both versions** of the same sample, causing double-counting.

Another option is keeping the join strict while creating a **separate alert for missing metadata**. When grouping by cluster, a group lacking `cluster` must be understood as incomplete metadata, not a valid cluster.

## 8. When Multiple Info Series Share a Key: Cardinality Errors

### 8.1. Two Series Sharing job/instance

Suppose:

~~~text
target_info{job="payment-api",instance="a:8080",cluster="prod-east",team="payments"} 1
target_info{job="payment-api",instance="a:8080",cluster="prod-east",team="platform"} 1
~~~

Both series have valid TSDB identities because `team` differs, yet under `on(job,instance)` they share the **same key**. The info side is **no longer a “one” side**. The query:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left (team)
target_info
~~~

fails with **multiple matches for labels** or **many-to-many matching not allowed**. Prometheus will not pick the “right” team on its own.

### 8.2. Uniqueness Verification Query

~~~promql
count by (job, instance) (
  target_info{job="payment-api"}
) > 1
~~~

Returns `(job,instance)` pairs having **more than one info series** present at T. If using a different key, match that key:

~~~promql
count by (cluster_id, namespace, pod) (
  demo_pod_info
) > 1
~~~

This is a cardinality diagnostic, **not a fix for duplicated sources**. If each target is scraped via two exporters or two replicas, select the authoritative source, fix discovery, or refine the key—do not sum values of 1 and treat metadata as valid.

### 8.3. max by(job,instance) Does Not Pick the Right Team

~~~promql
max by (job, instance) (target_info)
~~~

With info value=1, this reduces to one series per key, **but strips both `team` and `cluster`**. Adding `team` into `by` keeps both differing-team series present, leaving the matching error unresolved.

`topk(1, target_info)` cannot tell which team is right when all info values equal 1 either. **Clarify the metadata source and validity window** rather than using arithmetic aggregation to pick metadata arbitrarily.

### 8.4. Metadata Changes Cause an “Identity Crisis”

When `team` changes from `payments` to `platform` while `job,instance` stays unchanged, Prometheus sees **two distinct time series**. If the ingestion pipeline does not mark the old series stale cleanly, both can appear simultaneously within a lookback window:

~~~text
T0: target_info{job="payment-api",instance="a:8080",team="payments"} 1
T1: target_info{job="payment-api",instance="a:8080",team="platform"} 1
~~~

At evaluation T after T1, if an instant selector still selects both, traditional joins collide on the key and fail. Prometheus explicitly cited this limitation when introducing the `info()` function.

How to investigate:

1. Query raw `target_info` at exact failure timestamp T.
2. Run `count by(job,instance)(target_info) > 1`.
3. Inspect label transition timestamps, scrape/OTel/remote-write paths, and stale markers.
4. Identify the authoritative metadata source and update collection or key labels.
5. Consider experimental `info()` if deployment requirements are met.

Do not use `last_over_time(target_info[5m])` multiplied into rates to mask errors. It drags expired metadata forward and prolongs duplicate overlap.

## 9. Info Metrics with Values Other Than 1

`target_info`/`*_info` are conventionally gauges equal to 1, but that is a **metric contract**, not a PromQL rule.

Example:

~~~text
demo_service_info{job="payment-api",instance="a:8080",team="payments"} 0
~~~

Multiplying it by `rate(http_requests_total[5m])` turns `a`'s rate into **0**, even though the true rate is positive. An info value of 2 doubles the rate.

### 9.1. Checking Info Values

~~~promql
target_info{job="payment-api"} != 1
~~~

Filters series whose value **is not 1**. An empty result does not prove “all target infos equal 1,” because completely missing series will not appear either. Cross-check against expected target inventory.

### 9.2. group() Can Normalize Samples to 1, If Semantically Valid

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left(team)
group by (job, instance, team) (target_info)
~~~

`group by(job,instance,team)(v)` returns 1 for every specified label group while preserving those labels. For pure metadata info metrics, it can ensure multiplication preserves numeric values. **Do not call `group(target_info)` without `by`**, because ungrouped aggregation collapses all series into one element and loses matching keys. If other descriptive labels are needed, keep them in the `by` list.

**Do not apply mechanically** if a source value of 0 means “backend down”: `group()` turns 0 into 1 and **masks error semantics**. In that case, distinguish status metrics from info metrics.

## 10. Real-World Examples: Node Exporter, Kubernetes, and Custom Metadata

### 10.1. Enriching Node Exporter Hostnames

Suppose Node Exporter provides:

~~~text
node_uname_info{job="node",instance="10.0.5.21:9100",nodename="worker-21",release="6.1.0"} 1
~~~

We want non-idle CPU fraction with `nodename` attached so Grafana displays human-readable hostnames:

~~~promql
(
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
* on (job, instance) group_left (nodename)
node_uname_info{job="node"}
~~~

Explanation:

1. `rate(node_cpu_seconds_total{mode="idle"}[5m])` gets idle CPU-seconds/second per CPU core.
2. `avg by(job,instance)` averages across CPUs on the same node, **keeping the matching key**.
3. `1 - ...` yields the non-idle fraction (between 0 and 1 under normal conditions).
4. Multiplying by `node_uname_info` equal to 1 copies `nodename`.
5. Output has `job`, `instance`, `nodename`, with values still representing non-idle fraction.

This assumes `node_uname_info` exists and `job,instance` matches the CPU series. Inspect collectors and real labels on your Node Exporter; not every exporter environment guarantees `release` or `nodename`.

To display percentages:

~~~promql
100 *
(
  (
    1 -
    avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  )
  * on (job, instance) group_left (nodename)
  node_uname_info{job="node"}
)
~~~

### 10.2. Attaching Node from kube_pod_info to Pod CPU

`kube-state-metrics` typically exports Pod info via `kube_pod_info`. Illustrative example:

~~~text
kube_pod_info{namespace="payments",pod="checkout-abc",node="worker-21",uid="pod-uid-1"} 1
~~~

A container metric from another source may carry `namespace` and `pod` without `node`. Compute per-Pod CPU and enrich:

~~~promql
sum by (namespace, pod) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="payments",
      container!="",
      pod!=""
    }[5m]
  )
)
* on (namespace, pod) group_left (node)
kube_pod_info{namespace="payments"}
~~~

Semantic notes:

- `container_cpu_usage_seconds_total` is a counter; `rate` has units of CPU-seconds/second, representing **equivalent CPU cores**.
- `sum by(namespace,pod)` aggregates containers within the same Pod, keeping the Pod key.
- `on(namespace,pod)` matches **one** `kube_pod_info` for that Pod.
- `group_left(node)` copies the Pod's `node` into the output.
- If multiple clusters share `namespace/pod` names in one TSDB, `namespace,pod` is **insufficient**; both sources need a shared `cluster` label included in the key.

This example illustrates vector matching; exact metrics and label sets depend on cAdvisor, `kube-state-metrics`, discovery, and relabeling versions/configs. When a Pod is renamed or replaced, consider identity changes and metadata appearance/disappearance timing.

### 10.3. Attaching Application Version

A custom exporter:

~~~text
app_release_info{job="checkout",instance="checkout-a:8080",version="2026.12.1",team="payments"} 1
app_release_info{job="checkout",instance="checkout-b:8080",version="2026.12.2",team="payments"} 1
~~~

Analyzing 5xx error rate by version:

~~~promql
sum by (version) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
  * on (job, instance) group_left (version)
  app_release_info{job="checkout"}
)
~~~

This can work in a canary dashboard comparing error rates between two releases. However, **looking only at errors/second** is skewed if traffic differs across versions. For per-version error ratios, join metadata onto **both numerator and denominator** or build recording rules first:

~~~promql
sum by (version) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
  * on (job, instance) group_left (version)
  app_release_info{job="checkout"}
)
/
sum by (version) (
  rate(http_requests_total{job="checkout"}[5m])
  * on (job, instance) group_left (version)
  app_release_info{job="checkout"}
)
~~~

This query can return empty if **no error series exist** or info is missing for an instance. It can also yield `NaN` when the denominator is 0. Check completeness and minimum traffic when using it as an SLO. If `version` changes very frequently, queries and recording rules can generate many series across rollouts.

## 11. OpenTelemetry Context: target_info and Resource Attributes

When Prometheus receives OpenTelemetry data, certain resource attributes can be mapped onto labels of the `target_info` metric. This enables enriching computations with metadata like cluster/region:

~~~promql
rate(http_server_request_duration_seconds_count[2m])
* on (job, instance) group_left (k8s_cluster_name)
target_info
~~~

This pattern is cited in Prometheus's OpenTelemetry guide. Prerequisites: both data sources share identifying labels `job, instance`, and `target_info` has one valid series per key. How `service.name`, `service.instance.id`, and resource attributes map to labels depends on ingest/OTel receiver configuration.

### 11.1. Why Not Copy All Resource Attributes onto Every Metric?

If every resource attribute is added directly to labels of every series:

- Payload bytes and index size grow.
- Series count churns whenever `version`, `pod_uid`, or dynamic labels change.
- Label sets become unstable for recording rules and dashboards.

Keeping certain metadata in `target_info` and enriching on demand is one option. **Not all metadata is harmless**: `team`/`version`/`cluster` can still partition outputs into new groups, creating churn if recording rules persist them or if queries scan broadly.

### 11.2. Choosing Identifying Keys for OTel

For `target_info` in traditional PromQL, use `job`/`instance` when mapped stably. If a service changes instance IDs across restarts, data series may stop matching old metadata; if two collectors emit series with identical identity from different sources, duplicate info records can arise.

Check:

~~~promql
count by (job, instance) (target_info) > 1
~~~

and inspect rate labels:

~~~promql
rate(http_server_request_duration_seconds_count[2m])
~~~

before adding the join.

## 12. The info() Function: Experimental Solution for Label Enrichment

Starting in Prometheus 3.x, the `info()` function simplifies manual info-metric join syntax, though current documentation still marks it as an **experimental feature**. On supporting servers, enable:

~~~text
--enable-feature=promql-experimental-functions
~~~

Example replacing a traditional join:

~~~promql
info(
  rate(http_server_request_duration_seconds_count[2m]),
  {k8s_cluster_name=~".+"}
)
~~~

Here the first argument is the **instant vector** to enrich. The second argument looks like a vector selector but is actually a **data-label selector** using `{...}` syntax to choose matching info series/data labels. With `=~".+"`, the query requires a non-empty cluster label.

Case fetching default data labels:

~~~promql
info(rate(http_server_request_duration_seconds_count[2m]))
~~~

### 12.1. What info() Solves

- Removes the need to manually write `* on(job,instance) group_left(label)` in supported cases.
- Attaches data labels from matching info series onto original samples.
- Mitigates “identity crises” when an info series changes data labels: `info()` can prefer the newer metadata series rather than failing manual joins on key collisions in documented scenarios.

However, **the function itself is experimental**; do not assume every Prometheus/Thanos/Mimir or proxy supports the same syntax or behavior.

### 12.2. Current Limitations of info()

According to current Prometheus docs:

- Defaults to `target_info` as the info metric.
- Supports choosing another info metric via the `__name__` matcher, e.g., `{__name__="build_info"}`.
- **Identifying labels are still assumed to be `job` and `instance`**. It does not auto-discover `namespace,pod` keys to replace `kube_pod_info` joins.
- The data-label selector accepts only label matchers inside `{...}`, **not** an arbitrary instant-vector expression as the second argument.
- Behavior may change or be superseded in future releases.

Example when the source actually emits `build_info` with `job`/`instance`:

~~~promql
info(
  rate(http_requests_total[5m]),
  {__name__="build_info"}
)
~~~

**Do not apply mechanically** if `build_info` only has `version` without compatible `job` and `instance`, or if multiple conflicting metadata sources exist.

### 12.3. When No Matching Info Series Exists

When no data-label selector is passed (or all matchers can match empty strings), `info()` can return **un-enriched original series** if no info matches.

However, if you pass a required condition like:

~~~promql
info(
  rate(http_server_request_duration_seconds_count[2m]),
  {k8s_cluster_name=~".+"}
)
~~~

then series lacking a qualifying info match **can be dropped** at that timestamp. This mirrors the data-loss concern of manual joins: choose between **requiring metadata** and **keeping un-enriched measurements** based on operational goals.

### 12.4. When to Use group_left vs. info()?

| Criterion | `* on(...) group_left(...)` | `info()` |
|---|---|---|
| Stability / ubiquity | Standard PromQL mechanism | Experimental, requires feature flag |
| Choosing matching key | Any labels present on both sides | Currently centered on `job,instance` |
| Info metric | Any metric with valid value and labels | Defaults to `target_info`; limited name selection |
| Selecting extra labels | Listed in `group_left(...)` | Data-label selector or default data labels |
| Behavior on info label change | Can duplicate within lookback | Prefers newer series where supported |
| Missing metadata | Unmatched elements dropped by default | Kept or dropped depending on matchers |
| PromQL backend compatibility | Broadly supported | Depends on server/version/flag |

**Practical recommendation:** master `group_left` because it teaches vector matching fundamentals directly. For OTel and `target_info`, test `info()` in staging if supported by your backend; measure both correctness and query cost before putting it into production recording/alerting rules.

## 13. Verification Workflow for a Metadata Join

A join query easily “runs without error yet gives wrong answers” unless each branch is checked. The workflow below distinguishes **selector errors**, **time series identity errors**, **cardinality errors**, and **semantic errors**.

### 13.1. Step 1 — Verify Base Data

~~~promql
http_requests_total{job="payment-api"}
~~~

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
~~~

Check sample presence, real labels, and post-rate units. If `rate()` is empty, inspect scrape interval, missing samples, and counter resets; do not debug the join when **the left side has no data**.

### 13.2. Step 2 — Verify Metadata

~~~promql
target_info{job="payment-api"}
~~~

Inspect `job`, `instance`, and labels to copy. Never guess from metric names: `target_info` might be absent because the OTel receiver isn't exporting it, the collector isn't scraped, or labels differ.

Check value=1:

~~~promql
target_info{job="payment-api"} != 1
~~~

Check uniqueness:

~~~promql
count by (job, instance) (
  target_info{job="payment-api"}
) > 1
~~~

If the uniqueness query returns series, fix metadata/discovery or the matching key before proceeding.

### 13.3. Step 3 — Find Unmatched Elements

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
unless on (job, instance)
target_info{job="payment-api"}
~~~

Any returned series lack an info match. Causes include stale info series, differing relabeling on `instance`, or a newly started target lacking info.

Never use `count(rate(...))` alone to conclude “100% enriched.” Check **both before/after series counts and label sets**, since grouping by cluster can hide unmatched instances.

### 13.4. Step 4 — Test Simple Join Before Summing

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
* on (job, instance) group_left (cluster)
target_info{job="payment-api"}
~~~

Run in the Prometheus expression browser in **Table** mode to inspect label sets. Only after confirming every series retains its exact rate and gains `cluster` should you wrap it in `sum by(cluster)`.

### 13.5. Step 5 — Compare Counts and Totals Before/After

If the contract is **unique info, info value=1, and every workload series matches**, total rate before and after the join must match:

~~~promql
sum(
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

~~~promql
sum(
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster)
  target_info{job="payment-api"}
)
~~~

If the two totals differ, check info values, unmatched series, and distinguishing labels. Equal totals **are not enough** to prove `cluster`/`team` are right: mislabeling targets can preserve the total while skewing per-cluster breakdowns.

To inspect series count after the join:

~~~promql
count(
  rate(http_requests_total{job="payment-api"}[5m])
  * on (job, instance) group_left (cluster)
  target_info{job="payment-api"}
)
~~~

### 13.6. API Check at Exact Timestamp T

~~~bash
curl -G -fsS \
  --data-urlencode 'query=target_info{job="payment-api"}' \
  --data-urlencode 'time=2026-12-06T12:00:00Z' \
  http://localhost:9090/api/v1/query
~~~

Test each join expression at the **exact same T**. Timestamps are illustrative and do not guarantee historical data exists in your Prometheus. Check `status`, `data.result`, `warnings`, and `infos` in responses when present.

When local Prometheus and a remote query system disagree, check backend/query versions, external labels, federation, and deduplication. Label sets in the two systems may **differ**, changing matching keys.

### 13.7. Validate Config and Rules

~~~bash
promtool check config prometheus.yml
promtool check rules payment-metadata.rules.yml
~~~

Both commands verify **syntax/configuration** for your `promtool` version only. They do not verify info value=1, uniqueness, fresh metadata, or valid alert routing. Run queries on real data or write corresponding unit tests for recording/alerting rules.

## 14. Recording Rules: Persisting Enriched Results

A dashboard with multiple panels reusing `rate()*target_info` repeats the join multiple times. Recording rules create new series with more stable names and labels while reducing repeated work in Grafana queries.

Example:

~~~yaml
groups:
  - name: payment-metadata
    interval: 30s
    rules:
      - record: job_cluster:http_requests:rate5m
        expr: |
          sum by (job, cluster, team) (
            rate(http_requests_total{job="payment-api"}[5m])
            * on (job, instance) group_left (cluster, team)
            target_info{job="payment-api"}
          )

      - record: job_cluster:http_errors:rate5m
        expr: |
          sum by (job, cluster, team) (
            rate(
              http_requests_total{
                job="payment-api",
                code=~"5.."
              }[5m]
            )
            * on (job, instance) group_left (cluster, team)
            target_info{job="payment-api"}
          )
~~~

Once rules load cleanly, dashboards can query:

~~~promql
job_cluster:http_errors:rate5m
/
job_cluster:http_requests:rate5m
~~~

Both recorded metrics share `job,cluster,team`, so division matches when corresponding elements exist on both sides.

**Limitations:** if a service emits no 5xx counter until its first error, the numerator may be **absent** rather than 0. If the denominator is 0, division yields `NaN`. When using this as an SLO ratio, handle those cases per your metric contract and minimum traffic rules.

### 14.1. Should version Be Included in Recording Rules?

Including `version` in `sum by(...)` creates a **new recording rule time series** on every deployment. A short-lived canary dashboard might need that, but for long-retention series, cost and churn increase.

Retain only metadata labels genuinely used in queries/alerts. If dashboards only need `team`/`cluster`, do not add `version` out of habit.

### 14.2. Beware Output Series Changing When Metadata Changes

If an instance's `team` changes between rule evaluations, the recording rule switches from the old label set to the new label set. This starts a new series over time, causing panel gaps or changing alert identities.

Review:

- Is the metadata stable enough for rule recording?
- Should team/version changes alter series identity?
- Should Grafana join dynamically at view time instead of persisting enriched series?
- Does collection properly emit stale markers for old info series?

Recording rules do not make uniqueness errors vanish; if the join expression fails, the rule also fails to emit valid results.

## 15. Alerting and Grafana: Info Labels Affect Routing

### 15.1. Alerting by Team After Enrichment

~~~yaml
groups:
  - name: payment-metadata-alerts
    interval: 30s
    rules:
      - alert: Payment5xxRateHighByTeam
        expr: |
          sum by (team, cluster) (
            rate(
              http_requests_total{
                job="payment-api",
                code=~"5.."
              }[5m]
            )
            * on (job, instance) group_left (team, cluster)
            target_info{job="payment-api"}
          ) > 2
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High 5xx rate in {{ $labels.cluster }} / {{ $labels.team }}"
~~~

This alerts on **HTTP 5xx errors/second**, not error percentage (which needs a traffic denominator). Alertmanager can route on `team` to the owning group if routing rules are configured.

**Risk:** if `target_info` disappears or duplicates, the join loses series or errors; the alert may **stop firing** right when the system has issues. Maintain a separate alert monitoring metadata completeness alongside workload alerts.

### 15.2. Alert When Info Is Missing for Scraped Targets

For example, when `up` and `target_info` share **the same `job,instance`**:

~~~yaml
      - alert: PaymentTargetInfoMissing
        expr: |
          (up{job="payment-api"} == 1)
          unless on (job, instance)
          target_info{job="payment-api"}
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Missing target_info for {{ $labels.instance }}"
~~~

This rule applies only when `up{job="payment-api"}` accurately reflects targets expected to emit `target_info`. In OTel deployments, `target_info` may arrive via a different pipeline than `up`, so check your collector model and choose an appropriate inventory source.

### 15.3. Alert on Duplicate Info Keys

~~~yaml
      - alert: PaymentTargetInfoDuplicate
        expr: |
          count by (job, instance) (
            target_info{job="payment-api"}
          ) > 1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Duplicate target_info key for {{ $labels.instance }}"
~~~

Pairing this with the **missing info** alert covers both sides of the failure mode: absent metadata and metadata with multiple indistinguishable records per key.

### 15.4. Grafana Dashboards

| Panel | Query | Interpretation |
|---|---|---|
| Total req/s by cluster | `sum by(cluster)(rate(http_requests_total[5m]) * on(job,instance) group_left(cluster) target_info)` | Includes only series with matching metadata |
| HTTP errors/s by team | `sum by(team)(rate(http_requests_total{code=~"5.."}[5m]) * on(job,instance) group_left(team) target_info)` | Used for operational ownership |
| Duplicate info keys | `count by(job,instance)(target_info)>1` | Join cardinality error |
| Un-enriched rates | `rate(http_requests_total[5m]) unless on(job,instance) target_info` | Workload data missing info |
| Raw metadata | `target_info` | Inspect current labels and values |
| Scrape health | `up` | Helps distinguish missing info from scrape failures |

When configuring Grafana template variables for `cluster`/`team`, remember that if those labels **only appear after the join**, filtering the raw source `http_requests_total{cluster="..."}` will match nothing. Filter by `cluster` on the **info side** or on the enriched/recorded result rather than assuming the raw counter carries it.

## 16. Advanced Limitations: Sample Types, Missing Data, and Query Cost

### 16.1. Multiplying Native Histograms

If the left side is a **native histogram sample** (e.g., `rate(http_request_duration_seconds[5m])` on a histogram counter), multiplying by a **float value 1** info metric on the right preserves the histogram structure while adding labels:

~~~promql
rate(http_request_duration_seconds[5m])
* on (job, instance) group_left(cluster)
target_info
~~~

Use this only when both sides have compatible sample types and you want to preserve histograms. PromQL arithmetic has special histogram rules:

- Histogram **multiplied by float 1** preserves arithmetic and bucket populations.
- Certain other float/histogram operations are **invalid**; elements may be dropped with info/warn annotations.
- To compute p95 for **native histograms**, enrich the histogram-rate first and then pass to `histogram_quantile` with proper aggregation; never turn it into arbitrary division/multiplication that breaks semantics.

Example:

~~~promql
histogram_quantile(
  0.95,
  sum by (cluster) (
    rate(http_request_duration_seconds[5m])
    * on (job, instance) group_left(cluster)
    target_info
  )
)
~~~

This pattern applies to **native histograms**. For **classic histograms**, keep `le` when aggregating buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (cluster, le) (
    rate(http_request_duration_seconds_bucket[5m])
    * on (job, instance) group_left(cluster)
    target_info
  )
)
~~~

If `le` is dropped before `histogram_quantile()`, classic bucket quantiles cannot be calculated properly.

### 16.2. Fill Modifiers Do Not Fabricate Missing Metadata

Some Prometheus versions offer **experimental fill modifiers** for binary operators under `--enable-feature=promql-binop-fill-modifiers`. They can substitute default numeric values in certain unmatched cases, but **cannot invent `cluster` or `team` from a non-existent info series**.

Conceptual example:

~~~promql
rate(http_requests_total[5m])
* on (job, instance) group_left(cluster)
  fill_right(1)
target_info
~~~

Where supported, filling the info side can **retain the numeric value** of an unmatched element by multiplying by 1. However, that element **has no `cluster` to copy**, so it does not replace missing metadata. These modifiers also have constraints with native histograms and versions. **Do not use in production without checking parser/semantics on your target backend.**

If that complexity isn't needed, keeping a separate missing-info alert and displaying raw un-enriched data on another panel is easier to reason about.

### 16.3. Performance and Cardinality

Joins consume CPU/RAM proportional to series counts on both sides and matching-key cardinality:

- `rate(http_requests_total[5m])` can produce tens of thousands of series across instance/method/code/route.
- `target_info` may have very few series, yet duplicate keys cause query errors.
- Copying `version`/`pod_uid`/`deployment_hash` into outputs generates many label sets and **churn in recording rules**.
- Post-join `sum by(...)` reduces output elements, but does not eliminate scanning pre-join series.
- When only per-target totals are needed, `sum by(job,instance)(rate(...))` before joining while **keeping the key labels** reduces matching work.

Query-time joins **do not add metadata labels to raw series in TSDB**. However, recording rules persisting enriched results create **new series** and consume extra storage. Do not join “to save cardinality” if you immediately persist just as many expanded-label series.

### 16.4. Comparison with Adding Labels at Ingestion

There are two approaches to the same requirement:

| Property | Attach labels at scrape/ingest | Enrich at query time |
|---|---|---|
| Labels present on all queries | Yes, if configured properly | Only in queries/rules performing the join |
| Label cost on raw TSDB | Can increase | Does not alter raw metric label sets |
| PromQL complexity | Lower | Higher; must manage matching |
| When metadata changes | Raw series can change identity/churn | Info series and output/rules can change identity |
| When info metric fails | Raw metrics may keep old labels per pipeline | Joins can lose data or error |
| Managing stable team/cluster | Often suitable | Suitable when only some queries need them |
| Per-use-case metadata flexibility | Less flexible | Pick exact labels to enrich per query |

For stable labels always required for ownership or urgent alert routing, **attaching labels at the source/target relabeling** is generally less risky than relying on alert-time joins. For labels used only in analysis, query-time joins make sense.

## 17. Common Error Troubleshooting Table

| Symptom | Possible cause | Check / Fix |
|---|---|---|
| Join query returns **empty vector** | `job/instance` mismatch, absent metadata, or empty rate | Query both sides separately; `unless on(...)`; check `up` |
| Query errors **many-to-many** | More than one info series per key | `count by(job,instance)(target_info)>1`, fix source/key |
| Query runs yet lacks `team` | Forgot `group_left(team)` or info lacks `team` | Inspect info labels, add exact name to group list |
| Wrong `cluster` attached | Key not unique across clusters/tenants | Add shared identifier to both sides |
| Rate changes after join | Info value != 1 or bad post-join aggregation | Inspect raw info values; compare before/after totals |
| Per-instance CPU fails to enrich | `sum by(...)` stripped `job/instance` too early | Retain keys in sub-expression before join |
| Join errors for minutes on new release | Old and new info overlap due to staleness | Inspect raw info and transition times; consider `info()` |
| `info()` says unknown function | Flag disabled or unsupported backend | Check version and feature flags; use standard join |
| `info(v,{team=~".+"})` drops series | Matcher requires non-empty `team`, info lacks it | Check metadata values and requirement semantics |
| Alert stops firing after join | Info lost/errored, filtering out workload vector | Alert on missing info; monitor raw metrics independently |
| Recording rule series spike post-deploy | New `version`/deployment label enters output | Limit long-term persisted labels; watch TSDB head series |
| Wrong classic histogram p95 | `le` dropped inside `sum by` | Keep `le` when calling `histogram_quantile` |
| `and` filters without adding labels | Confused set matching with arithmetic join | Use `* on(...) group_left(...)` with info value 1 |
| `or` emits two copies of same rate | Label sets differ due to enriched metadata | Specify matching on original labels or design proper fallback |
| Join returns more series than expected | Info has new labels, sample type, or bad filter/match | Compare labels/counters at T and pre/post cardinality |
| Grafana `cluster` variable fails to filter raw metric | `cluster` exists only on info side | Filter metadata/enriched vector or use recording rule |
| Label conflict between workload/info | Descriptive label already exists with different value | Pick authoritative source, normalize labels pre-query |
| Remote backend differs from local Prometheus | Inconsistent external labels/federation/dedup | Check labels on the exact datasource and timestamp |

### 17.1. Quick Investigation Workflow for a Join Query

1. **Inspect raw workload.** Query `rate(metric[5m])`; note labels and series count.
2. **Inspect raw info.** Query `target_info` or `kube_pod_info`; verify value=1 and metadata.
3. **Check the key.** Ensure `on(...)` reflects true identity, not just coincidentally shared label names.
4. **Check uniqueness.** Run `count by(keys)(info_metric)>1`.
5. **Check unmatched.** Run `workload unless on(keys) info_metric`.
6. **Test un-aggregated join.** Inspect each label set in Table view.
7. **Compare totals.** Multiplying by info=1 must preserve total rate across matched series.
8. **Only then add aggregation/alerts.** Check server version, post-join labels, and routing config.
9. **Test at exact T.** Use API `time=...` to reproduce metadata transition errors.
10. **Evaluate cost.** If queries are slow, pre-aggregate before joining while keeping keys.

## 18. Practice Exercises with Answers

### Exercise A — Compute Two-to-One Join Output

Given vector A:

~~~text
{job="api",instance="a",method="GET"} 30
{job="api",instance="a",method="POST"} 5
{job="api",instance="b",method="GET"} 20
~~~

Info:

~~~text
target_info{job="api",instance="a",team="platform"} 1
target_info{job="api",instance="b",team="payments"} 1
~~~

With:

~~~promql
A * on (job, instance) group_left (team) target_info
~~~

**Answer:** With `A` denoting an **intermediate vector** rather than a built-in PromQL variable, the output contains three series with unchanged values **30, 5, 20**. Both series for instance `a` carry `team="platform"`, and `b` carries `team="payments"`. In real queries, replace `A` with a valid instant-vector expression.

### Exercise B — group_left Without a Label List

If you write `group_left` without `(team)`, is the `team` label copied?

**Answer:** No. The modifier permits many-to-one matching; to copy descriptive labels from the one side, specify `group_left(team)`. Matching labels like `job`/`instance` can still remain in output per operator rules.

### Exercise C — Two Info Series Sharing a Key

Info has:

~~~text
target_info{job="api",instance="a",team="old"} 1
target_info{job="api",instance="a",team="new"} 1
~~~

**Answer:** Joining with `on(job,instance) group_left(team)` cannot pick one unique info and fails with multiple matches/many-to-many. Check `count by(job,instance)(target_info)>1` and fix the source/staleness; do not solve with `sum(target_info)`.

### Exercise D — Metadata Absent for One Instance

Rates are a=10, b=20. `target_info` has only `a` with value 1. What does joining and then calling `sum` return?

**Answer:** **10**, because `b` has no match and is dropped. It is not put into an `unknown` group or treated as 0. Check unmatched series and fix missing metadata.

### Exercise E — Why Is the Key Lost After Aggregation?

~~~promql
sum by (job) (rate(http_requests_total[5m]))
* on (job, instance) group_left(team)
target_info
~~~

**Answer:** `sum by(job)` stripped `instance`. There is no key left to join per target. Keep `job,instance` until after enrichment, then aggregate by team/job.

### Exercise F — Choosing group_right vs. group_left

Left is `target_info` (one series per instance), right is `rate(http_requests_total[5m])` (many methods/codes per instance). You want to copy `cluster` from info onto rate.

**Answer:** Use `target_info * on(job,instance) group_right(cluster) rate(...)`. However, the more common and readable form swaps both sides to `rate(...) * on(job,instance) group_left(cluster) target_info`.

### Exercise G — Analyzing an Info Metric with value=0

An instance's rate is 40 req/s. Its info has `team="payments"` with value 0. What is the result after multiplication?

**Answer:** **0**, not 40. Multiplication uses the **sample value** of info, not only its labels. Never treat a 0-valued status metric as a value-1 info metric if measurements must be preserved.

### Exercise H — Pod Keys Across Multiple Clusters

Two clusters both have `namespace="default",pod="web-0"`. If you use `on(namespace,pod)` to enrich node names from `kube_pod_info`, what happens?

**Answer:** Two info series collide on the matching key, causing uniqueness errors or bad matches. Carry `cluster` **on both sides** and use `on(cluster,namespace,pod)`, or ensure the queried data belongs to a single cluster.

### Exercise I — Experimental info()

Distinguish:

~~~promql
info(rate(http_requests_total[5m]))
~~~

and:

~~~promql
info(rate(http_requests_total[5m]), {team=~".+"})
~~~

**Answer:** `info()` is an experimental function requiring a flag. The first form can keep original series if no info matches; the second **requires non-empty `team`**, so series lacking matching info can be dropped. Verify server/backend support.

### Exercise J — Is sum by(cluster) Right?

Rates: a=100, b=50, c=40. Info: a and b are `east`; c is `west`, all equal to 1. What does `sum by(cluster)(rate * on(...) group_left(cluster) info)` return?

**Answer:** `east=150` and `west=40`. If `c` lacks info, `west` **has no series** from the join, not 0. Check metadata coverage before trusting the dashboard.

### Exercise K — Where Can Counting 5xx Errors by Team Go Wrong?

A service has 1 instance serving 10,000 requests but does not create a `code=500` series before its first error. The error ratio numerator uses `rate(metric{code=~"5.."}[5m])` joined with info. Why is the result empty while the service is active?

**Answer:** The 5xx selector **has no series yet**, so rate and join produce no elements. This is neither a join bug nor proof of a 0% error ratio. Design metric contracts that emit zero series, or use conditional fallbacks anchored on total traffic/metadata while monitoring scraping and missing data separately.

### Exercise L — Why Did the Team Alert Change Identity?

An alert had `team="payments"` in its output labels. After an ownership change, the info metric switched to `team="platform"` and the rule kept evaluating.

**Answer:** The alert's label set changed; Alertmanager treats it as a **different alert identity** and routing changes. Have a metadata/ownership transition process and consider label stability to prevent churn and confusing notifications.

## 19. Checklist Before Shipping Metadata Joins to Production

- [ ] Clearly defined the goal: which **descriptive labels** to copy and for which dashboards/alerts.
- [ ] Info metric exists in the real datasource with documented **HELP/TYPE/value contract**.
- [ ] Info value is strictly **1** when multiplying to preserve measurements.
- [ ] Both sides are **instant vectors**; never multiply a range vector directly.
- [ ] Labels in `on(...)` are true identity keys, present and consistent on both sides.
- [ ] Info side is **unique per matching key**; verified with `count by(keys)(info)>1`.
- [ ] `group_left`/`group_right` matches the many-side direction; extra labels come from the **one side**.
- [ ] Labels listed in `group_left(...)` actually exist on the info metric.
- [ ] Avoided confusing `and`/`or` with metadata-enriching multiplication.
- [ ] Compared rate counts/totals before and after the join and checked unmatched series with `unless`.
- [ ] Counters are `rate()`d individually before `sum()` to preserve reset semantics.
- [ ] Did not aggregate away `job,instance` or Pod keys before the join step.
- [ ] Across multi-cluster/multi-tenant setups, the matching key prevents cross-cluster collisions/mixups.
- [ ] Evaluated metadata changes and stale-marker behavior to avoid identity crises.
- [ ] Handled **missing info** so critical data is not silently dropped.
- [ ] Avoided pulling dynamic/high-cardinality labels into recording rules unnecessarily.
- [ ] For native histograms, verified sample types, and kept `le` in classic histogram aggregations.
- [ ] If using `info()`, verified feature flag, version, and current `job/instance` limits.
- [ ] Not expecting experimental fill modifiers to invent `cluster`/`team` when info series are absent.
- [ ] Evaluated how metadata changes or loss affect Alertmanager routing.
- [ ] Verified via API, `promtool check rules`, and live data at the **exact same T**.
- [ ] Assessed matching cost, series count, and recording-rule churn before wide rollout.

**Key takeaway:** To “add labels from an info metric,” the canonical pattern is `computed_metric * on(identity_key) group_left(descriptive_labels) info_metric`. Values are preserved only when info equals 1; labels are attached only when a **unique info match exists**, and any aggregation must preserve the key until after the join. `info()` can simplify syntax where supported, but be mindful of experimental limits and missing-data risks.

## References

1. [Prometheus — Querying operators: vector matching, group_left, group_right, and uniqueness](https://prometheus.io/docs/prometheus/latest/querying/operators/)
2. [Prometheus — Querying functions: info(), group(), and label functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
3. [Prometheus — Using Prometheus as an OpenTelemetry backend: target_info and resource attributes](https://prometheus.io/docs/guides/opentelemetry/)
4. [Prometheus — Introducing the Experimental info() Function](https://prometheus.io/blog/2025/12/16/introducing-info-function/)
5. [Prometheus — Querying basics: vector selectors, time, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
6. [Prometheus — Data model: metric and label identity](https://prometheus.io/docs/concepts/data_model/)
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus — HTTP API: query, warnings, and infos](https://prometheus.io/docs/prometheus/latest/querying/api/)
10. [Prometheus — Promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)
