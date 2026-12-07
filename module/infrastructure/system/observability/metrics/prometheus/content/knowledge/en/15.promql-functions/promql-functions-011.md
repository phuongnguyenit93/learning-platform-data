# Checking input types, outputs, and warnings when mixing float samples with histograms

## 1. Why can syntactically valid PromQL return incomplete or wrong data?

An operations team upgrades instrumentation from float measurements to **native histograms** to track HTTP latency. After the rollout, an existing `rate(...)` query suddenly loses several series, and `sum(...)` stops showing some services. Prometheus accepts the expression without syntax errors; the HTTP API even returns `status="success"`. Meanwhile, dropped data is accompanied by **warnings** that dashboards rarely surface prominently.

This is why you must separate two validation layers:

1. **PromQL expression type:** does a function expect an `instant vector` or `range vector`, and return a `scalar` or `instant vector`? Failures here are **parse/type errors at query evaluation**.
2. **Sample type inside the vector:** does an element carry a **float sample** or a **native histogram sample**? An operation can be completely valid at the expression-type layer yet reject a sample type, **dropping the element from results**, often alongside an **info/warn annotation**.

In Vietnamese documentation, "mẫu số" can refer to two easily confused ideas: **numeric float samples** when contrasted with native histogram samples, and the **denominator of a division** when computing averages or ratios. Both matter, yet they are **two distinct issues**. You cannot fix mixed float/histogram issues merely by tweaking a ratio's denominator.

This lesson belongs to the **PromQL Functions** chapter in `OBSERVABILITY_METRICS_PROMETHEUS`. These concepts span scraping/discovery/relabeling, metric and label design, TSDB queries, recording/alerting rules, Grafana, and cardinality/performance troubleshooting.

After this lesson, learners will be able to:

- Read input/output signatures of common PromQL functions.
- Distinguish `instant vector`/`range vector` expression types from float/native-histogram sample types.
- Explain why `rate()` over a range mixing float and histogram samples can **drop series with a warning**.
- Know which `_over_time`, aggregation, and binary operations keep or drop different sample types.
- Compute rate, mean, and quantiles accurately from classic or native histograms.
- Spot zero denominators, absent denominator series, and histograms that cannot be divided directly as scalars.
- Inspect `warnings`/`infos` in HTTP API responses instead of watching graph lines alone.
- Write safe recording/alerting rules across instrumentation version transitions.

## 2. Expression data types differ from stored sample types

PromQL defines four core expression value types:

| Expression type | Example | Meaning |
| --- | --- | --- |
| `scalar` | `5`, `0.95` | Single numeric value at evaluation time |
| `string` | String literal | Expression type rarely used directly in metric functions |
| `instant vector` | `up`, `rate(http_requests_total[5m])` | Set of time-series elements at one evaluation timestamp |
| `range vector` | `http_requests_total[5m]` | Set of sample sequences over a time window |

**Native histograms do not introduce a fifth expression type alongside instant/range vectors.** An instant vector can hold elements carrying **float samples** or **histogram samples**. A series' range vector can likewise contain mixed sample types over time, such as during an instrumentation format transition.

### 2.1. Data model to keep in mind

~~~mermaid
flowchart TD
    EX["PromQL expression"] --> ET{"Expression type"}
    ET --> SC["scalar: number"]
    ET --> IV["instant vector"]
    ET --> RV["range vector"]
    IV --> FS["Float sample"]
    IV --> HS["Native histogram sample"]
    RV --> FR["Sequence of float samples"]
    RV --> HR["Sequence of native histogram samples"]
    RV --> MX["Sequence with both float + histogram"]
    MX --> W["Some functions drop series and emit warning"]
~~~

When inspecting the Prometheus API:

- Instant vector results with **float** elements typically use the `value` field.
- **Native histogram** elements use the corresponding histogram representation in JSON (such as the `histogram` field in native-histogram-enabled formats).
- Range queries contain multiple samples; the API can distinguish float and histogram samples depending on result type and version.
- Response-level `warnings` or `infos` explain why elements were skipped or dropped.

An element dropped due to unsupported sample type **does not mean the source metric equals 0**. Data still lives in TSDB, yet is incompatible with the requested operation.

### 2.2. Same vector type, different sample types

Suppose at a timestamp:

~~~text
app_temperature_celsius{instance="app-a"} 28.5
http_request_duration_seconds{instance="app-b"} <native histogram sample>
~~~

At the expression-type level, both selectors evaluate to **instant vectors**. Yet operations valid for a float do not apply identically to a histogram. A histogram carries **count, sum, and bucket distribution**, not one scalar number.

**Do not treat `<native histogram sample>` above as real exposition text syntax**; it is merely a semantic placeholder. Native histograms have dedicated binary/protobuf storage and ingestion formats, not a float packed under an `le` label.

## 3. Check function signatures before checking sample data

### 3.1. Which functions expect range vectors?

~~~promql
# Valid: rate accepts a range vector.
rate(http_requests_total[5m])

# Valid: max_over_time accepts a range vector.
max_over_time(queue_depth[10m])

# Invalid: rate does not accept an instant vector directly.
rate(http_requests_total)

# Invalid: max_over_time does not accept an instant vector directly.
max_over_time(queue_depth)
~~~

The bottom two expressions throw **type errors** due to missing range selectors; those are not missing-sample cases or mixed-histogram warnings.

### 3.2. Which functions expect instant vectors?

~~~promql
# Valid: sum aggregation accepts an instant vector.
sum by (service) (up)

# Valid: histogram_quantile accepts an instant vector containing
# classic _bucket series or native histogram samples.
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Invalid: sum does not directly accept a range vector.
sum(up[5m])

# Invalid: histogram_quantile does not accept a range vector.
histogram_quantile(0.95, http_request_duration_seconds_bucket[5m])
~~~

To aggregate samples over time first, apply an appropriate range function before aggregating the resulting instant vector:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

To compute "average of an expression's output over time", use a **subquery**:

~~~promql
avg_over_time(
  (
    sum by (service) (
      rate(http_requests_total[5m])
    )
  )[1h:1m]
)
~~~

Subquery `[1h:1m]` evaluates the inner expression every minute across one hour, creating a range vector for `avg_over_time()`. Never substitute `sum(up[1h])`.

### 3.3. Quick-reference function signature table

| Function / operation | PromQL input | PromQL output | Primary meaning |
| --- | --- | --- | --- |
| `rate(v[W])` | Range vector | Instant vector | Counter per-second rate, supports matching histograms |
| `increase(v[W])` | Range vector | Instant vector | Estimated increase over window |
| `irate(v[W])` | Range vector | Instant vector | Rate from last two samples |
| `delta(v[W])` | Range vector | Instant vector | Gauge difference |
| `avg_over_time(v[W])` | Range vector | Instant vector | Average of samples in window |
| `sum_over_time(v[W])` | Range vector | Instant vector | Sum of samples in window |
| `count_over_time(v[W])` | Range vector | Instant vector | Sample count, not sum of values |
| `histogram_avg(v)` | Instant vector | Instant vector of float samples | Observation mean from native histogram |
| `histogram_count(v)` | Instant vector | Instant vector of float samples | Observation count of native histogram |
| `histogram_sum(v)` | Instant vector | Instant vector of float samples | Sum of observed values in native histogram |
| `histogram_quantile(q, v)` | Scalar `q` + instant vector | Instant vector of float samples | Quantile estimate from classic/native histograms |
| `sum by (...) (v)` | Instant vector | Instant vector | Sum per label group; requires compatible sample types |
| `absent(v)` | Instant vector | Instant vector | Detect empty vector |
| `vector(s)` | Scalar | Instant vector | Unlabeled single float sample |
| `scalar(v)` | Instant vector | Scalar | Convert to number if exactly one valid float sample |

**Separate PromQL signature rules from per-sample-type support.** For example, `avg_over_time(v[5m])` matches the range-vector signature, yet if a series' range mixes float and histogram samples, the function may drop that series with a **warn-level annotation**.

### 3.4. Three distinct "no numeric result" outcomes

| Outcome | Characteristics | How to check |
| --- | --- | --- |
| **Query type error** | API returns error, no valid vector | Read `errorType`/`error`; inspect function signatures |
| **Empty vector** | Valid query, `result=[]` | Check raw series, labels, range window, warnings |
| **`NaN` sample** | Element present, float value is `NaN` | Check 0/0 division, empty quantile observations, conversion functions |

Never treat "no result" as 0, and never assume every empty result means Prometheus failed to scrape.

## 4. Classic histograms and native histograms use two different storage models

### 4.1. Classic histogram: each bucket is a float Counter series

A classic latency histogram exposes text like:

~~~text
# HELP http_request_duration_seconds Duration of HTTP requests.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 30
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 90
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 100
http_request_duration_seconds_sum{service="checkout"} 21.5
http_request_duration_seconds_count{service="checkout"} 100
~~~

In Prometheus TSDB, `_bucket`, `_sum`, and `_count` series are stored as **float samples**. `le` labels each bucket's upper bound; classic bucket counts are **cumulative**.

Queries:

~~~promql
# Request observations/second by service.
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

# Mean latency (seconds/request).
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

# P95 from classic buckets. Must keep le when summing bucket rates.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Never compute p95 from `_sum / _count`**: that gives the mean, not a quantile. And never drop `le` before calling `histogram_quantile()` on classic buckets.

### 4.2. Native histogram: one sample stores the distribution

A native histogram can be stored and queried under the **single base metric name**, such as `http_request_duration_seconds`, with each sample holding count, sum, and bucket distribution internally. It does not require emitting separate float series labeled with `le`.

~~~text
Series name: http_request_duration_seconds{service="checkout",instance="api-01"}
Sample type: native histogram
Components:  count, sum, bucket distribution, schema/flavor, and related metadata
~~~

The output of:

~~~promql
rate(http_request_duration_seconds[5m])
~~~

can remain an **instant vector of histogram samples**, representing per-second count/sum/bucket rates—**not a single float requests/second value**.

**Counter histograms vs gauge histograms:** Native histograms can represent cumulative counters (counter histograms) or current-state distributions (gauge histograms). For counter histograms, use `rate()` or `increase()`; for gauge histograms, use `delta()` to take differences between suitable samples. Using mismatched functions emits annotations. Check the metric's flavor, not just whether it has buckets.

To extract observations/second from the histogram:

~~~promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
~~~

To extract total duration/second:

~~~promql
histogram_sum(
  rate(http_request_duration_seconds[5m])
)
~~~

To extract mean latency:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

To extract p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

**Do not include `by (le)` in native histogram aggregations** when the metric contains only native histogram samples: bucket layout lives inside the histogram sample, not on an `le` label.

### 4.3. Classic → native query translation table

| Goal | Classic histogram float series | Native histogram samples |
| --- | --- | --- |
| Total observations/s | `sum by(service)(rate(metric_count[5m]))` | `histogram_count(sum by(service)(rate(metric[5m])))` |
| Total value/s | `sum by(service)(rate(metric_sum[5m]))` | `histogram_sum(sum by(service)(rate(metric[5m])))` |
| Mean | `sum(rate(metric_sum[5m])) / sum(rate(metric_count[5m]))` | `histogram_avg(sum(rate(metric[5m])))` |
| P95 | `histogram_quantile(0.95,sum by(le,service)(rate(metric_bucket[5m])))` | `histogram_quantile(0.95,sum by(service)(rate(metric[5m])))` |
| Output type of `rate()` | Float on each `_bucket/_sum/_count` | Histogram when input series is purely native histograms |

In this table, `metric` stands for the base metric name. Never copy `metric` literally into production; use the exact name seen in `/metrics` or API and verify which histogram mode is active.

### 4.4. Both representations can coexist

An application or migration rollout can expose **classic buckets and native histograms simultaneously**, depending on client/registry and scrape config. That does not automatically create mixed float/histogram samples inside one series. Typically classic `_bucket`, `_sum`, and `_count` remain separate series while the native histogram uses the base metric name.

**Mixed samples in a range** occur when **the same time series** switches between float and histogram samples over time. **Mixed sample types in an aggregation** occur when **different series** inside the same aggregation group hold float vs histogram samples at the same timestamp. These are two distinct mechanisms with different warnings.

## 5. What happens when float and native histogram samples mix in one range?

### 5.1. Common rollout scenario

Consider a single series:

~~~text
metric name: request_duration_seconds
labels: {job="api",instance="api-01"}

12:00:00   float sample
12:00:15   float sample
12:00:30   native histogram sample
12:00:45   native histogram sample
~~~

At `12:00:45`, the `[1m]` range holds both float and histogram samples. The query:

~~~promql
rate(request_duration_seconds{instance="api-01"}[1m])
~~~

is syntactically valid: `rate()` takes a range vector. Yet **you cannot treat an earlier float as histogram count/sum/buckets to continue computing**. Under Prometheus semantics for native-histogram-aware Counter functions, encountering both float and histogram samples in **the same range element** causes `rate()` to **drop that element from results**, emitting a **warn-level annotation**.

The response looks like:

~~~text
HTTP API status: success
PromQL result: empty vector for instance api-01
Warnings: notice that an element was dropped due to mixing float and histogram samples
~~~

Do not assume `rate=0` or `up=0`. Raw scrapes may still succeed cleanly; the failure is **inability to combine incompatible sample types within one function**.

### 5.2. Why can the error seem to vanish on its own later?

Once the exporter emits solely native histogram samples after rollout, as older float samples **age out of the `[W]` window**, the range stops being mixed and `rate()` begins returning valid histogram samples again.

For example, with 15-second scrapes and `rate(...[5m])`, warnings persist across evaluations whose windows contain **both** sample types—not necessarily an exact 5 minutes due to scrape gaps, staleness, timestamps, and window edges. **Do not treat self-clearing warnings as proof of a safe rollout**; audit downstream queries, recording rules, and transition windows.

### 5.3. How do other functions behave here?

| Range-vector function | When a series mixes float + native histogram in range | Notes |
| --- | --- | --- |
| `rate()` | **Drops series**, warn-level annotation | Counter rate; outputs native histogram if histogram-only |
| `increase()` | **Drops series**, warn-level annotation | Counter increase; do not interpret missing series as 0 |
| `delta()` | **Drops series**, warn-level annotation | Gauge function; still requires compatible samples |
| `avg_over_time()` | **Drops series**, warn-level annotation | Mean cannot combine floats and histograms directly |
| `sum_over_time()` | **Drops series**, warn-level annotation | Sum cannot combine both sample types directly |
| `min_over_time()` / `max_over_time()` | Evaluates **float samples only**, ignores histograms; may emit info annotation | Unsuitable for native histogram bucket peaks |
| `quantile_over_time()` | Evaluates float samples only, ignores histograms; may emit info annotation | Not how quantiles are computed from native histograms |
| `count_over_time()` | Counts **both** sample types | Sample count, not histogram observation count |
| `present_over_time()` | Indicates any sample exists in range | Does not indicate float vs histogram |
| `last_over_time()` | Returns newest sample in range | Output sample type matches last sample |

**Do not lump every function under one rule.** For instance, `irate()` checks only the **last two samples** in range: if the last two differ in type it drops the series with a warning, whereas older samples in the window do not affect it the way they affect `rate()`.

### 5.4. Diagnosing with layered queries

Suppose a final query loses an instance:

~~~promql
sum by (service) (
  rate(request_duration_seconds[5m])
)
~~~

Check layer by layer:

~~~promql
# Is it discovered and scraped successfully?
up{job="api"}

# Raw selector: does current data exist?
request_duration_seconds{job="api"}

# Per-instance rate, before aggregating.
rate(request_duration_seconds{job="api"}[5m])

# Total sample count in range (both float and histogram).
count_over_time(request_duration_seconds{job="api"}[5m])

# Finally aggregate.
sum by (service) (rate(request_duration_seconds{job="api"}[5m]))
~~~

If `count_over_time()` has data while `rate()` drops an instance, inspect **API warnings**, sample types (float vs histogram), and potential resets/layout shifts rather than forcing a 0.

## 6. Aggregation: same group, mismatched sample types

### 6.1. sum and avg require compatible sample types

Suppose an instant vector contains:

~~~text
series A: {service="checkout",instance="a"} float 12.0
series B: {service="checkout",instance="b"} native histogram
~~~

Calling:

~~~promql
sum by (service) (
  some_metric{service="checkout"}
)
~~~

places both series into group `service="checkout"` with **incompatible sample types**. Prometheus cannot add a float scalar to a histogram distribution in a group `sum`. That mixed group may be **omitted from output** accompanied by a **warn-level annotation**.

Likewise for `avg by(service)(...)`: averaging a scalar number and a histogram is undefined as a scalar average.

### 6.2. What happens to non-mixed sibling groups?

If:

~~~text
service="checkout": one float + one histogram → invalid group
service="inventory": two floats             → valid group
service="billing":  two native histograms   → valid group if schemas compatible
~~~

the query may **drop only the checkout group**, returning inventory and billing cleanly. This is dangerous: dashboards look populated while **specific services silently vanish** from aggregated views.

Even when all elements in a group are native histograms, summing/averaging requires **compatible/convertible bucket layouts**; incompatible layouts can drop the group with a warning. Never assume native histograms from different SDKs or versions always sum unconditionally.

### 6.3. How different aggregation operators handle histograms

| Aggregation / operator | Float + histogram in group | How to read |
| --- | --- | --- |
| `sum` | Mixed group invalid, warn-level annotation | Sums compatible types only |
| `avg` | Mixed group invalid, warn-level annotation | Does not coerce histograms to floats |
| `min` / `max` | Ignores histogram samples, info-level annotation where applicable | Compares floats only |
| `topk` / `bottomk` | Ranks floats only; drops histogram samples | Cannot rank histograms directly |
| `count` | Counts both float and histogram elements | Ignores values |
| `group` | Emits one sample equal to 1 per non-empty group | Presence check |

**Do not confuse `count(metric)` with `histogram_count(metric)`**:

- `count(metric)` counts **series/instant-vector elements** in the group.
- `histogram_count(metric)` extracts the **number of observations stored inside each native histogram sample** (usually orders of magnitude larger than series count).
- `count_over_time(metric[5m])` counts **samples over time** per series, not histogram observations.

For example, if one histogram sample represents **30,000 requests**, `histogram_count(...)` returns 30,000, while `count(...)` on that single series returns **1**.

### 6.4. Avoid merging different metric names into one sum

Hazardous example:

~~~promql
# Avoid mixing classic _count and native histogram base metric.
sum by (service) (
  {__name__=~"http_request_duration_seconds|http_request_duration_seconds_count"}
)
~~~

If part of the input is native histogram and part is float, stripping `__name__` via `sum by(service)` puts both types into one group and triggers warnings. Even if all were floats, summing metrics with **different units/meanings** is nonsensical.

Always **extract float quantities in matching units before aggregating**:

~~~promql
# Observations/second from native histogram.
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
~~~

Or run classic `_count` in a **separate** migration query. Never blindly add classic count and native histogram count when both instrument the same requests—that **double-counts**.

## 7. Binary operators: floats do not arbitrarily combine with histograms

### 7.1. Adding/subtracting two native histograms

Adding two compatible histogram samples can succeed:

~~~promql
histogram_metric_a + histogram_metric_b
~~~

It sums counts, sums, and matching bucket populations. Subtraction follows corresponding histogram semantics, though do not assume every result stays a monotonic **counter histogram**: subtracting histograms can produce a gauge histogram. This is a specialized operation, not the normal way to compute mean latency.

### 7.2. Floats and histograms in arithmetic

PromQL supports **certain** operations between histograms and scalars/floats. Examples:

~~~promql
# Histogram / scalar: divides count, sum, and bucket populations by 2.
histogram_metric / 2

# Histogram * scalar: scales components by 2.
histogram_metric * 2
~~~

The output **remains a histogram**, never turning into a float automatically. Undefined cross-type operations (like adding a float sample to a histogram sample) drop the invalid element/pair, typically emitting an **info-level annotation**.

Histogram arithmetic is **operand-order sensitive**. For example, `histogram / scalar` can work, whereas `scalar / histogram` is not a meaningful distribution division. Consult the operator compatibility table for your Prometheus version before writing advanced arithmetic.

### 7.3. Filtering with comparisons

For float samples:

~~~promql
up{job="api"} == 0
~~~

filters to targets valued at 0. For histogram samples, `<` and `>` cannot treat a histogram like a single scalar latency.

Instead of:

~~~promql
# Do not treat a histogram sample directly as a scalar latency.
http_request_duration_seconds > 0.5
~~~

convert the histogram into a meaningful float first:

~~~promql
# Example: p95 latency > 0.5 seconds when input is a native histogram.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
) > 0.5
~~~

**A direct comparison against a native histogram may simply drop the element**, rather than returning "false" or 0 as expected.

### 7.4. Set operators are not arithmetic

~~~promql
metric_a or metric_b

metric_a and metric_b

metric_a unless metric_b
~~~

Set operators `or`, `and`, and `unless` operate on **element presence and label matching**, without performing math on histogram counts/sums. They work across instant vectors containing float or histogram samples.

However, appending `or vector(0)` to native histograms injects an **unlabeled float sample**. If subsequent `sum()` or arithmetic encounters that mismatch, warnings or dropped elements follow. **Never patch missing histograms with arbitrary 0 fallbacks.**

## 8. Histogram functions: exact inputs and outputs

### 8.1. histogram_count, histogram_sum, histogram_avg

These read **native histogram samples** and emit float samples:

~~~promql
# Requests/second represented in the histogram rate.
histogram_count(
  rate(http_request_duration_seconds[5m])
)

# Total request duration (seconds)/second.
histogram_sum(
  rate(http_request_duration_seconds[5m])
)

# Mean latency (seconds/request).
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

Mathematically, when count is non-zero:

\[
\operatorname{histogram\_avg}(h)
\approx
\frac{\operatorname{histogram\_sum}(h)}
     {\operatorname{histogram\_count}(h)}
\]

Using `histogram_avg(h)` states intent directly. If inputs are **float samples**, histogram-specific functions normally **ignore float elements** rather than treating them as single-observation histograms. That does not mean the source series vanished.

### 8.2. histogram_quantile with classic and native histograms

Classic:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Native:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Both return **float samples representing estimated p95 latency**, yet **`histogram_quantile()`'s input data inside the instant vector differs**:

- Classic is a group of multiple float `_bucket` series carrying `le`.
- Native is a single histogram sample holding the distribution.

Classic histograms require `+Inf` and valid bucket structure; non-monotonic bucket anomalies may be adjusted with annotations. For native histograms, bucket layout/resolution and aggregation compatibility affect output.

When **zero observations** exist in qualifying buckets, `histogram_quantile` can return `NaN`; when input is empty, it returns an **empty vector**. Both differ from a sample equal to 0.

### 8.3. histogram_fraction and bucket semantics

One way to answer "what fraction of requests completed under 0.3 seconds?" on a native histogram is:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

This estimates the **fraction of observations inside [0, 0.3]** from the native histogram layout, returning a float when valid. The result is an **estimate** bounded by bucket resolution. With classic histograms, you typically divide the appropriate cumulative `le` bucket by `+Inf`; do not assume both bucket schemes match identically.

Never run `histogram_fraction` on a plain float Counter and read an empty vector as 0% meeting the SLO.

### 8.4. Not every function named "histogram" returns a histogram

| Function | Vector input | Sample output | Common mistake |
| --- | --- | --- | --- |
| `rate(native_hist[5m])` | Range histogram samples | Histogram sample | Treating output as a float request rate |
| `histogram_count(rate(...))` | Instant histogram | Float | Confusing observation count with series count |
| `histogram_sum(rate(...))` | Instant histogram | Float | Confusing total duration with mean |
| `histogram_avg(rate(...))` | Instant histogram | Float | Confusing mean with p95 quantile |
| `histogram_quantile(0.95, ...)` | Classic bucket floats or native histogram | Float | Dropping `le` on classic or adding `le` on native |
| `histogram_fraction(a,b,...)` | Suitable histogram | Float | Treating estimated fraction as exact per-request measurement |

## 9. "Denominators" in division: dividing by 0, missing data, and label bugs

### 9.1. Computing means with valid float numerators/denominators

Classic histogram:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Native histogram equivalent:

~~~promql
histogram_sum(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
/
histogram_count(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Here **both numerator and denominator are ultimately float samples** (duration/sec and observations/sec). Division yields seconds/request, **never creating a new histogram**.

### 9.2. Three states not to conflate

| Float numerator | Float denominator | Result when labels match | Reading |
| ---: | ---: | --- | --- |
| 5 | 10 | `0.5` | Finite ratio |
| 0 | 10 | `0` | True zero ratio |
| 0 | 0 | `NaN` | Indeterminate 0/0 |
| 5 | 0 | `+Inf` | Positive divided by zero |
| Sample present | No sample with matching labels | **Empty vector** | No matching pair to divide |
| Histogram sample | Float sample | Depends on histogram/operand rules | Never assume histogram behaves as a plain float |

Do not write:

~~~promql
# Dividing a histogram sample directly by a float
# does NOT compute request average.
rate(http_request_duration_seconds[5m])
/
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

Such division, when valid with a histogram on the left, produces a **scaled histogram**, not a float "mean latency". For means, use `histogram_avg` or `histogram_sum / histogram_count`.

### 9.3. Fixing missing denominators by root cause

If dividing two vectors yields empty:

1. Check whether each side alone returns series.
2. Check whether `job`, `instance`, `service`, `le`, `route`, or `status` breaks vector matching.
3. Check whether numerator/denominator are float or histogram samples.
4. If denominator equals **0**, the ratio may be undefined; report "insufficient traffic" instead of forcing 0%.
5. If denominator has **no data**, check scraping, instrumentation, recording rules, and warnings/infos.

Example error ratio dividing **float Counter rates**:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

When no 5xx series exist, the numerator can be empty; when total request rate is 0, 0/0 gives NaN. Use explicit traffic minimums and baselines without **erasing scrape-failure signals**. These are float-division issues, distinct from mixed-histogram warnings.

### 9.4. clamp_min cannot fix the wrong sample type

~~~promql
clamp_min(http_requests_total, 1)
~~~

`clamp_min` operates on float samples; histogram samples are ignored per function semantics. **Never use `clamp_min(native_histogram, 1)` to "turn a histogram into a float"**. Extract the numeric quantity first using `histogram_count` or `histogram_sum`, then manage denominator edge cases.

Even on float denominators, `clamp_min(..., 1e-9)` merely avoids dividing by exact zero; it **does not make a ratio operationally meaningful** when zero observations occurred.

## 10. Where do informational and warning annotations appear?

### 10.1. The HTTP API can return warnings and infos alongside status success

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "Illustrative message: an element was dropped due to incompatible sample types"
  ]
}
~~~

**The message above is an illustrative description**, not verbatim wording emitted by any specific Prometheus release. In real queries, read the exact message returned by your server. Some versions also return an `infos` field for lower-severity notes. Both are **evaluation-level annotations**, not labels on a time series.

Therefore:

- `status="success"` means the API request finished without failing, **not that every expected series survived**.
- `data.result=[]` may mean no label match, no samples, or elements dropped for sample-type reasons.
- `warnings`/`infos` carry vital diagnostics that clients may render subtly or hide.
- Never rely solely on Grafana legends to conclude source data is missing.

### 10.2. Calling the API to inspect annotations

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(http_request_duration_seconds[5m])'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds[5m]))'
~~~

In environments with `jq`:

~~~bash
curl --silent --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(http_request_duration_seconds[5m])' \
  | jq '{status, warnings, infos, data}'
~~~

Not every query returns `warnings`/`infos`. When no issues occur, they are typically **omitted**. Certain warnings trigger only when an actual series holds mixed sample types or an aggregation group receives incompatible inputs; an empty selector alone will not trigger them.

### 10.3. Distinguishing severity levels

| Case | Typical API response | Action |
| --- | --- | --- |
| Wrong function signature, syntax error | `status: error` with `errorType`/`error` | Fix PromQL |
| No matching targets/metrics/labels | `status: success`, empty vector | Check source, labels, lookback |
| Range input mixes float + hist | Success with dropped elements and warn annotation | Inspect sample-type migration, query range |
| Aggregation mixes float + hist | Success with dropped groups and warn annotation | Separate/normalize sample types before aggregating |
| Float-only function sees histogram | May drop histograms with info annotation | Pick corresponding histogram function |
| Incompatible native bucket layouts | May drop group/function and emit annotation | Inspect schemas, instrumentation, compatibility |
| Float ratio `0/0` | `NaN` sample | Check traffic, denominator, display behavior |
| Graph lacks series while API has data | Grafana filters/transforms/step | Check Query Inspector and raw API |

**Never treat API warnings as a substitute for metric value 0.** Warnings report evaluation validity/completeness, not a business measurement.

## 11. Migration: moving from classic to native histograms without breaking dashboards

### 11.1. Step 1 — Inventory data sources

Document for every service:

- Client/registry versions emitting metrics, plus exporter/remote-write backends.
- Classic metric names (`_bucket`, `_sum`, `_count`) and corresponding native histogram name.
- Scrape `job` and target labels `service`, `instance`, `environment`, `route`.
- Which Grafana panels and recording/alerting rules query classic buckets vs native histograms.
- Whether downstream pipelines support native histograms or float samples only.

Never assume upgrading Prometheus alone makes every SDK, exporter, remote store, and dashboard handle native histograms identically.

### 11.2. Step 2 — Write both queries explicitly and test side by side

Classic p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Native p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Run in parallel to verify:

1. Do both cover the same `service`/`instance` groups and expected retention/time range?
2. Do both histograms track the same request population and second units?
3. How do differing bucket boundaries/layouts affect quantile estimates?
4. Do any warnings appear when aggregating across exporters in the same group?
5. During rollout, did any time series switch from float to histogram under **the exact same metric name and label set**?

**Do not expect both p95s to match to the last digit**, because classic and native histograms use different bucket resolutions and quantiles are estimates.

### 11.3. Step 3 — Prevent harmful mixing

- While classic series remain active during transition, keep classic queries pointed at classic series.
- For native histograms, query the native metric name with `histogram_count/sum/avg/quantile`.
- When a series changes sample type mid-stream, expect certain range functions to **drop the series during the overlap window**; plan cutover timing and monitoring accordingly.
- Never "weld" float and histogram data with `or vector(0)` or unchecked `sum`.
- When a query loses a service, check API warnings before modifying labels or ranges.

### 11.4. Step 4 — Verify alerting and recording rules

A p95 alert rule:

~~~yaml
groups:
  - name: http-latency
    rules:
      - alert: CheckoutHighP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by (service) (
              rate(http_request_duration_seconds{service="checkout"}[5m])
            )
          ) > 0.5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "P95 latency of {{ $labels.service }} exceeds 0.5 seconds"
~~~

This **applies strictly to native histogram metrics**; if your source is still classic, use the `_bucket` query instead.

**Critical:** when a query returns an empty vector because a group was dropped due to mixed samples, `> 0.5` **has no element to trigger an alert**. Never assume a service is healthy simply because high-latency alerts stay silent. Add **series presence checks**, scrape health monitoring, and warning inspections to deployment/migration procedures.

### 11.5. Recording rules normalizing to float

A recording rule can expose float request rates for dashboards:

~~~yaml
groups:
  - name: http-native-hist
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            histogram_count(
              rate(http_request_duration_seconds[5m])
            )
          )
~~~

`histogram_count` outputs floats, sparing downstream panels from handling native histograms directly—yet **does not cure mixed-range source errors**; if `rate()` dropped a series, its contribution is still missing from the rule.

Name recorded metrics to reflect units/cadence and verify they do not collide with another recording rule populated from classic counts.

## 12. Lab: verifying function signatures, outputs, and histograms

Run this lab against a live Prometheus server. Steps 1–3 work **without a native histogram exporter**. Steps 4–6 require a real native histogram metric; if your lab has only classic histograms, execute the classic portions and note the limitation rather than **pretending native histograms were tested**.

### 12.1. Step 1 — Expression types

Run each line individually in Prometheus UI:

~~~promql
# Instant vector: single float element equal to 1.
vector(1)

# Scalar: single float value.
1 + 2

# Range vector (contains samples if metric exists).
up[5m]

# Instant vector output from a range function.
count_over_time(up[5m])
~~~

Record result types and sample types. `up[5m]` is parsed as a range vector, while `count_over_time` returns an instant vector of **float sample counts** for each series with data.

### 12.2. Step 2 — Intentionally trigger type errors

~~~promql
# INTENTIONALLY WRONG: rate requires a range vector.
rate(vector(1))

# INTENTIONALLY WRONG: sum does not accept a range vector.
sum(up[5m])
~~~

Record the errors. Both are distinct from "valid query dropping elements" caused by mixing float and native histogram samples. In production, avoid putting failing queries on auto-refreshing dashboards where they spam logs and waste query resources.

### 12.3. Step 3 — Inspect float samples and NaN

~~~promql
# Element present with value 0.
vector(0)

# Element present with value NaN.
vector(0 / 0)

# Empty vector if this job does not exist.
up{job="does-not-exist-in-lab"}

# Current scrape status metric.
up
~~~

Note that an **empty vector differs from sample 0 or NaN**. The API returns `status=success` for all three. If the example job name happens to exist, substitute one guaranteed not to match your lab.

### 12.4. Step 4 — Verify real histogram types

If your environment exposes a native histogram:

~~~promql
# Replace my_request_duration_seconds with a live native histogram name.
my_request_duration_seconds

# Native histogram rate; output can still be a histogram.
rate(my_request_duration_seconds[5m])

# Observations/second → float.
histogram_count(rate(my_request_duration_seconds[5m]))

# Total value/second → float.
histogram_sum(rate(my_request_duration_seconds[5m]))

# Mean latency → float.
histogram_avg(rate(my_request_duration_seconds[5m]))
~~~

Results appear only if the metric exists, carries the right sample type, and holds enough samples in the window. Inspect raw API results to tell native histogram elements apart from floats. **Do not read an empty `histogram_avg` as "mean = 0"** when the underlying source is actually a float metric.

If only classic histograms exist, test:

~~~promql
rate(http_request_duration_seconds_bucket[5m])

histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Classic queries run only when matching metric/label names exist. Do not try turning raw `_bucket` series into native histograms via query tweaks alone.

### 12.5. Step 5 — Observe mixing warnings in a test environment

When you have at least one labeled native histogram sample:

~~~promql
# INTENTIONAL diagnostic query to observe mixed-type aggregation.
# rate(native_histogram[5m]) yields histogram samples;
# vector(1) adds an unlabeled float sample.
sum(
  rate(my_request_duration_seconds[5m]) or vector(1)
)
~~~

For labeled native histogram series (`job/instance/...`), `or` with an unlabeled float preserves **both sample types** in the input vector; `sum()` then fails to merge them into one unlabeled group, emitting a **warn-level annotation** and dropping the group. If behavior differs, check whether native histogram samples genuinely exist on the left, check element labels, and check whether `or` retained both.

This is an **intentional learning diagnostic**, never for production recording/alerting rules. It does not mutate TSDB. Avoid running it across millions of series or resource-constrained environments.

To observe **time-mixed samples within one series**, use a test setup where an exporter actually switches sample type under the same metric name and label set, then query `rate(...[W])` during the transition window. This lesson **does not recommend altering sample types in production** solely to generate warnings.

### 12.6. Step 6 — Inspect API annotations

~~~bash
curl --silent --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(my_request_duration_seconds[5m]) or vector(1))'
~~~

With `jq`:

~~~bash
curl --silent --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(my_request_duration_seconds[5m]) or vector(1))' \
  | jq '{status, result: .data.result, warnings, infos}'
~~~

Record `status`, result count, and `warnings`. If warnings are absent, **do not claim the mixing test PASSED**; check sample types, labels, and input preconditions. Different clients surface warnings differently.

### 12.7. Step 7 — Compare three types of counts

~~~promql
# Number of selected time series / instant vector elements.
count(my_request_duration_seconds)

# Number of samples per series in the 5-minute window.
count_over_time(my_request_duration_seconds[5m])

# Cumulative observations stored inside the native histogram sample.
histogram_count(my_request_duration_seconds)
~~~

Never conclude `count(metric)=100` means "100 requests", or `count_over_time(metric[5m])=20` means "20 observations in the histogram". These three answers describe **series, scraped samples, and histogram observations** respectively.

## 13. Runbook when series disappear after editing a PromQL function

| Symptom | Key question | Resolution |
| --- | --- | --- |
| Query throws type error | Does the function expect range or instant vector? | Check signature; add/remove range selector properly |
| Query succeeds with empty vector | Does source have data; are there warnings? | Query raw metric, `up`, labels, API annotations |
| `rate(native_hist[5m])` loses instance post-rollout | Did the series mix float and histogram in range? | Check format cutover timing, warnings, raw samples |
| `sum by(service)` drops one specific service | Does that group mix float and hist or incompatible layouts? | Inspect individual series before aggregating; standardize types |
| `histogram_avg(float_metric)` empty | Is the input truly a native histogram? | Use appropriate float formula/metric |
| `histogram_quantile` empty/NaN | Missing buckets, 0 observations, missing `+Inf`, bad labels? | Inspect classic `le`, native sample, count, and window |
| Classic p95 differs from native p95 | Differing bucket layout/resolution, coverage, labels? | Compare inputs, units, and request populations |
| Group sum returns abnormally low total | Were some instances dropped by the aggregator? | Check warnings and `count`/`up` vs inventory |
| `count(metric)` disagrees with histogram_count | Counting series or requests? | Pick function matching target quantity |
| Query yields `NaN` | `0/0`, empty denominator, or invalid inputs? | Inspect numerator/denominator separately, traffic, sample types |
| Grafana blank while API succeeds | Warnings/infos, time range, step, transforms | Open Prometheus Table and raw API, then Query Inspector |
| Recording/alert stops firing after migration | Mixed types dropped elements or insufficient samples? | Check rule evaluation, data presence, API warnings |
| Sharp cardinality surge | Added labels or dual classic+native histograms? | Check histogram bucket counts, churn, retention |
| Metric scraped locally missing in remote store | Does remote backend support native histograms/encoding? | Check compatibility/remote-write pipeline and error logs |

### 13.1. 8-step pipeline workflow

1. **Source:** does the app emit classic, native, or both? Did sample type change across deploys?
2. **Scrape/discovery:** are `up`, scrape URLs, labels, dropped metrics, and timestamps healthy?
3. **Raw selector:** do series and samples exist at query time or inside the window?
4. **PromQL signature:** does the function expect instant or range vectors; any type errors?
5. **Sample type:** float or native histogram; any mixing within one range?
6. **Aggregation:** does `by(...)` merge float/hist or incompatible bucket layouts?
7. **Query annotations:** read `warnings`/`infos` from the HTTP API, not `status` alone.
8. **Downstream:** check recording/alerting rules, Grafana, remote write, retention, labels, and expected targets.

Investigate **the very first stage that deviates from expectations**, instead of masking vanished series with `or vector(0)`.

## 14. Cardinality, compute cost, and security hygiene

### 14.1. Classic buckets vs native histograms have different cost profiles

A classic histogram with 10 upper bounds (including `+Inf`) typically emits at least **10 `_bucket` series + `_sum` + `_count`**, roughly **12 float series** per label combination when all are exposed.

Suppose 20 instances × 30 route templates × 4 status classes = **2,400 combinations**. With 12 series per combination:

\[
2,400 \times 12 = 28,800\ \text{float series}
\]

Scraping every 15 seconds produces roughly:

\[
28,800 \times 4 = 115,200\ \text{samples/minute}
\]

This is a **theoretical calculation**, excluding other metrics, sparse combinations, metadata, transaction sizes, or extra buckets. Native histograms can cut time-series count by packing distributions into one histogram sample, yet **each native sample carries a richer payload**, and storage/query cost depends on bucket count, sparsity, encoding, and backend. Do not claim 1 native histogram is always cheaper than 12 float samples in every workload.

### 14.2. Right-size histogram usage

- Pick bounded dimensions like `service`, `route` template, `method`, and `status_class`.
- Never place `user_id`, email, request ID, session ID, raw URI, or tokens in histogram labels.
- Tune bucket boundaries/resolution to SLOs rather than enabling ultra-fine buckets on every endpoint.
- Confirm native histogram compatibility across SDK/exporter, Prometheus, remote write, Grafana, and recording rules prior to rollout.
- When needing means or counts from native histograms, extract via `histogram_avg/count/sum` instead of invalid operator coercions.
- Measure `prometheus_tsdb_head_series`, scrape sample counts, TSDB pressure, query latency, and actual alert cardinality.

### 14.3. Query warnings are not "cosmetic"

If several services drop out of `sum by(service)` while surviving services render normally, operators can:

- Misjudge overall traffic or error ratios.
- Miss p95 latency spikes on an impaired service group.
- Write incomplete recording series silently lacking contributors.
- Make capacity decisions from partial data.

Therefore, migration validation must **compare expected target/series counts, inspect API annotations, check raw samples, and verify every critical label group is present**—never judging solely by whether a chart draws a line.

## 15. Self-check exercises

1. Distinguish **expression types** (`instant vector`/`range vector`) from **sample types** (float/native histogram).
2. Why does `rate(metric)` raise a type error while `rate(metric[5m])` executes even when returning empty?
3. A series has a float at `12:00:00` and native histograms at `12:00:15` and `12:00:30`. What can happen when running `rate(series[1m])` at `12:00:30`?
4. Why can `count_over_time(series[5m])` return sample counts while `rate(series[5m])` drops the series?
5. With `avg_over_time` and `sum_over_time`, what happens when a range contains both float and histogram samples?
6. Why can't `min_over_time`/`max_over_time` compute a direct "bucket max" of a native histogram?
7. In `sum by(service)`, group checkout has one float and one histogram sample, while group billing has two float samples. Which group can be dropped with a warning?
8. Distinguish `count(metric)`, `count_over_time(metric[5m])`, and `histogram_count(metric)`.
9. Why does `histogram_avg(rate(native_hist[5m]))` give float mean latency while `rate(native_hist[5m])` remains a histogram?
10. For classic histograms, why does `histogram_quantile` require `_bucket` series and the `le` label?
11. For native histograms, why is `le` unnecessary in `sum by(service)(rate(native_hist[5m]))`?
12. A histogram sample element is compared directly with `> 0.5`. Why can't this be read as a p95 latency comparison?
13. Why does `histogram_metric / 2` not mean "average latency per request"?
14. Distinguish a **zero** denominator from an **unmatched** denominator in vector-vector division.
15. Why can `histogram_count(float_metric)` return an empty vector without syntax errors?
16. An HTTP API response has `status=success`, `data.result=[]`, and `warnings`. What does that tell you?
17. When classic and native emit simultaneously during migration, why shouldn't you blindly sum `_count` and `histogram_count(native)`?
18. How can you observe a mixed float/native-histogram aggregation warning in a test environment?
19. If a recording rule `rate(native_hist[5m])` drops series during rollout, will `p95 > 0.5` automatically fire? Why or why not?
20. Which signals distinguish missing data due to scrape failure from missing series due to **sample type mismatch**?

**Guided answers:**

- (1) PromQL AST/expression value types differ from per-element stored sample types. (2) Missing range is a signature error; valid range still requires enough samples and compatible sample types.
- (3) Mixed float/histogram samples in range cause `rate` to drop the element with a warn annotation. (4) `count_over_time` counts both sample types. (5) Mixed ranges are dropped with a warn annotation.
- (6) Float-only functions skip histograms; histograms are not single floats. (7) Checkout; billing returns results if inputs are valid. (8) Counts series / samples over time / histogram observations.
- (9) `histogram_avg` reduces a distribution to its mean float. (10) Classic buckets are separate float series keyed by `le`. (11) Native samples embed buckets internally.
- (12) A histogram is not a float p95. (13) Scaling a distribution differs from computing its mean. (14) Zero denominator yields NaN/Inf; unmatched vectors yield empty results.
- (15) Signature accepts instant vectors, yet skips float samples. (16) Query finished, though elements may have been dropped. (17) Risks double-counting the same request population.
- (18) Query a real native histogram intentionally combined with a float in an aggregation and inspect API `warnings`. (19) No; an empty vector leaves the alert with no elements. (20) Inspect `up`, raw metrics, `count_over_time`, sample types, and API annotations.

## 16. Operational checklist and references

Before deploying a PromQL function or histogram migration to production:

- [ ] Identified function signature: scalar, instant vector, or range vector inputs.
- [ ] Verified actual **sample type**: float, classic `_bucket` float, or native histogram.
- [ ] Know whether function output is float, histogram, NaN, or empty vector in each scenario.
- [ ] For Counter ranges, chose windows with enough samples and accounted for resets/scrape cadence.
- [ ] Avoided mixing float/histogram inside `rate/increase/delta` ranges without reviewing warnings.
- [ ] Avoided `sum/avg` across groups with incompatible sample types; checked individual services when groups vanish.
- [ ] Kept `le` for classic histogram p95; queried base metric for native histograms.
- [ ] Used `histogram_count/sum/avg` to extract floats from native histograms.
- [ ] Distinguished `0/0` ratios, missing denominators, and incompatible sample types.
- [ ] Inspected API `warnings`/`infos`, not just `status=success`.
- [ ] Verified data presence in recording/alerting rules; never treated "empty vector" as healthy.
- [ ] Compared target/series/group counts before and after rollout, bounding labels and cardinality.
- [ ] Verified compatibility across clients, exporters, Prometheus, Grafana, and remote write/backends.
- [ ] Avoided leaking secrets/PII in raw labels, HTTP API calls, or alert annotations.

Official documentation to verify behavior for your **running Prometheus version**:

- [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — expression types, float/histogram samples, instant/range vectors.
- [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `avg_over_time`, `histogram_count/sum/avg/quantile`, and sample mixing.
- [Prometheus operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregations, binary operators, mixed float/histogram behavior, and annotations.
- [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `warnings`, `infos`, result types, and native histogram serialization.
- [Prometheus histograms and summaries](https://prometheus.io/docs/practices/histograms/) — classic histograms, bucket layouts, and quantile estimation.
- [Prometheus native histograms specification](https://prometheus.io/docs/specs/native_histograms/) — native histogram data model, schemas, and compatibility.
- [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — building persisted result series and rule evaluation.

**Learning takeaway:** Whenever writing PromQL, verify **(1) expression-type signature, (2) float vs native histogram sample type, (3) output type, and (4) warnings/infos**. A query can return success while silently dropping series; a histogram cannot be casually treated as a float or division denominator. Knowing exactly where types mix protects observability data, prevents silent alert blind spots, and de-risks migrations to native histograms.
