# Vector Matching Errors, Lost Labels, and Wrong Ratios from Improper Aggregation

A Prometheus operations team notices their dashboard reporting a 30% HTTP error rate, while access logs estimate only 14%. Adding a `team` label from `service_info` causes PromQL to error with `many-to-many matching not allowed`. Wrapping it in `sum` strips `namespace`, blending two environments together. Finally, `rate(sum(counter))` triggers a traffic spike the moment one Pod restarts.

These three symptoms often co-occur yet are **distinct bugs**: **vector matching** pairs elements by labelset, **aggregation** controls which label dimensions survive, and **Counter/rate semantics** determine per-series calculations prior to aggregation. Patching one symptom with `group_left` or indiscriminate `sum` introduces statistical errors, hides data, or breaks drill-down.

This lesson belongs to the **Troubleshooting** chapter of module `OBSERVABILITY_METRICS_PROMETHEUS` — operating Prometheus across the time-series model, scrape/discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. Its focus is **diagnosing and fixing vector matching errors, lost labels, and wrong ratios after aggregation** using verifiable sub-queries rather than "throw `on()` at it until it runs."

**Principle:** before any binary operation between two vectors, answer: **which series exist on each side, what is the join key, is that key unique on the required one-side, which labels must remain in the result, and along which dimensions can this quantity validly be summed or averaged?** For Counters, evaluate `rate` before `sum` to handle per-series resets; for ratios, sum **numerator and denominator over the exact same scope** before dividing.

## 1. Learning Objectives

After this lesson, you can:

1. Explain instant vectors, labelsets, series identity, and PromQL's default **one-to-one** binary matching rule.
2. Distinguish `on(...)` from `ignoring(...)` when matching labels.
3. Use `group_left` or `group_right` only when you have verified the **many** side and **one** side.
4. Diagnose `many-to-many matching not allowed`, `duplicate series for match group`, and joins returning zero series.
5. Explain how arithmetic operators, `sum by`/`sum without`, `on`, and `bool` preserve or drop labels and metric names differently.
6. Use `count by(...)` and `count without(...)` to verify join-key uniqueness.
7. Build error-rate/SLO ratios using **ratio of sums** rather than blindly averaging pod/service ratios (`avg`).
8. Understand traffic weighting when combining ratios without losing `environment, cluster, namespace, service`.
9. Avoid miscalculation from status-code selectors, zero denominators, No Data, stale series, or mismatched labels.
10. Compute Counter rates accurately across independent replica resets, including histogram buckets.
11. Write recording/alerting rules with explicit label contracts, tested via `promtool` and HTTP API queries.
12. Establish diagnostic runbooks, pre/post-deploy checks, and bounds of Grafana/remote-query aggregations.

## 2. Three-Layer Inspection Diagram

```mermaid
flowchart LR
    RAW["Raw series: metric name + labels + samples"]
    RATE["Rate/increase per Counter series"]
    AGG["Aggregation by/without: retain required dimensions"]
    MATCH["Vector matching: on/ignoring, cardinality"]
    RESULT["Result labels + values"]
    RAW --> RATE --> AGG --> MATCH --> RESULT
    RAW -->|"Gauges/metadata skip rate"| AGG
```

Service-level HTTP error ratio example:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Flow:

1. Select required Counter series from TSDB.
2. `rate(...[5m])` handles resets **per individual series**.
3. `sum by` produces numerator/denominator sharing **identical keys `cluster,namespace,service`**.
4. `/` matches one-to-one on remaining labels and returns a **unitless** ratio.

**Never add `group_left` without a genuine many-to-one need.** Above, both sides were aggregated to **one series per label group**, so default matching suffices.

## 3. Identifying a Vector and Its Labels

Suppose a point-in-time query returns:

```text
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"} 9000
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="500"} 100
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="200"} 800
http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="500"} 200
```

These are **four separate time series** because `pod`/`status` differ; each is an instant-vector element. In `a / b`, Prometheus does **not** guess both sides refer to the same service unless their **matching labels** align.

### 3.1. Join Keys Are Not Just Metric Names

In default vector matching, elements pair by **label set and label values** (not sample values), normally ignoring metric names when pairing two differently named metrics under arithmetic rules. Extra labels like `pod,instance,method,status,le,container,job` can prevent two series from **matching**.

### 3.2. Missing Label Differs from Explicit Label Value

One series with `namespace="shop"` and another omitting `namespace` do **not share the same labelset** under default matching. Under `on(namespace)`, multiple series missing `namespace` collapse onto the same empty key, risking match collisions or wrong-scope joins. Avoid `on(service)` when service names repeat across namespaces/clusters without explicit justification.

### 3.3. Labels Are Part of Correctness

Dropping `cluster` during aggregation may make a dashboard look tidier with fewer lines while silently **merging production and staging data**. Preserving proper labels is not cosmetic; it governs denominators, scope, ownership, and alert routing.

## 4. Default Vector-Vector Arithmetic Is One-to-One

Given two vectors:

```text
A: request_errors{service="checkout",method="GET"}  2
A: request_errors{service="checkout",method="POST"} 3

B: request_total{service="checkout",method="GET"}   100
B: request_total{service="checkout",method="POST"}  150
```

Query:

```promql
request_errors / request_total
```

Metric names differ yet labelsets match one-to-one, so arithmetic produces:

```text
{service="checkout",method="GET"}  0.02
{service="checkout",method="POST"} 0.02
```

These are **two per-method ratios**, not the service-wide ratio. Adding `status` on the errors side can make default matching return an **empty vector**, even though both left and right samples exist.

### 4.1. No Match → Element Dropped

PromQL vector-vector arithmetic **does not emit NULL/NaN/0 by default** for unpaired elements; it **drops unmatched elements**. Grafana "No data" often means two sides have mismatched labels rather than missing exporter data.

### 4.2. Matching Errors vs Empty Results

| Symptom | Typical meaning |
|---|---|
| Query returns empty vector | No matching label pairs exist |
| Error: duplicate series on one side | Join key is not unique on the required one-side |
| Error: many-to-many | Both sides hold multiple elements per key, disallowed for arithmetic |
| Query runs but output drops labels | Aggregation or matching stripped dimensions |
| Query returns `NaN`/`+Inf` | Division by zero or special float values |

**Inspect HTTP API `status/error/warnings/infos` rather than lumping every blank Grafana chart under one cause.**

## 5. `on(...)`: Match Strictly on Listed Labels

`on(namespace,service)` requires **exact equality** on `namespace` and `service`, ignoring other labels when evaluating join equality.

```promql
method:http_errors:rate5m
  / on (namespace, service, method)
method:http_requests:rate5m
```

Here `namespace,service,method` form the join key. Still, if LHS carries multiple `status` series per key while RHS carries one, decide whether to **aggregate status first** or apply a semantically valid group modifier.

### 5.1. When Is `on` Dangerous?

```promql
rate(http_requests_total{status=~"5.."}[5m])
/
on (service)
rate(http_requests_total[5m])
```

With multiple pods or status codes per service, **both sides hold multiple series per `service`**; the query fails with many-to-many. If one side happens to hold a single series, the query silently runs and **joins across pods/namespaces**, producing misleading numbers.

### 5.2. Use Properly Scoped Keys

If service `checkout` exists in both `prod-us/shop` and `staging-us/shop`, `on(service)` is **too narrow** for tenancy. Prefer `on(cluster,namespace,service)` when those dimensions define your data contract. If one metric omits `namespace`, normalize it at ingress/recording rules or via trusted identity mapping rather than dropping labels to make a query return lines.

## 6. `ignoring(...)`: Match on All Labels Except Listed Ones

`ignoring(status)` means **exclude `status` from the matching key**, comparing all remaining labels. For example, when **already filtered to status 500** and RHS has no `status`:

```promql
method_status:http_errors:rate5m{status="500"}
/
ignoring(status)
method:http_requests:rate5m
```

If LHS has just one status series per `method` and identical remaining labels, one-to-one succeeds. If LHS contains both 500 and 503 per method, `ignoring(status)` puts two elements on the same key → aggregate statuses or use valid many-to-one matching.

### 6.1. Comparing `on` vs `ignoring`

| Usage | Matching key | Characteristics |
|---|---|---|
| Default | Exact full labelsets | Easily returns empty when one side adds a label |
| `on(service)` | Strictly `service` | Easily drops critical `cluster`/`namespace` boundaries |
| `on(cluster,namespace,service)` | Three named labels | Locks down scope contract |
| `ignoring(status)` | All labels **except status** | Continues enforcing all non-excluded dimensions |
| `ignoring(pod,instance,status)` | Remaining labels | Can create non-unique keys after excluding too much |

**`ignoring` does not erase excluded labels from source series.** It alters only the **matching key**; output labels depend on the operator/grouping. Never think of `ignoring` as stripping labels from TSDB.

## 7. `group_left`: Multiple Left Elements Per Key

When LHS has multiple `method,status` rows while RHS holds one total per `method`, many-to-one division can be valid:

```promql
method_status:http_errors:rate5m
/
on (namespace, service, method)
group_left
method:http_requests:rate5m
```

Condition: RHS **must have exactly one series** per `namespace,service,method`. Output retains the left (many-side) series, keeping `status` per PromQL rules; note this gives **per-status/method ratios**, not total service 5xx ratio.

### 7.1. Why Not Slap `group_left` on Every Division?

`group_left` asserts "the right side has cardinality one"; it **does not create uniqueness on the right**. If RHS holds two series from differing `region` or `instance` labels omitted from the key, Prometheus still raises duplicate-series/many-to-many errors. Fix the **join key and granularity** rather than randomly flipping `group_left` to `group_right`.

### 7.2. Where Do Labels in `group_left(label)` Come From?

`group_left(team)` copies the `team` label **from the one-side (RHS)** onto matching many-side results:

```promql
(
  sum by (cluster, namespace, service, pod) (
    rate(http_requests_total[5m])
  )
)
* on (cluster, namespace, service)
  group_left(team)
  service_info
```

This requires metadata `service_info` to hold **one unique series per `cluster/namespace/service`**, valued at 1. Multiple `service_info` rows per key violate many-to-one assumptions.

### 7.3. When `team` Is Missing on RHS

`group_left(team)` does not invent a `team` value. If an RHS series lacks that label, the output lacks it too. Audit metadata/canonical mappings rather than expecting group modifiers to act like `label_replace`.

## 8. `group_right`: Right Side Is the Many Side

Swapping vector order requires `group_right`:

```promql
service_info
* on (cluster, namespace, service)
  group_right(team)
sum by (cluster, namespace, service, pod) (
  rate(http_requests_total[5m])
)
```

**Valid only when** `service_info` is the unique one-side valued at 1: `group_right(team)` copies `team` from the one-side (LHS) onto the many-side (RHS). If metadata value is not 1, multiplication skews rates. In practice, **`traffic * on(...) group_left(team) service_info`** reads much more cleanly.

### 8.1. Never Flip Division Order Arbitrarily

`errors / total` is not `total / errors`. Swapping operands just to switch to `group_right` **changes the physical quantity**. Fix the mathematical formula first, then choose the cardinality modifier; for multiplying by 1-valued metadata, math commutes though output labels can still differ.

### 8.2. Output Uniqueness Requirement

PromQL requires every result series to hold a **unique labelset**. Even when each input matches cleanly, a join errors if dropping labels would produce two result series sharing identical labelsets. When errors strike, verify uniqueness of both matching keys and result labelsets—not merely raw series counts.

## 9. Properly Reading "many-to-many matching not allowed"

Metadata example:

```text
service_info{cluster="prod",namespace="shop",service="checkout",pod="a",team="payments"} 1
service_info{cluster="prod",namespace="shop",service="checkout",pod="b",team="payments"} 1

http_request_rate{cluster="prod",namespace="shop",service="checkout",pod="a"} 10
http_request_rate{cluster="prod",namespace="shop",service="checkout",pod="b"} 20
```

Trying:

```promql
http_request_rate
* on (cluster, namespace, service)
  group_left(team)
service_info
```

For matching key `cluster=prod,namespace=shop,service=checkout`, both sides contain **two series**. `group_left` forbids 2 RHS series per key; the join becomes many-to-many and is rejected.

### 9.1. Fix A: Metadata Is Uniform Across All Pods

If both `service_info` lines truly belong to the same team, collapse to **one series** per service key:

```promql
http_request_rate
* on (cluster, namespace, service)
  group_left(team)
max by (cluster, namespace, service, team) (
  service_info
)
```

**Condition for validity:** every service has **one unique team** per cluster/namespace. If two teams appear, `max by(...,team)` still produces two RHS series on one key and fails—which rightly **surfaces a metadata contract violation** instead of hiding it by dropping `team`.

### 9.2. Fix B: Metadata Truly Differs Per Pod

If ownership differs across Pods, keep `pod` in the matching key:

```promql
http_request_rate
* on (cluster, namespace, service, pod)
  group_left(team)
service_info
```

Requires RHS unique by `cluster,namespace,service,pod`. While LHS still holds `pod`, this cleanly joins per-Pod metadata. Never aggregate rates to service level first and then try joining Pod-level metadata—**`pod` is already gone**.

### 9.3. Fix C: Treat It as a Metadata Bug and Block Join

If you cannot establish "one team per service" or "one owner per Pod," do not force queries through with `max` and pretend data is sound. Block rollout, fix `service_info` generation, deduplicate HA labels, or repair resource mappings. A query that compiles while tagging the wrong owner pages the wrong team.

## 10. Count Duplicate Keys Before Applying Group Modifiers

Check RHS uniqueness:

```promql
count by (cluster, namespace, service) (
  service_info
)
```

Filter to keys with more than one RHS series:

```promql
count by (cluster, namespace, service) (
  service_info
) > 1
```

On the failing example, output is:

```text
{cluster="prod",namespace="shop",service="checkout"} 2
```

To check at `pod` granularity:

```promql
count by (cluster, namespace, service, pod) (
  service_info
) > 1
```

An empty result here only proves **no duplicate series exist at this exact timestamp**. It does not prove metadata stayed unique historically or lacks stale duplicates. Check across time, deployments, and remote HA dedup when failures flap.

### 10.1. Identify Which Labels Create Duplicates

```promql
count by (cluster, namespace, service, pod, team, job, instance) (
  service_info
)
```

If duplicates differ only by `job`, two scrape jobs may scrape the same endpoint. If they differ by `replica`, HA Prometheus servers may remote-write without backend query dedup. If they differ by `team`, metadata itself conflicts. **Never strip `replica` without a confirmed backend HA dedup contract**, because downstream joins/sums risk doubling values.

### 10.2. Count Both Sides Before Joining

```promql
count by (cluster, namespace, service) (
  http_request_rate
)
```

```promql
count by (cluster, namespace, service) (
  service_info
)
```

| LHS count | RHS count | Conclusion |
|---:|---:|---|
| 1 | 1 | One-to-one; no group modifier normally needed |
| 5 | 1 | Many-to-one; `group_left` valid |
| 1 | 5 | One-to-many; `group_right` valid if semantically intended |
| 5 | 5 | Many-to-many; disallowed by arithmetic; fix keys/aggregation |
| 0 | 1 | Missing LHS; zero result rows |
| 5 | 0 | Missing RHS; unmatched LHS rows dropped |

**Cardinality applies per matching key**, not across the entire vector. A vector holding thousands of series still matches one-to-one if each key has exactly one element.

## 11. Zero Errors Logged Yet Results Suddenly Vanish

Both sides contain data:

```text
LHS: request_errors{cluster="prod",service="checkout",namespace="shop"} 5
RHS: request_total{cluster="prod",service="checkout",namespace="shop",region="ap-southeast-1"} 100
```

`request_errors / request_total` fails default matching because RHS has `region` while LHS does not. Inspect each side:

```promql
request_errors
```

```promql
request_total
```

Then pick a **data-consistent fix**:

```promql
request_errors
/
ignoring(region)
request_total
```

Valid only if `region` adds no required distinction and RHS stays unique after ignoring it. If the service genuinely spans **two regions**, ignoring `region` causes **duplicate match errors** or mixes scopes. Either split numerator by `region` or aggregate denominator to matching granularity per SLO requirements.

### 11.1. Inspect Actual Labelsets

```promql
count by (__name__, cluster, namespace, service, region, pod, status) (
  {__name__=~"request_errors|request_total"}
)
```

Use enumerative queries like this only on small/scoped series sets. It spots skewed labelsets cleanly without replacing raw sample inspection. Unbounded regexes across huge TSDBs are expensive; always filter by `job,environment,cluster,service`.

### 11.2. Avoid Arbitrary Empty `on()`

`on()` with an empty label list matches everything under a **blank key**. With multiple series per side it errors immediately as many-to-many; with one unique series on one side it acts like scalar broadcast—**use only when business logic explicitly calls for scalar-like global normalization**.

### 11.3. Matching Cannot Fix Missing Data

If RHS is genuinely missing due to staleness/lookback, adding `ignoring(...)` invents no samples. Separate **label mismatches** (both sides exist with different keys) from **missing series** (one side has no data). Check `count_over_time`, `up`/inventory, and timestamps whenever missing data is suspected.

## 12. Labels Vanish Because of `sum` Without `by`

```promql
sum(rate(http_requests_total[5m]))
```

returns **one grand total** across all matching series at that timestamp, **dropping every grouping label**—no `cluster,namespace,service,method,status,pod` survives. Fine for a global ticker, usually **broken** for per-service dashboards.

To preserve three dimensions:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

To exclude specific noisy labels while keeping the rest:

```promql
sum without (instance, pod, status, method) (
  rate(http_requests_total[5m])
)
```

### 12.1. How `by` and `without` Diverge When Label Schemas Evolve

| Syntax | Retained labels | Risk |
|---|---|---|
| `sum by(cluster,namespace,service)` | Strictly those three (where present) | Drops new dimensions like `region`/`tenant` unless updated |
| `sum without(pod,instance)` | All labels except those two | Accidentally preserves `status`/`method`/`build_id`, inflating cardinality |
| `sum(...)` | Zero grouping labels | Blends every scope together |

Choose `by` when you want a **fixed output label contract**, such as SLOs per `cluster/namespace/service`. Choose `without` when implementation labels are well bounded and remaining labels share intended granularity. Never assume they remain equivalent once new instrumentation labels arrive.

### 12.2. Dropped Labels Merge Alerts Wrongly

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

sums 5xx errors across every namespace and cluster sharing `service`. If both production and staging run `checkout`, staging errors can page production, or high prod volume can mask staging failures. Keep full scope labels so policies evaluate accurately.

## 13. Metric Name Disappearing Does Not Mean Data Labels Disappeared

`__name__` is the metric name, treated as a special label. Under vector-vector arithmetic:

```promql
http_requests_total / http_requests_total
```

the metric name is **stripped from results** by PromQL arithmetic semantics; output looks like:

```text
{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"} 1
```

Losing `__name__` after division **is not losing `service`/`namespace`**. If downstream queries expect a named metric, wrap it in a recording rule:

```yaml
groups:
  - name: demo
    rules:
      - record: service:http_error:ratio5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )
```

### 13.1. `bool` Alters Values and Drops Metric Name

```promql
up == 0
```

**filters**, preserving original samples only where `up=0` (with value 0) and dropping `up=1` targets.

```promql
up == bool 0
```

returns **1** where `up=0` and **0** where `up=1` (for present matching elements) while stripping the metric name. `bool` **never synthesizes 0** for **absent/unmatched** targets.

### 13.2. Miscounting Down Targets

```promql
count(up == 0)
```

counts targets currently reporting `up=0`. By contrast:

```promql
count(up == bool 0)
```

counts **both `up=0` and `up=1` targets** (every present series), not just down targets. When using `bool`, write:

```promql
sum(up == bool 0)
```

to sum 1s and 0s across active targets, paired with an **expected inventory** to catch targets removed from discovery.

## 14. Set Operators `and`/`or`/`unless` Are Not Arithmetic Joins

```promql
rate(http_requests_total[5m])
and on (cluster, namespace, service)
service_info
```

`and` **retains LHS values** whenever at least one matching RHS element exists; it **does not multiply** metadata values and does not copy `team`. Set operators permit many-to-many key membership matching without `group_left`/`group_right`.

| Operator | Purpose | Note |
|---|---|---|
| `and` | Retain LHS with matching RHS | Copies no extra labels from RHS |
| `or` | Union LHS with non-matching RHS | Not a full business-scoped zero fallback |
| `unless` | Retain LHS lacking matching RHS | Useful for checking absence between two sets |
| `* on(...) group_left(...)` | Numeric multiply + label enrichment | Requires unique RHS per matching key |

### 14.1. Auditing Services Missing Metadata

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
unless on (cluster, namespace, service)
service_info
```

This surfaces active traffic series **missing a matching `service_info` entry**, great for finding gaps in metadata coverage. It will not reveal who owns `team`; fix metadata separately before joining.

### 14.2. Set Operators Do Not Prevent Duplicate Metadata Conflicts

If `service_info` lists two conflicting teams for one service, `and` merely checks **some metadata exists**, ignoring team consistency. Pair it with `count by(cluster,namespace,service)(service_info)>1` or uniqueness checks.

## 15. Operator Selection Guide by Goal

| Goal | Recommended approach | Avoid |
|---|---|---|
| Per-service 5xx ratio | `sum by(keys)(rate(5xx)) / sum by(keys)(rate(all))` | Unweighted `avg(pod ratio)` |
| Enrich Pod rates with `team`/owner | `* on(service keys) group_left(team) unique_service_info` | Joining metadata containing duplicates |
| Filter traffic to services with metadata | `and on(service keys) service_info` | Multiplying by metadata whose value ≠ 1 |
| Find services missing metadata | `unless on(service keys) service_info` | Treating No Data as zero |
| Preserve traffic per namespace and service | `sum by(cluster,namespace,service)` | `sum by(service)` across colliding names |
| Per-status ratios | `group_left` keeping multiple statuses vs one total | `group_left` for global service SLO ratios |
| Count present down targets | `count(up==0)` or `sum(up==bool 0)` | `count(up==bool 0)` |
| Detect Counter resets | `resets(counter[window])` per series | `resets(sum(counter) ...)` |
| Classic histogram p95 | `histogram_quantile(φ,sum by(keys,le)(rate(bucket[window])))` | `avg(pod_p95)` |

**Summary:** decide in strict order: **business granularity → source series → Counter functions → aggregation → vector matching → output labels**, not "poke group modifiers until errors stop."

## 16. Why Averaging Ratios Usually Gives the Wrong Answer

Suppose two Pods serve one service at starkly different traffic volumes:

| Pod | Total requests/min | 5xx requests/min | Pod error ratio |
|---|---:|---:|---:|
| A | 90 | 9 | 9/90 = 10% |
| B | 10 | 5 | 5/10 = 50% |
| **Whole service** | **100** | **14** | **14/100 = 14%** |

Weighting both Pods equally gives:

```text
avg(pod_error_ratio) = (10% + 50%) / 2 = 30%
```

Answering "across all service requests, what fraction failed?":

```text
service_error_ratio = (9 + 5) / (90 + 10) = 14%
```

**This is not rounding error.** Each request on Pod B receives nine times more weight when averaging Pod ratios directly. Request-based SLOs require **ratio of sums**: sum numerator and denominator over the identical population before dividing.

### 16.1. Valid Query for Counters

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Matching the table above, this outputs **0.14**. Both sides share identical time windows and grouping labels. `rate` resolves resets per Counter prior to aggregation.

### 16.2. Anti-Pattern: Averaging Pod Ratios

```promql
avg by (cluster, namespace, service) (
  (
    sum by (cluster, namespace, service, pod) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by (cluster, namespace, service, pod) (
      rate(http_requests_total[5m])
    )
  )
)
```

This yields the **unweighted mean across Pods with valid ratios**, not the service request error rate. Only valid if the business literally asks "what is the average Pod's error rate?" treating every Pod identically.

### 16.3. When One Pod Carries Low Traffic

| Pod | Total rate | Error rate | Pod ratio |
|---|---:|---:|---:|
| A | 1000/s | 10/s | 1% |
| B | 1/s | 1/s | 100% |
| Whole service | 1001/s | 11/s | ≈1.099% |

`avg(1%,100%)=50.5%`, yet the actual failure rate is ~1.099%. To catch sick low-traffic Pod B without corrupting your SLO, add a separate **top Pod ratios** panel with a minimum-traffic threshold rather than replacing service SLOs with unweighted averages.

## 17. Averaging Over Time Needs Traffic Weighting Too

Two 1-minute windows with unequal traffic:

```text
Minute 1: 1 error / 1 request      = 100%
Minute 2: 1 error / 999 requests   ≈ 0.1001%
```

Averaging those two minute ratios gives ~50.05%; true event-weighted ratio across both minutes is **2/1000 = 0.2%**. Running `avg_over_time` over precomputed per-minute ratios **does not equal** the multi-period error rate.

### 17.1. Event-Weighted Query Over a Long Window

```promql
sum by (cluster, namespace, service) (
  increase(http_requests_total{status=~"5.."}[30d])
)
/
sum by (cluster, namespace, service) (
  increase(http_requests_total[30d])
)
```

Conceptually total 5xx events divided by total requests over 30 days, handling Counter resets/extrapolation. **Querying 30d raw data directly can be very expensive**: production setups rely on recording rules, retention, and capable remote backends rather than swapping in `avg` and changing the denominator semantics.

### 17.2. Do Not Confuse Daily Summaries with Mean of Samples

A recording rule `service:http_error:ratio5m` evaluated every minute records **rolling 5m window ratios**. `avg_over_time(service:http_error:ratio5m[30d])` averages those snapshots over time; it fails request-count weighting, especially when traffic fluctuates strongly between day and night.

## 18. Errors When Aggregation Strips Environment Boundaries

```text
prod/shop/checkout: total=900/s, 5xx=9/s  → 1%
dev/shop/checkout:  total=10/s,  5xx=5/s  → 50%
```

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Result is `14/910 ≈ 1.538%`—neither production (1%) nor dev (50%). Because `sum by(service)` dropped environment dimensions, they cannot be separated afterward.

Preserve full scope:

```promql
sum by (environment, cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (environment, cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

### 18.1. Do Not Keep Unnecessary Labels Either

Retaining `pod,instance,route,method,status` for a service-level SLO creates excessive sub-ratios and noisy alerts. Keep exactly the SLO scope dimensions; when per-route ratios are desired, keep `route` in **both numerator and denominator**.

### 18.2. Environment/Tenant Labels Are Part of the Contract

Service `api` can run across multiple namespaces and clusters. In multi-tenant setups using `tenant` or `organization`, never drop those labels inside `sum` or `on` unless intentionally aggregating across all tenants. A Grafana panel title reading "prod" does not mean PromQL filtered for production.

## 19. Counter Resets: Always Compute `rate` Before Aggregation

```text
Time          Pod A   Pod B    Sum
00:00         100    1000     1100
00:01         120    1080     1200
00:02           4    1130     1134  ← Pod A resets
00:03          14    1180     1194
```

Wrong:

```promql
rate(
  (
    sum by (cluster, namespace, service) (
      http_requests_total
    )
  )[5m:1m]
)
```

The sum dips 1200→1134 even though only Pod A reset; PromQL misinterprets this as a **whole-service reset**, losing per-series tracking. Worse, if Pod B climbs faster than A drops so the sum never falls, A's reset is **hidden completely**.

Right:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

`rate` accounts for resets per `pod,instance,status` series before summing rates. Still, PromQL cannot recover events unrecorded between a new Pod's start and missing scrapes.

### 19.1. Spot Pods Showing Counter Resets

```promql
sum by (cluster, namespace, service, pod) (
  resets(http_requests_total[30m])
)
```

If a metric fans out by `status`, summed `resets` can exceed **actual restart counts** because multiple Counters reset together. Cross-check `process_start_time_seconds`, container restart counts, and deployments before concluding.

### 19.2. `irate` Follows the Same Ordering Rule

```promql
sum by (cluster, namespace, service) (
  irate(http_requests_total[5m])
)
```

`irate` reacts faster on volatile charts yet is noisier and poorly suited to most alerts. Just like `rate`, apply it to **individual Counter series** before summing so resets are not masked.

## 20. Numerator and Denominator Must Share the Exact Same Population

```text
status=200 → 80 requests
status=404 →  5 requests
status=500 → 10 requests
status=503 →  5 requests
Total      →100 requests
```

5xx error ratio is `15/100 = 15%`:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

### 20.1. Wrong: Denominator Counts Only 2xx

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total{status=~"2.."}[5m]))
```

Against the numbers above, this yields `15/80 = 18.75%` instead of `15%`. It computes **5xx/2xx**, not **5xx/all requests**.

### 20.2. Wrong: Prod Numerator vs All-Environments Denominator

```promql
sum by (service) (
  rate(http_requests_total{environment="prod",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

If the denominator includes dev/staging, prod's error ratio gets diluted. **Both sides must share identical environment/tenant scopes**, time windows, and request populations.

### 20.3. Wrong: Mixing Downstream Retries with External Requests

A gateway retries internally: `gateway_requests_total` tracks client requests while `backend_request_attempts_total` tracks downstream attempts. Never divide backend errors by gateway requests when SLOs track external failure rates without explicit mapping. Metric names containing "requests" do not guarantee identical populations.

## 21. Zero Denominators: `NaN`, `+Inf`, and Empty Differ

For matched float samples:

- `0 / 0` evaluates to `NaN`.
- Positive numerator divided by `0` evaluates to `+Inf`.
- When the denominator has **no series**, vector arithmetic produces **no output** rather than inventing 0.

### 21.1. Filter to Services with Positive Denominators

```promql
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (cluster, namespace, service) (
    rate(http_requests_total[5m])
  )
)
and on (cluster, namespace, service)
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total[5m])
  ) > 0
)
```

`and` restricts output to ratios with positive denominators. This defines clean display behavior for defined ratios, **not** proof an expected service is healthy when telemetry stops.

### 21.2. Never Add a Default Epsilon

```promql
# ANTI-PATTERN unless smoothing is formally specified.
numerator / (denominator + 0.000001)
```

Adding an epsilon distorts low-traffic ratios and masks zero/missing denominators. If statistical smoothing or minimum-sample thresholds are needed, define and test them explicitly.

## 22. Absent 5xx Numerator: Conditional Zero-Fill

Some exporters lazily create status-500 Counters **only after the first error**. When the denominator holds traffic yet the numerator is empty, division outputs nothing. When the source contract **guarantees** absent 5xx series means zero 5xx occurred:

```promql
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (cluster, namespace, service)
  (
    0 * sum by (cluster, namespace, service) (
      rate(http_requests_total[5m])
    )
  )
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

`or on(keys)` retains real numerators whenever present and falls back to 0 derived from live denominator keys only where total series exist. Unlike `or vector(0)`, this preserves exact labels and avoids creating a global unlabeled zero.

### 22.1. Zero Denominator Rate Still Requires Policy

`0/0 = NaN` occurs when total Counters hold samples without increasing. Either filter for positive denominators as in section 21 or display **NoTraffic** explicitly rather than claiming 0% errors with zero traffic.

### 22.2. Zero-Fill Can Mask Missing Data

If the numerator disappears due to metric relabeling, exporter bugs, permissions, scrape losses, or remote lag, missing **does not mean zero errors**. Use conditional zero-fill only when instrumentation contracts are known and independent coverage/freshness monitors run alongside.

### 22.3. Match Granularity Across Both Sides

If the numerator retains `route` while the denominator is summed to `service`, `or on(service)` leaves LHS rows at `route` level and skews downstream division. Aggregate **both sides** to identical keys before fallback.

## 23. `avg`, `sum`, and `max` Answer Different Questions

Three Pods report request rates:

```text
pod-a 100 req/s
pod-b  10 req/s
pod-c   5 req/s
```

| Query | Output | Meaning |
|---|---:|---|
| `sum(rate(...))` | 115 req/s | Total service throughput |
| `avg(rate(...))` | 38.333 req/s | Average throughput per series/Pod |
| `max(rate(...))` | 100 req/s | Peak single Pod |
| `count(rate(...))` | 3 | Count of active series with rates |

Never label `avg(rate(...))` as "service throughput" since it does not total traffic. In sharded/load-balanced deployments, `sum` works when Pods process distinct requests; if two pipelines count the same request, **`sum` double-counts** and requires fixing instrumentation/dedup.

### 23.1. `avg_over_time` Differs from `avg by`

`avg by(service)(rate(Counter[5m]))` averages **across series** at one instant. `avg_over_time(metric[5m])` averages **samples of one series across time**. Saying "average" alone leaves both dimension and weighting ambiguous.

### 23.2. Gauges Can Be Summed Too

```promql
sum by (cluster, namespace, service) (
  http_inflight_requests
)
```

When `http_inflight_requests` is a per-Pod Gauge tracking active requests (without overlap), summing yields true total concurrent requests. Conversely, `rate(http_inflight_requests[5m])` measures Gauge rate-of-change, **not** request throughput.

### 23.3. Max Pod Ratio Is Not Service Ratio

`max by(service)(pod_error_ratio)` finds the worst Pod for debugging, never replacing event-weighted service ratios. Pair it with a minimum-sample filter so one failing request on a cold Pod does not page unnecessarily.

## 24. Scalar Operations Are Not Vector Matching

```promql
rate(http_requests_total[5m]) * 100
```

`100` is a scalar requiring no label matching. Vector labels survive while the metric name drops per arithmetic semantics. Scalar multiplication **never aggregates** Pods or services; if only one row remains, inspect upstream selectors/aggregations.

Contrast with:

```promql
rate(http_requests_total[5m]) / service_requests:rate5m
```

Here RHS is an **instant vector**. If the denominator carries only `service` while numerator carries `pod,status`, default one-to-one fails to match; aggregate or use intentional many-to-one matching.

## 25. `bool` Comparisons Can Skew Counts

```promql
up == 0
```

filters strictly to targets reporting `up=0`. Meanwhile:

```promql
up == bool 0
```

returns 1 for down targets and 0 for up targets—only across targets **with existing series**—dropping the metric name.

### 25.1. Counting Failing Targets

```promql
count(up == 0)
```

counts targets reporting `up=0`. However:

```promql
count(up == bool 0)
```

counts **every target emitting a series**, including rows holding boolean 0. With `bool`, use:

```promql
sum(up == bool 0)
```

to sum rows holding 1. Neither detects targets missing from service discovery; maintain an expected inventory.

### 25.2. Vector-to-Vector Comparisons

`vectorA > vectorB` filters matched pairs satisfying the condition; `vectorA > bool vectorB` returns 0/1 **solely for matched pairs**. Unmatched elements do not turn into false. `bool` does not fix No Data.

## 26. Labels Lost via `label_replace` or Relabeling

`label_replace` creates/overwrites a label derived from another label:

```promql
label_replace(
  service_info,
  "service",
  "$1",
  "app_name",
  "(.*)"
)
```

Useful **only when `app_name` holds canonical service names**; if series lack `app_name` or fail the regex, joins still lack the label. `label_replace` **never queries external mappings**, guarantees no uniqueness, and cannot invent missing tenancy truth.

### 26.1. Verify Mapping Uniqueness Before Joining

```promql
count by (cluster, namespace, service) (
  label_replace(service_info, "service", "$1", "app_name", "(.*)")
) > 1
```

If RHS holds duplicate keys post-`label_replace`, `group_left` still fails. Across rich metadata like OTel `service.name`, fix translation/labeling at ingestion rather than forcing duplicate keys through broad regexes.

### 26.2. `relabel_configs` Differs from `metric_relabel_configs`

- Target relabeling edits target labels before scraping.
- Metric relabeling rewrites or drops series during ingestion.
- `label_replace` in PromQL edits labels **solely in query outputs**.

If relabeling strips `namespace` at ingest, `sum by(namespace)` cannot reconstruct it accurately. Fix ingestion pipelines and verify target/discovery labels upstream rather than guessing `namespace` from Pod names.

## 27. Labels Changing Post-Rollout: Inspect Both Schemas

```text
Before rollout:
  http_requests_total{service="checkout",namespace="shop",pod="a"}

After rollout:
  http_requests_total{service_name="checkout",k8s_namespace_name="shop",pod="b"}
```

`sum by(namespace,service)` works only on the legacy subset; new-schema series fall into an **empty `namespace/service` bucket** (when matching the metric selector), skewing numerators and denominators.

### 27.1. Audit Old vs New Labels

```promql
count by (namespace, service) (
  http_requests_total{job="checkout"}
)
```

```promql
count by (k8s_namespace_name, service_name) (
  http_requests_total{job="checkout"}
)
```

When two schemas coexist under one metric name, maintain an explicit migration plan: normalize labels at ingestion, attach version/source labels for canaries, and update recording rules once schemas align. Seeing empty labels under `count by(namespace,service)` **does not mean the real service has a blank name**.

### 27.2. Join Metadata Only on Validated Keys

Canonical `service_info` can enrich raw rates only while unique. Never abuse `group_left` to force legacy and new Pods under one namespace without validating the underlying model.

## 28. Wrong Histogram p95 from Improper Bucket Aggregation or Averaging Quantiles

Classic histogram series:

```text
http_request_duration_seconds_bucket{service="checkout",pod="a",le="0.1"}
http_request_duration_seconds_bucket{service="checkout",pod="a",le="0.5"}
http_request_duration_seconds_bucket{service="checkout",pod="a",le="+Inf"}
... matching bucket series for pod=b
```

Service-wide p95:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Order:** `rate` per bucket Counter first (reset-safe), `sum by(...,le)` across matching bucket bounds, then `histogram_quantile` over the aggregated distribution.

### 28.1. Never Average Per-Pod p95 Quantiles

```promql
# WRONG for whole-service request p95.
avg by (cluster, namespace, service) (
  histogram_quantile(
    0.95,
    sum by (cluster, namespace, service, pod, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
```

p95 is non-linear and cannot be averaged. A low-traffic Pod with high p95 must never weigh equally against a Pod handling millions of requests.

### 28.2. Missing `le` Breaks Calculation

```promql
# WRONG: classic histogram loses bucket bounds.
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Classic `histogram_quantile` requires `le` to read cumulative bucket bounds. Dropping `le` removes distribution structure; the engine outputs empty/`NaN`/warnings depending on version rather than valid p95.

### 28.3. Mismatched Bucket Schemes

If Pod versions emit differing bucket boundaries, aggregating classic buckets leaves gaps in `le` series on some Pods. Standardize histogram bucket definitions across instrumentation/deploys, checking `+Inf`, units, and label schemas. PromQL cannot reliably synthesize missing incompatible bucket edges.

## 29. Native Histograms Differ from Classic Histograms

Native histogram series:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Native histograms embed distributions inside each sample, needing no `le` label. Still:

- Requires Prometheus/query backend versions supporting native histograms.
- Ranges mixing float and native histogram samples can drop elements and emit API warnings.
- Merging bucket schemas succeeds only across compatible definitions; incompatible schemas drop outputs or warn.
- Mixed arithmetic between native histograms and floats is not supported across every operator.
- Counter resets track bucket/count/schema transitions, not solely a single decreasing float.

### 29.1. Do Not "Fix" Native Histograms by Adding `sum by(le)`

`le` belongs solely to classic buckets. Putting `le` into native-histogram grouping makes no sense and obscures real bugs. Verify **sample type** via `HELP/TYPE` and API warnings before writing formulas.

### 29.2. Client-Side Summary Quantiles Cannot Be Aggregated

```promql
http_request_duration_seconds{quantile="0.95"}
```

When computed client-side in a Summary, `avg by(service)` or `sum by(service)` across quantile samples **cannot yield valid service p95**. Switch to histograms for aggregatable service latency SLOs. Summary `_sum`/`_count` compute valid averages (where `_sum` is monotonic) yet never reconstruct p95.

## 30. Label Mistake Doubling Remote Series

Suppose two HA Prometheus replicas scrape identical exporters and remote-write:

```text
http_requests_total{cluster="prod",replica="a",service="checkout",pod="1"} ...
http_requests_total{cluster="prod",replica="b",service="checkout",pod="1"} ...
```

If the global query backend lacks dedup:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

nearly **doubles actual traffic**, even though the query is right for independent workloads. This is a **duplicate ingestion/logical measurement bug**; never "fix" it with `avg`, since replicas may drop differing scrapes or diverge slightly.

### 30.1. Separate HA Replicas from Pod Replicas

- Pod A and Pod B serve **disjoint requests**: **`sum`** is accurate.
- Prometheus replica A and B **scrape the same Pod**: apply **HA dedup** at query/backend or pick a canonical source.
- Two separate exporters observe the same logical event: designate a single canonical source metric.

### 30.2. Dropping `replica` Is Not Deduplication

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

merely **sums** both replicas and **strips the `replica` label**, doubling counts instead of deduplicating. Proper deduplication relies on backend-supported HA ingestion/query contracts tested end-to-end.

### 30.3. Sanity-Check Source Counts

```promql
count by (cluster, service, pod) (
  http_requests_total
)
```

A count > 1 **does not prove duplicate ingestion** if series split by `status`/`method`/`route`; include those labels to isolate a single logical stream. Inspect narrow labelsets/metadata rather than sweeping counts.

## 31. Recording Rules: Enforce Label Contracts at Write Time

Example paired recording rules:

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: service:http_5xx:ratio5m
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m
```

Both rates output identical labelsets **`cluster,namespace,service`**. Default one-to-one division works without `on` or group modifiers. Sequential ordering within a rule group lets downstream rules consume upstream outputs in the same evaluation cycle per Prometheus semantics.

### 31.1. When One Recording Rule Drops Labels

```yaml
# ANTI-PATTERN: numerator keyed by service, denominator keyed by service+namespace.
- record: service:http_5xx:rate5m
  expr: sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))

- record: service:http_requests:rate5m
  expr: sum by (namespace,service) (rate(http_requests_total[5m]))
```

Differing labelsets fail default matching. Adding `on(service)` triggers duplicate matches across namespaces or blends environments. **Fix the recording rule output schema immediately** so both keep matching scope labels.

### 31.2. Rule `labels` Overwrite Source Labels

```yaml
- record: service:http_5xx:rate5m
  expr: |
    sum by (environment, cluster, namespace, service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
  labels:
    environment: production
```

If the expression returns both staging and prod rows, statically setting `environment: production` **does not filter**—it **overwrites the output label**, corrupting scope or colliding labelsets. Filter `environment` inside selectors or separate groups/tenants. Rule labels never substitute for access control or data provenance.

### 31.3. Never Collide Recording Metric Names

Two rules writing identical metric name + labelset at the same timestamp trigger duplicate/append errors or scramble downstream consumers. Enforce strict naming conventions, unique label identities, and rule output tests rather than overloading one name with two distinct semantics.

## 32. Errors When Measuring Availability Instead of Error Ratio

Two definitions of availability:

1. **Request success ratio**: successful requests / total requests.
2. **Target availability**: `up=1` targets / expected targets.

These quantities are **not equivalent**:

```promql
# Request-based success ratio, assuming 2xx defines success.
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"2.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

```promql
# Fraction of currently scraped targets succeeding.
sum by (job) (up)
/
count by (job) (up)
```

The second expression **only covers targets currently emitting series**; targets dropped from discovery vanish from the denominator too. Measure against an expected inventory whenever tracking deployed target availability rather than solely discovered targets.

### 32.1. Never Use `avg(up)` as a Service Request SLO

`avg by(job)(up)` measures scrape success rate across active targets, not request failures. A target with `up=1` can still serve HTTP 500 to every user, while a target with `up=0` (from network policy) may still serve production traffic fine.

### 32.2. Output Labels Drive Page Routing

If a request success ratio preserves only `job`, missing `namespace`/`service` in alert annotations routes pages to the wrong team; preserve identity labels through recording expressions into alert labels. Never tweak Grafana legends to compensate for labels lost before alert evaluation.

## 33. Six-Step Vector Matching Debug Workflow

Target query:

```promql
(
  sum by (cluster, namespace, service, pod) (
    rate(http_requests_total[5m])
  )
)
* on (cluster, namespace, service)
  group_left(team)
service_info
```

### Step 1 — Run LHS Independently

```promql
sum by (cluster, namespace, service, pod) (
  rate(http_requests_total{cluster="prod",namespace="shop"}[5m])
)
```

Inspect series count, labels, timestamps, and values. If empty, fix source selectors/scraping/staleness before touching joins.

### Step 2 — Run RHS Independently

```promql
service_info{cluster="prod",namespace="shop"}
```

Inspect `team`, `service`, values (normally 1), emitting source, and duplicates across Pods/replicas.

### Step 3 — Define the Matching Key

```text
cluster + namespace + service
```

This defines the logical service boundary. Never omit `namespace` as a shortcut when multiple tenants reuse service names.

### Step 4 — Count Many-Side vs One-Side Cardinality

```promql
count by (cluster, namespace, service) (
  service_info{cluster="prod",namespace="shop"}
)
```

Values > 1 on RHS invalidate `group_left`. If both RHS and LHS carry one unique series per key, remove the group modifier.

### Step 5 — Verify Expected Output Labels

```text
Expected:
  {cluster="prod",namespace="shop",service="checkout",pod="a",team="payments"}
  {cluster="prod",namespace="shop",service="checkout",pod="b",team="payments"}
```

If `team` vanishes, check whether RHS truly carries `team`, whether `group_left(team)` references the one-side, and whether downstream filters/aggregations drop `team`.

### Step 6 — Check Values and Freshness

If `service_info` emits 2 instead of 1, multiplication **doubles traffic rates**; enrichment metadata must maintain a 1-valued contract or be normalized safely. Check local/remote lag and snapshotted timestamps together.

**Never "fix" by adding `group_left`, dropping labels, or slapping `max` before finishing all 6 steps.**

## 34. Using Prometheus HTTP API for Complete Diagnostics

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by(cluster,namespace,service)(service_info) > 1'
```

Invalid vector matching returns JSON `status:"error"` with `errorType` and `error` detailing duplicate series or matching failure. Valid queries finding no pairs return `status:"success"` and `data.result:[]`.

### 34.1. Do Not Confuse HTTP Codes with PromQL Results

| HTTP/API | Interpretation |
|---|---|
| 200 + series in `result` | Query returned output |
| 200 + `result:[]` | Valid query, zero matching series |
| 400 + `errorType="bad_data"` | Syntax, type, or semantic query error |
| 422 + `errorType="execution"` | Runtime evaluation error like many-to-many (version-dependent) |
| 503 or timeout | Query processing/timeout/unavailable; not automatically a label mismatch |
| 401/403 | HTTP auth/access policy; never "fixed" with `group_left` |

Specific HTTP codes and `errorType` values vary by Prometheus/proxy/backend version. Save **query, timestamp, error class, and redacted request ID**; never paste credentials into URLs or logs.

### 34.2. Pin identical Timestamps Across Sides

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_info{cluster="prod",namespace="shop"}' \
  --data-urlencode 'time=1765000000'
```

`1765000000` is an example timestamp, **not current time**. Query LHS and RHS at identical `T` so series appearing/disappearing between clicks do not mislead you. For time-sensitive bugs, test `T−1m` and `T+1m`.

### 34.3. Inspect `warnings` and `infos`

Recent Prometheus builds return `warnings`/`infos` for native histograms, mixed sample types, monotonicity fixes, or incompatible ops. Look past `data.result`: native histogram queries can omit incompatible bucket schemas silently in results while flagging warnings.

## 35. Debug Layer by Layer, Not Just the Final Query

Build a layer breakdown table when final output looks wrong:

| Layer | Probe | Check |
|---|---|---|
| Raw | `http_requests_total{...}` | Metric type/labels/sources |
| Per Counter | `rate(metric[5m])` | Resets, gaps, time windows |
| Numerator | `sum by(keys)(rate(5xx))` | Error counts, scope |
| Denominator | `sum by(keys)(rate(all))` | Total counts, denominator > 0 |
| Key inventory | `count by(keys)(...)` | Unique keys per side |
| Join | `LHS / on(keys) RHS` or default match | Matching cardinality |
| Output | `count by(keys)(result)` | Result labels, duplicates/gaps |
| Consumer | Recording/alert/Grafana | Alert labels/routing, rendering |

### 35.1. Narrow Cluster/Service Scope First

On multi-cluster backends, filter to one cluster/service before running diagnostics. Running `{__name__=~".*"}` across an entire TSDB creates expensive scans; never raise query limits just to dump all series.

### 35.2. Query Accidentally Triggering Many-to-Many

```promql
rate(http_requests_total[5m])
/
on (service)
service_requests:rate5m
```

LHS holds multiple Pods/statuses while RHS holds one service → requires many-to-one (if you truly want raw-series fractions), yet is normally **not** a service 5xx ratio. Never slap on `group_left` and forget to aggregate LHS properly for service totals/numerators.

### 35.3. Check Result Label Fingerprints

Two series after arithmetic:

```text
{cluster="prod",service="checkout"} 0.1
{cluster="prod",service="checkout"} 0.2
```

cannot coexist independently in one instant evaluation—result series must have **distinct labelsets**. Joins creating colliding output labels error out; fix granularity/keys or pick valid reductions rather than hiding collisions by stripping labels.

## 36. Matching Errors Are Not Always in Prometheus's Query Engine

Label bugs can enter at **instrumentation, scrape/relabeling, remote-write ingestion, or datasource layers**.

```mermaid
flowchart LR
    E["Exporter/SDK labels"] --> S["Scrape + relabel"]
    S --> T["Prometheus TSDB / remote write"]
    T --> Q["PromQL match + aggregate"]
    Q --> R["Recording/alert rules"]
    R --> D["Grafana / Alertmanager"]
```

If an SDK renames `service.name` to `service_name`, downstream `by(service)` breaks. If remote storage retains both HA replicas, sums double-count despite valid local queries. If Grafana panel transforms strip field labels, the query engine succeeded while visualization broke.

### 36.1. Local vs Remote Datasource Test

Run identical queries at the same timestamp across:

1. Local Prometheus in the source cluster.
2. Long-term/global query backend (where used).
3. Configured Grafana datasource (confirming exact URL/tenant).

If local matches and global diverges, inspect dedup, external labels, remote write queues/tenants, downsampling, and lookback/staleness. If API output matches while Grafana legends omit labels, check transformations/overrides, query options, and panel aliases.

### 36.2. `up=1` Does Not Validate Matching Correctness

`up=1` merely confirms target scraping succeeded. Metric names/labels may still drift, Counters may double-count, and recording rules may strip labels. Always **monitor data fidelity and query outputs**, not just scrape availability.

## 37. Check the Rules API When Recording Outputs Break

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules'
```

Inspect rule group `name/file/interval`, individual rule `health/lastError/evaluationTime`, and output metric names. Many-to-many bugs inside recording rules surface as evaluation failures, whereas valid `sum by(service)` dropping `namespace` evaluates cleanly with **`health=ok`**.

### 37.1. Track Failures vs Missed Iterations Separately

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

Vector matching errors raise failure counters quickly without long runtimes; expensive subqueries miss iterations without throwing errors. Separate the two using `rule_group`/instance labels and logs.

### 37.2. Valid Queries Computing Wrong Ratios Raise Zero Error Counters

`avg(pod_error_ratio)` is valid PromQL and evaluates fast; the rule engine **cannot tell your business needs request-weighted ratios**. Unit tests across uneven Pods and semantic reviews remain mandatory beyond `promtool check rules`.

## 38. Ratio Units: Fraction, Percentage, and Rate

| Expression | Value | Unit |
|---|---:|---|
| `rate(http_requests_total[5m])` | 20 | requests/second |
| `increase(http_requests_total[5m])` | ~6000 | estimated requests in 5m |
| `sum(rate(5xx))/sum(rate(all))` | 0.14 | dimensionless fraction 0–1 (same population) |
| `100 * (ratio)` | 14 | percent (%) |
| `histogram_quantile(0.95, ...)` | 0.2 | seconds (if instrumented in seconds) |

### 38.1. Never Multiply by 100 Twice

If a recording rule saves `service:http_error_percent:rate5m` as `100 * numerator/denominator`, use Grafana Unit "Percent (0–100)"; selecting "Percent (0–1)" renders 100× too high. Prefer storing **0–1 fractions** in recording rules so consumers choose display units safely without breaking alert thresholds.

### 38.2. Never Divide `rate` by `increase` for a Ratio

`rate(errors[5m])` has unit errors/second while `increase(total[5m])` has unit requests/5m; dividing them produces unit `1/second`, not a fraction. **Both sides must share identical functions and time windows.**

## 39. Practice Lab A — Computing Weighted Ratios

Two checkout Pods handle:

```text
Pod A: HTTP 200 = 81/min, HTTP 500 = 9/min  → 90 total/min.
Pod B: HTTP 200 =  5/min, HTTP 500 = 5/min  → 10 total/min.
```

Hand math:

```text
Pod A ratio = 9/90 = 10%.
Pod B ratio = 5/10 = 50%.
Mean of two Pod ratios = (10% + 50%)/2 = 30%.
Service request-weighted ratio = (9+5)/(90+10) = 14%.
```

**Question:** pick 30% or 14% for a user-request service SLO? **Answer: 14%** because SLOs measure failure probability across user requests, not across randomly picked Pods.

### 39.1. PromQL Query

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

**Pass criterion:** explain why this stays accurate under uneven Pod traffic, rather than memorizing the pattern by rote.

## 40. Practice Lab B — Unit-Testing Ratios with `promtool`

Rule file:

```yaml
# /lab/checkout.rules.yml
groups:
  - name: checkout-ratio
    interval: 1m
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )
```

Test file:

```yaml
# /lab/checkout.test.yml
rule_files:
  - /lab/checkout.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: request-weighted-ratio
    interval: 1m
    input_series:
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"}'
        values: '0+81x6'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="500"}'
        values: '0+9x6'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="200"}'
        values: '0+5x6'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="500"}'
        values: '0+5x6'

    promql_expr_test:
      - expr: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
            value: 0.14

      - expr: 'count by(cluster,namespace,service) (http_requests_total)'
        eval_time: 6m
        exp_samples:
          - labels: '{cluster="prod",namespace="shop",service="checkout"}'
            value: 4
```

### 40.1. Why Is Expected Value 0.14?

`0+81x6` generates seven per-minute samples incrementing by 81 each minute. The four Counters step by 81, 9, 5, and 5 per minute. `rate` computes per-second rates cleanly; seconds cancel in `14/100 = 0.14`. `count by` across the four raw series equals 4.

### 40.2. Run Inside a Lab Environment Holding the Files

```bash
promtool check rules /lab/checkout.rules.yml
promtool test rules /lab/checkout.test.yml
```

These are lab commands for learners to run, **not claims we executed them here**. `fuzzy_compare` tolerates tiny floating-point jitter; it will never equate 0.14 with 0.30. Pin `promtool` to the same version family as production Prometheus.

## 41. Practice Lab C — Detecting Metadata Duplicates

Given:

```text
service_info{cluster="prod",namespace="shop",service="checkout",pod="a",team="payments"} 1
service_info{cluster="prod",namespace="shop",service="checkout",pod="b",team="payments"} 1

service_requests:rate5m{cluster="prod",namespace="shop",service="checkout",pod="a"} 1.5
service_requests:rate5m{cluster="prod",namespace="shop",service="checkout",pod="b"} 0.167
```

### 41.1. Which Query Fails?

```promql
service_requests:rate5m
* on (cluster, namespace, service)
  group_left(team)
service_info
```

**Answer:** RHS holds two series sharing `cluster,namespace,service`. `group_left` demands a unique RHS one-side, failing with duplicate/many-to-many.

### 41.2. Check Query

```promql
count by (cluster, namespace, service) (
  service_info
) > 1
```

Example output:

```text
{cluster="prod",namespace="shop",service="checkout"} 2
```

### 41.3. Choose One of Two Data Contracts

If ownership is service-level and all Pods share one team:

```promql
service_requests:rate5m
* on (cluster, namespace, service)
  group_left(team)
max by (cluster, namespace, service, team) (
  service_info
)
```

If ownership is Pod-level:

```promql
service_requests:rate5m
* on (cluster, namespace, service, pod)
  group_left(team)
service_info
```

**Do not choose purely by whichever compiles.** If two different `team` values exist under a service-level ownership contract, metadata itself is broken—`max by(...,team)` still outputs multiple RHS series and fails cleanly.

## 42. Practice Lab D — Output Losing Labels After Aggregation

Two raw series:

```text
http_requests_total{environment="prod",cluster="eu",namespace="shop",service="checkout"}
http_requests_total{environment="dev",cluster="eu",namespace="shop",service="checkout"}
```

Recording rule:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Questions:

1. Do `environment`, `cluster`, and `namespace` remain on output? **No.**
2. Can `on(environment,namespace,service)` later split prod/dev back apart? **No**; source labels already vanished.
3. If alerts route by `namespace`, what breaks? **Wrong team paged or unroutable alert.**
4. Where is the true fix? **At the initial aggregation**:

```promql
sum by (environment, cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

### 42.1. Compare Labels Before/After

```promql
count by (environment, cluster, namespace, service) (
  http_requests_total
)
```

Compare against recording rule output labels via `/api/v1/query`. Never patch Grafana legends or alert annotations when upstream rules dropped the labels.

## 43. Practice Lab E — HA Labels Doubling Traffic

Identical logical metric across two Prometheus replicas:

```text
http_requests_total{cluster="prod",replica="a",service="api",pod="p1"} ...
http_requests_total{cluster="prod",replica="b",service="api",pod="p1"} ...
```

**Question:** should you write:

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

to deduplicate?

**Answer:** No. That sums both replicas and drops the label, roughly doubling traffic. Rely on backend/query-layer HA dedup, canonical source selection, or proper remote-write HA label config. Never run `avg` across replicas arbitrarily, as missing scrapes on one replica cause undercounting and hide replica outages.

### 43.1. Separate Pod Replicas from Prometheus Replicas

Pods `p1` and `p2` serve disjoint requests → normally **`sum`**. Prometheus replicas `A` and `B` both scrape Pod `p1` → **requires dedup**. Though both get called "replicas," their semantics diverge; keep distinct `pod` and `prometheus_replica` labels for clarity.

## 44. Practice Lab F — Classic Histogram Keeping `le`

Two Pods emit latency histogram buckets sharing identical boundaries.

**Goal:** compute service-level p95 without averaging Pod p95s.

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

### 44.1. Try a Broken Edit

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Answer:** Classic histograms lose `le`, removing bucket bounds needed for quantiles. Output cannot represent valid p95. Also watch for missing `+Inf`, mixed ms/s units, and differing bucket bounds across Pods.

### 44.2. Native Histograms

For native histograms, query the histogram metric itself (not `_bucket`) with `sum by(cluster,namespace,service)(rate(native_histogram[5m]))` fed into `histogram_quantile`, subject to Prometheus version/schema support. **Never inject fake `le` labels.**

## 45. Runbook A — `many-to-many` or `duplicate series for match group`

**Symptom:** PromQL throws execution errors such as `found duplicate series for the match group`, `many-to-many matching not allowed`, or `multiple matches for labels: grouping labels must ensure unique matches`.

### 45.1. Investigation Steps

1. Record **verbatim query**, evaluation timestamp, Prometheus version, datasource, and redacted error message.
2. Run **LHS alone** and **RHS alone** at the exact same timestamp; do not rush to tweak `on(...)`.
3. Confirm exact join labels, e.g., `cluster,namespace,service`.
4. Count cardinality **per key on each side**:

```promql
count by (cluster, namespace, service) (
  service_info
) > 1
```

```promql
count by (cluster, namespace, service) (
  sum by (cluster, namespace, service, pod) (
    rate(http_requests_total[5m])
  )
)
```

5. Check whether duplicates stem from `pod`, `instance`, `replica`, `job`, or conflicting `team` metadata.
6. Enforce **one-side uniqueness** per data model. Service-level metadata needs one series/key; Pod-level metadata requires `pod` in the matching key.
7. If collapsing metadata with `max by` or `group`, prove merged series **genuinely share identical values and meaning**.
8. Verify post-fix output: zero duplicate labels, expected series counts, accurate values, and right team mapping.
9. Add regression tests and watch dynamic cardinality during autoscaling/deploys.

### 45.2. Why Replacing `group_left` with `group_right` Often Fails

`group_right` only flips which side may carry multiple rows. When both LHS and RHS hold multiple series per key, the error persists. Swapping numerator/denominator purely to compile alters the ratio's meaning. Preserve the business formula first, then fix **granularity or uniqueness**.

### 45.3. Never Abuse `topk(1, ...)` to Pick Metadata

`topk(1, service_info)` merely picks an arbitrary largest-valued row; when all rows equal 1, selection can flap nondeterministically. Fix metadata generation or ownership rules instead of picking arbitrarily.

### 45.4. Incident Closure Criteria

Matching-key uniqueness verified at right scope; zero query errors; accurate ratios/labels across PromQL and recording rules; alerts route to exact owners; monitoring or CI tests guard against duplicate metadata recurrence.

## 46. Runbook B — Query Returns Empty Despite Both Sides Having Series

**Symptom:** `status=success, data.result=[]`, Grafana shows "No data."

### 46.1. Classification

| Question | Clue | Next step |
|---|---|---|
| Does LHS have series at T? | LHS empty | Source/scrape/selector/time range |
| Does RHS have series at T? | RHS empty | Missing denominator/metadata/retention |
| Both exist yet labels differ? | Matching keys mismatch | Normalize labels or aggregate to matching scope |
| Stale markers present? | Instant empty yet historical range populated | Data freshness/target lifecycle |
| Incompatible float/native histograms? | API warnings/infos | Align sample types/operators |
| Overly strict filter? | Selector `status="500"` absent | Check naming/schema/status semantics |

### 46.2. Query Sequence

```promql
# 1. LHS alone
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

```promql
# 2. RHS alone
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

```promql
# 3. Keys present in denominator yet absent from numerator
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
unless on (cluster, namespace, service)
sum by (cluster, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

This `unless` query finds services carrying total traffic without matching error series. It **does not prove numerator = 0**; check instrumentation contracts, especially lazily emitted Counters.

### 46.3. Avoid Global `or vector(0)` Fixes

Global zeros inject an unlabeled series when nothing matches, silencing "No data" panels while corrupting alerts. Any zero-fill must bind to **denominator-derived keys** and only when zero semantics are verified.

### 46.4. Incident Closure Criteria

Both sides present from sound sources/times/labels; post-aggregation matching pairs align cleanly; output retains service/cluster dimensions; absence monitored independently; numbers match independent hand checks.

## 47. Runbook C — Query Returns Results Yet Strips Labels or Misroutes Alerts

**Symptom:** table shows only `service`, missing `namespace` or `team`; pages land on the wrong receiver.

### 47.1. Trace Labels Backward Upstream

1. Read exact output labelsets from `/api/v1/query`, not merely Grafana legends.
2. Check which labels the final recording rule retains in `sum by`.
3. Inspect intermediate recording rules: labels dropped early cannot be recovered downstream.
4. Inspect `on`/`ignoring` and group modifiers: were matching labels stripped intentionally? Did `group_left` pull `team` from the one-side?
5. Verify `service_info` carries `team` cleanly and uniquely per key.
6. Check relabeling/OTel resource promotion: did `namespace`/`service` enter ingestion initially?
7. Check Grafana transformations/legend overrides hiding fields despite complete Prometheus results.
8. Inspect Alertmanager routing labels: do `severity/team/namespace` arrive intact on firing alerts?

### 47.2. Watch Template Annotations

```yaml
annotations:
  summary: "High checkout error ratio in {{ $labels.namespace }}"
```

If the rule expression stripped `namespace`, templates render empty or wrong strings. Keep `namespace` in the query or join unique owner metadata rather than **hardcoding `namespace` inside annotations** on multi-namespace rules.

### 47.3. Closing the Incident

Reconcile exact recording and alert output labels against `environment,cluster,namespace,service,team`; verify Grafana rendering; confirm on-call owners receive staging test notifications.

## 48. Runbook D — Wrong High/Low Ratio Even Though Query Succeeds

**Symptom:** dashboard reports 30% errors while access logs show 14%; or production SLO shifts when staging traffic fluctuates.

### 48.1. Four Mandatory Checks

1. **Population:** is the numerator a proper subset of the denominator across identical events and windows?
2. **Weights:** are you accidentally averaging Pod/time-bin ratios instead of summing events?
3. **Scope labels:** did grouping omit `environment,cluster,namespace,tenant`?
4. **Counter semantics:** are `rate`/`increase` computed per series before `sum`?

### 48.2. Matching Error Signatures

| Symptom | Common mistake | Fix |
|---|---|---|
| Ratio near mean of Pod ratios | `avg(pod ratio)` | Ratio of sums |
| Ratio diluted by staging | `sum by(service)` | Keep `environment`/`cluster`/`namespace` |
| Rate spikes on Pod restart | `rate(sum(counter))` | `sum(rate(counter))` |
| 5xx ratio inflated | `5xx / 2xx` denominator | Divide `5xx / all requests` |
| Ratio `NaN` | Denominator = 0 | Explicit NoTraffic/undefined handling |
| Ratio empty | Missing 5xx or unmatched labels | Check series/matching/zero-fill policy |
| Ratio nearly doubled | HA duplicate ingestion | Backend dedup, never `sum without(replica)` |
| Per-route ratio wrong | Numerator/denominator differ on `route` | Group both on identical keys |
| p95 skewed low/high | Averaging Pod p95s or dropping `le` | Aggregate histogram distributions first |

### 48.3. Independent Cross-Check

Pick one fixed window and single service. Reconcile request totals from access logs/synthetic load against Counter increases accounting for resets and extrapolation. Match exact UTC timestamps, filters, retries, and missing-data gaps. Clean execution plus `up=1` never proves statistical accuracy.

### 48.4. Incident Closure Criteria

Ratios cross-checked manually on small fixtures, PromQL aligns within tolerance, scope labels preserved, Counter resets and No Data handled cleanly, regression tests committed.

## 49. Runbook E — Counter Rate, Histogram p95, or Doubled HA Traffic

**Symptom:** CPU/query load rises, `rate` spikes after restarts, histogram p95 jumps inexplicably, or backend traffic doubles local Prometheus.

### 49.1. When Counter Rates Break

1. Inspect raw input series and values across `pod,instance,status`.
2. Locate Counter resets per series via `resets(metric[30m])`.
3. Check expressions for `rate(sum(counter))` or `increase(sum(counter))`.
4. Audit sample gaps, stale markers, Pod identity churn, and OTLP temporality.
5. Rewrite as `sum by(keys)(rate(counter[5m]))` matching windows.
6. Compare against true throughput in access logs/synthetic tests at pinned timestamps.

### 49.2. When Classic Histogram p95 Breaks

1. Verify `_bucket` series have cumulative `le` buckets and `+Inf`.
2. Verify instrumentation time units; seconds vs ms differs by 1000×.
3. Apply `rate` per bucket prior to aggregating.
4. `sum by(keys,le)` preserving `le`.
5. Apply `histogram_quantile` **after** summing distributions.
6. Check missing/non-monotonic buckets and API warnings/infos.
7. Never average client-side Summary quantiles to estimate service p95.

### 49.3. When Global Backends Double-Count

1. Query raw series keeping `replica,job,instance,pod` locally and globally.
2. Verify whether two HA Prometheus servers scrape the exact same exporter.
3. Confirm backend dedup operates on `replica` per cluster/group.
4. Never use `sum without(replica)` as deduplication.
5. Check remote-write external labels and tenant isolation when multiple pipelines send the same logical metric.
6. Re-verify total request volume across fixed intervals afterward, not merely instant Gauges.

### 49.4. Wrap-Up and Recording

Snapshot query outputs capturing **source version, timestamp, exact labels, sample type, warnings, and datasource UID**. Never leak raw tokens/cookies into tickets. Classify explicitly as instrumentation, ingestion, query aggregation, or presentation bug so fixes target the true source.

## 50. Testing and Canary: Fixing Queries While Preserving Semantics

A PromQL edit can pass syntax checks while violating business math. Recommended workflow:

```text
Source metric contract
  ↓
promtool check rules
  ↓
promtool test rules with hand-verifiable fixtures
  ↓
Review labelsets and cardinality
  ↓
Small-scope canary
  ↓
Cross-check source counts/histograms
  ↓
Validate alerts/dashboards
  ↓
Rollout + rollback plan
```

### 50.1. Mandatory Test Cases

| Case | Expected |
|---|---|
| Single Pod | Ratio matches total fraction |
| Two Pods 90/10 volume | 14%, **not** 30% |
| Two environments sharing service | Produces 2 distinct output series |
| Unique metadata | Join succeeds with valid owner labels |
| Duplicate metadata | Diagnostic count > 1; refuses arbitrary owner |
| Absent metadata | Join never invents fake owner |
| Counter reset | `sum(rate(...))` shows no spurious spike |
| Missing series | Explicit No Data behavior |
| Absent numerator, active denominator | Zero-fills only under contract approval |
| Zero denominator | Never calls `NaN` 0% |
| Classic histogram | Preserves `le`, sums buckets, then computes p95 |
| Native histogram | Uses version-matching schema/sample type |
| HA duplicate | Deduplicates rather than doubling |
| Alert labels | Retains `tenant/namespace/service/team` for routing |

### 50.2. Side-by-Side Comparison at Pinned Timestamp

Compare old vs new expressions over identical `[start,end]`, `step`, selectors, and datasource:

```text
Old query:
  value: 0.30
  labels: {service=checkout}

New query:
  value: 0.14
  labels: {cluster=prod,namespace=shop,service=checkout}

Fixture interpretation:
  14 failed requests / 100 total requests = 0.14
```

These numbers illustrate the lab fixture. Production validations read back from real sources rather than hardcoding fixture outputs as baselines.

### 50.3. Avoid False-Positive Alerts When Labels Shift

Editing `by(...)` changes recording series labelsets, marking old series stale and potentially resetting alert `for` timers even if ratios stay unchanged. On critical rollouts, verify:

- Do old and new metrics share semantics and windows?
- Will shifted alert labels appear to Alertmanager as brand-new alert instances?
- Do we need dual recording/shadow queries under separate names for parity checks?
- Are Grafana panels and downstream rules cut over together?
- Does rolling back leave fresh gaps or stale output series?

### 50.4. Rollback Criteria

Roll back immediately if new queries cause execution errors, spike cardinality/timeouts, drop `namespace`/`tenant`, diverge from true source ratios, or misroute alerts. Perform rollbacks with change review rather than blinding graphs just to keep charts uncluttered.

## 51. Common Misconceptions and Anti-Patterns

| Misconception | Correction |
|---|---|
| "Adding `on(service)` fixes every error." | Drops critical `namespace`/`cluster` boundaries and causes duplicates |
| "`ignoring(status)` always works like `group_left`." | One-to-one still demands key uniqueness |
| "`group_left` strips duplicate RHS rows." | RHS must still be unique per matching key |
| "`group_right` is interchangeable with `group_left`." | Swaps many/one roles and changes output labels |
| "Many-to-many errors mean Prometheus needs more RAM." | Stem from matching cardinality and broken data contracts |
| "Applying `max` to metadata always finds the right owner." | Masks conflicting team assignments |
| "Vector division yields 0 on label mismatches." | Unmatched elements drop out completely |
| "`bool` inserts 0 for absent metrics." | Only matched/existing elements emit 0 or 1 |
| "`count(up == bool 0)` counts down targets." | Counts both up and down active series |
| "`sum` without `by` keeps `namespace`." | Global aggregation drops all grouping labels |
| "`by(service)` is enterprise-safe." | Service names collide across clusters/tenants |
| "`without(instance)` always equals `by(service)`." | Newly introduced labels like `route`/`status` sneak in |
| "`label_replace` recovers dropped ingestion labels." | Only transforms labels still present on queried series |
| "Disappearing metric names after math means TSDB broke." | `__name__` drops normally under PromQL arithmetic |
| "`avg(pod ratio)` gives service error ratio." | Request-weighted SLOs require total errors / total requests |
| "`avg_over_time(ratio)` gives monthly error rate." | Unweighted across varying traffic volumes |
| "Using 2xx requests as denominator suffices." | Computes `5xx/2xx`, not `5xx/all requests` |
| "30d `avg_over_time` automatically stays accurate." | Ignores window weights, resets, and data gaps |
| "`rate(sum(counter))` handles Pod restarts safely." | Masks or mangles independent per-Pod resets |
| "`sum without(replica)` performs HA dedup." | Sums replicas, doubling counts |
| "`or vector(0)` always fixes No Data cleanly." | Hides missing telemetry and drops identity labels |
| "Denominator = 0 means ratio = 0%." | `0/0` is undefined (`NaN`), never 0% |
| "Missing numerator always equals 0 errors." | Can mean broken exporter, ingest drop, or relabeling |
| "One slow Pod's p95 drags service p95 linearly." | Quantiles require aggregating bucket distributions first |
| "Classic histograms don't need `le` after `sum`." | Classic `histogram_quantile` requires `le` bounds |
| "Native histograms also need `le`." | Native samples embed distributions natively |
| "`up=1` proves labels and ratios are sound." | Scrape health does not validate query math |
| "Missing Grafana legend labels mean Prometheus lost them." | Panel transforms or aliases can hide existing labels |
| "`promtool check rules` verifies SLO accuracy." | Validates syntax/linting only |
| "Rule `health=ok` means business ratios are sound." | Valid PromQL can still implement wrong statistics |

## 52. Self-Check Questions

1. **What is default vector-vector matching?** One-to-one on identical labelsets.
2. **Does unmatched LHS in vector/vector division turn into 0?** No, it is dropped.
3. **Does `on(service)` compare `cluster`?** No.
4. **What does `ignoring(status)` exclude from the matching key?** The `status` label.
5. **Which side must be unique for `group_left`?** RHS (the one-side).
6. **Which side must be unique for `group_right`?** LHS (the one-side).
7. **Where does `group_left(team)` copy `team` from?** RHS/one-side.
8. **If RHS holds two `service_info` rows per key, does `group_left` fix it?** No.
9. **Query to catch duplicate RHS keys?** `count by(keys)(RHS) > 1`.
10. **Can `max by(...,team)` merge two distinct teams under one service?** No, separate keys remain per team.
11. **When should metadata join by Pod?** When ownership/metadata is genuinely Pod-level.
12. **Join compiles yet output drops some LHS services—check what?** Missing RHS rows, mismatched keys, and dropped unmatched entries.
13. **What does empty `on()` do?** Matches under an empty-label key, risking cardinality collisions.
14. **Does `sum(metric)` keep `service`?** No.
15. **What does `sum by(cluster,namespace,service)` keep?** Those listed labels (where present on inputs).
16. **Can `sum without(pod)` retain `status`?** Yes.
17. **What happens to `__name__` after vector division?** It is stripped.
18. **Does `up==bool 0` synthesize series for absent targets?** No.
19. **Does `count(up==bool 0)` count every active target?** Yes.
20. **What does `sum(up==bool 0)` measure?** Count of active targets reporting `up=0`.
21. **Does set `and` multiply values?** No, it retains matching LHS rows untouched.
22. **What does set `unless` find?** LHS rows lacking matching RHS keys.
23. **Error ratio for 90 reqs/9 errs and 10 reqs/5 errs?** 14%.
24. **Unweighted average of those two Pod ratios?** 30%, not the service ratio.
25. **How should service ratios be weighted?** By total requests/events.
26. **Is `avg_over_time` of per-minute ratios equal to the monthly ratio?** Not generally.
27. **Why compute `rate` before `sum`?** To handle per-series Counter resets accurately.
28. **Why is `rate(sum(counter))` broken?** Independent resets blend together or disappear.
29. **Does `resets` count Pod restarts directly?** No, it counts observed decreases per Counter series.
30. **Is `5xx/2xx` a total-request error ratio?** No.
31. **What does denominator=0 and numerator=0 produce?** `NaN`/undefined for matched float samples.
32. **What does an absent denominator yield in vector matching?** No match / empty vector.
33. **When is zero-filling numerators valid?** When traffic exists and the source contract confirms absent error series equals zero errors.
34. **Does `or vector(0)` preserve `service` scope?** No guarantee—it emits an unlabeled 0.
35. **Can `rate` be divided by `increase` for a ratio?** No, units mismatch (`1/s` vs interval count).
36. **Which label must classic histogram p95 preserve?** `le`.
37. **Is service p95 the average of Pod p95s?** No.
38. **Do native histograms require `le`?** No.
39. **Does `sum without(replica)` deduplicate HA?** No.
40. **Does `count by(service)(metric)` suffice to confirm duplicates?** No, check `status`/`method`/`pod` labels too.
41. **Is HTTP 200 `result:[]` a parser failure?** No.
42. **Both sides hold data yet query outputs empty—check what?** Matching labels, keys, and granularity.
43. **Besides `result`, what diagnostics does PromQL HTTP API return?** `errorType`, `error`, `warnings`, `infos`.
44. **Does rule `health=ok` prove SLO formulas are sound?** No.
45. **Alerts missing `namespace`—where do you fix?** Upstream aggregation/label mapping.
46. **During Pod autoscaling, is `on(service,pod)` automatically safe?** Only if Pod identity and RHS metadata stay unique.
47. **Does `group_left` ever reduce cardinality?** It preserves many-side rows rather than aggregating.
48. **When use `max(pod_ratio)`?** Diagnostics for worst Pod, never in place of weighted service ratios.
49. **Can changing labels reset alert `for` state?** Yes, because alert label identity changes.
50. **What three final proofs validate a fix?** Accurate numeric values, intact labelsets, and working downstream rules/alerts.

## 53. Production Acceptance Checklist for Queries and Rules

| Item | Acceptance standard |
|---|---|
| Business definition | Clarified whether computing ratio, rate, or histogram quantile |
| Numerator/denominator | Identical request population and time window |
| Counter semantics | `rate`/`increase` evaluated per Counter prior to aggregation |
| Query inputs | Both LHS and RHS contain samples at evaluation timestamp |
| Matching cardinality | Verified one-to-one, many-to-one, or one-to-many |
| Matching keys | Retains `tenant`/`environment`/`cluster`/`namespace`/`service` where required |
| Unique one-side | `count by(keys)(one-side) <= 1` across target scope |
| Metadata enrichment | `service_info` value and `owner`/`team` satisfy contract |
| Duplicate sources | HA remote-write and exporters never double-count |
| Missing matches | Explicit policy for unmatched/absent series without silent zeros |
| Comparison behavior | Clear distinction between `bool` and filtering comparisons |
| Set operators | `and`/`or`/`unless` used strictly for membership, not arithmetic |
| Aggregation keys | Required `service`/`namespace`/`tenant` labels survive output |
| `by` vs `without` | Reviewed impact of future added labels |
| Metric name | Accounted for `__name__` removal after arithmetic |
| Alert routing | `severity`/`team`/`namespace`/`service` intact post-recording rules |
| Per-Pod ratios | Never used unweighted Pod mean for request-weighted SLOs |
| Time weighting | Never used `avg_over_time` for event-weighted ratios |
| Positive denominator | Explicit handling for undefined/NoTraffic states |
| Absent numerator | Zero-filled only under proven source contract |
| No Data | Separate expected inventory and freshness monitors |
| Range selector | Window holds sufficient samples in valid units |
| Histograms | Classic preserves `le`; native uses histogram samples |
| Quantiles | Never average or sum Pod/Summary p95 quantiles |
| Histogram units | Seconds vs milliseconds verified consistent |
| Relabeling | No silent drops or schema drift across labels |
| OTel translation | `service.name`/`job`/`instance` mapped consistently |
| Remote backend | HA dedup and tenancy/query identities verified |
| API diagnostics | `status`, `errorType`, `warnings`, and `infos` reviewed |
| Rules API | Recording/alert rules loaded in expected groups |
| Rule health | Zero expression errors plus semantic tests passing |
| CI | `promtool check rules` and `promtool test rules` run |
| Ratio fixture | Includes 90/10 traffic-weighted test verifying 14% |
| Duplicate tests | Tests check one-side uniqueness (`> 1`) |
| Label tests | Tests confirm expected `environment`/`namespace`/`service` output |
| Reset tests | Tests include independent per-Pod Counter resets |
| No-data tests | Covers absent numerators and zero denominators |
| Histogram tests | Verifies bucket aggregation and quantile sanity |
| Performance | Cardinality and query latency remain within budget |
| Grafana | Panel transforms do not strip labels or drop data |
| Canary | Old vs new queries compared at identical timestamp/datasource |
| Rollback | Owner and recovery steps documented for rules/routing |
| Evidence | Query, timestamp, labels, versions, expected vs observed archived |

### 53.1. Investigation Report Template

```text
INCIDENT: prometheus-vector-matching-and-aggregation
OWNER: Observability/Service Team
ENVIRONMENT: <prod / staging>
DATASOURCE: <Prometheus URL or tenant, excluding tokens>
PROMETHEUS VERSION: <verified against binary>
EVALUATION TIME: <Unix timestamp/UTC>

SYMPTOM:
  Execution error / Empty vector / Lost labels / Wrong ratio / Histogram

INPUT CHECKS:
  LHS exists: PASS / FAIL / NOT_RUN
  RHS exists: PASS / FAIL / NOT_RUN
  Matching keys: <cluster,namespace,service,...>
  One-side uniqueness: PASS / FAIL / NOT_RUN
  Counter reset handling: PASS / FAIL / NOT_RUN
  Missing data policy: PASS / FAIL / NOT_RUN

RESULT:
  Expected sample value: <value and units>
  Observed sample value: <value and units>
  Expected output labels: <labelset>
  Observed output labels: <labelset>
  Query warnings/errors: <redacted>

CONSUMERS:
  Recording rule health: PASS / FAIL / NOT_RUN
  Alert labels/routing: PASS / FAIL / NOT_RUN
  Grafana labels/display: PASS / FAIL / NOT_RUN

REMEDIATION:
  Root cause: <matching / aggregation / ingestion / presentation>
  Change: <commit/version>
  Canary result: <PASS/FAIL>
  Rollback owner: <team>
  Blockers: <details or NONE>
```

**Do not mark PASS merely because syntax errors vanished.** A broken `avg` query executes cleanly; always verify **hand-calculated values, result labels, and statistical correctness** on concrete fixtures.

## 54. Official References

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): one-to-one, `on`, `ignoring`, `group_left`, `group_right`, uniqueness, arithmetic/comparison, `bool`, `and/or/unless`, `sum by/without`, and output labels.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `resets`, `histogram_quantile`, native histograms, and Counter aggregation caveats.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector types, staleness, lookback, metric/label selectors.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `/api/v1/rules`, `errorType`, warnings/infos.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `promql_expr_test`, fixtures, `fuzzy_compare`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group evaluation, labels, rule output/recording naming.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, `for`, labels/annotations, pending/firing.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules` and `test rules`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric units, suffixes, label conventions.
- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): aggregate-over-Counters, request ratios, SLO semantics.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, cumulative buckets, Summary quantile limitations.
- [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): schema compatibility, counter resets, merging.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labelset identity, time series.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): source/receiver pipelines, external labels, and backlogs.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape relabeling, external labels, `rule_files`, `metric_relabeling`.

**Key takeaway:** these three diagnostic steps are never interchangeable. **(1) Vector matching:** verify exact matching keys, one-side uniqueness, `on/ignoring`, and `group_left/right` direction. **(2) Labels:** define `environment/cluster/namespace/service` scope prior to `sum by/without`, join `team` metadata only from trusted unique sources, and prevent silent label loss. **(3) Aggregation/statistics:** handle Counter resets via `rate` before `sum`, compute **ratio of total events** rather than averaging Pod ratios, and merge histogram distributions before taking quantiles. A valid query **need not be statistically accurate**, and an empty query **need not imply missing source data**. Verify via hand-calculated fixtures, per-stage label inspections, `promtool`, and readbacks against live datasources while keeping runbooks and rollbacks current for SLO-critical rules.
