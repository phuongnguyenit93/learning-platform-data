# Default Matching Rules Between Two Instant Vectors

## 1. The Problem: Why Do Both Metrics Have Data Yet Division Returns No Results?

In the **Vector Matching** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, operators often need to compute a ratio from two metrics: error count divided by total requests, CPU used divided by limit, memory in use divided by capacity, or cross-referencing indicators of the same service. Each side can be an **instant vector** containing many different time series. Prometheus must know *which element on the left is computed with which element on the right*.

Consider two simulated metrics:

```text
demo_match_error_rate{job="demo-join",instance="app:8000",method="GET",service="checkout"} 8
demo_match_request_rate{job="demo-join",instance="app:8000",method="GET",service="checkout"} 120
```

The query:

```promql
demo_match_error_rate / demo_match_request_rate
```

can compute `8/120 ≈ 0.0667` because both elements have the **same set of normal labels**. However, if the error side adds the label `code="500"` while the total side does not have `code`, the division **fails to find a pair by default**, even though both series belong to GET/checkout.

**Key takeaway:** PromQL does not match based on an intuition that “these two series probably belong to the same service.” It performs **vector matching based on labels at evaluation time**. By default, a binary operation between two instant vectors uses **one-to-one matching**; elements without a matching partner are **omitted from the result**, rather than automatically paired with 0 or 1.

### Learning Objectives

After this lesson, you will be able to:

1. Explain an instant vector, left-hand side (LHS), right-hand side (RHS), and the default matching key.
2. Identify which series match one-to-one when both sides have or lack specific labels.
3. Distinguish **no match found**, **zero value**, and **many-to-many/many-to-one errors**.
4. Predict the results of arithmetic operations, comparisons with/without `bool`, and set operators.
5. Understand at an introductory level when to use `on(...)`, `ignoring(...)`, aggregation, or `group_left/group_right` instead of trying to patch data with `or vector(0)`.
6. Build a runnable lab with Docker Compose and Prometheus to verify matching via the API/PromQL.
7. Design recording/alerting rules and Grafana dashboards that do not draw false conclusions when one side is missing labels, missing data, or has multiple elements sharing the same key.

## 2. What Is an Instant Vector and Why Is Matching Needed?

An **instant vector** is a set of elements at a **single PromQL evaluation timestamp**. Each element has:

- A label set of the time series, consisting of the values provided by the scrape/TSDB pipeline.
- A corresponding **float** or **native histogram** sample value if Prometheus supports that sample type.

For example:

```promql
demo_match_request_rate{job="demo-join"}
```

can return multiple elements, each representing an `instance`/`method`/`service` combination. It is not a single scalar.

Similarly:

```promql
demo_match_error_rate{job="demo-join"}
```

returns a set of elements whose count and labels may **differ** from the total request metric.

When writing:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Prometheus cannot arbitrarily take the **first element** on the left and divide it by the **first element** on the right. It relies on a **matching key** derived from labels to decide pairs.

### LHS, RHS, Scalar, and Vector

```text
LHS (left-hand side)                   RHS (right-hand side)
---------------------------------------------------------------
error_rate GET       = 8              request_rate GET  = 120
error_rate POST      = 4              request_rate POST = 80
                                      request_rate PUT  = 20

                  LHS / RHS

GET  -> matches GET                  8/120 ≈ 0.0667
POST -> matches POST                 4/80 = 0.05
PUT  -> no element on LHS            no PUT element in result
```

Distinguish clearly:

```promql
demo_match_error_rate / 120
```

is a **vector/scalar** operation: each `error_rate` element is divided by 120, **without needing to match two vectors**.

```promql
demo_match_error_rate / demo_match_request_rate
```

is a **vector/vector** operation: it must find matching pairs between the two sets of series.

## 3. Default Rule: One-to-One, Same Label Set and Same Label Values

For a binary operation between **two instant vectors**, when **neither** `on(...)` nor `ignoring(...)` is specified, Prometheus builds the matching key from **all normal labels** and their values. The **metric name** is the special `__name__` label; it is **not a requirement that both sides share the same metric name** in default operations. That is why you can divide `demo_match_error_rate` by `demo_match_request_rate`.

In other words, two elements match when they have the **exact same set of label keys and values** across the labels used for matching, excluding special labels handled separately by PromQL (typically `__name__`).

### Matching Matrix

```text
LHS: demo_match_error_rate
  {job="demo-join", instance="app:8000", method="GET", service="checkout"}   8
  {job="demo-join", instance="app:8000", method="POST",service="checkout"}   4

RHS: demo_match_request_rate
  {job="demo-join", instance="app:8000", method="GET", service="checkout"} 120
  {job="demo-join", instance="app:8000", method="POST",service="checkout"}  80
  {job="demo-join", instance="app:8000", method="PUT", service="checkout"}  20

Output of LHS / RHS
  {job="demo-join", instance="app:8000", method="GET", service="checkout"} 0.066666...
  {job="demo-join", instance="app:8000", method="POST",service="checkout"} 0.05
```

**Note:** arithmetic results between two vectors normally **drop the metric name**; the output block above illustrates the **retained label set** without placing a metric name before `{...}`. If you want the resulting series to have a stable name, create a **recording rule** with a clear new name, such as `checkout:http_error_fraction`.

### Table of Matching and Non-Matching Cases

| LHS labels | RHS labels | Matches by default? | Why? |
| --- | --- | :---: | --- |
| `{job="a",method="GET"}` | `{job="a",method="GET"}` | **Yes** | Identical label keys/values |
| `{job="a",method="GET"}` | `{job="a",method="POST"}` | No | Different `method` value |
| `{job="a",method="GET"}` | `{job="b",method="GET"}` | No | Different `job` |
| `{job="a",method="GET"}` | `{job="a",method="GET",code="500"}` | No | RHS has an **extra label** |
| `{job="a",method="GET",env="prod"}` | `{job="a",method="GET"}` | No | RHS is **missing env** |
| `{job="a",method="GET",env="prod"}` | `{job="a",method="GET",env="staging"}` | No | Different `env` |
| `{job="a",method="GET",code="500"}` | `{job="a",method="GET",code="500"}` | **Yes** | Identical labels, even if metric names differ |

**Labels with empty values** are handled specially by PromQL during series selection and matching; with real data, inspect the final label set in Prometheus. Do not rely on the distinction between “missing key” and “key with empty string” as a dependable business key, as the storage engine may normalize how it is represented.

## 4. The Default Rule Is Neither Positional Zipping Nor a SQL Cartesian Join

PromQL has no mechanism to “ZIP two arrays by position.” Even if one side has 100 elements and the other side also has 100, there are not necessarily 100 pairs; if their labels differ, the result can be **completely empty**.

```mermaid
flowchart LR
  subgraph L["Instant vector LHS"]
    L1["GET / 8"]
    L2["POST / 4"]
  end
  subgraph R["Instant vector RHS"]
    R1["GET / 120"]
    R2["POST / 80"]
    R3["PUT / 20"]
  end
  L1 -->|"same labels"| R1
  L2 -->|"same labels"| R2
  R3 -.->|"no matching LHS"| N["No PUT in result"]
```

Prometheus also does not automatically interpret `instance="node-a"` and `pod="node-a"` as having the same meaning. **Label names must match**, not just values. Two different sources may require label normalization or aggregation to a common label set before matching.

Positional matching is not performed because element ordering in an instant vector is not a stable data key for operational decisions.

## 5. Arithmetic Results: Only Matched Pairs

Common PromQL arithmetic operators include `+`, `-`, `*`, `/`, `%`, and `^`. For **two instant vectors with float samples**, the operation is applied **pair-by-pair for matched elements**:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

If LHS has GET=8, POST=4 and RHS has GET=120, POST=80, PUT=20, then:

| Method | LHS | RHS | Pair? | Result |
| --- | ---: | ---: | :---: | ---: |
| GET | 8 | 120 | Yes | 0.066666… |
| POST | 4 | 80 | Yes | 0.05 |
| PUT | Absent | 20 | **No** | No PUT series |

**PUT is dropped from the result**, not included with a value of 0. You cannot conclude “PUT has 0 errors” solely from a division lacking a PUT element; some exporters only create an error time series when the first error occurs, or labels/metric families may have changed.

### What If RHS Equals 0?

That is a **different** situation: a matched RHS series exists with a value of 0. Float/float division under IEEE 754 rules can produce `+Inf`, `-Inf`, or `NaN` depending on numerator/denominator. Do not equate `NaN`/`Inf` with an **empty vector**, and do not use `or vector(0)` to fabricate a denominator for every pair.

For example:

```promql
vector(8) / vector(0)
```

Both vectors each have **one element with the same empty label set**, so they match. The result is the float value **+Inf**, not “no match.” In charts, it may need separate explanation and business bounds checks before computing ratios.

### Output Metric Name

For **vector/vector arithmetic**, the metric name is dropped under current PromQL semantics, even when the two sides have different metric names. The result looks like:

```text
{job="demo-join",instance="app:8000",method="GET",service="checkout"} 0.06666...
```

with neither `__name__="demo_match_error_rate"` nor `__name__="demo_match_request_rate"`. This is why a recording rule should name the computed ratio:

```yaml
groups:
  - name: checkout-derived
    rules:
      - record: checkout:http_error_fraction
        expr: |
          demo_match_error_rate{job="demo-join"}
          /
          demo_match_request_rate{job="demo-join"}
```

This rule assumes both Gauges **already share the same labels**; in production, you normally take `rate` of Counters before dividing, as shown later.

## 6. No Match Is Completely Different from a Non-Unique Match Error

These are two distinct issues:

1. **No match found**: for instance, LHS GET has `code="500"` while RHS GET has no `code`. They do not match by default; the LHS GET element is omitted from the result.
2. **Multiple elements share one matching key on the same side**: when you ignore `code` using `ignoring(code)`, both GET 500 and GET 503 from one metric can map to RHS GET. For **one-to-one** arithmetic/comparison operations, Prometheus requires uniqueness and can return a **many-to-one / duplicate series for the match group error**.

This distinction matters:

```text
NO MATCH
  LHS GET,code=500 -> RHS GET
  default key differs -> element dropped

DUPLICATE AFTER IGNORING
  LHS GET,code=500 --\
                      > RHS GET
  LHS GET,code=503 --/
  same matching key (GET) after ignoring code
  -> no longer 1-1; matching must be redesigned
```

**Do not** fix a “duplicate series for match group” error by blindly adding `group_left` without knowing whether the series should be aggregated or kept split by `code`. Choosing one-to-one versus many-to-one is a **decision about data meaning**, not just a trick to get past the parser/evaluator error.

## 7. Comparing Two Instant Vectors: Conditions Also Match First

Comparison operators include `==`, `!=`, `>`, `<`, `>=`, and `<=`. For **two instant vectors**, Prometheus:

1. Finds pairs by labels.
2. Evaluates the condition on the paired values (for float samples).
3. **Without `bool`**: keeps elements satisfying the condition with the **LHS value**, dropping elements that fail or do not match.
4. **With `bool`**: *matched* elements receive 1 (true) or 0 (false); **unmatched elements are still dropped**, not automatically given 0.

Example:

```text
demo_match_error_rate
  GET  = 8
  POST = 4

demo_match_error_budget_rate
  GET  = 10
  POST = 3
  PUT  = 2
```

Without `bool`:

```promql
demo_match_error_rate{job="demo-join"}
>
demo_match_error_budget_rate{job="demo-join"}
```

Expect only **POST with value 4**, because 4 > 3. GET (8 > 10 is false) is dropped. PUT has no LHS so it does not appear.

With `bool`:

```promql
demo_match_error_rate{job="demo-join"}
> bool
demo_match_error_budget_rate{job="demo-join"}
```

Expect **GET=0**, **POST=1**, and still no PUT. For unmatched elements, `bool` does **not** have the power to generate a corresponding 0 series.

### A Critical Pitfall When Writing Alerting Rules

In Prometheus alerting rules, an expression returning **a series with value 0** is still **a present vector element**. If you use `> bool` directly in an alert instead of `>` for filtering, it can cause the alert to evaluate as an active alert even though its value is 0.

**Recommendation:** in firing condition expressions, use **filtering** comparisons (without `bool`), unless you clearly understand how a subsequent step filters out 0 values.

### Metric Names in Comparison Results

Under current Prometheus semantics:

- Vector/vector comparisons **without `bool`** usually preserve the LHS metric name.
- Using `on(...)` drops the metric name in comparison results.
- Using `group_right` has a rule preserving the RHS metric name to avoid conflicts.
- Comparisons **with `bool`** drop the metric name.

These output naming details can affect queries/refactors relying on `__name__`, but they **do not change** the default one-to-one matching rule applied before evaluating the comparison.

## 8. Set Operators `and`, `or`, `unless` Use Matching to Select *Series*

PromQL provides three **logical/set operators** between instant vectors:

- `and`: keeps LHS series that have a matching RHS series.
- `or`: keeps all LHS series, plus RHS series that **do not match** LHS.
- `unless`: keeps LHS series that **do not have a matching RHS series**.

Unlike arithmetic operators, these operators do **not** take two numbers to add/divide; they operate on **presence**. Suppose:

```text
LHS error_rate:    GET=8, POST=4
RHS request_rate:  GET=120, POST=80, PUT=20
```

```promql
demo_match_error_rate{job="demo-join"}
and
demo_match_request_rate{job="demo-join"}
```

Result: **GET=8**, **POST=4** from LHS.

```promql
demo_match_error_rate{job="demo-join"}
or
demo_match_request_rate{job="demo-join"}
```

Result: **GET=8**, **POST=4** from LHS and **PUT=20** from RHS; it does not add 8+120 for GET.

```promql
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

Result: **PUT=20** because PUT on LHS has no matching RHS.

**Do not interpret the `unless` result as “PUT definitely has no errors.”** It only indicates that no matching `error_rate` series currently exists. If the exporter does not initialize error metrics before the first error, or a target is relabeled/a metric is dropped, application behavior may not be reflected.

### Difference in Cardinality

Set operators are defined by presence over sets of elements and can perform many-to-many matching **without** requiring `group_left`/`group_right`. Do not use group modifiers with `and`, `or`, or `unless`: they only apply to arithmetic, comparison, and certain extended math operators depending on version.

When the goal is **inventory filtering** or seeing which targets have/lack a metric, `and` and `unless` are usually appropriate. When the goal is **computing a numeric ratio**, use arithmetic operators with the proper matching key.

## 9. Target Labels, Metric Labels, and Why `up` Does Not Match Application Metrics by Default

Prometheus attaches target labels such as `job` and `instance` via service discovery and scrape config. Exporters may add labels specific to application metrics, such as `method`, `route`, `code`.

```text
up{job="checkout",instance="10.0.1.5:8080"} 1

http_requests_total{
  job="checkout",
  instance="10.0.1.5:8080",
  method="GET",
  route="/api/orders"
} 120
```

The query:

```promql
http_requests_total{job="checkout"}
and
up{job="checkout"}
```

does **not match by default** for this GET series because `up` **does not have** `method` and `route`. To filter metrics by the scrape status of the **same target**, you must specify the key:

```promql
http_requests_total{job="checkout"}
and on (job, instance)
(up{job="checkout"} == 1)
```

This is an example of **changing the matching key**, not default matching. It is valid if `job+instance` uniquely identifies targets in the dataset and there are no duplicate streams. If you use federation/remote-write/HA Prometheus, you may need `cluster`/`replica` or architectural deduplication.

**Note:** `up` is generated by Prometheus during scraping; labels present only on application metrics **do not automatically appear on `up`**. Conversely, standard target scrape labels are attached to application metrics upon ingestion (subject to relabeling/`honor_labels` and label conflicts).

## 10. `on(...)` and `ignoring(...)`: Changing the Matching Key When the Default Fails

This lesson focuses on the **default**, but you need to know these two keywords because most real-world issues occur when both sides **do not have identical label sets**.

### `on(...)`: Only Listed Labels Are Used for Matching

```promql
demo_match_error_code_rate{job="demo-join"}
/
on (job, instance, service, env, method)
demo_match_request_rate{job="demo-join"}
```

The intent is to match on those 5 labels and ignore `code` on the error metric. **However, if GET has both code 500 and 503**, two LHS series share the same key while RHS GET has one series. This is a many-to-one case, so division **without `group_left`** can return an error. `on(...)` **does not automatically sum** 500 and 503.

### `ignoring(...)`: Exclude One or More Specific Labels

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring (code)
demo_match_request_rate{job="demo-join"}
```

With the dataset above, this operation also hits the issue where GET 500 and GET 503 share the same matching key after ignoring `code`. `ignoring` **does not** turn many-to-one into one-to-one.

### When Is Each Approach Chosen?

| Purpose | Use | Risk |
| --- | --- | --- |
| Match only on canonical identity keys `service,cluster,namespace` | `on(service,cluster,namespace)` | Accidentally omitting `instance`, causing multiple series to collide on the key |
| Both sides differ by one auxiliary label `code` and each method still has one series | `ignoring(code)` | If each method has multiple codes, many-to-one occurs |
| Match application metric with `up` per target | `on(job,instance)` | Must verify `job+instance` sufficiently distinguishes targets |
| Keep each `code` and divide by the same per-method total | `ignoring(code) group_left` | Must genuinely be many-to-one with a unique RHS |
| Total errors per method divided by total requests per method | `sum by(...)` first, then divide | Loses per-code breakdown, but produces the right total ratio |

**Rule of thumb:** **inspect both label sets first**, state the matching key in plain words, verify uniqueness per key, and only then decide whether to use `on`, `ignoring`, or aggregation.

## 11. One-to-One Matching Does Not Require Both Vectors to Have the Same Element Count

“One-to-one” does not mean both vectors must have the same length. It means each result takes only **one LHS element and one RHS element** with a unique matching key.

For example:

```text
LHS: GET, POST
RHS: GET, POST, PUT, DELETE
```

Only two pairs, GET and POST, are computed; the two extra elements on RHS do not cause a many-to-one error and are not automatically included in the arithmetic result.

Conversely, if ignoring `code` produces:

```text
LHS: GET+500, GET+503, POST+500
RHS: GET, POST
```

then GET creates **two elements with the same matching key** on LHS, which is no longer one-to-one. This can trigger an error in arithmetic/comparison without a group modifier, even though LHS and RHS have only 3 and 2 elements respectively.

### Checking Uniqueness by Intended Key

When intending to match on `job,instance,service,env,method`, check first:

```promql
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

If GET returns **2**, that is evidence of two error series sharing the same key after dropping `code`. It is not a “random” Prometheus bug; the data has a `code` dimension that the query actively ignored.

Check the right-hand side:

```promql
count by (job, instance, service, env, method) (
  demo_match_request_rate{job="demo-join"}
)
```

Expect **1** per method if the exporter builds the schema like the lab. In real systems, `route`/`status`/`cluster` labels can change the count; check **both sides**, not just the side mentioned in the error.

### Choosing the Right Fix

**To get total errors per method:**

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

Aggregation creates exactly one series per matching key on LHS. Then **default** division matches RHS with the same labels, without needing `ignoring(code)`.

**To get each error code's share of total requests per method:**

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring (code) group_left
demo_match_request_rate{job="demo-join"}
```

This is **intentional many-to-one**. The left side preserves `code` granularity, and RHS is a single total per method. `group_left` is not default behavior; use it only when the 500/503 series genuinely need to be divided by the same GET total.

## 12. Matching Key and Arithmetic Output Step by Step

To evaluate any query of the form `A / B`, follow this process:

1. **Inspect A and B separately** as instant queries at the **same evaluation timestamp**.
2. Note each element's label set and distinguish target, metric, and external labels.
3. **Exclude the metric name** from default matching key reasoning; do not drop other labels without an appropriate keyword.
4. Compare the elements' label sets: do their **keys and values** match?
5. For arithmetic/comparison, check that each matching key has at most one element per side.
6. Produce results only for matched pairs; do not synthesize absent elements.
7. Check **units**: bytes/bytes gives a ratio, cores/cores gives a ratio, requests/s divided by requests/s gives a ratio. Dividing total requests by queue depth has mismatched semantics, so even correct matching is meaningless.
8. Verify output values and labels, especially the post-operation metric name, before putting them into recording/alerting rules.

### Illustration on the Small Dataset

| Step | GET | POST | PUT |
| --- | --- | --- | --- |
| LHS error_rate | 8 | 4 | Absent |
| RHS request_rate | 120 | 80 | 20 |
| Default matching | Matched | Matched | No match |
| Division | 0.0667 | 0.05 | No series |
| Valid conclusion | Measurable error ratio | Measurable error ratio | **Insufficient data** on error ratio |

This point is repeated throughout the lab: **syntactic validity does not guarantee all business entities appear in the result**.

## 13. Does the Output Keep the Same Metric Name and Labels as the Inputs?

The answer depends on the **operator type** and modifiers:

| Operation | Result labels | Result metric name |
| --- | --- | --- |
| `A + B` or `A / B` (vector/vector, float) | From the matching key / corresponding grouping labels of the result | **Dropped** in arithmetic |
| `A > B` (without `bool`) | Labels of matched elements preserved per matching rules | Usually keeps **LHS** metric name, except cases like `on`/`group_right` |
| `A > bool B` | Elements for matched pairs, value 0 or 1 | **Dropped** |
| `A and B` | Keeps LHS elements with matching RHS | Keeps **LHS** metric name and value |
| `A or B` | Keeps LHS and unmatched RHS | Keeps original name/value of selected elements |
| `A unless B` | Keeps only LHS elements without matching RHS | Keeps original **LHS** name/value |

This describes the **operator's output**, not the rule for determining matching keys. Two metrics with different names **can still match by default** if their normal labels are identical.

For example:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

yields arithmetic series without `__name__` like the original metrics. A new recording rule can be used to assign a name:

```yaml
- record: checkout:simulated_error_fraction
  expr: |
    demo_match_error_rate{job="demo-join"}
    /
    demo_match_request_rate{job="demo-join"}
```

Note that the YAML snippet above is a **rule fragment**; it must sit inside `groups[].rules[]` of a valid rules file for Prometheus to load it.

### Do Not Assume All Labels Are Preserved Mechanically

When using `on(...)`, `ignoring(...)`, or group modifiers, the output label set follows specific rules and does not necessarily mirror LHS. If you use `sum by(...)` before matching, labels not listed in `by` were already **removed from the input vector**. Therefore, inspect the labels of the **entire final expression** in the Prometheus expression browser rather than inferring from a single raw metric.

### A Common Case: Two Differently Named Sources with Identical Labels

```text
app_http_errors_per_second{service="checkout",instance="a"} 5
app_http_requests_per_second{service="checkout",instance="a"} 100
```

They match by default to yield 0.05, even though the metric names differ. Requiring “identical metric names” would make measuring errors/requests impossible, which is why `__name__` is treated specially.

## 14. Self-Contained Lab: Matched Pairs, Missing Pairs, and Key Collisions

This lab uses **Docker Compose**, **Prometheus**, and a standard Python exporter, sufficient for hands-on practice on a single dataset. The learning focus is *matching labels*, not production exporter deployment. The lab's `*_rate` metrics are **Gauges simulating precomputed rates (in events/second)**, not Counters. For real applications, compute rates using `rate(Counter[W])`.

### Expected Dataset

| Metric | Method | Code | Value | Unit |
| --- | --- | --- | ---: | --- |
| `demo_match_request_rate` | GET | No code label | 120 | requests/s |
| `demo_match_request_rate` | POST | No code label | 80 | requests/s |
| `demo_match_request_rate` | PUT | No code label | 20 | requests/s |
| `demo_match_error_rate` | GET | No code label | 8 | errors/s |
| `demo_match_error_rate` | POST | No code label | 4 | errors/s |
| `demo_match_error_budget_rate` | GET | No code label | 10 | errors/s |
| `demo_match_error_budget_rate` | POST | No code label | 3 | errors/s |
| `demo_match_error_budget_rate` | PUT | No code label | 2 | errors/s |
| `demo_match_error_code_rate` | GET | 500 | 6 | errors/s |
| `demo_match_error_code_rate` | GET | 503 | 2 | errors/s |
| `demo_match_error_code_rate` | POST | 500 | 4 | errors/s |
| `demo_match_zero_case` | PATCH | None | 0 | simulated count |
| `demo_match_denominator_case` | PATCH | None | 40 | simulated count |

All demo series also include `service="checkout"` and `env="lab"`. Prometheus adds `job="demo-join"`, `instance="demo-exporter:8000"` for scraped metrics. There are **no** other arbitrary target labels in the lab config so you can easily cross-check matching keys after aggregation.

The two PATCH metrics are designed to distinguish **a matched pair with numerator 0** from **PUT missing `error_rate` entirely**.

### 14.1. Preparing Directories

On Linux or a POSIX terminal with Docker Compose:

```bash
mkdir -p prometheus-vector-match-lab/config
mkdir -p prometheus-vector-match-lab/exporter
cd prometheus-vector-match-lab
```

File tree:

```text
prometheus-vector-match-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

In PowerShell, create the same directories using the appropriate commands. All paths in Compose are relative to the project, so ensure you are in the right directory before running.

### 14.2. Simulated Python Exporter

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def sample(metric: str, method: str, value: float, code=None) -> str:
    # Labels exist on application metrics, not automatically on up.
    labels = [
        'service="checkout"',
        'env="lab"',
        f'method="{method}"',
    ]
    if code is not None:
        labels.append(f'code="{code}"')
    return f"{metric}{{{','.join(labels)}}} {value}"


FAMILIES = [
    (
        "demo_match_request_rate",
        "Simulated total request rate by method, per second.",
        [
            ("GET", 120, None),
            ("POST", 80, None),
            ("PUT", 20, None),
        ],
    ),
    (
        "demo_match_error_rate",
        "Simulated error rate by method, per second.",
        [
            ("GET", 8, None),
            ("POST", 4, None),
        ],
    ),
    (
        "demo_match_error_budget_rate",
        "Simulated maximum allowed error rate by method, per second.",
        [
            ("GET", 10, None),
            ("POST", 3, None),
            ("PUT", 2, None),
        ],
    ),
    (
        "demo_match_error_code_rate",
        "Simulated error rate by method and HTTP error code.",
        [
            ("GET", 6, "500"),
            ("GET", 2, "503"),
            ("POST", 4, "500"),
        ],
    ),
    (
        "demo_match_zero_case",
        "A deliberately present sample whose value is zero.",
        [
            ("PATCH", 0, None),
        ],
    ),
    (
        "demo_match_denominator_case",
        "A deliberately present denominator for PATCH.",
        [
            ("PATCH", 40, None),
        ],
    ),
]


def make_exposition() -> str:
    lines = []
    for name, description, samples in FAMILIES:
        lines.append(f"# HELP {name} {description}")
        lines.append(f"# TYPE {name} gauge")
        for method, value, code in samples:
            lines.append(sample(name, method, value, code))
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return
        data = make_exposition().encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type", "text/plain; version=0.0.4; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Fixed Gauges let you compare **exact values** without waiting for Counters to increment. In production, error/request counts fluctuate continuously, there are more metric families, and scraped data has more complex discovery/relabeling labels.

This exporter is **for lab use only**, with no authentication/TLS. Do not publish the endpoint publicly or copy fixed patterns into real operational applications. Attaching request ID, user ID, or routes with dynamic IDs creates high cardinality.

### 14.3. Prometheus Scrape Configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-join
    scrape_interval: 10s
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]
```

Be careful **not** to add extra `team`, `pod`, or `region` labels via `static_configs.labels` in the lab. Such labels may be valid in production, but they will alter matching keys if you aggregate one side and accidentally omit them.

### 14.4. Docker Compose

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Image tags in the lab are fixed examples, **not claims of the latest version**. In real operations, check release notes, registries, and security updates, and pin digests if required by policy. The Prometheus port binds to the host loopback to avoid exposing the API broadly in the lab; the exporter is only reachable over the Docker Compose network.

`depends_on` **does not wait for the exporter to be ready**, so the first scrape may be DOWN; check logs and confirm subsequent scrapes.

### 14.5. Running and Verifying

In the lab directory:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Open `http://127.0.0.1:9090`, check **Status → Targets**, job `demo-join`. After a few scrape cycles:

```promql
up{job="demo-join"}
```

```promql
demo_match_request_rate{job="demo-join"}
```

```promql
demo_match_error_rate{job="demo-join"}
```

```promql
demo_match_error_code_rate{job="demo-join"}
```

Expect respectively: `up=1`, `request_rate` has **3 series**, `error_rate` has **2 series**, and `error_code_rate` has **3 series**. Inspect labels in Prometheus rather than inferring from JSON or UI row order.

## 15. Experiment 1: Default Matches GET/POST and Drops PUT

First inspect both sides:

```promql
demo_match_error_rate{job="demo-join"}
```

```promql
demo_match_request_rate{job="demo-join"}
```

Next run:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Expect **two series**:

```text
{env="lab",instance="demo-exporter:8000",job="demo-join",method="GET",service="checkout"}  0.066666...
{env="lab",instance="demo-exporter:8000",job="demo-join",method="POST",service="checkout"} 0.05
```

Label order in output may vary, but the **label set and values** must match. There is no PUT result because the error metric does not emit PUT.

### Reverse Question: Which Requests Lack `error_rate`?

```promql
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

Expect **PUT=20**. This is a **series presence check**, not proof that PUT actually has 0 errors.

### Verify True 0 Differs from Missing

```promql
demo_match_zero_case{job="demo-join"}
/
demo_match_denominator_case{job="demo-join"}
```

Expect one **method="PATCH"** series with value **0/40 = 0**. In the PATCH case, both numerator **0** and denominator **40** were scraped; in the earlier PUT case, the numerator **did not exist**.

### Additional Checkpoints

```promql
count(
  demo_match_error_rate{job="demo-join"}
  /
  demo_match_request_rate{job="demo-join"}
)
```

Expect **2**. This is the number of **resulting series**, not the total error ratio.

```promql
count(
  demo_match_request_rate{job="demo-join"}
  unless
  demo_match_error_rate{job="demo-join"}
)
```

Expect **1** because only PUT lacks a corresponding error metric.

## 16. Experiment 2: A Metric with `code` Label Does Not Match by Default

Inspect:

```promql
demo_match_error_code_rate{job="demo-join"}
```

It has an extra `code="500"` or `code="503"` compared to the total metric:

```promql
demo_match_request_rate{job="demo-join"}
```

Try the **default** division:

```promql
demo_match_error_code_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Expected: **empty vector**. No error series has the exact same label set as RHS because all per-code error series carry `code`, which the total lacks.

**This is not an arithmetic error**: Prometheus simply cannot find pairs. You can have two separate queries that each return plenty of data, yet their division is still empty due to **different label schemas**.

### Probing the Situation via Final Label Sets

```promql
count by (job, instance, service, env, method, code) (
  demo_match_error_code_rate{job="demo-join"}
)
```

```promql
count by (job, instance, service, env, method) (
  demo_match_request_rate{job="demo-join"}
)
```

Compare labels on both results: only the error metric has `code`. Do not conclude “actual errors = 0” just because the ratio query is empty.

### Can `ignoring(code)` Fix It?

Try:

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring(code)
demo_match_request_rate{job="demo-join"}
```

**Expect a matching error**: for GET, two left-hand series share the same matching key after ignoring `code`, while the right-hand side has one GET. Prometheus does not automatically sum 500 and 503 into 8.

This is an intentional experimental step; an error like “multiple matches for labels” or “many-to-one matching must be explicit” demonstrates a **non-unique matching key**, not lost data.

## 17. Experiment 3: Aggregate to One-to-One, or Keep Intentional Many-to-One

### Approach A — Sum Errors by Method, Then Match by Default

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

Expect two series: **GET=8**, **POST=4**. The `code` label has been dropped and the 500/503 elements for GET were summed. Now:

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

Expect **two series** GET ≈ 0.0667 and POST = 0.05, matching the ratios from `demo_match_error_rate`.

**Why does this work?** After `sum by(...)`, LHS and RHS share the same labels `job,instance,service,env,method`. No `code` label remains, and each method has one element on each side. This is **default one-to-one matching** after a proper schema transformation.

### Approach B — Keep Each Code with Explicit Many-to-One

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring(code) group_left
demo_match_request_rate{job="demo-join"}
```

Expected:

| Method | Code | Numerator | Denominator | Ratio |
| --- | --- | ---: | ---: | ---: |
| GET | 500 | 6 | 120 | 0.05 |
| GET | 503 | 2 | 120 | 0.01667… |
| POST | 500 | 4 | 80 | 0.05 |

`group_left` lets **multiple LHS series** match **one RHS series** by the matching key after `ignoring(code)`. The `code` breakdown is preserved in the output. This is **not** default behavior, but a conditional many-to-one operation.

### Why Not Use a Group Modifier to “Fix Every Error”?

If RHS has multiple series with the same matching key due to duplicate scrape jobs or an added `replica` label, `group_left` still will not yield a valid unique match. The side designated as “one” must genuinely have **one element per key**. Group modifiers can also produce more output series and increase rule/dashboard complexity. Verify uniqueness and business meaning before using them.

### Do Not Blindly Use `sum without(code)`

An alternative:

```promql
sum without (code) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

In the lab, `sum without(code)` may be equivalent to `sum by(job,instance,service,env,method)`. In production, however, `without(code)` keeps **every other label**, including `pod_uid`, `revision`, `endpoint`, or `cluster` newly added to one side. When the schema changes, matching can suddenly become empty. Use `by(...)` when you want an **explicit output label contract**, or `without(...)` when you intentionally want to keep all remaining labels and control the schema.

## 18. Experiment 4: Comparison, `bool`, and Set Operators

### Compare Raw `error_rate` Against Budget

```promql
demo_match_error_rate{job="demo-join"}
>
demo_match_error_budget_rate{job="demo-join"}
```

Expected: only **POST=4**, because 4 > 3. GET 8 > 10 is false; PUT has no LHS so it does not appear.

With `bool`:

```promql
demo_match_error_rate{job="demo-join"}
> bool
demo_match_error_budget_rate{job="demo-join"}
```

Expected: **GET=0**, **POST=1**, no PUT. If you use this expression directly as an alerting rule, remember **GET=0 is still a present sample in the instant vector**.

### Set Intersection / Union / Difference

```promql
# Intersection: keeps GET/POST from LHS.
demo_match_error_rate{job="demo-join"}
and
demo_match_request_rate{job="demo-join"}
```

```promql
# Union: GET/POST from error_rate, PUT from request_rate.
demo_match_error_rate{job="demo-join"}
or
demo_match_request_rate{job="demo-join"}
```

```promql
# Difference: only PUT from request_rate.
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

These are **presence** examples, not automatic sums or ratios. With `or`, the GET value in the result is **8**, not 120, because RHS GET has an LHS match and does not need to be added to the union.

### Warning When Inspecting Metric Names

With `and`/`unless`, the result keeps the metric name and value from LHS. With `or`, GET/POST elements carry the error metric name while PUT can carry the request metric name. Thus a union result **can contain multiple metric names**. Do not create a recording rule named after a single business metric from a union without standardizing semantics.

## 19. Querying via the Prometheus HTTP API and Identifying Errors

In the lab, use the API to inspect the JSON response:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_match_error_rate{job="demo-join"} / demo_match_request_rate{job="demo-join"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

A successful response looks like:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "env": "lab",
          "instance": "demo-exporter:8000",
          "job": "demo-join",
          "method": "GET",
          "service": "checkout"
        },
        "value": [1735689600, "0.06666666666666667"]
      }
    ]
  }
}
```

This is a **truncated JSON sample illustrating one element**, not the full lab response (in practice POST is also included and the timestamp reflects the query time). Field `value[0]` is the Unix evaluation timestamp, and `value[1]` is the sample value represented as a string.

A **valid query with no matching pairs** can return:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Whereas a many-to-one error from incorrect `ignoring(code)` typically returns:

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "many-to-one matching must be explicit ..."
}
```

The error message above is **illustrative**; exact wording and HTTP status codes may vary by Prometheus version and duplicate type. Do not confuse a **successful empty vector** with a **query execution error**. Inspect `status`, `errorType`/`error`, and the contents of `data.result`.

### Testing Cardinalities Before Joining

```promql
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

```promql
count by (job, instance, service, env, method) (
  demo_match_request_rate{job="demo-join"}
)
```

If the counts are GET=2 on LHS and GET=1 on RHS, one-to-one on that key is **not safe**. You now know how to explain the error before changing modifiers.

## 20. PromQL `fill` Feature: A New Exception, Not the Default

Some newer Prometheus versions offer **experimental fill modifiers** that change the behavior of dropping unmatched elements in binary operations by substituting the missing side with a **default float value**. Under current documentation, this feature requires enabling:

```text
--enable-feature=promql-binop-fill-modifiers
```

Example for use only **in supported environments with the feature flag enabled**:

```promql
demo_match_error_rate{job="demo-join"}
/
fill_left(0)
demo_match_request_rate{job="demo-join"}
```

The intent here is to supply a numerator of 0 for method PUT **which has RHS but lacks LHS**. However, **this is a very strong business assumption**: missing an error metric **does not guarantee 0 errors** if the exporter has not initialized the series, the metric became stale, scraping failed, or instrumentation changed.

Modifiers described in recent docs include `fill(value)`, `fill_left(value)`, and `fill_right(value)`; they do **not** create series when **both sides are missing**, and they do not apply to set operators. Histogram samples are not supported in this fill path. They also have constraints with `on/ignoring/group_left/group_right` and modifier ordering.

**This lesson's Compose lab does not enable this feature flag.** Do not enable it on a production Prometheus just to “fix” No data ratios without verifying the metric contract and version. In **default** behavior, unmatched elements are still **dropped from arithmetic/comparison operations**.

## 21. Practical Application: HTTP Error Ratio Between Two Rated Counters

For Spring Boot, Go, or HTTP exporters, a common metric is:

```text
http_requests_total{job="checkout",service="checkout",method="GET",code="200"} ...
http_requests_total{job="checkout",service="checkout",method="GET",code="500"} ...
http_requests_total{job="checkout",service="checkout",method="POST",code="200"} ...
```

This is a **Counter** with multiple `code` labels. To compute the HTTP 5xx error ratio, you need total errors/sec divided by total requests/sec, with both sides sharing the **same label key**.

### Step 1 — Define Scope and Units

Both sides have units of `requests/second` after calling `rate`. Do not divide a cumulative Counter on a freshly started Pod by a cumulative Counter on a Pod running for a week and call the result the current error ratio.

### Step 2 — Compute Counter Rates per Series First

```promql
rate(
  http_requests_total{
    job="checkout",
    code=~"5.."
  }[5m]
)
```

```promql
rate(
  http_requests_total{
    job="checkout"
  }[5m]
)
```

These two vectors usually do not match by default because they still have different `code` labels by status; they may also have `instance`/`route`/`method` labels.

### Step 3 — Explicitly Aggregate to the Same Label Set

For example, requiring error ratio **by service and method**:

```promql
sum by (service, method) (
  rate(
    http_requests_total{
      job="checkout",
      code=~"5.."
    }[5m]
  )
)
/
sum by (service, method) (
  rate(
    http_requests_total{
      job="checkout"
    }[5m]
  )
)
```

After both `sum by(service,method)` calls, each side has at most one series per `service+method` pair. **Default one-to-one matching** works because both vectors have identical result label sets.

**In multi-cluster systems**, you must include `cluster` in both `sum by(cluster,service,method)` expressions if identically named services across different clusters must not be merged. Otherwise, you may compute a syntactically valid “combined error ratio” with the wrong scope.

### Condition for a Zero Error Ratio

If the exporter does not emit `code="500"` before any error occurs, the numerator may **lack a series** for a service/method even though requests exist underneath. Then the ratio can be **empty**, not 0%. `sum by(...)` cannot invent a label group absent from its input.

Valid approaches depending on the data contract:

1. **Initialize zero series at the source** for specified label combinations, when supported by the metrics library.
2. Ensure total requests and total errors **share the same label key** and are instrumented consistently.
3. If an absent numerator is intentionally treated as 0 **when the denominator truly exists and telemetry is reliable**, build a controlled label-preserving fallback from the denominator, separate from target DOWN / missing metric cases.
4. Without sufficient evidence, dashboards should display **No data/unknown**, not report a 0% error SLO.

### Why `or vector(0)` Does Not Fix Everything

```promql
sum by (service, method) (rate(http_requests_total{code=~"5.."}[5m]))
or vector(0)
```

`vector(0)` has an **empty label set**. It does not generate entries for each missing `service+method`. The result can include a 0 series that **does not share label keys** with the denominator, and default division will still fail to match as intended. If a zero-fallback policy actually exists, generate 0 series **keyed from an existing, reliable source** rather than forcing a single global 0.

## 22. Comparing JVM, Container, and Kubernetes: Same Service Name Is Not Enough to Match

In real infrastructure, metrics from different exporters rarely share the exact same label set:

| Source | Common labels | Issue with default matching |
| --- | --- | --- |
| Spring Boot/Micrometer | `job,instance,application,area,id` | Heap memory pools have `area/id`; process metrics do not necessarily have them |
| cAdvisor/kubelet | `cluster,node,namespace,pod,container,id,image` depending on provider | May include parent cgroups, infra containers, multiple series per Pod |
| kube-state-metrics | `cluster,namespace,pod,container,resource,unit,node` and more | Resource limits are configuration metrics; keys often differ from cAdvisor |
| node_exporter | `job,instance,device,mountpoint,fstype` | Disk metrics have device/mountpoint; host CPU labels differ |
| HTTP application | `service,route,method,code,instance` | Error numerator by code and request denominator differ in dimensions |

### Conceptual Example: Kubernetes CPU Usage vs. CPU Limit

The numerator can be:

```promql
sum by (cluster, namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      container!="",
      container!="POD"
    }[5m]
  )
)
```

The value is **equivalent CPU cores** over time.

The denominator from kube-state-metrics, in clusters with matching metrics and label sets, can be:

```promql
max by (cluster, namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  } > 0
)
```

Assuming the limit side retains exactly **one positive series** per `cluster+namespace+pod+container` after aggregation, both expressions can be divided:

```promql
sum by (cluster, namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      container!="",
      container!="POD"
    }[5m]
  )
)
/
max by (cluster, namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  } > 0
)
```

Here **`on(...)` is unnecessary** because both sides were aggregated to the same `cluster,namespace,pod,container` label set and have a one-to-one relationship on that key.

**However, this is a conditional design pattern, not a universal copy/paste:**

- Not all kubelet/cAdvisor/CRI providers emit the same metric names/labels.
- `cluster` may be missing on one source; `namespace/pod/container` may be missing or formatted differently.
- Some KSM sources emit series with extra labels/duplicates; `max by` can mask conflicting limit values for the same logical container unless checked separately.
- Not every container has a **finite CPU limit**; denominator queries must avoid 0/undefined values and distinguish limits from CPU requests.
- Root/parent cgroups and duplicate scrape streams must be excluded before aggregating CPU usage.
- The two metrics may come from **different sample timestamps/updates** within the same evaluation time. Matching labels do not prove perfectly synchronized measurement.

### Lesson Learned

To achieve an accurate division across JVM, container, and orchestrator metrics, unify the **identity scope** (`cluster/namespace/pod/container` or `service/instance`), **units**, and **label ownership**. Only then construct vector/vector operations. Adding `group_left` or `ignoring` before verifying data sources can cause serious errors.

## 23. Staleness and Query Time: Two Series That Used to Match May Not Match Now

Matching occurs over **elements of two instant vectors at the same evaluation time**. It is not a historical table join just because they once shared labels.

Suppose:

```text
10:00  error_rate GET=8, request_rate GET=120
10:01  error_rate GET is no longer emitted by the exporter
10:01  request_rate GET is still scraped
```

After Prometheus marks `error_rate` as stale:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

**no longer** has a GET pair, even though TSDB still holds `error_rate` history from 10:00. With `last_over_time(error_rate[5m])` or `rate(error_counter[5m])`, you might still see data from the past, which does not prove the metric is currently active.

### Steps to Check When an Operation Returns Empty

```promql
up{job="demo-join"}
```

```promql
demo_match_error_rate{job="demo-join"}
```

```promql
demo_match_request_rate{job="demo-join"}
```

```promql
count_over_time(demo_match_error_rate{job="demo-join"}[5m])
```

If `up=0`, focus on scrape errors. If `up=1` yet a metric family is missing, inspect the exporter, metric relabeling, label schema, and target conditions. If both sides have data, **then** dive into the matching key.

### Labels After a Rollout

If a new exporter version adds `revision="v2"` to **only one side**, default division loses pairs even though `job`, `instance`, and `method` did not change. If one side changes `instance` due to a Pod rollout, the two time series will also fail to match unless you aggregate by an appropriate service key.

**Do not** solve every label change immediately with `ignoring(revision,instance)`: you may create an overly broad matching key, causing two replicas of the same service to collide. In many cases, **aggregating per service first** is safer than arbitrarily matching per instance.

## 24. Recording Rules and Alerting Rules Using Default Matching

### 24.1. Recording Rule: Simulated Error Ratio

Create `rules/demo.rules.yml` in the **lab directory**, not inside the lesson module:

```yaml
groups:
  - name: demo-vector-matching
    interval: 30s
    rules:
      - record: demo:simulated_http_error_fraction
        expr: |
          demo_match_error_rate{job="demo-join"}
          /
          demo_match_request_rate{job="demo-join"}

      - record: demo:simulated_http_error_by_code_fraction
        expr: |
          demo_match_error_code_rate{job="demo-join"}
          /
          ignoring(code) group_left
          demo_match_request_rate{job="demo-join"}
```

The two rules **differ in granularity**:

- `demo:simulated_http_error_fraction` generates data per method (GET/POST).
- `demo:simulated_http_error_by_code_fraction` retains the `code` dimension for GET/POST, thus generating more series.

Remember that recording rules create **new metric names**, adding series to TSDB. If a pair fails to match, the rule may produce no series for that method. Never report “0% errors” from a non-existent series.

### 24.2. Alert: Errors Exceeding Budget by Method

Example rule based on the default comparison operator:

```yaml
groups:
  - name: demo-vector-alerts
    interval: 30s
    rules:
      - alert: DemoErrorRateExceedsBudget
        expr: |
          demo_match_error_rate{job="demo-join"}
          >
          demo_match_error_budget_rate{job="demo-join"}
        for: 1m
        labels:
          severity: info
        annotations:
          summary: "Error rate exceeds budget for method in lab"
```

In the lab dataset, **POST** exceeds budget while GET does not. **PUT has no LHS** so it does not enter the alert; this is an intentional aspect of the metric contract, not proof that PUT is below threshold. In production, check initialization and denominator/expected method inventory.

### 24.3. Alert: Error Metric Missing While Requests Exist

If the metric contract **requires every method with `request_rate` to also have `error_rate`**:

```yaml
groups:
  - name: demo-vector-data-quality
    interval: 30s
    rules:
      - alert: DemoMethodMissingErrorSeries
        expr: |
          demo_match_request_rate{job="demo-join"}
          unless
          demo_match_error_rate{job="demo-join"}
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "A method has request_rate but is missing error_rate"
```

In the lab, this rule highlights **PUT**. This is a **telemetry quality alert**, not a business error alert. Do not enable it if the exporter is validly designed **not to emit `error_rate` for methods that have never produced an error**.

### 24.4. Alert: Scrape DOWN and Missing Target

```yaml
groups:
  - name: demo-vector-scrape
    interval: 30s
    rules:
      - alert: DemoVectorExporterDown
        expr: up{job="demo-join"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter demo-join is DOWN"
```

If a target is **removed from discovery**, `up` may disappear completely after staleness; `up==0` then has no series to fire on. Add expected inventory or check for job absence when a job must exist. Losing a target is a **different** issue from an unmatched pair between two metrics.

### 24.5. Why You Must Strictly Avoid `> bool` as a Direct Alert Condition

```promql
demo_match_error_rate{job="demo-join"}
> bool
demo_match_error_budget_rate{job="demo-join"}
```

returns GET=0 and POST=1. If used directly as a firing condition, **GET=0 is still an output element**, so the rule can fire an alert for GET. Use a comparison **without `bool`**:

```promql
demo_match_error_rate{job="demo-join"}
>
demo_match_error_budget_rate{job="demo-join"}
```

to keep only methods that truly exceed the budget.

### 24.6. Loading Rules into the Lab for Practice

In the lab directory, create `rules`, place the YAML groups above into valid files (e.g., `demo.rules.yml` and `demo.alerts.yml`), and add to the **root level** of `config/prometheus.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

And add to the **same** `volumes` list of the Prometheus service in `compose.yaml`:

```yaml
  - ./rules:/etc/prometheus/rules:ro
```

This is a fragment of the `volumes` list, **not** a standalone Compose file. Do not create a duplicate `volumes` key in one service. Create the directory/rule files before applying the new mount.

Verify:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

After changing config/mounts, recreate the service per the lab workflow and verify `/api/v1/rules`. Editing rule files does not automatically guarantee Prometheus has **reloaded** them. Passing `promtool check rules` only verifies syntax; test against real/simulated data and inspect matching output before deploying to production.

## 25. Cardinality, Query Performance, and Overly Broad Matching Keys

A syntactically valid match can still be **very resource-intensive** or semantically wrong if too many labels are dropped.

### Typical Risks

1. **Dynamic labels**: `request_id`, `user_id`, `pod_uid`, `trace_id`, or paths with random IDs create many time series and constantly shift matching keys.
2. **Missing new label bug**: one side receives `region` or `revision` during a rollout while the other does not, turning the ratio empty.
3. **Overly broad key**: `on(job)` on a job with thousands of instances places many LHS and RHS elements under the same key, easily causing errors or bad merges when aggregating.
4. **HA double counting**: two scrapers/remote-write replicas write the same metric with different `replica` labels; carelessly dropping `replica` can create duplicate match groups.
5. **Root/parent cgroups**: cAdvisor metrics have multiple cgroup levels; matching or aggregating without filtering to leaf workloads can double-count CPU/memory.
6. **Kubernetes metadata churn**: attaching image ID, Pod UID, or revision on one side without the other breaks queries.
7. **Uncontrolled aggregation**: `sum without(...)` retains unexpected new labels; `sum by(...)` drops labels truly needed to keep clusters separate.
8. **Overmatching**: using `on(service)` across many instances, if you force `group_left` onto unaggregated data, one RHS sample can be reused across too many LHS series, yielding plausible-looking but wrong results.

### Example Size Estimate

Suppose a metric `http_requests_total` has:

```text
20 instances
× 8 route templates
× 4 methods
× 6 response codes
= 3,840 series (assuming all combinations appear)
```

That is only an **estimate**, excluding `cluster`, `namespace`, other exporters, or versions after rollouts. If you use a matcher that ignores `code` without aggregating, a `route+method+instance` group can hit 6 series on LHS, easily causing non-unique matching.

For Grafana panels running similar queries across many timestamps, Prometheus must re-evaluate the match at every step. Reducing series at the source and **aggregating purposefully** is generally more efficient than expanding joins with many group modifiers.

### Diagnosing Element Count per Matching Key

```promql
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

If keys return count >1, investigate the root cause: are the labels dropped during matching essential data dimensions? Do you intend to **sum** them or keep them **split by that dimension**? Do not just make the PromQL error go away.

### Why Not Just `sum by(service)` Everywhere?

If 10 replicas across 2 clusters are all named `checkout`, `sum by(service)` mixes them together. Some problems require a global sum, while others require per-cluster alerts. Which labels to preserve is a **decision about business boundaries and operational ownership**; vector matching merely enforces the decision already expressed in labels.

## 26. Runbook: A Vector/Vector Operation Returns No Results or a Matching Error

### Diagnostic Table

| Symptom | Causes to check | Appropriate action |
| --- | --- | --- |
| Both metrics have data, `A/B` is empty | Inconsistent labels, differing `job/instance/env/code` | Inspect raw labels on both sides, write out matching key |
| One side has code/route, the other does not | Different breakdown dimensions | Aggregate to common labels, or use modifier purposefully |
| `ignoring(code)` throws duplicate error | Multiple codes for the same method | `sum by(...)` or `group_left` if per-code breakdown is needed |
| `on(job)` throws many-to-many | One job has multiple targets per side | Include `instance`/service/namespace or aggregate properly |
| Query succeeds but fewer series than expected | Unmatched elements were dropped | Check with `unless`, expected label inventory |
| Ratio series has `NaN`/`Inf` | Matched pair has denominator 0/`NaN` | Check raw values, do not confuse with no match |
| `A > B` only has POST | Comparison without `bool` filters false elements | Use `> bool` only for inspection dashboards, not direct alerts |
| `A > bool B` still lacks PUT | PUT has no LHS series | `bool` does not create missing matching keys |
| `A and up` is empty even though target is UP | App metric has extra labels compared to `up` | Use `and on(job,instance)` when identity is valid |
| Ratio empty after rollout | Added `revision` label or `instance` changed | Inspect post-ingest labels, use a stable schema |
| Ratio missing for just one Pod | Pod stopped emitting metrics or target is stale | Check `up`, metric presence, timestamps, relabeling |
| Join double-counts after HA migration | Duplicate scrapes or external labels | Check jobs/scrape URLs, deduplicate per architecture |
| `or vector(0)` fails to add PUT to ratio | Scalar zero has empty labels, generates no matching key | Fix metric contract / keyed zero series |
| Metric name “disappears” after division | Vector/vector arithmetic drops `__name__` | Define a new recording rule name; do not rely on original name |
| Grafana No data yet `up=1` | Label schema, dropped metric, or no match | Inspect raw metric and each side independently |
| Native histogram query has few series | Invalid operation on histogram/float pair | Use conversion/aggregation suitable for sample type |
| Query reports unknown fill modifier | Unsupported feature flag/version | Do not use experimental fill by default |
| Rule fires even though `bool` comparison is 0 | Alert uses `> bool` directly | Use filtering comparison without `bool` |

### 9-Step Procedure

**Step 1 — Confirm query and timestamp:** in Grafana, inspect the exact expression, variables, label filters, and instant/range evaluation. Do not guess from a panel screenshot lacking timestamps.

**Step 2 — Check scrape/discovery:** `up` for each job, `/api/v1/targets`, raw exporter `/metrics`, metric relabeling. If there is no data at the source, do not adjust `on(...)` first.

**Step 3 — Run each side independently:** split `A / B` into query A and query B at the same timestamp; inspect element count, labels, and units.

**Step 4 — List matching keys:** enumerate `job,instance,service,env,method,code,region,cluster` present on each side. Identify which labels must be preserved.

**Step 5 — Check uniqueness:** run `count by(<matching labels>)(A)` and `count by(<matching labels>)(B)`. For one-to-one, each matching key needs at most one element per side.

**Step 6 — Choose the right transformation:** if differing by code/status and total errors are needed, aggregate first. If per-code breakdown is needed, use `ignoring(code) group_left` with one RHS element per method.

**Step 7 — Interpret results accurately:** empty vector differs from zero; matched with denominator 0 differs from no-match; `bool` only turns values of **matched pairs** into 0/1.

**Step 8 — Test failure cases:** remove a metric, change a label on one side, create duplicate keys, restart exporter; test recording/alerting rules and no-data behavior.

**Step 9 — Finalize the metric contract:** if the issue stems from instrumentation, fix it at the source and standardize labels rather than having every Grafana panel work around it differently.

### Quick Checks in the PromQL Expression Browser

```promql
# 1. Which targets exist?
up{job="demo-join"}
```

```promql
# 2. What is on the left-hand side?
demo_match_error_rate{job="demo-join"}
```

```promql
# 3. What is on the right-hand side?
demo_match_request_rate{job="demo-join"}
```

```promql
# 4. What lacks a match on full labels?
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

```promql
# 5. Is the intended key unique?
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

```promql
# 6. What does the arithmetic operation actually return?
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Keeping the habit of checking **each side + matching key + final query** saves far more time than randomly trying modifiers.

## 27. Practice Exercises with Answers

The exercises below use the defined **lab dataset** or explicitly stated simulated series. You can try them in Prometheus and compare answers. Distinguish **the operation's result**, **series presence state**, and **business interpretation**.

### Exercise 1 — Predict Pair Count

Side A has `method=GET,POST`. Side B has `method=GET,POST,PUT`. All other labels are identical. For `A / B`, how many result elements are produced?

**Answer:** **2** pairs: GET and POST. PUT has no matching LHS so it is dropped; PUT=0 is not added by default.

### Exercise 2 — Different Metric Names

`demo_match_error_rate` and `demo_match_request_rate` have different metric names. Does this automatically prevent them from matching?

**Answer:** **no**. The metric name `__name__` is not a requirement forcing two metrics to share a name in default vector matching. Compare their normal label sets and values.

### Exercise 3 — One Extra Label

Do `A{job="x",instance="a",method="GET",code="500"}` and `B{job="x",instance="a",method="GET"}` match by default?

**Answer:** **no**. A has an extra `code`. To compute total GET errors against GET requests, aggregate A to the desired label set or use an appropriate modifier if keeping `code` is truly needed.

### Exercise 4 — Different Label Values

Do `A{method="GET",env="prod"}` and `B{method="GET",env="staging"}` match?

**Answer:** no, because `env` differs. Dropping `env` is only valid if business policy permits merging prod and staging, which is rarely right for production alerts.

### Exercise 5 — Computing GET Errors/Requests

In the lab, GET has 8 errors/s and 120 requests/s. What is the result of the default division?

**Answer:** `8/120 = 0.066666…`, about **6.67%**. This result applies only to GET where both sides have data, not the whole service ratio when POST/PUT also exist.

### Exercise 6 — Non-Existent Numerator

The lab has PUT requests/s=20, but `demo_match_error_rate{method="PUT"}` does not exist. Is the PUT ratio 0%?

**Answer:** **undetermined from this division**. The PUT result has **no series**. To report 0%, you need a contract proving the numerator is zero or a conditionally designed fallback, not assuming missing=zero.

### Exercise 7 — Numerator with an Explicit Sample Equal to 0

Two metrics `demo_match_zero_case{method="PATCH"}=0` and `demo_match_denominator_case{method="PATCH"}=40` share the same label set. What is the ratio?

**Answer:** **0**, a valid result because both elements exist and match. Different from PUT in Exercise 6.

### Exercise 8 — Division by 0

With `vector(8)/vector(0)`, is the output empty or a special value?

**Answer:** both elements share the same empty label set so they **match**; float division by 0 yields `+Inf` per IEEE 754. Do not confuse this with having no matching pair.

### Exercise 9 — Comparison Without `bool`

The lab has GET error=8/budget=10 and POST error=4/budget=3. Which elements and values does `error > budget` return?

**Answer:** only **POST=4**. Without `bool`, comparison filters out false results and preserves the **LHS** value of pairs satisfying the condition.

### Exercise 10 — Comparison with `bool`

With the same data, what does `error > bool budget` return?

**Answer:** **GET=0**, **POST=1**. No PUT because there is no matching LHS. Do not use this expression directly as a firing alert because a sample with value 0 is still present.

### Exercise 11 — The `or` Operator

With `error_rate` GET=8, POST=4 and `request_rate` GET=120, POST=80, PUT=20, what values does `error_rate or request_rate` return?

**Answer:** GET=8 and POST=4 from LHS, PUT=20 from RHS. `or` is a presence-based union; it does **not** add values of matched pairs.

### Exercise 12 — The `unless` Operator

What does `request_rate unless error_rate` return in the lab? Can you call it “methods with zero errors”?

**Answer:** it returns **PUT=20**, i.e., methods that have a request series but **no matching `error_rate` series**. That is insufficient evidence to conclude PUT actually has no errors.

### Exercise 13 — Matching with `up`

`up{job="checkout",instance="a"}=1`, while the application metric also has `method="GET"`. Does `http_requests_total and up` match by default? How do you filter for UP targets?

**Answer:** no default match when label sets differ. When `job,instance` is genuinely the target key, you can write:

```promql
http_requests_total{job="checkout"}
and on (job, instance)
(up{job="checkout"} == 1)
```

With multiple clusters or HA streams, verify the appropriate identity key as well.

### Exercise 14 — Why Does `ignoring(code)` Still Error?

The lab has GET error code 500=6 and code 503=2; RHS only has GET requests=120. Why does `A / ignoring(code) B` not automatically return two ratios?

**Answer:** ignoring `code` gives both LHS GET series the **same matching key**; one-to-one division is no longer unique. For per-code breakdown, use `ignoring(code) group_left` when RHS is unique; for total GET before dividing, use `sum by(job,instance,service,env,method)` and then divide by default.

### Exercise 15 — Aggregating to Fix the Schema

Write the division of total errors per method from `demo_match_error_code_rate` by total requests **without needing a group modifier**.

**Answer:**

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

When both sides have exactly these labels and are unique per method, default one-to-one matching works.

### Exercise 16 — Business-Driven Many-to-One

You want three separate ratios: GET/500, GET/503, POST/500; should you aggregate `code` or use `group_left`?

**Answer:** preserve `code` using:

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring(code) group_left
demo_match_request_rate{job="demo-join"}
```

This is **intentional many-to-one**. If you wanted one overall ratio for GET, `sum by(...)` aggregation would be the right choice.

### Exercise 17 — Error Ratio from Counters

An HTTP Counter has labels `service,instance,method,code`. Why does directly using `http_requests_total{code=~"5.."} / http_requests_total` usually fail to give the right result?

**Answer:** series per code have different labels, and cumulative Counters also have different resets/process lifetimes. You need `rate` first to measure speeds, then aggregate numerator and denominator to the **same label set** such as `service,method` before dividing; also handle zeros and missing data.

### Exercise 18 — Both Sides Have Equal Element Counts

LHS has 20 series, RHS has 20 series. Does that guarantee 20 pairs?

**Answer:** no. Equal counts say nothing about **matching keys**. There could be 0 pairs if labels differ; duplicate key errors can also occur after using a modifier that makes keys non-unique.

### Exercise 19 — Alert Stops Firing When Metric Disappears

An alert `error_rate / request_rate > 0.05` was firing; after a deploy, `error_rate` was dropped from exposition while `request_rate` remained. Does the alert stopping mean the system no longer has errors?

**Answer:** no. The missing numerator leaves the division with no matching elements, so the comparison expression can return an empty vector. Monitor scrape health, metric presence, and data contracts independently from error ratio alerts.

### Exercise 20 — Cardinality and Added Labels

A team adds `revision="v2"` only to the numerator metric, causing the ratio result to become empty. Should you immediately apply `ignoring(revision)`?

**Answer:** first inspect label ownership, compare label sets on both sides, and check whether ignoring `revision` causes **multiple series to collide on the same key**. You may need to fix instrumentation, standardize schemas, or aggregate by service/cluster keys; `ignoring` is not a universal fix.

### Exercise 21 — Set Operators and Many-to-Many Matching

Can `A and on(service) B` use `group_left` at the same time?

**Answer:** no. Logical/set operators `and`/`or`/`unless` match by presence and **do not use group modifiers**. `on(service)` can restrict the matching key if used appropriately, though it can make selection very broad; verify the meaning of each series.

### Exercise 22 — Effect of Staleness

Two series A/B used to share the same labels. A stopped being emitted and became stale, while B remains. Does `A/B` at the current time compute old A with new B?

**Answer:** **no** under default instant matching, because A no longer has a current element. Range queries may still see A's history, but that is a different time-based analysis and does not restore A in an instant vector.

### Exercise 23 — Checking Output Metric Name

After `A/B`, does the output still carry the name `A` like the original Counter/Gauge?

**Answer:** no; vector/vector arithmetic **drops the metric name** from the result. If you want a clear name, use a recording rule with `record: ...` and define the proper unit/label set.

### Exercise 24 — “Fixing” Data with `fill`

Someone sees new Prometheus docs about `fill_left(0)` and wants to enable it in production to eliminate No data. Should they?

**Answer:** **not automatically**. `fill` is an experimental feature depending on version/flag and float data; replacing missing with 0 is a business decision that can mask broken metrics or DOWN targets. First verify the metric contract, scrape health, label completeness, and no-data evaluation rules.

## 28. Checklist and References

### Checklist for Validating a Match Between Two Instant Vectors

- [ ] Inspected **both instant vector inputs separately** at the same evaluation time.
- [ ] Know how many elements LHS/RHS have, and what their actual values and labels are.
- [ ] Recognize `__name__` as a special label; **two different metric names can still match**.
- [ ] For default matching, compared **all normal labels and values** on both sides.
- [ ] Did not rely on element order in a vector as a matching key.
- [ ] Verified each matching key has at most one element per side for one-to-one arithmetic/comparison.
- [ ] Understand **unmatched** elements are dropped from default arithmetic/comparison results.
- [ ] Distinguish **absent series**, **sample=0**, **NaN/Inf on division by 0**, and **execution errors from non-unique matching**.
- [ ] Know `bool` only returns 0/1 for **matched pairs**, not 0 for unmatched elements.
- [ ] Use comparison **without `bool`** in alert firing conditions when wanting to keep only threshold-breaching elements.
- [ ] Understand `and`/`or`/`unless` are presence-based set operators and do not perform arithmetic on sample values.
- [ ] Did not use `group_left/group_right` with logical/set operators.
- [ ] When labels diverge, explicitly chose between **fixing instrumentation**, **aggregating**, **`on/ignoring`**, or **many-to-one**.
- [ ] With `on(...)`, the chosen label set still sufficiently distinguishes required service/cluster/instance entities.
- [ ] With `ignoring(...)`, dropping labels does not accidentally create duplicate matching keys.
- [ ] If using `group_left`, the side treated as “one” genuinely has one element per key.
- [ ] Did not indiscriminately use `or vector(0)` to mask missing numerator data across multiple labels.
- [ ] For Counters, applied `rate` per series before aggregating and divided two rates with compatible units.
- [ ] When computing HTTP ratios, confirmed zero-error data availability or a sound missing-data policy.
- [ ] Know `up` is a target-level metric; application-only labels do not automatically appear in `up`.
- [ ] When data is missing, checked **target discovery, scrape, metric relabeling, staleness** before modifying matching.
- [ ] Cross-checked metric names/labels after upgrading exporters, Spring Boot/Micrometer, cAdvisor, kubelet, or Prometheus.
- [ ] Avoided double-counting metrics from two jobs/HA replicas and root/parent cgroups.
- [ ] Recording rules have stably defined names, units, and output labels.
- [ ] Alerting rules are tested for **match**, **no-match**, **duplicate match**, **zero value**, and **missing metric**.
- [ ] Did not enable experimental `fill` solely to suppress Grafana No data without a data contract.
- [ ] Checked series count/cardinality and query cost after adding aggregations or group modifiers.
- [ ] Maintain an operational runbook and verification tests after any change to scrape labels, relabeling, or instrumentation.

### Official Prometheus Documentation

- **Operators and vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL basics, instant/range vectors, and selectors:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Metric and label naming:** https://prometheus.io/docs/practices/naming/
- **Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Unit testing for rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Prometheus HTTP API:** https://prometheus.io/docs/prometheus/latest/querying/api/

Some capabilities such as native histogram binary operations, extended group modifiers, or experimental `fill` may vary across Prometheus versions. Outside the lab, **verify documentation against the running server version** and confirm results via the query API. Do not assume every syntax in `latest` docs is available on an older production cluster.

**Conclusion:** in operations between **two instant vectors**, Prometheus defaults to finding **a unique pair with matching label sets** and performs arithmetic/comparison only on those pairs. Metric names do not have to match; extra labels like `code`, `route`, `instance`, or `region` can prevent pairing if schemas differ. **No match differs from 0**, and **non-unique matching differs from No match**. When you inspect each vector separately, choose the right matching key, apply aggregation or modifiers deliberately, and verify staleness, scraping, and metric contracts, PromQL will produce explainable ratios, recording/alerting rules, and Grafana dashboards instead of puzzling “No data” panels or plausible numbers across the wrong resource boundaries.
