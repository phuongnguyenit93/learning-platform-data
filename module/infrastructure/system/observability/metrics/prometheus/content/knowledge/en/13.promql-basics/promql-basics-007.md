# Scalar-with-Vector Arithmetic Operators in PromQL

## Lesson Objectives

This lesson belongs to the **PromQL Basics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. In Prometheus, application, exporter, and JVM metrics are stored as labeled time series, while many unit conversions or offset calculations require a **constant**: converting bytes to MiB, turning a ratio into a percentage, converting rates from per-second to per-minute, or subtracting a baseline.

A distinctive trait of PromQL is that an expression such as `node_memory_MemAvailable_bytes / 1048576` does not compute just one number. It divides **every sample of the instant vector** and outputs a **new instant vector** with the identifying series labels preserved (except the metric name), without modifying stored TSDB data.

After this lesson, you will be able to:

1. Distinguish `scalar`, `instant vector`, `range vector`, float samples, and native histogram samples.
2. Explain computation rules and output types of `+`, `-`, `*`, `/`, `%`, `^` when one side is a scalar and the other is an instant vector.
3. Predict per-series results, retained labels, dropped metric names, empty-vector behavior, and division by zero.
4. Distinguish scalar–vector arithmetic from **vector–vector arithmetic requiring label matching**; know when `on`/`ignoring` are not used.
5. Recognize specific limitations when vectors hold **native histogram samples** rather than float samples.
6. Write and verify practical queries for Grafana, recording rules, and metric operations without hiding data errors.

The focus here is **arithmetic between a scalar and a vector**, rather than a complete guide to all vector–vector operators, comparison filters, or aggregations.

## 1. Data Types: Scalar and Instant Vector

PromQL's core expression types:

| Type | Content | Example | Direct Scalar Arithmetic? |
| --- | --- | --- | --- |
| **Scalar** | Single floating-point value, no label set | `42`, `0.5`, `time()` | Yes |
| **Instant vector** | Set of series; each has at most one sample at evaluation timestamp | `up`, `node_memory_MemAvailable_bytes`, `rate(http_requests_total[5m])` | Yes |
| **Range vector** | Multiple samples per series over a time window | `http_requests_total[5m]` | **Not directly**; requires a range function |
| **String** | Text value used in limited contexts | `"hello"` | No |

In modern PromQL, **samples inside an instant vector** can be **floats** or **native histograms**. This matters for operators: normal arithmetic works fully on float samples, whereas native histograms have restricted rules.

A **scalar literal**:

```promql
2
```

returns a scalar equal to 2, not a labeled time series.

An **instant vector selector**:

```promql
up{job="spring-checkout"}
```

might return:

```text
up{job="spring-checkout",instance="app-a:8081"} 1
up{job="spring-checkout",instance="app-b:8081"} 0
up{job="spring-checkout",instance="app-c:8081"} 1
```

This is a **hypothetical value table at one evaluation timestamp**, not a raw exposition file. Prometheus attached `job` and `instance` labels during scraping. There are three series, each holding one float sample.

### 1.1. `vector()` Does Not Produce a Scalar

Example:

```promql
vector(2)
```

returns a **single-element instant vector** with value 2 and an empty label set. Its **data type differs** from `2`, which is a scalar.

This distinction is critical:

```promql
up + 2
```

is a vector–scalar operation, adding 2 to every series in `up`.

However:

```promql
up + vector(2)
```

is a **vector–vector** operation, requiring matching elements under label-matching rules. Since `up` series carry `job`/`instance` while `vector(2)` has an empty label set, they normally **fail to match**, returning empty. Never treat `vector(2)` as a verbose synonym for scalar `2`.

When you genuinely need to convert a single-element instant vector into a scalar, PromQL provides `scalar(v)`. It returns the float value only when the input has exactly one float sample; other cases yield `NaN`. Do not use `scalar()` casually to strip labels from thousands of series.

### 1.2. Range Vectors Must Be Converted to Instant Vectors First

Operand type mismatch:

```promql
http_requests_total[5m] * 60
```

`http_requests_total[5m]` is a range vector; scalar–vector arithmetic does not accept range vectors directly because each series carries a sequence of timestamped samples.

The proper way to convert **requests/second to requests/minute**:

```promql
rate(http_requests_total[5m]) * 60
```

`rate()` accepts a range vector and returns an **instant vector** of average per-second rates. Multiplying by `60` then applies per series.

To obtain the latest sample in a range, use `last_over_time(metric[5m])`; keep in mind its meaning differs from `rate()`.

## 2. Rules for Computing Between an Instant Vector and a Scalar

For an instant vector `v` and scalar `s`:

```text
v <operator> s
s <operator> v
```

PromQL evaluates each present sample in the vector:

```text
v = {
  {instance="a",job="api"} -> 4
  {instance="b",job="api"} -> 9
}

v * 3  = {
  {instance="a",job="api"} -> 12
  {instance="b",job="api"} -> 27
}
```

Key rules:

- **Scalar applies element-wise**: no label matching with a scalar, and no `on(...)` or `ignoring(...)`.
- **Does not create new series** for normal float samples. If the input has N elements, the output has N elements, unless an element is incompatible with a specific operator (notably native histograms).
- **Keeps ordinary series labels**, like `job`, `instance`, `service`. Under current Prometheus docs, binary arithmetic involving a vector **drops the metric name `__name__`** in the result.
- **Does not modify original samples** in TSDB. A query computes at evaluation time only; persisting new series requires a separate recording rule.
- **Empty vector stays empty**: there are no elements to operate on, whether the scalar is 0, 1, 100, or -1.
- **Does not fill missing timestamps**: `+ 100` cannot repair an exporter that stopped reporting data.

### 2.1. Before-and-After Table View

Suppose the input is:

| Labels | Value |
| --- | ---: |
| `{job="api",instance="a"}` | 4 |
| `{job="api",instance="b"}` | 9 |
| `{job="api",instance="c"}` | 0 |

Per-element outcomes:

| Expression | Instance a | Instance b | Instance c |
| --- | ---: | ---: | ---: |
| `v + 2` | 6 | 11 | 2 |
| `v - 2` | 2 | 7 | -2 |
| `v * 2` | 8 | 18 | 0 |
| `v / 2` | 2 | 4.5 | 0 |
| `v % 2` | 0 | 1 | 0 |
| `v ^ 2` | 16 | 81 | 0 |
| `10 - v` | 6 | 1 | 10 |
| `10 / v` | 2.5 | 1.111… | +Inf |

These numbers illustrate **float samples** at a single evaluation. For `10 / v` when `v=0`, IEEE 754 arithmetic yields `+Inf`; it does not return "No data".

### 2.2. Why Is the Metric Name Dropped?

Input:

```text
node_memory_MemAvailable_bytes{instance="node-a:9100",job="node"} 2147483648
```

Query:

```promql
node_memory_MemAvailable_bytes / (1024 * 1024 * 1024)
```

Conceptual result:

```text
{instance="node-a:9100",job="node"} 2
```

By binary arithmetic rules, **`__name__` is stripped** while `job` and `instance` remain. The reason is that the resulting value no longer retains the original metric's name and unit. Here 2 is **GiB**, not bytes, so keeping the name `node_memory_MemAvailable_bytes` would mislead readers.

Inside a **recording rule**, you assign a new metric name describing the derived quantity:

```yaml
groups:
  - name: unit-conversions
    rules:
      - record: node:memory_available_gib
        expr: node_memory_MemAvailable_bytes / (1024 * 1024 * 1024)
```

This rule illustrates naming only. Before real use, ensure `rule_files` is loaded and validate with `promtool check rules`; recording new series increases ingestion/cardinality, so avoid creating recording rules for trivial unit conversions on dashboards.

## 3. Six Arithmetic Operators

The table below applies to **a scalar and float samples in an instant vector**:

| Operator | Role | PromQL Example | Note |
| --- | --- | --- | --- |
| `+` | Addition | `up + 2` | Adds to each element; does not create missing series |
| `-` | Subtraction | `metric - 5` or `5 - metric` | **Order-dependent** |
| `*` | Multiplication | `rate(http_requests_total[5m]) * 60` | Suitable for unit conversion |
| `/` | Division | `bytes / 1048576` or `100 / metric` | **Order-dependent** and can divide by 0 |
| `%` | Floating-point remainder | `metric % 10` | Not a percentage operator |
| `^` | Exponentiation | `metric ^ 2` or `2 ^ metric` | **Order-dependent**, high precedence |

Operations follow **IEEE 754** floating-point rules on each float sample, including special outputs like `NaN`, `+Inf`, and `-Inf`. Never treat non-finite outputs as healthy metrics or silently round/color them in Grafana.

### 3.1. Addition (`+`)

```promql
demo_queue_depth + 10
10 + demo_queue_depth
```

If queue depth on an instance is 5, both return 15 for that instance. Mathematically on floats, addition is commutative. Operationally, however, adding 10 to queue depth is valid only when you have a **well-defined offset** (e.g., displaying an adjusted delta). It is **not** a way to "pad 10 units" to fix missing metrics.

When the vector is empty:

```promql
nonexistent_metric_for_lab + 10
```

remains empty; it does not create a series with value 10.

### 3.2. Subtraction (`-`)

These two expressions are not equivalent:

```promql
demo_queue_depth - 10
10 - demo_queue_depth
```

For value 7, results are -3 and 3 respectively. Pick subtraction order according to your question:

- `observed - baseline`: delta relative to reference, positive when above baseline.
- `budget - consumed`: remaining budget, negative when overspent.

Example backlog delta relative to threshold 100:

```promql
checkout_queue_depth{service="checkout"} - 100
```

Negative values mean "below reference", not that application metrics are broken. If a dashboard audience needs remaining capacity floored at 0, consider `clamp_min` on the computed vector, without hiding negative signs when used to detect threshold breaches.

### 3.3. Multiplication (`*`)

A very common use case is **unit conversion**.

From bytes to bits:

```promql
process_resident_memory_bytes * 8
```

From requests/second to requests/minute:

```promql
rate(http_requests_total{job="checkout"}[5m]) * 60
```

If `rate` on two instances is 2.5 and 7.0 requests/s respectively, results are 150 and 420 requests/minute, keeping instance-identifying labels.

Multiplying for percentage:

```promql
rate(process_cpu_seconds_total[5m]) * 100
```

However, this value reflects **percentage of a single CPU core** where 1 core = 100%; for multi-threaded processes across multiple cores, results **can exceed 100**. Do not label this "total host CPU percentage" without normalizing by CPU count or checking the metric definition.

### 3.4. Division (`/`)

From bytes to MiB:

```promql
process_resident_memory_bytes / (1024 * 1024)
```

From bytes to GiB:

```promql
node_memory_MemAvailable_bytes / (1024 ^ 3)
```

Notice **1024** for binary MiB/GiB. For decimal MB/GB, use `1000^2`/`1000^3`. Label units accurately in recording rule names and Grafana axes.

With a sample vector of value 4:

```promql
vector(4) / 2    # => one element, value 2
2 / vector(4)    # => one element, value 0.5
```

Order changes the operation's meaning. Specifically, `scalar / vector` does **not** mean each vector element divided by the scalar.

### 3.5. Remainder (`%`)

```promql
vector(17) % 5
```

returns one element with value 2. This is **remainder**, not a percentage operator. Never write `requests_total % 100` to calculate "% of requests". With floats and negative numbers, computation follows floating-point remainder rules; do not assume a non-negative mathematical modulo.

In metrics operations, `%` is far less common than `*` and `/`. A reasonable case might be analyzing cyclic indicators in a lab, yet if a real Counter resets, raw remainder can mislead since it reflects neither rate nor windowed event counts.

### 3.6. Exponentiation (`^`)

```promql
vector(3) ^ 2  # => 9
2 ^ vector(3)  # => 8
```

`^` denotes exponentiation, not bitwise XOR. It has higher precedence than multiplication/division/addition/subtraction. For units, `1024 ^ 3` is 1024³.

Large exponents can cause huge or non-finite outputs. Do not apply arbitrary exponentiation on large Counters to fabricate a "health score" without a clear definition, as it renders thresholds and dashboards meaningless.

## 4. Operand Order and Commutativity

For **float samples**, `+` and `*` behave essentially commutatively (subject to floating-point rounding/special cases); `-`, `/`, `%`, and `^` are **non-commutative**.

| Expression Pair | Values When Vector = 4 | Equivalent? |
| --- | --- | --- |
| `vector(4) + 3` and `3 + vector(4)` | 7 and 7 | Yes in example |
| `vector(4) * 3` and `3 * vector(4)` | 12 and 12 | Yes in example |
| `vector(4) - 3` and `3 - vector(4)` | 1 and -1 | No |
| `vector(4) / 3` and `3 / vector(4)` | 1.333… and 0.75 | No |
| `vector(4) % 3` and `3 % vector(4)` | 1 and 3 | No |
| `vector(4) ^ 3` and `3 ^ vector(4)` | 64 and 81 | No |

Be especially careful with `scalar / vector` when the vector contains zero samples or native histograms: floats produce `Inf`/`NaN`, whereas native histogram samples on the right-hand side are **invalid** for this division and get dropped from the result.

## 5. Precedence, Parentheses, and Unary Negation

PromQL precedence for the six binary arithmetic operators studied here:

1. `^`: exponentiation.
2. `*`, `/`, `%`: multiplication, division, remainder.
3. `+`, `-`: addition, subtraction.

Operators at the same level normally associate left-to-right; **`^` associates right-to-left**. In the full language precedence table, `atan2` sits at the multiplication/division level and comparison/set operators sit below; those are outside the six primary arithmetic operators here.

Examples:

```promql
vector(2) + 3 * 4       # => 14, not 20
(vector(2) + 3) * 4     # => 20

vector(16) / 2 * 4      # => 32
vector(16) / (2 * 4)    # => 2

2 ^ 3 ^ 2              # => 512, because 2 ^ (3 ^ 2)
(2 ^ 3) ^ 2            # => 64
```

**Unary minus** (`-metric`) differs from binary subtraction (`metric - 5`). Unary minus flips the sign of each sample; for native histograms there are specific rules around gauge histograms, and negative histograms should not be written directly as recording rule outputs.

To avoid bugs, **wrap denominators, aggregations, functions, or unit conversions in parentheses**, e.g.:

```promql
node_memory_MemAvailable_bytes / (1024 * 1024 * 1024)
```

rather than leaving a long expression whose grouping might be misread.

## 6. Labels Preserved, Metric Name Dropped

Consider three input series:

```text
demo_work_queue_depth{job="checkout",instance="a",queue="payment"} 8
demo_work_queue_depth{job="checkout",instance="b",queue="payment"} 4
demo_work_queue_depth{job="checkout",instance="a",queue="invoice"} 2
```

Query:

```promql
demo_work_queue_depth{job="checkout"} * 2
```

Conceptual result:

```text
{job="checkout",instance="a",queue="payment"} 16
{job="checkout",instance="b",queue="payment"} 8
{job="checkout",instance="a",queue="invoice"} 4
```

**Three elements remain three elements**. Labels `job`, `instance`, `queue` stay intact; only the original metric name is stripped because this is a binary arithmetic expression on a vector.

Things the operator **does not do**:

- Does not aggregate instances sharing `job`. To aggregate, call `sum by(job)(...)` or another aggregation.
- Does not filter series by value; comparisons `>`, `<` are a separate operator group.
- Does not attach a new label `unit="gib"` merely because you divided by 1024³.
- Does not backfill missing samples; stale series do not reappear.
- Does not write results into TSDB when run as an instant/range query in the UI.

In a recording rule, the output name can be chosen explicitly to reflect the unit, e.g., `node:memory_available_gib`. To alter labels, use aggregations, relabeling, or rule structure; scalar multiplication/division itself never changes labels.

## 7. How Does Scalar–Vector Differ from Vector–Vector?

Start with the same hypothetical vector samples:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

**Scalar with instant vector:**

```promql
up{job="api"} + 2
```

Returns 3 and 2 respectively. No `on`, `ignoring`, `group_left`, or label matching needed.

**Vector with instant vector:**

```promql
up{job="api"} + vector(2)
```

Here `vector(2)` is a single-element vector with no labels. Against `up` elements carrying `job` and `instance`, default label matching finds no match, usually producing an **empty** result—completely different from yielding 2 for the down target.

Whenever two vectors appear, you must apply label-matching rules (`on`, `ignoring`, `group_left`, `group_right`) and cardinality constraints. That is a **vector–vector** problem, distinct from scalar–vector arithmetic.

Important note: `sum(rate(errors_total[5m])) / sum(rate(requests_total[5m]))` is not scalar–vector just because each side yields a single number. `sum(...)` returns an **instant vector** (often one unlabeled element), so this division is **vector–vector**. After computing the ratio, `* 100` at the end is **vector–scalar**.

## 8. Empty Results and Zero Values Are Different

### 8.1. No Series Does Not Mean Zero

```promql
checkout_queue_depth{queue="does-not-exist"} + 5
```

When the selector returns no series, the result remains an **empty vector**. Scalar 5 does not invent a new queue series. This distinction is vital when dashboards show "No data" and when alerts must separate **measured 0** from **uncollected**.

Comparison table:

| Input | Expression | Output |
| --- | --- | --- |
| Sample `queue=0` present | `queue + 5` | Sample equal to 5 |
| Sample `queue=3` present | `queue + 5` | Sample equal to 8 |
| No `queue` sample | `queue + 5` | Empty vector |
| No `queue` sample | `queue * 0` | Empty vector |

Never use `metric * 0` to initialize missing series to zero. It operates only on series **already present in the instant vector**.

### 8.2. Operations Can Produce `NaN`/`Inf`, Not "No Data"

```promql
vector(1) / 0
vector(0) / 0
vector(-1) / 0
```

These are three separate queries. Per IEEE 754, they produce float samples `+Inf`, `NaN`, and `-Inf` respectively. How Grafana renders them depends on version, panel type, transformations, and settings, so on-call engineers must never read a gap on a graph as proof the system returned to 0.

When dividing by a real denominator that may become 0, define the business question carefully. An error ratio over zero total requests is **undefined**; never assume error rate equals 0 without explicitly representing "no traffic".

### 8.3. `or vector(0)` Is Not a Unit Conversion

```promql
sum(rate(http_requests_total[5m])) or vector(0)
```

This uses the set operator `or`, **not** scalar–vector arithmetic. In some situations it supplies a zero series when the left side is empty, yet it can also mask scrape failures or broken instrumentation under a normal-looking 0.

For a "request rate" panel, prefer showing **No data** clearly alongside `up` and metric presence. Only add zero fallbacks when semantics explicitly warrant it and independent source-health checks are in place.

## 9. Native Histograms: Not Every Sample Is a Float

The examples above focused on **float samples**. However, modern Prometheus instant vectors can hold **native histogram samples**, where operators do not follow the exact same rules as floats.

Distinction:

- **Classic histogram:** a set of `*_bucket`, `*_sum`, `*_count` time series holding **float samples**. Scalar–vector arithmetic applies to individual floats just like ordinary Counters/Gauges.
- **Native histogram:** an instant vector element holding a histogram structure with count, sum, and buckets—not a single float you can arbitrarily add constants to.

### 9.1. Operator Support Table for Native Histograms

Let `h` be a **native histogram sample** and `s` a scalar:

| Operation | Supported? | Result |
| --- | --- | --- |
| `h * s` | **Yes** | Multiplies bucket populations, count, and sum by scalar |
| `s * h` | **Yes** | Equivalent effect on the histogram |
| `h / s` | **Yes** | Divides bucket populations, count, and sum by scalar |
| `s / h` | **No** | Histogram element dropped with an info-level annotation |
| `h + s` / `s + h` | **No** | Histogram element dropped |
| `h - s` / `s - h` | **No** | Histogram element dropped |
| `h % s` / `s % h` | **No** | Histogram element dropped |
| `h ^ s` / `s ^ h` | **No** | Histogram element dropped |

An operator unsupported for a sample type **does not necessarily fail the whole query**. The incompatible element may simply be dropped from the instant vector with an info annotation. If a vector mixes float and native histogram samples, `+ 1` processes the float samples while dropping the histogram samples.

Conceptual example:

```text
Input instant vector:
  {instance="a"} -> float(4)
  {instance="b"} -> native_histogram(...)

Input + 1:
  {instance="a"} -> float(5)
  # instance=b dropped because histogram + scalar is unsupported
```

When a query returns fewer series than expected, check sample types and **warnings/infos** in the API response instead of blaming service discovery or relabeling right away.

### 9.2. Multiplying a Histogram Does Not Scale Its Duration Axis

On a native histogram, `h * 2` scales **observation counts in buckets, count, and sum**; it does not rescale bucket boundaries and durations from seconds to milliseconds.

Therefore, do not write:

```promql
http_request_duration_seconds * 1000
```

and claim you converted an entire native histogram from seconds to milliseconds. To compute a float **mean duration** and convert it to milliseconds, use:

```promql
histogram_avg(rate(http_request_duration_seconds[5m])) * 1000
```

This applies only when the metric stores **native histogram counter samples** and your Prometheus version supports those functions. After `histogram_avg(...)`, the output consists of **float samples**, so `* 1000` is a valid unit conversion on the mean.

### 9.3. Negative Scalars and Division by Zero

- `h / 0` is defined yet returns an abnormal histogram with `Inf`/`NaN` fields per PromQL rules, not a useful dashboard result.
- When `h * s` or `h / s` uses a negative `s`, the resulting histogram becomes a **gauge histogram**.
- Unary minus `-h` negates components and yields a gauge histogram; histograms with negative bucket populations/counts should only be intermediate values, never written directly into recording rules.

**Principle:** Confirm the **actual sample type** before applying arithmetic. A metric name ending in `_seconds` does not by itself prove whether series contain floats or native histograms.

## 10. Zero, `NaN`, `Inf`, and Arithmetic Precision

PromQL applies **IEEE 754** floating-point rules for floats and scalars. Some operations are syntactically valid yet operationally meaningless.

| Expression | Sample Result | Interpretation |
| --- | --- | --- |
| `vector(6) / 2` | 3 | Normal division |
| `vector(1) / 0` | `+Inf` | Positive divided by zero |
| `vector(-1) / 0` | `-Inf` | Negative divided by zero |
| `vector(0) / 0` | `NaN` | `0/0` indeterminate |
| `vector(5) * 0` | 0 | Float element yields zero sample |
| `vector(0) + 3` | 3 | Adds to an actual zero value |
| `vector(2) ^ 0.5` | approx. 1.414 | Fractional exponent |

### 10.1. When the Denominator Is 0

Consider HTTP error percentage:

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
* 100
```

The initial division is **vector–vector**, and `* 100` at the end is **vector–scalar**. With no requests, numerator/denominator may be 0 or vectors may be empty. `0/0` gives `NaN`; empty input vectors yield empty output. Handle these two situations differently.

To prevent dashboards from claiming "0% errors" during zero traffic, display **request rate and metric presence/`up`** alongside. Never silently fill 0 when collection is broken.

### 10.2. `clamp_min` Is Not Always Semantically Valid

One workaround to avoid zero denominators:

```promql
some_vector / clamp_min(other_vector, 1)
```

is **vector–vector**, not scalar–vector. It clamps denominators below 1 up to 1, distorting ratios when real rates are small. Use it only when business rules explicitly allow flooring the denominator at 1.

Likewise, `metric + 1` is never a universal cure to "avoid 0". Adding a constant alters calculation semantics completely rather than fixing source metrics.

## 11. Common Operational Formulas

### 11.1. Bytes to GiB

```promql
node_filesystem_avail_bytes{
  job="node",
  mountpoint="/",
  fstype!~"tmpfs|overlay"
} / (1024 ^ 3)
```

The output preserves `instance`, `device`, `mountpoint` if present in the input. This shows free space **per filesystem**. Do not blindly sum overlapping mounts and call it independent total capacity.

`1024^3` gives GiB; for decimal GB, divide by `1000^3`. Document exact units in Grafana and recording rule names.

### 11.2. From Requests/Second to Requests/Minute

```promql
rate(http_requests_total{job="checkout"}[5m]) * 60
```

If `rate` on instances A and B is 8 and 12 requests/s, results are 480 and 720 requests/minute, still split by instance. For a service total:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
) * 60
```

**`rate` before `sum`** handles per-instance counter resets properly. `rate(...[5m])` gives the estimated per-second rate over a 5-minute window, not the exact count of requests occurring in one specific minute.

### 11.3. Percentages: Scalar Applies Only at the Final Step

```promql
100 * (
  node_filesystem_avail_bytes{mountpoint="/"}
  /
  node_filesystem_size_bytes{mountpoint="/"}
)
```

Two distinct operations:

- `avail / size` is **vector–vector**: series must match on labels. If they do not match, the result is empty.
- `100 * (...)` is **scalar–vector**, scaling each matched result.

If numerator and denominator labels differ, inspect `on(...)`/`ignoring(...)` in the vector matching lesson rather than assuming `*100` fixes mismatches.

### 11.4. Gauge Ratio 0–1 to Percentage

```promql
cache_hit_ratio * 100
```

Turns 0.95 into 95. If the metric already reports 95 for 95%, multiplying by 100 again is wrong. Always verify HELP/TYPE and exporter unit conventions.

### 11.5. Offset from Baseline

```promql
checkout_queue_depth{service="checkout"} - 100
```

Gives queue depth delta relative to 100—positive above, negative below. This is arithmetic. To **select series exceeding a threshold**:

```promql
checkout_queue_depth{service="checkout"} > 100
```

`>` is a **comparison operator**, not arithmetic. By default it drops series below threshold while keeping **original sample values** on remaining series (unless `bool` is used). Subtract `-100` only when you need the delta value, not as a substitute for comparison just because both expressions share a number.

### 11.6. Sample Age

`time()` returns a scalar equal to evaluation time in Unix seconds. `timestamp(metric)` returns an instant vector of floats holding each selected sample's timestamp.

```promql
time() - timestamp(up{job="node"})
```

This is scalar–vector and yields the **age of each selected `up` sample** in seconds.

Caveats to remember:

- `up` reflects scraping, not when upstream business data refreshed.
- If a series vanishes from the instant vector due to target removal/staleness, this expression is also empty; it cannot report "infinite" age for a non-existent series.
- To measure application data freshness, instrument a source timestamp Gauge like `last_success_timestamp_seconds` and compute `time() - last_success_timestamp_seconds`, alongside scrape health checks.

### 11.7. CPU: Multiplying by 100 Is Not Automatically "% Host CPU"

```promql
rate(process_cpu_seconds_total[5m]) * 100
```

This can be read as percentage of **one CPU core** where 1 equals one full core-second per second. Multi-threaded processes across multiple cores can exceed 100. To compute "% of total host/container CPU", include the proper denominator for CPU quota/core count. Never automatically label the expression above as whole-host CPU utilization.

### 11.8. Scaling `up` to a 0/100 Indicator

```promql
up{job="checkout"} * 100
```

Turns `up=1` into 100 and `up=0` into 0 for present targets. **This is not uptime percentage over time.** If a target leaves service discovery, the output stays empty. For healthy scrape ratio over a window, use a windowed function such as `avg_over_time(up[1h]) * 100` with a clear missing-sample policy.

## 12. Recording Rules, Alerting Rules, and Grafana

### 12.1. Recording Rules Assign Proper Names After Conversion

```yaml
groups:
  - name: unit-conversions
    interval: 30s
    rules:
      - record: instance:resident_memory_mib
        expr: process_resident_memory_bytes / (1024 * 1024)

      - record: instance:http_requests_per_minute:rate5m
        expr: rate(http_requests_total[5m]) * 60
```

`record` specifies the output metric name. Even though arithmetic strips `__name__` from the input vector, the recording rule assigns a fresh name. It writes **new samples to TSDB** on every rule evaluation, adding storage and cardinality cost.

Avoid recording rules for every minor conversion; many MiB/GiB divisions belong in dashboards. Reserve recording rules for frequently repeated, expensive queries or shared contracts across systems.

### 12.2. Alerting Rules Cannot Treat Empty Vectors as Safe

```yaml
groups:
  - name: checkout-capacity
    rules:
      - alert: CheckoutQueueAboveThreshold
        expr: checkout_queue_depth{service="checkout"} > 100
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Queue {{ $labels.queue }} exceeds 100"
```

`>` is a **comparison**, not arithmetic. You could write `(checkout_queue_depth - 100) > 0` if wanting the delta, though the direct comparison is clearer.

If the input metric vanishes, both expressions return an empty vector: the alert has no elements to evaluate. Alerts for **lost targets or missing metrics** must be built separately; never use `+ 0` or `* 1` as a data fix.

### 12.3. Grafana Range Queries Still Apply Scalar–Vector per Step

Grafana issues Prometheus range queries to draw multiple timestamps. Each step evaluates like an instant query at that timestamp, so:

```promql
process_resident_memory_bytes / (1024 * 1024)
```

is computed at each step rather than once across the whole window. Set the panel axis unit to **MiB**. Grafana also provides UI units/transformations; choose between PromQL conversion and UI formatting based on query reuse and recording-rule needs.

## 13. Zero-Exporter Lab: Verifying Behavior with `vector()`

You only need a queryable Prometheus server (no running app exporter required); open the Prometheus expression browser or query HTTP API `/api/v1/query`.

### 13.1. Scalar vs. Vector

Run each expression separately:

```promql
2
vector(2)
scalar(vector(2))
vector(2) + 3
```

Expected results:

| Expression | Type | Value |
| --- | --- | --- |
| `2` | Scalar | 2 |
| `vector(2)` | Single-element instant vector | 2 |
| `scalar(vector(2))` | Scalar | 2 |
| `vector(2) + 3` | Single-element instant vector | 5 |

Seeing a single number in a panel is not enough to tell scalar from vector. Check `data.resultType` in the HTTP API when needed.

### 13.2. Six Operators and Operand Order

Run **each line as an independent query**:

```promql
vector(8) + 3
vector(8) - 3
3 - vector(8)
vector(8) * 3
3 * vector(8)
vector(8) / 4
4 / vector(8)
vector(8) % 3
vector(8) ^ 2
2 ^ vector(8)
```

Answers in order: **11, 5, -5, 24, 24, 2, 0.5, 2, 64, 256**. Every result here is a single-element instant vector with an empty label set.

Exponentiation in reversed order differs because `8^2 = 64` while `2^8 = 256`.

### 13.3. Operator Precedence and Parentheses

```promql
vector(2) + 3 * 4
(vector(2) + 3) * 4
vector(16) / 2 * 4
vector(16) / (2 * 4)
2 ^ 3 ^ 2
(2 ^ 3) ^ 2
```

Answers: 14, 20, 32, 2, **scalar** 512, and **scalar** 64. The last two expressions contain no vector, so their result type is scalar.

### 13.4. Zero, `Inf`, `NaN`, and Empty Vectors

```promql
vector(1) / 0
vector(0) / 0
vector(-1) / 0
vector(0) * 100
nonexistent_metric_for_promql_lab * 100
```

Results:

- `vector(1) / 0`: one `+Inf` sample.
- `vector(0) / 0`: one `NaN` sample.
- `vector(-1) / 0`: one `-Inf` sample.
- `vector(0) * 100`: **one genuine 0 sample**.
- Non-existent metric times 100: **empty vector**, assuming that metric name genuinely does not exist in your environment.

If your Prometheus happens to have a metric with that exact name, pick another non-existent name.

### 13.5. Verifying Result Type via HTTP API

With Prometheus on port 9090:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(8) * 3'
```

The JSON response has `data.resultType` equal to `"vector"` and one element `data.result[0].value` with string value `"24"`. The timestamp reflects query time. For `2 ^ 3`, `resultType` is `"scalar"`.

This command only **queries data**; it neither triggers new scrapes nor writes query outputs to TSDB.

### 13.6. Testing on Real Prometheus Targets

When targets are being scraped:

```promql
up
up * 100
up + 10
10 - up
```

Observe element counts, remaining labels, and values. Never call `up * 100` uptime percentage over time.

Continue with:

```promql
process_resident_memory_bytes
process_resident_memory_bytes / (1024 * 1024)
```

Compare per `instance`: MiB equals bytes divided by 1,048,576. If the input is empty, check metric name, job, and scrape health first rather than patching with `+0`.

## 14. Hand-Calculation Exercise by Labels

Suppose an instant vector contains:

```text
demo_queue_depth{env="prod",instance="api-a"} 2
demo_queue_depth{env="prod",instance="api-b"} 5
demo_queue_depth{env="prod",instance="api-c"} 0
```

Compute before checking the answers:

| Operation | Instance a | Instance b | Instance c |
| --- | ---: | ---: | ---: |
| `demo_queue_depth * 4` | ? | ? | ? |
| `demo_queue_depth + 10` | ? | ? | ? |
| `10 - demo_queue_depth` | ? | ? | ? |
| `demo_queue_depth / 2` | ? | ? | ? |
| `10 / demo_queue_depth` | ? | ? | ? |
| `demo_queue_depth % 2` | ? | ? | ? |
| `demo_queue_depth ^ 2` | ? | ? | ? |
| `demo_queue_depth * 0` | ? | ? | ? |

**Answers:**

| Operation | A | B | C |
| --- | ---: | ---: | ---: |
| `* 4` | 8 | 20 | 0 |
| `+ 10` | 12 | 15 | 10 |
| `10 -` | 8 | 5 | 10 |
| `/ 2` | 1 | 2.5 | 0 |
| `10 /` | 5 | 2 | +Inf |
| `% 2` | 0 | 1 | 0 |
| `^ 2` | 4 | 25 | 0 |
| `* 0` | 0 | 0 | 0 |

Each arithmetic result is a **three-element** instant vector retaining `env` and `instance` while dropping the metric name. If C became stale or was removed from discovery, do not use C's historical 0 sample as current input: the result would contain only A and B.

Another expression:

```promql
absent(demo_queue_depth{instance="api-z"})
```

returns a vector with sample 1 when the selector for `api-z` is empty. This is an **absence-checking function**, not scalar arithmetic; output labels follow the function's semantics.

## 15. Common Errors and Remedies

| Symptom | Cause | Fix |
| --- | --- | --- |
| `metric[5m] * 60` gives type error | Left side is a range vector | Use `rate(metric[5m]) * 60` for rate, or a suitable range function |
| `metric + vector(2)` returns nothing | Vector–vector op requires matching labels | Use `metric + 2` to add a scalar |
| `metric * 100` is empty | Input selector is empty/stale | Check `metric`, `up`, discovery, and labels |
| `metric * 0` creates no "zero series" | Only scales existing samples | Separate missing metric from value 0 |
| Query returns `NaN`/`Inf` | Division by zero or non-finite arithmetic | Check denominator and missing-data policy |
| `10 - metric` unexpected | Reversed subtraction order | Clarify `baseline - observed` vs. opposite |
| `metric / 1024 * 1024` leaves units unchanged | `/` and `*` associate left-to-right | Use `metric / (1024 * 1024)` |
| `2 ^ 3 ^ 2` does not equal 64 | Exponentiation associates right-to-left | Write `(2 ^ 3) ^ 2` if 64 is intended |
| Output loses metric name | Binary arithmetic drops `__name__` | Assign proper output name in recording rule |
| Some series vanish with `+ 1` | Native histogram samples reject scalar addition | Check sample types and info annotations |
| Multiplying native histogram to convert units fails | `*` scales counts/bucket populations, not bucket boundaries | Extract a float value first before converting |
| Grafana "No data" displays as 0 | Dashboard fallback hides missing source | Check raw query and add metric presence alerts |
| `rate(counter[5m]) * 60` looks abnormal | Wrong unit/window, counter reset, bad selector | Check `rate` first, HELP/TYPE, sample count |
| Alert stops firing when metric disappears | Input vector is empty, produces no alert element | Alert on missing metrics/targets separately |
| Divided by 1000 instead of 1024 | Confused MB with MiB | Confirm unit and document in panel/rule |

### Ordered Troubleshooting Runbook

1. **Run the raw input** before applying a scalar: `up`, `rate(http_requests_total[5m])`, or the Gauge metric.
2. **Check types**: scalar, instant vector, or range vector? Float or native histogram inside the vector?
3. **Compare at the same timestamp**: avoid comparing instant queries from different timestamps when targets might turn stale or change labels.
4. **Inspect series count and labels**: which elements exist, did arithmetic drop `__name__`, or did you mistakenly write `vector(n)` instead of scalar `n`?
5. **Verify precedence and units**: add parentheses; verify bytes/MiB/GiB, req/s vs. req/min, ratio/%.
6. **Interpret `NaN`/`Inf`/empty properly**: zero denominator or missing series? Do not hide behind panel transformations.
7. **Trace back to source**: target `up`, service discovery, exporter, scrape interval, recording rules, and TSDB.

## 16. Operational Scenarios and Solutions

### Scenario A — Divided Bytes to Convert to MiB, Yet Values Didn't Change

```promql
process_resident_memory_bytes / 1024 * 1024
```

**Analysis:** `/` and `*` share precedence and associate left-to-right; dividing then multiplying restores the original number (within float rounding). Write:

```promql
process_resident_memory_bytes / (1024 * 1024)
```

### Scenario B — Added a Number to Every Host, Yet Vector Is Empty

```promql
node_memory_MemAvailable_bytes + vector(1000)
```

`vector(1000)` is an unlabeled single-element vector requiring vector matching with other series; it is not a scalar. To add 1000 bytes to every element:

```promql
node_memory_MemAvailable_bytes + 1000
```

Even so, verify the **business reason** for adding 1000 bytes; arithmetic cannot repair missing source numbers.

### Scenario C — Zero Traffic Yet Abnormal Error Ratio

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
* 100
```

Not all of this is scalar–vector. With zero traffic, the denominator can be zero or lack series; division can yield `NaN` or an empty vector. Add panels showing traffic and scrape health instead of silently converting `NaN` to 0%.

### Scenario D — `up * 100` Mistaken for Availability

```promql
up{job="checkout"} * 100
```

This is instantaneous scrape status 0/100 **for currently known targets**, not service availability over a week/month. It does not detect targets removed from service discovery.

### Scenario E — Native Histograms Disappear After `+ 1`

An application upgrades instrumentation to native histograms. Query `metric + 1` returns fewer series than its input.

**Analysis:** adding a scalar to native histogram samples is invalid; those elements are dropped with an info-level annotation, while float samples continue processing. Check sample types and pick a compatible operator or float-extraction function.

## 17. Checklist Before Using Scalar–Vector Arithmetic in Production

- [ ] Verified input is an **instant vector**, not a range vector; scalar differs from `vector(n)`.
- [ ] Chosen scalar has clear meaning and **unit**.
- [ ] Understood `+`, `-`, `*`, `/`, `%`, `^` and operand ordering.
- [ ] Wrapped denominators and precedence-sensitive subexpressions in parentheses.
- [ ] Did not use `vector(n)` instead of scalar `n` when intending element-wise operations across all series.
- [ ] Aware that ordinary labels survive while binary arithmetic **drops `__name__`**.
- [ ] Do not expect operators to synthesize series on empty inputs or revive stale data.
- [ ] Defined policy for zero division, `NaN`, `+Inf`, and `-Inf`.
- [ ] Checked for native histogram sample types and info annotations where applicable.
- [ ] Accurate unit conversions: seconds, milliseconds, bytes, MiB/GiB, or ratio/%.
- [ ] For Counters, applied `rate`/`increase` appropriately before unit scaling and aggregation.
- [ ] Compared input/output at the exact same timestamp for label sets, series counts, and values.
- [ ] In Grafana, panel units match and "No data" is not hidden as 0.
- [ ] In recording rules, output metric names reflect units and TSDB cost was weighed.
- [ ] In alerting rules, distinguished false conditions, empty vectors, and scrape failures.
- [ ] Runbooks document the formula so on-call engineers do not mistake transformed values for raw measurements.

## References

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic operators, scalar/vector rules, native histograms, metric names, and operator precedence.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): scalars, instant/range vectors, float/native histogram samples, and evaluation timestamps.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `vector()`, `scalar()`, `time()`, `timestamp()`, `rate()`, and `histogram_avg()`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, result types, and warning/info annotations.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): units, metric names, and labels.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): naming derived series written after computation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expressions, `for`, and alerting behavior.
