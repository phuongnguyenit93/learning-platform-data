# Designing Histograms and Verifying Threshold Compliance Ratios

## Lesson Objectives and Deliverables

This is a **comprehensive hands-on project** in the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus across time-series metrics, scraping/discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality/performance tuning. It focuses on a single verifiable decision: **what percentage of requests actually complete within 300 ms or less?** You will design a histogram with 300 ms as an exact bucket boundary, generate synthetic datasets with known answers, calculate SLIs in PromQL, cross-check the math, and encode verification into rules and tests.

Many systems have P95 charts yet still fail to answer accurately whether “99% of requests finish within 300 ms”. A properly designed histogram provides **a direct numerator of observations at or below the threshold** and **a denominator of all observations in the defined population**. If the threshold does not match a classic histogram bucket boundary, you cannot recover an exact answer from pre-aggregated buckets without raw data.

After this lesson, learners will be able to:

1. Translate an SLO requirement into an **SLI with explicit numerator, denominator, window, and population**.
2. Choose histograms over summaries or quantile gauges, and pick `le="0.3"` to measure a 300 ms requirement in seconds.
3. Understand classic histograms: `_bucket{le="..."}` is a **cumulative counter**, `_count` counts all observations, and `_sum` sums observed values.
4. Build a lab app using `prometheus_client.Histogram`, bounded labels, an HTTP metrics exporter, and an observation endpoint for synthetic fixtures.
5. Run a lab Prometheus scraping the metric and verifying `Content-Type`, `up`, scrape samples, and label identity.
6. Compute **latency-only SLI**, **good-and-fast SLI**, and **latency of successful requests**, explaining why all three ratios differ.
7. Apply `rate()` before `sum()` to handle Counter resets accurately when summing across replicas.
8. Verify numeric correctness with a 10-request fixture of known outcomes and repeat the fixture for rolling-window queries.
9. Distinguish **zero traffic**, **missing metrics**, **scrape down**, and **genuinely 0% SLI**.
10. Write recording rules and a minimum-volume-gated alerting rule verified with `promtool check rules` and `promtool test rules`.
11. Build Grafana charts for traffic, compliant fraction, error budget, P95, and target health.
12. Estimate series cardinality when adding bounds or labels, keeping `route` as a normalized template.
13. Understand **native histograms** and `histogram_fraction()` (an estimate when thresholds do not align with bucket bounds).
14. Debug common errors: unit mismatches, summing cumulative buckets, missing `+Inf`, `rate(sum())`, bucket schema drift, and lost labels.
15. Deliver an acceptance checklist, solved exercises, and official references.

**Execution boundary:** All filenames, endpoints, programs, and commands in this lesson are instructions for learners to run **in their own controlled lab**. During the authoring of this guide, no scripts, exporters, Prometheus instances, or workloads were executed against production. Numeric examples are deliberate synthetic fixtures designed for verification.

## 1. Problem Statement and Acceptance Criteria

### 1.1. Checkout API Context

A `checkout` service serves the logical route `/checkout`. The product team wants to evaluate:

> Over 30 days, at least **99% of completed HTTP requests** must have duration no greater than **300 milliseconds**.

We also must decide: does an HTTP 500 returning in 50 ms count as passing the latency SLI? To eliminate ambiguity, the project separates two indicators:

- **Latency-only SLI:** fraction of *all completed requests* with duration ≤ 300 ms, **including failed requests**.
- **Good-and-fast SLI:** fraction of *all completed requests* that are both successful (`result="ok"`) and have duration ≤ 300 ms.

A third metric, **success-only latency**, restricts the denominator to successful requests; useful for debugging, yet **can mask high error rates** if mistaken for an end-to-end SLO.

### 1.2. Project Data Contract

| Property | Lab Convention | Rationale |
|---|---|---|
| Service | `checkout` | Clear ownership boundary |
| Route | `/checkout` | Bounded route template |
| Latency unit | **seconds** | Prometheus base unit |
| SLO threshold | 300 ms = **0.3 s** | Pick exact `0.3` bucket |
| Observation point | Completed requests | Exclude in-flight/unfinished calls |
| Error handling | Attach `result="ok"` or `result="error"` | Enables slicing fast-success |
| Histogram family | `checkout_http_request_duration_seconds` | Quantity + unit in name |
| Reference counter | `checkout_http_requests_total` | Independent request count |
| Labels | `route`, `result` | Strictly bounded values |
| Fast inspection window | `[5m]` | Rolling interval for dashboards |
| SLO evaluation window | 30 days | Distinct from short-term alerting |
| Target SLO | 0.99 = 99% | Ratio on [0,1] |
| Zero traffic | Undefined / no observation | Never assume pass or fail |
| Missing scrape | Monitoring failure | Separate `up`/absence alert |

**Clarify before production implementation:** handling of timeouts, cancellations, client disconnects, long-running/streaming calls, retries, synthetic traffic, and sampling. This project assumes **each logical completed request is observed exactly once**; in production, pick one instrumentation layer so gateway and app do not double-count.

### 1.3. Quantitative Acceptance Criteria

After feeding the **10-event fixture** into a fresh histogram:

- Total observations `_count` = **10**.
- Combined `le="0.3"` bucket across both results = **7**.
- Latency-only ≤300 ms ratio = **7/10 = 0.70 = 70%**.
- `result="ok"` observations in `le="0.3"` = **5**, giving good-and-fast = **5/10 = 50%**.
- Successful requests total **7**, giving success-only latency = **5/7 ≈ 71.43%**.
- Bucket `le="+Inf"` equals `_count = 10`; buckets increase monotonically across `le`.
- When repeating the fixture steadily across scrape cycles over a rolling window, PromQL converges near those ratios.
- Rule unit tests predict `0.70` and `0.50` from synthetic input series without requiring production Prometheus.

Final sign-off requires evidence from **all three layers**: (a) emitted raw counters, (b) PromQL/rule unit tests, and (c) live lab Prometheus scraping and querying the series.

### 1.4. Non-Acceptable Evidence

- Seeing HTTP 200 on `/metrics` alone.
- `up=1` while histogram series are missing or mislabeled.
- A falling P95 chart without a query measuring the ≤300 ms compliance ratio.
- Using `le="0.5"` in the numerator because bucket `0.3` was omitted.
- Unweighted averaging of per-Pod percentages.
- Applying `rate()` to a latest-latency gauge instead of histogram counters.
- Treating 70% from a **10-request fixture** as a production 30-day SLO result.
- Treating zero traffic as 100% compliant without documenting a no-data policy.

## 2. From Bucket Concepts to Threshold Compliance Ratios

### 2.1. Classic Histogram Structure

A classic histogram with base name `checkout_http_request_duration_seconds` exposes:

~~~text
checkout_http_request_duration_seconds_bucket{route="/checkout",result="ok",le="0.1"} ...
checkout_http_request_duration_seconds_bucket{route="/checkout",result="ok",le="0.3"} ...
checkout_http_request_duration_seconds_bucket{route="/checkout",result="ok",le="+Inf"} ...
checkout_http_request_duration_seconds_sum{route="/checkout",result="ok"} ...
checkout_http_request_duration_seconds_count{route="/checkout",result="ok"} ...
~~~

`_bucket{le="T"}` records the **count of observations ≤ T**, accumulated since process/series startup. `_count` records total observations, and `_sum` records cumulative duration in seconds. Standard client libraries generate `+Inf` automatically.

### 2.2. Cumulative Buckets vs Disjoint Bins

Given 10 durations:

| Bound | Meaning | Cumulative Observations |
|---|---|---:|
| `le="0.05"` | ≤ 50 ms | 1 |
| `le="0.1"` | ≤ 100 ms | 2 |
| `le="0.2"` | ≤ 200 ms | 4 |
| `le="0.3"` | ≤ 300 ms | 7 |
| `le="0.5"` | ≤ 500 ms | 9 |
| `le="1.25"` | ≤ 1.25 s | 10 |
| `le="2.5"` | ≤ 2.5 s | 10 |
| `le="+Inf"` | All observations | 10 |

**Never add `1+2+4+7+9+10+10+10`** to obtain total requests — that counts the same events across multiple thresholds. To find observations in `(0.2, 0.3]`, subtract **`bucket 0.3 − bucket 0.2 = 7 − 4 = 3`**. Upper bounds are **inclusive**.

### 2.3. Core Formulas

For completed requests in window `W`:

\[
\mathrm{LatencySLI}(T,W)
=
\frac{\#\{\text{completed requests with duration}\le T\ \text{in }W\}}
     {\#\{\text{completed requests in }W\}}.
\]

In a classic histogram with an exact `T=0.3` bucket:

\[
\mathrm{LatencySLI}(0.3,W)
=
\frac{\Delta\mathrm{bucket}_{le=0.3}(W)}
     {\Delta\mathrm{count}(W)}.
\]

Because Prometheus buckets and counts are cumulative counters, use `rate(...[W])` or `increase(...[W])` to measure **changes over window `W`** rather than dividing lifetime process totals when reporting 5-minute or 30-day windows.

### 2.4. Why Pick the Exact Bucket Boundary?

If a histogram only has `0.2` and `0.5` second bounds, you know:

~~~text
# 4 requests <= 0.2 s
# 9 requests <= 0.5 s
~~~

but **cannot tell** how many of the five remaining requests fell ≤0.3 s. Exact counts cannot be reconstructed from aggregated counters. `le="0.5"` upper-bounds the 300 ms count while `le="0.2"` lower-bounds it; **never** substitute `0.5` and claim it measures the “≤300ms SLO”.

For a hard binary `≤300ms` requirement, classic histogram design should **mandate a `0.3` bucket**. Having an exact bound on the SLO matters more than having dozens of exponential buckets that straddle the threshold.

### 2.5. Distinguishing Threshold Fraction from P95/P99

- “99% of requests ≤300ms” is a **threshold compliance ratio**.
- “P99 latency = 300ms” is a **quantile location estimate**.
- `histogram_quantile(0.99, ...)` estimates P99 by interpolating within buckets; it cannot give an exact fraction at a threshold missing from the bucket list.
- Conversely, `_bucket{le="0.3"} / _count` computes the **exact histogram fraction** at 0.3 for observed counters (assuming clean data), independent of P99 interpolation.

Both help: use direct threshold fractions for SLO compliance, and quantiles to inspect the broader latency profile.

### 2.6. Does the SLI Account for Failed Requests Properly?

Three definitions:

\[
\mathrm{LatencyOnly}=\frac{N_{\le 0.3}}{N_{\mathrm{all}}},
\qquad
\mathrm{GoodAndFast}=\frac{N_{\le 0.3,\ ok}}{N_{\mathrm{all}}},
\qquad
\mathrm{LatencyGivenOk}=\frac{N_{\le 0.3,\ ok}}{N_{\mathrm{ok}}}.
\]

Never label all three generically as `latency_sli` without naming the population. Fast 500 errors returning in 5 ms push **LatencyOnly up** while pushing **GoodAndFast down**; monitoring must clarify which outcome is evaluated.

### 2.7. Where to Record Requests?

- **Start:** When the handler/gateway begins processing the request.
- **End:** When the request finishes (per contract outcome).
- **Duration:** Use a **monotonic clock** to avoid wall-clock/NTP jumps.
- **Observation:** Exactly once per completed logical request.
- **Result:** Success/failure per approved policy; do not arbitrarily mark `HTTP 3xx`/`4xx` as server failures if policy disagrees.
- **Retries:** For user-experience SLOs, one user action may trigger retries; measuring HTTP attempts differs from end-to-end transactions — decide upfront.

## 3. Designing a Dataset with Known Answers

### 3.1. List of 10 Requests

A fixture containing seven successful requests and three errors:

| # | Result | Duration (ms) | Duration (s) | ≤300ms? | Successful & Fast? |
|---:|---|---:|---:|---|---|
| 1 | ok | 80 | 0.08 | Yes | Yes |
| 2 | ok | 110 | 0.11 | Yes | Yes |
| 3 | ok | 180 | 0.18 | Yes | Yes |
| 4 | ok | 220 | 0.22 | Yes | Yes |
| 5 | ok | 260 | 0.26 | Yes | Yes |
| 6 | ok | 310 | 0.31 | No | No |
| 7 | ok | 450 | 0.45 | No | No |
| 8 | error | 50 | 0.05 | Yes | No |
| 9 | error | 280 | 0.28 | Yes | No |
| 10 | error | 1200 | 1.20 | No | No |

Total duration: `3.14 s`; mean: `3.14 / 10 = 0.314 s`. Yet **mean 314 ms cannot tell you** how many requests took ≤300 ms. Mean, median, and P95 cannot replace direct threshold counting.

### 3.2. Bucket Breakdown by Result

| Bound | `ok` cumulative | `error` cumulative | Total |
|---|---:|---:|---:|
| ≤0.05 s | 0 | 1 | 1 |
| ≤0.1 s | 1 | 1 | 2 |
| ≤0.2 s | 3 | 1 | 4 |
| ≤0.3 s | 5 | 2 | 7 |
| ≤0.5 s | 7 | 2 | 9 |
| ≤1.25 s | 7 | 3 | 10 |
| ≤2.5 s | 7 | 3 | 10 |
| ≤+Inf | 7 | 3 | 10 |
| `_count` | 7 | 3 | 10 |
| `_sum` (s) | 1.61 | 1.53 | 3.14 |

This is the **golden oracle** for the project; learners cross-check `/metrics` against these values after feeding the fixture.

### 3.3. Three Distinct Answers

- **Latency-only:** `(5+2)/(7+3) = 7/10 = 70%`.
- **Good-and-fast:** `5/(7+3) = 5/10 = 50%`.
- **Latency conditional on success:** `5/7 ≈ 71.43%`.

Error rate can be computed independently from Counter or histogram result labels: `3/10 = 30%`. Never confuse `70% latency-only` with `70% “fast successful checkouts”`.

### 3.4. Static Batch vs Rolling-Window Streaming Warning

If all 10 events are recorded **before Prometheus's first scrape**, Prometheus only observes counters at their post-batch state and **never sees them rise**. `rate(...[5m])` will read 0 or lack two samples. To observe 70%/50% in rolling queries, replay **the same distribution repeatedly across scrape intervals** or define synthetic progressions in `promtool test rules`.

Hence the lab runs two separate checks:

1. **Raw fixture arithmetic check:** inspect raw counters after exactly 10 events.
2. **Streaming fixture PromQL check:** replay the 10 events every 30 seconds in the lab so `rate()` sees steady growth across scrapes.

Never replace a 30-day SLO with 5 minutes just for demo convenience; 5 minutes is an **operational inspection window**, while 30 days is the product objective.

## 4. Choosing Histogram Schema and Labels Before Coding

### 4.1. Choosing Bounds Around Target Decisions

Use classic histogram finite upper bounds:

~~~text
0.05, 0.10, 0.20, 0.30, 0.50, 1.25, 2.50 seconds
~~~

The client library appends `+Inf`. `0.30` is **non-negotiable** for counting ≤300 ms directly. `0.05` resolves very fast requests, `0.50` characterizes near-miss latency, and `1.25` catches the long tail; these are lab choices rather than universal optimal defaults.

For workloads spanning 10 ms to 10 s, size buckets against capacity budgets, user-facing SLOs, retry timeouts, and P95/P99 needs. Overly dense buckets inflate series; overly sparse ones distort `histogram_quantile()`. **Dense around SLO thresholds with tail coverage** is a practical starting point.

### 4.2. Why Durations Always Use Seconds

In Prometheus, durations and bounds use seconds: `0.3` represents **300 milliseconds**. If an app measures 300 ms and executes:

~~~python
duration_histogram.observe(300)
~~~

Prometheus interprets it as **300 seconds**, not 300 ms. When converting from milliseconds:

~~~python
duration_histogram.observe(duration_ms / 1000.0)
~~~

This bug drives compliance ratios toward 0% even on fast services. Ensure `_duration_seconds` names and HELP strings match actual observed values.

### 4.3. Expected Label Cardinality

Set `route` to a **route template** and `result` to `ok|error`. Never put raw URLs `/checkout/123?user_id=...`, emails, tokens, request IDs, or latency values into labels. Duration is an **observed value**, not a label.

With 7 finite bounds plus `+Inf` = 8 `_bucket` series, plus `_sum` and `_count`, each label set adds **10 core series** (excluding library `_created` or runtime metrics).

For example: `5 route templates × 2 outcomes × 10 series = 100 series/instance`. Across 20 instances, that is **2,000 series** for this metric family alone (when all combinations occur). Replacing bounded `result` with unbounded `request_id` creates catastrophic TSDB cardinality/churn.

### 4.4. Keeping Outcome Labels Semantically Consistent

In this lab, `result="ok"` marks synthetic success and `result="error"` marks synthetic failure. In production, establish clear HTTP mappings:

- HTTP 500 is consistently an error.
- HTTP 400 reflects invalid input, though an end-to-end SLI might treat certain 4xx codes differently per business contract.
- HTTP 302 is often a normal successful redirect.
- Timeouts and client cancellations require uniform counting rules.
- Record once at a single chosen handler/gateway boundary.

Never redefine `result="error"` across app releases while keeping the same metric name and recording rules.

### 4.5. Classic Histogram vs Summary vs Native Histogram

| Option | Strengths | Limitations for This Project |
|---|---|---|
| Classic Histogram | `_bucket{le="0.3"}` yields **exact bucket counts** at the threshold; safely aggregatable across instances | Bounds fixed upfront; each bound adds series |
| Summary quantiles | Convenient client-side P50/P90 | Cannot aggregate quantiles across instances; no exact “≤300ms count” |
| Native Histogram | Composite histogram, flexible merging, higher resolution with fewer series in many cases | `histogram_fraction()` is usually an **estimate** at arbitrary bounds; version/encoding support varies |
| Separate `fast_total`/`all_total` Counters | Exact binary count right at threshold | Loses distribution for P95 and other thresholds |
| `last_request_ms` Gauge | Simple to emit | Loses distribution entirely; cannot measure pass ratio |

This project chooses classic histograms to hit an exact threshold and master cumulative buckets. Section 14 applies the same thinking to native histograms.

## 5. Python Lab Application Emitting Classic Histograms

### 5.1. Prerequisites and Lab Directory Layout

Create a **dedicated learner lab folder** outside the curriculum repository:

~~~text
histogram-sli-lab/
  histogram_lab.py
  replay_fixture.py
  prometheus.yml
  sli-rules.yml       (added later in Section 10)
  sli-rules.test.yml  (added later in Section 11)
  prom-tsdb-lab/      (created by Prometheus)
~~~

Requirements: Python 3, `prometheus-client`, Prometheus, and compatible `promtool`, running on a lab host or isolated VM/namespace able to bind ports 8000/8001/9090 on localhost. Never expose the control endpoint to the internet or production networks.

Install the Python client in a learner **virtual environment**:

~~~bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install prometheus-client
~~~

On Windows PowerShell, activation paths differ; use `py -m venv .venv` and `.venv\Scripts\python.exe -m pip install prometheus-client`. Avoid unnecessary root/admin package installs.

### 5.2. Contents of `histogram_lab.py`

~~~python
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from prometheus_client import CollectorRegistry, Counter, Histogram, start_http_server


REGISTRY = CollectorRegistry()

DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Synthetic completed checkout request duration in seconds.",
    labelnames=("route", "result"),
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.25, 2.5),
    registry=REGISTRY,
)

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Synthetic completed checkout requests.",
    labelnames=("route", "result"),
    registry=REGISTRY,
)

ROUTE = "/checkout"
RESULTS = ("ok", "error")

# Pre-create bounded label combinations so counter=0 appears even before events arrive;
# never create dynamic user or request IDs.
for outcome in RESULTS:
    DURATION.labels(route=ROUTE, result=outcome)
    REQUESTS.labels(route=ROUTE, result=outcome)


class ControlHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path)
        if path.path != "/observe":
            self.send_error(404, "Use /observe?ms=100&result=ok")
            return

        params = parse_qs(path.query)
        try:
            ms = float(params["ms"][0])
            result = params["result"][0]
            if (
                not math.isfinite(ms)
                or not 0 <= ms <= 5000
                or result not in RESULTS
            ):
                raise ValueError("Invalid observation")
        except (KeyError, IndexError, ValueError):
            self.send_error(400, "Expected finite ms in [0,5000], result=ok|error")
            return

        # This is a SYNTHETIC duration entered in milliseconds.
        # Production must measure monotonic elapsed time around the request lifecycle.
        duration_seconds = ms / 1000.0

        DURATION.labels(route=ROUTE, result=result).observe(duration_seconds)
        REQUESTS.labels(route=ROUTE, result=result).inc()

        # HTTP 200 here only indicates the lab event was accepted.
        # Synthetic outcome "error" does NOT turn this control API into HTTP 500.
        payload = b"recorded\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    # Serve /metrics on 127.0.0.1:8000 via prometheus_client.
    start_http_server(8000, addr="127.0.0.1", registry=REGISTRY)

    # Serve synthetic observation endpoint on a separate localhost-only port.
    ThreadingHTTPServer(
        ("127.0.0.1", 8001), ControlHandler
    ).serve_forever()
~~~

The code intentionally isolates the **metrics endpoint** from the **control endpoint**. Never infer success SLIs from `/observe` returning HTTP 200; validated `result` query parameters drive outcomes. In production apps, time handlers once using `time.perf_counter()` (or equivalent monotonic clocks) and derive outcome from actual responses.

### 5.3. Running the Lab Application

In terminal A:

~~~bash
python histogram_lab.py
~~~

In terminal B, send a single test observation:

~~~bash
curl -fsS \
  'http://127.0.0.1:8001/observe?ms=100&result=ok'
~~~

Inspect `/metrics`:

~~~bash
curl -fsS 'http://127.0.0.1:8000/metrics'
~~~

Output includes `checkout_http_request_duration_seconds_bucket`, `_sum`, `_count`, and `checkout_http_requests_total`. Clients may also emit `_created` auxiliary series, which are metadata rather than latency buckets.

**After this 100 ms smoke call, counters are no longer clean.** Before replaying the 10-event fixture in Section 6, **restart the lab Python process** (or subtract baseline deltas); otherwise `_count` becomes 11 instead of 10.

### 5.4. Why Never Add a `duration_ms` Label?

~~~text
# ANTI-PATTERN: Do NOT do this!
checkout_http_request_duration_seconds_bucket{
  route="/checkout", duration_ms="83", le="0.3"
} 1
~~~

Putting measured values in labels spawns a new time series on every distinct value, breaking histogram aggregation and blowing up TSDB cardinality. Labels must carry **bounded grouping dimensions**; numeric durations go inside `observe(float)`.

### 5.5. Why Use an Isolated `CollectorRegistry`?

`CollectorRegistry()` separates lab metrics from default process/Python GC metrics so golden numbers remain crystal clear. Production apps usually use the default registry per policy; series counts, buckets, and `_created` output vary across client versions, so never assert total `/metrics` line counts as a sole acceptance check.

### 5.6. Checking `Content-Type` and Exposition Format

Scraped exporters must return HTTP 200 and valid `Content-Type`, such as:

~~~http
Content-Type: text/plain; version=0.0.4; charset=utf-8
~~~

`prometheus_client.start_http_server` handles serialization. In Prometheus 3.x, missing or unsupported headers can fail scrapes even when the body looks fine; verify headers with `curl -i` when debugging rather than only grepping metric names:

~~~bash
curl --include --silent --show-error \
  'http://127.0.0.1:8000/metrics'
~~~

Never deploy synthetic control endpoints in production; they exist solely for lab exercises.

## 6. Generating the 10-Request Fixture and Inspecting Raw Bucket Counters

### 6.1. Contents of `replay_fixture.py`

~~~python
from urllib.parse import urlencode
from urllib.request import urlopen

# Result, duration in milliseconds.
CASES = [
    ("ok", 80),
    ("ok", 110),
    ("ok", 180),
    ("ok", 220),
    ("ok", 260),
    ("ok", 310),
    ("ok", 450),
    ("error", 50),
    ("error", 280),
    ("error", 1200),
]

for result, ms in CASES:
    query = urlencode({"ms": ms, "result": result})
    url = "http://127.0.0.1:8001/observe?" + query
    with urlopen(url, timeout=3) as response:
        if response.status != 200:
            raise RuntimeError("Fixture event was not accepted")

print("Recorded 10 completed requests")
~~~

This sends 10 calls strictly to **localhost lab**. It sends no production traffic. Each execution adds 10 observations in the exact same distribution.

### 6.2. Auditing One Replay

Restart `histogram_lab.py` to reset counters to zero, then run:

~~~bash
python replay_fixture.py
curl -fsS 'http://127.0.0.1:8000/metrics'
~~~

Expected output by label group:

~~~text
# Key lines shown; intermediate buckets omitted for brevity
checkout_http_request_duration_seconds_bucket{le="0.3",result="ok",route="/checkout"} 5.0
checkout_http_request_duration_seconds_bucket{le="0.3",result="error",route="/checkout"} 2.0
checkout_http_request_duration_seconds_bucket{le="+Inf",result="ok",route="/checkout"} 7.0
checkout_http_request_duration_seconds_bucket{le="+Inf",result="error",route="/checkout"} 3.0
checkout_http_request_duration_seconds_count{result="ok",route="/checkout"} 7.0
checkout_http_request_duration_seconds_count{result="error",route="/checkout"} 3.0
checkout_http_request_duration_seconds_sum{result="ok",route="/checkout"} 1.61
checkout_http_request_duration_seconds_sum{result="error",route="/checkout"} 1.53
checkout_http_requests_total{result="ok",route="/checkout"} 7.0
checkout_http_requests_total{result="error",route="/checkout"} 3.0
~~~

**Note:** Serializers may vary label order, float formatting, extra metadata, and tiny IEEE binary floating-point rounding near `1.61`/`1.53`. Compare values with numeric tolerance instead of brittle byte diffs. `_bucket{le="+Inf"} == _count` per label group is a fundamental invariant.

### 6.3. Hand-Verifying Raw Counter Calculations

| Formula | Value |
|---|---|
| Total `_bucket{le="0.3"}` | 5 + 2 = **7** |
| Total `_count` | 7 + 3 = **10** |
| Latency-only ratio | 7/10 = **0.70** |
| `ok` and ≤0.3s | **5** |
| Good-and-fast ratio | 5/10 = **0.50** |
| Success-only ratio | 5/7 ≈ **0.7143** |
| Error rate | 3/10 = **0.30** |
| Mean duration | (1.61+1.53)/10 = **0.314 s** |

Ratios above are **batch counts**, not rolling PromQL `[5m]` values. This arithmetic check detects wrong units, dropped observations, or missing bucket boundaries early.

### 6.4. Checking Bucket Invariants

For `route="/checkout",result="ok"`:

~~~text
le=0.05: 0
le=0.10: 1
le=0.20: 3
le=0.30: 5
le=0.50: 7
le=1.25: 7
le=2.50: 7
le=+Inf: 7 = _count
~~~

For `result="error"`:

~~~text
le=0.05: 1
le=0.10: 1
le=0.20: 1
le=0.30: 2
le=0.50: 2
le=1.25: 3
le=2.50: 3
le=+Inf: 3 = _count
~~~

Buckets are **cumulative over `le`**: never decreasing as upper bounds increase. Within a single process lifetime, bucket counters and `_count` are monotonic non-decreasing (resetting only on process restarts). Never use `sum_over_time(_bucket)` instead of `rate` to measure event rates.

### 6.5. Intentional Failure Experiments

Change lab code to `observe(ms)` instead of `observe(ms/1000)`; after replaying, `le="0.3"` stays near 0 despite inputs spanning 80–1200 ms. That proves a **unit error**, not a PromQL bug.

Replace `0.3` in the bucket tuple with `0.35`; queries for `le="0.3"` return empty, while `le="0.35"` includes 300–350 ms requests. Keeping **exact `0.3`** is essential for a 300 ms SLO.

Adding `request_id` to labels grows series per call — test this conceptually **on paper** rather than polluting long-lived TSDB retention.

## 7. Configuring Lab Prometheus and Verifying Scrapes

### 7.1. Minimal `prometheus.yml`

In the lab folder, create:

~~~yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: checkout-lab
    metrics_path: /metrics
    static_configs:
      - targets:
          - "127.0.0.1:8000"
~~~

This assumes **Prometheus runs on the same host as `histogram_lab.py`**. If Prometheus runs inside a separate Docker container or Pod, `127.0.0.1` points to Prometheus's own network namespace rather than the Python exporter; use a reachable DNS name/host address within your lab while keeping control ports protected.

### 7.2. Validating Config

~~~bash
promtool check config prometheus.yml
~~~

This checks syntax and file references; it does **not** prove the exporter emits valid buckets or scrapes succeed. Run Prometheus and inspect Targets/PromQL for runtime verification.

### 7.3. Running Lab Prometheus

On a lab machine with Prometheus installed:

~~~bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./prom-tsdb-lab \
  --web.listen-address=127.0.0.1:9090
~~~

Port `9090` binds strictly to localhost. Never point to production TSDB directories or wipe real TSDB volumes to reset labs. To re-run clean raw fixture checks, you can **restart only the Python lab exporter** while Prometheus records resets, or launch Prometheus pointing to a fresh isolated TSDB directory.

### 7.4. Confirming Targets Are Scraped

Open `http://127.0.0.1:9090/targets` or query the API:

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Verify `health="up"`, `lastError=""`, `scrapeUrl` = `http://127.0.0.1:8000/metrics`, and a fresh `lastScrape`. Missing targets indicate `scrape_configs` or networking problems, not histogram faults.

### 7.5. Checking Scrape Self-Metrics

~~~promql
up{job="checkout-lab"}
~~~

~~~promql
scrape_samples_scraped{job="checkout-lab"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-lab"}
~~~

~~~promql
scrape_duration_seconds{job="checkout-lab"}
~~~

`up=1` confirms scraping works, **not** that all 10 fixture events or required labels exist. `up=0` points to HTTP/Content-Type/parser/timeout/limit errors. Targets dropped in discovery may lack an `up` series altogether; inspect Targets/Service Discovery.

### 7.6. Checking Counts and Buckets After Scraping

~~~promql
checkout_http_request_duration_seconds_count{job="checkout-lab"}
~~~

~~~promql
checkout_http_request_duration_seconds_bucket{
  job="checkout-lab",
  le="0.3"
}
~~~

~~~promql
checkout_http_requests_total{job="checkout-lab"}
~~~

Cross-check labels against `/metrics`; Prometheus attaches `job` and `instance` during scraping in addition to Python's `route` and `result`. Do not alter `honor_labels` or drop `instance` carelessly without understanding target identity.

### 7.7. Looping the Fixture for Rolling Rates

Once raw counts are verified, keep the Python exporter running and in a **lab-only** terminal run:

~~~bash
while true; do
  python replay_fixture.py
  sleep 30
done
~~~

Every 30 seconds adds 10 events in the same ratio (7 fast, 5 ok-and-fast). Because Prometheus scrapes every 5s, `rate(...[5m])` sees continuous steady growth. Press `Ctrl+C` when finished.

**Never loop against production endpoints.** Once stopped, counters freeze; over the next 5 minutes `rate` decays to 0 and the ratio turns into `0/0=NaN` or disappears past lookback. That is expected, not a histogram error.

### 7.8. Expected Behavior Across Stages

| Stage | Raw Histogram | `rate(...[5m])` / SLI |
|---|---|---|
| Fresh startup, zero events | Counters = 0 (pre-initialized) | May be No data / NaN; traffic = 0 |
| Single 10-event batch | `bucket 0.3 = 7`, `count = 10` | May lack two rising samples or read 0 |
| Replaying every 30s for minutes | Counters rise steadily | Ratios converge near `0.70` and `0.50` |
| Loop stopped, exporter up | Counters freeze | Rate drops to 0, ratio undefined |
| Exporter restarted | Counters reset to 0 | `rate()` handles resets given enough samples |
| Exporter DOWN | `/metrics` unreachable | `up=0`, series eventually turn stale/absent |

Do not assert exact values on an arbitrary single second; Prometheus scrape ticks do not align lockstep with fixture loop iterations.

## 8. PromQL for Accurate Threshold Compliance Ratios

### 8.1. First: Inspect Numerator and Denominator Separately

**Latency-only** numerator:

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab", le="0.3"
    }[5m]
  )
)
~~~

Denominator:

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Numerator units are **requests/second ≤ 0.3s**; denominator units are **all observed requests/second**. Replaying 10 events every 30s yields ~14/min numerator and 20/min denominator — displayed by `rate` in **/second** as ~`0.2333` and `0.3333`.

### 8.2. Latency-Only SLI

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab", le="0.3"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Expected lab value: near **0.70**. Both sides group `by (route)`, summing across `result` and `instance`. `_bucket` carries `le`, yet filtering `le="0.3"` leaves a single bound, so `le` need not stay in output.

### 8.3. Good-and-Fast SLI: Successful and Under Threshold

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",
      result="ok",
      le="0.3"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Expected lab value: **0.50**. Numerator counts only `ok` and ≤0.3s; denominator includes all `ok` and `error` completions. This is the combined quality+latency SLI when business policy deems errors “not good”.

**Never** filter `result="ok"` in the denominator when measuring good requests out of **all attempts**. Filtering both sides computes latency *conditioned on success*, a different metric.

### 8.4. Latency Among Successful Requests

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",
      result="ok",
      le="0.3"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab",
      result="ok"
    }[5m]
  )
)
~~~

Expected lab value: **5/7 ≈ 0.7143**. Useful for debugging pure application performance excluding error paths, yet relying on it during an 80% error outage falsely reports a healthy service.

### 8.5. Slow-Request Fraction

For populations with positive traffic:

~~~promql
1 -
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  )
)
~~~

Expected: **0.30** (= 30% slow). This measures the >300 ms fraction **assuming all completed requests reach the histogram**, not `error_rate`. Errors can be fast, and successes can be slow.

### 8.6. Independent Error Ratio from Counter

~~~promql
sum by (route) (
  rate(checkout_http_requests_total{
    job="checkout-lab",result="error"
  }[5m])
)
/
sum by (route) (
  rate(checkout_http_requests_total{
    job="checkout-lab"
  }[5m])
)
~~~

Expected: **3/10 = 0.30**. Cross-checking request Counter rates against histogram `_count` rates is a **vital invariant**: when each completed request triggers one `observe` and one `inc`, both family totals must align closely (modulo minor scrape timing offsets).

### 8.7. P95 for Observation, Not Replacing Exact Threshold Ratios

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(
      checkout_http_request_duration_seconds_bucket{
        job="checkout-lab"
      }[5m]
    )
  )
)
~~~

Classic quantiles **must retain `le`** in aggregation. This estimates where P95 sits via bucket interpolation; it does not count requests ≤300 ms. Coarse buckets introduce P95 interpolation error while direct `le="0.3"` counting remains exact on observed counters.

### 8.8. Average Latency from `_sum`/`_count`

Given non-negative durations in this lab:

~~~promql
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_sum{
      job="checkout-lab"
    }[5m]
  )
)
/
sum by (route) (
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

Expected: **0.314 s** during steady replays. Mean never substitutes for threshold pass fractions. Note that in classic histograms allowing negative values, `_sum` can shrink while `_count` climbs, complicating `rate(_sum)` — not applicable here since latencies are ≥ 0.

### 8.9. Overall Compliance Across All Routes

With multiple bounded route templates, drop `by (route)`:

~~~promql
sum(
  rate(
    checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m]
  )
)
/
sum(
  rate(
    checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m]
  )
)
~~~

This yields a **traffic-weighted fraction** across the population, not an unweighted average across routes or Pods. If `/checkout` receives 10 calls while `/status` receives 100,000, `/status` dominates the aggregate SLI. Exclude health checks or admin routes upfront if excluded by the SLO contract.

### 8.10. Why `rate()` Must Preceded `sum()`

Correct:

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
~~~

Wrong when multiple replicas and Counter resets exist:

~~~promql
rate(
  (
    sum by (route) (
      checkout_http_request_duration_seconds_count
    )
  )[5m:]
)
~~~

The second query turns an instant vector sum into a subquery and computes `rate` of summed Counters. A single replica restarting makes the sum dip or wobble alongside other replicas' traffic, breaking reset detection. **Always apply `rate` per series first**, then sum — for both `_bucket` and `_count`.

## 9. Reading Results Properly Across Time, Traffic, and Missing Data

### 9.1. A Small Single Batch Does Not Populate a 5-Minute SLI

If 10 events arrive before the **very first Prometheus scrape**, Prometheus sees static counters with zero delta across scrapes; `rate(...[5m])` reads 0 or empty. Check raw batches via `/metrics` before/after, and test rolling `rate` by streaming batches across **multiple scrape cycles**.

### 9.2. `rate()` Computes Per-Second Averages

`rate(counter[5m])` computes per-second growth, handling resets and extrapolating across range boundaries. To estimate total events over 30 minutes:

~~~promql
sum by (route) (
  increase(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[30m])
)
~~~

Because `increase()` extrapolates, fractional numbers often appear despite integer inputs. Verify **exact 10-event batches** via raw counter diffs or fixture scripts, and streaming SLIs via `rate` ratios.

### 9.3. Zero Traffic Is Not 0% Compliant

If `_count` never rises, denominator `rate` is 0 and numerator is 0:

\[
\frac{0}{0}=\mathrm{NaN}\quad(\text{undefined}).
\]

If targets are unscraped or stale, queries return **empty**. Never apply `or vector(0)` blindly to call idle “0% pass”, nor treat idle as “100% pass”. Handle no-traffic and missing telemetry with dedicated alerts and policies.

### 9.4. Filtering the SLI to Positive Denominators

~~~promql
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  )
)
and on (route)
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  ) > 0
)
~~~

This suppresses groups with denominator = 0, **without proving** the exporter is healthy. Keep monitoring `up`, target inventory, and metric family presence. Never convert missing numerators to 0 automatically, as that could mask broken bucket instrumentation.

### 9.5. Volume-Gated Alerting

At low volume, 1 out of 2 slow requests makes the SLI 50% without proving a widespread outage. A demo alert can require at least 50 requests over 5 minutes:

~~~promql
(
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{
      job="checkout-lab",le="0.3"
    }[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  )
  < 0.99
)
and on (route)
(
  sum by (route) (
    increase(checkout_http_request_duration_seconds_count{
      job="checkout-lab"
    }[5m])
  ) >= 50
)
~~~

`50` is strictly **illustrative**. Calibrate production volume gates to real traffic, SLOs, and error budgets. A 30-day SLO cannot be evaluated purely from instantaneous 5-minute windows; production alerting typically uses multi-window burn-rate rules.

### 9.6. Independent Missing-Data Alerts

~~~promql
up{job="checkout-lab"} == 0
~~~

Targets dropped from discovery lack `up` series altogether. Combine `up == 0`, expected target counts, or `absent(up{job="checkout-lab"})` where appropriate — though `absent` never replaces auditing `activeTargets` and Service Discovery.

Dashboards should clearly separate **service quality** from **observability quality**: “SLI = NaN / no data” is fundamentally different from “SLI = 0 because every request was slow”.

### 9.7. Different Windows Serve Different Goals

| Window | Used For | Limitation |
|---|---|---|
| 5m | Debugging and demo alerts | Noisy under low traffic |
| 1h | Shift-level operations | Can dilute brief outages |
| 30d | Product SLO target | Requires retention and data completeness |
| 1m | Fine-grained debugging with fast scrapes | Risks too few samples per window |

**Never** take an unweighted average of 5-minute ratios to compute a 30-day SLO because traffic varies across windows. Always sum **numerators** and **denominators** across traffic before dividing.

### 9.8. 30-Day SLO Expression

~~~promql
sum by (route) (
  increase(checkout_http_request_duration_seconds_bucket{
    job="checkout-lab",le="0.3"
  }[30d])
)
/
sum by (route) (
  increase(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[30d])
)
~~~

At scale, 30-day queries are resource-intensive and require sufficient retention or remote backends. Recording rules can pre-aggregate intervals, provided you **never take unweighted averages of ratios or rates** across sub-windows.

### 9.9. Mathematically Sound SLIs Can Still Miss Population

If instrumentation only observes `result="ok"` and skips 500 errors, latency-only looks healthy while users fail. Reconcile independent `checkout_http_requests_total` against histogram `_count`. If both skip paths equally, they still agree — verify completeness using deterministic synthetic traffic and independent sources like gateway logs/counters.

## 10. Writing Project Recording Rules and Alerting Rules

### 10.1. When Are Recording Rules Needed?

Computing bucket ratios executes repeated `rate()` and `sum()` scans across series; frequent Grafana refreshes and concurrent dashboards strain Prometheus. Recording rules materialize precomputed SLI series with clear names and **explicit ownership**.

Conversely, a recording rule with faulty grouping writes bad data to TSDB on every tick. Maintain versioned rule contracts, unit tests, and migration reviews.

### 10.2. Complete `sli-rules.yml` for the Lab

~~~yaml
groups:
  - name: checkout-histogram-sli
    interval: 1m
    rules:
      - record: checkout:latency_le_300ms:ratio5m
        expr: |
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_bucket{
                job="checkout-lab",le="0.3"
              }[5m])
            )
            /
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            )
          )
          and on (route)
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            ) > 0
          )

      - record: checkout:good_fast_le_300ms:ratio5m
        expr: |
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_bucket{
                job="checkout-lab",result="ok",le="0.3"
              }[5m])
            )
            /
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            )
          )
          and on (route)
          (
            sum by (route) (
              rate(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            ) > 0
          )

      - record: checkout:completed_requests:rate5m
        expr: |
          sum by (route) (
            rate(checkout_http_request_duration_seconds_count{
              job="checkout-lab"
            }[5m])
          )

      - alert: CheckoutLatencySLIBelowTarget
        expr: |
          (checkout:latency_le_300ms:ratio5m < 0.99)
          and on (route)
          (
            sum by (route) (
              increase(checkout_http_request_duration_seconds_count{
                job="checkout-lab"
              }[5m])
            ) >= 50
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout latency fraction below 99 percent"
          description: "At least 50 requests; latency SLI below target."
~~~

**Note:** `CheckoutLatencySLIBelowTarget` is a **simplified educational alert**, not a full production SLO paging policy. It does not replace `up==0`, target-absence, zero-traffic, or multi-window burn-rate alerts. Colon-separated recording names follow Prometheus naming conventions; ratios lie in [0,1], not 0–100.

### 10.3. Adding the Rule File to `prometheus.yml`

Add at top level:

~~~yaml
rule_files:
  - sli-rules.yml
~~~

Then validate:

~~~bash
promtool check rules sli-rules.yml
promtool check config prometheus.yml
~~~

If lab Prometheus is already running, reload via **SIGHUP or restart only the lab Prometheus process** per your setup. `/-/reload` works only when lifecycle APIs are enabled and secured; this lab does not need public management endpoints. Verify loaded rules via `/api/v1/rules` and `prometheus_config_last_reload_successful` (depending on version).

### 10.4. Reading Recorded Series

~~~promql
checkout:latency_le_300ms:ratio5m{route="/checkout"}
~~~

~~~promql
checkout:good_fast_le_300ms:ratio5m{route="/checkout"}
~~~

~~~promql
checkout:completed_requests:rate5m{route="/checkout"}
~~~

After several evaluation cycles during steady replays, these three approach `0.70`, `0.50`, and `0.3333 requests/s`. If empty in the first minute, confirm enough scrapes and traffic exist inside `[5m]`.

### 10.5. Why Not Pre-Record “slo_pass = 1/0”?

A Boolean `(ratio >= 0.99)` collapses severity into 1/0 if paired with `bool` and risks hiding missing-data semantics. Recording the **raw ratio** enables error-budget, canary, and trend calculations while keeping alert thresholds, hold times, and volume gates modular.

### 10.6. Illustrative Error Budget

A 99% threshold SLO allows a **1% slow budget** over the target population. Across 10,000 requests, up to 100 may exceed 300 ms. With a 70% latency-only SLI, 3,000 are slow — consuming **30×** the allowed budget over that batch:

\[
\mathrm{BurnFactor}
=
\frac{1-\mathrm{SLI}}{1-\mathrm{SLO}}
=
\frac{1-0.70}{1-0.99}
=30.
\]

Under a **good-and-fast** SLO at SLI = 0.50, the burn factor is 50 rather than 30. This quantifies breach severity; production alerting still requires chosen time windows, minimum volume, and incident policy.

## 11. Testing Recording Rules with `promtool test rules`

### 11.1. Why Unit-Test Rules Independently of Live Prometheus?

`promtool test rules` replays synthetic counter progressions step-by-step against recording and alerting expressions. It catches wrong `le` bounds, forgotten `result` aggregations, accidental `result="ok"` denominators, or inverted percent scaling. Tests verify **controlled logic**, not live HTTP `/metrics` exposition or scrape configs.

### 11.2. Creating `sli-rules.test.yml`

~~~yaml
rule_files:
  - sli-rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: deterministic-histogram-70-percent
    interval: 1m
    input_series:
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="ok",le="0.3"}'
        values: '0+5x10'
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="error",le="0.3"}'
        values: '0+2x10'
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="ok",le="+Inf"}'
        values: '0+7x10'
      - series: 'checkout_http_request_duration_seconds_bucket{job="checkout-lab",route="/checkout",result="error",le="+Inf"}'
        values: '0+3x10'
      - series: 'checkout_http_request_duration_seconds_count{job="checkout-lab",route="/checkout",result="ok"}'
        values: '0+7x10'
      - series: 'checkout_http_request_duration_seconds_count{job="checkout-lab",route="/checkout",result="error"}'
        values: '0+3x10'

    promql_expr_test:
      - expr: 'checkout:latency_le_300ms:ratio5m'
        eval_time: 10m
        exp_samples:
          - labels: 'checkout:latency_le_300ms:ratio5m{route="/checkout"}'
            value: 0.7

      - expr: 'checkout:good_fast_le_300ms:ratio5m'
        eval_time: 10m
        exp_samples:
          - labels: 'checkout:good_fast_le_300ms:ratio5m{route="/checkout"}'
            value: 0.5

      - expr: 'checkout:completed_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'checkout:completed_requests:rate5m{route="/checkout"}'
            value: 0.16666666666666666
~~~

**Reading the fixture:** `0+5x10` generates 11 points starting at 0 and adding 5 every minute for 10 minutes. `_bucket le=0.3` grows by 5 ok + 2 errors per minute, while `_count` grows by 7 ok + 3 errors per minute. Thus `rate(_bucket)/rate(_count) = 7/10 = 0.7`, and good-and-fast = `5/10 = 0.5`. Total rate is `10/60 = 1/6 requests/s` — **different** from the lab loop's 10 events/30s (`1/3 requests/s`) intentionally to demonstrate identical SLIs at differing throughput.

`fuzzy_compare: true` ignores negligible last-bit floating-point drift, never large gaps like turning 0.5 into 0.7.

### 11.3. Running the Test Suite

~~~bash
promtool check rules sli-rules.yml
promtool test rules sli-rules.test.yml
~~~

These commands are documented for learners to run in their lab/CI, **not executed during the authoring of this Markdown guide**. If tests fail, verify exact label sets, timestamps, rule group intervals, and Prometheus/`promtool` versions. Never edit expected values to match broken outputs without proving the math.

### 11.4. Useful Negative Tests

Add fixtures catching intentional mistakes:

- **Wrong threshold:** omit `le="0.3"`, provide only `le="0.5"`; query must fail/empty rather than substituting bounds.
- **Ok-filtered denominator:** expecting good-and-fast `0.50` must FAIL if an expression yields `5/7 ≈ 0.7143`.
- **Missing `result="error"`:** if the exporter skips error observations, reconciling total histogram `_count` with the request Counter must FAIL.
- **Counter reset:** restart one instance mid-window; `rate`-before-`sum` handles it cleanly.
- **Idle:** flat counters; denominator-gated SLI rules must not emit a fake “0%”.
- **Missing bucket:** absent numerator; queries must not silently report perfect compliance.
- **Insufficient volume:** demo alert stays quiet when only a few requests occur.
- **Label mismatch:** numerator keeps `route` while denominator drops it, producing no match.

### 11.5. Common Fixture Notation Mistake

Writing:

~~~yaml
values: '5x10'
~~~

creates 11 identical samples equal to 5 — meaning **flat counters** and `rate = 0`. To simulate **5 events per minute**, write `0+5x10`. Likewise, `rate` needs at least two samples; testing at `eval_time: 0m` lacks data for a 5m rate.

### 11.6. Limits of Unit Tests

`promtool test rules` never connects to HTTP exporters, checks `Content-Type`, confirms monotonic seconds clocks, or catches labels dropped by live `metric_relabel_configs`. Always pair unit tests with **raw and streaming scrape integration tests** plus instrumentation CI checks.

## 12. Grafana Dashboard: Reading SLIs Properly Instead of Chasing Green

### 12.1. Recommended Dashboard Layout

Production dashboards separate **service health**, **SLI quality**, and **telemetry reliability**. For this lab:

| Panel | Query / Source | Unit | Purpose |
|---|---|---|---|
| Traffic | `checkout:completed_requests:rate5m` | req/s | Denominator of the SLI |
| Latency compliance ≤300ms | `checkout:latency_le_300ms:ratio5m` | Percent (0.0–1.0) | Fast fraction of all completed calls |
| Good-and-fast fraction | `checkout:good_fast_le_300ms:ratio5m` | Percent (0.0–1.0) | Successful and fast / all calls |
| P95 | `histogram_quantile(0.95,...)` | seconds → display ms | Tail latency (interpolated) |
| Error fraction | `sum(rate(requests_total{result="error"}))/sum(rate(requests_total))` | Percent (0.0–1.0) | Availability signal |
| SLO threshold | Constant `0.99` / alert threshold | Ratio / percent | 99% target line |
| Scrape health | `up{job="checkout-lab"}` | 0/1 | Target reachable? |
| Scrape sample counts | `scrape_samples_scraped` | samples | Detect sudden ingestion drops |
| Histogram invariants | `_bucket{le="+Inf"}` vs `_count` | requests/s | Structural integrity |
| Event completeness | `rate(_count)` vs `rate(requests_total)` | req/s | Check missing/double counts |

### 12.2. Never Multiply by 100 Twice

PromQL ratio `0.70` means **70%**. Choosing Grafana unit `Percent (0.0–1.0)` automatically scales it by 100 for display. If your PromQL expression multiplies `100 * ratio`, use `Percent (0–100)` — never both, or Grafana renders `7000%`.

Likewise, set the SLO target threshold line to `0.99` (not `99`) when plotting raw ratios, and label tooltips clearly as `5m` rolling windows per route rather than 30-day aggregates.

### 12.3. Showing Idle Traffic and Monitoring Outages Clearly

Never set panel `Null as zero` to paint data gaps as 0% compliance:

- Ratio panels show **No data / Undefined** under zero traffic.
- Traffic panels show `0 req/s` when exporters are healthy with zero observations.
- Target health panels show `up=1`, `up=0`, or missing targets.
- Exporter/missing-metric alerts operate independently of latency alerts.
- Annotations mark deployments, restarts, and bucket schema updates.

A blank gap on a ratio line must never render green, since zero requests arrived to prove compliance.

### 12.4. Visualizing SLO and Error Budget

At a 99% target, the latency-only error budget fraction is `0.01`. Long-term dashboards can plot:

\[
\mathrm{BudgetConsumedFraction}
=
\frac{N_{\mathrm{all}}-N_{\le 0.3}}
     {(1-0.99)\,N_{\mathrm{all}}}.
\]

Compute only with positive denominators and verified completeness. In our 10-event fixture with 3 slow calls and a proportional budget of 0.1 events, `3 / 0.1 = 30`; on tiny batches this is purely **illustrative math**, not a paging trigger.

### 12.5. Matching Aggregation Grouping to the Question

Dashboards can slice by:

- `by(route)`: which route is slow?
- `by(service,route)`: multiple services sharing route patterns.
- `by(cluster,service,route)`: per-cluster splits in remote backends.
- `sum(...)` across all routes: overall traffic-weighted SLI.

Warning: `external_labels` are often attached only on outbound remote writes/alerts and **may not exist inside local TSDB PromQL**. Verify data sources before adding `by(cluster)` to local queries.

### 12.6. Dashboards Cannot Fix TSDB Cardinality

Grouping via `sum without(pod)` in Grafana shrinks only query result cardinality, **not ingested TSDB series**. Fix label explosion at instrumentation or careful metric relabeling rather than relying on dashboard aggregation.

## 13. Multiple Replicas: Correct vs Broken Aggregation

### 13.1. Why Take the Ratio of Sums, Not the Average of Ratios?

Consider two instances over the same window:

| Instance | Requests ≤300ms | All Completed | Ratio |
|---|---:|---:|---:|
| A | 10 | 10 | 100% |
| B | 40 | 100 | 40% |
| Total | 50 | 110 | **45.45%** |

An unweighted average `(100% + 40%) / 2 = 70%` is **wrong** for “fraction of service requests”. The true ratio is `(10 + 40) / (10 + 100) = 50 / 110 ≈ 45.45%` — **ratio of sums** — weighting B properly by request volume.

### 13.2. Correct PromQL Across Replicas

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{
    le="0.3",job="checkout-lab"
  }[5m])
)
/
sum by (route) (
  rate(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[5m])
)
~~~

Keep each target's `job`/`instance`/`pod` identity distinct **until after** `rate` evaluates resets. `sum by(route)` comes last for service-level totals.

### 13.3. Counter Reset on Replica A

Suppose A restarts and `_count` drops from 1000 to 0 while B rises from 1000 → 1100. Summing A + B first causes the combined series to dip or stall, corrupting reset detection.

Right:

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
~~~

Wrong:

~~~promql
rate(
  (
    sum by (route) (checkout_http_request_duration_seconds_count)
  )[5m:]
)
~~~

`rate()` tracks resets **per individual series**. Never drop distinguishing target/metric labels during ingestion relabeling just to save labels before `rate`.

### 13.4. Two HA Scrapers Do Not Mean Double Traffic

If Prometheus A and B both scrape the same exporter and `remote_write` with differing `replica` labels, the remote backend should **deduplicate HA samples**. Querying both replica streams without dedup double-counts traffic.

Distinguish clearly:

- **Application replicas:** serve distinct requests → **sum**.
- **Prometheus HA replicas:** collect identical scrapes → **deduplicate**, never sum twice.
- **Gateway vs app metrics:** observe the same request at two layers → never sum together.

A clean-looking ratio still fails if numerator or denominator silently double-counts differently.

### 13.5. Scrape Consistency and Gaps

If one app replica starts late or drops scrapes temporarily, `sum(rate(...))` excludes missing periods. If the degraded replica had worse latency, global SLIs skew even with syntactically valid PromQL. Monitor target health, missing targets, completeness, expected volume, and availability side by side.

### 13.6. Histogram Bucket Schema Drift Across Replicas

Suppose replica A exports `0.1,0.3,0.5,...` while replica B exports `0.1,0.25,0.5,...` without `0.3`. Querying `le="0.3"` leaves B **missing from the numerator** while B's `_count` stays in the denominator — artificially depressing the SLI.

Never “patch” it by switching to `le="0.5"` while the SLO stays 300 ms. To migrate classic histogram schemas safely:

1. Standardize buckets in shared code/config.
2. Canary new builds side-by-side and verify `le="0.3"` coverage across all targets.
3. Evaluate query windows spanning mixed old/new series.
4. Roll out only once SLO computation stays valid under an approved migration plan.
5. Never wipe TSDBs or alter historical data to beautify charts.

### 13.7. Missing/Drifted Grouping Labels Break Vector Matching

If numerators carry `route` while some replicas emit `handler` instead on denominators, `sum by(route)` drops or misgroups unmatched series silently rather than raising a syntax error.

Enforce a **uniform label contract across `_bucket`, `_sum`, `_count`, and across releases**, verifying multi-replica fixtures and post-ingest series labels.

## 14. Native Histograms: Measuring Threshold Fractions with Dedicated Functions

### 14.1. Classic vs Native Representations

Classic histograms export separate float series `_bucket{le}`, `_sum`, and `_count`. Native histograms store **one composite sample** under the base metric name (in supported protocols/versions) using exponential or custom bucket schemas.

Native histograms shine when clients, scrapers, storage, and PromQL support them and flexible quantiles/aggregations are required. For a **strict 300 ms contract**, however, classic `le="0.3"` gives an exact count at that boundary, whereas exponential native histograms generally **estimate** fractions at arbitrary thresholds via resolution-dependent interpolation.

### 14.2. Native Histogram PromQL

When `checkout_http_request_duration_seconds` is genuinely ingested as a **native counter histogram**:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (route) (
    rate(checkout_http_request_duration_seconds{
      job="checkout-lab"
    }[5m])
  )
)
~~~

This estimates the observation fraction falling in `[0, 0.3]` seconds. Because durations are non-negative by contract, lower bound `0` fits cleanly. Note that if NaN observations appear, behavior can diverge from simple `numerator/_count` checks; verify data cleanliness.

**Do not run this on classic `_bucket` float series and assume native semantics.** Recent Prometheus builds also accept classic histograms in `histogram_fraction` per version specs, yet for exact classic boundary counting, `rate(_bucket{le="0.3"}) / rate(_count)` remains simplest and least ambiguous.

### 14.3. Counting Observations in Native Histograms

~~~promql
sum by (route) (
  histogram_count(
    rate(checkout_http_request_duration_seconds{
      job="checkout-lab"
    }[5m])
  )
)
~~~

This extracts request rates from native histogram counts rather than a `_count` series. Mixing classic floats and native histograms on the same series within one `rate` window triggers warnings and drops mismatched samples per implementation.

### 14.4. Native Histogram P95

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_http_request_duration_seconds{
      job="checkout-lab"
    }[5m])
  )
)
~~~

**Omit `by(le)`** for native histograms since no `le` float bucket series exist. Never mix classic and native queries or ingest both formats simultaneously and double-count.

### 14.5. When Is the Fraction Exact vs Estimated?

- **Classic with exact `0.3` bucket:** exact count ≤300 ms across observed records.
- **Classic without `0.3`:** cannot determine exact 300 ms from `0.2` and `0.5`.
- **Native exponential histogram:** `histogram_fraction(0,0.3,...)` interpolates, with estimation error governed by resolution and bucket edges.
- **Native custom/aligned buckets:** precision depends on specific schema layout; test directly.
- **Dedicated binary Counters (`met_300ms` + `all`):** exact at the threshold when clock/population are sound, at the expense of full distribution detail.
- **P99 quantile estimates:** never replace direct threshold numerator counts.

For contractual or SLA-mandated **exact threshold counts**, consider retaining an exact classic bucket or binary pass/fail Counter alongside native histograms used for tail exploration.

### 14.6. Native Histogram Compatibility Checklist

- [ ] Exporter/client library supports native histograms and emits the expected wire format.
- [ ] Prometheus scrape protocols, feature flags, and TSDB support native sample types.
- [ ] Remote write targets, Grafana, and PromQL functions support them end-to-end.
- [ ] Bucket resolution/schema and zero-bucket settings match product accuracy needs.
- [ ] `histogram_fraction` estimation error measured against known-distribution test fixtures.
- [ ] Recording and alerting rules never mix classic and native schemas haphazardly.
- [ ] Query results checked for mixed float/histogram warnings.
- [ ] Canary/rollback plan preserves historical query continuity.
- [ ] Label contracts, HA deduplication, and remote storage semantics remain consistent.

### 14.7. Native Histograms Cannot Fix Broken Timing Code

If application code reads non-monotonic clocks, passes milliseconds instead of seconds, drops errors, or adds unbounded route labels, both classic and native histograms emit **semantically broken SLIs**. Histogram format governs storage and aggregation efficiency, not data contracts.

## 15. Cardinality Cost, Retention, and Safe Rollouts

### 15.1. Classic Series Estimation Formula

Given `B` finite boundaries, a classic histogram creates `B+1` bucket series (including `+Inf`), plus `_sum` and `_count` = **`B+3` series** per label combination (excluding optional `_created` or runtime metrics).

Example with B=7, 5 routes, 2 outcomes, 20 app replicas:

\[
(7+3)\times5\times2\times20=2{,}000
\text{ series}.
\]

That covers the histogram alone, excluding `checkout_http_requests_total` and other app metrics. Letting raw paths become thousands of unique URLs scales series multiplicatively, spiking TSDB head memory and remote-write bandwidth.

### 15.2. Use Route Templates Instead of Raw URLs

Good:

~~~text
route="/checkout"
route="/orders/:id"
~~~

Bad:

~~~text
route="/orders/123456"
route="/orders/123457"
~~~

Never attach account IDs, request IDs, session tokens, or query parameters to metrics. Per-request granularity belongs in logs and traces governed by privacy controls.

### 15.3. Adding Buckets Creates New Series

Adding a `0.25` bound to a 7-bound histogram adds a `_bucket{le="0.25"}` series for **every label combination**. Rolling it out unevenly causes layout drift across replicas and skews shared queries.

Treat bucket changes as **schema changes**, not trivial dashboard edits — benchmark and prepare rollbacks.

### 15.4. Do Not Fix Cardinality with Dangerous `labeldrop`

If two series on one target differ only by `route`, stripping `route` in `metric_relabel_configs` creates colliding sample identities rather than summing their counts — ingestion does not `sum()` on relabel collisions.

Control cardinality at the source using bounded labels and pruned dimensions; aggregate post-ingest via PromQL recording rules when capacity allows.

### 15.5. Limits and Data Completeness

An exporter can serve valid HTTP 200 `/metrics` while Prometheus marks it DOWN for breaching `sample_limit`, `label_limit`, or `body_size_limit`. Worse, if `metric_relabel_configs` drops `_bucket` while retaining `_count`, ratios turn false or empty.

Monitor:

~~~promql
up{job="checkout-lab"}
~~~

~~~promql
scrape_samples_scraped{job="checkout-lab"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-lab"}
~~~

alongside Target `lastError` and loaded configs. Never raise limits infinitely to mask dynamic label leaks.

### 15.6. Canary Rollout Workflow

1. Lock down SLI population, threshold, and label contract in an RFC/spec.
2. Verify histogram bounds (`le="0.3"`) and seconds units across implementations.
3. Deploy instrumentation to one canary service/Pod.
4. Curl raw `/metrics` and check Counter/bucket invariants.
5. Validate Prometheus/OpenMetrics exposition, scrape labels, and sample limits.
6. Replay a known workload **strictly in staging** or isolated test traffic.
7. Reconcile ratios against event logs and verify recording rules.
8. Measure TSDB series, head impact, CPU/RAM, and remote-write bandwidth.
9. Roll out incrementally while verifying uniform bucket schemas across versions.
10. Watch no-data/alerting behavior and keep code + rules rollback paths ready.

Never inject synthetic load against production without capacity sign-off, and partition canary traffic cleanly so it never skews business SLOs.

## 16. Runbook: Histogram Has Data, Yet Ratios Are Wrong or Missing

### 16.1. Step 1 — Reconfirm the Exact Question Being Measured

Before changing any query, record:

~~~text
SLI name:
Good event criterion (latency-only / good-and-fast):
Total event population:
Threshold: 300 ms = 0.3 seconds
Included HTTP statuses/outcomes:
Included routes/tenants/regions:
Time window:
Expected baseline traffic:
Metric family and labels:
Known rollout/SDK changes:
~~~

Without agreement on whether errors belong in the population, neither `70%` nor `50%` can be called “right” for the product. A metric can parse cleanly yet violate the **business definition**.

### 16.2. Step 2 — Check the Exporter Before PromQL

Query `/metrics` directly over the lab path:

~~~bash
curl -fsS 'http://127.0.0.1:8000/metrics'
~~~

Verify:

- `checkout_http_request_duration_seconds_bucket{le="0.3"}` is actually emitted.
- `+Inf` bucket and `_count` exist for every `route,result`.
- Values increment when known-workload events arrive.
- `_sum` increases in seconds, not milliseconds.
- No duplicate label sets or client registry exceptions exist.
- Metric type header declares `histogram`, not `summary` or `gauge`.

When scraping through proxies, inspect HTTP `Content-Type` and parser errors. `promtool check metrics` lints exposition syntax via stdin only — it **does not prove** Counter accuracy or valid SLI semantics.

### 16.3. Step 3 — Verify Target Health and Relabeling

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Inspect `scrapeUrl`, `health`, `lastError`, `job`/`instance` labels, `scrape_samples_scraped`, and post-relabeling counts. If a target is DOWN, fix HTTP/network/Content-Type/limits before touching `histogram_quantile`.

If `up=1` yet `_bucket{le="0.3"}` is gone, inspect relabel regexes, bucket schema drift, name translation, and changed target labels.

### 16.4. Step 4 — Evaluate Numerator and Denominator Independently

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{
    job="checkout-lab",le="0.3"
  }[5m])
)
~~~

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[5m])
)
~~~

Denominator present with missing numerator points to missing bounds or bad label filters. Both equal zero signals idle traffic or stalled instrumentation. Both populated with wrong ratios points to label aggregation, bucket semantics, outcome mapping, or event accounting errors.

### 16.5. Step 5 — Reconcile Against the Independent Request Counter

~~~promql
sum by (route) (
  rate(checkout_http_requests_total{
    job="checkout-lab"
  }[5m])
)
-
sum by (route) (
  rate(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[5m])
)
~~~

Expect near **0** when every completed request triggers one `observe` and one `inc` across the same window and target set. Persistent skew suggests:

- The histogram only records successes.
- Counter and histogram sit at different middleware boundaries.
- One family got dropped by relabeling.
- Multi-worker processes failed to aggregate metrics properly.
- A target went missing or label keys diverged.
- Non-atomic updates caught mid-scrape (brief transient jitter only).

Never hide underlying skew using `clamp_min` or `abs`.

### 16.6. Step 6 — Counter Resets and Windows

~~~promql
sum by (route, instance) (
  resets(checkout_http_request_duration_seconds_count{
    job="checkout-lab"
  }[1h])
)
~~~

Frequent `resets` during rollouts reflect Pod restarts; constant flapping makes SLIs erratic. Never switch to `rate(sum(...))` to “smooth noise” — it breaks per-series reset handling.

If a Counter turns into a Gauge or an exporter pushes delta temporality mislabeled as a cumulative Counter, `rate()` cannot fix it; fix instrumentation/temporality at the source.

### 16.7. Step 7 — Verify Histogram Bucket Invariants

For every label group excluding `le`:

\[
0\le b_{0.05}\le b_{0.1}\le b_{0.2}
\le b_{0.3}\le b_{0.5}\le b_{1.25}\le b_{2.5}
\le b_{+\mathrm{Inf}}=\mathrm{count}.
\]

If `b_{0.3} > b_{0.5}`, data has semantic corruption. If `+Inf != _count`, investigate custom histogram bugs, dropped labels, or unsynchronized scrape snapshots. Never compare route A's `_count` to route B's buckets.

### 16.8. Step 8 — Confirm Exact SLO Threshold Semantics

Verify:

- Did instrumentation define bound `0.3` rather than `300`?
- Were millisecond durations divided by 1000?
- Does `le="0.3"` match the exact serialized label string?
- Are older replicas running without `0.3`?
- Is policy **inclusive** `≤ 300ms` or **strictly less than 300ms**?
- Exact **300 ms** requests pass `≤`; does custom app logic use matching inequality?
- Are NaN/Inf durations handled cleanly by the histogram library?
- Does the population match contract rules on retries, timeouts, and client cancellations?

If policy demands **strictly `< 300ms`**, classic `le="0.3"` includes exact 300 ms calls; either align policy or instrument a separate Counter checking `duration < 0.3`, since exact-boundary calls cannot be subtracted out of aggregated buckets.

### 16.9. Step 9 — Native Histograms and Sample Type Drift

Queries reading `_bucket` turn empty after migrating to native histograms — not necessarily a broken scraper. Check sample types, function syntax, and migration state. Remember `histogram_fraction()` is an estimate on exponential buckets, requiring documented tolerance bounds.

### 16.10. Step 10 — Layer-by-Layer Incident Diagnosis Table

| Symptom | Likely Root Cause | Fix |
|---|---|---|
| `le="0.3"` bucket missing | Schema/typo/metric relabeling | Enforce `0.3` bound and migrate safely |
| All durations look like ~300s | Milliseconds passed as seconds | Divide observe input by 1000 |
| Ratio reads 100% despite widespread errors | Wrong population/denominator filter | Clarify LatencyOnly vs GoodAndFast |
| `up=0` | Scrape failure | Fix target/HTTP/parser/limits |
| `up=1`, ratio NaN | Zero traffic or flat counters | Monitor traffic + data quality |
| One Pod slow while global ratio looks fine | Traffic weighting / small canary share | Slice per Pod / per route |
| Ratio shifts sharply post-deploy | Bounds, labels, or clock changed | Diff schemas and replay canary |
| `+Inf` ≠ `_count` | Corrupted histogram or label grouping | Fix instrumentation/filters |
| P95 diverges from 300 ms while ratio = 99% | Quantile interpolation vs distribution shape | Rely on direct bucket fraction |
| Remote Grafana differs from local Prometheus | HA dedup, labels, tenants, recording rules | Reconcile query planes |
| Histogram `_count` < request Counter | Missing `observe` paths | Fix middleware/error paths |
| Alerts quiet while app is DOWN | Missing targets or `denominator=0` | Add separate `up`/absence alerts |
| One bad request flips alert | Low traffic noise | Add minimum volume/window gate |

## 17. Extended Experiments and Falsification Tests

### 17.1. Experiment A — Exact Boundary at 300 ms

Restart the lab exporter, then record two events:

~~~bash
curl -fsS 'http://127.0.0.1:8001/observe?ms=300&result=ok'
curl -fsS 'http://127.0.0.1:8001/observe?ms=301&result=ok'
~~~

Expected:

- `_count{result="ok"} = 2`.
- `_bucket{le="0.3",result="ok"} = 1`.
- `_bucket{le="0.5",result="ok"} = 2`.
- Batch Latency-only SLI = `1/2 = 50%`.

This proves the upper bound is **inclusive `≤ 300 ms`**: 300 ms passes, 301 ms does not. Never test boundaries using OS `sleep()` threads subject to scheduling jitter; use controlled synthetic inputs.

### 17.2. Experiment B — Above 300 ms Yet Under 500 ms

Record `310ms`, `350ms`, and `450ms`. With no fast calls, `bucket 0.3 = 0`, `bucket 0.5 = 3`, `_count = 3`. Querying `le="0.5"` for a 300 ms SLO returns **100% false compliance** instead of 0% — decisively disproving “close-enough” bucket selection.

### 17.3. Experiment C — A Very Fast Error

Record `result="error", ms=10` and `result="ok", ms=250`. Batch Latency-only = `2/2 = 100%`, while Good-and-fast = `1/2 = 50%`. This proves **latency-only is not availability**; include correctness via Good-and-fast or separate availability SLOs.

### 17.4. Experiment D — One Extreme Outlier

Record 99 requests at 100 ms and one at 5 s. Latency-only ≤300 ms = 99% (passing the 99% count target), yet P99 or mean clearly exposes the extreme tail. Keep both threshold fractions and P95/P99 visible.

Note the lab control endpoint caps `ms <= 5000`, so 5 s is the highest valid input. Raw batch fractions are exact; rolling PromQL requires multiple scrapes to reflect deltas.

### 17.5. Experiment E — Low Traffic, One Slow Request

One route serves a single 400 ms request in 5 minutes (0% compliant). Do not declare a 5-minute outage; tiny sample sizes amplify variance. The demo alert's `increase(_count[5m]) >= 50` gate suppresses paging while the dashboard still displays 0% with `n=1`.

### 17.6. Experiment F — Zero Traffic

Send zero events for 10 minutes with `up=1`. Ratio denominators are 0, returning `NaN`/absent depending on expression and staleness handling. **Never force 100%** with zero observations proving compliance; report “idle” and enforce expected-traffic alerts.

### 17.7. Experiment G — Losing the Exporter

Stop **only the lab Python exporter**. Prometheus marks `up=0` and series go stale; SLI panels go blank. Never translate that into “0% fast requests”; diagnose the observability outage and data gap.

### 17.8. Experiment H — Histogram Count Diverges from Request Counter

Modify the simulation to call `DURATION.observe` only when `result="ok"` while always incrementing `REQUESTS`. Post-batch, histogram count = 7 while request Counter = 10. Latency-only reads `5/7 ≈ 71.43%` instead of `7/10 = 70%`, and Good-and-fast misreads `5/7` instead of `5/10 = 50%` — exposing an **instrumentation completeness bug**.

Never break production telemetry intentionally to test this; validate in mock/staging builds.

### 17.9. Experiment I — Two Replicas with Uneven Traffic

Give instance A 10 fast calls and instance B 100 calls (40 fast). Global service compliance is `50/110 ≈ 45.45%`. If a dashboard shows 70%, it is averaging unweighted per-replica ratios; fix queries to **sum of numerators / sum of denominators**.

### 17.10. Experiment J — Mid-Rollout Bucket Schema Drift

Pod A emits `le="0.3"`, Pod B does not, while both emit `_count`. Global queries for `0.3 / _count` silently undercount numerators for Pod B. Run canary checks `count by(instance) (_bucket{le="0.3"})` against `count by(instance) (_count)` (when label grouping permits) to verify uniform coverage.

### 17.11. Experiment K — Counter Reset

Restart the exporter after multiple batches and resume replaying. Per-instance labels combined with `sum(rate(...))` handle resets cleanly, whereas `rate(sum(...))` breaks. Reconcile using `resets(_count[1h])` and UTC rollout timelines.

### 17.12. Experiment L — Native Histogram Test

In a lab stack supporting native histograms, ingest the exact 10-event dataset and compare `histogram_fraction(0,0.3,rate(native[...]))` against exact `0.7` across varying resolutions to quantify interpolation error. **Never assume** exponential native histograms always match `0.700000` across arbitrary thresholds.

### 17.13. Experiment Report Template

~~~text
Experiment ID:
UTC time:
Definition / threshold / population:
Exporter + Prometheus version:
Histogram type/classic bounds/native schema:
Input observations and expected results:
Raw _bucket, _sum, _count:
Target health/lastError:
PromQL numerator/denominator/ratio:
Recording/alert results:
Difference and root cause:
PASS / FAIL / UNKNOWN:
~~~

This evidence structure separates **metric bugs**, **query bugs**, **scrape failures**, and **contract changes**. Keep tokens, PII, and raw customer paths out of artifacts.

## 18. Exercises with Solutions (24 Questions)

### Exercise A — Computing Latency-Only from Fixture

Out of Section 3's 10 events, how many complete ≤300 ms, and what is the latency-only SLI?

**Answer:** `7/10 = 0.70 = 70%`. Both fast error requests are included because latency-only evaluates all completed requests.

### Exercise B — Is the Threshold Inclusive?

Does an exact 300 ms request fall into `le="0.3"`, or only strictly faster requests?

**Answer:** Classic histogram bucket `le="0.3"` counts every observation **≤ 0.3s**, including 300 ms. A 301 ms request falls outside it.

### Exercise C — Computing Good-and-Fast

In the fixture, 5 successful requests take ≤300 ms alongside 3 errors out of 10 total. What is good-and-fast SLI?

**Answer:** `5/10 = 0.50 = 50%`. Do not divide by 7 when the target requires good calls out of all completed requests.

### Exercise D — Conditional Latency on Success

Out of 7 successful requests, 5 finish ≤300 ms. What is this ratio, and can it replace good-and-fast?

**Answer:** `5/7 ≈ 0.7142857 = 71.43%`. **No** — excluding errors from the denominator masks availability outages.

### Exercise E — Checking `+Inf`

`+Inf` bucket counts are 7 (`ok`) and 3 (`error`), matching `_count` per result. Which invariant holds?

**Answer:** For every label group excluding `le`, `_bucket{le="+Inf"} == _count`, totaling 10 across the service. Never sum all buckets to get total count.

### Exercise F — Cumulative Buckets

Bucket ≤0.2s is 4 and bucket ≤0.3s is 7. How many requests fall in **(0.2s, 0.3s]**?

**Answer:** `7 − 4 = 3`. Buckets accumulate across bounds rather than forming disjoint bins.

### Exercise G — Mean Duration

Total duration across 10 events is 3.14s. What is the mean, and does it tell you the ≤300 ms pass ratio?

**Answer:** `3.14 / 10 = 0.314s = 314ms`. **No** — means never reveal threshold compliance fractions; divide bucket counts instead.

### Exercise H — Choosing Bounds

An SLO requires ≤300 ms, yet the histogram only has 200 ms and 500 ms buckets. Can you use `le="0.5"` as the ≤300 ms ratio?

**Answer:** No. `le="0.5"` includes slow requests between 300 ms and 500 ms. Add an exact `0.3` bucket or a dedicated binary Counter at 300 ms.

### Exercise I — Proper Units

An app measures 250 ms and calls `observe(250)` on a `_duration_seconds` histogram. What happens?

**Answer:** Prometheus records **250 seconds**, not 0.25 seconds. Pass `observe(250 / 1000.0)`; unit mistakes collapse SLIs near 0%.

### Exercise J — Writing the Latency-Only Numerator

For `job="checkout-lab"`, write the PromQL rate for requests ≤300 ms by route.

**Answer:**

~~~promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{
    job="checkout-lab",le="0.3"
  }[5m])
)
~~~

This sums across `result` and `instance` after `rate`. Add `result="ok"` for good-and-fast.

### Exercise K — Missing `le` in `histogram_quantile`

Computing multi-replica P95 from a classic histogram via:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket[5m])
  )
)
~~~

What is wrong?

**Answer:** Classic `histogram_quantile` requires `le` boundaries; write `sum by(route,le)`. Dropping `le` strips bucket structure.

### Exercise L — Ratios When Errors Are Fast

A service sees 80 slow successes (400 ms) and 20 fast errors (10 ms). What are latency-only and good-and-fast under 300 ms?

**Answer:** Latency-only = `20/100 = 20%`; good-and-fast = `0/100 = 0%`. Fast errors lift latency-only while failing good-and-fast.

### Exercise M — Batch Before First Scrape

Replaying 10 events before the first Prometheus scrape yields unexpected `rate(...[5m])`. Did the client drop events?

**Answer:** Not necessarily. Raw counters hold accurate totals, yet `rate` needs at least two scrapes showing growth inside the window. Verify `/metrics` directly, then stream across multiple scrapes or use unit test fixtures.

### Exercise N — Zero Traffic vs Scrape DOWN

Exporter is healthy (`up=1`) with zero completed requests in 10 minutes; both rates equal 0. Set SLI to 0 or 100?

**Answer:** **Neither.** `0/0` is undefined/no-observation; show No data/idle alongside target health. Only `up=0` marks a monitoring outage rather than idle traffic.

### Exercise O — `rate` Before `sum`

Why is `sum(rate(histogram_count[5m]))` better than `rate((sum(histogram_count))[5m:])` across multiple Pods?

**Answer:** Resets happen per Counter series. Computing `rate` per Pod catches individual resets before summing, whereas `rate` over pre-summed Counters misinterprets resets and traffic shifts.

### Exercise P — Wrong Average of Pod Ratios

Pod A: 10/10 fast; Pod B: 40/100 fast. Is overall service compliance 70% or 45.45%?

**Answer:** `(10+40)/(10+100) = 50/110 ≈ 45.45%`. `70%` is an unweighted average of ratios that violates request-level SLI math.

### Exercise Q — Histogram Cardinality

A histogram has 7 finite buckets plus `+Inf`, `_sum`, `_count`, across 5 routes, 2 outcomes, and 20 replicas. How many core series before optional metadata?

**Answer:** `(7+1+2) × 5 × 2 × 20 = 2,000` series. Raw URLs or request IDs in labels multiply this count rapidly with traffic.

### Exercise R — `promtool` Fixture Shorthand

In `promtool test rules`, what does `values: '0+5x10'` model vs `'5x10'`?

**Answer:** `0+5x10` generates 11 samples starting at 0 and rising by 5 per interval; `5x10` creates 11 constant samples equal to 5 (`rate=0`). Never use flat fixtures to test positive throughput.

### Exercise S — Distinguishing `promtool` Subcommands

Match the commands for checking config, rule syntax, rule evaluation, and linting exposition text.

**Answer:** `promtool check config prometheus.yml`, `promtool check rules sli-rules.yml`, `promtool test rules sli-rules.test.yml`, and `promtool check metrics` via stdin. Each checks a narrow layer and never replaces live scrape tests.

### Exercise T — Minimum-Volume Alert Gate

A route gets 2 requests in 5 minutes, 1 slow (50% ratio against a 99% SLO). Should the demo alert with `>= 50` requests/5m fire?

**Answer:** No — volume 2 misses the gate. Dashboards still show 50% annotated with `n=2`. Production selects gates and burn-rate windows by route criticality without permanently ignoring low-volume paths.

### Exercise U — Long-Term SLO Aggregation

One 5m window has 1/1 fast (100%), another has 90/100 fast (90%). Their average is 95%. True overall SLI?

**Answer:** `(1+90)/(1+100) = 91/101 ≈ 90.10%`. Never average window percentages unweighted; sum numerators and denominators.

### Exercise V — Native `histogram_fraction`

Using `histogram_fraction(0,0.3,...)` on an exponential native histogram, is exact equality guaranteed like classic `le="0.3"`?

**Answer:** No. Non-aligned thresholds require interpolation with resolution-dependent **estimation error**. Use exact classic bounds or contracted binary Counters when exact 300 ms counts are required.

### Exercise W — Bucket Migration Across Replicas

Pod A emits `le="0.3"`, Pod B emits only `le="0.5"`, and both emit `_count`. Is global `0.3/_count` accurate?

**Answer:** No. Numerators drop Pod B while denominators keep Pod B, depressing ratios falsely. Align schemas or isolate canary scopes rather than swapping in `0.5`.

### Exercise X — Choosing an Investigation Plan

Post-deploy, an SLI dashboard reads 0 while `up=1` and samples exist. Three proposals: (1) raise `scrape_timeout`, (2) add `or vector(0)`, (3) inspect numerator/denominator separately, verify `le="0.3"`, check seconds vs ms, verify labels, reconcile `_count` vs request Counter, and replay a known fixture. Pick one.

**Answer:** **Option (3)**. Likely culprits are milliseconds logged as seconds, missing `0.3` buckets, or mismatched label selectors. No timeout evidence exists, and `or vector(0)` hides missing data without fixing semantics. Only evaluate SLOs and alerts after confirming raw exporter and PromQL accuracy.

## 19. Project Acceptance Checklists and Grading Criteria

### 19.1. SLI Contract and Arithmetic

- [ ] Population defined as **completed requests** with explicit rules for retries, errors, timeouts, and cancellations.
- [ ] Latency-only SLO stated: **at least 99% of completed requests finish ≤300ms over 30 days**.
- [ ] Latency-only, good-and-fast, and success-only latency clearly distinguished.
- [ ] Threshold converted: **300ms = 0.3s**; observations and bucket bounds stored in seconds.
- [ ] 10-event fixture documents durations/outcomes with `_count = 10`.
- [ ] Combined `le="0.3"` = **7**, good-and-fast numerator = **5**.
- [ ] Expected values recorded explicitly: `0.70`, `0.50`, `5/7 ≈ 0.7143`.
- [ ] Inclusivity verified: 300 ms enters the bucket, 301 ms falls outside.
- [ ] Demonstrated that mean duration `0.314s` **cannot replace** threshold pass fractions.
- [ ] P95/P99 never cited as exact counts below an unaligned threshold.
- [ ] 5m operational window clearly separated from 30d SLO reporting window.
- [ ] Percentages never averaged unweighted across replicas or time windows.

### 19.2. Histogram Design, Label Contract, and Resource Budget

- [ ] Classic histogram uses family name `checkout_http_request_duration_seconds`.
- [ ] `_bucket{le="0.3"}` genuinely present across all relevant replicas.
- [ ] `+Inf` bucket exists and equals `_count` per label group.
- [ ] Cumulative buckets increase monotonically with `le` and stay non-negative.
- [ ] Bucket counters and `_count` increase over time modulo legitimate resets.
- [ ] `_sum` tracked in **seconds**, not milliseconds.
- [ ] Labels limited to bounded route template and outcome; zero request IDs, emails, tokens, or raw URLs.
- [ ] Response outcome semantics remain stable across versions.
- [ ] Histogram observes **all** completed requests per population contract.
- [ ] Each request observed exactly once at the chosen boundary.
- [ ] Independent `checkout_http_requests_total` matches histogram counts in the fixture.
- [ ] Series count estimated via `(B+3) × label combinations × replicas`.
- [ ] Series/cardinality/churn budgets and body/sample/label limits enforced.
- [ ] Bucket bound changes managed as schema migrations with canary testing.

### 19.3. Application and Metrics Endpoint

- [ ] Lab exporter binds solely to localhost or an isolated lab network.
- [ ] Synthetic control endpoint is private and never deployed to production.
- [ ] `Histogram.observe` accepts seconds and rejects negative or non-finite values.
- [ ] `result` constrained to `ok|error`; `route` fixed/templated, never untrusted input.
- [ ] `/metrics` returns valid HTTP status, `Content-Type`, and parseable payload.
- [ ] Raw counters/buckets captured before and after the 10-event fixture.
- [ ] Process lifecycle resets cleanly or subtracts baselines reliably between fixtures.
- [ ] Streaming fixture replayed across scrapes to test `rate`.
- [ ] HTTP 200 on the control API never mistaken for business outcome `ok`.
- [ ] Zero synthetic traffic directed at production endpoints.
- [ ] Client library and Prometheus versions documented.

### 19.4. Prometheus, PromQL, and Data Quality

- [ ] `promtool check config` passes on the lab config.
- [ ] Target `checkout-lab` appears in Targets API with `up=1`.
- [ ] `scrape_samples_scraped` and post-relabeling counts verified reasonable.
- [ ] Numerator and denominator `rate` queries checked **independently** before dividing.
- [ ] `rate()` applied per Counter series **before** `sum()`.
- [ ] Latency-only query selects `le="0.3"` over **all** `_count`.
- [ ] Good-and-fast filters `result="ok"` only in the numerator while keeping all `_count` in denominator.
- [ ] Conditional success-only query filters both sides and is clearly named.
- [ ] Classic `histogram_quantile()` preserves `by(le)`; native avoids float `le`.
- [ ] Zero traffic / NaN surfaces as undefined rather than fake 0.
- [ ] Missing targets/data quality trigger independent alerts, never masked by `or vector(0)`.
- [ ] Recording/alert rules include volume gates without replacing the 30d SLO objective.
- [ ] Raw batch ratios reconcile with rolling PromQL ratios accounting for scrape timing.
- [ ] Production remote backends enforce Prometheus HA deduplication.
- [ ] Queries partition cleanly by route/service/cluster per environment contract.

### 19.5. Rule Tests, Dashboards, and Rollout

- [ ] `promtool check rules sli-rules.yml` integrated in lab/CI.
- [ ] `promtool test rules sli-rules.test.yml` asserts golden `0.7`/`0.5` and `1/6` rate.
- [ ] Negative test fixtures cover missing buckets, bad denominators, zero traffic, and resets.
- [ ] Syntax check passes never conflated with live scrape integration passes.
- [ ] Grafana ratio panels configured with **Percent (0.0–1.0)** or consistent ×100 scaling.
- [ ] Dashboard shows SLO 0.99 target, traffic volume, health/no-data, and latency P95.
- [ ] Dashboard never displays “100% pass” during zero-traffic periods.
- [ ] Error budgets and burn factors calculated accurately from bad fraction and SLO target.
- [ ] Multi-replica canaries verify `0.3` bucket presence uniformly.
- [ ] `instance`/`route` never dropped prior to `rate()` causing series collisions.
- [ ] Native histogram library/backend compatibility audited prior to migration.
- [ ] Remote write, TSDB head series, and cardinality impacts monitored.
- [ ] Owner, version, rollback plan, and scrape data gaps documented.
- [ ] Lab exercises never require restarting or wiping production TSDBs.

### 19.6. Summary Acceptance Matrix

| Evidence | Expected | If Not Met |
|---|---|---|
| 10-fixture raw `_count` | 10 | Check `observe`, dropped events, resets |
| `le="0.3"` total | 7 | Check bounds, units, label grouping |
| `+Inf` total | 10 | Check histogram integrity |
| `_sum` total | 3.14s (within small float error) | Check ms vs seconds |
| `ok`/`error` counts | 7 / 3 | Check outcome semantics |
| Latency-only batch | 70% | Check numerator/denominator |
| Good-and-fast batch | 50% | Check numerator `result` filter |
| Success-only latency | ≈71.43% | Check conditional population |
| Rule unit test latency | 0.7 | Check `rate`, `sum`, `le` |
| Rule unit test good-fast | 0.5 | Check `result` and full denominator |
| Rule unit test throughput | 1/6 req/s | Check fixture interval |
| Lab target | `up=1` | Check config, network, exposition |
| Streaming ratios across scrapes | Near 0.70 and 0.50 | Check replay cadence and windows |
| Idle / zero traffic | Undefined/No data for ratio | Do not blindly zero-fill |
| Cross-replica schema | `0.3` bucket present on all | Halt rollout / fix migration |
| No secrets / unbounded labels | PASS | Fix instrumentation/policy |

### 19.7. Suggested Instructor Grading Rubric

| Category | Max Points | Criteria |
|---|---:|---|
| SLI contract / population | 15 | Clarifies latency-only vs good-fast, windows, no-data |
| Histogram design | 20 | Exact `0.3` bound, units, label budget, invariants |
| Instrumentation + raw fixture | 20 | Working lab, raw 7/10, 5/10, accurate count/sum |
| Prometheus + PromQL | 20 | Scrape health, rate-before-sum, accurate ratios |
| Rules + tests | 15 | Golden `promtool` fixtures, volume/no-traffic gates |
| Dashboards / runbook / rollout | 10 | Grafana units/health, canary, migration safety |
| **Total** | **100** | Passed when key layers hold verifiable evidence |

Grade on **verified results and evidence**, not lines of code or a pretty chart screenshot. If a lab lacks Prometheus or `pip`, mark execution `NOT_RUN` while still grading design, math, and unit definitions on paper — never claim integration PASS without execution.

### 19.8. Final Learner Report Template

~~~text
Project: checkout histogram threshold SLI
Owner / UTC / branch:
Requirement: completed requests <=300ms / 99% over 30d
Interpretation: latency-only vs good-and-fast
Exporter/Prometheus/client library versions:
Classic buckets and labels:
Fixture raw _bucket[0.3], +Inf, _count, _sum:
Expected and actual ratios (batch):
Scrape URL / up / lastError:
Rate windows and streaming evidence:
Recording rule + promtool test results:
Grafana panels / SLO & traffic states:
Zero-traffic handling:
Cardinality estimate and actual sample budget:
Native histogram considerations:
Known uncertainty / WARN / NOT_RUN:
Canary and rollback:
Final decision: PASS / FAIL / PARTIAL
~~~

## 20. Summary and Official References

### 20.1. Five Non-Negotiable Principles

**(1) Pick buckets to match verifiable thresholds.** A classic histogram with `le="0.3"` counts observations ≤300 ms directly; buckets at only 0.2 and 0.5 cannot answer the question exactly.

**(2) Correct ratios share identical populations and windows.** On our fixture: latency-only 7/10, good-and-fast 5/10, success-only 5/7. None of these substitute for the others.

**(3) `rate` first, `sum` second.** Across replicas or Counter resets, compute `sum(rate(_bucket)) / sum(rate(_count))` rather than averaging per-instance ratios.

**(4) Zero traffic or missing metrics are neither SLO passes nor failures.** Maintain separate telemetry health visibility and `up`/absence alerts.

**(5) Code, rules, tests, Grafana, and remote storage share one metric contract.** A polished P95 dashboard cannot salvage instrumentation that drops 500s or logs milliseconds into a seconds histogram.

### 20.2. References

1. [Prometheus — Histograms and Summaries: designing SLI fractions, buckets, native histograms](https://prometheus.io/docs/practices/histograms/)
2. [Prometheus — Metric Types: Counter/Gauge/Histogram/Summary, classic vs native](https://prometheus.io/docs/concepts/metric_types/)
3. [Prometheus — Understanding Metric Types: cumulative histogram buckets](https://prometheus.io/docs/tutorials/understanding_metric_types/)
4. [Prometheus — PromQL Functions: rate, increase, histogram_quantile, histogram_fraction](https://prometheus.io/docs/prometheus/latest/querying/functions/)
5. [Prometheus — PromQL Operators: sum by, binary operations, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
6. [Prometheus — Querying Basics: selectors, range windows, and sample types](https://prometheus.io/docs/prometheus/latest/querying/basics/)
7. [Prometheus — Defining Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus — Unit Testing for Rules: promtool test rules syntax](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
10. [Prometheus — Promtool CLI: check config, check rules, test rules, check metrics](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Configuration: scrape jobs, rule files, metric relabeling, limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
12. [Prometheus — HTTP API: Targets, status/config, queries, rules](https://prometheus.io/docs/prometheus/latest/querying/api/)
13. [Prometheus — Exposition Formats: text, OpenMetrics, protobuf, Content-Type](https://prometheus.io/docs/instrumenting/exposition_formats/)
14. [Prometheus — Instrumentation Best Practices: online serving systems](https://prometheus.io/docs/practices/instrumentation/)
15. [Prometheus — Metric and Label Naming: units, cardinality, label dimensions](https://prometheus.io/docs/practices/naming/)
16. [Prometheus — Data Model: time-series identity](https://prometheus.io/docs/concepts/data_model/)
17. [Prometheus — Jobs and Instances: up, scrape samples, scrape duration](https://prometheus.io/docs/concepts/jobs_instances/)
18. [Prometheus — Native Histograms Specification](https://prometheus.io/docs/specs/native_histograms/)
19. [Prometheus — Storage: TSDB and retention](https://prometheus.io/docs/prometheus/latest/storage/)
20. [Prometheus — Remote Write Tuning](https://prometheus.io/docs/practices/remote_write/)
21. [Prometheus Python Client — Official GitHub](https://github.com/prometheus/client_python)
22. [Prometheus Python Client — Histogram Documentation](https://prometheus.github.io/client_python/instrumenting/histogram/)
23. [Grafana — Prometheus Data Source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
24. [Grafana — Standard Field Options: units/thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
25. [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

### 20.3. Version Scope and Verification

References covering Prometheus, PromQL, client libraries, and Grafana were checked on **2026-12-06**. CLI flags, HTTP content negotiation, native histogram flags, `histogram_fraction` behavior, `promtool` syntax, and client serialization can evolve across releases; before production deployment, verify **your Prometheus version, `promtool --help`, client release, scrape protocol, and remote backend/Grafana compatibility**.

This project supplies **source code and commands for learners to run independently in a lab**; it is not an executed deployment log or runtime record. Numeric figures (`70%`, `50%`, `71.43%`), bucket counts, and rule test expectations are **theoretical outcomes derived from the published fixtures**. When running the lab, attach your own real measurements and clearly separate PASS from NOT_RUN. No operations against real production Prometheus instances, Kubernetes clusters, TSDBs, or remote writes were performed while authoring this lesson.
