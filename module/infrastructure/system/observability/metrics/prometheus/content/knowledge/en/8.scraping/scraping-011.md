# Configuring Native Histogram Scraping by Prometheus Version and Target Capability

**Native histograms** allow Prometheus to store an entire statistical distribution inside a single histogram sample, instead of forcing exporters to publish a separate time series per bucket like **classic histograms**. This is especially helpful when querying p95/p99 latency, SLOs, queue wait times, and wide-range distributions across many instances. However, **enabling native histograms in Prometheus does not mean every target immediately sends native histograms**: capability depends simultaneously on Prometheus version, client library/exporter, scrape configuration, negotiated HTTP exposition format, and storage backend.

This lesson belongs to the **Scraping** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It focuses on operating the **scrape → parse → TSDB ingest → PromQL/rules → remote_write/Grafana** flow verifiably, without mistaking toggling a flag for actually ingesting native histograms. This knowledge connects directly to metric design, cardinality, scrape performance, recording/alerting rules, and observability compatibility.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **classic histograms**, **standard exponential-bucket native histograms**, and **native histograms with custom buckets (NHCB)**.
2. Determine how to enable ingestion by Prometheus version: experimental `2.40+`/`3.0–3.7`, `3.8`, and `3.9+`.
3. Explain why you need **a target emitting native data**, **`scrape_native_histograms`**, and **`PrometheusProto`** negotiation to actually receive native histograms from `/metrics`.
4. Configure scraping for **classic-only**, **native-only**, or **dual classic-and-native** targets; understand `always_scrape_classic_histograms` and `convert_classic_histograms_to_nhcb`.
5. Query native histograms with `rate()`, `histogram_quantile()`, `histogram_count()`, and `histogram_sum()`; compare against classic `_bucket`/`_count`/`_sum` syntax.
6. Verify ingestion outcomes, troubleshoot protocol/exporter capabilities, and assess impacts on the TSDB, Grafana, recording rules, and `remote_write`.

## 2. Distinguishing the Three Histogram Forms

Suppose an application measures `checkout_request_duration_seconds` and records observations on every completed request.

### 2.1. Classic Histogram

A classic histogram publishes multiple float series under one metric family, with **cumulative** buckets:

```text
# HELP checkout_request_duration_seconds Checkout request duration.
# TYPE checkout_request_duration_seconds histogram
checkout_request_duration_seconds_bucket{route="/pay",le="0.1"} 120
checkout_request_duration_seconds_bucket{route="/pay",le="0.3"} 185
checkout_request_duration_seconds_bucket{route="/pay",le="1"} 197
checkout_request_duration_seconds_bucket{route="/pay",le="+Inf"} 200
checkout_request_duration_seconds_sum{route="/pay"} 31.8
checkout_request_duration_seconds_count{route="/pay"} 200
```

With four buckets (including `+Inf`), a single label set requires **6 float series**: `4 × _bucket`, `_sum`, and `_count`. As labels like `route`, `instance`, `method`, and `status` are added, series counts multiply across all dimensions.

Classic p95 query:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_request_duration_seconds_bucket[5m])
  )
)
```

### 2.2. Native Histogram

A native histogram is **a single histogram sample** containing count, sum, zero bucket, and bucket distribution data (per schema). Under the exponential-bucket model, bucket boundaries are determined by schema/resolution rather than a fixed `le` list.

In PromQL, native series normally use the **unsuffixed metric name**:

```promql
checkout_request_duration_seconds{job="checkout"}
```

Native p95 query:

```promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_request_duration_seconds[5m])
  )
)
```

**This does not mean "every histogram takes a fixed tiny byte size"**: sample size varies with populated buckets and schema. Native histograms generally reduce time series counts and simplify merging distributions across instances, yet resolution, label counts, and query/remote-write costs must still be evaluated.

### 2.3. NHCB: Native Histograms with Custom Bucket Boundaries

NHCB preserves classic-style custom bucket boundaries while storing them inside a **native histogram sample**. Prometheus can **convert a scraped classic histogram** to NHCB using `convert_classic_histograms_to_nhcb: true` on supporting versions.

NHCB helps when you want fewer locally stored series or atomic histogram storage before exporters **emit native exponential buckets**. It does not make classic buckets finer-grained: distribution accuracy remains bounded by the original boundaries. NHCBs with differing custom boundaries **cannot merge cleanly** the way exponential native histograms with matching schemas do; check cross-instance boundary consistency when aggregating with `sum by(...)`.

| Property | Classic histogram | Native exponential histogram | NHCB |
|---|---|---|---|
| Stored data form | Multiple `_bucket`/`_sum`/`_count` float series | Single histogram series with bucket samples | Single histogram series with custom buckets |
| p95 query | `histogram_quantile` over `rate(_bucket)` keeping `le` | `histogram_quantile` over `rate(metric)` | `histogram_quantile` over `rate(metric)` |
| Bucket boundaries | Defined in instrumentation | Exponential schema / resolution | Preserves custom boundaries from source |
| Exporter support | Broad | Must expose native in supported format | Can be converted at scraper from classic |
| Migration risks | High series count; bucket maintenance | Requires sender/scraper/storage/query compatibility | Verify conversion config, aggregation semantics, and versions |

**Key point:** classic histograms and native histograms are **two different sample types**. Do not assume PromQL written for `_bucket` works automatically on unsuffixed native histogram samples, or vice versa.

## 3. Feature Evolution Across Prometheus Versions

Never copy a CLI flag from an old blog post and apply it blindly to every release. Native histograms moved from an experimental feature flag to official scrape configuration.

| Prometheus version | Status / mechanism for native histogram scraping | What to avoid |
|---|---|---|
| **Before 2.40** | No Prometheus Server native histogram capability per current spec | Do not apply flags or configs introduced in later releases |
| **2.40–2.55** | Experimental; enabled via `--enable-feature=native-histograms` | Do not assume per-job `scrape_native_histograms` exists |
| **3.0–3.7** | Transition period still using `--enable-feature=native-histograms`; verify exact config against minor version | Do not copy scrape keys added later and expect them to be valid |
| **3.8** | Native histograms **stable**; enable under `global` or per `scrape_configs` via `scrape_native_histograms: true`. Legacy flag still acts as a transition default | Do not rely solely on the flag when wanting explicit per-target control |
| **3.9+ (3.x line)** | Use `scrape_native_histograms: true` explicitly; `--enable-feature=native-histograms` is a **no-op** | Do not pass only the feature flag expecting native histograms to ingest |

**For future Prometheus 4.x:** specification docs indicate defaults for scraping native histograms and sending them via remote write are planned to become `true`. Because defaults can change across major versions, **check the documentation for your exact installed version** rather than extrapolating 3.x tables to 4.x.

In real environments, start with:

```bash
prometheus --version
promtool --version
promtool check config prometheus.yml
```

Record **Prometheus Server version**, **client/exporter version**, **actual exposition format**, and **remote storage capability**. A recent Prometheus version does not prove the exporter supports native histograms.

## 4. Conditions Required for a Scrape to Actually Ingest Native Histograms

Separate **enabling the feature** from **receiving native data**. A native histogram pipeline works only when all of these hold:

1. **The application/client library instruments a native histogram** and actively exposes native data, not solely classic buckets or Summaries.
2. **The exporter/HTTP endpoint can serve native histograms in a supported format**, and Prometheus negotiates that format successfully.
3. **Prometheus is on a supporting version and has native ingestion enabled for the scrape job** (or global default where supported).
4. **The TSDB accepts and stores the samples**, without parse/schema/bucket-limit errors or filtering dropping the series.
5. If using **remote write / central query backends**, both sender and backend support native histograms and are configured compatibly.

```mermaid
flowchart LR
    APP["Client library<br/>observe duration"] --> EXP["Exporter /metrics<br/>classic, native, or both"]
    EXP -->|"HTTP Content Negotiation"| SCRAPE["Prometheus scrape<br/>scrape_native_histograms"]
    SCRAPE -->|"parse + bucket checks"| TSDB["TSDB / WAL<br/>histogram samples"]
    TSDB --> QUERY["PromQL, rules<br/>histogram_quantile"]
    TSDB --> RW["remote_write<br/>send_native_histograms"]
    RW --> REM["Remote receiver + storage<br/>requires native support"]
```

**Why `curl /metrics` is not enough:** a normal `curl` typically receives **text exposition**, where classic `_bucket` lines are human-readable; native histograms may only be served when a client requests Protobuf. Therefore, not seeing native samples in text output **does not prove** the exporter cannot emit native histograms.

Conversely, seeing `# TYPE some_metric histogram` and `_bucket` lines in text only confirms a **classic representation** exists; it does not prove the target emits native histograms as well.

## 5. Content Negotiation: `scrape_protocols` and `PrometheusProto`

Prometheus sends an HTTP `Accept` header to negotiate exposition formats. For native histograms in this scrape pipeline, **`PrometheusProto`** is the format needed to receive native data; OpenMetrics 1.x text does not carry native histograms here.

On version 3.8+ with `scrape_native_histograms: true` and **without customizing `scrape_protocols`**, Prometheus **prioritizes `PrometheusProto`** in negotiation order before falling back to text formats. That is usually the simplest option.

Explicit configuration (once exporter Protobuf support is verified):

```yaml
scrape_configs:
  - job_name: checkout_native
    scrape_native_histograms: true
    scrape_protocols:
      - PrometheusProto
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

**Note:** the list above merely illustrates priority order and is unnecessary when defaults suffice. Protocol names are **case-sensitive**, and exact supported values depend on version. If you configure `scrape_protocols` yourself and **omit `PrometheusProto`**, Prometheus can still receive only classic data over text even with `scrape_native_histograms: true`.

If the exporter **does not support protobuf**, Prometheus negotiates/falls back to text and continues scraping **classic histograms** if exposed. `up=1` then proves the HTTP scrape succeeded, **not that native histograms were received**.

`fallback_scrape_protocol` is a fallback when a response has an empty or invalid `Content-Type`; it **cannot turn** a classic text response into native histograms. Never force `fallback_scrape_protocol: PrometheusProto` when the payload is actually text.

### Performance Trade-Offs

Prioritizing protobuf can alter encode/decode CPU overhead on exporters and scrapers compared to text. Per Prometheus specifications, in some implementations the protobuf path can **consume more resources than text**, even though native histograms cut series counts. Do not look only at `prometheus_tsdb_head_series`: measure `scrape_duration_seconds`, `scrape_samples_scraped`, CPU, RAM, HTTP bytes, and TSDB/remote-write pressure before and after migration.

## 6. Standard Per-Job Configuration on Prometheus 3.8+

Instead of enabling native histograms globally for every target at once, **enable per job** to verify exporters and preserve dashboards relying on classic histograms.

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout_native
    metrics_path: /metrics
    scrape_native_histograms: true
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

**Assumption:** `checkout-exporter:8080` is reachable by Prometheus over the network, has native histograms instrumented, and supports the corresponding exposition exchange. This config **allows** Prometheus to ingest native samples from `checkout_native`; if the exporter emits only classic histograms, enabling this flag does not synthesize native histograms.

To run both representations side-by-side under the same metric name when an exporter **emits both forms**:

```yaml
scrape_configs:
  - job_name: checkout_migration
    scrape_native_histograms: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

During migration, the same metric family can produce both:

- **Native sample:** `checkout_request_duration_seconds{...}`.
- **Classic float series:** `checkout_request_duration_seconds_bucket{le="..."}`, `_sum`, and `_count`.

There is no naming collision between classic `_bucket`/`_sum`/`_count` and the unsuffixed native metric; however, **data volume grows**, and aggregate queries must pick **one representation or the other** to avoid double-counting the same observations.

By default `always_scrape_classic_histograms: false`: when a histogram is emitted as **both native and classic** and native ingestion succeeds, **native takes precedence** and classic parts for that histogram are skipped. Histograms exposed **only as classic** are still scraped as classic. A migration config should therefore start by keeping both, updating dashboards/rules, and only then dropping classic.

### Global vs. Per-Job?

Once all exporters have been verified compatible, you can set:

```yaml
global:
  scrape_native_histograms: true

scrape_configs:
  - job_name: legacy_exporter
    scrape_native_histograms: false
    static_configs:
      - targets: ["legacy-exporter:8080"]

  - job_name: modern_exporter
    static_configs:
      - targets: ["modern-exporter:8080"]
```

**Prefer per-job during transition** so an incompatible exporter does not accidentally inherit a global policy. `scrape_native_histograms` applies in both `global` and `scrape_configs` on supporting versions, with per-job overriding global defaults.

## 7. Three Exporter Types and Configuration Choices

| Exporter capability / negotiated format | `scrape_native_histograms` | `always_scrape_classic_histograms` | Expected data without NHCB conversion |
|---|---|---|---|
| **Classic-only**, only `_bucket`/`_sum`/`_count` | `false` or `true` | Any | **Classic**; no native generated |
| **Native-only**, supports Protobuf with valid schema | `true` | Any | **Native**; no substantive classic buckets to keep |
| **Native-only** with native scraping **disabled** | `false` | Any | Native parts ignored; may see only sparse `+Inf` classic representation or lack usable histogram |
| **Dual-exposition** (both native and classic) | `false` | Any | **Classic** (native ignored) |
| **Dual-exposition** | `true` | `false` | **Native**, classic parts not ingested for dual histograms |
| **Dual-exposition** | `true` | `true` | **Native + classic** side-by-side |
| **Dual-exposition** yet negotiation selects text without native | `true` | Any | **Classic** if exporter returns classic in that format |

**Watch out:** a single exporter can emit classic-only, native-only, and dual metrics simultaneously. Do not inspect just one metric and assume the **entire target** switched to native. This table applies **per exposed histogram family**, not generically to an "exporter supports native" label.

## 8. When the Target Has Only Classic: Converting to NHCB

On supporting versions (especially 3.8+), `convert_classic_histograms_to_nhcb` lets Prometheus **convert scraped classic histograms into native histograms with custom bucket boundaries** at ingestion time.

```yaml
scrape_configs:
  - job_name: checkout_classic_to_nhcb
    scrape_native_histograms: true
    convert_classic_histograms_to_nhcb: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["classic-checkout:8080"]
```

For a **classic-only** histogram, this config retains **both NHCB and classic** during transition. Once tested, `always_scrape_classic_histograms` can be flipped to `false` to ingest only NHCB, provided no queries or rules still depend on `_bucket`.

**Constraints you must not ignore:**

- NHCB **is not** a native exponential-bucket histogram emitted directly by the client; precision remains limited by the source's classic bucket boundaries.
- If an exporter **already emits native parts** and `scrape_native_histograms: true`, Prometheus prefers true native and **does not create a colliding NHCB**. `always_scrape_classic_histograms` decides whether classic is also ingested.
- Only enable conversion on a scrape job after confirming downstream consumers and remote backends accept histogram samples. Keeping classic temporarily adds series/sample cost; set a deadline to finish migration.
- Inconsistent classic bucket boundaries across instances can prevent NHCBs from merging cleanly. Check bucket boundaries across replicas when writing `sum by(...)`.

For instance, if an older client only defines buckets `0.1`, `0.3`, `1`, and `+Inf`, NHCB cannot reconstruct exact per-request latencies or create fine resolution across the `0.3–1` range.

## 9. Bucket Limits and Resolution

Native histograms with many buckets can consume memory, CPU, TSDB disk, and bandwidth. Prometheus provides control knobs:

```yaml
scrape_configs:
  - job_name: checkout_native_bounded
    scrape_native_histograms: true
    native_histogram_bucket_limit: 200
    native_histogram_min_bucket_factor: 1.1
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

| Config key | Meaning | Things to watch |
|---|---|---|
| `native_histogram_bucket_limit` | Max total negative and positive buckets in **one native histogram** per scrape; `0` means unlimited | Prometheus may **reduce resolution** to fit the limit; if it still cannot fit, the scrape fails |
| `native_histogram_min_bucket_factor` | Minimum threshold for growth factor between buckets | Prevents overly fine schemas; lowering resolution sacrifices distribution precision |
| `scrape_protocols` | Format negotiation order | Omitting `PrometheusProto` can prevent receiving native histograms |
| `sample_limit` / `body_size_limit` | Sample and HTTP body budgets | Re-evaluate actual costs when switching classic ↔ native; limits can fail scrapes |
| `scrape_interval` / `scrape_timeout` | Scrape cadence and HTTP timeout | Measure exporter load and latency; arbitrary changes affect PromQL/rules |

`200` buckets and a `1.1` factor are **study examples**, not universal presets. Histogram resolution should match real SLOs, tail lengths, traffic, target count, scrape interval, and memory/TSDB/backend limits. If queries need accurate rates of requests ≤ 300ms, coarsening resolution can affect estimation error.

Before enabling limits on older versions, **run `promtool check config` with the `promtool` binary matching your Server**: not every 2.x/3.x release supports all keys. Never hack an exporter to work around a parser that does not support the schema.

## 10. PromQL: Verifying the Right Sample Type Was Ingested

Suppose an exporter emits `checkout_request_duration_seconds` with labels `route`, `job`, and `instance`.

### 10.1. Querying Native Histograms

```promql
# Native histogram instant vector, if native samples exist at query time.
checkout_request_duration_seconds{job="checkout_native"}
```

```promql
# Requests per second derived from native histogram samples.
sum by (route) (
  histogram_count(rate(checkout_request_duration_seconds{job="checkout_native"}[5m]))
)
```

```promql
# Mean processing duration (seconds) by route.
sum by (route) (
  histogram_sum(rate(checkout_request_duration_seconds{job="checkout_native"}[5m]))
)
/
sum by (route) (
  histogram_count(rate(checkout_request_duration_seconds{job="checkout_native"}[5m]))
)
```

```promql
# p95 by route: merge histograms across instances first, compute quantile second.
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_request_duration_seconds{job="checkout_native"}[5m])
  )
)
```

Notes:

- `rate()` handles counter histograms over the window, including resets; underlying counter/gauge histogram nature and mergeable schemas must still be valid.
- `histogram_count()` and `histogram_sum()` operate on histogram samples, not classic `_count`/`_sum` float series.
- If a migration leaves float samples mixed with histogram samples in **the same series and window**, range functions such as `rate()` will **drop the series from results and emit a warning** rather than silently producing bad distributions. Check API warnings and migration boundaries.
- When `rate(...)` lacks enough samples in `[5m]`, results may be empty; check scrape interval, traffic, and rollout timing.

### 10.2. Classic Queries for Comparison

```promql
# Requests/second from classic histogram.
sum by (route) (
  rate(checkout_request_duration_seconds_count{job="checkout_migration"}[5m])
)
```

```promql
# Classic p95: must preserve le label when summing buckets.
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_request_duration_seconds_bucket{job="checkout_migration"}[5m])
  )
)
```

To compare fairly during migration, run **two independent queries** on the same `job`/`route`/time range while `always_scrape_classic_histograms: true` and the exporter emits both. Small p95 differences can come from differing bucket resolutions; large discrepancies warrant checking schemas, labels, missing data, resets, or exporter differences.

**Avoid:** `sum(rate(metric_bucket[5m]))` plus `histogram_count(rate(metric[5m]))` for throughput. When both representations come from the same observations, adding them **double-counts every request**.

## 11. Verifying Exporter, Negotiated Protocol, and Ingestion Outcome

Never rely on `up` alone. A scrape that succeeds over HTTP yet ingests only classic histograms is a **valid** state if the exporter lacks native support or fell back to text.

### Step 1 — Verify Running Version and Config

```bash
prometheus --version
promtool check config prometheus.yml
```

After updating YAML, reload Prometheus using your deployment procedure and verify:

```promql
prometheus_config_last_reload_successful
```

Inspect target `checkout_native` in **Status → Targets**, verifying scrape URL, timeout, auth, and TLS. `up{job="checkout_native"} == 1` only proves HTTP scraping succeeded, **not that native histograms exist**.

### Step 2 — Check Exporter HTTP Capabilities

In a lab, query what formats the exporter supports:

```bash
# Check text exposition (classic series are human-readable).
curl -fsS http://checkout-exporter:8080/metrics

# Request Protobuf exposition and inspect the returned Content-Type header.
# Protobuf payloads are binary: inspect headers only, do not read raw output as text.
curl -sS -D - -o /dev/null \
  -H 'Accept: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited' \
  http://checkout-exporter:8080/metrics
```

The exporter address is a placeholder; replace it with an endpoint **Prometheus Server can actually reach**. If the exporter returns text `Content-Type` despite requesting protobuf, native exchange over this path is **unconfirmed**. If `Content-Type` is protobuf, you still need to verify **the payload actually contains native histograms**, not merely classic histograms encoded in protobuf.

In environments with proxies or auth, test from **the same network namespace, TLS CA, and credentials** as Prometheus. Do not enable `insecure_skip_verify` to bypass certificate errors and never place bearer tokens in URL queries.

### Step 3 — Verify Histogram Samples in Queries / API

Query:

```promql
checkout_request_duration_seconds{job="checkout_native"}
```

Inspect via the Prometheus Expression Browser or query API:

```bash
curl -fsSG \
  --data-urlencode 'query=checkout_request_duration_seconds{job="checkout_native"}' \
  http://127.0.0.1:9090/api/v1/query
```

When the API returns a vector containing native histogram samples, JSON results include a **`histogram`** field rather than only a float `value`. Inspect response payloads, query warnings, and sample timestamps. Conversely, `checkout_request_duration_seconds_bucket` indicates classic buckets are being ingested. Exact rendering depends on UI/API version and which component is queried (Prometheus Server vs. remote backend).

**Strongest verification:** queries `histogram_count(rate(...[5m]))` and `histogram_quantile(..., sum by (...)(rate(...[5m])))` produce expected per-route results over a sufficient window. If only classic `_bucket` series appear, revisit exporter capability and protocol checks.

### Step 4 — Monitor Scrape and TSDB Metrics

```promql
up{job="checkout_native"}
```

```promql
scrape_duration_seconds{job="checkout_native"}
```

```promql
scrape_samples_scraped{job="checkout_native"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout_native"}
```

```promql
prometheus_tsdb_head_series
```

These metrics verify scrape health and series-count shifts, yet **do not directly report how many histogram samples are native**. Native histograms can cut series counts while sample payload sizes and parse costs shift. Monitor CPU/RAM, WAL, query duration, remote write backlog, and storage sizing throughout rollout.

## 12. Remote Write: Local Ingestion Does Not Guarantee Backend Delivery

If Prometheus writes both to local TSDB and to a central system, check the **remote_write** path separately. For standard remote write v1 messages:

```yaml
remote_write:
  - name: central_metrics
    url: https://metrics.example.internal/api/v1/push
    send_native_histograms: true
```

This endpoint is illustrative; use your backend's actual URL, TLS, and auth. `send_native_histograms: true` enables sending native histograms with `prometheus.WriteRequest` messages, yet **does not create native histograms from classic ones** and cannot fix a backend that lacks support for this sample type.

When configuring `protobuf_message: io.prometheus.write.v2.Request` (Remote Write 2.0), `send_native_histograms` becomes a **no-op** because v2 messages always send native histograms; verify the receiver supports v2 before switching protocols. Sending to an incompatible receiver can cause series to be dropped/rejected or generate pipeline errors; never use `up=1` on the target to assume data reached remote storage.

Watch `prometheus_remote_storage_samples_pending`, failed/retried totals, sent timestamps, and sender/receiver logs. Compare native histogram queries **in local Prometheus** vs. **the central backend/Grafana** over the same time window. When local has data yet remote lacks it, the issue likely lies in **remote_write/receiver/query backend**, not the scrape URL.

Downstream components such as federation, recording rules, Grafana, remote TSDBs, and query federation must also support histogram samples. Not every protocol or component in an observability stack transports native histograms automatically.

## 13. Common Issues and How to Isolate Them

| Symptom | Possible cause | Check / remediation |
|---|---|---|
| `promtool check config` rejects keys as unknown | Prometheus/`promtool` too old for `scrape_native_histograms` or tuning keys | Check `--version`; use syntax for your minor version or plan an upgrade |
| Passed `--enable-feature=native-histograms` in 3.9+ yet no native appears | Feature flag is a no-op | Set `scrape_native_histograms: true` in `global` or job |
| `up=1` yet only `_bucket` exists | Exporter is classic-only, scrape flag disabled, or negotiation fell back to text | Check exporter, `Content-Type`, and `PrometheusProto` in `scrape_protocols` |
| `up=1` yet native metric is empty | Native not instrumented / no observations, wrong selector, or exporter not emitting | Query unsuffixed name, inspect exporter data and traffic window |
| `up=0` after enabling native | Exporter/proxy fails on protobuf, unsupported schema, bucket limit exceeded | Check `lastError` in Targets, logs, `Content-Type`, and limits; roll back config temporarily |
| Classic `_bucket` disappears after enabling native | Dual exporter and default only ingests native | Temporarily enable `always_scrape_classic_histograms: true`, update rules/dashboards |
| Classic-only exporter yet want fewer time series | Client lacks native support | Consider `convert_classic_histograms_to_nhcb` if supported, test in lab |
| `histogram_quantile()` returns empty | Classic query uses wrong selector, missing data/window, unexpected histogram type | Compare unsuffixed name vs. `_bucket`; inspect `rate` and API histogram samples |
| Range query emits warnings or gaps across migration | Mixed float and histogram samples in one series within the range | Inspect warnings, query pre/post-migration windows separately, avoid skewing SLOs |
| p95 differs between two environments | Different schemas/buckets, missing labels, mismatched windows, non-native backend | Compare local vs. remote, request counts, instance labels, and intervals |
| Local has native yet remote lacks it | `send_native_histograms` unset on v1, unsupported receiver, queue failures | Check remote write protocol, backend docs, error/queue metrics, and receiver queries |
| RAM/CPU rises after enabling | Protobuf parsing overhead or excessive resolution/bucket counts | Measure before/after load, inspect `native_histogram_bucket_limit` and `native_histogram_min_bucket_factor` |

**Do not try to fix every error with `sample_limit` or `metric_relabel_configs`.** If the parser cannot read exposition or the exporter lacks native data, post-scrape sample filtering cannot "turn" classic into native (aside from dedicated NHCB conversion). And if the TSDB already holds classic series, config changes affect **future samples only**; historical blocks are not retroactively converted.

## 14. Controlled Migration Procedure

A production rollout should proceed **job by job or exporter group by exporter group**:

1. **Inventory versions:** Prometheus, exporters/client libraries, remote write receivers, Grafana/query backends. Document whether each exporter is classic-only, native-only, or dual.
2. **Pick a pilot metric:** a latency histogram with clear SLOs and enough routes/instances to compare; avoid starting with a metric carrying `request_id` or abnormal cardinality.
3. **Capture baseline:** record p95/p99, `rate(_count)`, `_bucket`, series counts, scrape duration, CPU/RAM, remote write pending, and backend resources.
4. **Enable per job:** set `scrape_native_histograms: true`; if dual exporter, enable `always_scrape_classic_histograms: true` during verification.
5. **Verify protocol and data:** check scrape URL, `Content-Type`, query API returning native histograms, and `histogram_count(rate(...))` and `histogram_quantile(... rate(...))`.
6. **Compare dashboards and rules:** migrate PromQL from `_bucket` to unsuffixed histogram samples. Test alerts on live data, including low traffic and counter resets.
7. **Verify downstream:** local TSDB, remote write, remote storage, Grafana, and rulers. Never drop classic until the new pipeline is proven end-to-end.
8. **Measure costs:** did series count drop; did bytes/sample, scraper CPU, WAL, query latency, or remote write bandwidth/ingest increase?
9. **Complete migration:** disable `always_scrape_classic_histograms` on dual jobs only after all consumers have migrated; document retention and how to query pre/post-migration history.
10. **Keep a rollback plan:** if exporters or parsers fail, disable `scrape_native_histograms` or revert to the verified config, keeping classic data available over the rollback window.

**Do not expect retroactive conversion:** historical data in the TSDB and remote storage may already be stored as classic. Enabling native or NHCB today does not rewrite older blocks into the new format.

## 15. Hands-On Exercise: Verifying Three Target Types

### Prerequisites

You need Prometheus **3.8+** (or a newer version verified to support the keys below), matching `promtool`, one classic-only target, and one dual/native target capable of serving Prometheus Protobuf, plus access to Targets, PromQL, and logs. Use a lab environment only. Hostnames and metric names below are illustrative; substitute real targets.

### Part A — Initialize and Validate Config

Use:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: classic_only
    static_configs:
      - targets: ["legacy-metrics:8080"]

  - job_name: native_pilot
    scrape_native_histograms: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["native-metrics:8080"]
```

1. Run `promtool check config prometheus.yml`.
2. Reload per your operational process and confirm `prometheus_config_last_reload_successful == 1`.
3. Open Targets and check `up` for each job in PromQL. If not UP, fix DNS, auth, TLS, or the exporter before investigating histogram types.
4. Confirm `native_pilot` returns unsuffixed histogram samples via the query API and `classic_only` has `_bucket`.

### Part B — Compare Classic and Native Queries

With a live `checkout_request_duration_seconds` metric in the lab:

```promql
# Classic p95.
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# Native p95.
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_request_duration_seconds[5m])
  )
)
```

For an apples-to-apples comparison, add `job="native_pilot"` to both queries while the dual endpoint is scraped in keep-both mode. Also run `histogram_count(rate(checkout_request_duration_seconds{job="native_pilot"}[5m]))`; if empty, check native samples and protocol negotiation. Do not jump to conclusions solely from a few-percent difference between native and classic p95, since estimation algorithms differ.

### Part C — Test Migration and Fallback

1. On the dual job, toggle `always_scrape_classic_histograms: true` and then `false`; observe whether classic `_bucket` continues appearing in **new data**. Remember instant queries may still display old series during lookback until they go stale.
2. On the classic-only exporter, enable `scrape_native_histograms: true` while keeping `convert_classic_histograms_to_nhcb: false`; verify only classic series appear when native parts are absent.
3. Enable `convert_classic_histograms_to_nhcb: true` and `always_scrape_classic_histograms: true` on the classic-only job if supported by your version; check via the query API whether both NHCB and classic exist side-by-side.
4. In a lab with a native-compatible receiver, configure `remote_write.send_native_histograms: true` for v1 messages; compare local vs. remote native queries.
5. Track scrape duration, TSDB head series, CPU/RAM, and remote write queue and record the impact. Never raise `bucket_limit` sky-high just to hide an error without understanding its cause.

### Self-Assessment Questions

1. **If `scrape_native_histograms: true` is enabled yet the exporter emits only classic, do you get native exponential histograms?** No. Only classic, unless NHCB conversion is enabled, which produces NHCB.
2. **In Prometheus 3.9+, is adding `--enable-feature=native-histograms` alone sufficient?** No; that flag is a no-op, so you must configure scraping explicitly.
3. **Why can `up=1` appear while `histogram_count(rate(metric[5m]))` returns empty?** Because the HTTP scrape may succeed without ingesting native histogram samples, or data/window/query selectors do not match.
4. **With dual histograms and `always_scrape_classic_histograms: true`, should you add classic `_count` to native `histogram_count()`?** No; they usually represent the same observations and would double-count.
5. **If an exporter does not support `PrometheusProto`, is enabling native scrape enough?** Not enough; Prometheus can fall back to classic text and will not receive native parts.
6. **Does NHCB allow deriving accurate p99 beyond the original classic bucket boundaries?** No; resolution remains constrained by the original classic histogram.

## 16. Official References

- [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/): status by version, exposition format, dual/native ingestion, NHCB, and remote write.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_native_histograms`, `scrape_protocols`, `always_scrape_classic_histograms`, `convert_classic_histograms_to_nhcb`, bucket limits, and `remote_write`.
- [Prometheus — Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): feature and config key changes across 3.x, including flag behavior from 3.9 onward.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms, quantile estimation, and SLO ratios.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()`, `histogram_sum()`, and `histogram_count()`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query responses with histogram samples and warnings.
- [Prometheus — Remote Write](https://prometheus.io/docs/specs/remote_write_spec_2_0/): compatibility when transmitting histogram samples to receivers.

**Key takeaway:** Scraping native histograms requires verifying **all four layers**: Prometheus version, scrape configuration, exporter/Protobuf format, and TSDB/querying—plus the receiver layer if remote storage is used. On Prometheus 3.8+, set `scrape_native_histograms: true` explicitly; during migration, keep classic via `always_scrape_classic_histograms: true` as needed; for classic-only exporters, consider NHCB conversion. Conclude migration to native is working only after **live queries show histogram samples and PromQL SLO expressions produce results**, not solely from `up` or reload status.
