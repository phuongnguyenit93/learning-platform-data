# rate to calculate the average rate of increase of a counter and handle resets

In Prometheus, a Counter typically records the **total number of events since the process started**, such as total HTTP requests, processing errors, bytes transmitted, or completed tasks. A Counter value is useful for accumulating events, but **does not directly answer the question "how many events are occurring per second?"**. To calculate the per-second average rate from Counter samples over time and handle situations where a process restart resets the value back to an initial level, PromQL provides the **rate()** function.

This lesson belongs to the **PromQL Functions** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module. The knowledge directly connects scraping, time-series data in TSDB, label design, PromQL, Grafana, recording/alerting rules, and query performance. The content moves from intuitive calculation to how Prometheus adjusts for **Counter resets**, extrapolates at window boundaries, handles missing data, and compares with **increase()**, **irate()**, and **delta()**.

**After this lesson, you will be able to:**

- Write **rate(counter_metric[5m])** correctly and explain the unit of the result.
- Identify a Counter reset, understand the limitations of reset compensation, and observe resets using **resets()**.
- Read rate charts when scrapes miss samples, intervals drift, or an exporter stops providing metrics.
- Write aggregations across multiple instances properly: **sum(rate(...))**, rather than calculating rate after summing Counters.
- Use rate with Counters and classic/native Histograms; avoid misapplying it to Gauges or mixed metrics.
- Build recording rules, alerting rules, Grafana dashboards, and practical verification exercises.

## 1. How do a Counter and the "rate of increase" question differ?

### 1.1. A Counter is a cumulative total, not a rate

Suppose a service exposes:

~~~text
# HELP checkout_requests_total Total requests handled by checkout
# TYPE checkout_requests_total counter
checkout_requests_total{job="checkout",instance="checkout-1:8080",method="GET"} 1200
~~~

The value **1200** represents the number of occurrences recorded by the Counter since the Counter started (or since the most recent reset). **It does not mean 1200 requests/second**. If on the next scrape the value becomes 1230, 30 additional requests may have been recorded between the two timestamps, but you need to know the **actual time interval** between the samples to derive the rate.

With two samples:

| Timestamp | Counter | Observed increase | Time interval |
|---|---:|---:|---:|
| 12:00:00 | 1,200 | – | – |
| 12:01:00 | 1,260 | 60 | 60 seconds |

Intuitive average rate:

\[
\text{rate/second} = \frac{1260-1200}{60} = 1 \text{ request/second}
\]

If during the following minute the Counter increases by 180, the average rate in that interval is **3 requests/second**, not "the latest Counter value divided by 60". A Counter is a cumulative total, whereas **rate** measures the increase over time.

### 1.2. PromQL syntax

~~~promql
rate(checkout_requests_total{job="checkout"}[5m])
~~~

Reading from the inside out:

1. **checkout_requests_total**: name of the Counter to calculate.
2. **{job="checkout"}**: selects the series with the matching job label.
3. **[5m]**: selects the samples within the 5-minute window immediately preceding the evaluation timestamp.
4. **rate(...)**: calculates the **per-second average rate of increase** for each Counter series in the window, with reset handling and extrapolation.

The result is an **instant vector** containing one float rate value for each matching series (for standard Counters). Hypothetical example:

~~~text
{job="checkout",instance="checkout-1:8080",method="GET"}  1.4
{job="checkout",instance="checkout-2:8080",method="GET"}  0.9
~~~

This means the two instances have average rates of approximately **1.4 and 0.9 requests/second** respectively over the 5-minute window, **not 1.4 or 0.9 total requests**.

### 1.3. Unit of the result

If the Counter is:

| Counter Metric | What does the Counter measure? | Unit returned by rate |
|---|---|---|
| **http_requests_total** | Number of HTTP requests | requests/second |
| **errors_total** | Number of errors | errors/second |
| **network_transmit_bytes_total** | Total bytes transmitted | bytes/second |
| **processed_jobs_total** | Number of jobs processed | jobs/second |
| **http_request_duration_seconds_count** | Number of duration observations | observations/second |
| **http_request_duration_seconds_sum** | Total duration seconds observed, when observations are non-negative | duration seconds/second |

**rate() does not automatically change the unit in the metric name**; the input Counter name still typically has a **_total** suffix, while the output is just the expression value. When creating a recording rule, name it to reflect the rate and window, for example **job:http_requests:rate5m**, so readers do not confuse it with a cumulative total.

### 1.4. Distinguishing from querying the current value or using a Gauge

~~~promql
checkout_requests_total{job="checkout"}
~~~

returns the current cumulative total of the Counter, useful for observing raw values but not for interpreting as a request rate.

~~~promql
rate(checkout_requests_total{job="checkout"}[5m])
~~~

returns the per-second average rate.

A Gauge such as:

~~~text
checkout_active_connections{instance="checkout-1:8080"} 17
~~~

measures the **number of open connections at a point in time**. Using **rate(checkout_active_connections[5m])** treats every decrease as a Counter reset, usually producing meaningless results. If you want the average connection level over time, use:

~~~promql
avg_over_time(checkout_active_connections[5m])
~~~

If you truly want the signed rate of change of a Gauge, see **deriv()** or **delta()** depending on the purpose; do not simply substitute rate().

## 2. How does rate() process a sequence of samples?

### 2.1. Three core conceptual steps

For a float Counter, rate can be understood through three operations:

1. **Retrieve samples within [5m]** for each time series chosen by the selector.
2. **Detect Counter decreases between consecutive samples**, treating them as resets and adjusting the increase.
3. **Estimate the per-second rate**, including extrapolation at window boundaries to compensate when scrapes do not align exactly with both ends of the window, or when some samples are missed.

~~~mermaid
flowchart LR
  S["Selector: requests_total{job=checkout}[5m]"] --> V["Range vector data per series"]
  V --> R["Detect Counter resets"]
  R --> E["Extrapolate window boundaries"]
  E --> RATE["Average rate of increase / second"]
  RATE --> A["Grafana, recording rules, alerts"]
~~~

This is a conceptual model; **do not try to re-implement rate by subtracting the first sample from the last sample and dividing by time** when you need to reproduce Prometheus results accurately. Extrapolation heuristics, reset logic, and histogram edge cases can make the result differ from manual calculation.

### 2.2. Example of a steadily increasing Counter with no reset

Suppose samples are evenly spaced every 60 seconds:

| Timestamp | checkout_requests_total |
|---|---:|
| 12:00 | 100 |
| 12:01 | 160 |
| 12:02 | 220 |
| 12:03 | 280 |
| 12:04 | 340 |
| 12:05 | 400 |

Between 12:00 and 12:05, the Counter increases by:

~~~text
400 - 100 = 300 requests
300 / 300 seconds = 1 request/second
~~~

If the samples cover the observation interval exactly, the intuitive rate is **1 request/second**. With PromQL:

~~~promql
rate(checkout_requests_total[5m])
~~~

the result is typically approximately **1** when the Counter increases steadily and scrapes occur on schedule.

**Important note:** a PromQL range selector has an **open** start boundary and a **closed** end boundary. If evaluated at exactly **12:05**, the window **(12:00, 12:05]** may **not include the sample at exactly 12:00**. The function uses the samples actually present in the window and extrapolates according to Prometheus rules. Therefore, the six-point table here is for intuitive illustration, **not a guarantee that every specific query will include all six points**.

### 2.3. Sliding windows when graphing

When Grafana executes a range query for the expression:

~~~promql
rate(checkout_requests_total[5m])
~~~

at each evaluation timestamp **t**, Prometheus inspects the samples in the **5 minutes preceding t**. For example, 12:05 inspects the window around 12:00–12:05, and 12:06 inspects around 12:01–12:06. The result is a graph line showing average rates over **sliding windows**, not an instantaneous request rate measured at a single second.

Longer windows make the rate line **smoother but slower to react to spikes**. Shorter windows react quickly but are more prone to noise or lacking enough samples when scrapes are slow or interrupted.

## 3. Counter reset: what happens when a process restarts?

### 3.1. A sequence of values with a reset

Normally a Counter only increases, except when the process restarts or undergoes a **valid reset**. Suppose the data is:

| Timestamp | Counter | Interpretation |
|---|---:|---|
| 12:00 | 120 | Running |
| 12:01 | 130 | +10 |
| 12:02 | 140 | +10 |
| 12:03 | 3 | Process reset; 3 events after reset |
| 12:04 | 13 | +10 |
| 12:05 | 23 | +10 |

If you subtract the first sample from the last sample:

~~~text
23 - 120 = -97
~~~

the result is **negative**, which does not mean the system processed negative 97 requests. This is a common mistake when using **delta()** or writing manual subtraction on a Counter.

**rate() detects the segment 140 → 3 as a decrease and adjusts for it**. Using intuitive calculation across the observed intervals:

~~~text
120 -> 130: +10
130 -> 140: +10
140 ->   3: reset; assuming post-reset starts from 0, add +3
  3 ->  13: +10
 13 ->  23: +10
Adjusted observed total increase: 43
~~~

The span between the first and last samples is **300 seconds**, so the intuitive rate is approximately:

~~~text
43 / 300 ≈ 0.1433 requests/second
~~~

**43 and 0.1433 illustrate the increase across the listed samples.** The actual **rate()** result on a given evaluation window also depends on which samples actually fall inside the range selector, the evaluation timestamp, and boundary extrapolation. Do not treat the illustrative table as an exact prediction for every query timestamp.

### 3.2. What does Prometheus know and not know during a reset?

For a float Counter, when a sample **decreases compared to the previous sample**, rate treats it as a reset. Typically, the model assumes the new Counter started at 0 and increased to the post-reset value.

However, Prometheus **cannot see events missed between two scrapes**. If a process increments by 10 and then resets between two scrapes, without a sample capturing that increase of 10 before the reset, rate **cannot accurately reconstruct those events**. Reset adjustment is a useful estimate, **not a recovery of unmeasured history**.

A trickier case: the Counter resets and increases rapidly to a value **higher** than the old sample before the next scrape. Because no decrease is observed, Prometheus may **fail to detect the reset** from the float sample sequence. Therefore, an appropriate scrape interval should be used alongside metrics like **process_start_time_seconds** or restart telemetry for investigation.

### 3.3. Tool to find resets: resets()

~~~promql
resets(checkout_requests_total{job="checkout"}[1h])
~~~

**resets()** counts how many times the Counter **decreased between observed samples** within one hour. In the example sequence, with one 140 → 3 transition inside the window, one reset is observed. If the process resets multiple times between two scrapes without intermediate samples, resets() will not know the full count either.

To find Counter instances that experienced resets:

~~~promql
resets(checkout_requests_total{job="checkout"}[1h]) > 0
~~~

Remember that **resets() for a float Counter** relies on value decreases; it **does not directly prove the cause was a pod crash**. Values can drop due to instrumentation bugs, a collector changing data sources, exporter restarts, or label/series identity errors. Correlate with restart events, logs, and process metrics.

### 3.4. When resets happen multiple times, do not rely on subtracting two samples

~~~promql
checkout_requests_total
~~~

is the cumulative value since the most recent reset, which may be small right after a restart.

~~~promql
rate(checkout_requests_total[5m])
~~~

uses multiple samples in the window and the reset-adjustment mechanism.

~~~promql
increase(checkout_requests_total[5m])
~~~

gives the **estimated** increase over 5 minutes, also handling resets. Do not use:

~~~promql
checkout_requests_total - checkout_requests_total offset 5m
~~~

as a substitute for rate/increase when the metric can reset. Simple subtraction has no Counter reset handling and also differs in lookup/staleness behavior.

### 3.5. Not every value decrease is a real Counter reset

If a metric is declared as a Counter but decreases because:

- It queries an external data source whose counting scope changed.
- An exporter switched to another instance while keeping the **same label set**.
- A cache lost counts or overwrote them incorrectly.
- Multiple Counters were merged in instrumentation while dropping distinguishing labels.
- A **Gauge** was misread and named with the **_total** suffix.

PromQL may treat that decrease as a reset and produce a **rate that does not reflect actual traffic**. The rate function cannot fix poor metric design. Ensuring a **Counter increases monotonically over a series' lifetime, except for valid resets**, remains the responsibility of instrumentation and label design.

## 4. How rate differs from simple division at window boundaries

### 4.1. Scrapes do not always align with query timestamps

Suppose you ask for the rate **over 5 minutes** from 12:00 to 12:05, while the observed first and last samples sit at:

~~~text
12:00:15    Counter = 1,000
...
12:04:45    Counter = 1,090
~~~

The observed total increase between the two samples is **90**, over **270 seconds** between them. The intuitive rate between samples is **90 / 270 ≈ 0.333 requests/second**.

Prometheus **extrapolates** the rate toward both boundaries of the window if the samples have suitable spacing. Thus, you may see a rate equivalent to **~0.333 requests/second** and **increase(...[5m]) ≈ 100**, rather than simply 90 requests. This **does not mean Prometheus actually observed 100 events**: it is an estimate based on the samples in the window.

### 4.2. Why can increase return a decimal for an integer Counter?

A Counter counting requests normally increments only by integers. However:

~~~promql
increase(checkout_requests_total[5m])
~~~

may return **42.7** instead of 42 or 43 because it uses the **rate extrapolated across the window length**. This is normal by design; do not treat fractional results as evidence of a broken Counter.

**Semantically:**

~~~promql
increase(checkout_requests_total[5m])
~~~

is equivalent to computing the per-second average rate and multiplying by **300 seconds** for a 5-minute window. When writing recording rules, Prometheus recommends storing **rate** in per-second units so downstream expressions can reuse it consistently.

### 4.3. Missing scrapes and extrapolation limits

Scrapes can be delayed or missed due to:

- Network timeouts, unresponsive exporter.
- Prometheus overload or exceeded scrape deadline.
- Target rollout/restart, service discovery changes.
- Exporter returning malformed data or exceeding **sample_limit**/**body_size_limit**.
- Pod/instance disappearing, making the old series stale.

rate() can compensate for some timing jitter or missed samples through extrapolation, but **cannot synthesize completely absent data**. If a window lacks enough valid samples, a series will not yield a reliable rate or will be omitted from the output.

Do not treat **rate=0** and **no rate result** as the same thing. A value of 0 can mean the Counter did not increment during a period with valid samples; an empty vector can mean the metric is absent, scrapes are failing, the selector is wrong, samples are missing, or data is stale.

### 4.4. Minimum of two samples and window quality

For a standard float Counter, rate() requires at least **two suitable samples** in the window to estimate a trend. A 15-second window when the scrape interval is also 15 seconds may fail to capture two samples due to the **(start, end]** interval, jitter, and missed scrapes.

When aiming for a stable rate calculation:

- Choose a window long enough relative to **scrape_interval**.
- Leave buffer for scrape jitter and delayed scrapes.
- Balance fast responsiveness against noise levels.
- Check actual sample counts, **up**, and **scrape_duration_seconds** when queries return empty.
- Do not blindly expand windows to several hours if an alert must detect incidents within minutes.

A common practical heuristic is a window of at least around **4 times the scrape interval** when load and requirements permit; this is a **rule of thumb**, not a strict requirement of the function. With a 15-second interval, 1–5 minute windows are much more likely to contain enough samples than [15s]; with a 60-second interval, [1m] is usually too short.

### 4.5. Grafana $__rate_interval

In Grafana's Prometheus datasource, **$__rate_interval** is a helper variable that chooses a rate window based on the scrape interval and query resolution. Example:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
~~~

**$__rate_interval is not pure PromQL syntax** and should not be pasted verbatim into the Prometheus expression browser without Grafana interpolation. While convenient for dashboards, you should still verify the scrape interval, query step, display time range, and missing series when resolution changes.

For alerting and recording rules evaluated directly in Prometheus, choose an explicit window (such as [5m]) suited to your SLO and evaluation requirements; do not depend on Grafana template variables.

## 5. Always calculate rate before aggregating multiple Counter series

An application often has multiple replicas or classification labels. You may want the total request rate of the entire service. **The correct order is to calculate rate for each Counter series first, then sum the rates.** Reversing the order can mask a reset or make a restart appear as a huge traffic spike.

### 5.1. Right and wrong expressions

**Correct:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Each Counter by instance, method, route, and code has its rate calculated independently and is then summed, preserving the **job** label.

**Conceptually wrong:**

~~~promql
rate(
  (sum by (job) (http_requests_total{job="checkout"}))[5m:]
)
~~~

This example uses a subquery to illustrate the idea of **summing Counters first and taking rate afterward**. Even though the subquery syntax can be valid, summing Counters by job no longer preserves individual per-instance resets. **Do not use this formula for total request rate**.

Also note that writing:

~~~promql
rate(sum(http_requests_total)[5m])
~~~

is not normally valid syntax to turn an instant aggregation result into a range vector: the range selector **[5m]** applies to a vector selector, whereas a subquery uses **[5m:]** syntax when evaluating an expression over time. However, using a subquery does not fix the semantic bug of **summing before rate**.

### 5.2. Proof with two replicas

Suppose A and B are running together, and A restarts between samples:

| Timestamp | Counter A | Counter B | Raw Counter sum A+B |
|---|---:|---:|---:|
| t0 | 100 | 200 | 300 |
| t1 | 110 | 220 | 330 |
| t2 | 0 *(A resets)* | 240 | 240 |
| t3 | 10 | 260 | 270 |

**Calculating each Counter properly:**

- A: increases 100→110 (+10); resets to 0 then increases to 10 (+10); adjusted observed total increase is about **20**.
- B: increases 200→260 (**+60**).
- Reasonable total increase across the timestamps: **80**.

**If raw Counters are summed first:** the summed sequence is **300, 330, 240, 270**. The drop 330→240 is mistaken for a **reset of the summed Counter**, so reset compensation may wrongly add that drop as if a new Counter started from 0. Under a simple reset-adjustment model:

~~~text
Fake increase = 270 - 300 + 330 = 300
Correct increase after per-series rate ≈ 80
~~~

300 is far larger than the actual observed increase. These numbers illustrate the error of **losing reset identity during aggregation**; actual PromQL results also involve window extrapolation. The conclusion stands: **rate first, aggregate second**.

### 5.3. Common aggregation patterns

**Total requests/second across all of checkout:**

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**By service, keeping important labels:**

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

**By HTTP route and method:**

~~~promql
sum by (route, method) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**By instance to check for hot spots:**

~~~promql
sum by (instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Common thread: **rate** is applied individually to each counter series before **sum by(...)**. After aggregation, labels not listed in **by(...)** are dropped from the output; this is intentional for aggregation, not modifying source labels in TSDB.

### 5.4. Group by meaningful labels, avoid double-counting

Two HA Prometheus servers may scrape the same target. If a dashboard queries a centralized backend that does not deduplicate HA data, the expression:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

can **double-count** actual traffic. The rate function handles Counter resets per series, **not recognizing that two replica series are measuring the same workload**. You must use backend/query-layer deduplication or intentional source selection.

Conversely, if two series represent **two instances serving different traffic**, you usually must sum both. Do not blindly strip instance/replica labels before ingestion, as doing so can cause collisions or lose reset distinction.

### 5.5. When metadata changes between scrapes

If a label like **pod**, **instance**, **route**, or **deployment** changes, Prometheus treats it as **a new series**. rate does not stitch together the history of two series with different labelsets just because a human considers them "the same service".

During a rollout, an old series can become stale while a new series does not yet have two samples for rate. Total service rate may dip or show a brief gap even though real traffic has not dropped. Choose stable labels appropriately, use a long enough window, and cross-check target counts and scrape success when interpreting dashboards.

## 6. Comparing rate(), increase(), irate(), delta(), and deriv()

These functions look similar but answer different questions. Choosing the wrong one can cause Grafana or alerting to misreport.

| Function | Appropriate input | Primary output | Reset? | When to use |
|---|---|---|---|---|
| **rate(counter[5m])** | Range vector of a Counter | Average **increase/second** | Adjusted | Request/error/byte throughput, alerting |
| **increase(counter[5m])** | Range vector of a Counter | **Estimated total increase** over 5 minutes | Adjusted | "How many requests in the window?" |
| **irate(counter[5m])** | Range vector of a Counter | Per-second rate based on **last two samples** | Adjusted between the two samples | Rapidly fluctuating graphs |
| **delta(gauge[5m])** | Range vector of a Gauge | Signed change over the window | Not Counter-based | How much did a Gauge increase/decrease |
| **deriv(gauge[5m])** | Range vector of a Gauge | Approximate linear slope per second | Not Counter-based | How is a Gauge trending up/down |
| **resets(counter[1h])** | Range vector of a Counter | Number of observed resets | Detects | Diagnosing restarts/instrumentation |

### 6.1. rate vs increase

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

returns the rate in **requests/second**.

~~~promql
increase(http_requests_total{job="checkout"}[5m])
~~~

returns the **requests increase over 5 minutes** (estimated, may be fractional).

In the PromQL model:

~~~text
increase(counter[5m]) ≈ rate(counter[5m]) × 300 seconds
~~~

This is the official semantic relationship of the functions, not a claim that it counts every individual event exactly when missed scrapes and extrapolation occur.

**Using rate for recording rules** is usually more flexible: results stay in a standard per-second unit without forcing every consumer to use one fixed window for totals. Use increase when reporting estimated growth over a specific period.

### 6.2. rate vs irate

~~~promql
rate(http_requests_total[5m])
~~~

uses suitable samples over 5 minutes, so it is usually smoother and suitable for alerting.

~~~promql
irate(http_requests_total[5m])
~~~

uses only **the last two points** in the window to calculate a rate very close to the present. It can be sensitive to brief traffic bursts, jitter, and spikes.

**Do not use irate as the default function for alerts with a long `for` clause**. Short-term fluctuations in irate can cause the alert condition to flap above and below the threshold and reset the **for** timer. Prometheus recommends **rate** for alerting and slowly changing Counters.

When aggregating:

~~~promql
sum by (job) (irate(http_requests_total[5m]))
~~~

you must still do **irate first, sum second**; reset detection must happen on each individual Counter series.

### 6.3. rate vs delta

~~~promql
delta(checkout_active_connections[5m])
~~~

shows the signed change in the Gauge connection count over the interval, extrapolated according to delta's mechanism. If connections drop from 30 to 20, the result can be negative; that is not a reset, but a decrease in current state.

~~~promql
rate(checkout_active_connections[5m])
~~~

is not the appropriate function: Gauges are meant to decrease, and rate may treat decreases as Counter resets. Inspect the metric type and exporter HELP/TYPE metadata.

### 6.4. Infrequently changing Counters and short windows

For a Counter that rarely increments, such as **database_failover_total** incrementing only on failovers:

~~~promql
rate(database_failover_total[1m])
~~~

usually returns 0 (when enough samples exist with no events), and may show only a small spike after an event. Using **increase(...[1h])** or comparing against an appropriate threshold can be clearer for checking "did a failover occur within an hour".

Do not assume rate goes negative if a Counter does not increase; for a valid Counter with proper reset handling, the per-second increase estimate is non-negative. If rate yields an abnormal or unreasonably large value, check resets, labels, and instrumentation sources.

## 7. Writing rate for application metrics

### 7.1. Request rate from a Counter

Suppose an application instruments a Counter:

~~~text
http_requests_total{
  job="checkout",
  service="checkout-api",
  instance="checkout-1:8080",
  route="/cart",
  method="GET",
  status_class="2xx"
} 18330
~~~

Calculate total requests/second:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Traffic by route:

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Traffic by method:

~~~promql
sum by (service, method) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

If a query returns no series, verify the actual metric name, **job** label, target status, and time range. A chart value of **0 req/s** must be distinguished from **no data**.

### 7.2. Error rate and error ratio

If the **status_class** label has value 5xx:

~~~promql
sum(
  rate(http_requests_total{job="checkout",status_class="5xx"}[5m])
)
~~~

returns total **5xx errors per second**.

To get the **percentage of 5xx errors across all requests**:

~~~promql
100 *
sum(rate(http_requests_total{job="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

Distinguish clearly:

- **Error rate** in English can refer to **errors/second** or **error ratio %**, depending on context. State **error throughput** and **error ratio** explicitly to avoid confusion.
- The numerator and denominator must measure the **same request population**; status_class="5xx" must be a subset of total http_requests_total, not pulled from a different job/region.
- If total requests/second is **0**, division can yield **NaN** or an unsuitable value. Do not assume the error ratio is 0% when there are no requests or metrics are missing.
- If multiple HA replicas are queried through a shared backend, deduplicate before aggregating to avoid double-counting.

By route:

~~~promql
100 *
sum by (route) (
  rate(http_requests_total{job="checkout",status_class="5xx"}[5m])
)
/
sum by (route) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

The result is the percentage error ratio **by route** if the route label is consistent on both sides. For routes without any 5xx series, the numerator may be **absent** rather than automatically returning 0; in that case the division output may omit that route. Check **zero-filling** logic or complete Counter initialization instead of assuming a default 0 error ratio.

### 7.3. Byte/second throughput

~~~promql
sum by (instance) (
  rate(process_network_transmit_bytes_total[5m])
)
~~~

This is an example **if the actual exporter provides a process_network_transmit_bytes_total Counter**. Metric names vary across exporters and environments; verify first. If the Counter measures **bytes**, rate returns **bytes/second**.

A more common example with node_exporter is:

~~~promql
sum by (instance) (
  rate(node_network_transmit_bytes_total{device!="lo"}[5m])
)
~~~

When using node_exporter, confirm the allowed list of interfaces and avoid double-counting virtual/bridge/bond interfaces. Do not use a generic query and claim it accurately represents physical network traffic on every system.

### 7.4. Reset rate by service

~~~promql
sum by (job) (
  resets(http_requests_total{job="checkout"}[1h])
)
~~~

This query sums the **number of observed resets across Counter series**; a single restart can cause **many Counter series to reset together**, so the sum of resets across series **does not equal the number of process restarts**. Use it to investigate instability, but do not treat it directly as a pod crash count.

To observe resets per instance, choose a stable representative Counter and use:

~~~promql
resets(http_requests_total{job="checkout",route="/cart"}[1h])
~~~

Even so, with multiple status/method labels, one instance still has multiple series; determine the appropriate label set before reporting.

## 8. rate() with classic Histograms, Summaries, and native Histograms

Besides plain Counters, Histograms and Summaries emit count/sum components usable with rate. However, you must understand **sample types and units** before combining them.

### 8.1. Classic Histogram: buckets are cumulative Counters

Suppose a service exposes a classic latency histogram:

~~~text
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="0.1"} 100
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="0.3"} 230
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="1"} 270
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="+Inf"} 275
http_request_duration_seconds_sum{job="checkout",route="/cart"} 36.4
http_request_duration_seconds_count{job="checkout",route="/cart"} 275
~~~

This is **one illustrative snapshot** of classic histogram components. Each distinct **le** label value is a Counter series. Buckets are **cumulative**: bucket le="0.3" already includes requests ≤0.1 seconds. Total _count equals the +Inf bucket under valid data conditions.

Request rate per second by bucket:

~~~promql
rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
~~~

With classic histograms, **rate() operates on each float Counter bucket**. When aggregating across multiple instances, keep **le**:

~~~promql
sum by (route, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
~~~

**Do not drop le before passing into histogram_quantile()** because le is the bucket boundary label required to determine the distribution.

### 8.2. Calculating p95 latency from a classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
~~~

Order of operations:

1. **rate(_bucket[5m])** calculates the rate of increase for each Counter bucket individually.
2. **sum by (route, le)** merges corresponding buckets across instances, preserving histogram structure.
3. **histogram_quantile(0.95, ...)** estimates p95 from the buckets.

p95 is an **estimate** dependent on bucket boundaries, not a measurement exact to the millisecond. If buckets are too sparse around an SLO threshold, quantile error can be significant. Some histogram setups also include method/status labels, so decide the grouping dimensions carefully.

**Wrong:**

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

This expression drops the **le** label, removing the classic histogram structure needed to derive the quantile. Also never apply **histogram_quantile(0.95, rate(_sum[5m]))**: _sum does not contain a distribution.

### 8.3. Calculating mean latency using rate of _sum and _count

When duration observations are **non-negative**, total duration and observation count are Counter-like series:

~~~promql
sum by (route) (
  rate(http_request_duration_seconds_sum{job="checkout"}[5m])
)
/
sum by (route) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
~~~

Units:

~~~text
(rate of _sum):   duration seconds / wall-clock second
(rate of _count): requests / wall-clock second

(rate _sum) / (rate _count) = duration seconds / request
~~~

For example, if total request duration increases by ~24 seconds over 5 minutes and _count increases by ~120 requests, mean latency is roughly **24/120 = 0.2 seconds/request**. This is the **mean**, not p95 or p99.

**Warning on negative observations:** if a classic Histogram/Summary can observe **negative values**, **_sum** can decrease even without a process reset. Using **rate(_sum)** can then mistake a normal decrease for a reset and miscalculate. For HTTP latency (non-negative), this risk does not occur if instrumented properly; for quantities like temperatures that can be negative or signed deltas, choose a different instrumentation approach or follow Prometheus guidance.

### 8.4. Summary: rate works on _sum/_count; do not aggregate client quantiles directly

A Summary may expose:

~~~text
rpc_duration_seconds_sum{job="api",instance="api-1"} 240.0
rpc_duration_seconds_count{job="api",instance="api-1"} 800
rpc_duration_seconds{job="api",instance="api-1",quantile="0.95"} 0.71
~~~

**rate(_sum)** and **rate(_count)** can be used to calculate mean latency if observations are non-negative. However, **quantile="0.95"** series are **client-computed quantile estimates**, not monotonically increasing Counters. Do not use:

~~~promql
rate(rpc_duration_seconds{quantile="0.95"}[5m])
~~~

to compute "p95 requests/second". Also do not take **avg(per-replica p95)** as cluster-wide p95, because quantiles **cannot be validly aggregated by averaging**. For cluster-wide p95, design a Histogram whose buckets or native histogram samples can be aggregated where supported.

### 8.5. Native Histogram: rate on histogram samples

Native histograms differ from classic histograms by storing buckets inside **one logical histogram sample**, without necessarily emitting separate **_bucket** float series.

For example, if a native histogram Counter is named:

~~~promql
http_request_duration_seconds{job="checkout"}
~~~

then:

~~~promql
rate(http_request_duration_seconds{job="checkout"}[5m])
~~~

produces an **instant vector of rate-computed histogram samples** (not just a single float/second). The result can be aggregated further by job/route:

~~~promql
sum by (route) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Computing p95 for a native Histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

**le** is unnecessary because the native histogram stores bucket structure inside the sample. These expressions require Prometheus versions, instrumentation, and remote backends/query layers with appropriate native histogram support.

### 8.6. Native histogram_count and histogram_sum

Rate of observations/second:

~~~promql
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Rate of total duration/second:

~~~promql
histogram_sum(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Mean duration:

~~~promql
histogram_sum(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
/
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Or use:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

If a cluster-wide mean is needed, aggregate the rated histograms or sum both sum/count components **before dividing** so you do not incorrectly average replicas with unequal traffic volumes.

### 8.7. Warning when mixing float and native histogram samples in one window

If the same series contains **both float samples and native histogram samples** within a window—for example during an instrumentation/schema upgrade across versions—**rate() may drop the series from the output and emit a warning-level annotation** according to Prometheus documentation. This is different from a normal Counter reset.

When a query unexpectedly loses data after changing metric types, inspect query API/UI annotations, Prometheus version, and backend support instead of tweaking regexes or assuming the series vanished from TSDB.

Native histogram reset detection also examines **buckets, count, and schema/bucket resolution**, not just a single float decrease. Do not apply the float Counter "next sample smaller than previous sample" rule to describe all native histogram reset behavior.

## 9. Using rate in recording rules, alerting rules, and Grafana

### 9.1. Recording rule for throughput

A recording rule helps reuse expensive or complex PromQL expressions:

~~~yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

Once loaded successfully, you can query:

~~~promql
job:http_requests:rate5m{job="checkout"}
~~~

The recorded metric is a **Gauge-like time series representing per-second rate**, not a Counter that can be fed back into **rate()** like the original request Counter. It describes the rate computed over a 5-minute window on the rule evaluation schedule; storing these values incurs additional series/TSDB cost.

**The recording rule name** here follows a concise convention and can be adapted to your organization's naming standards. Never give a **_total** suffix to a result that is already a rate.

### 9.2. Error ratio alert based on rate

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum(rate(http_requests_total{
              job="checkout",
              status_class="5xx"
            }[5m]))
            /
            sum(rate(http_requests_total{job="checkout"}[5m]))
          ) > 0.05
          and
          sum(rate(http_requests_total{job="checkout"}[5m])) > 1
        for: 10m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout 5xx ratio exceeds 5% with sufficient traffic"
          description: "Check scrape health, labels, and actual error rate before rolling back."
~~~

Interpretation:

- **0.05** is a **5%** ratio, not errors/second.
- The **> 1 req/s** traffic condition prevents alerting on a single error during very low traffic (illustrative threshold; choose per SLO).
- **for: 10m** requires the expression to remain true across evaluations for the specified duration.
- If the numerator is absent because there are no 5xx series or source metrics are missing, the division may return no elements; design series initialization, controlled zero-filling, and **scrape health** alerts to avoid **silently failing to alert**.

Because this is an alert example over measured data, consider **sample counts, scrape interval, time window**, and Prometheus computation capacity before applying it to production.

### 9.3. Alert on abnormal request rate spikes

~~~yaml
groups:
  - name: checkout-throughput-alerts
    rules:
      - alert: CheckoutUnexpectedTrafficSpike
        expr: |
          sum(rate(http_requests_total{job="checkout"}[5m])) > 500
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout request throughput above 500 req/s"
~~~

The **500 req/s** threshold is illustrative. High-traffic alerts should be based on actual capacity, seasonal patterns, and load limits. A rate spike can stem from a **mis-instrumented Counter reset**, **HA double-counting**, or **label/target count drift**, so do not conclude every spike is a DDoS or real traffic without verifying.

### 9.4. Grafana: dashboards differ from alerting

In Grafana, a **Requests per second** panel might use:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[$__rate_interval])
)
~~~

The advantage is that **$__rate_interval** aligns better with scrape interval and dashboard resolution. In Prometheus recording/alerting rules, however, use explicit windows like **[5m]** or **[10m]** according to desired sensitivity.

Do not set **Min step**/query resolution so small that each window has too few samples, causing the rate graph to disappear or become noisy. If multiple instances have different scrape intervals, check datasource settings and Grafana's automatic rate interval calculation rules.

### 9.5. Configure independent missing-data alerts

A throughput or error ratio alert may not fire when **metrics are missing**, even if the application is experiencing an outage. Add independent scrape alerting:

~~~promql
up{job="checkout"} == 0
~~~

And if you need to monitor a metric that must always be present:

~~~promql
absent_over_time(http_requests_total{job="checkout"}[10m])
~~~

**absent_over_time** in the second example checks for complete absence of samples across the selector within the window; **it does not indicate which target disappeared** if other targets remain. To monitor individual targets, you need an inventory and an appropriate alert strategy. Do not use it as a replacement for checking target discovery or `up`.

## 10. Rate windows, scrape intervals, and false positive alerts

### 10.1. Relationship between window and scrape interval

| Scrape interval | Example window | Expected scrapes in window | Meaning |
|---|---|---:|---|
| 15 seconds | **[15s]** | about 1 | Usually lacks 2 samples for rate |
| 15 seconds | **[1m]** | about 4 | Usable with stable scrapes, still sensitive to jitter |
| 15 seconds | **[5m]** | about 20 | Usually more stable for alerts |
| 30 seconds | **[1m]** | about 2 | Easily misses samples due to boundary drift/timeouts |
| 30 seconds | **[5m]** | about 10 | Provides more headroom |
| 60 seconds | **[5m]** | about 5 | Can suffice for rate; check scrape consistency |

"Expected scrapes" is an **approximation** in a sliding window and does not guarantee every scrape succeeds or lands inside the range selector. When scrapes are slow or irregular, even a 5-minute window can lack samples.

### 10.2. Windows that are too short

For a low-churn Counter:

~~~promql
rate(queue_failed_jobs_total[30s])
~~~

with scrape_interval=30s, many evaluations contain only one sample or lack sufficient observation span. The query may return an empty vector and the dashboard will display "no data".

If switched to:

~~~promql
rate(queue_failed_jobs_total[5m])
~~~

it uses more samples, though alerts may react more slowly. There is no single "best" window for every system: choose based on SLO, scrape frequency, sample count, and Counter behavior.

### 10.3. Windows that are too long

~~~promql
rate(http_requests_total[1h])
~~~

is smoother than a 1-minute rate, but a 3-minute error burst can be diluted in a one-hour average. For alerts required to detect faults within 5–10 minutes, a 1-hour window may be too slow. Also do not pick an overly long window just to "hide spikes"; it can mask noteworthy incidents.

### 10.4. Does a quiet Counter return 0 or no data?

- When a Counter **already has a series and two valid samples** and does not increment within the window, rate can equal **0**.
- If the Counter **has not yet created a series** (e.g., the library only initializes the labelset upon an event), the selector returns empty, not 0.
- When a target has **up=0** or the series is stale, rate may lack data or change value while older samples remain in the window.

For critical metrics, pre-initialize finite labelsets to 0 in the application where appropriate, monitor **up**, and define alert logic around data availability. Do not blindly apply **or vector(0)** if it masks scrape failures.

### 10.5. Windows with resets near boundaries

When a process restarts near the start or end of a window, some samples before or after the reset may be missing or outside the range. The rate is extrapolated from whatever remains, so it can fluctuate, especially with a large scrape_interval.

If a rate spike coincides with a restart:

1. Check **resets(counter[window])**.
2. Check **process_start_time_seconds** if available.
3. Compare **instance**, **pod**, **job**, and **environment** labels before and after.
4. Verify each Counter truly increases monotonically over a series' lifetime.
5. Correlate application logs/traces and ingress traffic before concluding there was a real surge.

## 11. Runbook: empty, negative, oversized rate, or mismatch with raw data

When a dashboard or alert shows an unusual request rate, do not immediately patch the expression with an arbitrary multiplier/divisor. Identify **metric type → series selector → sample count in window → reset → aggregation → datasource**.

### 11.1. Symptom and cause table

| Symptom | Possible cause | How to check |
|---|---|---|
| **rate(metric[5m])** empty | No Counter series, wrong selector, fewer than two valid samples | Check metric selector, **count_over_time**, Targets UI |
| **rate=0** despite traffic | Counter not instrumented for event, traffic hitting another instance, wrong labels | Compare Counter values per instance, logs, ingress traffic |
| Rate spikes on restart | Counter/label collision, sum before rate, or exporter switched source | **resets()**, source labels, query before/after aggregation |
| Unusually high rate while **up=1** | Buggy Counter or multiple sources summed / HA double-count | Compare per-instance/replica against actual source |
| **increase(...)** returns decimal | Window boundary extrapolation | Can be normal behavior; check the window |
| Rate always empty with **[15s]** | scrape_interval 15s, fewer than two samples due to open start bound | Increase window appropriately and check scrape jitter |
| Rate differs from **(last-first)/300** | Reset, off-boundary scrapes, extrapolation, stale series | Read actual sample timestamps |
| **rate(gauge[5m])** looks huge | Gauge decrease interpreted as Counter reset | Use **delta/deriv/avg_over_time** for Gauges |
| Many individual rate series | Not yet aggregated for use case | **sum by(...) (rate(...))** while checking cardinality/HA |
| Rate lost after switching metric to native Histogram | Mixed float/hist in one window or unsupported backend | Query annotations, client/backend versions |
| Histogram p95 empty/NaN | Missing **le** bucket, sparse data, wrong schema/buckets | Check _bucket, +Inf, sum by (le), histogram type |
| Error ratio missing series despite no errors | 5xx numerator series never initialized | Check Counter initialization / controlled zero-filling |
| Rate dips after rollout | New series lack enough samples, old series stale | Check jobs/instances and target rollout |
| Local vs remote mismatch | Relabeling/external labels, HA dedup, remote write lag | Compare datasources, replica labels, and remote queue |

### 11.2. Step 1 — inspect the raw Counter

~~~promql
http_requests_total{job="checkout"}
~~~

Verify the exact label set, instance count, and latest values. For a valid Counter, a series **does not decrease within the same lifecycle**, except on reset. If **status_class**, **route**, or **instance** changes, that is a different series; do not mix their timelines.

Next run:

~~~promql
up{job="checkout"}
~~~

**up=0** indicates the most recent scrape failed, not necessarily that the application stopped serving requests. Check **Status → Targets** and Last Error for HTTP errors, timeouts, network issues, parse errors, or scrape limits.

### 11.3. Step 2 — check sample count in range

~~~promql
count_over_time(
  http_requests_total{job="checkout"}[5m]
)
~~~

For a float Counter, this shows how many samples were observed in the 5-minute window for each series. If a series has only one sample, rate lacks enough data to compute. If scrape_interval=60s and window=[1m], missing samples is a likely scenario.

Do not use **count_over_time** as total requests: it counts **scraped samples**, not events recorded by the Counter.

### 11.4. Step 3 — detect resets

~~~promql
resets(http_requests_total{job="checkout"}[30m])
~~~

Series with results >0 experienced observed Counter decreases within 30 minutes. If a rate spike coincides with a reset, check whether the expression performs **sum before rate**.

To pinpoint the instance:

~~~promql
resets(http_requests_total{job="checkout"}[30m]) > 0
~~~

Do not take **sum(resets(...))** as the actual number of pod restarts if a process exposes hundreds of series, because each series may report a reset when the process restarts. If you need actual restart counts, use an appropriate restart metric or event.

### 11.5. Step 4 — compare per-series rate before aggregating

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

Compare rates by instance, method, and route. If only one series is abnormal, inspect that series' instrumentation. Only after understanding the components should you use:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

If you query **sum(rate(...))** straight away, a faulty instance or HA double-counting can be hidden inside the total.

### 11.6. Step 5 — check whether the query mixes HA sources

If the query hits a centralized backend holding two Prometheus replicas, check:

- Labels identifying **cluster/replica** in backend data.
- Whether **HA dedup** is properly enabled at query/ingest time.
- Whether the two Prometheus instances scrape the same targets or shard them.
- Results from each replica individually versus the merged result.
- Whether un-deduplicated summation is double-counting traffic.

**rate() only handles resets within each individual Counter series; it does not automatically resolve duplicate HA sources.**

### 11.7. Step 6 — verify after fixing

1. Raw Counters have stable labels and appropriate increasing values.
2. Per-series rate queries have enough samples and no instrumentation-induced spikes.
3. Service-wide total rate is computed with **sum(rate(...))**.
4. Windows match scrape intervals, and dashboards and alerts are aligned consistently.
5. No unintended data loss from metric relabeling or label changes.
6. Verify alerts and recording rules continue producing output; do not treat absence as proof of rate=0.
7. Document root cause, update instrumentation design, and verify post-rollout.

## 12. Exercises: computing rate, detecting resets, and avoiding invalid aggregation

### 12.1. Exercise A — manual calculation from a Counter without resets

An exporter returns two samples:

| Timestamp | counter |
|---|---:|
| 10:00 | 1,000 |
| 10:02 | 1,240 |

**Question:** what is the average events/second between the two timestamps?

**Answer:**

~~~text
Increase = 1,240 - 1,000 = 240
Duration = 2 minutes = 120 seconds
Rate between timestamps = 240 / 120 = 2 events/second
~~~

This is a manual calculation over the interval **between two samples**, not including PromQL window boundary extrapolation heuristics.

### 12.2. Exercise B — Counter reset between samples

| Timestamp | counter |
|---|---:|
| t0 | 50 |
| t1 | 70 |
| t2 | 5 *(reset)* |
| t3 | 25 |

**Question:** what is the estimated observed increase across the four samples, assuming a reset from 0?

**Answer:**

~~~text
t0 -> t1: 70 - 50 = 20
t1 -> t2: reset, add post-reset value 5
t2 -> t3: 25 - 5 = 20

Adjusted observed total increase = 20 + 5 + 20 = 45
~~~

Subtracting **25 - 50 = -25** is wrong for a Counter with a reset. The figure **45** still cannot recover events that occurred between sample t1 and the reset if no sample recorded them.

### 12.3. Exercise C — choosing an appropriate window

A service is scraped every **30 seconds**. Three proposals exist:

~~~promql
rate(http_requests_total[30s])
~~~

~~~promql
rate(http_requests_total[2m])
~~~

~~~promql
rate(http_requests_total[5m])
~~~

**Answer:**

- **[30s]** often lacks two samples because the window equals the scrape interval.
- **[2m]** contains about four expected scrapes and can work when scrapes are stable.
- **[5m]** contains about ten expected scrapes, typically smoother but slower to react to traffic changes.

Choose after checking latency and alerting requirements; **there is no default window right for all services**.

### 12.4. Exercise D — two replicas, one reset

| Timestamp | Counter A | Counter B |
|---|---:|---:|
| t0 | 100 | 200 |
| t1 | 110 | 220 |
| t2 | 0 | 240 |
| t3 | 10 | 260 |

**Question:** what is the observed increase per Counter? Why not sum first?

**Answer:**

~~~text
Counter A: +10, reset to 0, +10 = 20
Counter B: +20 +20 +20 = 60
Reasonable total increase = 80
~~~

If the summed Counter sequence is computed first, you get 300, 330, 240, 270; the drop 330→240 **is interpreted as a reset of the sum**, which under a simple calculation model can yield a bogus increase of ~300 instead of 80. Therefore:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

is the correct structure.

### 12.5. Exercise E — error ratio query

A service receives 1,000 requests in 5 minutes, including 40 HTTP 5xx responses. Assume steady Counter scrapes and no missing data. The error ratio is:

~~~text
40 / 1000 = 0.04 = 4%
~~~

**Illustrative PromQL query:**

~~~promql
100 *
sum(rate(http_requests_total{job="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

**Question:** if the numerator is absent because the 5xx series is not instrumented when errors are 0, does the result default to 0%?

**Answer:** No. The vector may be empty; you need proper metric initialization, deliberate missing-data handling, and scrape status checks. Do not blindly use **or vector(0)** to mask all missing-data scenarios.

### 12.6. Exercise F — identifying Counter vs Gauge

Given the metrics:

- **http_requests_total**
- **active_connections**
- **queue_processed_jobs_total**
- **memory_working_set_bytes**
- **http_request_duration_seconds_bucket**
- **process_start_time_seconds**

**Question:** which metrics should be considered for rate?

**Answer:**

- **http_requests_total:** Counter → **rate** is appropriate.
- **queue_processed_jobs_total:** Counter → **rate** is appropriate.
- **http_request_duration_seconds_bucket:** Counter bucket of a classic Histogram → **rate** is appropriate.
- **active_connections:** Gauge → do not use rate to measure connection level; use directly or with avg_over_time.
- **memory_working_set_bytes:** Gauge → use directly/avg_over_time, not rate.
- **process_start_time_seconds:** Gauge timestamp → do not use rate as if it were a Counter.

Do not determine metric type solely by name suffix; inspect HELP/TYPE and instrumentation semantics. A metric ending in _total can still be poorly designed.

### 12.7. Optional lab: instrument a Counter and restart it

On a lab machine with Python's **prometheus_client** installed, the following illustrative code can be used to observe a Counter and resets. **Do not run on production servers** and do not modify files outside the scope of this lesson workflow; the example is solely for learners to practice in an isolated lab.

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "lab_requests_total",
    "Total simulated requests for rate demo",
    ["route"],
)

port = int(os.environ.get("LAB_METRICS_PORT", "8000"))
metric = REQUESTS.labels(route="/checkout")

start_http_server(port, addr="127.0.0.1")
print(f"Lab metrics at http://127.0.0.1:{port}/metrics")

while True:
    metric.inc()
    time.sleep(1)
~~~

A Prometheus instance running on the **same machine** can scrape:

~~~yaml
global:
  scrape_interval: 5s

scrape_configs:
  - job_name: counter-rate-lab
    static_configs:
      - targets:
          - 127.0.0.1:8000
~~~

With Docker or a separate host, **127.0.0.1** refers to its own network namespace; replace with the appropriate hostname/port and network policy. The sample binds to loopback to minimize exposing an endpoint externally in the lab.

**Steps:**

1. Start the lab process; verify **/metrics** exposes the **lab_requests_total** Counter.
2. Run PromQL:

   ~~~promql
   lab_requests_total{route="/checkout"}
   ~~~

3. After several scrape cycles, run:

   ~~~promql
   rate(lab_requests_total{route="/checkout"}[1m])
   ~~~

4. Expect a rate near **1 request/second** while the loop is steady; do not expect exactly 1 at every timestamp.
5. Stop the lab process and start it again to trigger a Counter reset. Once enough samples around the restart exist, check:

   ~~~promql
   resets(lab_requests_total{route="/checkout"}[5m])
   ~~~

6. Compare the dropping raw Counter line against **rate**, which does not produce a naive negative rate due to the reset, within observed scrape/data limits.
7. Experiment with changing scrape interval and rate window; observe when a too-short window lacks enough samples.
8. Stop the lab and ensure no probe/metrics endpoint is left exposed unintentionally.

**Experimental limitations:** restarting may miss one or more scrapes, labels may change after restart, and the reset timestamp may not fall inside the query window. Do not be surprised if resets() temporarily returns 0 or empty when no sample pair captures a Counter decrease inside the window.

### 12.8. Extension exercise: Histogram mean and p95

Given a classic Histogram **http_request_duration_seconds** with a **route** label, write:

**Mean latency by route:**

~~~promql
sum by (route) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (route) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

**p95 latency by route:**

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

These expressions assume non-negative duration observations and valid bucket boundaries in the classic histogram. **Explanation:** mean uses total duration divided by total observations, while p95 uses the bucket distribution; they are not two ways of computing the same quantity.

## 13. Checklist and summary

### 13.1. Checklist for verifying a rate query

Before using rate in Grafana, recording rules, or alerting rules:

- [ ] Does the input metric truly have monotonically increasing **Counter** semantics except for resets?
- [ ] Have you scoped job, environment, route, status, and instance accurately?
- [ ] Does the **[5m]** or chosen window contain enough samples relative to scrape interval?
- [ ] Have you checked for missing data, scrape failures, staleness, and newly initialized Counters?
- [ ] Is **rate applied before sum/aggregation** for each Counter series?
- [ ] Are detected resets real or caused by instrumentation making the Counter drop artificially?
- [ ] Have you avoided double-counting data from two HA Prometheus servers?
- [ ] Have you checked mean vs p95, classic vs native Histogram, and retained the **le** label where required?
- [ ] Do the error ratio numerator and denominator measure the same traffic population?
- [ ] Are there separate alerts for **up=0** and data absence when critical metrics disappear?
- [ ] Does the recording rule name reflect **rate/second**, rather than a Counter _total name?
- [ ] If a query spikes, have you broken down per-instance rates and checked **resets()**?
- [ ] If using Grafana **$__rate_interval**, do you understand it is a Grafana-interpolated variable?
- [ ] Have you verified query cost, series count, and repeatedly evaluated rules?

### 13.2. Key takeaways

- **rate(v range-vector)** calculates the **per-second average rate of increase** of a Counter over the samples in the window.
- **Counter resets** typically appear as a drop in count; rate compensates for resets based on observed data, though it cannot recover events completely lost between scrapes.
- **rate() extrapolates to interval boundaries**, so **increase()** can return fractional numbers and differ from subtracting two raw samples.
- **At least two samples are needed** for float Counter rate; windows that are too short easily return empty or noisy results.
- **Calculate rate before sum** so resets are handled per individual series; summing raw Counters first can create artificial spikes.
- **rate fits Counters**, not Gauges. Use increase when you want total increase across a window; irate for rapid fluctuations; delta/deriv for Gauges.
- **Classic Histograms**: rate each _bucket and sum by **le** to compute quantiles; compute mean via rate(_sum) / rate(_count) when observations are non-negative.
- **Native Histograms**: rate can return histogram samples, combined with histogram_count/histogram_sum/histogram_quantile for compatible data types.
- **rate=0 is not the same as no data**; observe **up**, targets, and present samples.
- **Alerting and SLOs** must use consistent numerators and denominators, accounting for low traffic and missing series.

### 13.3. References

1. [Prometheus – Query functions: rate, increase, irate, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/): definitions of rate, resets, extrapolation, when to use irate, and rate for histograms.
2. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vectors, selectors, lookback/staleness, and evaluation timestamps.
3. [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum, sum by, binary expressions, and vector matching.
4. [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): mean, quantiles, buckets, and _sum limitations with negative observations.
5. [Prometheus – Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): reset detection, bucket schemas, and how histogram functions process data.
6. [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): defining and operating recording rules.
7. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr conditions, for, labels, and annotations.
8. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): meaning of up, scrape_duration_seconds, and scrape metrics.
9. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): Counter naming, labels, and cardinality.
10. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention, and ingestion effects.
11. [Grafana – $__rate_interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): meaning of the rate interval variable when querying in Grafana.

**Scope:** This lesson focuses on **rate() for Counters and reset handling**, extending to proper use of results in recording/alerting rules, Histograms, and dashboards. It does not replace dedicated documentation on metric design, HA deduplication, or all PromQL operators.
