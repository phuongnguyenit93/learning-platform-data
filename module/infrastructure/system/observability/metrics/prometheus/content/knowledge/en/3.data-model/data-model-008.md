# Sparse Data, Nonexistent Series, and Zero Values in Prometheus

## 1. Why Must We Distinguish “0” from “No Data”?

In the **Data Model** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, a key principle determining monitoring reliability is: **a value of 0 is an actual measurement; finding no time series is a state of missing information**. Both cases can produce nearly identical charts if a dashboard fills in values automatically, yet their operational meanings and incident responses differ completely.

For example, the checkout service has metric `checkout_payment_failures_total`:

```text
checkout_payment_failures_total{service="checkout",reason="timeout"} 0
```

A value of `0` proves the exporter exposed a Counter for the `reason="timeout"` group and has recorded zero timeout errors since the Counter was initialized/reset. Conversely, if **that metric line is absent**, you do not know whether that error class has never occurred, the application did not initialize the series, the instrumentation library broke, a label changed, or Prometheus failed to collect it.

Treating “no data” as “0” can skew error ratios, mask pipeline failures, turn a critical alert into a false green state, and mislead operators using Grafana.

After this lesson, you will be able to:

1. Distinguish samples with value **0**, **uninitialized** series, **discontinued** series, **sparse** data, and special values like **NaN**.
2. Predict instant/range query outputs when a metric has never appeared or stopped appearing.
3. Use `absent`, `absent_over_time`, `count_over_time`, `present_over_time`, and `up` in the right context.
4. Know when to initialize metrics to 0 in instrumentation and when not to backfill 0.
5. Design recording/alerting rules, dashboards, and runbooks that separate “no events” from “unobservable”.

## 2. Data Model: Series Identity and Samples

Prometheus stores samples as **timestamp + value** under a time series identity defined by **metric name + complete label set**. Example:

```text
# Same series identity, three samples at three different timestamps
t=00s  http_requests_total{service="checkout",code="500"} 0
t=15s  http_requests_total{service="checkout",code="500"} 0
t=30s  http_requests_total{service="checkout",code="500"} 2
```

Samples at `t=00s` and `t=15s` genuinely carry value 0. They are **not ignored** just for being zero. If at `t=45s` the exporter stops emitting this series, that is a different situation: the series may stop updating and become **stale** in current queries, while historical samples remain retained per storage policy.

### Easily Confused States

| State | Real Value Sample Exists? | Meaning | Example |
| --- | --- | --- | --- |
| **Value 0** | Yes, value = `0` | Measurement confirms the quantity equals 0 per metric definition | Pending job count = 0 |
| **Series never existed** | No | No event yet, labeled child not initialized, no target, or metric not instrumented | Counter for `reason="timeout"` not yet created |
| **Series existed previously, then stopped** | Yes in history; possibly no in current | Series dropped from exposition, labels changed, or target vanished | A queue deleted, a Pod replaced |
| **Sparse data** | Few samples or widely spaced samples | Gaps from scrape cadence, sampling, intermittent app emission, or missing data | Event-based Gauge only present while object exists |
| **Scrape error** | App metrics may be missing; `up=0` for tracked target | Prometheus failed to fetch samples from target on that scrape | Timeout, HTTP error, TLS, or DNS |
| **NaN / +Inf / -Inf** | Can be special float values in supported contexts | Non-finite numeric value, **distinct** from 0 and completely distinct from missing series | `0/0` evaluates to NaN |

**No sample is neither a 0 sample nor NaN.** In PromQL, most expressions evaluated over an empty instant vector still return an **empty vector**; they do not automatically synthesize a 0-valued sample.

Specifically, a label never having had a given value does not mean the series exists with value 0. The two selectors below may return different numbers of series:

```promql
checkout_payment_failures_total{reason="timeout"}
checkout_payment_failures_total{reason="declined"}
```

Suppose the exporter has only created the `declined` series so far; the `timeout` selector returns nothing, even if business-wise zero timeouts have occurred.

## 3. Timeline Illustration

A target `checkout:8080` is scraped every 15 seconds. For Gauge metric `checkout_queue_depth`:

| Time | `/metrics` Source | Scrape | `up` | Application Metric Query |
| --- | --- | --- | --- | --- |
| 10:00:00 | `checkout_queue_depth 0` | Succeeded | `1` | Has sample with value 0 |
| 10:00:15 | `checkout_queue_depth 0` | Succeeded | `1` | Has sample with value 0 |
| 10:00:30 | `checkout_queue_depth 12` | Succeeded | `1` | Has sample with value 12 |
| 10:00:45 | Line `checkout_queue_depth` absent | Succeeded | `1` | Old series no longer emitted |
| 10:01:00 | Endpoint unresponsive | Failed | `0` | No valid app sample on failed scrape |
| 10:01:15 | `checkout_queue_depth 0` | Succeeded | `1` | Series reappears with sample 0 |

On the successful scrape at 10:00:45 where the metric is missing, Prometheus detects the series just disappeared and normally writes a **staleness marker** so instant queries stop treating the old 12 as current state. The failed scrape also marks previously collected app series as stale, while the target's `up` is set to 0.

```mermaid
flowchart TD
    A["Does Prometheus know the target?"] -->|Yes| B{"Did scrape succeed?"}
    A -->|No| C["No up series for that target<br/>check discovery/config"]
    B -->|No| D["up = 0<br/>application metrics not updated"]
    B -->|Yes| E{"Is expected metric line present?"}
    E -->|Yes| F["Actual sample: 0, non-zero, or special value"]
    E -->|No| G["No new sample for metric<br/>may become stale"]
```

Key point: **`up=1` only indicates scraping succeeded**; it does not guarantee **every expected metric** was emitted. When a label changes, the target can remain `UP` while selectors using the old label return empty because the old series stopped appearing.

## 4. Staleness, Lookback, and Historical Data

Prometheus tries to keep an old series from showing up as current state once its source disappears:

- **Staleness marker:** when detecting a series no longer present in a successful scrape or upon target scrape failure, Prometheus marks that series stale. This marker has internal semantics; do not confuse it with an application emitting an ordinary NaN.
- **Target removed from service discovery:** staleness marking can be briefly delayed depending on discovery and scrape loops. If Prometheus restarts before writing the marker, query behavior falls back to lookback.
- **Lookback for instant vector selectors:** in standard default setups, Prometheus searches for the latest sample within **5 minutes** prior to evaluation time. When a staleness marker exists, the series expires immediately at that boundary; do not assume it always stays visible for the full 5 minutes.
- **Range vectors:** functions like `count_over_time(metric[10m])` can still compute over **actual historical samples** inside the window; staleness markers are not treated as regular samples in range calculations.
- **Retention:** recorded data does not turn into 0 or disappear immediately when a series goes stale. It remains in TSDB until retention expires or an appropriate administrative action deletes it.

Illustrative example (timestamps are conceptual):

```text
t=0    metric{service="checkout"} 7
t=15   metric{service="checkout"} 9
t=30   metric stops being emitted -> stale marker
t=45   instant query metric => no active series
t=45   count_over_time(metric[1m]) => still sees prior sample count
```

An instant query:

```promql
checkout_queue_depth{service="checkout"}
```

returns only series with valid current samples under lookback/staleness. A range query:

```promql
count_over_time(checkout_queue_depth{service="checkout"}[10m])
```

reports how many samples each series recorded **in the last 10 minutes**, so it can still return results after the instant selector stops returning anything. If the window holds zero samples, the range selector for that series also produces no output series.

**Do not confuse with a “flat metric”:** if the endpoint keeps emitting `checkout_queue_depth 7` every 15 seconds, Prometheus records new samples all valued at 7. The series remains active even though its value did not change. To verify whether the underlying measurement actually refreshed at the source, add an application heartbeat or last-update timestamp metric rather than looking solely at Gauge changes.

## 5. Why Does Sparse Data Occur?

### 5.1. Counters Only Created on First Event

Many instrumentation libraries create labeled metrics **on demand**. With a Counter labeled `reason`, if code only calls `inc()` when a timeout occurs, the `reason="timeout"` child may not exist before the first error. Result:

```text
# Only declined appears, timeout is absent:
checkout_failures_total{reason="declined"} 3
```

When business logic knows a finite set of outcomes up front, you can **initialize labeled children** to 0 at application startup. This prevents dashboards from showing “No data” before any errors happen.

### 5.2. Gauges Only Emitted While an Entity Exists

For instance, a `payments` queue is created only when tasks exist. If the exporter drops the series whenever the queue is empty, `checkout_queue_depth{queue="payments"}` turns empty instead of 0. For fixed queues, emitting `checkout_queue_depth 0` is usually helpful. For millions of ephemeral objects, never initialize 0-valued series for every ID just to fill charts: that drives massive cardinality.

### 5.3. Discovery, Relabeling, and Label Changes

Reasons data “vanishes” from selectors include:

- Target has not been discovered yet, so no corresponding `up` series exists.
- `relabel_configs` dropped the target before scraping or changed `job`, `instance`, or `env`.
- `metric_relabel_configs` dropped metrics/labels before ingestion (does not apply to self-generated series like `up`).
- Exporter renamed the metric after an upgrade or changed a label value, making Prometheus treat it as a **new series identity**.
- An old Pod/instance was replaced; series keyed by `pod` or `instance` were replaced as well.

You cannot fix the real problem by backfilling 0 without first diagnosing why the data disappeared.

### 5.4. Scrape Interval, Query Window, and Insufficient Samples

Prometheus samples periodically rather than recording every fluctuation between scrapes. With `scrape_interval=30s`, an event lasting 3 seconds might not appear in a Gauge even if the application measured it accurately. A Counter is better suited when counting occurrences over that period.

Counter rate functions like `rate(metric[1m])` require **at least two samples** in the window to compute; a brand-new series with only one sample can cause `rate` to return nothing. Conversely, a Counter valued at 0 across two consecutive scrapes can validly yield `rate=0`.

| Situation Within `[1m]` | Instant Selector | `rate(counter[1m])` | Interpretation |
| --- | --- | --- | --- |
| Active Counter with multiple 0 samples | Returns 0 | Can return 0 | Observed long enough to confirm zero growth |
| New Counter with only one sample | Returns latest value | Insufficient samples, usually returns no series | Cannot derive rate yet |
| Counter never emitted | No series | No series | No data yet |
| Discontinued Counter, historical samples still in window | Likely stale | May still compute if enough samples remain in range | Result reflects history; check freshness |

Do not blindly shrink `scrape_interval` or lengthen windows: balance ingestion cost, alerting goals, data age, and signal stability.

## 6. Instrumentation: When to Proactively Emit Zero?

### 6.1. Initialize Only Known Label Combinations

Suppose the payment service has three fixed outcomes: `success`, `declined`, and `timeout`. With Python's `prometheus_client`, you can initialize these Counter children to 0:

```python
from prometheus_client import Counter, Gauge

payments_total = Counter(
    "checkout_payments_total",
    "Total number of checkout payment attempts.",
    ["result"],
)

for result in ("success", "declined", "timeout"):
    payments_total.labels(result=result).inc(0)

# Whenever a timeout is recorded:
payments_total.labels(result="timeout").inc()

# Fixed queue: 0 means the system actually observed an empty queue.
queue_depth = Gauge(
    "checkout_queue_depth",
    "Number of checkout jobs waiting.",
    ["queue"],
)
queue_depth.labels(queue="payments").set(0)
```

The Counter can now expose series for each `result` label before any events occur. Thus:

```promql
checkout_payments_total{result="timeout"}
```

returns a 0 sample from the start instead of empty. For Gauges, call `set(0)` only when the application **genuinely knows** the current state is 0, never because querying the queue failed or data has not been collected yet.

**Caution:** this example uses a small, known set of label values. Never initialize `user_id`, `request_id`, `session_id`, or every order ID to 0. Every new metric-and-label-set pair creates a series, increasing RAM, WAL/TSDB usage, and query cost.

### 6.2. If State Is Uncertain, Do Not Fake Zero

A sound design for queues emits:

```text
checkout_queue_depth{queue="payments"} 0
checkout_queue_last_refresh_timestamp_seconds{queue="payments"} 1760000000
```

Where:

- `checkout_queue_depth` is the **last measured value**, legitimately 0 when the queue is confirmed empty.
- `checkout_queue_last_refresh_timestamp_seconds` records the Unix timestamp in seconds of the last successful status fetch from the queue manager.

When the queue manager API fails, do not call `queue_depth.set(0)`. If still emitting a cached value from the previous poll, **expose freshness** via timestamp or health metrics so consumers know the value is old. Prometheus can still scrape the endpoint with `up=1`, yet that does not guarantee the queue was polled successfully again.

PromQL to check staleness/age:

```promql
time() - checkout_queue_last_refresh_timestamp_seconds{queue="payments"}
```

The output is in seconds. It measures the age of the **application-recorded update**, unlike `timestamp(checkout_queue_depth)`, which normally reflects when Prometheus scraped the sample (even if the application kept re-emitting a cached value).

### 6.3. Which Metric Types Should Emit Zero?

| Metric Type | When Zero Is Valid | When Not to Synthesize Zero |
| --- | --- | --- |
| Counter | No events occurred since startup or reset | No measurement source, or unknown which service/labels need tracking |
| Gauge | Measurement confirms state is 0, e.g., empty queue | Upstream state source failing or never responded |
| Classic histogram | Can have 0 buckets/count before first observation per client, with bounded labels | Do not instrument histograms per request ID or emit fake buckets |
| Data-age/health metrics | Use 0 when meaning is genuinely “0 seconds” or “0 errors” | Do not use 0 in place of a missing timestamp |

When designing APIs/metrics, ask: **“What does the absence of a series mean?”** If the meaning is ambiguous, recording/alerting rules will easily misbehave.

## 7. PromQL: Zero, Empty Vectors, and Missing-Data Functions

### 7.1. Comparisons Do Not Invent Results

Suppose `checkout_queue_depth{queue="payments"}` does not exist:

```promql
checkout_queue_depth{queue="payments"} == 0
checkout_queue_depth{queue="payments"} == bool 0
checkout_queue_depth{queue="payments"} > 0
```

All three evaluate on an **empty input**, yielding no output series. The `bool` keyword only changes how comparisons apply to **existing elements**: matching elements become 1, non-matching become 0; it does not turn a nonexistent series into a 0-valued element.

Example when a metric has one series with value 0:

| Query | Output for a Sample Valued at 0 |
| --- | --- |
| `metric == 0` | Retains the sample because the condition is true |
| `metric > 0` | Excludes that element from the output |
| `metric > bool 0` | Output element receives value 0 |
| `metric == bool 0` | Output element receives value 1 |

Similarly, aggregations like `sum(metric)` over empty input **do not always produce a 0 series**; the query author must decide whether a default value is warranted.

### 7.2. `absent` and `absent_over_time`

`absent(v)` returns an instant vector with one sample valued at **1** when input `v` is empty, and an empty vector when `v` has elements. This helps detect when an expected metric is absent at evaluation time:

```promql
absent(checkout_queue_depth{job="checkout",queue="payments"})
```

`absent_over_time(v[10m])` detects **zero samples over 10 minutes**:

```promql
absent_over_time(
  checkout_queue_depth{job="checkout",queue="payments"}[10m]
)
```

Comparison example:

| Condition | `checkout_queue_depth == 0` | `absent(checkout_queue_depth)` | `absent_over_time(checkout_queue_depth[10m])` |
| --- | --- | --- | --- |
| Series active, value = 0 | Has matching element | Empty | Empty |
| Series active, value = 7 | Empty | Empty | Empty |
| Series just stopped & stale, samples still in 10m | Empty | Can return 1 once no active element remains | Empty since samples remain in window |
| No series/samples at all in 10m | Empty | Returns 1 | Returns 1 |

This example applies **to a single specific series**; `absent` expressions can synthesize labels inferred from exact (`=`) matchers, yet do not generate a separate result for every missing instance/queue. If the selector matches at least one series, overall `absent` returns empty even if other series vanished. To detect **every expected instance**, you need a reference target set or inventory.

### 7.3. `count_over_time` and `present_over_time`

```promql
count_over_time(
  checkout_queue_depth{queue="payments"}[10m]
)

present_over_time(
  checkout_queue_depth{queue="payments"}[10m]
)

last_over_time(
  checkout_queue_depth{queue="payments"}[10m]
)
```

- `count_over_time` counts **the number of samples** in the window per series; it does **not** sum sample values or report how many jobs are in the queue.
- `present_over_time` returns **1** for each series with at least one sample in the window.
- `last_over_time` returns the value of the latest sample **in the window**, which may be an old value if the series already went stale. It does not prove the endpoint is still updating.
- If there are zero samples in the window, none of these functions fabricate a 0 series.

Check expected scrape frequency before interpreting sample counts: with 15-second scrapes, a 5-minute window holds around 20 samples when steady, though do not assume exactly 20 due to phase shifts, scrape failures, and boundary alignment.

### 7.4. `rate` and `increase` on Sparse Counters

Given an initialized Counter:

```text
t=0s   checkout_payment_failures_total{reason="timeout"} 0
t=15s  checkout_payment_failures_total{reason="timeout"} 0
t=30s  checkout_payment_failures_total{reason="timeout"} 0
```

Queries:

```promql
rate(checkout_payment_failures_total{reason="timeout"}[1m])
increase(checkout_payment_failures_total{reason="timeout"}[1m])
```

can yield **0** when the window holds at least two valid samples and the Counter did not increment. If the Counter only has one sample or never existed, these expressions lack enough data to compute. `increase` can also return fractional numbers due to window extrapolation; never use Counter increase to infer “no events” when the metric is completely absent.

## 8. Backfilling Zero in PromQL: Possible, but Must State Conditions

### 8.1. Using `or vector(0)` for Certain Global Totals

For queries expecting **a single total value**:

```promql
sum(rate(checkout_payment_failures_total{reason="timeout"}[5m]))
or vector(0)
```

`or` keeps the left-hand element when data exists; if the left side is empty, `vector(0)` provides a **label-less sample** valued at 0. This is a display/calculation choice by the query author, **not proof that the system actually measured zero errors**.

Do not apply `or vector(0)` unconditionally to queries broken down by `service`, `instance`, or `queue`: `vector(0)` creates only **one label-less series**, not one zero per missing label. When a service stops scraping completely, this fallback can also **hide outages**.

### 8.2. Conditional Zero Backfill Using a Reference Series Set

Suppose every target of job `checkout` is known to Prometheus via `up`. To show **total timeout rate per job** as 0 when the Counter has no samples yet while the job has at least one `UP` target:

```promql
sum by (job) (
  rate(checkout_payment_failures_total{job="checkout",reason="timeout"}[5m])
)
or on (job)
(
  0 * count by (job) (up{job="checkout"} == 1)
)
```

The right side produces a zero row for the job only when at least one target has `up==1`, preserving the `job` label in the output. This avoids backfilling 0 when **no target scrapes successfully**, yet still does not prove the app instrumented the Counter properly. If the metric is deleted in a deployment while targets stay `UP`, the output can be a false 0. Pair this with a rule checking expected metric presence or a separate instrumentation contract.

For **each queue/instance**, reliable zero backfill requires a **complete, stable reference label set** matching expected queues/instances. A single scalar 0 cannot know which labels to generate series for. Nor should you backfill 0 for a global Gauge that cannot be measured: missing data there is an observability incident.

### 8.3. Fallback Usage Guidelines

| Purpose | Safe to Backfill 0? | Condition |
| --- | --- | --- |
| Displayed error total of a service known to be actively monitored | Possibly | Separate source health check and clearly defined fallback |
| “Zero transactions occurred” chart using initialized Counters | Usually unnecessary | Real 0 values are already instrumented |
| Queue Gauge when upstream API fails | **No** | Keep unknown/stale state and check freshness |
| Alert detecting disconnected exporter | **No** | Need `up==0` or target discovery checks |
| SLO comparison when traffic denominator disappears | Do not backfill 0 blindly | Distinguish zero traffic from lost measurement |
| Generating zero for every dynamic label that never existed | Avoid | No inventory and risks cardinality explosion |

In Grafana, options like “null as zero”, connecting null points, or similar transforms alter **visuals only**. They do not convert missing samples into valid TSDB measurements and can make a scrape outage look like healthy uptime.

## 9. Alerting: Separating Business Incidents from Loss of Observability

A reliable alerting setup must distinguish at least three state classes:

1. **Bad business signal:** e.g., queue depth exceeds 100, error ratio spikes.
2. **Known target failing scrapes:** `up==0`.
3. **Expected metric missing despite successful scrapes:** instrumentation bug, label change, or exporter stopped emitting the metric.

### 9.1. Target Known but Failing to Scrape

```yaml
groups:
  - name: checkout-observability
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Cannot scrape checkout target"
          description: "Check /metrics endpoint, DNS, TLS, firewall, and process."
```

This rule works for known targets generating an `up` series. **If the target drops out of service discovery and no `up` series remains**, `up{job="checkout"} == 0` can return empty; do not rely on this rule alone to catch all target disappearances.

### 9.2. No Targets at All for an Expected Job

If an environment **must** always have at least one `job="checkout"` target:

```promql
absent(up{job="checkout"})
```

The rule can use `for: 2m` to avoid transient noise during rollouts. **Limitation:** the expression only detects when **zero** `up` series match the job; if 1 out of 10 instances disappears while 9 remain active, it will **not alert**. To verify replica counts, compare against expected scale from your deployment system or inventory.

### 9.3. Scrape Is UP, Yet a Mandatory Metric Is Missing

When **every running checkout target** must expose `checkout_queue_depth` (regardless of value), take active targets and subtract those exposing the metric:

```promql
(up{job="checkout"} == 1)
unless on (job, instance)
checkout_queue_depth{job="checkout"}
```

This expression retains targets with `up=1` that lack a matching `checkout_queue_depth` series by `job,instance`. It works when each exporter emits at least one queue depth series per target. If you must guarantee **specific fixed queues** like `payments` and `refunds` exist, you need an inventory or reference metric carrying the `queue` label: the expression above only verifies target-level presence.

For a service with a single global metric contract, you can use:

```promql
absent_over_time(
  checkout_queue_depth{job="checkout",queue="payments"}[5m]
)
```

It fires when **no samples** arrive in 5 minutes for that selector, though alone it does not reveal whether the cause is target down, exporter error, or queue absence. Splitting rules by cause makes runbooks actionable.

### 9.4. Avoid Alerting on “0” When Data Is Lost

A rule like:

```promql
checkout_queue_depth{job="checkout"} == 0
```

only evaluates existing series. If the target disappears, it returns no elements to evaluate. Conversely, putting `or vector(0)` inside an alert meaning “no errors” easily turns missing data into false health. For critical alerts, always ask: **“What happens if the input is empty?”**

Alertmanager only routes alerts that Prometheus generates and fires; it does not infer that a missing metric means 0. Alert routing through Alertmanager requires separate configuration and end-to-end testing.

## 10. Self-Verification Lab: Zero → Non-Zero → Missing Series → Zero

This lab uses Python `prometheus-client` and Prometheus. The goal is creating **a labeled Gauge** and deliberately **removing the labeled child from exposition** to observe the difference between value 0 and a missing series. Run the lab in a test environment; do not modify production targets/rules.

### Step 1 — Create a Reproducible Metrics Source

Create `sparse_demo.py`:

```python
import time
from prometheus_client import Counter, Gauge, start_http_server

queue_depth = Gauge(
    "demo_queue_depth",
    "Number of jobs in the payments queue.",
    ["queue"],
)
events = Counter(
    "demo_jobs_received_total",
    "Number of received jobs in the demo.",
)

start_http_server(8000)
events.inc(0)

print("Phase A: gauge is present and equals zero")
queue_depth.labels(queue="payments").set(0)
time.sleep(35)

print("Phase B: same series, value is four")
queue_depth.labels(queue="payments").set(4)
events.inc(4)
time.sleep(35)

print("Phase C: remove labelled child; exporter stays alive")
queue_depth.remove("payments")
time.sleep(90)

print("Phase D: recreate the child with an actual zero sample")
queue_depth.labels(queue="payments").set(0)
while True:
    time.sleep(5)
```

Run:

```bash
python -m pip install prometheus-client
python sparse_demo.py
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8000/metrics
```

Results by phase: Phase A shows `demo_queue_depth{queue="payments"} 0`; Phase B shows `4`; Phase C **omits the `demo_queue_depth` line** for that queue from exposition; Phase D brings back the 0 sample. During Phase C, the endpoint still serves HTTP so Prometheus continues returning `up=1` for the target.

### Step 2 — Configure Scraping

Put a minimal config in the lab `prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: sparse-demo
    static_configs:
      - targets: ["127.0.0.1:8000"]
        labels:
          env: lab
          service: checkout
```

This config assumes Python and Prometheus run on the **same non-containerized host**. If Prometheus runs inside a container, `127.0.0.1` refers to that container itself; use a hostname/IP reachable from Prometheus's network. Validate config with `promtool check config prometheus.yml` if available, start/reload Prometheus, and check `/targets` for job `sparse-demo`.

### Step 3 — Compare Queries in Each Phase

Run **each expression individually**:

```promql
up{job="sparse-demo"}

demo_queue_depth{job="sparse-demo",queue="payments"}

demo_queue_depth{job="sparse-demo",queue="payments"} == 0

absent(demo_queue_depth{job="sparse-demo",queue="payments"})

count_over_time(demo_queue_depth{job="sparse-demo",queue="payments"}[5m])

present_over_time(demo_queue_depth{job="sparse-demo",queue="payments"}[5m])
```

Expected:

| Phase | `up` | Instant Query `demo_queue_depth` | `absent(demo_queue_depth{...})` | Range Retains Old Samples? |
| --- | ---: | --- | --- | --- |
| A — genuine zero | 1 | `0` | Empty | Yes |
| B — has backlog | 1 | `4` | Empty | Yes |
| C — metric removed | 1 | Empty after staleness detected | Value 1 when empty | Samples remain in window |
| D — emits zero again | 1 | `0` | Empty | Yes |

In Phase C, after over one minute without new samples, `absent_over_time(demo_queue_depth{queue="payments"}[1m])` returns 1. With `[5m]`, samples from Phases A/B remain inside the window, so `absent_over_time(...[5m])` does not detect complete absence yet. This illustrates why windows must match monitoring goals.

### Step 4 — Simulate Target Down, Separate from Missing Metric

After observing Phase D, stop the Python script with `Ctrl+C`. Prometheus still knows the target, yet the next scrape fails: `up{job="sparse-demo"}` drops to `0`. Contrast this with Phase C, where `up=1` while the Gauge vanished. Both can result in missing application metrics, yet their investigation paths differ.

Restart the script to observe Phase A and new metrics. Do not interpret a Counter reset from restart as a nonexistent series; the Counter simply starts from 0 again and still needs enough samples for `rate`.

### Step 5 — Test an Alert Detecting a Missing Metric

Example rules for the lab, with `rule_files` configured in Prometheus:

```yaml
groups:
  - name: sparse-demo-alerts
    interval: 5s
    rules:
      - alert: DemoTargetDown
        expr: up{job="sparse-demo"} == 0
        for: 15s
        labels:
          severity: warning
        annotations:
          summary: "Cannot scrape sparse demo"

      - alert: DemoGaugeMissing
        expr: absent_over_time(
          demo_queue_depth{job="sparse-demo",queue="payments"}[1m]
        )
        for: 10s
        labels:
          severity: warning
        annotations:
          summary: "Payments gauge missing for over one minute"
```

Validate rules with `promtool check rules rules.yml` when available, confirm the file is loaded in `rule_files`, and watch `/alerts`. Phase C lasts 90 seconds to provide enough time to test `absent_over_time(...[1m])` plus `for: 10s`. If scraping/evaluation starts late or lacks prior data, firing times may vary; do not assume the alert fires at exactly 70 seconds.

**Lab limitation:** this experiment tests rule evaluation inside Prometheus. To deliver real notifications, connect Alertmanager and configure receivers. Passing rule validation does not replace verifying alert states and source data accuracy.

## 11. Recording Rules, Grafana, and Operational Impact on TSDB

### 11.1. Recording Rules Can Amplify Confusion

Consider a recording rule:

```yaml
groups:
  - name: checkout-rates
    rules:
      - record: checkout:payment_timeouts:rate5m
        expr: sum(rate(checkout_payment_failures_total{reason="timeout"}[5m]))
```

If the input Counter is uninitialized or has too few samples, the expression may return empty and the recording rule will not emit a 0 sample in its place. If changed to:

```yaml
      - record: checkout:payment_timeouts:rate5m
        expr: sum(rate(checkout_payment_failures_total{reason="timeout"}[5m])) or vector(0)
```

then the rule can emit 0 even when instrumentation is broken. Document this choice explicitly in the data contract and pair it with pipeline health checks; never treat 0 as a “certificate of zero errors”.

### 11.2. Grafana: “No Data” State Carries Meaning

A dashboard with three independent indicators is more trustworthy than a single zero-padded total:

| Panel | PromQL | When to Pay Attention |
| --- | --- | --- |
| **Scrape health** | `up{job="checkout"}` | `0`: known target scrape failed; empty: likely not discovered |
| **Metric presence** | `absent_over_time(checkout_queue_depth{job="checkout"}[5m])` | Value 1: zero matching samples in 5 minutes |
| **Business metric** | `checkout_queue_depth{job="checkout"}` | `0`: measured empty queue; empty: investigate |

If a panel displays empty data, check selectors, time range, datasource, scraping, and instrumentation before enabling “replace null with zero”. On-call metrics should separate **Unknown/No data** from an OK state.

### 11.3. Sparse Data Does Not Mean Low Cost

A rarely emitted series may have few samples, yet if each emission carries changing labels (`request_id`, `user_id`, constantly changing `pod_uid`), total series identities in TSDB can grow huge. Proactively initializing millions of zero series also inflates cardinality even if every value is 0.

Monitor these related signals:

```promql
prometheus_tsdb_head_series
scrape_samples_scraped{job="checkout"}
scrape_samples_post_metric_relabeling{job="checkout"}
up{job="checkout"}
```

`prometheus_tsdb_head_series` reflects active series in Prometheus's TSDB head, not business error counts. The two scrape metrics compare samples scraped against samples remaining after metric relabeling; auto-generated counts may differ by version/config. If series counts spike after bulk zero-initialization, inspect labels and exporters rather than just adding RAM.

## 12. Runbook: Distinguishing Zero Data from Missing Data

When a dashboard unexpectedly shows zero or “No data”, follow this order:

1. **Pick the right business question:** “Are there no requests?”, “Is the queue genuinely empty?”, or “Is Prometheus failing to measure?”. Do not conclude before checking the source.
2. **Check discovery and targets:** open `/targets` and verify expected targets are discovered. For listed targets, inspect `up`, HTTP/DNS/TLS errors, and scrape timestamps.
3. **Read exposition directly:** from the same network Prometheus runs on, inspect `/metrics` for expected metric names and label sets. Seeing a `0` sample confirms emitted data; missing lines point back to instrumentation.
4. **Inspect relabeling:** did target relabeling drop the target? Did metric relabeling drop the metric or alter labels? Did the metric name change after deployment?
5. **Compare instant and range queries:** use raw selectors, `count_over_time(metric[5m])`, `absent(metric)`, and `absent_over_time(metric[5m])` to see whether data vanished just now or has been missing long-term.
6. **Verify Counter/Gauge semantics:** were labeled Counter children initialized? Did a Gauge zero come from a successful poll? Is there a stale cache or too few samples for `rate`?
7. **Audit dashboards and alerts:** is `or vector(0)` or a null→zero transform hiding errors? Do alerts have separate branches for missing targets/metrics?
8. **Evaluate cost:** if initializing zeros to fix sparsity, did it create excessive series or cardinality?

### Common Diagnostics

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `up=1`, Gauge missing | Exporter stopped emitting metric, metric relabeling dropped it, or name/labels changed | Inspect `/metrics` and relabeling config |
| `up=0`, metric missing | Scrape failed | Fix endpoint, network, TLS, timeout |
| Even `up` missing for job | No targets discovered or wrong job name | Check service discovery and `relabel_configs` |
| Counter value 0 yet `rate` empty | Fewer than two samples in window or recently reset | Wait for sufficient samples; size window to scrape interval |
| Counter lacks series before any errors | Labeled child not initialized | Initialize zero for known finite labels after confirming semantics |
| Gauge shows 0 even when source unreachable | Code defaulted to zero on error | Fix instrumentation; expose separate health/freshness |
| Instant query empty, range still has samples | Series went stale while history remains | Locate when emission stopped; inspect target and labels |
| Dashboard all zeros after deployment | Query fallback or Grafana null→zero masking label change | Inspect raw PromQL, selectors, deployment diff |
| Metric emits too many “0” series | Uncontrolled initialization of dynamic label combinations | Prune labels; pre-create only bounded label sets |

## 13. Exercises and Self-Check Questions

### Exercise 1 — Reading Three States

In these three situations, what fact is proven?

```text
A. checkout_queue_depth{queue="payments"} 0
B. checkout_queue_depth{queue="payments"} has no line on /metrics
C. up{job="checkout",instance="checkout:8080"} 0
```

**Answer:** A proves the exporter emitted a Gauge sample of 0 at observation time; you must still verify whether the Gauge updates reliably from its source. B only proves the metric is absent, not that the queue is empty. C shows a target tracked by Prometheus failed its scrape; it does not by itself prove checkout stopped serving business traffic entirely.

### Exercise 2 — Reading a Sparse Counter

At `t=0` the app has not created Counter child `reason="timeout"`. At `t=30s` the first timeout occurs, making the metric appear with value 1. Prometheus scrapes every 15 seconds. At `t=35s`, running `rate(counter[1m])` returns nothing. Is the error rate 0?

**Answer:** Inconclusive. Only one sample may exist for the new series; `rate` needs at least two samples. Initializing the zero child at startup distinguishes “no events yet” from “no series yet”.

### Exercise 3 — Writing Appropriate Queries

Requirements:

1. Check for `checkout` targets failing scrapes.
2. Alert when the entire `checkout` job has zero targets known to Prometheus.
3. Alert when there are no `checkout_queue_depth{queue="payments"}` samples for 10 minutes.
4. Check the number of Gauge samples over 5 minutes.

**A reasonable answer:**

```promql
up{job="checkout"} == 0

absent(up{job="checkout"})

absent_over_time(checkout_queue_depth{job="checkout",queue="payments"}[10m])

count_over_time(checkout_queue_depth{job="checkout",queue="payments"}[5m])
```

Each query must be run separately. These expressions cover different scopes: target down, zero targets remaining, long-term missing metric, and collected sample count. With multiple targets/queues, add an inventory or set comparison to detect each missing entity individually.

### Exercise 4 — Designing a Trustworthy Dashboard

A Grafana panel displays `sum(rate(checkout_payment_failures_total[5m])) or vector(0)` and always stays green when error count is 0. Identify three scenarios where the panel can mislead operators.

**Hint:** (1) the application has not initialized Counter children; (2) all targets fail scrapes or vanished from discovery; (3) the metric was renamed/relabeled or dropped by relabeling. In all three cases, the `vector(0)` fallback can display 0 even with no reliable measurements. Add panels/alerts checking `up`, metric presence, and freshness.

### Exercise 5 — Explaining a Staleness Misconception

A Gauge has sample `7` at 10:00 and stops emitting at 10:01. By 10:02, instant queries no longer see the series, while `last_over_time(gauge[5m])` still returns 7. Is this contradictory?

**Answer:** No. Instant queries respect staleness semantics, whereas range queries still read real samples within the 5-minute window. `last_over_time` does not claim the Gauge was still updating at 10:02. To verify business freshness, use an application timestamp updated upon successful measurement.

## 14. Principles to Carry into PromQL and Operations

1. **0 means data exists:** it is a measured sample; do not equate it with “zero errors” without verifying source health.
2. **No series means missing information:** possibly due to uninitialized label children, relabeling, discovery, scrape failure, or metric changes.
3. **Sparse data differs from wrong data:** yet it can starve `rate` of samples, fragment graphs, and complicate alert evaluation.
4. **Staleness differs from history deletion:** instant queries can return empty while range queries still read older samples.
5. **Pre-initialize zero only for meaningful finite labels:** fix instrumentation before reaching for PromQL fallbacks.
6. **Do not backfill zero in data-health alerts:** keep business errors, scrape failures, missing targets, and missing metrics separate.
7. **Keep labels stable and watch cardinality:** every label change creates a new series identity, impacting queries, rules, Grafana, and TSDB.

Prometheus operators must know not only **what the number currently is**, but also **whether that number was genuinely observed recently from a reliable source**. Distinguishing zero, nonexistent series, and sparse data is the foundation for accurate PromQL queries, actionable alerting rules, and dashboards that never hide incidents.
