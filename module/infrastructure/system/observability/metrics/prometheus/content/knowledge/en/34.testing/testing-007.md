# Testing Vector Matching with Duplicate Keys or Missing Join Sides

## Lesson Objectives and Operational Problem

In the **Testing** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, PromQL does not perform relational database `JOIN` operations. When combining two **instant vectors** with arithmetic/comparison operators or set operators, Prometheus matches the **label set used as the join key at the exact evaluation timestamp**. If that label set is duplicated or one side has no matching series, the expression can **error**, **drop results**, or **misinterpret data**.

This is a very real operational risk: a Grafana panel shows `No data` even though applications are still emitting metrics; a recording rule stops updating after adding a replica/exporter; an error-rate alert disappears right when one side stops being scraped; or using `group_left` to “fix” duplicates inadvertently multiplies results wrongly.

**Questions to solve:** When is vector matching valid, when are keys duplicated, when does an operation have unmatched elements, and how do you write **repeatable test fixtures** to catch those cases before promoting PromQL/rules to production?

After this lesson, you will be able to:

1. Interpret **one-to-one**, **many-to-one**, **one-to-many**, and **many-to-many** matching cases.
2. Determine the effective matching key formed by `on(...)`, `ignoring(...)`, or default matching.
3. Verify **uniqueness** on the side assumed to be the “one side” before using `group_left`/`group_right`.
4. Understand `many-to-many matching not allowed`, `multiple matches for labels`, and `grouping labels must ensure unique matches` according to the running Prometheus version.
5. Build fixtures with **duplicate join keys caused by labels outside `on(...)`**, distinct from series duplicating the **entire labelset**.
6. Test **missing RHS**, **missing LHS**, **zero** values, `stale`, and partially missing groups.
7. Prove that `bool` **does not synthesize missing series** and `or vector(0)` does not magically create per-key zeros.
8. Use `count by(...)`, `group by(...)`, and `unless on(...)` as diagnostic queries.
9. Build test matrices for expected labels, values, and cardinality, rather than checking a single dashboard value.
10. Write `promtool test rules` with `input_series`, `promql_expr_test`, and `alert_rule_test`, distinguishing positive tests from negative evaluation-error tests.
11. Diagnose mismatches caused by `instance`/`job`, multiple clusters, HA replicas, `kube_*_info`, service discovery, and relabeling.
12. Design guardrails for **data presence** and **uniqueness** in recording/alerting rules without breaking the join itself.
13. Use the API, Grafana, and Prometheus rule state to distinguish `empty vector`, parse/evaluation errors, and HTTP transport errors.
14. Build a runbook to investigate missing data and duplicate labels, recovering rules without hiding real incidents.

This lesson uses examples in a **hypothetical staging environment**, aligned with the module topics covering scraping, labels, PromQL, recording/alerting rules, Grafana, and cardinality. No commands, configs, or unit tests were executed while authoring this document. In the test sections, `PASS` represents an **expectation for learners to verify themselves**, not an already-executed outcome. Version-dependent features are explicitly noted.

## 1. Vector Matching Model: Not a SQL JOIN

### 1.1. Matching Compares Two Instant Vectors

Suppose:
- The left-hand side contains error rates by `cluster,service,code`.
- The right-hand side contains total request rates by `cluster,service`.

We want to divide errors per status code by total requests for the same service:

```promql
service_error_rate5m
/
on (cluster, service)
group_left
service_request_rate5m
```

If the right-hand side has **exactly one series** per `(cluster,service)`, every error-code series on the left can share that denominator. If the right-hand side has **two series** sharing `(cluster,service)`, the operation cannot tell which denominator to use and must fail rather than silently picking one.

### 1.2. Cardinality Diagram

```mermaid
flowchart LR
    subgraph L["Left side: service_error_rate5m"]
      A["prod/checkout code=500, value=10"]
      B["prod/checkout code=404, value=4"]
      C["prod/billing code=500, value=2"]
    end
    subgraph R["Right side: service_request_rate5m"]
      X["prod/checkout value=100"]
      Y["prod/billing value=50"]
    end
    A --> X
    B --> X
    C --> Y
```

Expected results:
- Checkout/500: `10/100 = 0.10`.
- Checkout/404: `4/100 = 0.04`.
- Billing/500: `2/50 = 0.04`.

This is **many-to-one** because multiple series on the left share the key `(prod,checkout)`. Arithmetic requires `group_left`. Without declaring the relationship properly, repeated keys on one side trigger an error.

### 1.3. Join Key Definition Differs from Full Labelset

| Expression | What Forms the Key? | When Does It Easily Fail? |
| --- | --- | --- |
| `left / right` | Default matching: labelsets must match (excluding metric name handling) | Sides retain differing `instance`/`code` labels |
| `left / on(cluster,service) right` | Only `cluster,service` | Multiple series share `cluster,service` on one side |
| `left / ignoring(code) right` | All labels except `code`, per matching rules | Differing `instance`/`job` prevents matching |
| `left / on(cluster,service) group_left right` | `cluster,service`, many-left → one-right | **RHS** has two series sharing the key |
| `left / on(cluster,service) group_right right` | `cluster,service`, one-left → many-right | **LHS** has two series sharing the key |
| `left and on(cluster,service) right` | Checks key **existence** on RHS | Not division or data enrichment |
| `left unless on(cluster,service) right` | Keeps LHS **without** matching RHS key | Right tool to find missing RHS, not to zero-fill |

**An instant vector cannot contain two elements with identical full labelsets at the same timestamp.** When referring to “duplicate keys,” this lesson means two **series that differ in one or more labels** yet **collide once reduced to the matching labels**. For example, `instance="a"` and `instance="b"` can both carry `cluster="prod",service="checkout"`.

### 1.4. Not All Operators Permit Group Modifiers

Per PromQL documentation:
- `group_left` and `group_right` apply to **arithmetic, comparison, and specific special arithmetic operations** depending on version.
- Set operators `and`, `or`, `unless` **never use `group_left`/`group_right`**; they perform existence-based matching and permit multiple entries on each side.
- `on(...)`/`ignoring(...)` can be used across arithmetic, comparison, and set operators.
- With native histogram samples, some arithmetic/comparison combinations are invalid and elements may be dropped with annotations; do not diagnose every dropped item as “missing RHS.”

### 1.5. Failure Is Intentional to Protect Correctness

When two candidates exist on the “one” side, Prometheus **never chooses arbitrarily**, because the calculation would lack deterministic meaning. Common error messages include:

```text
found duplicate series for the match group ... on the right hand-side ...
many-to-many matching not allowed: matching labels must be unique on one side

multiple matches for labels: many-to-one matching must be explicit

multiple matches for labels: grouping labels must ensure unique matches
```

These illustrate **error categories**, not verbatim output for a single version. Label group formatting, errorType, and which side is cited vary with the expression and engine version. Never translate an “error message mentioning duplicate” into advice to blindly delete one series.

## 2. Baseline Test Dataset

### 2.1. Hypothetical Data Conventions

We use **precomputed 5-minute recording metrics**, since the focus here is **matching** rather than how `rate()` computes Counters. In a real system, numerators and denominators must be derived properly from Counters over the same time window.

```text
# A: left-hand side rates
service_error_rate5m{cluster="prod",service="checkout",code="500"}  10
service_error_rate5m{cluster="prod",service="checkout",code="404"}   4
service_error_rate5m{cluster="prod",service="billing",code="500"}    2

# B: right-hand side rates
service_request_rate5m{cluster="prod",service="checkout"}         100
service_request_rate5m{cluster="prod",service="billing"}           50
```

Each line represents **one sample at the same evaluation timestamp**. Values 10/100 are normalized samples/second; both sides share units so the resulting ratio is unitless.

### 2.2. Key and Result Table

| LHS Series | Key `cluster,service` | Matching RHS | Expected Value |
| --- | --- | --- | ---: |
| Checkout/code500 = 10 | prod/checkout | Checkout = 100 | 0.10 |
| Checkout/code404 = 4 | prod/checkout | Checkout = 100 | 0.04 |
| Billing/code500 = 2 | prod/billing | Billing = 50 | 0.04 |

With `on(cluster,service) group_left`, output of the **arithmetic** operation preserves labels from the many side (left), e.g.:

```text
{cluster="prod",service="checkout",code="500"} 0.10
{cluster="prod",service="checkout",code="404"} 0.04
{cluster="prod",service="billing",code="500"}  0.04
```

The metric name `__name__` **is dropped in vector/vector arithmetic**. When stored via a recording rule, the new series receives its name from `record:`, not from the inputs.

### 2.3. Inspecting Both Sides Before Joining

```promql
service_error_rate5m

service_request_rate5m

count by (cluster, service) (
  service_error_rate5m
)

count by (cluster, service) (
  service_request_rate5m
)
```

In this fixture, LHS `count by` for checkout = 2, and RHS checkout = 1. **Duplicate join keys on LHS are valid** for many-to-one matching with `group_left`. Only alert on duplication on the **side intended to be unique**, rather than applying `count > 1` mechanically everywhere.

### 2.4. Setting Test Conditions

To make tests meaningful, always record:
- Exact expression, `on/ignoring`, and `group_left/right`.
- Label sets **before** and **after** aggregation.
- `eval_time`, step/interval, lookback, and metric sources.
- Expected results: **labels, values, and series count**.
- Absence modes: `absent`, missing sample, `stale`, or numeric 0.
- Behavior on duplicates: **intentional error**, never “passes with one wrong series.”
- Prometheus version and sample types (float/native histogram) if relevant.

## 3. Mandatory Test Matrix Before Deployment

| Case | LHS State | RHS State | Operator/Matching | Expectation |
| --- | --- | --- | --- | --- |
| C01 | One LHS per key | One RHS per key | `on`, one-to-one | One output per key |
| C02 | Multiple LHS differing by `code` | One RHS per key | `on ... group_left` | Multiple valid outputs |
| C03 | One LHS per key | Multiple RHS differing by `instance` | `on ... group_right` | Multiple outputs when directional match is intended |
| C04 | Multiple LHS per key | One RHS, no group modifier | `on` | **Evaluation error** from uniqueness rule |
| C05 | Multiple LHS | Multiple RHS sharing key | `group_left` | **Evaluation error** from one-side duplicate |
| C06 | One LHS | Two RHS sharing key | `group_left` | **Evaluation error** |
| C07 | LHS has new key | RHS lacks that key | Arithmetic | LHS emits no matching output |
| C08 | LHS missing, RHS present | Arithmetic | No output for orphan RHS |
| C09 | LHS sample 0, RHS present | Division | Output equals 0 if denominator > 0 |
| C10 | LHS > 0, RHS 0 | Division | `+Inf` per floating-point semantics; guard needed |
| C11 | LHS and RHS mismatch on `job` | `ignoring`/`on` fixed | Matching | Outputs appear once key matches validly |
| C12 | Key collides across clusters | `cluster` omitted from `on` | Matching | Error or dangerous cross-cluster join |
| C13 | RHS has two HA replicas | Not deduped by schema | `group_left` | Error; never “pick one replica silently” |
| C14 | RHS missing at one timestamp | `stale`/lookback | Arithmetic | Output can disappear over time |
| C15 | One side missing | `bool` comparison | Boolean matching | **Empty result**, not auto-zero |
| C16 | RHS missing | `unless on(...)` | Set difference | Orphan LHS retained |
| C17 | RHS duplicated | `and on(...)` | Set intersection | Checks existence, no many-to-many arithmetic error |
| C18 | RHS has no series | `absent(...)` | Presence | One series with value 1 (per label rules) |
| C19 | Conflicting info labels | `group_left(team)` | Enrichment | Uniqueness/ambiguous team error; fix at source |
| C20 | Duplicate masked by `sum by` | Aggregated before join | Arithmetic | Query runs but can **double-count** |

This is a **test specification**, not already-executed cases. Exact values and errors must be verified against the binary/version running in your environment.

## 4. One-to-One: Verify Keys Before Adding Modifiers

### 4.1. Conditions

Given two vectors with strictly one series per `(cluster,service)`:

```promql
service_total_error_rate5m
/
on (cluster, service)
service_request_rate5m
```

In this fixture, each side must guarantee per-key uniqueness. If `service_total_error_rate5m` is a recording rule:

```promql
sum by (cluster, service) (
  service_error_rate5m
)
```

then checkout total errors = 14, requests = 100, ratio = 0.14; billing 2/50 = 0.04. **Do not** add `group_left` if post-aggregation sides are genuinely 1:1.

### 4.2. Default Matching Fails When Labelsets Differ

Example:

```text
a{cluster="prod",service="checkout",job="api"} = 10
b{cluster="prod",service="checkout",job="slo"} = 100
```

`a / b` (default matching) finds no pair because `job` differs. A fix could be:

```promql
a / on (cluster, service) b
```

or `ignoring(job)` **if all remaining labels genuinely match**. Avoid overly broad `ignoring(instance,job,namespace,cluster)` just to “force” matches; confirm you are not matching across distinct services or clusters.

### 4.3. Test Label Schema, Not Just Values

Two outputs sharing `value=0.1` with different labels can break dashboard aggregations or alert routing. With `promtool test rules`, check both `exp_samples.labels` and `value` to verify **series identity**. An alert dropping `team="payments"` because `group_left` omitted that label can misroute even if arithmetic stays right.

### 4.4. Quick Diagnostic Checks

```promql
count by (cluster, service) (service_total_error_rate5m) > 1

count by (cluster, service) (service_request_rate5m) > 1

count by (cluster, service) (service_total_error_rate5m)

count by (cluster, service) (service_request_rate5m)
```

Both `> 1` queries return an **empty vector** when all keys are unique **and metrics exist**; an empty vector can also mean the entire source is missing! Run `absent(...)`/`up`/expected inventory checks alongside them so you do not infer false “no duplicates” when metrics do not exist yet.

## 5. Duplicate Keys: Distinguishing Valid “Many” LHS from Broken “One” RHS

### 5.1. A Repeated Join Key Is Not Automatically a Data Bug

In the `service_error_rate5m` fixture:

```text
LHS key (prod,checkout):
  code=500 → 10
  code=404 → 4

RHS key (prod,checkout):
  value=100
```

The two left series **differ by `code`**. If the goal is per-code error ratio, this is a valid many-to-one relationship; use:

```promql
service_error_rate5m
/
on (cluster, service)
group_left
service_request_rate5m
```

This returns the three series shown in Section 2. `group_left` is a **cardinality declaration** allowing multiple left elements to share one right element, **not** an instruction to “skip duplicate checking.”

### 5.2. Test Intentionally Omitting `group_left`

```promql
service_error_rate5m
/
on (cluster, service)
service_request_rate5m
```

With 2 LHS series and 1 RHS series sharing the checkout key, one-to-one matching is violated. Depending on version, the engine reports an error like **multiple matches for labels: many-to-one matching must be explicit** or a related uniqueness error. This is a **negative test expecting evaluation failure**, not expecting ratios 0.10/0.04.

### 5.3. Duplicating the Right Side with Two Replicas

Suppose a new exporter/recording rule produces:

```text
service_request_rate5m{cluster="prod",service="checkout",source="replica-a"} 100
service_request_rate5m{cluster="prod",service="checkout",source="replica-b"} 100
```

Under `on(cluster,service)`, both RHS series share the **same key**. The `group_left` query above will fail because the **one** side (RHS) is not unique. Even when both values equal `100`, Prometheus never deduplicates them implicitly or picks one arbitrarily.

Check:

```promql
count by (cluster, service) (
  service_request_rate5m
) > 1
```

Expected output for the duplicate fixture: one sample with labels `cluster="prod",service="checkout"` and **value 2**. By default, `> 1` acts as a **filter** keeping the value 2 rather than returning 1 unless `bool` is added (with appropriate vector/scalar comparison output behavior).

### 5.4. Why `group_right` Is Not a Fix

A bad “workaround”:

```promql
service_error_rate5m
/
on (cluster, service)
group_right
service_request_rate5m
```

This switches the assumption to **one LHS, many RHS**, while checkout LHS actually has **two codes**. The true relationship remains many-to-many, invalid for arithmetic. Even if LHS were aggregated down to one series, `group_right` would yield **two ratios for two replicas** instead of a single service ratio, which may misrepresent the intended business identity.

**Fix at the source:** determine whether the duplicate comes from true HA replicas needing deduplication or two metrics with distinct meanings. Choose canonical sources/labels or proper aggregation **before** joining.

### 5.5. Error: “grouping labels must ensure unique matches”

Suppose the right side carries a `team` label you want copied to the output:

```promql
service_error_rate5m
/
on (cluster, service)
group_left(team)
service_request_rate5m
```

If RHS has multiple series per key, conflicting `team` values, or multiple matches yielding identical output labelsets, the engine can raise a uniqueness or grouping-label error. **Do not** copy `team` from the “one” side if it has **no unique value**. Check:

```promql
count by (cluster, service) (service_request_rate5m)

count by (cluster, service, team) (service_request_rate5m)
```

If a service genuinely involves multiple teams, establish a primary owner or clean data model rather than merely calling `max by(cluster,service,team)` and expecting uniqueness across `(cluster,service)`.

### 5.6. When Aggregation “Silences the Error” Yet Gives Wrong Numbers

Example:

```promql
sum by (cluster, service) (
  service_request_rate5m
)
```

If two replicas both scrape the **same 100 req/s**, the sum becomes **200 req/s**, halving the reported error ratio. Clean syntax and post-`sum` uniqueness **do not guarantee semantic correctness**.

Choosing an aggregation depends on **how the metric is produced**:
- `sum` is correct when series represent **disjoint traffic partitions** (independent shards/instances).
- `max` or `min` can work when HA duplicate metrics carry identical measurements, provided semantic uniqueness and replica lag policies are handled properly.
- Selecting one replica/canonical writer or using backend HA deduplication is another architectural option.
- Never use `max` to “pick” between mismatched label groups whose values differ because they represent distinct services or clusters.

### 5.7. Pre-Aggregation Verification Tests

Run these assertions before deciding to sum:

```promql
count by (cluster, service) (
  service_request_rate5m
)

count by (cluster, service) (
  service_request_rate5m
) > 1

count by (cluster, service, source) (
  service_request_rate5m
)
```

Inspect values per `source`/`instance`/`replica` alongside timestamps and rates; determine whether they duplicate the same workload or partition traffic that should be summed. **Never** apply a blanket “sum whenever duplicate” rule across every environment.

## 6. One-to-Many and `group_right`: Same Principle, Reversed Sides

### 6.1. Reversed Fixture

```text
# LHS: one per service
service_request_rate5m{cluster="prod",service="checkout"} 100

# RHS: many per code
service_error_rate5m{cluster="prod",service="checkout",code="500"} 10
service_error_rate5m{cluster="prod",service="checkout",code="404"} 4
```

Expression:

```promql
service_request_rate5m
/
on (cluster, service)
group_right
service_error_rate5m
```

Division stays in LHS/RHS order, producing `100/10=10` and `100/4=25`. **Do not** mistake these for 0.1/0.04 error ratios: `group_right` never reverses the operands. To compute error ratio, put errors on the left and requests on the right with `group_left` for readability.

### 6.2. Duplicate LHS When Using `group_right`

If `service_request_rate5m` contains two series `source=a/b` sharing `(cluster,service)`, the left “one” side loses uniqueness and the operation fails. Do not swap modifiers to rescue it; fix data ownership or semantic aggregation.

### 6.3. Output Labels Depend on Cardinality

With `group_right`, the many side sits on **RHS**. Distinguishing labels across error codes (such as `code`) are preserved on output to identify series. `group_right(label)` copies extra labels from the **one side (LHS)** onto the output.

Verify actual labels in tests instead of assuming from “right” syntax that every label survives regardless of operator. Arithmetic drops metric names; non-`bool` comparisons follow different rules for `__name__`.

## 7. Missing RHS: Arithmetic Drops Unmatched Series

### 7.1. Fixture Where RHS Loses the `billing` Service

Suppose:

```text
LHS:
  checkout/code500 10
  checkout/code404 4
  billing/code500 2

RHS:
  checkout 100
  # billing service_request_rate5m has no sample at query time
```

The `group_left` expression returns only the two checkout series; **billing/code500 disappears**. There is no default “cannot find RHS” error. That is why missing matches are more dangerous than duplicates: the query succeeds with **incomplete** results.

### 7.2. Three States That Must Never Be Conflated

| RHS State | Value / Series | During `left / right` | Operational Meaning |
| --- | --- | --- | --- |
| RHS = 100 present | Float sample 100 | Ratio produced | Data present |
| RHS = 0 present | Float sample 0 | `+Inf` or `NaN` depending on LHS | Zero denominator/traffic, not absent |
| No RHS present | **No element** | Orphan LHS dropped | Missing series / label mismatch / stale |
| RHS = NaN present | Float NaN | Can propagate NaN | Unusable / invalid data |
| RHS stale | Excluded after stale marker/lookback | Orphan LHS dropped | Freshness / scrape issue |

`+Inf`/`NaN` results under IEEE float zero semantics **are not cardinality errors**. On zero denominators, add tests/guards so dashboards do not plot infinite ratios as valid numbers.

### 7.3. `bool` Does Not Synthesize Zero for Unmatched Keys

Example:

```promql
service_error_rate5m
> bool on (cluster, service)
group_left
service_request_rate5m
```

For matched checkout, the comparison yields `0` or `1` (`10 > 100` is false → 0). **Billing without RHS still does not appear.** `bool` only turns comparison outcomes for **valid matched pairs** into 0/1; it does **not** perform an “outer join” creating samples for unmatched series.

### 7.4. `absent()` Does Not Report Per-Service Absence by Default

```promql
absent(
  service_request_rate5m{
    cluster="prod"
  }
)
```

If **any service** under that selector has a series, `absent()` returns an **empty vector**. It **does not** emit `billing=1` while checkout still reports data. Use `unless on(...)` against an expected inventory to catch missing keys, or run `absent` on a **sufficiently specific selector** (e.g., `service="billing"`) when checking known fixed services.

### 7.5. Keeping Left-Side Orphans for Inspection

```promql
service_error_rate5m
unless on (cluster, service)
service_request_rate5m
```

Expected output: one sample:

```text
{cluster="prod",service="billing",code="500"} 2
```

`unless` performs set difference: retaining LHS entries that **have no matching RHS key**. It performs no division and leaves value `2` untouched. If LHS has two error codes while RHS is missing, both codes are returned; aggregate with `group by` over the key labels if you only want one alert per service.

### 7.6. Finding RHS Orphans When LHS Is Missing

```promql
service_request_rate5m
unless on (cluster, service)
service_error_rate5m
```

In normal operation, requests may exist with **zero errors** (error metrics omitted by the exporter when no error events happen). That may be completely normal or indicate broken instrumentation; define the metric contract explicitly. Never page on “LHS missing” by default when zero HTTP 5xx errors is normal business state.

## 8. Missing LHS: Valid Zero or Missing Telemetry?

### 8.1. A Zero-Error Service May Not Export Error Series

Suppose:
- `service_request_rate5m{cluster="prod",service="checkout"}=100`.
- No `service_error_rate5m` exists for checkout because the exporter skips zero-error series.

If a dashboard needs **error ratio = 0** when **traffic > 0 and instrumentation is verified**, you can build a zero fallback derived from **the side whose key exists**:

```promql
(
  sum by (cluster, service) (
    service_error_rate5m
  )
  or on (cluster, service)
  (
    0 * service_request_rate5m
  )
)
/
on (cluster, service)
(
  service_request_rate5m > 0
)
```

For this expression to work safely:
- `service_request_rate5m` must be **unique** by `(cluster,service)`.
- `sum by (cluster,service)` of error series aggregates total service errors.
- `or on(...)` injects zero only when **RHS has the service** and LHS has no errors yet.
- `> 0` filtering (without `bool`) keeps positive request rates as denominators and drops non-positive denominators.
- This is **valid only** when absence of error series genuinely implies **zero errors**, not a downed exporter or failed scrape.

### 8.2. Why `or vector(0)` Does Not Provide Per-Service Zero-Fill

```promql
service_error_rate5m
or vector(0)
```

`vector(0)` creates **one unlabeled series** with value 0; it does not create a labeled series for `cluster=prod,service=billing`. When inputs span multiple services, output can gain an orphan unlabeled zero that dashboards cannot map to any service. Derive labeled fallbacks from an **expected inventory or denominator**.

### 8.3. Why Zero-Filling Every Missing RHS Is Dangerous

Suppose billing errors = 2 req/s while the request denominator disappears. Forcing RHS = 0 turns `2/0` into `+Inf`; forcing both numerator and denominator to 0 can make dashboards show 0 or NaN depending on the expression, **hiding a monitoring outage**.

**Rule:** Only zero-fill metrics whose “zero when absent” contract is defined and tested. For sides essential to SLO ratios or alerts, **missing data is a distinct quality signal**, never value 0.

### 8.4. Expectations for `NaN` and `Inf`

When denominator = 0:
- `positive / 0` → `+Inf` per IEEE 754.
- `0 / 0` → `NaN`.
- No denominator series → **no output**.
- If finite ratios are required, filter `denominator > 0` (filtering comparison) and alert separately on `denominator == 0` when abnormal.

Do not blindly apply `clamp_min(denominator,1)` to turn a tiny/zero denominator into a fake ratio without stating assumptions.

## 9. Duplicates from HA, `job`, `cluster`, and `info` Labels

### 9.1. HA Replicas Colliding on Logical Keys

Data:
```text
service_request_rate5m{
  cluster="prod",service="checkout",prometheus_replica="a"
} 100
service_request_rate5m{
  cluster="prod",service="checkout",prometheus_replica="b"
} 100
```

Joining on `(cluster,service)` sees **two RHS series with the same key**. This happens when two Prometheus replicas are queried through a long-term backend without HA deduplication enabled. Never “fix” it by switching to `group_right` or blindly stripping `prometheus_replica` system-wide.

Distinguish:
- **Replica metrics:** same workload collected twice; needs backend deduplication or canonical series selection.
- **Shards:** each source scrapes disjoint targets; summing may fit business semantics.
- **Distinct clusters:** separate systems sharing a `service` name with independent traffic; **keep the `cluster` label**.
- **Duplicate scrape targets:** two jobs scraping the same exporter; check SD/relabeling.

### 9.2. Omitting `cluster` Causes Cross-Cluster Joins

```promql
service_error_rate5m
/
on (service)
group_left
service_request_rate5m
```

If `service="checkout"` exists in both `cluster="prod-eu"` and `"prod-us"`, RHS contains two series for that `service` and fails with duplicates. Worse, if one cluster loses RHS, the remaining cluster's denominator can **match wrongly across clusters**. That **silent semantic error** is more dangerous than a duplicate failure.

**Fix:** join on `on(cluster,service)` (adding `namespace`, `environment`, or `tenant` whenever they belong to identity) and test cross-cluster collision fixtures.

### 9.3. Scrape `job` and `instance` Labels Can Break Matches

```text
service_error_rate5m{cluster="prod",service="checkout",job="app",instance="10.0.0.1:8080"} 10
service_request_rate5m{cluster="prod",service="checkout",job="recording",instance="prom-a:9090"} 100
```

Default matching finds no pairs. `on(cluster,service)` works **when the right side has already been properly aggregated to one value per service**. When multiple app instances exist on either side, choose appropriate cardinality and aggregation rather than dropping `instance` blindly on every vector.

### 9.4. Info-Metric Enrichment: Pick the Right Cardinality

Example:

```text
pod_cpu_usage_rate5m{cluster="prod",namespace="pay",pod="checkout-0",container="web"} 0.7
pod_info{cluster="prod",namespace="pay",pod="checkout-0",node="node-a"} 1
```

Enrichment:

```promql
pod_cpu_usage_rate5m
*
on (cluster, namespace, pod)
group_left(node)
pod_info
```

If `pod_info` has a single series per `(cluster,namespace,pod)`, output preserves `container="web"` and adds `node="node-a"`, with value `0.7 × 1 = 0.7`.

If a Pod info metric is scraped by two jobs/replicas, or reports both `node-a` and `node-b` during rollout/staleness overlap, RHS ceases to be unique. **Do not** use `sum by(pod,node)` as “dedup” when two distinct nodes remain under join key `pod`.

### 9.5. Guaranteeing Info Source Validity per Timestamp

Kubernetes-style info metrics can experience:
- A Pod scheduled earlier on node A, followed by a new Pod with the same name on node B.
- Delayed scrape/lifecycle stale markers.
- Two kube-state-metrics replicas exposing overlapping series with different `instance` labels.
- Missing `uid`/`namespace` causing distinct objects with identical pod names to merge.

Where Pod metrics expose `uid`, consider matching on `(cluster,namespace,pod,uid)` if both sides carry it cleanly and identity semantics align. Never join an old and new Pod sharing a name but different UIDs in historical data.

### 9.6. Diagnosing Info-Metric Uniqueness

```promql
count by (cluster, namespace, pod) (
  pod_info
) > 1

count by (cluster, namespace, pod, node) (
  pod_info
)

count by (cluster, namespace, pod, instance, job) (
  pod_info
)
```

When duplicates appear, diff labels and metric values before deciding how to aggregate or dedup. Especially before calling `group_left(node)`, verify **one authoritative node** exists per key at each timestamp.

## 10. Detecting Missing Sides Using Set Operators

### 10.1. `and`, `or`, `unless` Never Add or Divide Values

Given two instant vectors:
- `A and on(keys) B`: keeps elements of **A** that find at least one matching key in B; **values come from A**.
- `A unless on(keys) B`: keeps elements of **A** with no matching key in B; **values come from A**.
- `A or on(keys) B`: keeps all elements of A, appending elements of B whose keys are **absent** from A; performs no arithmetic.

These operators perform existence matching even when A or B contains multiple entries per key. **Never add `group_left` or `group_right` to `and/or/unless`**.

### 10.2. Bidirectional Checking Is Essential

To test whether both vectors cover the same `(cluster,service)` keyset:

```promql
group by (cluster, service) (
  service_error_rate5m
)
unless on (cluster, service)
group by (cluster, service) (
  service_request_rate5m
)
```

This returns keys present only on the left. Reversed:

```promql
group by (cluster, service) (
  service_request_rate5m
)
unless on (cluster, service)
group by (cluster, service) (
  service_error_rate5m
)
```

However, **having zero error requests** is often normal for healthy services. Comparing both keysets is therefore a structural diagnostic rather than an automatic alert. Use your data contract to establish which side is mandatory.

### 10.3. Using an Independent Expected Inventory Source

Suppose an inventory metric exists:

```text
service_expected{cluster="prod",service="checkout"} 1
service_expected{cluster="prod",service="billing"} 1
```

To detect a service lacking request-rate series:

```promql
service_expected
unless on (cluster, service)
service_request_rate5m
```

If billing drops from RHS, output is:

```text
{cluster="prod",service="billing"} 1
```

Crucially, `service_expected` must come from a **trusted independent inventory source**, not derived from the very `service_request_rate5m` metric that could disappear; if both vanish simultaneously, the check catches nothing.

### 10.4. `group` Is Existence Projection, Not Value Deduplication

```promql
group by (cluster, service) (
  service_error_rate5m
)
```

`group by` returns 1 for each key group with at least one sample, regardless of sample numeric value. It excels at comparing **keysets**, and should not be used to aggregate traffic because original numeric values are discarded.

`count by(...)` answers **cardinality tests**, whereas `group by(...)` answers **presence tests**. They answer distinct questions, and thorough test suites use both.

### 10.5. Per-Key Absence vs. Global `absent(metric)`

```promql
absent(
  service_request_rate5m{cluster="prod",service="billing"}
)
```

With a narrow selector, `absent` emits 1 when billing lacks samples. In contrast:

```promql
absent(service_request_rate5m{cluster="prod"})
```

returns empty as long as checkout still reports; **it does not enumerate every missing service**. For dynamic service fleets, `unless on(...)` against an inventory metric is typically the better pattern.

### 10.6. `absent_over_time` Evaluates Across a Full Window

```promql
absent_over_time(
  service_request_rate5m{
    cluster="prod",
    service="billing"
  }[10m]
)
```

This returns 1 only when zero samples appear anywhere in the **10-minute window** for that selector. It does not assert “this service has no sample at the current timestamp” if samples existed minutes earlier. To monitor dynamic service/tenant inventories, use recorded metrics and `unless` over appropriate windows rather than putting `absent_over_time` on a broad selector hoping for per-service alerts.

### 10.7. Zero Samples Still Count as “Present”

If `service_request_rate5m{cluster="prod",service="billing"}=0`:
- `absent(...)` returns empty.
- `group by(cluster,service)(...)` returns 1.
- `service_expected unless ...` does not return billing.
- Ratio division can yield `NaN`/`+Inf` on zero denominators.

Hence **two independent assertions** are needed:
1. Presence: does the key exist?
2. Numeric validity: is the value positive, finite, and semantically sound?

## 11. Output Labels, Collisions, and Sample Types Must Also Be Tested

### 11.1. Operator Output Is More Than Just a Number

Enrichment example:

```promql
pod_cpu_usage_rate5m
*
on (cluster, namespace, pod)
group_left(node)
pod_info
```

Expected output assertions must verify:
- `cluster="prod"`.
- `namespace="pay"`.
- `pod="checkout-0"`.
- `container="web"` (many-side label).
- `node="node-a"` (label copied from one-side RHS).
- Value = 0.7 per fixture.

If `node` is dropped or flips to `node-b`, the query can still run yet produce **wrong** cost/placement/SLO attribution.

### 11.2. Label Rules Between `on` and `group_left(...)`

Example:

```promql
pod_cpu_usage_rate5m
*
on (cluster, namespace, pod)
group_left(node)
pod_info
```

`node` is copied from the one-side because it is listed in `group_left(node)`. Do not write `on(cluster,namespace,pod,node) group_left(node)`: PromQL forbids listing the same label in both `on` and `group_left`. If the left side already carries a conflicting `node` label, establish the label contract before enriching.

### 11.3. Failures Caused by Non-Unique Output Labels After Copying

Matching can fail with “multiple matches for labels: grouping labels must ensure unique matches” when multiple matched pairs produce indistinguishable output labelsets. With `group_left`, never assume adding the modifier lets you copy arbitrary labels safely; both one-side uniqueness and output labelset uniqueness must be verified.

### 11.4. `bool` Changes Output Values, Not Cardinality

```promql
service_total_error_rate5m
> bool on (cluster, service)
service_request_rate5m
```

Where a **valid matched pair exists**, output is 1 if true and 0 if false; unmatched elements are still dropped. For vector-to-vector comparisons, metric names and output labels follow specific rules across `bool`, `on`, and `group_right`; assert both labels and numeric values.

### 11.5. Floats vs. Native Histograms

Some environments expose **native histogram samples**. Arithmetic between histograms and floats or other histograms follows dedicated rules; incompatible combinations can **drop elements** and emit info/warn annotations rather than numeric ratios.

For histogram-related tests:
- Know whether inputs are floats or native histograms at that timestamp.
- Do not extrapolate float fixture behavior onto native histograms for every operator.
- Inspect API annotations/warnings/infos when present.
- For error ratios, standard practice often uses `rate(..._count)` or derived float metrics where instrumentation matches.

### 11.6. Semantic Bugs That Tests Must Catch

| Result | Runs Without Error? | Correct? |
| --- | --- | --- |
| Ratio 0.10 with complete labels | Yes | Yes, if denominator is valid |
| Ratio 0.05 because two HA replicas were `sum`med | Yes | **Wrong** (double-counted denominator) |
| Ratio 0.10 missing routing label `team` | Yes | Potentially broken routing |
| Checkout joined with another cluster's denominator | Possible | **Wrong** |
| Billing disappears because RHS is missing | Yes | **Incomplete** |
| Join returns `many-to-many` error | No | Constraint caught properly |
| `bool` returns 0 on false match | Yes | Correct |
| `bool` emits no sample on unmatched side | Yes | Correct per semantics |

**Engineering standard:** Tests asserting only `value` while ignoring `labels`, `cardinality`, and `presence` miss the most consequential vector-matching failures.

## 12. Positive Unit Tests with `promtool test rules`

### 12.1. Required Structure

Prometheus provides `promtool test rules <test.yml>` to execute fixture tests **without launching a Prometheus Server**. Test files define:
- `rule_files`: recording/alerting rule files to load.
- `evaluation_interval`: evaluation cycle.
- `tests[]`, `interval`, `input_series`, and `values`.
- `promql_expr_test[]` with `expr`, `eval_time`, and `exp_samples`.
- `alert_rule_test[]` with `alertname`, `eval_time`, and `exp_alerts`.

`exp_samples` checks **every sample** at the test timestamp, including labels and values. To verify empty output, use `exp_samples: []` per supported schema version.

### 12.2. Example Recording Rule File `join-rules.yml`

```yaml
groups:
  - name: service-matching
    interval: 1m
    rules:
      - record: app:http_error_ratio:by_code
        expr: |
          service_error_rate5m
          /
          on (cluster, service)
          group_left
          service_request_rate5m
```

**This is a standalone rule snippet in the lesson, not yet created or executed in a live workspace.** Input metrics are **precomputed**; real setups must process Counters and `rate` windows before recording ratios. Run `promtool check rules join-rules.yml` to verify syntax before testing; passing syntax checks does not verify runtime uniqueness.

### 12.3. File `join-rules.test.yml` with Three Test Cases

```yaml
rule_files:
  - join-rules.yml

evaluation_interval: 1m

tests:
  - name: happy-path-many-left-one-right
    interval: 1m
    input_series:
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="500"}'
        values: '10 10 10'
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="404"}'
        values: '4 4 4'
      - series: 'service_error_rate5m{cluster="prod",service="billing",code="500"}'
        values: '2 2 2'
      - series: 'service_request_rate5m{cluster="prod",service="checkout"}'
        values: '100 100 100'
      - series: 'service_request_rate5m{cluster="prod",service="billing"}'
        values: '50 50 50'

    promql_expr_test:
      - expr: app:http_error_ratio:by_code
        eval_time: 1m
        exp_samples:
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="500"}'
            value: 0.10
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="404"}'
            value: 0.04
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="billing",code="500"}'
            value: 0.04

  - name: missing-rhs-drops-only-orphan
    interval: 1m
    input_series:
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="500"}'
        values: '10 10 10'
      - series: 'service_error_rate5m{cluster="prod",service="billing",code="500"}'
        values: '2 2 2'
      - series: 'service_request_rate5m{cluster="prod",service="checkout"}'
        values: '100 100 100'

    promql_expr_test:
      - expr: app:http_error_ratio:by_code
        eval_time: 1m
        exp_samples:
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="500"}'
            value: 0.10

  - name: zero-numerator-is-not-absent
    interval: 1m
    input_series:
      - series: 'service_error_rate5m{cluster="prod",service="checkout",code="500"}'
        values: '0 0 0'
      - series: 'service_request_rate5m{cluster="prod",service="checkout"}'
        values: '100 100 100'

    promql_expr_test:
      - expr: app:http_error_ratio:by_code
        eval_time: 1m
        exp_samples:
          - labels: 'app:http_error_ratio:by_code{cluster="prod",service="checkout",code="500"}'
            value: 0
```

Test 1 verifies **valid many-to-one matching**. Test 2 verifies **missing RHS drops billing per semantics** instead of assigning fake zero. Test 3 verifies **zero LHS is a valid sample**.

### 12.4. How Learners Run Tests (in Authorized Environments)

```bash
promtool check rules join-rules.yml
promtool test rules join-rules.test.yml
```

Keep both files in the same directory, or adjust `rule_files` paths accordingly. `promtool` must match the PromQL features/version in use; a passing test file does not prove production Prometheus scrapes the expected labels without SD/federation/HA duplicates.

### 12.5. Testing Both Sides Missing

To assert a query returns zero elements, use a fixture lacking `service_request_rate5m` and test:

```yaml
promql_expr_test:
  - expr: app:http_error_ratio:by_code
    eval_time: 1m
    exp_samples: []
```

This is a **fragment added to a test case with suitable `input_series`**, not a standalone test file. With `exp_samples: []`, the test checks for an **empty vector** instead of a zero sample. Never use expected value 0 to stand in for empty.

### 12.6. Limits of Testing Only One Timestamp

A test at `eval_time:1m` is insufficient:
- A source might vanish at minute 3 and recover at minute 4.
- `stale` and lookback can change instant vector contents over time.
- A rollout duplicate might only overlap for 30 seconds.
- HA replicas can have staggered timestamps.
- Recording rules have `for` durations and varying evaluation timing.

Test **multiple timestamps and boundary fixtures**, covered in the next sections.

## 13. Negative Tests When Joins Cause Evaluation Errors

### 13.1. Do Not Invent an `exp_error` Field in `promql_expr_test`

In the published `promtool test rules` unit-test schema, `promql_expr_test` accepts `expr`, `eval_time`, and `exp_samples`—there is **no standard `exp_error` mechanism for asserting an expected error while letting the suite PASS**. Therefore:
- Use standard unit tests to validate **valid inputs** and **expected outputs**.
- Use unit tests on **uniqueness diagnostic queries** to catch duplicate fixtures without executing the failing join.
- Use a separate **integration test/harness running a PromQL engine with test data** to verify the HTTP API returns an **evaluation error** on intentional bad joins.
- Running `promtool test rules` against a failing recording rule can return a non-zero exit code; **never represent a non-zero failure as a PASS of the main rule test suite**.

### 13.2. Diagnostic Rule for Key Duplication (No Join)

Example file `duplicate-guard.rules.yml`:

```yaml
groups:
  - name: vector-match-guards
    interval: 1m
    rules:
      - alert: DuplicateRequestRateJoinKey
        expr: |
          count by (cluster, service) (
            service_request_rate5m
          ) > 1
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "Duplicate RHS key found"
```

Because this rule performs no arithmetic join, even when RHS contains duplicates it **can evaluate cleanly and count the duplicates**. `for: 0m` transitions the alert straight to firing upon evaluation, whereas `for: 5m` may suit production to damp flapping once metric lifecycles are understood.

### 13.3. Testing Duplicate Detection as a Positive Assertion

Example file `duplicate-guard.test.yml`:

```yaml
rule_files:
  - duplicate-guard.rules.yml

evaluation_interval: 1m

tests:
  - name: duplicate-rhs-is-detected
    interval: 1m
    input_series:
      - series: 'service_request_rate5m{cluster="prod",service="checkout",source="a"}'
        values: '100 100 100'
      - series: 'service_request_rate5m{cluster="prod",service="checkout",source="b"}'
        values: '100 100 100'

    promql_expr_test:
      - expr: |
          count by (cluster, service) (
            service_request_rate5m
          ) > 1
        eval_time: 1m
        exp_samples:
          - labels: '{cluster="prod",service="checkout"}'
            value: 2

    alert_rule_test:
      - eval_time: 1m
        alertname: DuplicateRequestRateJoinKey
        exp_alerts:
          - exp_labels:
              cluster: prod
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Duplicate RHS key found"
```

Illustrative commands:

```bash
promtool check rules duplicate-guard.rules.yml
promtool test rules duplicate-guard.test.yml
```

The expected result is **the duplicate-detection alert firing**, not ratios around 0.1. Omit `join-rules.yml` from `rule_files` here because the failing join recording rule would error during fixture evaluation before diagnostic assertions run.

### 13.4. Testing Evaluation Errors via the Prometheus API

In an **authorized staging environment** loaded with the same duplicate fixture in a test Prometheus dataset, execute an instant query:

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=service_error_rate5m / on(cluster,service) group_left service_request_rate5m'
```

Expected response shape (illustrative example, not captured output):

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "found duplicate series for the match group ... matching labels must be unique ..."
}
```

The HTTP status code for evaluation errors is typically **422 Unprocessable Entity**, though exact codes/messages depend on version. Integration tests should assert:
- `status="error"`, never `status="success"`.
- `errorType` matches the execution/evaluation error class.
- The message references uniqueness/matching and the offending key.
- No ratio is silently fabricated.
- Diagnostic uniqueness queries return complete data.

**Important note:** `input_series` inside `promtool test rules` **does not load data into a running Prometheus instance**. To test via the API, feed matching series into a test server through supported mechanisms (managed exporter, staging fixture, or import pipeline). Never query production and claim you ran a negative test whose data only exists on paper.

### 13.5. Avoid Overly Brittle Error String Assertions

Do not assert exact verbatim error messages because:
- Prometheus versions adjust wording.
- Listed labelset/series ordering can vary.
- Punctuation and key formatting differ across engines/APIs.
- Errors may cite “right-hand-side” or “grouping labels must ensure unique matches” depending on expression.

Check **error category**, **key names**, response type, and failure behavior; preserve the full error string in diagnostic logs for operators without making tests fragile on punctuation.

### 13.6. A Good Test Suite Has Two Independent Tracks

```mermaid
flowchart TD
  CASE["Fixtures sharing labels and samples"] --> GOOD["Valid matching fixture"]
  CASE --> BAD["Intentional duplicate fixture"]
  GOOD --> UNIT["promtool test rules: values, labels, cardinality"]
  BAD --> GUARD["promtool test rules: count by key > 1"]
  BAD --> API["Isolated PromQL API integration: expect execution error"]
  UNIT --> REVIEW["Correctness review"]
  GUARD --> REVIEW
  API --> REVIEW
```

**Engineering discipline:** Do not confuse a **passing test** (valid inputs producing expected outputs) with a **test expecting the engine to fail** because a cardinality invariant was violated.

## 14. Time-Based Testing: Missing Samples, Staleness, and Lookback

### 14.1. An Instant Vector Is a Point-in-Time Snapshot

PromQL binary vector matching runs across **the series present in each instant vector at the evaluation timestamp**. A service having RHS at 10:00 and losing it at 10:04 is not guaranteed identical join behavior at both timestamps.

This impacts:
- `/api/v1/query?time=...`.
- Each step of `/api/v1/query_range`.
- `recording rules` / `alerting rules` evaluations.
- Unit tests using `eval_time:1m` and `eval_time:3m`.

A join working at T0 can turn empty at T1 and fail with duplicates at T2 during a rollout. Testing a single snapshot never proves pipeline stability.

### 14.2. `_` and `stale` Behave Differently in `promtool`

`promtool test rules` input values support:
- `_`: **missing sample** at that slot.
- `stale`: **staleness marker**; the series ceases to appear in instant vectors after the marker under engine semantics.
- `1+0x3`: shorthand for four samples equal to 1.

Each notation behaves differently:
- If one scrape is missing **without a stale marker**, instant selectors can still pick a preceding sample within the lookback window.
- With a stale marker, instant selectors will not continue reusing the pre-marker sample as current data.
- `absent_over_time` may not yet return 1 while older valid samples remain in the historical window.

Never write a test assuming “`_` means RHS vanishes instantly” without factoring in lookback and staleness.

### 14.3. Temporal Unit Test Pattern

Example **`tests[]` fragment** (not a full test file):

```yaml
- name: rhs-becomes-stale
  interval: 1m
  input_series:
    - series: 'join_lhs{cluster="prod",service="checkout"}'
      values: '10 10 10 10'
    - series: 'join_rhs{cluster="prod",service="checkout"}'
      values: '100 100 stale _'

  promql_expr_test:
    - expr: 'join_lhs / on(cluster,service) join_rhs'
      eval_time: 1m
      exp_samples:
        - labels: '{cluster="prod",service="checkout"}'
          value: 0.10

    - expr: 'join_lhs / on(cluster,service) join_rhs'
      eval_time: 2m
      exp_samples: []
```

Test checkpoint: at `1m`, RHS is present; at `2m`, RHS carries a stale marker so the matched pair disappears. Do not assume an alert with `for:5m` will fire after a single missing slot; test alerting rule state transitions explicitly.

### 14.4. Missing One Sample Does Not Immediately Empty the Instant Vector

Another fixture:

```yaml
- name: missing-scrape-without-explicit-stale
  interval: 1m
  input_series:
    - series: 'join_lhs{cluster="prod",service="checkout"}'
      values: '10 10 10 10'
    - series: 'join_rhs{cluster="prod",service="checkout"}'
      values: '100 100 _ _'
```

At `2m`, depending on lookback semantics and the most recent timestamp, the instant selector may still return `100` from `1m` (if not stale and within lookback). **Never assert `exp_samples: []` blindly.** Verify binary version, `--query.lookback-delta`, and staleness behavior before locking assertions.

### 14.5. Range Queries Can Yield Different Results Across Steps

Example timeline:
- 12:00: RHS present, checkout ratio = 0.1.
- 12:01: RHS present, ratio = 0.1.
- 12:02: RHS stale, checkout disappears.
- 12:03: RHS still missing, checkout absent.
- 12:04: RHS returns, checkout ratio = 0.1.

Grafana may display a **gap**, yet that gap might stem from **label mismatch, staleness, scrape outage, or explicit filtering**—not zero business errors. Tests must inspect raw series per step alongside `up`/target availability.

### 14.6. Time Alignment of `rate()` and Recording Rules

If denominator is:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

and numerator is:

```promql
sum by (cluster, service, code) (
  rate(http_errors_total[5m])
)
```

both expressions must evaluate at the **same query timestamp/step**. A range selector can lack sufficient samples for `rate()` initially or right after an outage, leaving one side empty even though raw Counters previously existed. Do not test raw `up` alone while neglecting window prerequisites and Counter reset handling.

### 14.7. Purposeful Testing with `offset` and `@`

`offset` and `@` shift one side to a different timestamp:

```promql
service_error_rate5m
/
on (cluster, service)
service_request_rate5m offset 5m
```

This **intentionally creates a time shift**; a series whose labels changed or went stale over those 5 minutes can produce different matches or mismatches. Never use `offset` as a “band-aid” for missing RHS without an explicit historical-comparison objective.

### 14.8. Testing High-Cardinality Churn

When thousands of Pods turn over continuously, metrics carrying `pod`/`uid` can:
- Keep both old and new Pods alive simultaneously under the same service key.
- Become stale at slightly skewed times across scrape jobs.
- Trigger transient duplicates right when a recording rule evaluates.
- Cause a service's cardinality to be 1 at rest and 2 during rollouts.

Tests should include a **rollout overlap fixture**, not just steady state. If enriching from `pod_info`, consider including `uid` in keys or filtering properly by owner/pod phase; establish correctness before optimizing queries.

## 15. Property-Based and Metamorphic Tests: Checking Key Invariants

### 15.1. Define Explicit Invariants

For the per-code error ratio example:
- **I1 (RHS uniqueness):** for every `(cluster,service)`, RHS has at most one series in the queried vector.
- **I2 (LHS cardinality):** LHS may have multiple `code` series per key without duplicating full series identities.
- **I3 (Expected coverage):** a service reporting error rates without a request denominator must be flagged as missing data.
- **I4 (Correctness):** every output ratio equals `numerator/denominator` when `denominator > 0`.
- **I5 (Isolation):** never match across differing `cluster/namespace/tenant` boundaries when identity requires isolation.
- **I6 (Label preservation):** outputs retain all labels needed for dashboards and alert routing.
- **I7 (Version):** operators and sample types are supported by the target binary/test engine.

### 15.2. Metamorphic Test 1 — Adding an Off-Key Label to RHS

Valid fixture:

```text
request{cluster="prod",service="checkout",source="a"} 100
```

Add another series differing only on `source`:

```text
request{cluster="prod",service="checkout",source="b"} 100
```

Under `on(cluster,service) group_left`, expect a uniqueness error **even though values are equal**. If a post-aggregation query keeps returning the same ratio, check whether aggregation intentionally deduplicated the sources and matches your semantic contract.

### 15.3. Metamorphic Test 2 — Mutating a Key Label

Change RHS `cluster` from `prod` to `staging` while keeping `service="checkout"`. Under `on(cluster,service)`, prod/checkout must **disappear** or appear as an orphan, never borrowing staging's denominator.

If the query still outputs a prod/checkout ratio, check whether someone accidentally wrote `on(service)` or stripped `cluster` during normalization.

### 15.4. Metamorphic Test 3 — Removing One Key's RHS

When removing billing's request denominator:
- Checkout outputs **stay unchanged**.
- Billing outputs drop out of the arithmetic join.
- `service_error_rate5m unless on(cluster,service) service_request_rate5m` surfaces billing.
- `service_expected unless on(...) service_request_rate5m` surfaces billing (if inventory exists).
- Unaffected keys retain exact labels and values.

If removing one key's RHS makes **all services** vanish, look for mis-scoped aggregations, filters, or `absent` logic.

### 15.5. Metamorphic Test 4 — Adding a New Code on the Many Side

Add:

```text
service_error_rate5m{cluster="prod",service="checkout",code="429"} 3
```

With `group_left` and one checkout RHS = 100:
- A new `code="429"` output appears with ratio 0.03.
- `code="500"` and `code="404"` outputs stay unchanged.
- RHS uniqueness stays intact.
- Output cardinality rises by exactly 1 without multiplying RHS series.

If adding a code triggers a duplicate error, check whether **`group_left` was forgotten** or another expression caused output-label collisions.

### 15.6. Metamorphic Test 5 — Zero, NaN, and Zero Denominator

Test each case separately:
- Error code500 = 0, denominator 100 → result 0.
- Error code500 = 10, denominator 0 → result `+Inf` or **filtered out** when guarded by `denominator > 0`.
- LHS missing, denominator 100 → default join produces no result for the key; zero fallback only if policy allows.
- LHS missing, RHS missing → must not fabricate a service key.
- Float NaN → verify chart/alert behavior and never confuse NaN with absent.

Assign distinct expected outputs rather than collapsing everything to 0.

### 15.7. Metamorphic Test 6 — Multi-Source Rollout Window

Suppose during a rollout, RHS transitions from one exporter to two exporters:
- Before rollout: `count by(key)=1`, join succeeds.
- Overlap: `count=2`, join fails (absent valid dedup).
- After rollout: `count=1`, join recovers.

A pipeline monitoring “RHS count > 1” diagnoses root causes far better than rule failures alone. Test timestamps before, during, and after rollout.

### 15.8. No New Property-Based Library Needed to Catch Core Bugs

You can implement this invariant matrix using:
- `promtool test rules` for positive, zero, missing, and temporal fixtures.
- A lightweight API-reading runner/harness for negative fixtures in a **staging test TSDB**.
- CI assertions verifying expected labels, counts, and errorType.
- PromQL guard alerts running on live data alongside expected inventory.

Choose tools compliant with project rules; **do not run Python/Gradle or build test runners inside STEP 4 worker tasks**. This lesson strictly defines test methodology for learners or Prime to execute in dedicated verification phases.

## 16. Guardrails in Recording and Alerting Rules

### 16.1. Separate Diagnostic Rules from Business Rules

If the primary recording rule:

```promql
service_error_rate5m
/
on (cluster, service)
group_left
service_request_rate5m
```

encounters duplicate RHS and **fails evaluation**, any alert depending on **that broken expression** may stop producing series too. Independent guards must therefore use **join-free** expressions to validate input invariants.

### 16.2. Alert on Duplicate “One” Side

```yaml
groups:
  - name: vector-matching-data-integrity
    interval: 1m
    rules:
      - alert: DuplicateRequestRateJoinKey
        expr: |
          count by (cluster, service) (
            service_request_rate5m
          ) > 1
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Duplicate denominator key: {{ $labels.cluster }}/{{ $labels.service }}"
          description: >-
            RHS service_request_rate5m has more than one series
            for the same (cluster,service). Inspect job,
            instance, replica, target discovery, and aggregation.
```

**`for: 5m` is illustrative only**: short rollout duplicates resolving under 5m will not fire this alert even though business rules still fail during the overlap. If SLOs demand catching transient duplicates immediately, adjust rule intervals/policies while accepting the noise trade-off.

### 16.3. Alert on Expected Service Missing Denominator

Assuming an independent `service_expected` inventory metric:

```yaml
groups:
  - name: service-metrics-coverage
    interval: 1m
    rules:
      - alert: ExpectedServiceRequestRateMissing
        expr: |
          service_expected
          unless on (cluster, service)
          service_request_rate5m
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Missing denominator: {{ $labels.cluster }}/{{ $labels.service }}"
          description: >-
            Inventory includes service without matching
            service_request_rate5m. Check scraping,
            relabeling, staleness, and rate window.
```

If `service_expected` disappears within the same failure domain, this alert **may not fire**. Rely on external observers, `up`, and inventory health checks as well. Never generate `service_expected` from the denominator itself and treat it as independent detection.

### 16.4. Checking Zero Denominator vs. Missing Denominator

```promql
service_request_rate5m == 0

service_expected
unless on (cluster, service)
service_request_rate5m
```

These report two distinct anomalies:
- `== 0`: sample is **present** with value zero.
- `unless`: sample is **absent** for that key.

Off-peak services at night can legitimately have `denominator == 0`. Page only when paired with business expectations (scheduled traffic windows, synthetic checks, or SLO criteria).

### 16.5. Dedicated Guard for Failing Recording Rules

Monitor (verify against your Prometheus version):
- `prometheus_rule_evaluation_failures_total`: evaluation failures.
- `prometheus_rule_group_iterations_missed_total`: missed evaluations.
- `prometheus_rule_group_last_duration_seconds`: rule group runtime.
- `prometheus_rule_group_interval_seconds`: configured interval.
- `/api/v1/rules`: rule state, lastError, and health where exposed.

Run rule diagnostics on a sufficiently independent monitoring path. If the **same Prometheus** suffers overload or query-engine errors, its self-monitoring alert rules may stop evaluating; monitor the server from an **HA replica or external Prometheus**.

### 16.6. Conditional Deduplication Strategies

You can introduce a normalizing recording rule, e.g.:

```promql
max by (cluster, service) (
  service_request_rate5m
)
```

**Valid only** if the data contract proves multiple series are replicas of the **same logical metric**; if two instances actually serve distinct traffic, `max` undercounts the total. If one service spans two regions without a `region` label in the key, this aggregation can hide an entire failure domain.

Another option:

```promql
sum by (cluster, service) (
  service_request_rate5m
)
```

is valid only when data sources represent **disjoint partitions to be added**, never HA duplicates. Choose aggregations from semantic testing—never as a trick to “silence PromQL errors” blindly.

### 16.7. Testing Recording Rule Output Labels

If the expression produces `cluster,service,code`, the recording rule:

```yaml
- record: app:http_error_ratio:by_code
  expr: |
    service_error_rate5m
    /
    on (cluster, service)
    group_left
    service_request_rate5m
```

must have full `exp_samples.labels` tests. Downstream alerts routing by `service`/`team`/`cluster` must verify those labels survive recording intact and are not overwritten improperly by rule labels.

### 16.8. Never Cram Data-Quality Guards and Symptom Alerts into One Unreadable Expression

Avoid writing one monolithic alert expression that checks duplicates, fills zeros, divides, holds stale values, and evaluates SLOs simultaneously. Separate:
1. **Input source health**.
2. **Per-key uniqueness**.
3. **Expected-key coverage**.
4. **Numeric ratio / business SLO**.

When one layer breaks, responders immediately know why instead of staring at “No data.”

## 17. Reading HTTP API and Grafana Responses to Distinguish Errors from No Data

### 17.1. Successful Query Returning an Empty Vector

An instant query finding no matching pairs can return **HTTP 200** like:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

This is a **condensed example**, not a captured production response. It means PromQL evaluated cleanly to **an empty vector**, not necessarily that a target is down. Distinguish:
- No common keys under `on/ignoring`.
- One side vanished or went stale.
- Pre-/post-join filters removed every value.
- Query evaluation timestamp falls outside retention or before any series existed.
- Type/operator rules dropped histogram elements (potentially with annotations).

### 17.2. Matching Errors Are Evaluation Errors, Not Empty Vectors

When one-side duplicates violate cardinality, the HTTP API can return:

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "found duplicate series for the match group ... many-to-many matching not allowed ..."
}
```

Prometheus HTTP APIs usually return status **422** for evaluation errors, though exact codes and wording vary by version and gateway. Record the **HTTP status**, JSON `status`, `errorType`, `error`, and exact expression. A reverse proxy returning 502/504 indicates an upstream issue, not automatically duplicate matching.

### 17.3. Querying an Exact Timestamp

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_error_rate5m / on(cluster,service) group_left service_request_rate5m' \
  --data-urlencode 'time=2026-12-06T08:00:00Z'
```

Timestamp is illustrative only. Target an authorized staging endpoint with HTTPS/auth if configured. Querying outside retention returns empty and proves nothing about join errors. For production debugging, take the exact timestamp from the Grafana panel (checking UTC/timezone) instead of guessing.

### 17.4. Inspecting Both Input Vectors at the **Exact Same Time**

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_error_rate5m' \
  --data-urlencode 'time=2026-12-06T08:00:00Z'

curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service_request_rate5m' \
  --data-urlencode 'time=2026-12-06T08:00:00Z'
```

Compare source labels, values, series counts, and timestamps. Comparing different timestamps introduces noise from deployments or staleness; never infer key overlap from screenshots taken at different moments.

### 17.5. Using the API and `stats=all` on Large Datasets

```bash
curl -sS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by(cluster,service) (service_request_rate5m) > 1' \
  --data-urlencode 'stats=all'
```

`stats=all` returns query timings and sample stats on supporting versions. Use it selectively when profiling query cost or debugging rather than enabling it on every refresh. High-cardinality queries can still be expensive on large datasets; scope with `cluster`/`namespace` filters where appropriate.

### 17.6. Always Inspect Raw Query Responses in Grafana

When Grafana reports **No data**:
1. Open Query Inspector / Explore using an authorized identity.
2. Confirm the actual datasource (Prometheus Server vs. Mimir/Thanos).
3. Inspect the exact query expression, time range, step, and response payload.
4. Distinguish `result: []` (evaluation success) from `status: error` (evaluation failure).
5. If 200 with empty result, inspect raw LHS/RHS and `unless`.
6. If uniqueness failed, check one-side labelsets using `count by(...) > 1`.
7. If Grafana reports 502/504 from a proxy, troubleshoot upstream/network/timeouts before blaming PromQL.

**Never** label a `many-to-many` failure as “missing metric” when the API explicitly returned an evaluation error; those scenarios require different runbooks.

### 17.7. Rule Status and Prometheus Internal Metrics

For recording/alerting rules, inspect:
- `/api/v1/rules`: state, `lastError`, and health where exposed.
- `prometheus_rule_evaluation_failures_total`: evaluation failure counter.
- `prometheus_rule_group_last_duration_seconds`: evaluation duration.
- `prometheus_rule_group_iterations_missed_total`: missed evaluations.
- `/api/v1/alerts`: alert states where exposed.

If a recording rule outputs nothing because RHS is missing, the engine can still **evaluate cleanly** (empty result) without incrementing evaluation failures. **Presence** guards must therefore remain independent from **error** guards.

### 17.8. Experimental Fill Modifiers Are Not a Default Shortcut

Recent Prometheus documentation describes **experimental** `fill`, `fill_left`, and `fill_right` behind `--enable-feature=promql-binop-fill-modifiers`. Conceptual example:

```promql
left_metric
/
on (cluster, service)
fill_right(1)
right_metric
```

This can inject a float value **when one side lacks a match**, but:
- The syntax/feature is **non-default** and may not exist in your running version.
- It **does not fix duplicate keys** or invent keys missing on **both sides**.
- When `group_left/right` copies a label from a missing one-side, that label cannot materialize out of thin air.
- The default value (here 1) is a **semantic decision** that can seriously distort ratios when a real denominator was required.
- Fill modifiers do not apply to `and/or/unless`.

This lesson prioritizes **detecting and testing missing data** rather than enabling experimental flags to paper over data gaps.

## 18. Case Study: Dual-Exporter Rollout Causes Duplicates, Then Missing Denominator

### 18.1. Hypothetical Architecture

Service `checkout` exposes:
- `service_error_rate5m` keyed by `cluster,service,code`.
- `service_request_rate5m` keyed by `cluster,service`.
- Recording rule `app:http_error_ratio:by_code` using `group_left`.
- Grafana dashboard panel and SLO alerts reading the recorded series.

Exporter rollout phases:
- T0: only exporter A emits request rate.
- T1: exporter B runs in parallel; both A and B emit the same logical request rate with distinct `source` labels.
- T2: A is decommissioned; B continues serving.
- T3: B suffers scrape failures and RHS disappears.

### 18.2. Event Timeline Table

| Time | Checkout RHS | `count by(cluster,service)` | Join Outcome | Guard That Should Detect |
| --- | --- | ---: | --- | --- |
| T0 | A = 100 | 1 | 0.10 / 0.04 | No duplicate |
| T1 | A = 100, B = 100 | 2 | **Evaluation error** | Duplicate join key |
| T2 | B = 100 | 1 | 0.10 / 0.04 | Duplicate cleared |
| T3 | No sample | No series | **Empty** for checkout | Expected denominator missing |

These values are **hypothetical**. Real intervals involve staleness and overlap subtleties; never let one timestamp stand in for an entire rollout phase.

### 18.3. Three Wrong “Fixes”

1. **`sum by(cluster,service)` on RHS:** at T1 sums to 200, ratio drops to 0.05 instead of 0.10 → **double-count**.
2. **`or vector(0)` on the ratio:** fails to synthesize labeled per-service 0; injects a stray unlabeled zero into Grafana.
3. **Dropping `cluster` from `on` to match easier:** can join prod checkout with staging checkout when prod loses RHS.

### 18.4. Remediation Procedure

1. Break down A/B source metrics by `source` to check whether they measure the same logical workload or distinct traffic partitions.
2. If replica duplicates, fix scrape/discovery/deduplication architecture or pick a canonical series under a clear policy.
3. If traffic partitions, sum them cleanly after verifying zero overlap.
4. Check `count by(cluster,service)` uniqueness before and after.
5. Check coverage against `service_expected` before finalizing the ratio.
6. Re-run positive fixtures and isolated negative tests in staging.
7. Verify recording rule output labels, expected numeric ratios, Grafana panels, and alert routing.
8. Monitor across rollout timestamps so transient T1 duplicates are caught.

### 18.5. Recovery Criteria

- RHS has **one canonical value per key**, conforming to the data contract.
- When valid errors/requests exist, ratios match manual calculations.
- No silent cross-cluster matches or unreported dropped series occur.
- Duplicate guard stays quiet in steady state; missing guard maintains expected coverage.
- Rule evaluation failures return to baseline.
- Grafana queries succeed with complete series and no double-counted ratios.
- Phased rollout test/rule evidence and source-metric ownership are recorded.

## 19. 16-Step Runbook When Vector Matching Errors or Drops Results

### 19.1. Standard Troubleshooting Flow

1. **Capture exact expression:** full LHS, RHS, `on/ignoring`, `group_left/right`, and operator.
2. **Identify symptom:** HTTP evaluation error, empty result, or wrong numeric value?
3. **Record timing:** query timestamp, range step, scrape interval, lookback, and rollout timing.
4. **Confirm query owner:** local Prometheus vs. Mimir/Thanos/query-frontend, version, and feature flags.
5. **Query raw LHS at exact timestamp:** series count, labels, values; never check only `sum`.
6. **Query raw RHS at exact timestamp:** identify the intended “one” side.
7. **Define match key:** label list and semantic identity, including cluster/namespace/tenant if required.
8. **Measure uniqueness:** `count by(keys)` on both sides, focusing on the one-side.
9. **Diagnose duplicate sources:** `job`, `instance`, `source`, `replica`, SD/relabeling/HA/shards.
10. **Find orphan keys:** `LHS unless on(keys) RHS` and reverse; compare against independent inventory.
11. **Check zero/stale state:** value=0, NaN/Inf, missing samples, stale markers, and `rate` windows.
12. **Audit modifiers:** `on` vs. `ignoring`, `group_left` vs. `group_right`, copied labels, and sample types.
13. **Apply semantically sound fix:** normalize labels, canonicalize sources, dedup HA, or aggregate disjoint partitions per business contract.
14. **Verify with tests:** positive/negative `promtool` fixtures, temporal/metamorphic cases, and API error checks.
15. **Controlled rollout:** canary recording rule, dashboards, alert routing, and rollback plan.
16. **Sign-off:** rule health, result cardinality/values/labels/presence, no double counting, no silent data loss, clear owner.

### 19.2. Branch A — Evaluation Error “many-to-many”

**Indicators:** API `status:error`, duplicate series / matching labels message, recording rule `lastError`.

**Action:** Identify the “one” side, run `count by(keys) > 1`, diff labels, and classify HA duplicates vs. independent sources. **Never** switch modifiers blindly between `group_left`/`group_right`; if RHS still has multiples, the error persists.

### 19.3. Branch B — No Error, Grafana Shows No Data

**Indicators:** API `status:success` with `data.result=[]`; one source missing, mismatched, or stale.

**Action:** Compare raw labels, run `unless on(keys)`, check `up` and expected inventory, `rate` window, and timestamps. Zero-fill only where authorized by contract. Never equate all No Data with zero.

### 19.4. Branch C — Result Exists, Ratio Is Wrong

**Indicators:** Query succeeds after `sum by(...)`, yet ratio is suspiciously low (e.g., 0.05 instead of 0.10).

**Action:** Check RHS replicas, double counting, source identity, and aggregation semantics. Compare raw values per `source`/`replica`, not only grouped outputs. Backend HA dedup or a canonical writer may be required.

### 19.5. Branch D — Service Drops Only During Rollouts

**Indicators:** Rule fails for a few minutes after deployments then clears; `count by(keys)` briefly hits 2.

**Action:** Inspect source overlaps, stale markers, scrape intervals, and new labels. Build temporal tests and prevent dual exposure during rollouts. Do not merely lengthen alert `for` to mask calculation outages.

### 19.6. Branch E — Owner/`team` Label Vanishes After Enrichment

**Indicators:** Ratio is right yet alerts misroute; `team` label disappeared.

**Action:** Inspect `group_left(team)` and RHS uniqueness; remember labels come from the one-side and cannot be copied if RHS lacks `team`. A canonical info metric or dedicated enrichment recording rule plus output-label tests may be needed.

### 19.7. Branch F — `bool` Returns Empty Instead of 0

**Indicators:** `A > bool on(keys) B` emits no sample when B is absent.

**Action:** This is normal PromQL behavior; add a missing-data guard or contract-approved fallback. Do not switch to `bool` expecting an outer join.

### 19.8. Branch G — Native Histogram Samples Dropped

**Indicators:** Elements vanish from output even though LHS and RHS keys both exist; API returns info/warnings on binary operators and sample types.

**Action:** Check float vs. native histogram types and operator compatibility, converting to derived floats for division when appropriate. Do not adjust `on(...)` blindly when keys match yet types are incompatible.

### 19.9. What Not to Do

- Strip `cluster`, `namespace`, or `tenant` merely to force more matches.
- Use `sum` on HA duplicates that require deduplication.
- Use `max` across traffic partitions that genuinely need summing.
- Assign a default zero for a missing denominator and present it as healthy.
- Drop `count by` uniqueness checks just because `group_left` was added.
- Use `exp_samples: []` to “test” a negative evaluation error; empty vectors are valid outcomes, distinct from errors.
- Assume `HTTP 422` from a proxy is a cardinality error without checking JSON `errorType`.
- Mutate production metric labels without migration and rollback plans.
- Delete TSDB/WAL/PVC storage to solve vector-matching errors—this is a query/data-model issue, not storage corruption.
- Test only one timestamp and declare rollout/HA overlap safe.

## 20. Safe Staging Verification Lab

### 20.1. Prerequisites

Learners need:
- A `promtool` binary matching the target Prometheus version.
- Permission to create **isolated test files** in the lab environment; **never** edit production rules.
- Sample files `join-rules.yml` and `join-rules.test.yml` from Section 12.
- Sample files `duplicate-guard.rules.yml` and `duplicate-guard.test.yml` from Section 13.
- For negative HTTP integration checks, an approved **isolated staging Prometheus** loaded with corresponding test exporter/corpus data.
- Read access to raw input series and staging alerts/recording rules.

**While authoring this document, no lab files were written, `promtool` was not invoked, and no Prometheus API or config was touched.** All outcomes below are **expected results** for learners to verify in an authorized environment.

### 20.2. Step 1 — Verify Version and Syntax

```bash
promtool --version
promtool check rules join-rules.yml
promtool check rules duplicate-guard.rules.yml
```

Confirm both rule files parse cleanly. Passing `check rules` does not prove runtime key uniqueness.

### 20.3. Step 2 — Run Positive Unit Tests

```bash
promtool test rules join-rules.test.yml
```

Expected results:
- Happy-path case yields **3 samples** with exact labels and ratios.
- Missing-RHS case yields **1 checkout sample**, dropping billing.
- Zero-numerator case yields **1 sample with value 0**, not empty.
- Expected labels match the recording rule name.

If the suite fails, inspect stdout/stderr and confirm co-located files, versions, fixture labels, and evaluation times. **Never alter `exp_samples` just to “make it green”** while violating semantics.

### 20.4. Step 3 — Run Duplicate-Guard Tests

```bash
promtool test rules duplicate-guard.test.yml
```

Expected outcome: guard `count by(cluster,service) > 1` returns sample value `2` and fires `DuplicateRequestRateJoinKey` per fixture. This proves **the guard catches duplicates**, without yet exercising the negative join error on the query engine.

### 20.5. Step 4 — Verify Missing RHS Conditions

In another test corpus, drop billing's denominator. Verify:
- Left side still holds billing's error-rate series.
- Right side lacks billing's request-rate series.
- `A / on(...) group_left B` omits billing.
- `A unless on(...) B` returns orphan billing.
- If `service_expected` exists, `service_expected unless on(...) B` returns billing.

Document clearly: **missing RHS does not automatically trigger a PromQL evaluation error**.

### 20.6. Step 5 — Verify Duplicate RHS in an Isolated Environment

On a test server loaded with the fixture:
1. Ensure checkout RHS has two series differing only on `source=a/b`.
2. Confirm `count by(cluster,service)(RHS) > 1` returns 2.
3. Query `A / on(cluster,service) group_left B`.
4. Confirm API returns `status:error` with `errorType:execution` or the version's equivalent error type.
5. Verify no “randomly picked” ratio is returned.
6. Restore canonical test source and confirm queries recover.

This step **cannot be claimed as run** based solely on `promtool input_series`; it requires a live test TSDB or equivalent harness. Never inject duplicates into production for testing.

### 20.7. Step 6 — Verify Label Collisions

Using enrichment fixture `pod_cpu_usage_rate5m * on(cluster,namespace,pod) group_left(node) pod_info`:
- One `pod_info` per key → output retains container and adds the right node.
- Two `pod_info` entries sharing the key with distinct `source` or `node` → rejected or normalized on the one-side.
- Pod missing `pod_info` → that Pod drops from output.
- If `cluster` were omitted by mistake, Pods from other clusters must never cross-match.

Asserting output **labels** is mandatory, because a right numeric value tagged with a wrong `node`/`team` is still dangerous.

### 20.8. Step 7 — Test `bool` and Missing Data

With checkout paired and billing RHS missing, query `A > bool on(...) group_left B`. Expectations:
- Checkout returns 0 or 1 per sample comparison.
- Missing billing **does not default to 0**.
- Duplicate RHS keys can still raise matching errors.

Never use `bool` in place of a missing-data detector.

### 20.9. Step 8 — Test Zero, NaN, and Denominator=0

Build three distinct fixtures:
- LHS = 0, RHS = 100 → zero.
- LHS = 10, RHS = 0 → positive infinity from division (or filtered out if guarded by `RHS > 0`).
- LHS present, RHS absent → no output.

If all three collapse to 0, audit fallbacks, clamps, filters, and the data contract.

### 20.10. Step 9 — Test Temporal / Staleness Cases

Use `stale` and `_` across different `eval_time` checkpoints:
- Timestamp where RHS has a sample → join produces output.
- Timestamp where RHS carries a stale marker → key drops out.
- Timestamp with one missed scrape and no stale marker → older sample may remain via lookback.
- When RHS returns with new labels → transient mismatch or duplicate may occur.

Record the binary version, `--query.lookback-delta`, and evaluation timestamps.

### 20.11. Step 10 — Test HA and Multiple Clusters

Scenario:
- Same service runs in `prod-eu` and `prod-us`.
- Two remote-write HA replicas emit identical logical series.
- One service in `prod-eu` loses its denominator.

Expectations:
- No cross-cluster joins because `cluster` stays in the join key.
- HA duplicates are detected and resolved via canonicalization policy.
- Missing `prod-eu` never silently joins against `prod-us`.
- Zero double counting after aggregation.

### 20.12. Step 11 — Test Downstream Recording and Alerting

With valid inputs:
- Recording rule `app:http_error_ratio:by_code` outputs the exact 3 expected labels/values.
- Duplicate and missing guards operate independently.
- On join failure, rule evaluation failure metrics increment and are monitored.
- When the join runs cleanly yet one service drops, missing guard fires per policy.
- Grafana panels/queries do not rewrite `No data` into “healthy 0.”
- Downstream alerts retain `cluster/service/team` routing labels.

### 20.13. Step 12 — Record Evidence, Rollback, and Sign-Off

```text
TEST_ID:
PROMETHEUS_VERSION:
PROMTOOL_VERSION:
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
MATCH_EXPRESSION:
MATCH_KEY:
INTENDED_CARDINALITY: 1:1 | N:1 | 1:N
LHS_LABELSETS_AND_COUNTS:
RHS_LABELSETS_AND_COUNTS:
EXPECTED_OUTPUT_LABELS/VALUES/COUNT:
OBSERVED_OUTPUT_LABELS/VALUES/COUNT:
MISSING_LHS_AND_RHS_CASES:
DUPLICATE_RIGHT_AND_LEFT_CASES:
API_HTTP_STATUS / ERROR_TYPE:
STALE_LOOKBACK_TIMESTAMPS:
ZERO_NAN_INF_CASES:
HA_REPLICA_AND_CLUSTER_ISOLATION:
RULE/ALERT_HEALTH:
DOUBLE_COUNT_CHECK:
GRAFANA_QUERY_INSPECTOR:
UNRUN_CASES: NOT_RUN (with reason)
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA
OWNER / ROLLBACK / UTC_TIME:
```

A suite passes only with **test evidence gathered in an authorized environment**. Without an isolated negative harness, mark evaluation-error cases `NOT_RUN` rather than claiming PASS.

### 20.14. Result Matrix by Test Purpose

| Test Group | What Must Hold True | Evidence Format |
| --- | --- | --- |
| Syntax | Rules parse cleanly | `promtool check rules` output |
| Validity | Labels, values, counts exact | `promtool test rules` |
| Uniqueness | RHS `count by(key) <= 1` as required | PromQL / table / guard |
| Duplicate failure | Multiple one-side series → evaluation error | Isolated API / harness |
| Missing coverage | Orphan LHS flagged | `unless` / inventory |
| Zero numeric | 0 distinct from empty/NaN/Inf | Positive fixtures |
| Temporal | Stale/missing/scrape gaps behave accurately | Multiple `eval_time` checkpoints |
| HA isolation | No duplicates, double counts, or cross-cluster leakage | Labels + values per cluster/replica |
| Downstream | Rules/Grafana/alerts behave properly | API/rule health and visual checks |
| Recovery | Errors cleared without masking missing data | Before/after, owner, rollback |

## 21. Practice Scenarios with Answers

All figures below are **hypothetical**, not collected from any running system.

### Exercise 1 — One Service, Multiple HTTP Codes

LHS has checkout/code500 = 10, checkout/code404 = 4; RHS checkout = 100. Write the join expression for per-code ratios.

**Answer:** `service_error_rate5m / on(cluster,service) group_left service_request_rate5m`. Checkout/code500 = 0.10 and code404 = 0.04. RHS must be unique by `(cluster,service)`.

### Exercise 2 — Omitting `group_left`

Same data as Exercise 1, written `A / on(cluster,service) B`. Expected outcome?

**Answer:** Under one-to-one arithmetic matching, LHS has two series sharing the key and requires explicit many-to-one; this yields an evaluation error such as `multiple matches for labels`, rather than automatically multiplying ratios properly.

### Exercise 3 — Two RHS Differing Only by Replica Label

RHS checkout/source=a = 100, source=b = 100. With `group_left`, does the query pick denominator 100 or 200?

**Answer:** Neither; the one-side contains duplicate keys so the join fails. To fix it, establish whether these are HA duplicates or traffic partitions and normalize accordingly.

### Exercise 4 — How `sum` Causes Wrong Ratios

A team applies `sum by(cluster,service)(RHS)` over two replicas A/B both measuring 100. LHS code500 = 10. Result?

**Answer:** `10/200 = 0.05`, whereas if both measure the same logical traffic the true ratio is `0.10`. The query succeeds without error yet **double-counts** the denominator.

### Exercise 5 — What Changes When Two Sources Are Shards

Two RHS instances serve **disjoint** traffic partitions of 60 and 40 req/s for the same service. Should you use `max` or `sum`?

**Answer:** Once the data contract confirms disjoint partitions with identical units, `sum = 100` is right. `max = 60` drops 40 req/s. Never pick an aggregation solely to satisfy uniqueness.

### Exercise 6 — Dropping `cluster` from the Key

Both `prod-eu` and `prod-us` run `checkout`. You write `on(service)` and one cluster loses RHS. Risk?

**Answer:** Duplicate error while both RHS exist, followed by **cross-cluster mis-matching** when only one survives. Use `on(cluster,service)` alongside expected-key coverage checks.

### Exercise 7 — Missing RHS

LHS billing/code500 = 2, while RHS only has checkout. Does `A / on(cluster,service) group_left B` throw an error?

**Answer:** No error by default just because billing lacks RHS; billing simply **emits no output**. Use `A unless on(cluster,service) B` or inventory checks to detect it.

### Exercise 8 — RHS Equals Zero

LHS billing = 2, RHS billing = 0. Is the output equivalent to “RHS missing”?

**Answer:** No. `2/0` produces `+Inf` under IEEE 754; that is a present sample with an invalid denominator. Missing RHS yields **empty** for that key. Handle them separately.

### Exercise 9 — Zero Numerator

LHS checkout/code500 = 0, RHS checkout = 100. What do the ratio and `absent(LHS)` return?

**Answer:** Output ratio is 0 and `absent(LHS)` returns empty because the 0 sample exists. Zero is not absence.

### Exercise 10 — Does `bool` Return Zero for Missing Keys?

`A > bool on(cluster,service) B` with billing present on LHS and absent on RHS. Does billing get value 0?

**Answer:** No. `bool` yields 0/1 **only for matched pairs**. Billing returns nothing; use a dedicated missing-data detector.

### Exercise 11 — `absent` Across Multiple Services

Does `absent(service_request_rate5m{cluster="prod"})` detect billing disappearing while checkout remains?

**Answer:** No. As long as checkout has at least one sample matching the selector, `absent` returns empty. Target billing specifically or use `service_expected unless on(...) RHS`.

### Exercise 12 — Which Value Does `unless` Preserve?

`service_error_rate5m unless on(cluster,service) service_request_rate5m` with billing LHS = 2 and billing RHS missing. Output?

**Answer:** Returns the billing LHS sample with value **2** and LHS labels. `unless` is an existence-based set difference, neither dividing nor changing the value to 1.

### Exercise 13 — `and` Succeeds Despite Repeated Keys

Both LHS and RHS contain two series sharing `cluster,service`. Must `A and on(cluster,service) B` fail with a many-to-many error?

**Answer:** No. Set operators check existence and allow many-to-many matches on keys. Unlike arithmetic, never attach `group_left` to `and`.

### Exercise 14 — `group by` vs. `count by`

To list which keys exist vs. counting how many series exist per key, which two operators do you use?

**Answer:** `group by(keys)(v)` emits 1 per existing key; `count by(keys)(v)` gives actual cardinality. `count > 1` acts as the uniqueness guard.

### Exercise 15 — Does Empty `count > 1` Guarantee Health?

`count by(cluster,service)(RHS) > 1` returns empty. Does that prove RHS is unique and covers every service?

**Answer:** Not yet. It can be empty simply because RHS has no data at all. Check `up`, expected inventory, `absent`, and key coverage in parallel.

### Exercise 16 — Copying `node` via `group_left`

LHS pod CPU has `pod="a",container="web"`, and unique RHS `pod_info` has `node="node-1"`. How to enrich `node`?

**Answer:** `pod_cpu_usage_rate5m * on(cluster,namespace,pod) group_left(node) pod_info`. Assert output preserves `container` and adds `node`. Clean up RHS duplicates first if any exist.

### Exercise 17 — `pod_info` Switching Nodes During Rollout

Two `pod_info` series share `(cluster,namespace,pod)`, one `node=a` and one `node=b`. Can `max by(cluster,namespace,pod,node)` make the join work?

**Answer:** It still violates `(cluster,namespace,pod)` uniqueness because two nodes remain. Check Pod UIDs, metric sources, stale overlaps, and ownership to establish one canonical info record first.

### Exercise 18 — Stale vs. Missed Scrape

RHS `promtool input_series.values` has `'100 100 stale _'`. At `eval_time:2m`, what is the join expectation?

**Answer:** RHS hits a stale marker at 2m so its instant vector drops out → that key yields no join output. Had it been `_` without stale, a prior sample might linger in lookback. Never treat the two fixtures as equivalent.

### Exercise 19 — Range Query Failing Only Temporarily

Ratio recording normally works, then fails briefly while exporter A and B overlap for minutes. What test should you add?

**Answer:** Build a temporal fixture with T0 single RHS, T1 duplicate RHS, T2 single RHS asserting `count by(keys)` / negative execution error, then confirm recovery at T2. Never test only post-rollout timestamps.

### Exercise 20 — Testing Negative Errors with `promtool test rules`

Can you add `exp_error: "many-to-many"` to `promql_expr_test` under the public schema and count it as a passing suite?

**Answer:** Never invent that field; the documented schema supports `expr`, `eval_time`, and `exp_samples`. Keep positive fixtures and duplicate guards inside `promtool`, and test expected evaluation errors through an isolated API/engine harness with test data.

### Exercise 21 — API Returns HTTP 200 with Empty Result

Grafana displays No data while Prometheus API returns `status="success"` and `result=[]`. Is the Prometheus parser broken?

**Answer:** No. That is a valid empty vector caused by missing matches, staleness, or filters. Inspect raw LHS/RHS at the exact timestamp and check `unless`.

### Exercise 22 — API Returns 422 Execution Error

Joining via API returns `status="error"`, `errorType="execution"`, and a duplicate series message. Should you zero-fill?

**Answer:** No. That is a uniqueness/cardinality violation, not missing data. Inspect one-side duplicates and fix the source or aggregation; zero-filling solves nothing.

### Exercise 23 — Ratio Correct, `team` Label Missing

Enrichment yields 0.10 yet drops `team="payments"`, causing misrouted alerts. Does a value-only test pass review?

**Answer:** No. Tests must assert **labels, values, and cardinality**, confirming `group_left(team)` and RHS owner uniqueness.

### Exercise 24 — Experimental `fill_right`

A newer Prometheus supports `fill_right(1)` when enabled. Should it be used to fix duplicate RHS?

**Answer:** No. Fill modifiers only fill **missing matches**, never duplicate keys; the feature is experimental, off by default, and cannot synthesize series absent on both sides. Default `1` also risks distorting ratios.

### Exercise 25 — Guard Rule Sharing the Same Broken Join

An alert for “RHS duplicate” divides both duplicated vectors first and checks the ratio. Is that safe?

**Answer:** No. When division itself errors out, the guard fails to evaluate too. Guards must stay independent: `count by(keys)(RHS) > 1`, inventory `unless`, and rule-evaluation-failure tracking.

### Exercise 26 — When Is a Suite Considered PASS?

Happy-path `promtool` tests are green, yet duplicate RHS, staleness, cross-cluster, and HA dedup remain untested. Ready for production?

**Answer:** Not yet. Report `INSUFFICIENT_DATA` for untested risks; add isolated negative/diagnostic fixtures, temporal cases, full label/value/cardinality assertions, and rollout/rollback plans.

## 22. Vector Matching Test Acceptance Checklist

### 22.1. Keys and Cardinality

- [ ] `LHS`, `RHS`, operator, and `on/ignoring` label list explicitly documented.
- [ ] 1:1, N:1 (`group_left`), and 1:N (`group_right`) distinguished; “one side” clearly identified.
- [ ] `count by(keys)` confirms one-side uniqueness across **every key**, not just one service.
- [ ] Fixture exists for duplicate one-side keys with **expected evaluation error** verified.
- [ ] `group_left/group_right` never attached to `and/or/unless`.
- [ ] Broad `on` lists prevented from causing cross-cluster or cross-tenant matches.
- [ ] Scrape/HA labels (`job,instance,pod,uid,source,replica`) audited.
- [ ] Duplicates never masked with `sum` when they are HA replicas of one logical workload.
- [ ] `max` never applied to distinct traffic partitions that belong summed.
- [ ] For info enrichment, copied labels from the one-side have **one reliable value** per key.

### 22.2. Missing, Zero, and Time Semantics

- [ ] Tests cover RHS missing **one key**, RHS missing **all keys**, LHS missing, and both missing.
- [ ] LHS value=0, RHS value=0, NaN/Inf, and no-series tested distinctly.
- [ ] `bool` not mistaken for zero-filling unmatched keys.
- [ ] `or vector(0)` not treated as per-service zero fallback.
- [ ] `absent(...)` understood as no element matching the selector at all, not per-key absence.
- [ ] `unless on(keys)` checks orphans against an independent expected inventory.
- [ ] `_` missing samples tested distinctly from `stale` across multiple `eval_time` points and lookback.
- [ ] Insufficient samples in `rate` range windows explicitly tested.
- [ ] All outputs preserve required labels without silently losing service/cluster.
- [ ] Experimental fill modifiers used only with approved versions, feature flags, and validated defaults.

### 22.3. Unit Tests, Integration, and Downstream

- [ ] `promtool check rules` verifies syntax and `promtool test rules` verifies fixture values/labels/counts.
- [ ] `promql_expr_test.exp_samples` checks both numeric values and complete labelsets.
- [ ] Fake `exp_error` fields never fabricated inside `promql_expr_test` as standard behavior.
- [ ] Negative evaluation errors tested on an isolated engine/API without breaking the positive suite.
- [ ] Duplicate guard tests using `count by(keys) > 1` assert `value=2` as expected.
- [ ] Staging access/procedures verified; unexecuted tests marked `NOT_RUN`.
- [ ] Rollout tests include cross-cluster, HA overlap, staleness, and label transitions.
- [ ] Recording outputs and Alertmanager routing retain intended labels.
- [ ] `prometheus_rule_evaluation_failures_total` monitored independently from missing data.
- [ ] Grafana `No data` distinguished from API `errorType=execution`.
- [ ] HTTP 200 + empty differentiated from HTTP 422 + error; never collapsed into one status.
- [ ] Canary, rollback, owner, timestamp, and test evidence recorded.
- [ ] Authoring Markdown never treated as executing unit/integration tests or STEP 6 Content QA.

## 23. Official References

The links below document syntax and semantics and must be cross-checked against the **deployed Prometheus binary version**, particularly for native histograms and experimental features.

- [Prometheus — Operators, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on`, `ignoring`, `group_left/right`, one-to-one, many-to-one, set operators, `bool`, sample-type rules, and fill modifiers if supported.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `input_series`, `values`, `_`, `stale`, `promql_expr_test`, `exp_samples`, `alert_rule_test`.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules` and `promtool test rules`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `present_over_time`, rate aggregation behavior.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, stale series, vector selectors, and `offset`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query` / `query_range`, `time`, errors, `errorType`, and HTTP status semantics.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation intervals, labels, and recorded outputs.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alerts, `for`, and rule evaluation.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB freshness, blocks, and retention.
- [Prometheus — PromQL operators source](https://github.com/prometheus/prometheus/blob/main/promql/engine.go): implementation context for uniqueness checks and matching errors; message details may vary across releases.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusRule` selectors and workload-specific rule configurations on Kubernetes.
