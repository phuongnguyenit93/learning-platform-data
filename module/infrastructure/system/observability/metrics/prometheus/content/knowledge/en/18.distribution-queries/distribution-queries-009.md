# Checking Bucket Compatibility, Mixed Samples, and Dropped-Result Warnings

## 1. Scenario: The p95 Dashboard Disappears After a Rollout

You operate Prometheus for a Java/Spring Boot service `checkout`. The Grafana dashboard uses this p95 latency expression:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Everything was previously stable, yet after updating a few Pods, the p95 line for `checkout` disappears. At the same time, the `payment` service still displays p95, and the Prometheus UI reports the query succeeded.

Do not conclude "checkout has zero latency now" or "Prometheus is completely broken." Distinct causes to separate include:

1. **No input data left**: exporter stopped emitting the metric, target stopped scraping, or selector is wrong.
2. **Input exists yet dropped in `rate()`**: one time series contains both float samples and native histogram samples inside the window.
3. **`sum` input has mixed types**: the same service group holds both float and histogram samples.
4. **Incompatible native histogram bucket layouts**: certain schemas cannot reconcile to sum.
5. **Classic histograms have differing bucket boundaries**: `sum by(le)` still outputs a number, yet the pooled distribution can be **wrong**.
6. **Invalid classic buckets**: missing `+Inf`, fewer than two buckets, non-monotonic, or insufficient observations.
7. **`NaN` result or stale series**: never equivalent to a 0 p95.

This lesson belongs to the **Distribution Queries** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It covers operating Prometheus from time-series metric collection, scrape/discovery/relabeling, label design, and PromQL through recording/alerting rules, TSDB, Grafana, and cardinality/performance control.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish classic histograms (multiple float series) from native histograms (histogram samples).
- Check `le` boundaries, `+Inf` buckets, and monotonicity of classic histograms.
- Explain when native histogram schemas are compatible or incompatible under `sum`/`rate`.
- Spot **float + histogram within the same range** vs. **float + histogram within the same aggregation group**.
- Know which expressions can **silently drop individual result elements** instead of failing the entire query.
- Read `warnings` and `infos` from the Prometheus HTTP API.
- Build dashboards and alerts detecting missing p95 data without mistaking it for low latency.
- Establish a safe histogram-change rollout process with canary, bucket, and schema checks.

## 2. Two Distribution Representations PromQL Must Understand

### 2.1. Classic Histogram: A Family of Multiple Float Series

Example classic histogram measuring request duration in seconds:

~~~text
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"} 80
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"} 96
http_request_duration_seconds_bucket{service="checkout",instance="a",le="1"} 99
http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"} 100
http_request_duration_seconds_sum{service="checkout",instance="a"} 19.4
http_request_duration_seconds_count{service="checkout",instance="a"} 100
~~~

Values are **cumulative counters** since process startup. Each `_bucket{le="..."}` is a **time series carrying float samples**, not a native histogram sample.

Because classic buckets are cumulative, bucket values within the same label group at the same timestamp must be **non-decreasing** as `le` rises:

~~~text
80 <= 96 <= 99 <= 100
~~~

Bucket `le="+Inf"` must hold total observations matching `_count`.

### 2.2. Native Histogram: Whole Distribution Inside One Sample

A native histogram can use the base metric name without a `_bucket` suffix, e.g.:

~~~text
http_request_duration_seconds{service="checkout",instance="a"} <histogram sample>
~~~

`<histogram sample>` here is strictly **explanatory notation**, not exposition syntax to paste into a metrics endpoint. One sample carries observation count, value sum, and bucket distribution alongside counter/gauge flavor metadata.

Native histograms can use a **standard exponential bucket schema** or **custom bucket boundaries** (NHCB). The two follow different conversion rules.

### 2.3. Know Where "Mixed Samples" Occurs

Distinguish three levels:

| Situation | Example | Risk |
| --- | --- | --- |
| An instant vector holds float and histogram in **different series** | One Pod emits float, another emits native histogram | `sum by(service)` can drop the group on type mismatch |
| A range vector holds float and histogram in the **same series within the same window** | Instrumentation upgraded while keeping identical labels | `rate()`/`increase()` drops the element with a warn annotation |
| A `histogram_quantile()` call receives both classic histogram buckets and native histogram samples | Parallel rollout of two metric families | Can evaluate each histogram separately if IDs do not collide, yet will not merge them into one distribution |

Never call a classic histogram a "float histogram sample": it is **multiple float samples across multiple series**. Having float bucket series in an instant vector is completely normal for classic histograms.

~~~mermaid
flowchart TD
    A["Distribution metrics"] --> B["Classic histogram"]
    A --> C["Native histogram"]
    B --> D["Multiple float series<br/>_bucket{le}, _sum, _count"]
    C --> E["Single histogram sample<br/>count, sum, buckets, schema"]
    D --> F["rate each bucket → sum by(service,le)"]
    E --> G["rate each native series → sum by(service)"]
    F --> H["histogram_quantile(0.95, ...)"]
    G --> H
    H --> I["p95 duration by service"]
~~~

## 3. Get the Query Right Before Checking Compatibility

### 3.1. Classic Histogram: Preserve `le`

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

Explanation:

1. `rate()` turns **each bucket's cumulative counter** into observations/second, handling per-instance counter resets.
2. `sum by(service,le)` adds buckets sharing the **same `le` boundary** across instances.
3. `histogram_quantile(0.95, ...)` estimates the quantile from the merged buckets.

For classic histograms, dropping `le` in aggregation strips distribution structure. `rate()` must sit **before `sum()`** so one Pod's increasing counter does not mask another Pod's counter reset.

### 3.2. Native Histogram: No Classic `le` Label

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{
      job="checkout"
    }[5m])
  )
)
~~~

Here each `rate(...)` returns a **histogram sample** holding component growth rates. `sum by(service)` must **reconcile compatible bucket layouts** before adding.

**Never write `sum by(service,le)` on native histograms** out of habit from classic queries; native histograms are not indexed by an `le` label like float bucket series.

### 3.3. Pick Queries Based on Real Data, Not Dashboard Titles

| Data source | Base query | Result |
| --- | --- | --- |
| Classic histogram | `rate(metric_bucket[5m])` | Float vector by `le` |
| Native histogram | `rate(metric[5m])` | Vector of histogram samples |
| Classic merged by service | `sum by(service,le)(rate(metric_bucket[5m]))` | Merged float buckets |
| Native merged by service | `sum by(service)(rate(metric[5m]))` | Merged native histograms, if compatible |
| Classic p95 | `histogram_quantile(0.95, sum by(service,le)(rate(metric_bucket[5m])))` | Estimated float p95 |
| Native p95 | `histogram_quantile(0.95, sum by(service)(rate(metric[5m])))` | Estimated float p95 |

If the exporter does not emit the histogram format your query targets, a syntactically valid query still returns **No data**.

## 4. Differing Classic Buckets: A Dangerous Bug Even When Queries Return Numbers

### 4.1. Example Rollout Altering Bucket Boundaries

Suppose before rollout, Pod A has buckets:

~~~text
# Counts below represent a hypothetical period; time labels omitted for illustration.
Pod A:
le="0.1"      80
le="0.3"      90
le="+Inf"    100
~~~

After rollout, Pod B is configured with different boundaries:

~~~text
Pod B:
le="0.2"      90
le="0.5"      99
le="+Inf"    100
~~~

Each Pod has 100 observations total. Both histograms **individually** are valid, yet their bucket boundaries differ.

If you sum by `le` across the service, you get:

| `le` | Bucket sum at that bound | True service observations ≤ le |
| --- | ---: | --- |
| 0.1 | 80 (from A only) | Unknown because B lacks bucket 0.1 |
| 0.2 | 90 (from B only) | Unknown because A lacks bucket 0.2 |
| 0.3 | 90 (from A only) | Unknown because B lacks bucket 0.3 |
| 0.5 | 99 (from B only) | Unknown because A lacks bucket 0.5 |
| +Inf | 200 (from A and B) | 200 |

The summed sequence across `le` is `80,90,90,99,200`, which **remains non-decreasing**, so `histogram_quantile()` outputs a number **with no monotonicity warning**. Yet buckets below `+Inf` omit subsets of Pods, so the merged distribution **misrepresents the 200 requests**.

**Fundamental difference:** for classic histograms, `sum by(le)` **does not automatically interpolate or realign** instances emitting mismatched bucket lists. Lack of warnings **does not guarantee statistical correctness**.

### 4.2. Checking Bucket Boundary Sets and Contributing Series Counts

List boundaries present for the metric:

~~~promql
count by (service, le) (
  http_request_duration_seconds_bucket{
    job="checkout"
  }
)
~~~

If each Pod should emit **one series per `le` bound**, counts across `le` for the same service should be equal and match the number of Pods exposing the histogram.

However:

- `count by(le)` shows **how many series exist at each boundary**, without directly verifying every Pod shares the same schema.
- A Pod with no traffic yet may not have initialized the histogram.
- A failed scrape or stale sample can temporarily reduce series count.
- Having identical counts across `le` does not guarantee the exact **same set of instances** contributed to each bound.

To inspect deeper, view bucket labels in Table mode:

~~~promql
http_request_duration_seconds_bucket{job="checkout"}
~~~

and group by `instance,le`. Keep `namespace`, `cluster`, and `version` during investigation so differently configured environments are not conflated.

### 4.3. Grouping by Version During Intentional Rollouts

During a canary, if Pods carry a stable `version` label, query separately:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, version, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

This prevents mixing differing boundaries **across versions**. It is valid only when **Pods within the same version** share a uniform bucket configuration.

Once rollout finishes, align all replicas of a service onto the **same classic bucket schema** before computing service-wide p95. Never keep `version` in long-term SLO aggregations when the true goal is a single pooled distribution over all traffic.

## 5. Classic Buckets Must Be Monotonically Non-Decreasing

### 5.1. Mandatory Rule

For each classic histogram sharing all labels except `le`:

~~~text
le="0.1"   80
le="0.3"   96
le="1"     99
le="+Inf" 100
~~~

Buckets must be **non-decreasing** as `le` rises. Equal values across adjacent buckets are valid—meaning zero observations fell between those two bounds.

### 5.2. What Happens If Buckets Are Non-Monotonic?

Suppose `sum(rate(...))` yields:

~~~text
le="0.1"    80
le="0.3"    78
le="1"      99
le="+Inf"  100
~~~

Bucket `le="0.3"` being lower than `le="0.1"` is **impossible** for a cumulative histogram.

In modern Prometheus versions, `histogram_quantile`:

1. Ignores minuscule discrepancies caused by floating-point arithmetic, within a documented relative tolerance around `1e-12` of the sum of adjacent buckets.
2. Otherwise raises subsequent buckets to at least the previous bucket's value to enforce monotonicity.
3. Emits an **info-level annotation** noting the monotonicity fix, such as `input to histogram_quantile needed to be fixed for monotonicity`.

That means **the query still outputs a p95** while silently patching broken inputs. Never treat that as healthy instrumentation; find what corrupted the buckets.

### 5.3. Why Do Invalid Inputs Happen?

- Mixing **differing bucket boundaries** within the same service during poorly controlled aggregation.
- An exporter emitting non-cumulative buckets.
- Recording rules merging wrong labels or metric families.
- Floating-point rounding errors when summing tiny rates.
- An intermediate pipeline rewriting/forwarding metrics without preserving histogram structure.
- Metric relabeling dropping specific buckets without checking completeness.
- `le` labels altered or malformed in encoding.

**Never "fix" p95 by filtering out "ugly" values in Grafana.** Fix the source before tuning presentation.

## 6. Checking Bucket Count, `+Inf`, Zero Observations, and `NaN`

### 6.1. Classic Histogram Structural Requirements

`histogram_quantile(φ, b)` requires a valid classic histogram structure:

- **At least two bucket boundaries**.
- The highest boundary must be `le="+Inf"`.
- Bucket counts must be non-decreasing as `le` grows.
- For valid `φ`, observations must exist to infer a quantile.

If a classic histogram lacks `+Inf` or has only one bucket, `histogram_quantile` can return **`NaN`**, not 0 latency.

With zero observations, the quantile is also `NaN`. When the quantile lands inside `+Inf`, Prometheus returns the **highest finite bound before `+Inf`** under classic histogram rules; that is a capped estimate, not the true maximum duration.

### 6.2. Checking the Top Bucket

~~~promql
# Which label sets have +Inf present?
http_request_duration_seconds_bucket{
  job="checkout",
  le="+Inf"
}
~~~

~~~promql
# How many +Inf series per service?
count by (service) (
  http_request_duration_seconds_bucket{
    job="checkout",
    le="+Inf"
  }
)
~~~

If `+Inf` series counts drop suddenly after a rollout, compare against the count of instances emitting the remaining buckets and `up` status.

### 6.3. Distinguishing `0`, `No data`, and `NaN`

| State | Typical meaning | Action |
| --- | --- | --- |
| p95 is 0 | Calculation evaluated to numeric 0 | Check whether metric genuinely tracks tiny durations or inputs are abnormal |
| p95 is `NaN` | Insufficient/invalid histogram structure or undefined division | Inspect buckets, observations, annotations |
| No series returned | Missing input, unmatched selector, or group dropped due to mix/incompatibility | Step through from source to `sum` |
| p95 spikes sharply | Real latency surge or new bucket config shifted interpolation | Check traffic, versions, and buckets/schemas |
| p95 stays frozen during deploy | Only stale Pod data remains or dashboard reads a stale recording rule | Check contributing Pods/series counts |

A Grafana panel showing "No data" **does not** prove the application is healthy, nor does it mean p95 is 0.

## 7. Native Histograms: Bucket Layouts Reconcile Often, Not Always

### 7.1. Standard Exponential Schemas

Native histograms typically use exponentially spaced buckets. Two native histograms can have **different resolutions** (one schema having finer buckets).

Prometheus can **reconcile** histograms into a compatible layout prior to:

- Binary arithmetic between matched histograms.
- Aggregating multiple histograms via `sum`/`avg`.
- Range functions supporting histograms such as `rate`.

A common outcome is **downscaling resolution** from a finer schema to a coarser compatible one. Consequently, after rolling out a change from dense to coarser buckets, queries **keep working**, yet **p95 precision may drop** because data merged at lower resolution.

### 7.2. Custom Bucket Boundaries (NHCB)

Native histograms can also store **custom bucket boundaries**. This is helpful for preserving legacy bucket marks or custom thresholds.

However, two native histograms with **two different custom boundary lists** generally **cannot merge** the way two standard exponential schemas differing only in resolution can.

When passed together into `sum by(service)` or a binary histogram operation requiring aligned layouts, Prometheus may **drop the affected group's output element** and emit a **warn-level annotation**.

Sharing the "same metric name" or "same `service` label" **does not guarantee bucket compatibility**.

### 7.3. Example: One Group Preserved, One Group Dropped

Suppose:

~~~text
service="checkout":
  Pod a: native histogram custom boundaries [0.1, 0.3, 1.0]
  Pod b: native histogram custom boundaries [0.2, 0.5, 1.0]
  => risk of failing to reconcile

service="payment":
  Pod p1: native histogram standard exponential schema X
  Pod p2: native histogram standard exponential schema Y, compatible via resolution downscale
  => can be summed
~~~

Running:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds[5m])
)
~~~

When checkout's layouts are incompatible, **checkout's histogram can vanish from output** with a warning, while **payment still appears**.

Therefore an HTTP query returning `status="success"` with partial data **does not guarantee every service was included**.

### 7.4. Decision Flowchart

~~~mermaid
flowchart TD
    A["sum by(service)(rate(native_histogram[5m]))"] --> B{"Each range contains histogram samples only?"}
    B -->|"No: same series mixes float/hist"| C["rate drops affected series + warn"]
    B -->|"Yes"| D{"Each service contains histogram samples only?"}
    C --> D
    D -->|"No: same group mixes float + histogram"| E["sum drops affected group + warn"]
    D -->|"Yes"| F{"Can bucket layouts reconcile?"}
    F -->|"Yes"| G["Convert to compatible schema and aggregate"]
    F -->|"No"| H["Drop group result element + warn"]
    G --> I["histogram_quantile computes p95"]
~~~

This simplified diagram pinpoints where data gets dropped; other functions and operators follow their own rules, so do not generalize that every native histogram operation emits identical warnings.

## 8. Mixed Samples Inside a Range: `rate()` Drops the Series

### 8.1. Sample-Type Transition During Rollout

Suppose one time series keeps a fixed label set:

~~~text
http_request_duration_seconds{service="checkout",instance="a"}
~~~

Within a 5-minute window, storage contains:

~~~text
12:00:00  float sample
12:00:15  float sample
12:00:30  native histogram sample
12:00:45  native histogram sample
12:01:00  native histogram sample
~~~

This is a *hypothetical* example of changing instrumentation **on the same metric name and exact label set**. Only certain upgrade paths cause this; classic `_bucket` metrics normally have a distinct name from base native histograms and **do not automatically create a mixed series**.

When running:

~~~promql
rate(http_request_duration_seconds[5m])
~~~

Prometheus detects **both float and histogram samples in the same series range** and **drops that result element**, emitting a **warn-level annotation**.

Related functions apply the same drop rule on mixed ranges:

~~~promql
increase(http_request_duration_seconds[5m])
delta(http_request_duration_seconds[5m])
~~~

Here `rate`/`increase` apply to counters and `delta` applies to gauges. Never use `delta` to "dodge" warnings on counter histograms; mixed data still fails to form a consistent distribution.

### 8.2. Alerts Can Miss Incidents When Ranges Are Dropped

If a rule evaluates:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[5m])
  )
) > 0.5
~~~

and `rate` drops all checkout elements, the comparison has **no checkout samples** to alert on, even if real latency is terrible.

Never replace `No data` with 0 and assume p95 meets the SLO. Monitor **distribution data completeness** alongside latency thresholds.

### 8.3. Windows Straddling the Type Transition

Suppose scrape interval is 15 seconds and you query `rate[5m]`. For a period right after switching types, the 5-minute lookback still includes both floats and histograms, causing the series to drop.

Once older float samples age out of the window, `rate` resumes returning results provided enough valid new histogram samples exist. Exact duration depends on:

- Window `[5m]`, scrape interval, and exact cutover timestamp.
- Number of new histogram samples inside the window.
- Counter resets and schema transitions.
- Whether the backend reads all samples cleanly.

To avoid SLO blind spots, **migrate using a new metric name/schema** or run parallel sources deliberately and switch dashboards/rules once data stabilizes.

## 9. Mixed Samples Inside a `sum()` or `avg()` Group

This differs from mixed-type ranges.

Suppose at evaluation time, `rate(metric[5m])` outputs:

~~~text
service="checkout", instance="a": float value 2.0
service="checkout", instance="b": native histogram sample
service="payment", instance="p": native histogram sample
~~~

If you run:

~~~promql
sum by (service) (
  rate(metric[5m])
)
~~~

the checkout group contains **both a float and a histogram sample**. `sum` cannot add two types into one unified value; it **drops checkout** and emits a **warn-level annotation**. Payment, being consistent, still returns a histogram.

The same applies to `avg` on a group mixing both types. Aggregators like `min`/`max`/`quantile` follow another rule: they process float samples only and ignore native histogram samples with an info-level annotation—they **never** compute a "quantile across histograms."

### 9.1. Distinguishing Three Scenarios

| Operation | Mixed data | Typical behavior |
| --- | --- | --- |
| `rate(metric[5m])` | Float and histogram **within one series' range** | Drops series result; warning |
| `sum by(service)(v)` | Float and histogram **in the same service group** | Drops group result; warning |
| `quantile(0.95,v)` | Instant vector contains histogram samples | Ignores histograms, computes over floats if present; info annotation |
| `max(v)` or `min(v)` | Instant vector contains histogram samples | Ignores histograms, considers floats only; info annotation |
| `histogram_count(v)` | Floats and native histograms in instant vector | Processes native histograms only, ignores floats |
| `histogram_quantile(φ,v)` | Classic buckets and native histograms | Evaluates each histogram separately when identifiable without collisions |
| `avg_over_time(metric[1h])` | Range contains both float and histogram | Drops that element; warning |

**Do not apply one blanket rule** ("mixed samples are always dropped") to every function. Identify the exact operation and **where mixing occurs**.

### 9.2. Binary Operators Can Also Drop Elements

- `+` and `-` between two histogram samples are defined, subject to counter/gauge flavor and bucket reconciliation.
- `*` between a histogram and scalar is defined; `histogram / scalar` is defined when the histogram sits on the **left**.
- Many other float/histogram or histogram/histogram operations are invalid and **drop matched samples**, often with info annotations.
- Comparisons between two histograms support only `==` and `!=`; ordering operators like `>` or `<` do not apply directly.

Never run an invalid arithmetic comparison on histograms and interpret an empty result as passing the SLO.

## 10. Over-Time Compatibility Errors and Counter Resets

### 10.1. One Native Series Changing Schema Between Scrapes

A native histogram series can change schema while retaining identical labels. When running:

~~~promql
rate(http_request_duration_seconds[5m])
~~~

Prometheus must reconcile histogram samples inside the range. When the new schema converts cleanly into a common representation, evaluation proceeds.

If the change leaves two histograms **irreconcilable**, the result element is dropped with a warn-level annotation.

### 10.2. Schema Changes Treated as Resets

For counter histograms, reset detection is subtler than for float counters:

- A bucket count or total observation count decreases.
- A previously populated bucket disappears.
- Zero-bucket width shrinks.
- Schema changes in a way that is **not a compatible resolution downscale**.

PromQL `resets()` helps observe this:

~~~promql
resets(http_request_duration_seconds[1h])
~~~

For native counter histograms, this counts resets detected under histogram semantics. **Switching from float to histogram or vice versa** on the same series also counts as a reset per `resets` rules.

Not every schema change is a reset: **compatible resolution downscaling** may occur without triggering a reset. Inspect `rate()` annotations alongside deployment timelines before concluding.

### 10.3. Separating Resets from Incompatible-Bucket Warnings

| Observation | What may be happening |
| --- | --- |
| `resets()` rises on one Pod | Counter reset from restart or incompatible histogram schema change |
| `rate()` drops series with warning | Mixed float/hist in range or irreconcilable schemas |
| `rate()` returns histograms yet `sum by(service)` drops group | Type conflict within group or incompatible bucket layouts across instances |
| `histogram_quantile()` returns `NaN` | Zero observations, incomplete classic structure, or mathematical edge case |
| p95 shifts after schema downgrade | Resolution and interpolation changed; not necessarily an app regression |

Inspect **which stage** of the expression first loses samples rather than staring only at the final chart.

## 11. Reading Dropped-Result Warnings via the HTTP API

### 11.1. A Successful Query Can Still Carry Warnings

Prometheus HTTP API returns JSON. Alongside `status` and `data`, responses may include:

- `warnings`: warnings about local failures **that did not abort the whole query**.
- `infos`: info-level annotations, such as operators skipping unsupported samples or histograms needing monotonicity repair.

**Illustrative structure**:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "One or more result elements were dropped due to incompatible data"
  ],
  "infos": [
    "Additional information about data or operations"
  ]
}
~~~

These example strings **are not verbatim Prometheus messages**. Real messages vary by version and condition. `warnings`/`infos` are **omitted** when no annotations occur.

**Crucially:** HTTP 200 and `"status":"success"` do not certify every service was evaluated; the API can return **partial success** accompanied by warnings.

### 11.2. Inspecting with `curl` and `jq`

Against Prometheus reachable at `http://127.0.0.1:9090`:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by(service)(rate(http_request_duration_seconds[5m]))' \
  | jq '{
      status: .status,
      warnings: (.warnings // []),
      infos: (.infos // []),
      resultType: .data.resultType,
      resultCount: (.data.result | length)
    }'
~~~

`jq` is an optional JSON CLI tool; if unavailable, use any safe JSON viewer to inspect those fields.

Next check the final quantile calculation:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=histogram_quantile(0.95, sum by(service)(rate(http_request_duration_seconds[5m])))' \
  | jq '{status, warnings: (.warnings // []), infos: (.infos // []), data}'
~~~

In production, use environment-appropriate URLs, auth, and TLS; never use loopback examples if Prometheus sits on another host or container.

### 11.3. Inspecting One Step of a Range Query

Grafana dashboards call `/api/v1/query_range` across many steps. A group may drop **only during steps** overlapping a rollout.

To investigate:

1. Pick a timestamp T where p95 disappeared.
2. Run an **instant query with `time=T`** to pin evaluation time.
3. Read `warnings`/`infos` and `data.result`.
4. Compare T before vs. after rollout.
5. Remember `[5m]` looks back 5 minutes from T, not just at timestamp T alone.

Example:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(http_request_duration_seconds[5m])' \
  --data-urlencode 'time=2026-12-06T02:30:00Z' \
  | jq '{status, warnings: (.warnings // []), infos: (.infos // []), data}'
~~~

The timestamp is an **example mark**; replace with a UTC timestamp inside your retention window where data exists.

### 11.4. Info-Level Messages Matter Too

One case where Prometheus returns a numeric result alongside an info annotation:

~~~text
input to histogram_quantile needed to be fixed for monotonicity
~~~

This indicates classic bucket inputs were non-monotonic and Prometheus adjusted them. It is not a warning that drops series—p95 still renders—yet it calls for auditing data quality.

Never limit quality monitoring to HTTP errors. A query returning HTTP 200 can still silently drop a critical service group.

## 12. Diagnostic Workflow for "Checkout p95 Disappeared"

Work from source to final expression, checking **which series remain**, **what sample types appear**, and **which annotations fire**.

### Step 1 — Check Scrape Status

~~~promql
up{job="checkout"}
~~~

`up=0` means the target is known yet scraping failed. If `up` vanishes entirely, inspect service discovery, relabeling, job name, namespace, Pod, and network/auth permissions.

### Step 2 — Identify the Exact Metric Family

Classic:

~~~promql
http_request_duration_seconds_bucket{job="checkout"}
~~~

Native:

~~~promql
http_request_duration_seconds{job="checkout"}
~~~

Do not rely solely on metric names from documentation; check the exporter and Prometheus Table view. Depending on configuration, an app may emit classic, native, or both under **different names**.

### Step 3 — Run `rate` Per Instance

Native:

~~~promql
rate(http_request_duration_seconds{job="checkout"}[5m])
~~~

If only certain instances vanish here, investigate **in-range data** for those instances before blaming service-wide aggregation.

Classic:

~~~promql
rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
~~~

If one or more buckets vanish, verify completeness and label matchers.

### Step 4 — Check Series Count by Service

For native inputs:

~~~promql
count by (service) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Remember `count()` counts only **elements returned by `rate`**. It **does not prove dropped series never existed**. Cross-check against expected instance/Pod counts and scrape metrics.

### Step 5 — Test `sum` Alone

~~~promql
sum by (service) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

If `rate` succeeds yet checkout disappears at `sum`, suspect **mixed float/hist in the group** or **incompatible native bucket layouts**. Check `warnings`.

For classic, inspect summed buckets:

~~~promql
sum by (service, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
~~~

Even if the query returns numbers, if `le`/instances are heterogeneous, do not trust the distribution.

### Step 6 — Run `histogram_quantile` Last

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

If Step 5 returns a histogram yet p95 is `NaN` or missing, check empty observations, schemas, histogram flavor, and `infos`.

### Step 7 — Correlate with Rollouts

Check recent changes in:

- Client library or metrics SDK versions.
- Classic bucket boundaries and native histogram schema settings.
- Metric labels and target relabeling.
- Native histogram flags or classic-to-native transitions.
- Restarts and counter resets.
- Whether the rate window straddles a sample-type transition.

### Step 8 — Verify Each Service Individually

If checkout vanishes while payment keeps p95, never report "all good" just because the API succeeded. Against an **expected service inventory**, flag every service required to report p95 that returned nothing.

## 13. Alerting When Distribution Results Go Missing

### 13.1. Latency Alerts Do Not Cover Missing Data

A standard alert:

~~~yaml
groups:
  - name: http-latency
    interval: 30s
    rules:
      - alert: HighCheckoutP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by(service) (
              rate(http_request_duration_seconds{
                job="checkout"
              }[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 duration for {{ $labels.service }} > 500 ms"
~~~

If checkout is dropped **before the comparison**, this alert lacks a checkout element to fire on. **Absence of a latency alert** does not prove latency is below threshold.

### 13.2. Mandatory p95 Presence Alert for a Specific Service

~~~yaml
groups:
  - name: checkout-histogram-presence
    interval: 1m
    rules:
      - alert: CheckoutP95Missing
        expr: |
          absent(
            histogram_quantile(
              0.95,
              sum by(service) (
                rate(http_request_duration_seconds{
                  job="checkout",
                  service="checkout"
                }[5m])
              )
            )
          )
        for: 5m
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "Missing p95 histogram result for checkout"
          description: "Inspect HTTP API warnings/infos, rate, sum, and scrape data."
~~~

This condition detects when **zero p95 samples remain** matching the expression; it does not pinpoint incompatible buckets as the specific cause. It can also fire **before an application's first recorded request** or if the histogram is uninstrumented.

### 13.3. Multiple Services: Using Inventory to Find Missing Groups

Suppose the system deliberately exports an inventory metric:

~~~text
service_latency_slo_expected{service="checkout"} 1
service_latency_slo_expected{service="payment"} 1
service_latency_slo_expected{service="search"} 1
~~~

This is a **hypothetical metric**, not built into Prometheus. For native histograms:

~~~promql
service_latency_slo_expected == 1
unless on(service)
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

This keeps services **expected to have p95** that **lack a matching p95 sample**.

Notes:

- If p95 exists as a **`NaN` sample**, `unless` **does not treat it as missing**; check `NaN` and histogram health separately.
- If the inventory metric itself vanishes, this rule cannot detect missing targets.
- A service with zero traffic yet may not emit histograms; decide grace periods and minimum-traffic policies explicitly.
- To scope by `cluster`/`namespace`, carry those labels on both inventory and p95 queries and join via `on(cluster,namespace,service)`.

### 13.4. Do Not Confuse Warnings with Rule Evaluation Errors

Distinguish two classes of problems:

1. **Query succeeds with warnings/infos**, returning fewer elements: the alert rule evaluates cleanly yet **blindly omits an important service**.
2. **Query hard-fails** (parse/execution error, timeout): rule evaluation fails; monitor rule-engine health separately.

Never rely solely on `promtool check rules` to prove p95 outputs are valid. It validates rule syntax and structure, not live data types, bucket compatibility, or API warnings.

## 14. Classic → Native Migration: Never Paper Over Gaps by Mixing Types

### 14.1. Recommended Strategy

In a safe migration:

1. Verify which apps and backends support native histograms; check **exact versions** of Prometheus, Micrometer/clients, and remote storage.
2. Inventory metric names, labels, units, classic buckets, and native schemas in use.
3. In canary, emit in parallel or use **distinct metric names** to validate both methods without mixing sample types inside one series.
4. Build **separate** classic and native p95 queries; watch traffic, missing instances, and warnings.
5. Compare estimates recognizing precision depends on bucket bounds and resolution—never demand exact equality between classic and native p95.
6. Cut over dashboards and rules cleanly with explicit transition windows and rollback plans.
7. Merge native histograms only when schemas/types match or Prometheus confirms clean reconciliation.
8. Clean up legacy metric families and recording rules post-migration to avoid ambiguous dual sources.

### 14.2. Never Combine Classic Float Buckets with Native Histogram Samples via `sum`

Sample-type invalid example:

~~~promql
sum by(service) (
  rate(http_request_duration_seconds_bucket[5m])
  or
  rate(http_request_duration_seconds[5m])
)
~~~

The classic branch produces **float series with `le`**, while the native branch produces **histogram samples**. After `or`, `sum by(service)` can encounter a group mixing both types, **dropping the group** with a warning.

Moreover, `or` performs **label-based presence fallback** rather than converting classic bucket counts into native histogram samples. Never call this a valid data migration.

### 14.3. Query Classic and Native Separately with Their Proper Formulas

Classic:

~~~promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Native:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Then inspect quality and coverage and **pick one authoritative source per rollout phase**. Never add or average two p95 values from both sources into a "combined p95."

### 14.4. `histogram_quantile()` Accepts Mixed Inputs Yet Does Not Pool Them

Prometheus documentation allows `histogram_quantile(φ, b)` to accept both **classic bucket float samples** and **native histogram samples** in the same instant vector provided histogram identifiers do not collide.

That means **the function can evaluate each histogram independently**, not that `sum` somehow merged requests across both models.

If you need one unified service p95 during a mixed rollout, standardize on **one distribution format** or a verified histogram conversion pipeline rather than stitching things together with `or`/`sum`.

## 15. Common Pitfalls

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Checkout p95 vanishes after rollout while payment stays | Group dropped due to schema/mixed samples | Read API warnings; check `rate` and `sum` separately |
| HTTP API `status=success` yet results are missing | Local group error did not fail whole query | Check `warnings`, `infos`, and expected groups |
| `rate(native[5m])` drops one Pod | Range contains float + histogram | Check cutover timestamp and sample types |
| `sum by(service)` drops service despite `rate` succeeding | Mixed float/hist or incompatible native layouts | Inspect per-instance types/schemas and warnings |
| Classic p95 still outputs a number yet looks wrong | Differing bucket layouts skewed sum, or exporter bug | Check `le` lists and sources per bucket |
| Classic p95 emits monotonicity info | Bucket sums drop at larger bounds | Inspect schemas, relabeling, and exposition |
| Classic p95 returns `NaN` | Zero observations, missing `+Inf`, or <2 buckets | Check counts/buckets and traffic |
| Native p95 shifts after resolution downgrade | Data reconciled to coarser schema | Compare resolution/layout against SLO |
| `quantile(0.95,native_metric)` empty | `quantile` aggregator ignores histogram samples | Use `histogram_quantile` |
| `avg_over_time(native[1h])` drops output | Range mixes float and histogram | Check warnings and transition window |
| `resets(native[1h])` increases | Process restart or incompatible schema change | Check rollouts and counter resets |
| `histogram_count(...)` empty on floats | Function handles native histogram samples only | Use `_count` for classic |
| `sum(rate(...))` query slow | Many buckets/series or high label cardinality | Drop dynamic labels, narrow scope, add recording rules |
| `sum by(service)` on classic buckets | Dropped `le`, breaking distribution structure | Keep `le` and pass to `histogram_quantile` |
| Grafana renders `No data` as 0 | Panel fallback masks missing telemetry | Add missing-data alerts and explicit labels |
| p95 alert silent when data drops | No sample left to evaluate `> threshold` | Add separate presence/SLO-coverage alerts |
| Computing p95 from Summary quantiles with `avg` | Local quantiles cannot merge via mean | Switch to histograms and merge distributions |
| `le="+Inf"` present yet other bounds missing | Metric relabel drop or exporter schema change | Compare series count per `le` and source |
| Same-named native histograms fail to sum | Differing custom bucket boundaries | Align schemas or use verified conversion |

## 16. Practice Exercises with Answers

### Exercise 1 — Identifying Classic Histogram Sample Types

Given:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 80
http_request_duration_seconds_bucket{le="0.3"} 95
http_request_duration_seconds_bucket{le="+Inf"} 100
~~~

Are these three native histogram samples or three float samples?

**Answer:** These are **three float samples across three separate series** belonging to a classic histogram. The `le` label identifies each bucket's upper bound.

### Exercise 2 — Missing `+Inf`

Only `le=0.1` and `le=0.3` exist, with no `+Inf`. What can `histogram_quantile(0.95,...)` return?

**Answer:** `NaN`, because the classic histogram lacks the mandatory `+Inf` bucket. Never interpret `NaN` as 0 p95.

### Exercise 3 — Differing Classic Buckets Yet Numeric Output

Pod A has bounds 0.1,0.3,+Inf; Pod B has 0.2,0.5,+Inf. `sum by(service,le)` yields a non-decreasing sequence. Can you claim pooled p95 is accurate?

**Answer:** **No.** Different Pods contribute to different `le` bounds; the summed sequence can remain monotonic without representing a valid unified distribution over all requests.

### Exercise 4 — Reconcilable Native Schemas

Two Pods use standard exponential histograms at different yet compatible resolutions. What does `sum by(service)` do?

**Answer:** It downscales to a shared resolution and sums them. Quantiles remain estimates, and accuracy may be lower than the finer original schema.

### Exercise 5 — Incompatible Custom Buckets

Two Pods use NHCB with differing irreconcilable custom boundaries. In `sum by(service)`, what happens to that service?

**Answer:** The service's output element may be **dropped** with a warn-level annotation, while other services in the same query still return results.

### Exercise 6 — Float/Histogram in the Same Range

`latency_distribution` on one instance transitions from float to native histogram inside `[5m]`. How does `rate(latency_distribution[5m])` handle it?

**Answer:** It drops the mixed-type result element and emits a warn-level annotation rather than computing rates across incompatible representations.

### Exercise 7 — Float and Histogram on Different Instances

`rate(latency_distribution[5m])` returns a float for instance a and a histogram for b. Will `sum by(service)` return checkout?

**Answer:** A group containing both sample types is invalid for `sum`; that group is dropped with a warning. Standardize the source and sample type.

### Exercise 8 — Spotting a Monotonicity Bug

Bucket counts by `le`: 80, 78, 99, 100. What is abnormal and what should you do?

**Answer:** 78 is less than 80 even though `le` increased. `histogram_quantile` may clamp the bucket and emit a monotonicity info annotation. Investigate exporter, schema, and aggregation rather than hiding the annotation.

### Exercise 9 — Reading HTTP API Warnings

The API returns:

~~~json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []},
  "warnings": ["example warning"]
}
~~~

Can you conclude the query worked cleanly just because status is success?

**Answer:** No. A query can succeed partially while dropping elements due to data issues. Read warnings, compare expected series counts, and test layer by layer.

### Exercise 10 — p95 Alerts and Missing Data

Rule `histogram_quantile(...) > 0.5` stops firing after a rollout. Can you conclude p95 is under 0.5 seconds?

**Answer:** No. If inputs were dropped, the expression produces no samples and cannot fire. Monitor missing p95, target coverage, and HTTP API warnings.

### Exercise 11 — Never Mix Classic and Native via `sum`

Why shouldn't you use:

~~~promql
sum by(service) (
  rate(http_request_duration_seconds_bucket[5m])
  or rate(http_request_duration_seconds[5m])
)
~~~

to combine classic and native?

**Answer:** The classic branch outputs float buckets while the native branch outputs histogram samples. A group holding both types gets dropped; `or` does not convert bucket formats, and `sum` drops `le`. Query each representation with its proper path or use a verified conversion pipeline.

### Exercise 12 — Counter Resets on Schema Changes

`resets(native_histogram[1h])` spikes right at deployment. Does that prove histogram buckets are incompatible across Pods?

**Answer:** Not directly. `resets` measures resets **within each individual series over time**. To verify compatibility **across Pods**, inspect `sum by(service)`, warnings, and each Pod's histogram schema.

## 17. Safe Rollout Checklist

- [ ] Distinguish classic histogram float buckets from native histogram samples.
- [ ] Verify exact metric name, job, service, unit, sample type, and bucket schema.
- [ ] For classic histograms, run `rate()` before `sum()` and **preserve `le`**.
- [ ] All instances merged in a classic histogram use the **exact same bucket boundaries**.
- [ ] At least two buckets exist, including the `+Inf` top bucket.
- [ ] Check monotonicity and info annotations when `histogram_quantile` repairs inputs.
- [ ] For native histograms, verify schemas reconcile cleanly when aggregating.
- [ ] Never assume differing custom bucket layouts can merge.
- [ ] Distinguish **mixed float/hist in one range** from **mixed float/hist in one aggregation group**.
- [ ] Know `rate`/`increase` drop mixed-range elements with a warning.
- [ ] Know `sum`/`avg` drop mixed-type groups with a warning.
- [ ] Never apply `quantile` directly to native histogram samples to measure latency.
- [ ] Check `resets()` and instrumentation/schema transition timestamps.
- [ ] Read both `warnings` and `infos` from the Prometheus HTTP API.
- [ ] Never treat `status=success`/HTTP 200 as proof that every service has complete data.
- [ ] Monitor coverage of expected services or targets reporting valid p95.
- [ ] Maintain separate missing/no-data alerts alongside latency-threshold alerts.
- [ ] Never convert `No data` or `NaN` into 0 latency in Grafana.
- [ ] During canary rollouts, compare bucket boundaries/schemas across versions.
- [ ] Migrate classic→native with an explicit migration plan without mixing sample types.
- [ ] Manage bucket count, label cardinality, query cost, and remote storage compatibility.
- [ ] Debug layer by layer: scrape → raw metric → rate → sum → quantile → alert.
- [ ] Use `promtool check rules` for syntax and live API queries for data semantics.
- [ ] Keep a rollback option ready if a histogram update drops SLO series.

**Key takeaway:** A distribution query can output wrong numbers while succeeding, or **silently drop one service** while the HTTP API still reports success. Classic histograms require uniform bucket boundaries and valid cumulative counts; native histograms require reconcilable layouts; and `rate` and `sum` must never arbitrarily mix float and native samples. For reliable alerting, monitor **input data quality, `warnings/infos`, expected group counts, and p95 itself**, rather than staring only at a Grafana curve or HTTP status.

## References

- [Prometheus — Querying basics: float/histogram samples and bucket-layout reconciliation](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions: histogram_quantile, histogram_fraction, rate, increase, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Query operators: sum/avg, arithmetic, and sample-type annotations](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — HTTP API: warnings, infos, query, and query_range](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
