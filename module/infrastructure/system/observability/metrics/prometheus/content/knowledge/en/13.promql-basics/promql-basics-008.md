# Comparison Operators for Filtering Series and the `bool` Modifier

## 1. Objectives and Context

PromQL lets you compare metric sample values—for instance, checking if a target is down, CPU usage exceeds a threshold, or HTTP error ratio exceeds an SLO. However, comparisons in PromQL return results in two **fundamentally different** ways:

- **Standard comparison:** uses the condition to **filter series**; series failing the condition **disappear from the result**, while matching series retain their **original sample value**.
- **Comparison with the `bool` modifier:** turns comparison outcomes on valid samples into **1 (true)** or **0 (false)** instead of filtering out false samples. However, it **does not create missing series**.

Distinguishing these two modes is essential when writing Grafana dashboards, recording rules, and **alerting rules**. An expression like `up == bool 0` looks as if it checks for down machines, yet if placed directly into an alert rule, it can trigger alerts **even when `up=1`**, because a 0 result is still a present sample.

This lesson belongs to the **PromQL Basics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. This is a core skill across the Prometheus operational path: time series, scraping, service discovery/relabeling, label design, PromQL queries, recording/alerting rules, TSDB storage, Grafana integration, and performance/cardinality optimization.

### After This Lesson, You Will Be Able To

1. Recognize the comparison operators `==`, `!=`, `>`, `<`, `>=`, `<=`.
2. Predict **which samples remain** when comparing without `bool`.
3. Predict **0/1 values** when comparing with `bool` and understand missing samples.
4. Distinguish comparisons against a scalar, between two instant vectors, and between two scalars.
5. Understand label matching using `on(...)` and `ignoring(...)` when comparing two vectors.
6. Write queries that count failing targets, verify SLOs, and build alerts that do not misfire.
7. Explain differences among `bool`, set operators `and/or/unless`, and label matchers `=~`/`!~`.

## 2. A Sample Dataset Used Throughout This Lesson

Suppose Prometheus scrapes three instances of service `checkout`. At query evaluation time, we have:

~~~text
up{job="checkout",instance="checkout-a:9090"} 1
up{job="checkout",instance="checkout-b:9090"} 0
up{job="checkout",instance="checkout-c:9090"} 1
~~~

Meaning of metric `up`:

- Value **1**: the target's most recent scrape succeeded.
- Value **0**: the target is still known to Prometheus, yet the most recent scrape failed.
- **No `up` series**: the target was not discovered, was dropped from the target list, the query selector did not match, or data became stale. This state **differs from** `up=0`.

Quick-reference table:

| Instance | `up` Value | Scrape Status |
| --- | ---: | --- |
| `checkout-a:9090` | 1 | Succeeded |
| `checkout-b:9090` | 0 | Failed |
| `checkout-c:9090` | 1 | Succeeded |

This dataset separates two concerns: **whether the comparison condition is true or false** and **whether a sample still appears in the result**.

## 3. Comparison Operators in PromQL

Comparison operators for float samples:

| Operator | Meaning | Example |
| --- | --- | --- |
| `==` | Equal | `up == 0` |
| `!=` | Not equal | `up != 0` |
| `>` | Greater than | `process_resident_memory_bytes > 1e9` |
| `<` | Less than | `node_filesystem_avail_bytes < 1e10` |
| `>=` | Greater than or equal | `api_inflight_requests >= 100` |
| `<=` | Less than or equal | `queue_depth <= 5` |

Do not confuse:

- `job="checkout"` **inside a selector** is a **label matcher** selecting series whose `job` label equals string `checkout`.
- `up == 0` **outside a selector** compares **sample values**.
- `uri=~"/orders/.*"` and `status!~"2.."` are **regex label matchers**, not numeric series value comparisons.

Example query:

~~~promql
up{job="checkout"} == 0
~~~

Reading left to right: fetch `up` series with `job="checkout"`, then **filter to keep series** whose value equals 0.

In PromQL, comparisons normally operate on **instant vectors** (one sample per series at a timestamp) or scalars. To evaluate data over a span of time, convert the **range vector** into an instant vector via an appropriate function such as `rate()`, `max_over_time()`, or `min_over_time()`:

~~~promql
# Valid: compare an instant vector result.
rate(http_requests_total{job="checkout"}[5m]) > 10

# Valid: at least one up=0 sample in the 5-minute window.
min_over_time(up{job="checkout"}[5m]) == 0
~~~

Do not write `up[5m] == 0` expecting PromQL to compare every sample inside a range vector; comparison operators do not work directly on range vectors that way.

## 4. Standard Comparison: Filtering Out Series That Fail the Condition

### 4.1. `up == 0`

With the data from Section 2:

~~~promql
up{job="checkout"} == 0
~~~

Result:

~~~text
up{job="checkout",instance="checkout-b:9090"} 0
~~~

Only **instance b** remains because its value equals 0. The two instances with `up=1` **do not appear in the result**.

Common pitfall: series passing the condition **do not get rewritten to 1**. The retained value stays **0** — because `up` was 0.

### 4.2. `up == 1` and `up != 0`

~~~promql
up{job="checkout"} == 1
~~~

Result:

~~~text
up{job="checkout",instance="checkout-a:9090"} 1
up{job="checkout",instance="checkout-c:9090"} 1
~~~

Similarly, when values are strictly 0 and 1:

~~~promql
up{job="checkout"} != 0
~~~

also returns instances a and c. Yet these two expressions are not equivalent across **all metrics**: if a metric has value 2, `metric != 0` keeps 2, whereas `metric == 1` drops 2.

### 4.3. Comparing a Gauge Against a Threshold

Suppose a gauge reports:

~~~text
queue_depth{service="checkout",instance="a"} 12
queue_depth{service="checkout",instance="b"} 87
queue_depth{service="checkout",instance="c"} 30
~~~

Run:

~~~promql
queue_depth{service="checkout"} > 50
~~~

Result:

~~~text
queue_depth{service="checkout",instance="b"} 87
~~~

**Not** `... 1` or `... 50`. Standard comparison **filters**, preserving the original value of samples exceeding the threshold.

This is helpful when you want to:

- Know **which instance** crossed the threshold.
- Display the **actual magnitude above threshold** rather than only true/false.
- Use the expression directly as an alert condition and show the real value in the alert annotation.

## 5. Comparison with `bool`: Returning 0/1 Instead of Filtering

Place the `bool` keyword **immediately after the comparison operator**:

~~~promql
up{job="checkout"} == bool 0
~~~

Result on the same dataset:

~~~text
{job="checkout",instance="checkout-a:9090"} 0
{job="checkout",instance="checkout-b:9090"} 1
{job="checkout",instance="checkout-c:9090"} 0
~~~

This is an **instant vector** of three samples; value 1 on `b` means "`up` equals 0" is true; value 0 on `a` and `c` means the condition is false.

**Note on metric name:** a `bool` comparison strips the **metric name** from resulting series (because values are now true/false flags rather than raw `up` measurements). Ordinary labels such as `job` and `instance` are kept per vector-matching rules.

### 5.1. Side-by-Side Comparison of the Two Expressions

| Instance | Input `up` | `up == 0` (filter) | `up == bool 0` (true/false) |
| --- | ---: | ---: | ---: |
| checkout-a | 1 | No sample | 0 |
| checkout-b | 0 | 0 | 1 |
| checkout-c | 1 | No sample | 0 |

Because `bool` turns **outputs** into 0/1, it does **not** mean "every failure turns into 0". Under `up == bool 0`, **1 means the target failed**, and 0 means the target scraped cleanly.

For a "scrape succeeded" flag, flip the condition:

~~~promql
up{job="checkout"} == bool 1
~~~

Results are a=1, b=0, c=1 respectively.

### 5.2. Valid and Invalid Syntax

~~~promql
# Valid:
up == bool 0
queue_depth > bool 50
rate(http_requests_total[5m]) >= bool 100

# Syntax errors:
# up bool == 0
# bool (up == 0)
~~~

`bool` is a **comparison modifier**, not a PromQL function or standalone boolean data type. PromQL still outputs numeric **0/1** values.

### 5.3. `bool` Does Not Synthesize Data for Missing Series

Suppose after a service discovery update, instance b leaves the target pool. New data at the later timestamp has only:

~~~text
up{job="checkout",instance="checkout-a:9090"} 1
up{job="checkout",instance="checkout-c:9090"} 1
~~~

Query:

~~~promql
up{job="checkout"} == bool 0
~~~

Result:

~~~text
{job="checkout",instance="checkout-a:9090"} 0
{job="checkout",instance="checkout-c:9090"} 0
~~~

**There is no row for instance b**; Prometheus cannot infer that b ought to exist if the selector yields no data. Therefore always separate three states:

- Sample equal to 0.
- Sample equal to 1.
- No sample at all.

To detect an entire missing job or metric, use `absent()` or dedicated expected-target monitoring.

## 6. When to Filter vs. When to Use `bool`

| Goal | Recommended Expression | Why |
| --- | --- | --- |
| Find targets with failed scrapes | `up{job="checkout"} == 0` | Keeps only failing targets |
| Alert on scrape failure | `up{job="checkout"} == 0` | Healthy series are filtered out |
| Show 0/1 failure state for all present targets | `up{job="checkout"} == bool 0` | 1 = failing, 0 = healthy |
| Count targets with failed scrapes | `sum(up{job="checkout"} == bool 0)` | Sums 0/1 flags |
| Count failing targets per job | `sum by (job) (up == bool 0)` | Grouped by job |
| Show overloaded queues | `queue_depth > 50` | Retains actual queue depths |
| Count overloaded queues | `count(queue_depth > 50)` | Counts retained samples |
| Emit threshold-breach flag for dashboard | `queue_depth > bool 50` | 1 when over threshold |
| Detect job with zero targets left | `absent(up{job="checkout"})` | Detects missing data, not value 0 |
| Compute request rate | `rate(http_requests_total[5m])` | No need to convert counter to bool |

**Note:** `count(queue_depth > 50)` returns the count of samples matching the condition; whereas `sum(queue_depth > 50)` adds the **raw queue depths** of matching samples, **not the number of queues exceeding the threshold**.

## 7. Counting Failing Targets: Easy Confusions Between `count` and `sum`

This is a classic application of the difference between filtering and `bool`.

### 7.1. Counting Filtered Samples Directly

~~~promql
count(up{job="checkout"} == 0)
~~~

With the sample data, the result is `1` because only instance b has `up=0`.

Advantage: directly expresses "count failing targets".

Caveat: when zero targets fail, `up == 0` returns zero series; aggregating an empty set may return no sample rather than explicitly returning 0. For dashboards or alerts, decide how "no data" should be displayed.

### 7.2. Summing Boolean Flags

~~~promql
sum(up{job="checkout"} == bool 0)
~~~

The three post-comparison samples are 0, 1, 0; the sum is **1**. When all targets are healthy and present, the sum is **0**.

This is helpful for a table of "failing scrape targets per job":

~~~promql
sum by (job) (
  up == bool 0
)
~~~

For example, `job="checkout"` shows 1 failing target and `job="payment"` shows 0, assuming both jobs have present targets. **A job with zero targets** will not appear with value 0 automatically.

### 7.3. Two Uses of `count` Produce Different Results

~~~promql
# Count failing targets: only surviving failed samples.
count(up{job="checkout"} == 0)

# Count all present targets, both healthy and failing.
count(up{job="checkout"} == bool 0)
~~~

With a=1, b=0, c=1:

- The first expression returns **1**.
- The second expression returns **3**, because `bool` retains the 0-valued samples too.

**Rule to remember:** `count()` counts **how many samples are present**, regardless of whether their value is 0 or 1. `sum()` adds the **numeric values** of the 0/1 flags.

### 7.4. When Zero Targets Exist

If all `up{job="checkout"}` series vanish, then:

~~~promql
sum(up{job="checkout"} == bool 0)
~~~

also has no samples to sum. It **does not automatically return 0** for job `checkout`.

When an unlabeled aggregated metric needs a default numeric value, you can intentionally write:

~~~promql
sum(up{job="checkout"} == bool 0) or vector(0)
~~~

Yet `or vector(0)` is strictly an **arithmetic fallback**; it **does not prove targets are healthy**, nor does it restore a missing `job` label. Never use this fallback as evidence that a job with zero targets is safe.

To alert on losing the entire job:

~~~promql
absent(up{job="checkout"})
~~~

Or when the exact expected target count is known to be 3, check actual target count **even when the set is empty**:

~~~promql
(count(up{job="checkout"}) or vector(0)) < 3
~~~

This formula must be updated when expected scale/replicas change and may need static labels on the alert rule to identify the job name. In dynamic/HA environments, compare expected replica counts from the orchestrator or inventory instead of hardcoding a fixed constant everywhere.

## 8. Comparing Vector Against Scalar

In previous examples, `up{job="checkout"}` is an **instant vector**, while `0`, `1`, and `50` are **scalars**.

~~~promql
queue_depth > 50
~~~

Prometheus compares each sample of vector `queue_depth` against scalar 50. There is no **label-matching** step between a vector and a scalar because scalars carry no labels.

### 8.1. Scalar on the Left or Right?

Both forms are valid:

~~~promql
queue_depth > 50
50 < queue_depth
~~~

Both mean "`queue_depth` greater than 50", and when filtering succeeds, surviving samples keep the original values from `queue_depth`—never returning scalar 50.

However, **operand order matters relative to the comparison operator**:

~~~promql
50 > queue_depth
~~~

reads as "50 is greater than queue depth", equivalent to `queue_depth < 50`, not `queue_depth > 50`.

With `bool`:

~~~promql
queue_depth > bool 50
50 < bool queue_depth
~~~

each valid vector sample becomes 1 if true, 0 if false; the metric name is stripped.

### 8.2. Comparing Scalar Against Scalar

Comparing **two scalars** requires the `bool` keyword:

~~~promql
1 < bool 2
5 == bool 5
9 > bool 10
~~~

Returning **scalars** 1, 1, 0 respectively. No label set exists because both sides are scalars.

Do not write `1 < 2` expecting a filtered vector: with no vector to filter, scalar–scalar comparison without `bool` is invalid in PromQL.

## 9. Comparing Two Instant Vectors

PromQL also supports comparing two sets of time series—for instance, checking whether each instance's in-flight workers exceed its quota.

Suppose we have:

~~~text
api_inflight_requests{job="checkout",instance="a"} 38
api_inflight_requests{job="checkout",instance="b"} 10
api_inflight_requests{job="checkout",instance="c"} 65

api_inflight_limit{job="checkout",instance="a"} 30
api_inflight_limit{job="checkout",instance="b"} 30
api_inflight_limit{job="checkout",instance="c"} 60
~~~

Query:

~~~promql
api_inflight_requests > api_inflight_limit
~~~

Because labels match (excluding metric name), Prometheus pairs corresponding samples:

| Instance | Inflight | Limit | Filtered Result `inflight > limit` |
| --- | ---: | ---: | --- |
| a | 38 | 30 | Keep left sample, value 38 |
| b | 10 | 30 | Drop sample |
| c | 65 | 60 | Keep left sample, value 65 |

Key point: standard comparison **retains the left-hand sample's value** when a matched pair satisfies the condition, rather than returning the limit or the difference 8/5.

With `bool`:

~~~promql
api_inflight_requests > bool api_inflight_limit
~~~

Outputs flags a=1, b=0, c=1, with labels from the matched pairs. The metric name is dropped.

### 9.1. Default Label Matching

For **vector–vector**, PromQL must decide which left sample pairs with which right sample. The standard rule matches on the label set **excluding metric name**.

A single extra label can prevent two series from **matching**:

~~~text
api_inflight_requests{job="checkout",instance="a",zone="vn"} 38
api_inflight_limit{job="checkout",instance="a"} 30
~~~

Under default matching, the two label sets differ on `zone`. The result can be empty even though both samples exist.

**Adding `bool` will not rescue unmatched pairs:** PromQL does not emit 0 for unmatched samples. Unpaired elements are still omitted from the result.

### 9.2. `on(...)` and `ignoring(...)`

If the relationship is keyed on `job` and `instance`, state it explicitly:

~~~promql
api_inflight_requests
  > on(job, instance)
api_inflight_limit
~~~

The 0/1 version:

~~~promql
api_inflight_requests
  > bool on(job, instance)
api_inflight_limit
~~~

`on(job,instance)` matches **strictly on the listed labels**. Other labels such as `zone` are excluded from the matching key.

Alternatively, to ignore only `zone`:

~~~promql
api_inflight_requests
  > ignoring(zone)
api_inflight_limit
~~~

`ignoring(zone)` matches on all remaining labels except `zone` and the metric name. If one side still has another extra label like `route`, pairs will still fail to match.

**Selection guideline:** use `on(...)` when you know the exact join keys; use `ignoring(...)` when excluding a small, known set of extra labels.

### 9.3. Not All Relationships Are One-to-One

Suppose the left side has multiple series per `route` for the same `instance`, while the right side has one limit per instance:

~~~text
api_inflight_requests{job="checkout",instance="a",route="/pay"} 38
api_inflight_requests{job="checkout",instance="a",route="/orders"} 10

api_inflight_limit{job="checkout",instance="a"} 30
~~~

To compare **each route against the same instance limit**, express a **many-to-one** relationship:

~~~promql
api_inflight_requests
  > on(job, instance) group_left
api_inflight_limit
~~~

On the sample data above, only route `/pay` is kept. The 0/1 version:

~~~promql
api_inflight_requests
  > bool on(job, instance) group_left
api_inflight_limit
~~~

returns 1 for `/pay` and 0 for `/orders` among valid pairs. `group_left` lets multiple left-side series share one right-side limit series; the "one" side must still have unique matching keys.

If matching is ambiguously **many-to-many**, PromQL throws an error rather than guessing pairings. When encountering matching errors, inspect labels and cardinality on both sides; never blindly add `group_left`/`group_right` just to "make the query run".

### 9.4. Note on Metric Names After Vector Matching

In comparisons **without `bool`**, the left-hand metric name is typically preserved, though specific naming rules apply with modifiers like `on(...)` or `group_right`. In comparisons **with `bool`**, the metric name is dropped.

Therefore **never build business logic assuming the original metric name always survives** complex comparisons/vector matching. When durable stored series are needed, use a recording rule to give a **new metric name** with clear semantics.

## 10. Crucial Warning: `bool` in Alerting Rules

A Prometheus alerting rule treats **every returned vector element** as an active alert instance eligible to fire. It **does not interpret numeric 0 as "false"** in the expression output.

Thus, this example is **logically wrong** if the intent is alerting only on down targets:

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutTargetDownWrong
        expr: up{job="checkout"} == bool 0
        for: 3m
~~~

Even for healthy `up=1` targets, the expression returns samples **with value 0 that are still present**. Prometheus will move them to pending/firing after `for`, just like 1-valued samples.

**Correct approach:** use a filtering comparison:

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Failed to scrape {{ $labels.instance }}"
          description: "Target {{ $labels.instance }} in job {{ $labels.job }} has had up=0 for 3 minutes."
~~~

With the correct expression, only targets with `up=0` produce elements in the result; healthy targets generate no alert instances.

**If you do need a 0/1 flag inside an alert expression**, add a final filtering condition on the flag:

~~~promql
(up{job="checkout"} == bool 0) == 1
~~~

This filters down to samples with flag equal to 1, though it is longer and less direct than `up == 0`. Normally `bool` is unnecessary for simple alert conditions.

### 10.1. HTTP Error Alerts Should Also Filter

A 5xx error-ratio query:

~~~promql
sum(rate(http_requests_total{
  job="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  job="checkout"
}[5m]))
> 0.05
~~~

Returns a result **only when** the error ratio exceeds 5% with valid data. To avoid noisy ratios at low traffic, attach a traffic guard with a set operator:

~~~promql
(
  sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="checkout"}[5m]))
  > 0.05
)
and
(
  sum(rate(http_requests_total{job="checkout"}[5m])) > 1
)
~~~

This example requires average traffic above 1 request/s. Thresholds 5% and 1 request/s are illustrative and must be tuned to your SLI/SLO and statistical confidence. Both sides are unlabeled instant vectors after aggregating across the entire job.

**Never change the final condition to `> bool 0.05` directly inside an alert**, as it preserves below-threshold series with value 0.

## 11. Distinguishing Comparisons from Set Operators `and`, `or`, `unless`

For instant vectors, PromQL offers set operators:

| Operator | Semantics by Series Presence | Common Use |
| --- | --- | --- |
| `and` | Keeps left sample if a **matching** right sample exists | Intersection of two conditions |
| `or` | Takes left samples and adds unmatched right samples | Union of data or fallback |
| `unless` | Keeps left sample when **no** matching right sample exists | Exclusion against another list |

Crucial distinction: **`and` checks whether a right-hand sample exists, not whether its numeric value is 0 or 1**.

Example:

~~~promql
# Correct to keep large queues on instances whose scrape is failing:
(queue_depth > 50) and on(instance) (up == 0)
~~~

On the right side, `up == 0` **filtered out** healthy targets.

If replaced with:

~~~promql
# Error-prone:
(queue_depth > 50) and on(instance) (up == bool 0)
~~~

the right side still emits samples for healthy targets, merely with value 0. `and` sees them as **present** and keeps overloaded queues even when the target scrape did not fail.

To combine 0/1 flags by **value**, use arithmetic or another comparison step—only after confirming label matching and missing-sample behavior.

### 11.1. Limitations of `or vector(0)`

~~~promql
sum(up{job="checkout"} == bool 0) or vector(0)
~~~

This helps display 0 when a global aggregate is empty, yet cannot generate rows for **each expected instance**. It does not replace service discovery or inventory systems.

In multi-job monitoring, maintain a metric of **expected target counts** or check shortfalls per job/cluster using orchestrator data.

## 12. Comparing Native Histograms and Non-Float Sample Types

This lesson's examples primarily use **float samples** like `up`, `queue_depth`, or `rate()` float outputs. In modern Prometheus, an instant vector can also contain **native histogram samples**.

Not all comparison operators make sense on histograms:

- Between **two histogram samples**, only `==` and `!=` are supported histogram–histogram comparisons; ordering comparisons `>`, `<`, `>=`, `<=` are invalid.
- Between **a float and a histogram**, comparisons are invalid. The pair is dropped from the result and Prometheus may emit an info annotation.
- Between **a histogram sample and a scalar**, you cannot treat the histogram as a single float using `> 5` or `== 0`.

To compare measurements derived from histograms, extract meaningful scalar-like quantities first:

~~~promql
# Observations/second from a native histogram counter.
histogram_count(rate(http_request_duration_seconds[5m])) > 100

# Mean duration from a native histogram, in seconds.
histogram_avg(rate(http_request_duration_seconds[5m])) > 0.2

# P95 from a native histogram after aggregation.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
) > 0.5
~~~

These examples assume the metric genuinely contains **native histogram samples** and your Prometheus version supports those functions. With **classic histograms**, use `_bucket`, `_sum`, `_count` series and classic PromQL syntax.

**Takeaway:** if a comparison appears to drop certain series, do not immediately assume the condition was false. They might lack matching samples, fail label matching, or carry a **sample type unsupported by the operator**.

## 13. Inspecting Results in Prometheus UI and Grafana

### 13.1. Practicing in Prometheus Expression Browser

Open the query UI on a Prometheus scraping metrics. Run in sequence:

~~~promql
up{job="checkout"}
~~~

~~~promql
up{job="checkout"} == 0
~~~

~~~promql
up{job="checkout"} == bool 0
~~~

Inspect in **Table** view:

1. How many input samples exist?
2. Without `bool`, which samples were filtered out?
3. With `bool`, which samples stay and what do their values become?
4. If a target disappears, does it appear as 0 automatically?
5. Do the metric name and output labels change?

In **Graph** view, each range-query evaluation step can show 0/1 flags for targets present at that timestamp. Intervals **without samples** appear as gaps or breaks, not 0.

### 13.2. Grafana: Failing-Target Tables and 0/1 Status

- **Current failures table:** use `up{job="checkout"} == 0` to list only targets failing scrapes.
- **0/1 status table for all present targets:** use `up{job="checkout"} == bool 0` to emit 0/1 failure flags; format legend by `instance`.
- **Failing target count:** use `sum(up{job="checkout"} == bool 0)`; check missing-data state separately when no targets remain.
- **Monitored target count:** use `count(up{job="checkout"})`; not synonymous with required deployment replicas.

If a dashboard maps **No data** to 0 via display options, explicitly note that as a **UI display policy**, not Prometheus observing a 0 sample. In critical monitoring, lost telemetry must be surfaced or alerted separately.

### 13.3. Separating Three Observability Layers

An issue may lie in:

1. **Source data:** targets/metrics vanished due to service discovery, relabeling, or scrape issues.
2. **Comparison semantics:** whether the query filters series or returns 0/1 flags.
3. **Presentation:** Grafana displaying 0, empty series, broken lines, or "No data".

Diagnosis should begin with source data and PromQL results in Table view before tweaking panel settings.

## 14. Common Mistakes and Fixes

| Scenario | Why It Goes Wrong | How to Fix |
| --- | --- | --- |
| Using `up == bool 0` directly as alert | `0` samples on healthy targets still exist | Use `up == 0` or filter `(up == bool 0) == 1` |
| Using `count(up == bool 0)` to count errors | `count()` counts both 0 and 1 samples | Use `sum(up == bool 0)` or `count(up == 0)` |
| Using `sum(up == 0)` to count errors | `up=0` samples stay with value 0 | Use `count(up == 0)` or `sum(up == bool 0)` |
| Assuming `bool` creates 0 for absent targets | No sample exists to compare | Check `absent()` or expected target count |
| Assuming `queue_depth > 50` returns 1 | Standard comparison keeps **original values** | Use `queue_depth > bool 50` for flags |
| Using `and` with `> bool 0` on RHS | `and` checks RHS presence, ignoring value 0 | Use a filtering RHS like `> 0` |
| Vector–vector comparison returns empty | Labels differ or fail matching | Check label sets, apply `on()`/`ignoring()` intentionally |
| Adding `group_left` indiscriminately | Many-to-many or non-unique keys cause errors/misleading matches | Verify matching cardinality first; use only for one-to-many |
| Comparing `up[5m] > 0` directly | Range vectors cannot be compared directly | Use `min_over_time`, `max_over_time`, `rate`, etc. |
| Comparing native histogram with scalar | Histograms are not single floats | Compute `histogram_count`/`histogram_avg`/`histogram_quantile` first |
| Treating No data like 0 | Samples may have vanished | Check scraping, service discovery, and timestamps |
| Writing `1 < 2` without `bool` | Scalar–scalar comparisons require `bool` | Write `1 < bool 2` |
| Reading `==` as a selector label matcher | `=` and `=~` match labels; `==` compares values | Distinguish syntax inside vs. outside `{...}` |
| Enabling `bool` to "reduce cardinality" | `bool` changes output values, not input/TSDB labels | Reduce dynamic labels at source or pre-ingest |

## 15. Applied Exercises with Solutions

### Exercise 1 — Predicting Values After Filtering

Given:

~~~text
queue_depth{instance="a"} 5
queue_depth{instance="b"} 80
queue_depth{instance="c"} 51
~~~

Expression:

~~~promql
queue_depth > 50
~~~

**Answer:** only instance b with value **80** and c with value **51** remain. No sample equals 1 because this is a filtering comparison without `bool`.

### Exercise 2 — Predicting 0/1 Values

With the same data:

~~~promql
queue_depth > bool 50
~~~

**Answer:** a=0, b=1, c=1. Metric name is dropped from the result. Ordinary labels such as `instance` remain present.

### Exercise 3 — Counting Overloaded Queues

Write two ways to count queues with depth over 50.

**Answer:**

~~~promql
count(queue_depth > 50)
~~~

~~~promql
sum(queue_depth > bool 50)
~~~

Both yield 2 when all three sample queues exist. When no samples exist, handle empty vs. zero differently according to dashboard/alert requirements.

### Exercise 4 — Accurate Alerting Without Alerting on Healthy Targets

An ops team writes:

~~~yaml
- alert: ScrapeFailed
  expr: up{job="checkout"} == bool 0
  for: 5m
~~~

Why is this wrong? Fix it.

**Answer:** `bool` comparison emits 0-valued samples **even for healthy targets**, yet alerting rules trigger on the **presence** of result elements. Fix to:

~~~yaml
- alert: ScrapeFailed
  expr: up{job="checkout"} == 0
  for: 5m
~~~

### Exercise 5 — Detecting a Completely Missing Target

You expect 3 `checkout` targets, yet `up{job="checkout"} == bool 0` returns only 2 rows, both equal to 0. Can you claim all three targets are healthy?

**Answer:** No. Two targets are present and scraping cleanly; the third target **is absent** from the selector. Inspect Targets/Service Discovery, labels, relabeling rules, and expected replica metrics.

### Exercise 6 — Label-Matching Error

Given:

~~~text
api_inflight_requests{job="checkout",instance="a",zone="vn"} 38
api_inflight_limit{job="checkout",instance="a"} 30
~~~

Why can `api_inflight_requests > api_inflight_limit` return empty? Rewrite it to match on `job` and `instance`.

**Answer:** labels differ because the left side carries `zone`. Fix:

~~~promql
api_inflight_requests > on(job, instance) api_inflight_limit
~~~

Since each side has one sample per `job,instance` key, the result keeps the left sample with value 38.

### Exercise 7 — Limitation of `and`

Given two label-matched vectors:

~~~text
queue_depth{instance="a"} 80
up{instance="a"} 1
~~~

Which expression keeps the queue only when the scrape fails?

A. `(queue_depth > 50) and on(instance) (up == bool 0)`

B. `(queue_depth > 50) and on(instance) (up == 0)`

**Answer:** B. Option A's RHS still emits a `up == bool 0` sample with value 0; `and` does not treat 0 as false. Option B's RHS is empty when `up=1`, so the queue is not kept.

### Exercise 8 — Comparing Two Scalars

Write an expression checking whether 2 is greater than 3 and returning 0 or 1.

**Answer:**

~~~promql
2 > bool 3
~~~

Result is **scalar 0**.

## 16. Practice Checklist

- [ ] Distinguished standard comparisons (**filtering series**) from `bool` comparisons (**returning 0/1**).
- [ ] Remembered samples passing a filtering comparison retain their **original value**, not 1.
- [ ] Aware that `bool` never synthesizes series from absent data, and normally strips metric names.
- [ ] Used `sum(up == bool 0)` or `count(up == 0)` to count failing targets.
- [ ] Avoided using `count(up == bool 0)` to count failures.
- [ ] Never used `up == bool 0` directly as an alerting expression.
- [ ] Distinguished `up=0` from missing `up`; used `absent()`/expected target counts where needed.
- [ ] Understood `and`, `or`, and `unless` test series presence, not numeric 0 as false.
- [ ] When comparing two vectors, identified join keys and applied `on()`/`ignoring()` if needed.
- [ ] Used `group_left`/`group_right` only when understanding many-to-one/one-to-many cardinality.
- [ ] Remembered scalar–scalar comparisons require `bool`.
- [ ] Avoided comparing range vectors directly; used window functions returning instant vectors first.
- [ ] Verified sample types when working with native histograms.
- [ ] Inspected queries in Table view to separate value 0 from filtered-out series.
- [ ] In Grafana dashboards, defined "No data" presentation separately from 0.
- [ ] Re-tested alert/recording rules after switching between standard and `bool` comparisons.

**Key takeaway:** In PromQL, comparisons **without `bool`** **filter series**, so failing samples vanish while passing samples keep their original values. With `bool`, Prometheus returns **1/0 numeric flags for comparable samples**, yet still **does not generate missing data**. Because alerting rules fire based on sample presence, use filtering comparisons for alerts and `bool` only when binary flags are genuinely needed for aggregation or display.

## References

- [Prometheus — PromQL operators: comparison, bool and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL basics: instant vector, range vector and scalar](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: absent, rate, histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Data model and time series labels](https://prometheus.io/docs/concepts/data_model/)
