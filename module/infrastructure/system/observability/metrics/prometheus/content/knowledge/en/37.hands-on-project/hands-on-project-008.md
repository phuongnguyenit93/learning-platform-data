# Detecting and Fixing Label Designs That Cause Series Explosion

An e-commerce application has steady CPU usage and stable request rates, yet Prometheus consumes ever more RAM, TSDB head series climb continuously, and dashboard latency degrades. An instrumentation change injected **raw paths like `/orders/873615`**, **`order_id`**, or **`user_id`** into Counter and histogram labels. Every new ID spawns additional time series even though operators only care about the **`/orders/{order_id}`** route template.

This lesson is part of the **Comprehensive Hands-On Project** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module. It integrates label design, scraping, service discovery/relabeling, TSDB internals, PromQL, recording/alerting rules, Grafana, and performance/cardinality troubleshooting. This is an end-to-end project: **identify root cause → quantify impact → fix instrumentation at the source → verify data correctness → canary rollout with rollback**.

**Lab scenario:** the synthetic **shop-api** service runs two instances exposing order endpoints. The `BAD` mode puts raw URL paths into the **`route`** label; the `FIXED` mode emits bounded route templates. Learners measure active series counts, series creation rates, samples per scrape, and verify that Counters, classic histograms, and alerts remain accurate.

**Learning objectives**

1. Calculate upper bounds on series counts from the product of label dimensions and explain why observed series can be lower.
2. Distinguish active PromQL series, TSDB head series, series churn, and samples/sec.
3. Locate high-cardinality culprit metrics and labels using PromQL, `/api/v1/status/tsdb` and `/series`, self-metrics, and raw exporter exposition.
4. Remove raw paths, `order_id`, and `user_id` from metric labels while keeping **`job`**, **`instance`**, HTTP method, status code, and normalized route templates intact.
5. Quantify the multiplier from classic histogram buckets, recording rules, and `remote_write` ingestion.
6. Choose the right remediation layer: application instrumentation first, conditional temporary metric relabeling only when warranted, and understanding why recording rules never cut local raw series.
7. Build dashboard and alert checks safeguarding throughput and latency after the fix.
8. Present before-and-after results, canary gates, rollback constraints, and TSDB head behavior after remediation.

## 1. Problem Statement, Scope, and Acceptance Criteria

### 1.1. Lab Architecture

~~~mermaid
flowchart LR
  Client["Synthetic HTTP requests"] --> A["shop-api A :8001"]
  Client --> B["shop-api B :8002"]
  A -->|/metrics| P["Prometheus :9090"]
  B -->|/metrics| P
  P --> D["PromQL/TSDB diagnostics"]
  P --> R["Recording + alerting rules"]
  D --> G["Grafana (optional)"]
~~~

Ports and hosts above apply strictly to an isolated test environment. **Never enable `BAD` mode against production monitoring**, never embed real customer identifiers, and never generate millions of label values without proper lab capacity budgets.

### 1.2. Learner Tasks

- **Baseline survey:** gather baseline self-metrics and series counts per metric and label.
- **Root-cause trace:** confirm raw order IDs live in the `route` label and identify the affected metric family.
- **Quantification:** compute cardinality and sample-ingestion differences with explicit model assumptions.
- **Remediation:** emit normalized route templates, keep bounded statuses/methods, and preserve separate instance identities.
- **Verification:** verify request counts/`rate`, histogram quantiles, required metrics, and alerting rules.
- **Rollout:** define staging/canary GO/HOLD/NO-GO gates, before/after metrics, and rollback strategy.
- **Reporting:** record actual measurements or mark `NOT RUN` — never report calculated estimates as live observed telemetry.

### 1.3. Success Criteria

| Check | Requirement |
|---|---|
| Culprit isolated | Raw URL / order ID surfaced as monotonically growing label values |
| Bounded new design | `route` label holds strictly controlled route template names |
| Source identity kept | Instances A and B keep distinct `instance` labels rather than merging |
| Target family shrinks | Under comparable traffic, series count for the target metric drops sharply |
| Churn drops | Series creation rate no longer scales with new order IDs |
| Throughput accurate | Request Counter grows per request; `rate` returns requests/sec |
| Latency accurate | Classic histogram buckets/count/sum and `histogram_quantile` stay valid |
| Zero coverage loss | `up`, mandatory metrics, alerts, and dashboard queries retain data |
| Safe rollout | Documented baseline, canary guardrails, approval, and rollback |
| Reproducible evidence | Saved time ranges, versions, queries, label contracts, and outputs |

### 1.4. Common Misconception: Head Series Do Not Drop Instantly

When flipping from `BAD` to `FIXED` inside **the same TSDB**, older series stay in head/index structures temporarily even after exporters stop emitting them. Do **not check `prometheus_tsdb_head_series` 10 seconds after deploying** and declare the fix broken.

Instead, use **two separate lab TSDB directories** under identical traffic, or monitor *active PromQL series* alongside *series creation rate* over multiple scrapes and head compaction/GC lifecycles. **Never delete production TSDBs** just to make charts drop faster.

### 1.5. Prerequisites

- Python 3 with `prometheus_client` installed in a lab environment.
- Matching Prometheus server and `promtool` versions.
- Terminal, `curl`, HTTP API read access, and bounded lab RAM/disk.
- Prometheus expression browser; Grafana is optional.
- A dedicated learner lab directory outside the curriculum repository.

Code and YAML snippets here are **examples for learners to build in their lab**; this authoring step writes only this Markdown guide without executing apps or creating auxiliary files.

## 2. Theory Needed to Solve the Problem

### 2.1. Series Identity

Prometheus identifies each time series uniquely by metric name plus its full set of label key-value pairs. These two lines:

~~~text
shop_http_requests_total{method="GET",route="/orders/1",code="200"} 1
shop_http_requests_total{method="GET",route="/orders/2",code="200"} 1
~~~

create **two distinct time series**, not two samples of one series. Prometheus does not infer that both URLs match a single route pattern.

### 2.2. Multiplicative Cardinality Growth

For `I` instances, `M` methods, `R` route values, and `C` response codes:

\[
S_\mathrm{upper}=I\times M\times R\times C
\]

Example with **I=4**, **M=2**, **C=3**, **R_BAD=500**, **R_FIXED=10**:

\[
S_\mathrm{BAD}=4\times 2\times 3\times 500=12{,}000
\]

\[
S_\mathrm{FIXED}=4\times 2\times 3\times 10=240
\]

That yields a **98%** upper-bound reduction. Real counts stay lower if not every method/code/route combination occurs; these numbers are model calculations, not live Prometheus telemetry.

### 2.3. Classic Histograms Multiply Series Counts

Suppose a classic histogram emits **10 bucket series** (including `+Inf`), plus **`_sum`** and **`_count`**, totaling **12 series per labelset**. Across 12,000 label combinations, one histogram family reaches **144,000 series**; across 240 combinations, **2,880 series**.

This multiplier applies to **classic histograms**. Native histograms pack buckets differently and do not create separate `le` float series.

### 2.4. Series Count ≠ Samples/Day

If `N` series stay active continuously under 15s scraping, theoretical daily samples equal:

\[
samples/day=N\times\frac{86400}{15}=N\times5760
\]

`N=12,000` generates **69,120,000 samples/day**; `N=240` generates **1,382,400 samples/day**. This idealized formula assumes every series stays exposed on every scrape. Raw order IDs arrive unevenly and churn constantly, so measure live sample counts directly rather than treating the product as measured production data.

### 2.5. Distinguishing Four Key Quantities

| Quantity | Meaning | Not Equivalent To |
|---|---|---|
| Instant-vector series count | Series matched by an instant selector at timestamp `T` | All historical series |
| TSDB head series | Series currently held in TSDB head | Exact active app series at `T` |
| Head series created/removed rate | Lifecycle churn rate inside TSDB head | Request rate/sec |
| Samples ingested/sec | Samples actually scraped/appended | Active series count or user RPS |

Continuously changing labels create **churn** and index metadata bloat; a new label value does not automatically emit samples at every scrape depending on metric retention in the exporter process.

### 2.6. Label Budgets and Hidden Costs

Every series consumes metadata structures, WAL/chunk/index storage, RAM/CPU, and query/remote-write capacity. Exact footprints vary by Prometheus release, retention, histogram mode, label string lengths, and churn rate. **Never cite a fixed bytes-per-series constant** to promise exact RAM or disk savings without benchmarking.

### 2.7. Safe vs Dangerous Labels

| Label | Growth Profile | Recommendation |
|---|---|---|
| `order_id`, `customer_id`, `user_id` | Grows per business entity | Never put in metric labels |
| `trace_id`, `request_id` | Unique per request | Use distributed tracing / exemplars instead |
| Raw URL, query string | Grows per ID and query parameter | Use normalized route templates; drop query strings |
| `method`, `status_class` | Small, bounded set | Generally safe |
| Normalized route template | Bounded by router config | Safe when matched routes are controlled |
| `job`, `instance` | Stable per scrape target | Preserve distinct target identity |
| `cluster`, `namespace`, `replica` | Topology-bounded | Keep per HA/multi-tenant contract |
| Random UUID / hash per scrape | Unbounded | Never inject hashes to dodge limits |

Prometheus excels at **aggregated metrics with bounded labels**. Per-order or per-user diagnostics belong in structured logs, traces, or event stores — not time-series labels.

## 3. Building the `BAD` and `FIXED` Lab Application

### 3.1. Lab File Layout for Learners

~~~text
shop-cardinality-lab/
  shop_app.py
  prometheus.yml
  rules.yml
  rules_test.yml
  evidence/
~~~

This is a **lab workspace guide**, not a request to modify files outside the assigned Markdown path. Create these inside an isolated workspace under your own permissions, never mixing with production TSDBs.

### 3.2. Installing Dependencies in a Virtual Environment

On Linux/macOS with Python 3:

~~~bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install prometheus-client
~~~

Pin library versions in reproducible runs and log them in your report. PowerShell/Windows activation paths differ, while instrumentation behavior stays identical.

### 3.3. Contents of Two-Mode `shop_app.py`

A minimal HTTP exporter using **Counter** and **classic Histogram** from `prometheus_client`:

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)

MODE = os.getenv("CARDINALITY_MODE", "bad")
PORT = int(os.getenv("PORT", "8001"))

if MODE not in ("bad", "fixed"):
    raise ValueError("CARDINALITY_MODE must be bad or fixed")

REQUESTS = Counter(
    "shop_http_requests_total",
    "Count of shop API requests",
    ["method", "route", "code"],
)
DURATION = Histogram(
    "shop_http_request_duration_seconds",
    "Shop API request duration in seconds",
    ["method", "route", "code"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        raw_path = urlsplit(self.path).path

        if raw_path == "/metrics":
            body = generate_latest()
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        start = time.perf_counter()

        if raw_path.startswith("/orders/") and len(raw_path) > 8:
            route_template = "/orders/{order_id}"
            code = 200
        elif raw_path == "/health":
            route_template = "/health"
            code = 200
        else:
            route_template = "/unmatched"
            code = 404

        route_label = (
            raw_path if MODE == "bad" else route_template
        )

        # Tiny synthetic workload for histogram observations.
        time.sleep(0.012 + (len(raw_path) % 5) * 0.004)

        REQUESTS.labels(
            method="GET", route=route_label, code=str(code)
        ).inc()
        DURATION.labels(
            method="GET", route=route_label, code=str(code)
        ).observe(time.perf_counter() - start)

        body = b"shop-api lab response\n"
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Keep the terminal readable during the controlled lab.
        return


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    print("shop-api", MODE, "listening on", PORT, flush=True)
    server.serve_forever()
~~~

**Why does this reproduce the bug cleanly?** For every `GET /orders/<ID>` in `bad` mode, `raw_path` enters `route`, allocating fresh `REQUESTS` and `DURATION` children per ID. In `fixed` mode, all IDs collapse onto `/orders/{order_id}`, halting ID-driven growth.

**Implementation note:** `prometheus_client` may also emit `_created` auxiliary gauges per Counter/Histogram child plus default Python/process metrics depending on library version. Consequently, total series scraped per job exceed simple `_total` + `_bucket`/`_sum`/`_count` sums; separate metric families carefully during benchmarks.

### 3.4. Excluding `/metrics` from Business Request Counters

`/metrics` returns before calling `REQUESTS.inc()` and `DURATION.observe()` so Prometheus scrape polling never inflates user request metrics.

### 3.5. Running Two Instances on the Lab Host

In two separate activated terminals:

~~~bash
CARDINALITY_MODE=bad PORT=8001 python shop_app.py
~~~

~~~bash
CARDINALITY_MODE=bad PORT=8002 python shop_app.py
~~~

Binding to `127.0.0.1` avoids public exposure. If Prometheus runs inside Docker or remotely, configure secure container/network binding intentionally — remember **a container's `localhost` is not the host's `localhost`**.

### 3.6. Checking Raw Exporter Exposition

~~~bash
curl -fsS 'http://127.0.0.1:8001/health'
curl -fsS 'http://127.0.0.1:8001/orders/101'
curl -fsS 'http://127.0.0.1:8001/orders/102'
curl -fsS 'http://127.0.0.1:8001/metrics'
~~~

In `BAD` mode, expect series such as:

~~~text
shop_http_requests_total{method="GET",route="/orders/101",code="200"} 1
shop_http_requests_total{method="GET",route="/orders/102",code="200"} 1
~~~

This snippet illustrates target lines only, not full `/metrics` output or exact label ordering. Never present unexecuted snippets as observed runtime evidence.

### 3.7. Switching to `FIXED` Mode

Stop both `BAD` lab processes cleanly, then restart them on the same ports with `FIXED` mode:

~~~bash
CARDINALITY_MODE=fixed PORT=8001 python shop_app.py
~~~

~~~bash
CARDINALITY_MODE=fixed PORT=8002 python shop_app.py
~~~

Replay `/orders/101` and `/orders/102`; expect a single shared labelset:

~~~text
shop_http_requests_total{
  method="GET",route="/orders/{order_id}",code="200"
} 2
~~~

Across two separate instances, each process tracks its own requests while Prometheus keeps both series separate via differing `instance` labels.

### 3.8. Real-World Router Caution

In production apps:

- Extract **route templates directly from the web framework's router** (e.g., `/orders/{order_id}`), not speculative regexes.
- Collapse unmatched routes into a single bounded value such as `/unmatched`, never raw 404 URLs.
- Never put query strings, emails, or auth tokens into labels.
- Follow framework patterns for nested paths.
- Review multi-tenant URL schemes carefully — thousands of `tenant_id` values also cause high cardinality.
- Never collapse endpoints with **divergent SLO semantics** into one bucket solely to shrink series counts.

## 4. Configuring Lab Prometheus and Generating Load

### 4.1. Minimal `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: shop-api
    static_configs:
      - targets:
          - "127.0.0.1:8001"
          - "127.0.0.1:8002"
~~~

Prometheus defaults `metrics_path` to `/metrics`. Distinct ports assign distinct `instance` labels; **never** rewrite both targets to identical `instance` values via target relabeling, as that creates TSDB identity collisions.

### 4.2. Validating Config and Starting an Isolated Lab TSDB

~~~bash
promtool --version
promtool check config prometheus.yml
~~~

Run strictly in your lab directory (assuming `prometheus` is on `PATH`):

~~~bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./lab-tsdb-bad \
  --web.listen-address=127.0.0.1:9090
~~~

**Critical safety check:** `./lab-tsdb-bad` must belong strictly to your lab, never production storage. To run a clean side-by-side comparison without waiting for staleness/head GC, stop Prometheus and launch `FIXED` mode pointing to a separate `--storage.tsdb.path=./lab-tsdb-fixed` under identical traffic.

### 4.3. Checking Targets

Verify scrape health before testing load:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Both `shop-api` targets should read `health="up"`. If either is down, fix listeners, firewalls, or networking before diagnosing cardinality.

### 4.4. Generating 250 Distinct Order IDs per Instance

Linux/macOS shell loop:

~~~bash
for i in $(seq 1 250); do
  curl -fsS "http://127.0.0.1:8001/orders/$i" >/dev/null
  curl -fsS "http://127.0.0.1:8002/orders/$i" >/dev/null
done
~~~

This issues **500 HTTP requests** (250 per instance). Under `BAD`, each instance allocates 250 distinct `route` label values across Counter and histogram families; under `FIXED`, both use **one** route template label for all 250 calls per instance.

**Load limit:** lower 250 to 30–50 on constrained lab hardware; never scale up to millions without explicit capacity limits and authorization.

### 4.5. Repeating Balanced Traffic to Verify Throughput

After unique IDs, send repeated traffic to an existing ID:

~~~bash
for i in $(seq 1 20); do
  curl -fsS "http://127.0.0.1:8001/orders/1" >/dev/null
  curl -fsS "http://127.0.0.1:8002/orders/1" >/dev/null
done
~~~

Under `BAD`, `/orders/1` increments its isolated Counter child; under `FIXED`, it increments the shared `/orders/{order_id}` Counter. **Total request sums across both instances** remain identical across modes for equal HTTP call counts.

### 4.6. Wait Through Multiple Scrapes Before Comparing

Allow **several fresh scrape cycles** after generating load before running PromQL comparisons. New Counter series need at least two samples in range for `rate()` to emit results, and mode restarts introduce Counter resets and lookback overlaps.

### 4.7. Two Valid Comparison Methods

**Method A — Two separate lab TSDBs:** Run `BAD` and `FIXED` in separate isolated storage paths under identical loads, then compare series totals and metric families after warm-up scrapes while noting run variance.

**Method B — Single continuous TSDB:** Keep targets running, switch `BAD → FIXED`, and track instant PromQL series, `prometheus_tsdb_head_series_created_total`, `removed_total`, and route label counts post-cutover — without expecting instant drops in `prometheus_tsdb_head_series`.

Never treat both methods as identical, since restarts, discovery timings, and head retention behave differently.

## 5. Diagnosing Series Counts via PromQL

### 5.1. Active Series Matched in an Instant Vector

~~~promql
count(shop_http_requests_total{job="shop-api"})
~~~

Counts active **Counter series** matched at evaluation time — excluding histogram `_bucket`/`_count`/`_sum` and stale historical series.

### 5.2. Series per Instance

~~~promql
count by (instance) (
  shop_http_requests_total{job="shop-api"}
)
~~~

Under `BAD`, per-instance counts grow alongside distinct URLs called; under `FIXED`, they stay tiny and bound to actual normalized routes/methods/codes.

### 5.3. Distinct Observed `route` Values

~~~promql
count(
  count by (route) (
    shop_http_requests_total{job="shop-api"}
  )
)
~~~

After 250 IDs in `BAD`, expect ~**250 distinct route values** (plus `/health` or `/unmatched` if invoked); in `FIXED`, orders collapse to one template value.

**Caution:** series missing `route` collapse into one empty group; always check against label contracts. Note this counts active instant-selected values only, not stale history.

### 5.4. Top Metric Families by Active Series Count

~~~promql
topk(
  15,
  count by (__name__) ({job="shop-api"})
)
~~~

Shows the **top 15 active metric names** inside `job="shop-api"`. In `BAD`, `_bucket` outnumbers `_total` heavily. Run once samples are scraped.

### 5.5. Series Distribution by `route`

~~~promql
count by (route) (
  shop_http_requests_total{job="shop-api"}
)
~~~

Hundreds of distinct routes holding one or two combinations each signals dynamic path leakage. Never run `topk(10, count by(route)(...))` and mistake 10 rows for the full route inventory.

### 5.6. Histogram Bucket Series Count

~~~promql
count(
  shop_http_request_duration_seconds_bucket{job="shop-api"}
)
~~~

With 10 `le` bounds per labelset, bucket series multiply total combinations **by 10** (excluding `_count`, `_sum`, and `_created`) — magnifying high-cardinality explosions dramatically.

### 5.7. Series per Bucket Boundary

~~~promql
count by (le) (
  shop_http_request_duration_seconds_bucket{job="shop-api"}
)
~~~

Each `le` bound maintains independent time series across all remaining labels. Preserve uniform cumulative `le` boundaries when fixing instrumentation.

## 6. Investigating with TSDB Self-Metrics and HTTP APIs

### 6.1. Server-Wide Head Series

~~~promql
prometheus_tsdb_head_series{job="prometheus-self"}
~~~

Counts total series inside the **entire Prometheus process head**, spanning all jobs and recording rules rather than `shop-api` alone. Use as a global guardrail, never in place of metric-specific queries.

### 6.2. Series Creation and Removal Churn

~~~promql
rate(
  prometheus_tsdb_head_series_created_total{
    job="prometheus-self"
  }[5m]
)
~~~

~~~promql
rate(
  prometheus_tsdb_head_series_removed_total{
    job="prometheus-self"
  }[5m]
)
~~~

Both Counters track head lifecycle churn rather than HTTP request rates. Persistent head creation spikes under steady user traffic point strongly to unbounded label growth.

Removal rates need not jump right after remediation; track churn over full lifecycle windows alongside active selectors and head size.

### 6.3. Comparing Scraped vs Post-Relabel Samples

~~~promql
scrape_samples_scraped{job="shop-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="shop-api"}
~~~

Without relabeling, both Gauges closely match. In our Python app, created Counter/histogram children remain in memory until process restart, so a single post-250-request scrape continues exporting all 250 routes until restarted.

### 6.4. TSDB Head Cardinality HTTP API

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
~~~

Typical fields returned:

- **`headStats.numSeries`**: series currently in head.
- **`seriesCountByMetricName`**: top metric families by series count.
- **`labelValueCountByLabelName`**: distinct values per label name.
- **`seriesCountByLabelValuePair`**: top `label=value` pairs.
- **`memoryInBytesByLabelName`**: byte length sum of label values per label name — **not** direct Go process heap RAM per label.

Field structures can shift slightly across Prometheus releases; log versions alongside output. Raise `limit` or run targeted PromQL selectors if truncated top-20 lists omit your metric rather than assuming the metric is absent.

### 6.5. Inspecting Complete Labelsets via `/api/v1/series`

~~~bash
curl -fsSG \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode \
  'match[]=shop_http_requests_total{job="shop-api"}'
~~~

Returns full matching labelsets (huge during `BAD` runs). Bound ranges and limits where supported rather than dumping millions of labels into logs, noting `/series` includes historical labelsets within the queried window even if currently stale.

### 6.6. Querying Distinct `route` Label Values

~~~bash
curl -fsSG \
  'http://127.0.0.1:9090/api/v1/label/route/values' \
  --data-urlencode \
  'match[]=shop_http_requests_total{job="shop-api"}'
~~~

Expect `/orders/1, /orders/2, ...` under `BAD` and `/orders/{order_id}, /health, /unmatched` under `FIXED`. Note `/label/<name>/values` can still return older values within time bounds even after series turn stale; cross-check against instant PromQL for current state.

### 6.7. Capturing Direct Query API Evidence

~~~bash
curl -fsSG \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=count(shop_http_requests_total{job="shop-api"})'
~~~

Log query string, UTC timestamp, and response per step. Separate empty results caused by **down exporters** vs wrong selectors vs unscraped intervals.

### 6.8. Offline Analysis with `promtool tsdb analyze`

Against a stopped lab TSDB or clean snapshot copy:

~~~bash
promtool tsdb analyze --limit=20 ./lab-tsdb-bad
~~~

Per `promtool` docs, `tsdb analyze` inspects persisted TSDB **blocks** for churn, label-pair cardinality, and compaction stats — which may differ from active in-memory head blocks and may show no blocks in short runs. Never point it carelessly at active production TSDB directories.

### 6.9. Choosing the Right Evidence to Pinpoint the Culprit

| Question | Best Source | Limitation |
|---|---|---|
| Is server-wide head series climbing? | `prometheus_tsdb_head_series` | Spans all jobs, not just `shop-api` |
| Are new series continuously created? | `head_series_created_total` rate | Server-wide unless single job |
| Which metric dominates? | `/status/tsdb` or `count by(__name__)` | Top-N lists truncate long tails |
| How many routes are active right now? | `count(count by(route)(metric))` | Covers instant-selected series only |
| Are IDs inside raw labels? | `/metrics` or `/api/v1/series` | Large responses in `BAD` mode |
| Did scrape payload size change? | `scrape_samples_scraped` | Does not verify label correctness |
| Block-level churn & label pairs? | `promtool tsdb analyze` | Offline, persisted blocks only |
| Did query performance improve? | Query durations / query metrics | Sensitive to unrelated host load |

### 6.10. Verifying Both Instances Remain Distinct

~~~promql
count by (instance) (
  shop_http_requests_total{job="shop-api"}
)
~~~

~~~promql
count(
  count by (instance) (
    shop_http_requests_total{job="shop-api"}
  )
)
~~~

Once both instances emit Counters, the second query must read `2`. **Never drop `instance` via `labeldrop`** — independent targets would collide inside identical TSDB series.

## 7. Quantifying Impact and Verifying Data Correctness

### 7.1. Exact Model for 250 IDs/Instance

For 2 instances, 1 method (`GET`), 1 code (`200`), and **250 distinct order IDs per instance**, `BAD` label combinations equal:

\[
S_\mathrm{combinations,BAD}=2\times250=500
\]

Under `FIXED` for orders alone:

\[
S_\mathrm{combinations,FIXED}=2\times1=2
\]

Counting **1 Counter `_total`** plus **1 classic histogram (10 buckets + `_count` + `_sum`)**, theoretical core time series equal:

\[
S_\mathrm{BAD,core}=500\times(1+10+2)=6500
\]

\[
S_\mathrm{FIXED,core}=2\times(1+10+2)=26
\]

That eliminates **6,474 core series** (**99.6%**) under equivalent route traffic — **excluding** `_created`, runtime metrics, or `/health` endpoints.

### 7.2. Interpreting Large Percentages Accurately

250 unique IDs allocate 250 Counter children and 250 histogram children per instance, versus 1 each under `FIXED`. The **6500 / 26 = 250×** ratio reflects distinct ID volume, not 250× request throughput.

**Lower cardinality never means fewer requests served.** `FIXED` still records every Counter increment and histogram observation for all 500 HTTP calls.

### 7.3. Checking Total Counter Volume in PromQL

~~~promql
sum(
  shop_http_requests_total{job="shop-api",code="200"}
)
~~~

Sums cumulative counts since current process startup. Under clean matching fixtures with zero restarts, totals match across `BAD` and `FIXED`. In real runs, account for `/health` probes, restarts, and scrape timing against load-generator logs rather than assuming exact equality with `500` blindly.

### 7.4. Checking Request Throughput

~~~promql
sum by (job) (
  rate(
    shop_http_requests_total{
      job="shop-api",code="200"
    }[5m]
  )
)
~~~

Apply **`rate` before `sum`**, especially across independently restarting instances. Note a Counter child created for a one-off raw order ID gets only one sample initially and misses `rate()` — meaning `BAD` mode can even **undercount** short-lived single-request IDs during rate queries.

### 7.5. Preserving `le` in Histogram Quantiles

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      shop_http_request_duration_seconds_bucket{
        job="shop-api"
      }[5m]
    )
  )
)
~~~

Classic histograms **must keep `le`** in aggregation before `histogram_quantile`. Under `FIXED`, `route` focuses cleanly on templates instead of exploding across hundreds of expensive raw URL groups. Remember bucket-interpolated quantiles are **estimates**, not exact raw percentiles.

### 7.6. Tracking Latency Observation Count

~~~promql
sum(
  rate(
    shop_http_request_duration_seconds_count{
      job="shop-api"
    }[5m]
  )
)
~~~

With matching scopes and one observation per request, histogram `_count` rate closely matches total request Counter rate (allowing slight boundary/restart jitter).

### 7.7. Steady-State Daily Sample Cost

If all 6,500 core series stay exposed on every 15s scrape for 24 hours:

\[
6500\times 5760=37{,}440{,}000\ samples/day
\]

With 26 core series:

\[
26\times5760=149{,}760\ samples/day
\]

A difference of **37,290,240 samples/day** in the steady-state model (excluding churn, mid-day starts, or failed scrapes).

### 7.8. Never Convert Series Count Blindly into Disk Bytes

Counters, histogram buckets, long raw URL labels, WAL, index blocks, compression, and retention incur differing costs. Measure actual **sample counts, TSDB storage bytes, RAM, CPU, and query latency** in your lab instead of claiming “99.6% fewer series = 99.6% less RAM/disk”.

### 7.9. Why Older `BAD` Series Linger in the TSDB Head

Post-restart in `FIXED`, Prometheus writes staleness markers for vanished `BAD` series, hiding them from instant queries (`shop_http_requests_total`), while head metadata and chunks persist until compaction/GC clears them. Expect self-metric head series to decline gradually rather than immediately.

### 7.10. Before / After Comparison Table

| Metric | `BAD` Expected / Measured | `FIXED` Expected / Measured | Notes |
|---|---|---|---|
| Active distinct `route` values | ~250 + optional routes | ~1 + optional routes | Depends on fixture |
| Order Counter series | ~500 | ~2 | Two instances |
| Order classic histogram core series | ~6000 | ~24 | 12 series/combination |
| Total order core series | ~6500 | ~26 | Excludes `_created`/runtime |
| Server-wide head series | **Measure live** | **Measure live** | Includes other metrics |
| Head series created/sec | **Measure live** | **Measure live** | Churn rate |
| Post-relabel scrape samples | **Measure live** | **Measure live** | Exporter-dependent |
| Request rate | Compare vs load | Compare vs load | Semantic check |
| Latency p95 | Verify query | Verify query | Histogram health |
| TSDB memory / disk | **Measure live** | **Measure live** | No universal byte constant |

If not executed live, mark “Measure live” cells **`NOT RUN`** rather than inventing numbers.

## 8. Fixing at the Source vs Temporary Workarounds

### 8.1. The Right Fix: Router-Provided Templates

Change application instrumentation from:

~~~python
# BAD: labels vary with each customer/order ID
route_label = raw_path
~~~

to:

~~~python
# FIXED: router-derived normalized label
route_label = route_template
~~~

Pull `route_template` directly from the framework router after matching (e.g., `/orders/{order_id}`, `/users/{user_id}/orders`) rather than fragile ad-hoc regexes.

### 8.2. When to Collapse Status Codes into Classes?

When exact codes aren't needed, switching `code` to bounded `status_class`:

~~~text
status_class="2xx"
status_class="4xx"
status_class="5xx"
~~~

shrinks cardinality further — yet merging all `4xx` loses visibility into `429` rate limits vs `404`s. Audit SLOs, alerts, and security dashboards before collapsing status codes.

### 8.3. Never Use `labeldrop` on `route` as a Default Fix

Risky relabel rule across multi-route Counters:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: route
~~~

Dropping `route` **does not sum** series sharing method/code/instance — it collapses separate Counter children into duplicate TSDB identities, triggering timestamp conflicts and corrupted values. **Destroying series identity is not aggregation.**

### 8.4. Never Use `replace` Relabeling to Merge Raw Paths Without Collision Checks

~~~yaml
metric_relabel_configs:
  - source_labels: [route]
    regex: '/orders/[^/]+'
    target_label: route
    replacement: '/orders/{order_id}'
    action: replace
~~~

Shown strictly as an **anti-pattern warning**: rewriting raw labels into one template during ingestion collides hundreds of separate raw Counter streams onto identical timestamps, dropping or scrambling values.

**Right approach:** normalize routes inside the app *before* allocating Counter/histogram series. If emergency shedding is required during an incident, drop an entire approved non-critical debug metric family cleanly rather than merging Counter series via relabeling.

### 8.5. Using `metric_relabel_configs` to Drop Non-Essential Families Temporarily

For a confirmed non-SLO **debug** metric, a time-bound ingestion drop looks like:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'shop_debug_order_event_total'
    action: drop
~~~

This drops the **entire metric family** at ingestion as a temporary emergency stopgap with owner, expiry, and change approval — never apply it to `shop_http_request_duration_seconds_*` if latency SLOs depend on it.

### 8.6. Recording Rules Never Eliminate Raw TSDB Cardinality

Adding:

~~~yaml
groups:
  - name: shop-recordings
    interval: 1m
    rules:
      - record: job:shop_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(
              shop_http_requests_total{job="shop-api"}[5m]
            )
          )
~~~

speeds up **downstream queries** via fewer output series, yet all raw `BAD` series still enter local TSDB, consuming memory, index, and churn — plus extra CPU for rule evaluation. Never rely on recording rules as a cardinality fix.

### 8.7. `write_relabel_configs` Only Trims Outbound Remote Writes

`write_relabel_configs` filters outbound samples sent to remote storage without shrinking **local TSDB** ingestion, scraping, or head RAM.

### 8.8. Label Changes Are Metric Contract Changes

Switching from `route="/orders/101"` to `route="/orders/{order_id}"` implies:

- Dashboards filtering raw order IDs stop matching and must be updated.
- Rules grouping `by(route)` emit fewer series.
- Charts previously plotting 250 thin lines merge into one combined template line.
- Reinitialized Counter children inside apps reset (handled cleanly by `rate` once 2 samples exist).
- Range queries spanning cutover temporarily show both old and new labels.
- Historical TSDB blocks keep old raw labels until retention expires.

Plan migrations, dashboard updates, and cutover timestamps cleanly together.

### 8.9. Never Disguise Unbounded Labels with Hashes or Random UUIDs

Replacing `order_id` with `sha256(order_id)` or per-scrape UUIDs **does not lower cardinality**: unique inputs still produce unique series. Hashing slightly addresses length/PII exposure while leaving TSDB series growth untouched.

### 8.10. Balancing Boundedness with Diagnostic Power

Three bounded labels can still explode if their product is huge; conversely, stripping every label blinds debugging. Balance using:

1. Exact SLO and runbook queries needed.
2. Root-cause grouping dimensions required.
3. Worst-case multiplicative upper bound at peak fleet size.
4. Synthetic and production-like canary measurements.
5. Guardrail alerts on label cardinality and head churn.

## 9. Guardrails with Recording Rules, Alerts, and Unit Tests

### 9.1. Dual Cardinality Guardrails

In the lab, monitor both:

- **Observed distinct `route` values** on the target metric family.
- **Server-wide head series creation rate** via Prometheus self-metrics.
- **Per-family series counts** against budgets.
- **Mandatory metric presence** so fixes never silently erase SLO series.

No single alert covers all failure modes — remember instant route counting misses stale historical series, so track TSDB churn too.

### 9.2. Lab `rules.yml`

~~~yaml
groups:
  - name: shop-cardinality-lab
    interval: 1m
    rules:
      - record: job:shop_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(
              shop_http_requests_total{job="shop-api"}[5m]
            )
          )

      - alert: ShopApiRouteCardinalityHigh
        expr: |
          count(
            count by (route) (
              shop_http_requests_total{job="shop-api"}
            )
          ) > 2
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "shop-api has too many current route label values"

      - alert: ShopApiMetricsMissing
        expr: |
          absent(shop_http_requests_total{job="shop-api"})
        for: 2m
        labels:
          severity: critical
          team: platform
        annotations:
          summary: "shop-api request Counter is missing"
~~~

Threshold **`> 2`** fits this lab where `FIXED` emits one orders template (and optionally `/health`). In production, set limits from router route inventories and capacity budgets rather than hardcoding `2`.

Note `absent` fires only when **every matching series disappears**; pair with expected target inventory and `up` checks to catch single-instance losses.

### 9.3. Referencing `rules.yml` from `prometheus.yml`

Add at top level alongside `global` and `scrape_configs`:

~~~yaml
rule_files:
  - rules.yml
~~~

Keep only one top-level `rule_files` key per YAML file.

### 9.4. Why Recording Rules Compute `rate` Before `sum`

Because each instance restarts Counters independently, aggregate with:

~~~promql
sum by (job) (
  rate(shop_http_requests_total{job="shop-api"}[5m])
)
~~~

Never sum raw Counters across instances before `rate`, even after `FIXED` lowers cardinality.

### 9.5. Unit Testing Cardinality Alerts

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: bad-routes-trigger-cardinality-alert
    interval: 1m
    input_series:
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/101",code="200"}'
        values: '1+1x3'
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/102",code="200"}'
        values: '1+1x3'
      - series: 'shop_http_requests_total{job="shop-api",instance="b",method="GET",route="/orders/103",code="200"}'
        values: '1+1x3'

    alert_rule_test:
      - eval_time: 0m
        alertname: ShopApiRouteCardinalityHigh
        exp_alerts: []

      - eval_time: 1m
        alertname: ShopApiRouteCardinalityHigh
        exp_alerts:
          - exp_labels:
              severity: warning
              team: platform
            exp_annotations:
              summary: "shop-api has too many current route label values"

  - name: normalized-route-stays-below-alert-threshold
    interval: 1m
    input_series:
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+2x4'
      - series: 'shop_http_requests_total{job="shop-api",instance="b",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+3x4'

    alert_rule_test:
      - eval_time: 3m
        alertname: ShopApiRouteCardinalityHigh
        exp_alerts: []
~~~

Both test groups run isolated: `BAD` holds 3 distinct routes (`> 2` at `t0`), firing at `t1` past `for: 1m`; `FIXED` stays at 1 route across both instances and never fires.

### 9.6. Testing Recorded Rate Outputs

Append this third group inside `rules_test.yml`:

~~~yaml
  - name: normalized-request-rate
    interval: 1m
    input_series:
      - series: 'shop_http_requests_total{job="shop-api",instance="a",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+120x8'
      - series: 'shop_http_requests_total{job="shop-api",instance="b",method="GET",route="/orders/{order_id}",code="200"}'
        values: '0+60x8'

    promql_expr_test:
      - expr: 'job:shop_http_requests:rate5m{job="shop-api"}'
        eval_time: 5m
        exp_samples:
          - labels: 'job:shop_http_requests:rate5m{job="shop-api"}'
            value: 3
~~~

At 120/min (`2/s`) + 60/min (`1/s`), the recording rule asserts `value: 3` alongside exact metric name and `{job="shop-api"}` labelset.

**Note:** Sections 9.5 and 9.6 combine into **one** `rules_test.yml` file under a single `tests:` list with matching indentation.

### 9.7. Running `promtool` Validation in Your Lab

~~~bash
promtool --version
promtool check config prometheus.yml
promtool check rules rules.yml
promtool test rules rules_test.yml
~~~

Passing static checks never guarantees live exporters emit normalized labels — verify raw `/metrics` and live PromQL afterward.

### 9.8. Self-Monitoring Alert for Head Series Creation Spikes

~~~yaml
- alert: PrometheusHeadSeriesCreationSpike
  expr: |
    rate(
      prometheus_tsdb_head_series_created_total{
        job="prometheus-self"
      }[5m]
    ) > 50
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Prometheus head is creating series rapidly"
~~~

`50 series/s` is illustrative; tune per cluster scale and remember this measures **all jobs combined**, requiring TSDB API drill-downs to isolate the offending job/metric.

### 9.9. Protecting Dashboard Contracts Post-Fix

Post-`FIXED` throughput query:

~~~promql
sum by (route) (
  rate(
    shop_http_requests_total{job="shop-api"}[5m]
  )
)
~~~

Latency p95 query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      shop_http_request_duration_seconds_bucket{
        job="shop-api"
      }[5m]
    )
  )
)
~~~

In `FIXED`, `route="/orders/{order_id}"` renders one unified series rather than hundreds of raw order lines. Audit dashboards to drop stale filters like `route="/orders/101"` and never use raw Counter sums for rate panels.

### 9.10. Never Treat Missing Series as `rate = 0`

When broken relabeling or bad deploys wipe metrics, `or vector(0)` turns blank panels into fake `0 req/s`, hiding telemetry loss. Keep separate metric-absence and target-coverage alerts active.

## 10. Phased Rollout of the Label Fix

### 10.1. Pre-Change Record

~~~text
Change ID:
Service: shop-api
Prometheus and client library version:
Problem: route contains raw /orders/<ID>
Fix: route uses router template /orders/{order_id}
Expected labelset change:
Affected Counter/Histogram families:
Dashboard/alert selectors to update:
Canary A then B:
Abort condition and rollback:
Evidence storage:
~~~

### 10.2. Source and Config Preflight

1. Code review confirms bounded router templates only.
2. Zero `order_id`, `user_id`, query strings, or tokens in labels.
3. `job`, `instance`, and source identity remain intact.
4. Runtime/client versions pinned and raw `/metrics` verified.
5. `prometheus.yml`, `rules.yml`, and unit tests validated via `promtool`.
6. Any dashboards/SLIs referencing old raw paths mapped for migration.

### 10.3. Staging and Single-Instance Canary

With two balanced lab instances:

- Keep B in `BAD` as a control **strictly inside the isolated lab** (never keep broken cardinality running in production just for comparison).
- Upgrade A to `FIXED` and send fresh synthetic traffic to A.
- Verify A exposes normalized template labels while B still emits raw paths.
- Reconcile A's Counter increments and histogram count/sum with generator logs.
- Verify target health and loaded rules.
- Upgrade B only once A passes all gates.

In production, use staging or shadow validation so high-cardinality versions never linger unnecessarily.

### 10.4. GO / HOLD / NO-GO Matrix

| Gate | GO | HOLD / NO-GO |
|---|---|---|
| App health | API/metrics healthy, scrapes pass | Exporter down |
| Label contract | Bounded routes, unique instances | Raw IDs still emitted |
| Data completeness | Required families present | Histogram or count missing |
| Cardinality | Route count bounded, churn falls | Scales with order IDs |
| Throughput | Counter/rate match test load | Missing or double-counted |
| Histogram | Cumulative buckets, valid sum/count | Broken quantile queries |
| Rules / alerts | Unit & staging tests pass | Wrong firing or labels |
| HA / remote | Target identity & dedup intact | Receiver write conflicts |
| Resources | TSDB, CPU, and RAM within budget | Unexpected resource spikes |
| Evidence | Loaded revision + full scrape cycles | Insufficient samples |

**HOLD** whenever too few scrapes exist to compute steady rates — absence of errors alone never equals GO.

### 10.5. Observing Across Full Scrape and Evaluation Cycles

With `scrape_interval=15s`, `evaluation_interval=1m`, and `rate[5m]`:

- Wait for at least two scrapes post-restart before evaluating `rate`.
- Wait through full windows before comparing rate and p95 stability.
- Never compare `BAD` vs `FIXED` within seconds of restarting.
- Track head creation rate over `[5m]` and active instant counts post-staleness; use separate lab TSDBs for instant head-size comparisons.

### 10.6. Preserving Source Identity During Rollout

Each exporter emits `method`/`route`/`code`; Prometheus attaches `job` and `instance`. Never force identical `instance` labels across processes to simplify chart legends — that merges distinct Counter streams and triggers TSDB timestamp collisions.

### 10.7. Migrating Dashboards and Rules Alongside Releases

Update dashboards and alerts referencing raw paths to match normalized route templates cleanly in sync with app rollouts so alerts never go silently blind. Log exact cutover timestamps and avoid double-counting across mixed pre/post-cutover range queries.

### 10.8. Planning Rollbacks with Historical Data in Mind

If `FIXED` mis-maps a route template:

- Avoid blindly reverting production straight back to `BAD` and re-triggering RAM exhaustion — ship a **safe hotfix** preserving bounded labels.
- Remember pre- and post-cutover labelsets coexist in historical TSDB blocks.
- Counter resets occur across restarts (`rate` handles them with ≥ 2 samples).
- Samples dropped by `metric_relabel_configs` cannot be recovered retroactively.
- Check remote-write backends too if new labels already streamed outbound.

Never delete TSDB/WAL directories or call admin delete APIs merely to force head series down quickly.

### 10.9. Multi-Wave Verification Log

~~~text
Wave and instance:
Revision and activation UTC:
Scrape targets/last scrape:
Raw /metrics label examples:
Current routes count:
Current Counter + histogram series:
Head series created/sec before/after:
TSDB head series lifecycle:
Counter increments vs load:
p95/Count/Sum checks:
Recording/alert unit tests:
Remote/dedup if applicable:
GO / HOLD / NO-GO:
~~~

### 10.10. Safe Rollout Sign-Off

Accept a fix only when **cardinality measurably drops, source data accuracy holds, dashboards/alerts stay functional, and zero unbounded identifiers remain**. Dropping samples or trimming RAM at the cost of losing critical SLIs is never an acceptable fix.

## 11. Runbook When Series Counts Keep Rising After the Fix

### 11.1. Symptom and Triage Matrix

| Symptom | Suspected Cause | Next Verification Step |
|---|---|---|
| PromQL route count still climbing | One instance still runs raw paths | Check raw `/metrics` per target |
| PromQL count dropped, head series high | Lingering head series / compaction lag | Check churn & lifecycle or clean lab TSDB |
| Head creation rate stays high | Another metric family leaks dynamic labels | Check `/status/tsdb` top metrics & labels |
| Local counts low, remote cost high | Long remote retention / un-deduped HA | Check remote ingest & query metrics |
| HTTP request rate looks wrong | Resets, mixed cutover labels, window size | Check per-instance `rate` vs load logs |
| `histogram_quantile` empty | Missing buckets, wrong selector/missing `le` | Inspect raw `_bucket`, `_count`, label schema |
| `up=1` yet Counter absent | `metric_relabel_configs` dropped family | Check post-relabel samples & raw `/metrics` |
| One instance vanishes from query | Target label/selector mismatch | Check Targets API & `job`/`instance` |
| Alerts keep firing post-fix | `for` hold, window lag, legacy labels | Check Rules/Alerts API & raw queries |
| Bounded labels yet high cardinality | Growth in instances/methods/codes/buckets | Break down dimensions in TSDB status |
| Series data doubled | Two HA replicas summed without dedup | Audit external labels & dedup policy |

### 11.2. Step 1 — Confirm Mode Switch on Every Running Instance

Verify `CARDINALITY_MODE=fixed`, raw `/metrics` for fresh requests, and Prometheus target labels per process. A single un-upgraded `BAD` instance keeps total job route counts high.

### 11.3. Step 2 — Separate Source Normalization from Relabel/Pipeline Layers

If the fixed app emits templates yet Prometheus shows raw paths, check whether you are querying another source, reading pre-cutover history, hitting an un-restarted process, or ingesting extra OTLP/relabel metric families. Never slap `labeldrop route` onto relabeling to hide unresolved leaks.

### 11.4. Step 3 — Account for `_created` and Runtime Families

`_created` series per child and Python/process runtime metrics elevate total head series above core Counter+bucket math; inspect per-metric breakdowns via `/status/tsdb` and PromQL.

### 11.5. Step 4 — Verify Sample Freshness and Staleness

Run:

~~~promql
time() -
timestamp(
  shop_http_requests_total{job="shop-api"}
)
~~~

to confirm selected sample recency. Post-cutover, stale raw-path series sit dormant in TSDB head while active queries read only fresh normalized series; reconcile against cutover UTC timestamps.

### 11.6. Step 5 — Measure Churn Inside a Rolling Window

~~~promql
increase(
  prometheus_tsdb_head_series_created_total{
    job="prometheus-self"
  }[10m]
)
~~~

If server-wide series creation remains high, isolate other jobs or metrics using TSDB status endpoints rather than assuming `shop-api` alone is responsible.

### 11.7. Step 6 — Check Histogram and Counter Continuity

In `FIXED`, all `/orders/...` calls share one template Counter/histogram per method/code/instance. Confirm Counter and `_count` track equally (`1` observation per request), `+Inf` matches `_count`, and `le` stays intact.

### 11.8. Step 7 — Never Delete Historical Data to Mask Head Lag

Avoid deleting TSDB directories or production blocks just to force head counts lower immediately — compare inside clean staging TSDBs or monitor steady churn decline through normal compaction cycles.

### 11.9. Step 8 — Evidence-Backed Root Cause Statement

~~~text
Problem:
  route label used raw order ID
Symptom:
  distinct route values and head series created rate surged
Proof:
  raw exporter exposition + PromQL count by route
Fix:
  router template label before metric creation
Verification:
  bounded route values, correct Counter and histogram,
  no unexpected rule/alert regression
Residual:
  old head/history and query ranges across cutover
Rollback:
  safe alternative if route mapping wrong
~~~

Never conclude “added `labeldrop` and cut metrics by 99%” when series collide or SLO telemetry breaks.

## 12. Real-World Variants and Common Design Pitfalls

### 12.1. Case A — Unbounded Raw Paths in HTTP Metrics

~~~text
Observed route labels:
  /orders/1001
  /orders/1002
  /orders/1003
  ...
Target count:
  stable
Traffic:
  stable
Series created/sec:
  increasing with new IDs
~~~

**Root cause:** raw request path leaked into `route`. **Fix:** use router-supplied path patterns — never rename the metric or merely lengthen `scrape_interval`.

### 12.2. Case B — Adding `user_id` for Per-Customer Debugging

A developer proposes:

~~~text
shop_http_requests_total{
  route="/checkout",
  method="POST",
  user_id="customer-58274"
}
~~~

Even with normalized routes, user counts scale unboundedly. Put per-user diagnostics in traces/logs linked by exemplars, keeping metrics restricted to **small privacy-reviewed cohorts/tiers**. Never emit `hash(user_id)` — hashes remain 1:1 unique per user.

### 12.3. Case C — Combinatorial Explosion of Bounded Labels

With 20 services × 100 instances × 12 routes × 4 methods × 6 statuses:

\[
20\times100\times12\times4\times6=576{,}000
\]

Each individual label is bounded, yet their product reaches 576,000 — and **6,912,000** upper bound with a 12-series classic histogram! Always budget the **cross-product**, not isolated label sizes.

### 12.4. Case D — Dropping `instance` Causes Ingestion Collisions

Two exporters:

~~~text
shop_http_requests_total{
  job="shop-api",instance="app-a",route="/orders/{order_id}"
}
shop_http_requests_total{
  job="shop-api",instance="app-b",route="/orders/{order_id}"
}
~~~

Stripping `instance` via relabeling forces both streams onto one TSDB series, triggering rejected/duplicate timestamps or overwritten values. Retain stable `instance` identity and sum in PromQL.

### 12.5. Case E — Relabel Drops Break SLO Numerators

Dropping `code` to save series prevents separating 5xx errors from 200 OKs. List essential operational questions first — per-route 5xx ratio, `429` vs `404`, p95 latency, global throughput, unhealthy instances — and keep strictly those dimensions.

### 12.6. Case F — Bot 404 Floods with Raw Paths

Valid routes are templated, yet requests to `/random-bot-path-<ID>` fall back to logging `raw_path` in labels, letting scanners spawn tens of thousands of series. Group all unmatched routes under `/unmatched` (logging raw URLs safely in access logs).

### 12.7. Case G — Switching to Native Histograms Does Not Fix Bad Labels

Native histograms avoid per-`le` float series, yet unbounded `order_id` labels still multiply composite histogram series per ID. Fix label schemas before choosing histogram encodings.

### 12.8. Case H — Grafana `topk(10)` Hides Cardinality Explosions

A panel running:

~~~promql
topk(
  10,
  sum by (route) (
    rate(shop_http_requests_total[5m])
  )
)
~~~

renders **at most 10 routes**, blinding teams to 50,000 raw URLs underneath. Always keep a separate `count(count by(route)(metric))` panel and TSDB status monitor.

### 12.9. Case I — Shrinking Cardinality While Breaking Correctness

Dropping `route` with `metric_relabel_configs` cuts head size while destroying per-route traffic/latency SLIs and colliding Counter streams. Cardinality savings never pass review without preserving metric accuracy and label identity.

### 12.10. Case J — Shortening Retention Does Not Stop Label Leaks

Cutting retention from 15 days to 7 days trims historical disk blocks yet never stops apps creating fresh series per order or cuts head churn. Size retention separately from instrumentation fixes.

### 12.11. Case K — Slowing `scrape_interval` Masks Symptoms Temporarily

Increasing `scrape_interval` from 15s to 60s quarters samples/day for static series, yet 250 raw order IDs still create 250 series identities while degrading resolution and alert speed. Fix source labels first.

### 12.12. Case L — Mixed-Revision Fleet (`FIXED` A + `BAD` B)

~~~text
app-a: route="/orders/{order_id}"
app-b: route="/orders/123", "/orders/124", ...
~~~

Job-wide `count by(route)` still reports hundreds of routes because B remains `BAD`. Slice `count by(instance)` and inspect raw `/metrics` per node before pausing wave B.

### 12.13. Remediation Decision Matrix

| Root Cause | Proper Fix | Avoid Doing |
|---|---|---|
| Raw order/user ID in `route` | Framework router template in app | Hashing IDs as labels |
| Query string in URL | Strip query params before metrics | Putting tokens/PII in labels |
| Unmatched 404 path flood | Fixed `/unmatched` label | Emitting raw 404 URLs |
| Histogram label explosion | Prune label dimensions / review histogram type | Dropping `le` buckets randomly |
| Huge optional debug family | Approved family drop with expiry | Merging Counter streams via relabel |
| Colliding dropped `instance` | Restore distinct target identity | Stripping `instance` globally |
| HA double counting | Backend HA dedup / scoped queries | Blindly summing replicas |
| Head series slow to drop | Monitor churn & lifecycle / lab TSDB | Deleting production WAL/blocks |
| `topk` panel hiding growth | Add distinct label-count panel | Assuming 10 rows means 10 routes |
| `sample_limit` exceeded | Trim source labels within budget | Raising limits blindly forever |

### 12.14. High-Quality Root Cause Report Template

~~~text
Incident:
  shop-api cardinality grew after raw URL label addition
Timeline:
  deployment, first spike, discovery, canary fix
Metric family:
  shop_http_requests_total + classic latency histogram
Culprit:
  route contained /orders/<unique_id>
Evidence:
  raw /metrics, TSDB status, PromQL label count, created rate
Repair:
  router template /orders/{order_id} before metric creation
Preserved:
  method/code/job/instance, request counts, histogram metrics
Rejected alternatives:
  labeldrop/replace collision risk, recording-only workaround
Verification:
  new-label boundedness, SLI/rules/alerts, resources, mixed rollout
Residual:
  old head/history and query ranges across cutover
Owner and preventive tests:
  instrumentation label budget and PR check
~~~

## 13. Worked Exercises with Answers

### 13.1. How to Use This Section

Calculations are marked **CALCULATED**; tasks requiring live Prometheus/`promtool` execution list expected outcomes rather than claiming runtime execution occurred.

### 13.2. Exercise 1 — Defining Series Identity

**Prompt:** Two samples share `__name__`, `job`, `instance`, and `route`, differing only in numeric values at **two different timestamps**. How many time series are there?

**Answer:** One time series containing two samples; **value** and **timestamp** are not label dimensions.

### 13.3. Exercise 2 — Distinct Raw URL IDs

**Prompt:** `/orders/101` and `/orders/102` differ in `route` while matching all other labels. How many series?

**Answer:** Two distinct series — Prometheus does not normalize URL paths automatically.

### 13.4. Exercise 3 — Simple Upper Bound

**Prompt:** Calculate 3 instances × 2 methods × 4 statuses × 100 routes.

**Answer:** `3 × 2 × 4 × 100 = 2,400` maximum label combinations if all occur.

### 13.5. Exercise 4 — Normalizing Routes

**Prompt:** Keep 3 instances × 2 methods × 4 statuses while reducing routes from 100 to 5.

**Answer:** `3 × 2 × 4 × 5 = 120` combinations — a **95%** upper-bound reduction from 2,400.

### 13.6. Exercise 5 — Label Diversity vs Traffic Throughput

**Prompt:** Source A receives 1,000 calls across 1,000 order IDs; Source B receives 1,000 calls to one route template. Which handles higher HTTP throughput?

**Answer:** Neither — both serve 1,000 requests. They differ strictly in series identity count, not business traffic volume.

### 13.7. Exercise 6 — Histogram Multiplier

**Prompt:** A classic histogram has 9 finite boundaries, `+Inf`, `_sum`, and `_count`. How many core series per labelset?

**Answer:** **12 series** (10 bucket + sum + count). Account separately if the Python client also emits `_created`.

### 13.8. Exercise 7 — Total Core Series in `BAD` Lab

**Prompt:** 250 IDs × 2 instances with one Counter and one 12-series classic histogram per combination.

**Answer:** `250 × 2 × (1 + 12) = 6,500` core series (excluding `_created`, runtime metrics, or `/health`).

### 13.9. Exercise 8 — Total Core Series in `FIXED` Lab

**Prompt:** Same 2 instances, 1 route template for orders, same Counter and histogram.

**Answer:** `2 × 1 × 13 = 26` core series.

### 13.10. Exercise 9 — Percentage Reduction in Core Series

**Prompt:** `BAD = 6,500`, `FIXED = 26`.

**Answer:** `(6500 − 26) / 6500 × 100% = 99.6%` (**250× fewer** in the model).

### 13.11. Exercise 10 — Daily Sample Load (`BAD`)

**Prompt:** `N = 6,500`, 15s scraping, all series continuously present.

**Answer:** `6500 × 86400 / 15 = 37,440,000 samples/day` theoretical model (not live measured production telemetry).

### 13.12. Exercise 11 — Daily Sample Load (`FIXED`)

**Prompt:** `N = 26`, continuous 15s scraping.

**Answer:** `26 × 5760 = 149,760 samples/day` — 37,290,240 fewer than `BAD`.

### 13.13. Exercise 12 — Does RAM Drop Exactly 99.6%?

**Prompt:** Core series fall 99.6%. Will Prometheus RAM usage fall exactly 99.6%?

**Answer:** No. Process/runtime metrics, TSDB chunk/index overhead, WAL, other scrape jobs, Go GC, and retained historical series create baseline memory overhead; benchmark real RAM/disk directly.

### 13.14. Exercise 13 — Interpreting TSDB Status Label Cardinality

**Prompt:** TSDB status reports `labelValueCountByLabelName` = 250 for `route`. Does that mean 250 total active series?

**Answer:** No — that reports distinct label values, not full time series (each route fans out across instances, methods, codes, and histogram buckets).

### 13.15. Exercise 14 — `/api/v1/series` vs Instant PromQL

**Prompt:** Series API still lists 250 historical raw routes while instant PromQL shows only one template route. Why?

**Answer:** Old raw-path series remain in TSDB history within the API time range while instant queries skip stale series once `FIXED` takes over.

### 13.16. Exercise 15 — Truncation from `topk`

**Prompt:** `topk(10, count by(route)(requests))` returns 10 rows. Are there definitely at most 10 routes?

**Answer:** No — `topk` returns only the top 10 groups. Use `count(count by(route)(...))` or TSDB status endpoints for complete counts.

### 13.17. Exercise 16 — Counter Rate Across Restarts

**Prompt:** Two instances restart independently. Do you run `rate` before `sum` or `sum` before `rate`?

**Answer:** **`rate` per Counter series first**, then `sum by(job)` (or service/route) so resets are handled per series cleanly.

### 13.18. Exercise 17 — Why One-Shot Raw IDs Lack `rate`

**Prompt:** `route="/orders/999"` appears in only one scrape sample in range. What happens to `rate`?

**Answer:** Returns empty — `rate` needs at least two samples in range. High-cardinality one-off IDs inflate storage while failing rate calculations.

### 13.19. Exercise 18 — Preserving `le` in Histogram p95

**Prompt:** Does `histogram_quantile(0.95, sum by(route)(rate(bucket[5m])))` compute p95 properly?

**Answer:** **No** for classic histograms — `sum by(le, route)` must keep `le` boundaries intact.

### 13.20. Exercise 19 — Which Labels Belong on App Counters?

**Prompt:** Among `job`, `instance`, route template, and `order_id`, which belong on metrics?

**Answer:** Keep `job`/`instance` for target provenance and normalized route templates for endpoint slicing; **exclude `order_id`**.

### 13.21. Exercise 20 — Hashing `order_id`

**Prompt:** Does replacing `order_id` with `sha256(order_id)` solve cardinality?

**Answer:** No — unique orders still produce unique hashes and 1:1 series growth.

### 13.22. Exercise 21 — `labeldrop route` in Relabeling

**Prompt:** Will `labeldrop route` cleanly sum 250 raw Counters into one?

**Answer:** No — stripping `route` creates colliding TSDB identities with conflicting timestamps/values; aggregate before creating metrics in app instrumentation.

### 13.23. Exercise 22 — Recording Rules vs Local Cardinality

**Prompt:** A recording rule `sum by(job)(rate(...))` outputs 1 series. Did the 6,500 raw series vanish?

**Answer:** No — raw series still enter local TSDB, consuming ingestion RAM, WAL, and head blocks. Recording rules optimize read queries, not ingestion cardinality.

### 13.24. Exercise 23 — `write_relabel_configs` Scope

**Prompt:** Dropping an optional family via `write_relabel_configs` reduces local TSDB series?

**Answer:** No — write relabeling filters outbound `remote_write` only; local scraping and TSDB ingest already processed those series.

### 13.25. Exercise 24 — Dropping Unused Debug Metric Families

**Prompt:** `shop_debug_order_event_total` has zero SLO/alert dependencies. Can you drop the whole family temporarily?

**Answer:** Yes, with owner approval and an expiry date as a short-term load-shedding step — while still fixing dangerous label generation in source code.

### 13.26. Exercise 25 — Head Series Staying High Right After Cutover

**Prompt:** Active route count dropped to 1 under `FIXED`, yet `prometheus_tsdb_head_series` stays high. Did the fix fail?

**Answer:** Not necessarily — older head chunks await normal lifecycle compaction. Verify creation rate, active selectors, and clean staging TSDBs.

### 13.27. Exercise 26 — Server Creation Rate Still Spiking

**Prompt:** `shop-api` routes shrunk cleanly, yet `prometheus_tsdb_head_series_created_total` keeps climbing fast. Why?

**Answer:** That self-metric reflects the **entire Prometheus server** — check TSDB status for other high-cardinality jobs/metrics or missed instances.

### 13.28. Exercise 27 — Canary Mixed State

**Prompt:** Instance A runs `FIXED`, B still runs `BAD`. Job-wide `count by(route)` remains huge. Why?

**Answer:** Instance B still emits raw ID series. Check `count by(instance)` and inspect each exporter individually.

### 13.29. Exercise 28 — Counter Total Off by 4 from Fixture Log

**Prompt:** A fixture sent 500 requests; post-restart `sum(Counter)` reads 504. Bug?

**Answer:** Not necessarily — earlier smoke tests (`/orders/101`, `/health`), scrape alignment, or restarts shift raw totals. Baseline cleanly or take window deltas across matching intervals.

### 13.30. Exercise 29 — Raw 404 Bot Flood

**Prompt:** Valid order routes are normalized, yet bots send 1M random 404 URLs logged as raw labels.

**Answer:** Unmatched paths still blow up cardinality. Map all unmatched paths to bounded `/unmatched` while logging raw paths safely in protected logs.

### 13.31. Exercise 30 — Missing Instance Under Healthy Rate

**Prompt:** Expecting 2 instances, only 1 reads `up=1`, while total request rate looks reasonable. Is everything fine?

**Answer:** No — losing one instance undercounts fleet totals. Always check observed targets against expected inventory and alert on `up`/absence.

### 13.32. Exercise 31 — Masking Missing Metrics with Zero

**Prompt:** Post-fix, a recording metric turns empty. Should you add `or vector(0)` to silence gaps?

**Answer:** Never on critical SLIs — inspect raw metrics, labels, and Rules API while firing dedicated absence alerts.

### 13.33. Exercise 32 — Why Raising `scrape_interval` Isn't a Fix

**Prompt:** Will changing 15s → 60s stop dynamic route cardinality growth?

**Answer:** No — each unique ID still allocates a distinct series identity while harming chart resolution and alert latency.

### 13.34. Exercise 33 — Isolating Culprits on Shared Servers

**Prompt:** Head series rose 100k while `shop-api` grew by 1k. Is `shop-api` the primary culprit?

**Answer:** No — inspect top series in `/status/tsdb`, other jobs, scrape samples, and creation rates before blaming the latest deploy.

### 13.35. Exercise 34 — Tradeoffs of `status_class`

**Prompt:** Switching `code` to `status_class=2xx|4xx|5xx` cuts cardinality; what visibility is lost?

**Answer:** Cannot separate `429` throttling from `404`, or `500` from `503`. Review runbooks/SLOs before collapsing statuses.

### 13.36. Exercise 35 — Bounded Product Sizing

**Prompt:** Compute combinations for 20 services × 100 instances × 12 routes × 4 methods × 6 statuses.

**Answer:** **576,000 combinations upper bound**, scaling to **6,912,000** upper bound with a 12-series classic histogram.

### 13.37. Exercise 36 — Canary GO/HOLD Timing

**Prompt:** Raw paths normalized cleanly, yet only one scrape exists so `rate` panels read No data. Can you approve GO immediately?

**Answer:** **HOLD** until multiple scrapes populate `rate`, `_count`, and `_sum` cleanly — never mistake No data for pass or fail.

### 13.38. Exercise 37 — Unsafe Rollback Back to `BAD`

**Prompt:** `FIXED` mis-templated one route while `BAD` previously overloaded TSDB RAM. Should you blindly revert to `BAD`?

**Answer:** No — deploy a bounded **safe hotfix** preserving template bounds and protecting TSDB memory.

### 13.39. Exercise 38 — Dropping Required Telemetry

**Prompt:** Cardinality fell 99%, yet histogram `_count` vanished due to an overly broad relabel drop. Did the exercise PASS?

**Answer:** **FAIL.** Required SLI completeness is mandatory; cutting series by deleting needed metrics never passes.

### 13.40. Exercise 39 — Pre-Execution Status

**Prompt:** Hand math is verified while exporter/Prometheus/`promtool` have not been run yet. What is the status?

**Answer:** **`CALCULATED / NOT RUN`** — never report unexecuted calculations as runtime PASS.

### 13.41. Exercise 40 — Single Label Can Still Explode

**Prompt:** A proposal adds `tenant_id` spanning 20,000 tenants. Safe just because it's “one label”?

**Answer:** No — evaluate distinct count, multiplicative product with remaining dimensions, SLO value, privacy, and alternative cohort aggregations.

## 14. Deliverables and Hands-On Evaluation Criteria

### 14.1. Recommended Learner Submission Package

1. **Data flow diagram:** metrics source, two app instances, Prometheus, Grafana/rules.
2. **Before/after instrumentation diff:** showing raw `route` replaced with router template.
3. **Label table:** metric names, required labels, bounded values, worst-case product.
4. **Lab `prometheus.yml`:** isolated targets and self-monitoring.
5. **`rules.yml` / `rules_test.yml`:** cardinality alerts, absence alert, and recording throughput tests.
6. **Evidence bundle:** PromQL outputs, `/status/tsdb` snapshots, raw `/metrics` excerpts, and UTC ranges.
7. **Comparison matrix:** active series, distinct routes, churn, samples/scrape, and correctness checks.
8. **Risk analysis:** explaining why relabeling or recording rules alone cannot replace source fixes.
9. **Rollout runbook:** staging, canary, GO/HOLD/NO-GO, and safe rollback.
10. **Conclusion:** hypothesis validation, lingering TSDB head series notes, and follow-up tasks.

This list describes **learner lab deliverables**, not files modified in the STEP_4 repository workspace.

### 14.2. Suggested Rubric (100 Points)

| Category | Max Points | Key Demonstrations |
|---|---:|---|
| Culprit detection | 15 | Raw labels and full series identity inspection |
| Cardinality math | 15 | Multiplicative upper bounds with stated assumptions |
| Live evidence collection | 15 | PromQL, TSDB API, self-metrics, UTC timestamps |
| Source instrumentation fix | 15 | Bounded route templates preserving instance identity |
| Data correctness preserved | 15 | Counter `rate`, classic histogram p95/count, alerts |
| Staged rollout & rollback | 10 | Canaries, GO/HOLD/NO-GO, historical cutover handling |
| Reproducibility | 10 | Pinned versions, commands, fixtures, clean comparison windows |
| Preventive alerting & report | 5 | Runbook, monitoring rules, label budgets |
| **Total** | **100** | End-to-end engineering rigor |

A submission with low series counts that silently drops mandatory SLO metrics **fails completion** regardless of arithmetic points.

### 14.3. Pre-Lab Safety Checklist

- [ ] Isolated from production TSDBs and remote storage backends?
- [ ] Python, `prometheus_client`, Prometheus, and `promtool` versions recorded?
- [ ] Ports `8001`, `8002`, and `9090` free and non-production?
- [ ] App binds localhost or isolated lab network?
- [ ] Synthetic IDs only, with zero PII or tokens in labels/logs?
- [ ] Load capped (30–250 IDs) within lab host RAM?
- [ ] Route template inventory and source identity confirmed?
- [ ] Safe permissions to start/stop lab processes without touching prod?
- [ ] Storage ready for compact before/after snapshots (without dumping whole TSDBs)?
- [ ] Safe rollback/hotfix plan prepared?

### 14.4. High-Cardinality Detection Checklist

- [ ] Full metric name and labelset documented?
- [ ] Top metrics and label counts cross-checked via `/status/tsdb`?
- [ ] Target metric active series counted independently from server-wide head?
- [ ] Distinct route values counted in PromQL?
- [ ] Both instances inspected via `count by(instance)`?
- [ ] Raw `/metrics` verified to contain real raw IDs in labels?
- [ ] `_bucket`, `_sum`, `_count`, and `_created` accounted for in totals?
- [ ] Samples/scrape and scrape health verified before and after?
- [ ] `series_created_total` and `removed_total` rates tracked?
- [ ] Instant active series distinguished from historical/head series?
- [ ] Query timestamps, scopes, and revisions saved?
- [ ] Non-Counter families checked in case head keeps climbing?

### 14.5. Label Redesign Checklist

- [ ] `route` sourced from framework router templates or trusted bounded map?
- [ ] Raw `order_id`, `user_id`, `request_id`, and `trace_id` absent from labels?
- [ ] Unknown routes collapsed into bounded `/unmatched` instead of raw 404 URLs?
- [ ] Status and method labels retain full SLO fidelity?
- [ ] `job`/`instance`/`cluster` identities remain distinct?
- [ ] `labeldrop` not abused to merge independent Counter streams?
- [ ] `replace` relabeling not mistaken for Counter aggregation?
- [ ] Any optional-family drop has owner sign-off and expiry?
- [ ] Understood recording rules never reduce local raw ingestion?
- [ ] Local TSDB monitored separately from remote-write relabel filters?
- [ ] Label budgets sized via full multiplicative cross-product?
- [ ] No hashes or random UUIDs used to mask unique values?

### 14.6. Post-Fix Correctness Checklist

- [ ] Counter total grows cleanly with test request volume?
- [ ] `rate` evaluated per series before `sum`?
- [ ] Histogram `_bucket` values cumulative and `+Inf` intact?
- [ ] Histogram `_count` aligns closely with observed requests?
- [ ] Histogram `_sum` recorded in seconds (not ms)?
- [ ] `histogram_quantile` retains `le` inside `sum by`?
- [ ] Recorded metric names and labels conform to contract?
- [ ] Cardinality alert unit test fires on `BAD` and stays quiet on `FIXED`?
- [ ] Missing-metric and target-coverage alerts tested separately?
- [ ] Dashboard queries and legends updated to route templates?
- [ ] Zero fallbacks never mask absent metrics?
- [ ] Range queries spanning cutover annotated against double counting?

### 14.7. Canary and Resource Gate Checklist

- [ ] `promtool` config, rules, and unit tests pass when run?
- [ ] Canary A verified in `FIXED` mode?
- [ ] Wave B / full rollout proceeds only after A achieves GO?
- [ ] Observation spans multiple scrapes and ≥ 2 samples for `rate`?
- [ ] Route count stays bounded as new order IDs arrive?
- [ ] Head creation churn drops under equivalent load?
- [ ] Post-relabel scraped samples drop or stabilize as designed?
- [ ] TSDB head lifecycle understood without demanding instant drops?
- [ ] RAM, CPU, disk, and query latency stay within budget?
- [ ] Remote write and HA deduplication checked if affected?
- [ ] Alert/recording evaluation and notification paths verified?
- [ ] GO / HOLD / NO-GO signed with owner, timestamp, and rationale?
- [ ] Rollback avoids re-introducing unbounded ID labels to prod?
- [ ] Residual historical series and cutover gaps documented?

### 14.8. Before-and-After Measurement Report Template

~~~text
PROJECT: shop-api high-cardinality label redesign
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LANG: en

ENVIRONMENT:
  Lab name / safe isolation:
  Prometheus version:
  Prometheus-client version:
  Scrape interval, number of instances:
  Load generator and requests completed:

BEFORE (BAD):
  Metric family and full labelset:
  Distinct route values:
  Counter series count by instance:
  Histogram bucket/count/sum series:
  Head series:
  Head series created/sec:
  Scrape samples per target:
  Request rate and p95:
  Query timestamp / duration:

ROOT CAUSE:
  Unbounded label and its source:
  Multiplicative dimensions:
  Calculated upper bound:
  Proof from exporter and TSDB:

FIX:
  Code change:
  Bounded route values:
  Labels preserved:
  Dashboard/rule changes:
  Alternatives rejected and why:

AFTER (FIXED):
  Same workload and observation window:
  Distinct route values:
  Counter and histogram series:
  Head/churn samples and runtime resource usage:
  Throughput, Count/Sum, p95:
  Rule and alert tests:
  Data gaps and old head series:
  Any regressions:

RELEASE:
  Canary A evidence:
  Canary B evidence:
  GO / HOLD / NO-GO decision:
  Rollback revision/owner:
  Final PASS / FAIL / NOT RUN:
~~~

When Prometheus/`promtool` commands have not been executed yet, mark derived estimates **`CALCULATED`** and unmeasured runtime fields **`NOT RUN`**.

### 14.9. Sample Report with Hand Calculations

~~~text
Assumed scenario:
  250 unique orders per instance, 2 instances
  1 method, 1 status, 1 orders route per instance after fix
  Counter _total + classic histogram with 10 buckets, count, sum
  Excluding _created, runtime and extra endpoints

Calculated:
  BAD core series = 2*250*(1+10+2) = 6500
  FIXED core series = 2*1*(1+10+2) = 26
  Reduction = 6474 series = 99.6%
  Ratio = 250x
  At 15s scrapes:
    BAD theoretical samples/day = 37,440,000
    FIXED theoretical samples/day = 149,760

Measured:
  NOT RUN

Data correctness:
  NOT RUN

Go/no-go:
  HOLD if no runtime evidence
~~~

**Never present this calculation sample as a live benchmark.** It illustrates separating theoretical upper bounds from measured telemetry.

## 15. References and Summary

### 15.1. Official Prometheus Documentation

1. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): why labelsets incur RAM/CPU/disk/network costs and how to bound cardinality.
2. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, labels, units, avoiding user IDs and unbounded dimensions.
3. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity defined by metric name and label pairs.
4. [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter/Gauge/Histogram/Summary and classic histogram layout.
5. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile`, buckets/counters, and tradeoffs.
6. [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range vectors, staleness.
7. [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `count`/`count_values`/`topk`/`sum by`, and vector matching.
8. [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `histogram_quantile`, `timestamp`.
9. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/status/tsdb`, `/series`, label values, targets, and query API.
10. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scraping, `metric_relabel_configs`, `labeldrop`/`keep`/`replace`, limits.
11. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head/WAL/blocks, retention, and remote storage.
12. [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check metrics --extended`, `tsdb analyze`, `test rules`.
13. [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): synthetic `input_series`, `eval_time`, `alert_rule_test`, `promql_expr_test`.
14. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, recorded series outputs, evaluation cadence.
15. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, labels/annotations, alert states.
16. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): practical benchmark PromQL patterns.
17. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): remote-write queue/WAL/volume and resource tradeoffs.
18. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): native histograms, experimental flags, and compatibility.

### 15.2. Supplementary Code and Dashboard Resources

19. [Python prometheus_client](https://github.com/prometheus/client_python): Counter/Histogram instrumentation, HTTP exposition, and `_created`/runtime metrics.
20. [Prometheus TSDB head source](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): head series self-metrics, created/removed counters, and sample appending.
21. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): query panels, label filtering, data source debugging.
22. [Prometheus — Exemplars specification](https://prometheus.io/docs/specs/om/open_metrics_spec/#exemplars): attaching trace IDs to samples without spawning per-request time series.
23. [OpenTelemetry — Semantic conventions for HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): HTTP route attributes and bounded dimensions.

### 15.3. Version Limits and Guidance

- Documentation marked **latest** may differ from your installed lab binaries; log `prometheus --version` and `promtool --version`.
- Server self-metrics such as `prometheus_tsdb_head_series_created_total` vary in availability/labels by release.
- `memoryInBytesByLabelName` in `/status/tsdb` sums label string lengths rather than direct heap RAM consumption.
- `prometheus_client` `_created` series and defaults vary by library release; measure actual series on `/metrics`.
- `promtool tsdb analyze` inspects persisted TSDB blocks, which may not exist yet in ultra-short lab runs.
- Wildcard HTTP API or `promtool` queries across millions of series consume heavy resources; scope strictly by job, metric, and time.

### 15.4. Eight Principles to Carry into Production

1. **Labels slice a small bounded set of dimensions** — never per-event IDs.
2. **Calculate cardinality multiplicatively**, including instances and classic histogram multipliers.
3. **Measure culprits per metric and label**, not just server-wide head totals.
4. **Separate active cardinality, series churn, and sample ingestion rate.**
5. **Fix instrumentation at the source**, never hacking relabel rules to mash separate Counter streams together.
6. **Preserve `job`/`instance`/`replica` identity** — never trim series at the cost of metric validity.
7. **Protect Counters, histograms, and alerts with tests**, not just RAM optimizations.
8. **Canary with evidence and rollback readiness**, accounting for lingering head/history across cutover.

**Conclusion:** Detecting and fixing high-cardinality label designs is an exercise in **data modeling, resource budgeting, and observability integrity**, not merely swapping a regex. By measuring **per-metric series, distinct route values, TSDB churn, and scrape sample loads**, learners isolate raw order IDs as the explosion driver. Replacing dynamic paths with router templates **before allocating time series** eliminates thousands of wasted combinations while keeping full fidelity for throughput, latency quantiles, alerts, and triage. A remediation succeeds only when **before/after evidence proves both lower cardinality and intact metric accuracy** — never when dropping labels fakes lower charts at the expense of lost visibility.
