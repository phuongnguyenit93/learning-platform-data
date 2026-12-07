# Selecting Recording Rule Outputs to Reduce Upper-Tier Data Transfer

A monitoring setup has 20 Prometheus servers running across application clusters. Each server retains hundreds of thousands of time series so on-call engineers can drill down to individual Pods, HTTP routes, or status codes. The operations team wants an **upper-tier** Prometheus displaying traffic, error ratios, and latency per service across all clusters. The naive yet dangerous approach is configuring the upper tier to scrape `/federate` with an overly broad selector, pulling nearly all raw lower-tier metrics: inflating network traffic, cardinality, RAM, TSDB storage, and query latency without commensurate benefit.

Instead, lower-tier Prometheus servers can **precompute recording rules at the service/namespace/cluster level**, while the upper tier selects only **the aggregated time series**. For instance, from thousands of `http_requests_total` series across `pod`, `instance`, `route`, `method`, and `code`, the lower tier writes a compact set of `service:http_requests:rate5m` series keeping only the labels required for SLOs. The upper tier scrapes only those recording rule outputs.

That is the goal of this lesson in the **Federation** chapter of `OBSERVABILITY_METRICS_PROMETHEUS`: building Prometheus knowledge from the time-series model and scrape/discovery/relabeling through PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. The lesson centers directly on **“Selecting recording rule outputs to reduce upper-tier data transfer,”** without turning federation into a raw-data mirror or sacrificing accurate SLO math.

**Core principle:** the lower tier retains detail for debugging; the upper tier needs only **sufficient aggregates** for global queries. “Reducing series count” succeeds only when **critical metrics still compute accurately**, required analytical dimensions remain intact, and missing data is surfaced clearly.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **hierarchical federation** and why recording rules govern upper-tier ingestion volume.
2. Distinguish scraping **raw series** from `/federate` vs. scraping **output series** from lower-tier recording rules.
3. Design output labelsets tailored to actual upper-tier queries rather than preserving every source label.
4. Select the combination of **total requests/s, error requests/s, histogram bucket rates, sum/count rates, and target inventory** sufficient for SLO math.
5. Apply the correct order—**`rate(counter[window])` before `sum`**—and avoid unweighted averages of ratios or quantiles.
6. Author recording rule files for lower-tier **Server-mode** Prometheus and validate with `promtool check rules`.
7. Write **upper-tier** Prometheus scrape configs with `metrics_path: /federate`, `params.match[]`, `honor_labels: true`, and narrow selectors.
8. Distinguish **external labels** from labels present during local rule evaluation, preventing collisions across clusters or HA replicas.
9. Estimate upper-tier series/sample reduction and trade-offs across evaluation intervals, federation intervals, rule CPU, and data lag.
10. Diagnose cases where federation scrapes succeed yet recording rules are missing, stale, mislabeled, or producing unexpected output series.

## 2. Architecture: Two Tiers, Two Granularity Needs

```mermaid
flowchart TB
    subgraph leaves["Lower Tier — Per-Cluster Prometheus"]
      EXP["Exporters and application /metrics"] --> SCR["Scrape raw metrics"]
      SCR --> TSDB["Local TSDB: pod, instance, route, code detail"]
      TSDB --> RULE["Recording rules: service-level rates and buckets"]
      RULE --> FED["/federate: rule output selectors only"]
    end
    subgraph parent["Upper Tier — Aggregation Prometheus"]
      FS["Scrape /federate every 30–60s"] --> PTSDB["Global TSDB: fewer series, stable labels"]
      PTSDB --> Q["Global PromQL / Grafana / alerts"]
    end
    FED --> FS
```

In **hierarchical federation**, the upper-tier Prometheus **scrapes** the `/federate` endpoint of lower-tier Prometheus servers rather than receiving **remote_write pushes** from them. The two data paths differ fundamentally:

| Characteristic | Federation | Remote write |
|---|---|---|
| Who initiates the transfer? | Upper tier **pulls/scrapes** lower tier | Lower tier **pushes** to receiver |
| Entry point | `GET /federate` with `match[]` | Remote-Write HTTP POST endpoint |
| Unit of selection | **Current instant-vector series** matching selectors | Samples in WAL/queue stream, filtered by `write_relabel_configs` |
| Can it select recording rule outputs only? | Yes, by metric name/labels | Can filter, though fundamentally not a federation scrape |
| Copies all historical samples automatically? | No | Not a bulk historical backfill from TSDB blocks |
| Best fit | Upper-tier rollups, cross-service views | Central remote store, long-term storage, Agent mode |

**Federation is not automatic “historical downsampling.”** `/federate` returns **current values** of time series matching selectors; the upper tier scrapes on a schedule and builds a new time series from those snapshots. There is no “copy full history from all blocks” operation triggered by changing `scrape_interval`.

### 2.1. Tasks That Belong on the Lower Tier

Troubleshooting examples:

- Which **Pod**, request path, or route returned HTTP 500s.
- CPU/memory of individual containers or instances.
- Raw histogram buckets or native histograms detailed by endpoint.
- Exporter errors, scrape gaps, and temporary diagnostic labels.

These produce higher series counts and support **local drill-down**. The upper tier usually needs only a service/namespace/cluster view to spot **which service is degraded**, then links to the lower-tier dashboard for deep investigation.

### 2.2. Tasks That Belong on the Upper Tier

- Total request rate and 5xx rate per service.
- Cluster-wide and region-wide 5xx ratios and traffic.
- p95/p99 latency computed from **properly aggregated buckets**, never averaged Pod p95s.
- Count of healthy/seen targets, or aggregated SLO status.
- CPU/memory usage and saturation along operational dimensions.

**Not every signal suits pre-aggregation.** Some alerts must catch **a single failing Pod** even when the service-wide error ratio stays tiny; keep detailed rules/alerts on the lower tier or export a dedicated scoped health signal.

## 3. How Does Federation Select Time Series Using `match[]`?

The `/federate` endpoint requires **at least one `match[]` parameter**, where each parameter is an **instant-vector selector**.

```bash
# Test against a lower-tier Prometheus in the lab.
curl -sS --get 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
```

A selector can constrain additional labels:

```text
match[]={__name__="service:http_requests:rate5m",namespace="checkout"}
```

Multiple `match[]` parameters combine via **union**, not intersection:

```bash
curl -sS --get 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}' \
  --data-urlencode 'match[]={__name__="service:http_request_duration_seconds_bucket:rate5m"}'
```

**Do not confuse them:** two `match[]` parameters mean **select both sets of series**, not require a single series to match both metric names at once.

### 3.1. Broad vs. Narrow Selectors

| Selector | Meaning | Assessment |
|---|---|---|
| `{__name__="service:http_requests:rate5m"}` | Only one defined output metric | Preferred for strict control |
| `{__name__=~"service:.*:rate5m"}` | Any metric matching prefix/suffix | Acceptable if rule naming is strictly governed |
| `{namespace="checkout"}` | All series in that namespace | **Too broad** if raw metrics exist |
| `{job="api"}` | All series for that job, mixing raw and rules | Not suitable for upper tier by default |
| `{__name__=~".*"}` | Any metric name, including empty string | Invalid standalone selector in PromQL; avoid |
| `{__name__=~".+"}` | Nearly every named series | Syntactically valid, **extremely risky** |

Even when a broad selector happens to return only a few thousand series, evaluating matchers across the TSDB index and serving payloads costs resources. **Establish a trusted namespace for rule names** with explicit budgets and owners.

### 3.2. Federation Does Not Execute Arbitrary PromQL in `match[]`

```text
match[]=sum by (service) (rate(http_requests_total[5m]))
```

This is **not a valid instant-vector selector** for `/federate`. To pull `sum(rate(...))` upward, **define a recording rule** on the lower tier; once the rule emits `service:http_requests:rate5m`, `match[]` simply selects that series.

## 4. Where Should Rules Run? Leaf vs. Parent

```text
Leaf Prometheus Server:
    scrapes raw metrics
    evaluates recording rules every 30s
    writes rule outputs as new local series
    /federate serves existing rule outputs

Parent Prometheus Server:
    scrapes /federate from leaves every 60s
    stores selected rule outputs
    queries global dashboards/alerts
```

Placing recording rules **on the leaf** keeps the parent from **pulling raw series** solely to aggregate them. Putting recording rules **only on the parent** while federation still scrapes all raw metrics **saves zero data transfer or cardinality**: the parent still ingests every raw series before evaluating the rule.

**Reasonable exception:** the parent can compute **region-wide recording rules** by aggregating small **leaf outputs** it already pulled—for example, leaf outputs per-service request rates, and the parent rolls them up into regional totals. Still, the parent ingests only selected leaf outputs.

### 4.1. Agent Mode Cannot Replace a Leaf Server Rule Engine

Prometheus Agent mode is optimized for scraping + remote write and **does not evaluate local recording rules or serve local PromQL** like Server mode. If a leaf runs in Agent mode, you cannot expect it to produce `service:http_requests:rate5m` and serve `/federate` like Prometheus Server. Hierarchical federation with leaf recording rules requires **Prometheus Server mode** or an equivalent rule-evaluating component in that spot.

## 5. Defining the “Minimal Output” Driven by Upper-Tier Queries

Before choosing rules, map out **upper-tier queries and SLOs**:

| Requirement | Dimensions to keep | Need raw series? | Recommended output |
|---|---|---|---|
| Total HTTP requests/s per service | `namespace, service` | No | Total request rate/service |
| 5xx rate/ratio per service | `namespace, service` | No | 5xx rate + total rate |
| Breakdown of 200/404/500 codes | `namespace, service, code` | No Pod/instance needed | Request rate/service/code |
| p95 latency per service | `namespace, service, le` | No Pod needed | Classic histogram bucket rate/service/le |
| Mean latency per service | `namespace, service` | No | Sum rate + count rate |
| CPU load by cluster/service | `namespace, service` | Usually no | Total CPU cores/rate + capacity |
| A single crash-looping Pod | `pod/instance` | **Yes**, to identify Pod | Keep at leaf, or export scoped alert/signal |
| Availability of known targets | `job/service` | Not necessarily | Up count + seen count / expected inventory |
| Cross-region SLO | `region, cluster, service` | No Pod needed | Leaf outputs carrying cluster/region labels |

**Labels not needed** must be aggregated away (e.g., `sum by(namespace,service)`), not merely hidden in Grafana legends. If outputs still keep `instance` or `pod`, **series counts barely drop**.

### 5.1. Principle of Preserving “Sufficient Statistics”

An aggregated metric can only be rolled up further accurately if **sufficient statistics** remain:

- **Totals/counts:** keep additive quantities (sums, counts, rates), not ratios alone.
- **Error ratios:** keep **numerator** and **denominator**; never average ratios.
- **Mean latency:** keep **sum** and **count**; never average means.
- **Classic histogram quantiles:** keep **bucket counts/rates by `le`**; never average quantiles.
- **Native histograms:** when formats align, aggregated histogram samples can be kept, though native histogram federation must be verified.
- **Availability:** distinguish **up targets** from **expected target inventory**; summing `up` alone misses targets dropped from service discovery.

## 6. Source Label Example: Why Raw Federation Is Expensive

One service has:

```text
60 pods
10 route templates
4 HTTP methods
6 status codes
1 cluster
```

**Theoretical maximum** Cartesian product for one metric:

```text
60 × 10 × 4 × 6 = 14,400 time series.
```

Not every combination occurs in practice, so you won't always hit exactly 14,400 series. Still, if the upper tier needs traffic only **by service and status code**, it may need at most **6 series per service** instead of thousands of Pod/route/method series.

**Practical reduction:** write a leaf recording rule:

```promql
sum by (namespace, service, code) (
  rate(http_requests_total[5m])
)
```

This collapses `pod`, `instance`, `route`, `method`, and any dimensions omitted from `by(...)`. **However**, labels like `namespace`, `service`, and `code` must actually exist on the raw series after scraping/relabeling. Grouping cannot conjure labels that only exist mentally in target names.

### 6.1. Lower Output Cardinality Does Not Reduce Leaf CPU

The leaf still **scrapes and ingests every raw series** and spends CPU evaluating recording rules. The primary savings are:

1. Fewer series and samples **re-scraped and stored on the parent**.
2. Lower cross-tier network traffic.
3. Lower cardinality and dashboard/query cost on the parent.
4. Faster global queries because the parent no longer groups millions of raw series.

**Do not expect the leaf to shrink raw ingestion or TSDB Head memory** just because federation pulls rule outputs. In fact, the leaf stores the newly recorded series and pays rule-evaluation overhead.

## 7. Naming Conventions for Stable Output Selection

Prometheus recommends structuring recording rule names as:

```text
level:metric:operations
```

Examples:

```text
service:http_requests:rate5m
service:http_requests_5xx:rate5m
service:http_request_duration_seconds_bucket:rate5m
service:http_request_duration_seconds_sum:rate5m
service:http_request_duration_seconds_count:rate5m
```

Here `level=service` indicates the aggregation level, and suffix `rate5m` indicates **a Counter rate over a 5-minute window**, not a raw Counter. **Never call `rate()` again** on this output series: even though the metric name contains `requests`, each evaluated sample is already a rate (Gauge-like).

### 7.1. Naming Conventions Do Not Strip Output Labels Automatically

The name `service:http_requests:rate5m` does not force Prometheus to drop `pod` or `route`. **The expression itself**:

```promql
sum by (namespace, service, code) (
  rate(http_requests_total[5m])
)
```

determines output labels. Writing:

```promql
rate(http_requests_total[5m])
```

keeps all raw selector labels on every output series, leaving upper-tier cardinality **unreduced**.

### 7.2. `by` vs. `without`

`sum by (namespace,service)(...)` retains only the two listed labels, fitting scenarios where **the output labelset is a strict fixed contract**. `sum without (pod,instance,route)(...)` keeps all labels **except** those three. Using `without` preserves unexpected useful labels like `environment` or `region`, yet risks leaking **new dynamic labels** that cause cardinality explosions.

**Practice:** govern output labels via rule reviews, real metadata checks, and unit tests; pick `by` or `without` per system policy rather than dogmatically.

## 8. Rule 1 — Traffic and Errors by Service + Status Code

Suppose the source holds:

```text
http_requests_total{
  namespace="checkout",service="payments",
  instance="10.0.0.5:8080",pod="payments-7cd...",
  route="/orders/{id}",method="GET",code="200"
}
```

Output `(namespace,service,code)` to **keep per-code 5xx breakdown** while dropping Pod/route/method:

```yaml
# /etc/prometheus/rules/federation-leaf.rules.yml — placed on leaf Prometheus Server.
groups:
  - name: federation-service-http
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service, code) (
            rate(http_requests_total[5m])
          )
```

When each service emits codes `200`, `201`, `400`, `404`, `500`, and `503`, output has at most **6 series/service** (assuming only those code values exist). Compared to raw 60 pods × 10 routes × 4 methods × 6 codes = 14,400 series, output volume is dramatically smaller.

### 8.1. Why Must `rate` Run Before `sum`?

```promql
# CORRECT: handles resets independently on each raw Counter series.
sum by (namespace, service, code) (
  rate(http_requests_total[5m])
)
```

Never replace with:

```promql
# WRONG in many scenarios: sums Counters first, masking individual Pod resets.
rate(
  (sum by (namespace, service, code) (http_requests_total))[5m:]
)
```

One Pod resetting its Counter to 0 while another Pod increments can dip the sum or hide the reset; taking `rate` **on raw Counters first** handles per-series resets cleanly before summing rates.

### 8.2. Parent Computes Ratio from Recorded Status Codes

```promql
sum by (cluster, namespace, service) (
  service:http_requests:rate5m{code=~"5.."}
)
/
sum by (cluster, namespace, service) (
  service:http_requests:rate5m
)
```

**Prerequisites:** the parent received an accurate `cluster` label from federation, and status code labels are three-digit strings matching `5..`. When no HTTP 5xxs occur, **the numerator may have no series**; the ratio expression will **not automatically emit 0**. That is *absence* semantics, requiring explicit handling if SLOs expect zero when errors are absent and the denominator has data.

### 8.3. Why Exporting by `code` Beats Exporting Only a Ratio

If you export only:

```text
service:http_error_ratio:ratio5m{service="payments"} = 0.01
```

the upper tier cannot tell whether 1% came from 10/1,000 or 10,000/1,000,000 requests. **You cannot compute a regional ratio by averaging per-service ratios** when traffic differs across services. To aggregate further, export **numerator/denominator**, or export per-code rates for the parent to sum.

## 9. Rule 2 — Minimal Profile for Total Rate and 5xx Rate

If the upper tier **does not** need per-code charts and only needs the **error ratio**, you can shrink to **two series/service**:

```yaml
groups:
  - name: federation-service-slo
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          or
          (0 * service:http_requests:rate5m)
```

Here `code` holds HTTP status strings such as `"500"` or `"503"`. `or (0 * total_rate)` emits **0 errors/s** whenever a service has total traffic yet zero 5xx series. Both rules sit **in the same group** and evaluate sequentially, so the second rule can reference the first rule's result at that evaluation timestamp.

**Never load both section 8 and section 9 rules under the same metric name `service:http_requests:rate5m` with differing labels in the same Prometheus!** They are **alternative profiles**. Pick the profile matching real queries and document the output contract; if both code breakdowns and totals are needed, give them distinct names to avoid overwriting or mixing semantics.

### 9.1. Parent Computes the Error Ratio

```promql
service:http_requests_5xx:rate5m
/
service:http_requests:rate5m
```

When both metrics share identical source labels besides metric name, PromQL's default vector matching pairs them cleanly after stripping the metric name; adding a shared `cluster` label during federation keeps matching intact.

When total request rate **equals 0**, `0/0` has no valid SLO meaning (producing NaN). Do not blindly wrap in `clamp_min(..., 1)`, which distorts real ratios at low traffic. Instead, filter out zero-traffic services:

```promql
(
  service:http_requests_5xx:rate5m
  /
  service:http_requests:rate5m
)
and
(
  service:http_requests:rate5m > 0
)
```

**Important distinction:** zero traffic, missing data, and lost targets must stay distinct at availability monitoring. Zero-filling the error rule is safe only when **total request rate exists**; it must never fabricate metrics for a vanished service.

### 9.2. Computing Regional Ratios Across Services

Suppose cluster A has 10 errors/1,000 requests (1%) and cluster B has 30 errors/100 requests (30%). Unweighted average is 15.5%, **wrong** for the overall error ratio:

```text
Regional errors:    10 + 30 = 40
Total requests:  1,000 + 100 = 1,100
True error ratio: 40 / 1,100 ≈ 3.64%
```

On the upper tier:

```promql
sum by (service) (service:http_requests_5xx:rate5m)
/
sum by (service) (service:http_requests:rate5m)
```

**Do not use:**

```promql
# Wrong when traffic differs:
avg by (service) (
  service:http_requests_5xx:rate5m
  /
  service:http_requests:rate5m
)
```

This is a compelling reason to **export both rates** instead of a single ratio.

### 9.3. Output Profiles by Analytical Granularity

| Profile | Series/service (approx.) | Capabilities |
|---|---:|---|
| **Minimal**: total + 5xx | 2 | Error SLO and traffic; no per-code breakdown |
| **By code**: total rate with `code` | Number of distinct codes | SLO and 200/404/500 breakdown |
| **By code and method** | distinct codes × methods | GET/POST analysis, higher cardinality |
| **By route** | distinct codes × methods × routes | Deep drill-down, approaching raw cardinality |

Output design is a **trade-off between investigation power and cost**, not a blind rule of “fewest series wins” regardless of operational needs.

## 10. Rule 3 — Histogram Buckets for Accurate p95/p99

A service's classic histogram produces Counter series:

```text
http_request_duration_seconds_bucket{le="0.1",service="payments",pod="a"} ...
http_request_duration_seconds_bucket{le="0.3",service="payments",pod="a"} ...
http_request_duration_seconds_bucket{le="1.0",service="payments",pod="a"} ...
http_request_duration_seconds_bucket{le="+Inf",service="payments",pod="a"} ...
http_request_duration_seconds_sum{service="payments",pod="a"} ...
http_request_duration_seconds_count{service="payments",pod="a"} ...
```

If the upper tier needs **service-wide p95** across all Pods and clusters, you cannot export per-Pod `histogram_quantile(0.95, ...)` and average them.

Instead, the leaf exports **bucket rates summed by service and `le`**:

```yaml
groups:
  - name: federation-service-latency
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (namespace, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )

      - record: service:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_sum[5m])
          )

      - record: service:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_count[5m])
          )
```

Each rule output is a **Gauge-like rate** time series per evaluation; `_bucket:rate5m` **is no longer a raw cumulative bucket Counter**. With 10 finite bucket bounds plus `+Inf`, each service emits **11 bucket-rate series**, plus two sum/count rates for **13 series/service** (assuming identical bounds and active data).

### 10.1. Parent Computes p95 Using Bucket Rates

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

For p95 **by cluster**:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

**Always keep `le`** in the sum when computing classic histogram quantiles. Dropping `le` at the leaf destroys bucket distributions so the parent cannot estimate p95/p99. If sources use incompatible bucket bounds, verify whether merging makes sense and avoid assuming a new bucket set can recover lost detail.

### 10.2. Parent Computes Mean Latency Using Sum/Count Rates

```promql
sum by (service) (
  service:http_request_duration_seconds_sum:rate5m
)
/
sum by (service) (
  service:http_request_duration_seconds_count:rate5m
)
```

Unit is **seconds/observation**, provided duration is measured in seconds and both series cover the same observations. Never `avg` per-Pod or per-cluster means; **sum numerator and denominator first, then divide**.

### 10.3. Why Not Export Per-Pod p95 and Run `avg`?

```text
Pod A: 10 requests, p95 ≈ 1.0s
Pod B: 10,000 requests, p95 ≈ 0.1s
Average of two Pod p95s ≈ 0.55s
```

The value 0.55s **is not the p95 of the 10,010 requests**. Quantiles are not linearly associative. Computing merged quantiles requires histogram bucket distributions or an appropriate mergeable distribution structure.

### 10.4. Summary Quantiles Cannot Be Merged

If an exporter emits a Summary:

```text
http_request_duration_seconds{quantile="0.95",pod="a"} ...
http_request_duration_seconds{quantile="0.95",pod="b"} ...
```

those are **precomputed client-side quantiles** with no algebraic way to merge them into a service-wide p95. With Summaries, **`_sum` and `_count`** still compute the **mean**, but p95 cannot be reconstructed. Thus if global p95 is mandatory, instrument with **classic or native histograms** from the start.

### 10.5. Native Histograms Have Their Own Federation Path

Prometheus docs require the **scraping parent** to set:

```yaml
scrape_native_histograms: true
```

when scraping native histograms via federation, along with a compatible Protobuf exposition format. When a metric name mixes **float and native-histogram samples**, federation responses may contain multiple metric families with the same name and differing types; Prometheus handles this specially.

**Do not copy classic `_bucket{le}` rules onto native histograms** without adapting semantics. If leaves aggregate native histograms and the parent merges them further, verify versions, buckets/schemas, and native `histogram_quantile` syntax against official docs.

## 11. Rule 4 — Health Signals: Do Not Export Only `sum(up)`

A single metric like:

```promql
sum by (job) (up)
```

reports the **count of currently reachable targets** present in observation. However, 10 up out of 10 targets vs. 10 up out of 12 targets represent very different availability levels.

Leaves can export:

```yaml
groups:
  - name: federation-target-health
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: |
          sum by (job) (up)

      - record: job:targets_seen:count
        expr: |
          count by (job) (up)
```

On the parent:

```promql
job:targets_up:sum
/
job:targets_seen:count
```

**Critical limit:** `count(up)` counts **targets currently discovered/scraped by Prometheus with valid series**; if a target disappears from discovery entirely, both numerator and denominator drop together and the ratio stays at 100%. To catch lost inventory, track **expected targets** or external monitoring; never try to “fix” it by averaging `up`.

### 11.1. `job` and `instance` Labels in Federation

Because `job:targets_up:sum` keeps `job` and drops `instance`, the upper tier cannot drill down to **which specific instance went down** from this rule alone. That is an **intentional loss of detail**: global dashboards flag “job unhealthy,” and on-call engineers open the leaf Prometheus to investigate.

To alert globally on “Pod X down,” keep `instance`/`pod` or export a tightly scoped signal rather than keeping all raw labels everywhere.

## 12. Rule 5 — CPU/Memory and Semantically Valid Aggregations

Not every metric uses `sum(rate(...))`. Always check the **metric type and quantity**:

| Quantity | Potentially valid aggregation | Common mistake |
|---|---|---|
| CPU time Counter | `sum(rate(..._total[5m]))` | Summing Counters before `rate` |
| Memory bytes Gauge | `sum(...)` for total usage; `max(...)` for peak per use case | `rate(memory_bytes[5m])` called RAM usage |
| Queue depth Gauge | `sum(...)` for total backlog | Using `avg` only and hiding one saturated Pod |
| Saturation ratio | Keep **used/available** or additive components | Unweighted average of ratios |
| Classic histogram | `sum(rate(_bucket[5m])) by(le,...)` | Dropping `le` or averaging p95s |
| Target health | Up count and seen/expected count | Summing `up` alone and claiming availability |

Example service CPU usage (cores) and memory using sample metrics:

```yaml
groups:
  - name: federation-service-resources
    interval: 1m
    rules:
      - record: service:process_cpu_seconds:rate5m
        expr: |
          sum by (namespace, service) (
            rate(process_cpu_seconds_total[5m])
          )

      - record: service:process_resident_memory_bytes:sum
        expr: |
          sum by (namespace, service) (
            process_resident_memory_bytes
          )
```

**Prerequisites:** `process_cpu_seconds_total` and `process_resident_memory_bytes` must carry accurate `namespace,service` labels and **never be double-scraped across duplicate exporter jobs**; otherwise sums double-count or misgroup. Metric names above are illustrative; Kubernetes/cAdvisor use different metric names, labels, and container/`POD` pseudo-series filters.

**Avoid misuse:** if one process is scraped twice under two `job` labels, `sum` counts it twice. Clean up labels and scrape identities before aggregating.

## 13. External Labels: Identifying Sources Without Local Rule Explosions

Each leaf Prometheus can define **external labels**:

```yaml
global:
  external_labels:
    cluster: prod-eu-1
    region: eu-west
    prometheus_replica: leaf-a
```

Prometheus attaches external labels when communicating with **federation, remote storage, and external systems** per configuration semantics; they **do not automatically appear on all raw series in local PromQL**.

### 13.1. Wrong Example: Grouping Locally by an External-Only `cluster` Label

```promql
# DO NOT expect cluster here if it is ONLY defined in global.external_labels.
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

On the leaf, if raw series lack `cluster`, `sum by` cannot conjure that dimension; outputs may lack `cluster`. When the parent scrapes `/federate`, external label `cluster` is attached if missing. Therefore:

```promql
# On the leaf:
sum by (namespace, service) (
  rate(http_requests_total[5m])
)
```

and rely on `cluster="prod-eu-1"` appearing in the parent's federated output. If `cluster` is required **inside local rule expressions**, attach it to local series via scrape/relabel configs rather than relying solely on external labels.

### 13.2. `honor_labels: true` Protects Source Labels

When the parent scrapes `/federate` via job `federate-leaves`, it may want to attach `job="federate-leaves"` and `instance="leaf-a:9090"`. Yet source outputs can already carry meaningful `job` or `instance` labels.

```yaml
scrape_configs:
  - job_name: federate-leaves
    honor_labels: true
    metrics_path: /federate
```

With `honor_labels: true`, if a leaf sample label collides with a parent target label, Prometheus **keeps the leaf label**. Without it, `exported_job`/`exported_instance` appear and the scrape target `job` takes over, breaking selectors.

**Warning:** `honor_labels` does not fix two sources emitting identical labelsets. **Assign unique source identities** (`cluster`, `region`, or meaningful `leaf`/`shard`) and plan HA replica deduplication intentionally.

### 13.3. HA Replicas and Double Counting

Two Prometheus replicas scraping the **same** targets produce duplicate data. If the parent federates both while keeping labels:

```text
{cluster="prod-eu-1",prometheus_replica="a",service="payments"}  100 req/s
{cluster="prod-eu-1",prometheus_replica="b",service="payments"}  100 req/s
```

Then:

```promql
sum by (cluster, service) (service:http_requests:rate5m)
```

returns **200 req/s (double-counted)** when real traffic is 100. **Never treat two replicas as two halves of load to be summed.**

Viable strategies include:

1. Federate only one **active** replica per group with controlled failover; or
2. Use an upper-tier dedup layer aware of replica labels, timestamps, and HA topology; or
3. Shard targets disjointly across leaf shards with clean shard labels.

**Never blindly use `max without(prometheus_replica)` for every metric**: replicas can drift, have partial gaps, or differ across Counter resets and histograms. Deduplication rules must fit the backend and metric semantics.

## 14. Complete Leaf Configuration (Self-Contained Example)

Lower-tier Prometheus Server config:

```yaml
# /etc/prometheus/prometheus.yml on leaf-a — illustrative.
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-eu-1
    region: eu-west
    prometheus_replica: a

rule_files:
  - /etc/prometheus/rules/federation-leaf.rules.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - payments-a:8080
          - payments-b:8080
        labels:
          namespace: checkout
          service: payments
```

A rules file can choose the **minimal profile** plus histograms so the parent can compute SLOs; do not load colliding metric-name profiles from sections 8 and 9 simultaneously.

```yaml
# /etc/prometheus/rules/federation-leaf.rules.yml
groups:
  - name: federation-service-slo
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          or
          (0 * service:http_requests:rate5m)

      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (namespace, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )

      - record: service:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_sum[5m])
          )

      - record: service:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_request_duration_seconds_count[5m])
          )
```

**Important condition:** the YAML attaches `service`/`namespace` on the target; exporters may already emit them, or target/metric relabeling may modify them. Confirm **final actual labelsets**; this example is a self-contained blueprint for series reduction.

### 14.1. Validating Rule Files

```bash
promtool check rules /etc/prometheus/rules/federation-leaf.rules.yml
promtool check config /etc/prometheus/prometheus.yml
```

Passing verifies syntax and schema per `promtool`; **it does not prove exporters emit those metrics**, output cardinality is bounded, or parent federation scrapes succeed. Always query actual output and check rule group evaluation.

### 14.2. Leaf Resource Requirements Do Not Vanish

The leaf still:

- Scrapes and stores **raw metric series**.
- Computes `rate` and `sum` in recording rules.
- Writes **additional** rule output series to its local TSDB.
- Serves `/federate` to the upper tier, consuming CPU, network, and HTTP server resources.

Monitor CPU, rule evaluation duration, missed evaluations, Head series/cardinality, and HTTP scrape load. **Optimizing the parent adds modest overhead at the leaf.**

## 15. Parent Configuration Pulling Recording-Rule Outputs Only

The upper-tier Prometheus Server scrapes leaf `/federate` endpoints using an **explicit** list of output names:

```yaml
# /etc/prometheus/prometheus.yml on parent — example.
global:
  scrape_interval: 1m
  evaluation_interval: 1m
  external_labels:
    monitor_role: global-parent

scrape_configs:
  - job_name: federate-service-slo
    scrape_interval: 1m
    scrape_timeout: 20s
    honor_labels: true
    metrics_path: /federate
    params:
      'match[]':
        - '{__name__="service:http_requests:rate5m"}'
        - '{__name__="service:http_requests_5xx:rate5m"}'
        - '{__name__="service:http_request_duration_seconds_bucket:rate5m"}'
        - '{__name__="service:http_request_duration_seconds_sum:rate5m"}'
        - '{__name__="service:http_request_duration_seconds_count:rate5m"}'
    static_configs:
      - targets:
          - leaf-eu-1:9090
          - leaf-us-1:9090
```

**This is a learning configuration**: DNS, ports, network policies, and auth must match your environment. `leaf-eu-1` needs distinct external labels from `leaf-us-1` so cluster outputs do not collide; if they were two **HA replicas scraping the same target set**, deduplication would be required rather than merely renaming labels.

### 15.1. Why Is an Exact Name List Useful?

If a developer adds `service:debug_events:rate5m`, the parent **does not automatically pull it** just because its name starts with `service:`. New rule names must be reviewed before adding to `match[]`. Regexes can be used:

```yaml
params:
  'match[]':
    - '{__name__=~"service:http_requests.*:rate5m"}'
    - '{__name__=~"service:http_request_duration_seconds.*:rate5m"}'
```

Yet broader regexes risk importing unintended high-cardinality rule outputs. **Every selector must have an owner, series budget, and tested list of matched names.**

### 15.2. The Parent Does Not Re-Run `rate` on Recording Outputs

Because the leaf already exports `service:http_requests:rate5m`, the parent simply runs:

```promql
sum by (cluster, namespace, service) (
  service:http_requests:rate5m
)
```

Never apply `rate(service:http_requests:rate5m[5m])`: this source series **is already a rate**, written as Gauge-like values on each rule evaluation. The parent can write new **global recording rules** summing leaf rates (to speed up dashboards) without ingesting raw Counters.

### 15.3. Federation Authentication and TLS

When a leaf does not expose port 9090 directly and sits behind a TLS/Bearer reverse proxy:

```yaml
scrape_configs:
  - job_name: federate-secure
    scheme: https
    metrics_path: /federate
    honor_labels: true
    tls_config:
      ca_file: /etc/prometheus/certs/leaf-ca.pem
    authorization:
      credentials_file: /etc/prometheus/secrets/federation-token
    params:
      'match[]':
        - '{__name__="service:http_requests:rate5m"}'
    static_configs:
      - targets: [leaf-secure.example.internal:443]
```

This is an example for when the proxy/receiver **genuinely supports Bearer auth**. Never store plaintext tokens in URLs or Git, and never disable TLS verification casually; protect `/federate` because it exposes metric names, labels, and operational state.

## 16. Sequential Verification: Leaf Rule → Federation → Parent

**Step 1 — Did the leaf recording rule create the series?**

```bash
curl -sS --get 'http://leaf-eu-1:9090/api/v1/query' \
  --data-urlencode 'query=service:http_requests:rate5m'
```

If empty, inspect raw metrics, selector labels, `rule_files`, `/api/v1/rules`, evaluation errors, and whether `[5m]` has enough samples.

**Step 2 — Does leaf `/federate` return the right metric?**

```bash
curl -sS --get 'http://leaf-eu-1:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
```

Inspect the **metric name, `cluster/region` labels, and timestamp**. HTTP 200 with a body lacking the needed series **is not a successful verification**.

**Step 3 — Is the parent federation scrape healthy?**

```promql
up{job="federate-service-slo"}
```

`up=1` means the endpoint scrape succeeded; it **does not** prove every rule output is present or fresh. Also monitor **expected leaf inventory**; if a leaf disappears from discovery, its `up` series may vanish rather than turning 0.

**Step 4 — Did the parent ingest the expected series count?**

```promql
count by (cluster, __name__) (
  {__name__=~"service:.*:rate5m"}
)
```

Compare parent output labels with `/federate` output. If `cluster` is missing or rewritten to `exported_cluster`, check `global.external_labels`, `honor_labels`, colliding target labels, and source data.

**Step 5 — Are output timestamps still fresh?**

```promql
time()
-
timestamp(
  service:http_requests:rate5m{cluster="prod-eu-1"}
)
```

Unit is **seconds**, reflecting the age of the sample picked by the instant selector. Note that a series can vanish once staleness/lookback expires; **never** equate “no data” with zero lag. Tune freshness alerts only after checking rule intervals, sample timestamps, and scrape behavior.

## 17. Choosing Evaluation and Federation Scrape Cadences

```text
Leaf scrapes raw exporters:         every 15s
Leaf evaluates recording rules:     every 30s
Parent scrapes /federate:           every 60s
Global dashboard refresh:           every 60s
```

The parent receives only the **current instant-vector snapshot at each federation scrape**. It does not retrieve every point produced by the leaf rule over the past 60 seconds. If the parent scrapes every 10s while the leaf rule updates every 60s, responses repeat **identical source values and timestamps**, increasing HTTP overhead without adding information resolution.

### 17.1. Minimum and Worst-Case Delay

A leaf observation that just missed a rule evaluation may wait for:

1. The next **rule evaluation**.
2. The next **parent scrape**.
3. The next query/dashboard/alert evaluation.

```text
Schedule estimate example:
30s rule interval + 60s federation scrape ≈ up to ~90s
wait until parent ingestion when no scrape/rule failures occur.
```

This is **not a hard SLA**: network errors, scrape gaps, missed evaluations, or reloads can extend delays further.

### 17.2. Timestamp Preservation and `honor_timestamps`

Federation returns **source sample timestamps**; by default the parent respects timestamps provided by the exporter/federation endpoint. If a leaf rule has not updated, repeated scrapes do not manufacture “newer” data under original timestamps. **Never set `honor_timestamps: false` just to make charts look fresh**, as that alters timestamp meaning and hides stalled rules.

### 17.3. `rate` Windows Need Sufficient Samples

A 15s leaf scrape with `rate[5m]` captures plenty of samples and tolerates occasional missed scrapes. If a leaf scrapes every 60s while using `rate[1m]`, too few samples fall in range, producing empty or jittery outputs. Rate window, scrape interval, and rule interval are **three distinct parameters** that must align with SLOs.

### 17.4. Stale and Outdated Outputs

Rule outputs stop refreshing if evaluations fail, source metrics disappear, or expressions return empty vectors. The parent can keep scraping `/federate` cleanly while getting no fresh output. Alert on **rule errors/missed evaluations and output freshness**, not only federation scrape `up`.

## 18. Estimating Series/Sample Reduction on the Parent

Suppose:

```text
10 leaf Prometheus Servers
Each leaf holds 100,000 raw time series
Each leaf produces 1,000 selected output time series
Parent scrapes every 60s
```

If the parent pulls **all raw series**:

```text
Potential series: 10 × 100,000 = 1,000,000
Assumed samples/s ≈ 1,000,000 / 60 ≈ 16,667/s
```

If the parent pulls only **rule outputs**:

```text
Potential series: 10 × 1,000 = 10,000
Assumed samples/s ≈ 10,000 / 60 ≈ 167/s
Ideal reduction: ~100× at the parent.
```

**Assumptions:** one current sample per series per `/federate`, all scrapes succeed, no labelset collisions across leaves, and output cardinality matches estimates. Comparison uses the same 60s cadence; do not promise an exact “100× RAM or network byte drop.”

### 18.1. Daily Sample Volume Under These Assumptions

```text
Hypothetical raw:    1,000,000 series × (86,400 / 60) = 1.44 billion samples/day.
Rule outputs:           10,000 series × (86,400 / 60) = 14.4 million samples/day.
```

Reducing sample counts **does not guarantee proportional drops in bytes or CPU**, because labels, histogram types, network serialization, TSDB indexes, and rule evaluation overheads vary. Leaves still scrape, store, and evaluate raw data plus extra rule outputs.

### 18.2. Parent Metrics to Compare Before and After

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
process_resident_memory_bytes
```

Per federation scrape target:

```promql
scrape_samples_scraped{job="federate-service-slo"}
```

```promql
scrape_samples_post_metric_relabeling{job="federate-service-slo"}
```

```promql
scrape_duration_seconds{job="federate-service-slo"}
```

**Distinguish metric types:** `scrape_samples_scraped` is a per-scrape Gauge—do not apply `rate`. `prometheus_tsdb_head_samples_appended_total` is a Counter—apply `rate` for samples/s. `prometheus_tsdb_head_series` is a Head Gauge; process RSS includes more than federation alone.

### 18.3. Also Measure on the Leaf

Monitor CPU, rule evaluation durations, missed iterations, TSDB Head series, and `/federate` response sizes. While the parent gets lighter, leaves spend extra CPU evaluating rules and serving parent requests. Multiple parents scraping `/federate` concurrently with broad selectors can turn a leaf into a bottleneck.

## 19. Verifying Semantics Before Publishing an Output Rule

Cutting series count while breaking SLO accuracy is a failed optimization. For every recording rule federated upward, verify:

| Scenario | Common mistake | Proof / fix |
|---|---|---|
| Counter reset on Pod restart | `rate(sum(counter)[window])` | `sum(rate(counter[window]))`; test with resets |
| Multiple services with uneven traffic | `avg(error_ratio)` | Sum numerator and denominator, then divide |
| Mean latency | `avg(per_pod_mean)` | Sum `sum` and `count` rates, then divide |
| p95 latency | `avg(per_pod_p95)` | Sum histogram buckets by `le`, then `histogram_quantile` |
| No 5xx errors occurring | Empty numerator treated as pipeline bug | Zero-fill based on total if appropriate; never zero-fill all absence |
| Total rate equals 0 | `0/0` treated as 0% error | Define explicit no-traffic state and SLO policy |
| Target vanishes from discovery | `sum(up)` stays high | Separate expected inventory / absence alert |
| Two HA replicas scraping | `sum` double-counts | Single-source selection or policy-backed dedup |
| Source lacks `service` label | `sum by(service)` lumps everything into empty group | Inspect post-relabel labels; never assume |
| Native histogram | Using classic `_bucket{le}` selector mistakenly | Verify sample type, Protobuf, and `scrape_native_histograms` |

### 19.1. Output Contract for a Rule

Document a clear contract for every metric sent to the parent:

```text
name: service:http_requests:rate5m
owner: platform-observability
source: rate(http_requests_total[5m]) aggregated
value_unit: requests/second
value_type: float sample, gauge-like (NOT counter)
labels: namespace, service + external labels cluster/region/replica
must_not_include: pod, instance, route, request_id, user_id
evaluation_interval: 30s
federation_scrape_interval: 1m
consumers: global traffic dashboard, 5xx ratio alert
cardinality_budget: approved per cluster
```

Whenever proposing to drop a label, list **which queries become impossible on the parent** and which leaf drill-down path replaces them.

## 20. Key Limitation: The Parent Cannot Recover Lost Resolution

If a leaf records only `service:http_requests:rate5m`:

```text
Lower tier (raw): Counter per Pod, route, method, code every 15s.
Leaf output:      summed service request rate every 30s.
Parent:           scrapes once per minute.
```

The parent **cannot**:

- Compute request rate over a **30-second window** from discarded raw Counters.
- Identify **which Pod or route** caused errors from a service-level sum.
- Reconstruct classic histogram buckets if only p95 or mean was exported.
- Prove a service is healthy if expected targets are unmanaged at the source.
- Recover rule evaluations missed between two scrapes.

A balanced architecture keeps **at least two data tiers**:

- Parent keeps service/cluster SLOs for high-level visibility.
- Leaf retains raw metrics long enough for incident drill-down.

If global detailed queries over long periods are mandatory, evaluate remote-write/long-term storage architectures rather than pulling all raw series via hierarchical federation.

## 21. Rule Performance and Output Series Limits

Recording rules run periodically; if a rule group runs slowly or queries too heavily, outputs lag or drop. Monitor these metrics (names/labels vary by version):

```promql
rate(prometheus_rule_evaluation_failures_total[5m])
```

```promql
rate(prometheus_rule_group_iterations_missed_total[5m])
```

```promql
prometheus_rule_group_last_duration_seconds
```

Check `HELP`/`TYPE` in live `/metrics` if names differ. When outputs risk exploding, a rule group can set **`limit`** (version-dependent):

```yaml
groups:
  - name: federation-service-http
    interval: 30s
    limit: 2000
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (namespace, service, code) (
            rate(http_requests_total[5m])
          )
```

**This is a guardrail, not “keep the top 2,000 series.”** Per recording rule docs, exceeding `limit` **discards all output series for that evaluation** and fails the evaluation. Setting it too low can **wipe out an entire critical metric** on the parent. Alert on rule errors and enforce cardinality policies rather than using `limit` to silently truncate data.

### 21.1. Prevent Rule Failures from Looking Like “Zero Traffic”

Failed rule evaluations prevent outputs from refreshing. The parent should separate:

- **Business metric values:** request rate, 5xx, latency.
- **Source health:** federation target `up`, rule-group errors, output freshness, expected cluster inventory.

**Never wrap every SLO metric rule in `or vector(0)` just to hide “No data” on dashboards.** Doing so turns an unreachable cluster into fake zero errors and artificially inflates SLOs.

## 22. Unit Testing Recording Rules with `promtool test rules`

You can test **aggregation dimensions, rates, and expected outputs** offline without touching production. Example input with two Pods in the same service incrementing Counters steadily:

```yaml
# /lab/federation-rule.test.yml — illustrative file, run in a lab.
rule_files:
  - /lab/federation-leaf.rules.yml

evaluation_interval: 30s

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{namespace="checkout",service="payments",pod="a",code="200"}'
        values: '0 60 120 180 240 300'
      - series: 'http_requests_total{namespace="checkout",service="payments",pod="b",code="200"}'
        values: '0 30 60 90 120 150'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{namespace="checkout",service="payments"}'
        eval_time: 5m
        exp_samples:
          - labels: 'service:http_requests:rate5m{namespace="checkout",service="payments"}'
            value: 1.5

      - expr: 'service:http_requests_5xx:rate5m{namespace="checkout",service="payments"}'
        eval_time: 5m
        exp_samples:
          - labels: 'service:http_requests_5xx:rate5m{namespace="checkout",service="payments"}'
            value: 0
```

**Condition:** `/lab/federation-leaf.rules.yml` must use the **minimal profile from section 14** (aggregating total by `namespace`/`service` without keeping `code` on the same metric name). Pod A rises 60/min = 1 req/s; Pod B rises 30/min = 0.5 req/s; total = **1.5 req/s**. Because there is no `5xx` series yet total rate exists, the error rule's `or (0 * total)` emits **0 error req/s**.

```bash
promtool check rules /lab/federation-leaf.rules.yml
promtool test rules /lab/federation-rule.test.yml
```

**Do not run mutating commands against production; this is a lab test example.** Adjust paths if your files live elsewhere. Never claim tests passed unless you actually executed them.

### 22.1. Additional Test Cases to Include

1. One Pod resets its Counter: total request rate does not go negative or dip improperly.
2. `code="500"` appears mid-window: error numerator updates accurately.
3. A service has total rate 0: ratio query handles no-traffic per policy.
4. A Pod disappears: recorded aggregate must not imply “all Pods are up.”
5. Two regions carry unequal traffic: global ratio = summed numerator / summed denominator.
6. 3–4 `le` buckets: p95 computed from aggregated buckets, never averaged p95s.
7. Output labels contain only `namespace`/`service`, never leaking `pod`/`route`/`instance`.
8. Rule expression returns empty or evaluation fails: source monitoring detects absence.

## 23. Practice A — Choosing Output Series for SLO Requirements

**Context:** Service `payments` has 30 Pods, 20 route templates, 4 methods, and 6 status codes. The upper tier needs total traffic, 5xx ratio, and service p95. Identifying which route errored stays on the leaf.

**Task:** pick the minimal output set from below:

| Option | Published data | Sufficient for service-wide 5xx and p95? |
|---|---|---|
| A | Only per-Pod computed `p95` | No; lacks histogram distribution |
| B | `total rate` and `5xx rate` per service | Sufficient for error SLO; lacks p95 |
| C | `total rate`, `5xx rate`, and histogram bucket rates by `le` | Sufficient for error SLO and p95 |
| D | All raw `http_requests_total` and all raw hist buckets | Works, but fails upper-tier reduction goal |
| E | Single `error_ratio`/service and `avg(p95_pod)` | Cannot aggregate across clusters/regions accurately |

**Answer:** C satisfies the requirements. If **mean latency** is also needed, add histogram `_sum` and `_count` rates (or equivalent components for supported sample types). If per-code breakdown is required, replace profile B with budgeted per-`code` output rates.

### 23.1. Keeping Only Truly Necessary Labels

```text
Raw labels:
cluster, namespace, service, pod, instance, route, method, code, le

Desired service SLO output:
namespace, service;
plus le for bucket rates;
plus external cluster/region identity at federation.
```

**Do not attach `le` to total request rates** lacking a bucket dimension; drop `pod` if the parent has no Pod-level SLOs.

## 24. Practice B — Calculating Cardinality and Sample Reduction

**Given:**

```text
8 leaves.
Each leaf has 40 services.
Each service raw HTTP Counter has 60 Pods × 5 routes × 4 methods × 6 codes
Parent needs only 2 output rates/service.
Parent scrapes federation every 1 minute.
```

**Q1 — theoretical maximum raw series:**

```text
60 × 5 × 4 × 6 = 7,200 raw series/service.
40 services × 7,200 = 288,000 raw series/leaf.
8 leaves × 288,000 = 2,304,000 raw series across all leaves.
```

**Q2 — minimal output series:**

```text
2 metrics/service × 40 services × 8 leaves = 640 series.
```

**Q3 — parent samples/s when federating every 60 seconds:**

```text
Hypothetical raw: 2,304,000 / 60 = 38,400 samples/s.
Output:                 640 / 60 ≈ 10.67 samples/s.
Ideal count ratio: 2,304,000 / 640 = 3,600×.
```

**Do not interpret** 3,600× as an exact 3,600× cut in RSS, bytes, or network traffic. This is a **hypothetical upper-bound product**; benchmark real scrape payloads and series.

**Q4 — what if the upper tier keeps 6 codes instead of 2 rates?**

```text
6 codes/service × 40 services × 8 leaves = 1,920 series.
1,920 / 60 = 32 samples/s.
```

Higher than the 2-rate profile, yet still tiny compared to raw; decide based on real analytical needs.

## 25. Practice C — Catching the `avg(error_ratio)` Bug

Two clusters:

```text
Cluster A: total=5,000 req/s, errors=50 req/s → 1%.
Cluster B: total=100 req/s, errors=10 req/s → 10%.
```

**Wrong:** unweighted average `(1% + 10%)/2 = 5.5%`.

**Right:**

```text
Total errors = 50 + 10 = 60 req/s.
Total traffic = 5,000 + 100 = 5,100 req/s.
Overall ratio = 60 / 5,100 ≈ 1.1765%.
```

PromQL:

```promql
sum(service:http_requests_5xx:rate5m{service="payments"})
/
sum(service:http_requests:rate5m{service="payments"})
```

**Condition:** the two clusters represent **disjoint traffic populations**, not two HA replicas scraping the same workload. Deduplicate overlapping sources before summing.

## 26. Practice D — Merging Histograms Instead of Averaging p95s

Suppose a leaf has **two Pods** for a service with classic histogram buckets converted to request rates (observations/s):

| Bucket upper bound `le` | Pod A (cumulative/s) | Pod B (cumulative/s) | Service total (cumulative/s) |
|---|---:|---:|---:|
| `0.1` s | 80 | 20 | 100 |
| `0.5` s | 95 | 60 | 155 |
| `1.0` s | 100 | 95 | 195 |
| `+Inf` | 100 | 100 | 200 |

**Q1:** What should the lower tier export? **The sum per `le`: 100, 155, 195, 200** with `namespace/service` labels and no `pod`.

**Q2:** Out of 200 observations/s total, the 95th percentile falls at cumulative **190 observations/s**, between `le=0.5` (155) and `le=1.0` (195). Classic `histogram_quantile` interpolates within that bucket:

```text
0.5 + (190 - 155)/(195 - 155) × (1.0 - 0.5)
= 0.5 + (35/40) × 0.5
= 0.9375 seconds (estimate).
```

**This is a bucket-layout estimate**, not a claim that the true sample p95 was exactly 0.9375s. Computing per-Pod p95s and averaging them will not match the merged distribution's p95.

**Q3:** If the leaf drops `le`, can the parent compute quantiles? **No**; bucket boundaries are lost. `le` must remain a dimension of histogram outputs.

### 26.1. Evaluating with PromQL on the Parent

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

To compute p95 by `cluster,service`, add `cluster` inside `by(...)`. Never retain `pod` when only service p95 is required.

## 27. Practice E — Spotting a Label Bloating Output Cardinality

A leaf monitors **20 services**. Each service has **100 route templates**, yet the global dashboard only asks for total requests/s by service:

**Rule A:**

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

**Rule B:**

```promql
sum by (service, route) (
  rate(http_requests_total[5m])
)
```

**Question:** Rule A emits at most **20 output series** if all services are active; Rule B emits up to **2,000 output series** if every route/service is active. Across 10 leaves, that is 200 vs. 20,000 series at the parent (for this single metric family).

**Answer:** Rule A fits if only service traffic is needed. If the global team truly needs route-level breakdowns for a few critical services, write a **separate scoped rule** with a route allowlist and budget instead of changing the entire service-level contract to Rule B.

### 27.1. What If Raw `user_id` or `request_id` Slip In?

If outputs retain an unbounded label, cardinality scales with traffic regardless of replica count. **Never put user IDs, emails, or session tokens in metric labels**—they waste resources and risk leaking private data over federation.

## 28. Practice F — Missing-Data Drill on One Leaf

**Context:** Two leaves `prod-eu-1` and `prod-us-1` exist. After a config change, parent shows `up{job="federate-service-slo",instance="leaf-eu-1:9090"}=1`, yet `service:http_requests:rate5m{cluster="prod-eu-1"}` is empty.

**Sequential investigation questions:**

1. Does raw `http_requests_total` still exist on the EU leaf?
2. Does EU leaf `/api/v1/rules` show rule group `federation-service-slo` loaded?
3. Are rules failing evaluation, does `rate[5m]` lack enough samples, and do `namespace`/`service` exist?
4. Does calling EU leaf `/federate` directly with exact `match[]` return output?
5. Does parent `status/config` show the exact output name in `match[]` and right `metrics_path`?
6. Is `external_labels.cluster` on the leaf actually `prod-eu-1`?
7. Did `honor_labels` preserve source labels, or did parent `metric_relabel_configs` drop the output?
8. Could timestamps, staleness, or `sample_limit` leave `up=1` earlier while current output is empty?
9. When one region's output drops out, does the **global error ratio** still cover both regions?

**Core takeaway:** `up=1` is never enough to prove rule outputs exist with proper labels. Trace **leaf expression → leaf `/federate` → parent sample → downstream query**. If EU metrics vanish, a global ratio computed solely over US looks **artificially clean**; mark dashboards/reports as **partial data** rather than declaring regional SLO health.

## 29. Runbook for Poor Federation Performance or Wrong Data

### Scenario A — Parent Head Series Spike After Rule Changes

1. Compare `count by(__name__)` of rule outputs before and after.
2. Check whether `match[]` selectors added broad regexes.
3. Inspect output labels for newly introduced `route`, `pod`, `instance`, or dynamic IDs.
4. Verify two HA replicas are not both being scraped instead of one.
5. Check source cardinality and output rule counts per leaf.
6. Explicitly remove excess dimensions in expressions rather than merely raising `scrape_interval`.
7. Re-evaluate business drill-down needs and budgets before continuing rollout.

### Scenario B — `/federate` Timeouts or Rising Scrape Duration

1. Gather target status, `scrape_duration_seconds`, and response size.
2. Check leaf rule-evaluation CPU, TSDB query pressure, and match counts.
3. Narrow `match[]`, eliminate raw broad selectors, and split scrape jobs if needed.
4. Check network, TLS, ingress proxies, and `scrape_timeout`.
5. If one leaf serves multiple parents, check concurrent federation scrape load.
6. Never raise timeouts before measuring payload cardinality.

### Scenario C — Wrong Output Rate After a Pod Restart

1. Inspect the raw Counter for that Pod on the leaf before and after restart.
2. Verify the rule did not accidentally compute `rate(sum(counter)[5m:])`.
3. Fix to `sum(rate(counter[5m]))` preserving proper scope labels.
4. Test reset handling with `promtool test rules`.
5. Compare leaf output rate with parent sample at matching timestamps.

### Scenario D — Global 5xx Ratio Drops Abruptly

1. Check if any leaf went down or disappeared from discovery.
2. Confirm both numerator and denominator cover all expected clusters.
3. Check whether zero-filling is hiding missing data.
4. Check for HA replica double counting or broken deduplication rules.
5. Inspect sampling/scrape intervals, staleness, and new rule errors.
6. Never announce “SLO improved” while data coverage dropped.

### Scenario E — Cross-Region p95 Differs from Individual Leaf p95s

Divergence **can be completely valid** because the p95 of a merged distribution does not equal the average of individual leaf p95s. Still, verify:

- Bucket boundaries/`le` are consistent across leaves.
- Counter `rate` ran before summing bucket rates.
- Leaf outputs keep `le` and valid `cluster`/`service` labels.
- No duplicate HA replicas and no missing leaves.
- For native histograms, check `scrape_native_histograms`, Protobuf, and sample types.

## 30. Two-Phase Rollout with Clear Rollback

**Phase 1 — Publish leaf outputs in parallel** (without touching the parent):

1. Review business/SLO queries and the output contract.
2. Author recording rules and unit tests; run `promtool check rules`.
3. Load onto one canary leaf; compare rule outputs against raw query totals right on the leaf.
4. Monitor rule duration, failures, series count, memory, and labelsets.
5. Test `/federate` with exact selectors to verify outputs and external labels.

**Phase 2 — Switch parent to rule-only federation:**

1. Add the new scrape job or swap `match[]` during a change window with a rollback plan.
2. Use a canary parent/datasource if needed to compare traffic, error ratio, and p95 against baseline.
3. Verify reduced output counts and sample rates alongside full cluster/leaf coverage.
4. Expand rollout while retaining local leaf raw data to investigate discrepancies.
5. After verification, remove unnecessary raw scrapes from the parent.

**Rollback:** restore previous selectors/configs or route data sources back before untrusted metrics mislead users. Note that rolling back to raw metrics can overload the parent; prepare **capacity budgets and scope limits** instead of suddenly federating everything raw.

### 30.1. Do Not Expect Historical Data to Rewrite Schemas

When the parent switches from raw metric names to recording rule output names, older data **remains in TSDB under the old names until retention expires** while new data uses the new names/labels. Update Grafana panels and alerting rules, handle transition gaps explicitly, and avoid mixing the two definitions.

### 30.2. Reloading Config Does Not Prove All Rules Are Healthy

Prometheus can reload rule files and configs at runtime, yet you must check logs, config status, and actual rule evaluation. Passing syntax checks does not guarantee non-empty outputs; a successful federation scrape does not guarantee complete SLO coverage.

## 31. Common Errors and Remediation Table

| Symptom | Possible cause | First remediation step |
|---|---|---|
| Parent pulls millions of series | Broad `match[]` or outputs retain Pod/route | Narrow to exact rule names; review output labels |
| `/federate` returns 400 | Missing or invalid `match[]` instant selector | Check URL-encoded selectors; no aggregation expressions |
| `/federate` HTTP 200 yet empty body | Rule output absent, stale, or selector mismatch | Query rule on leaf; check `/api/v1/rules` |
| Parent `up=1` yet no SLO data | HTTP federation scrape succeeded, rule empty | Verify exact output names and rule execution |
| Parent `up=0` | Timeout, auth, network, or scrape limits | Check target error, TLS, payload/cardinality |
| `job` label overwritten | `honor_labels` left at default false | Set `honor_labels: true` and inspect collisions |
| `cluster` missing in leaf local queries | Configured only as an external label | Do not group locally by non-existent labels; check federation output |
| Parent shows doubled traffic per cluster | Scraping two HA replicas from one source | Redesign source selection/dedup; never blindly `sum` |
| Wrong regional ratio | Averaging error ratios | Sum numerator and denominator, then divide |
| Wrong regional p95 | Averaging Pod/service p95s | Export/sum histogram buckets keeping `le` |
| Output explodes after exporter deploy | Dynamic label leaked via `without` | Audit `by`/`without` and output metadata |
| Rule timeouts or misses | Expensive rules or query overload | Cut source cardinality; check duration/concurrency |
| Rule group `limit` exceeded | Too many output series vs. budget | Fix rules/labels; never treat `limit` as `topk` |
| Error numerator empty with zero 5xx | No 5xx series exist | Zero-fill against total if policy requires |
| Error ratio shows 0 when leaf disconnects | Query coerced missing to 0 | Separate absence/coverage from zero errors |
| Histogram query returns empty | Missing `le` or mismatched sample types | Inspect classic/native types and rule labelsets |
| Native histograms fail to scrape to parent | Missing `scrape_native_histograms`/Protobuf | Check versions, protocols, and config |
| Parent rate extremely sparse | Federation interval too long | Evaluate freshness trade-offs; keep raw windows sane |
| Parent sees stale timestamps | Leaf rule stalled or timestamp misread | Check evaluation, `honor_timestamps`, staleness |
| Parent `head_series` dropped yet traffic alerts fail | Dropped needed dimensions/numerator/denominator | Roll back selectors; restore sufficient aggregates |
| Same metric name has conflicting contracts | Colliding `record` names from two profiles | Separate names or drop duplicate rule; test output schema |

## 32. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| “Federation evaluates `sum(rate(...))` when placed in `match[]`.” | `match[]` is an instant-vector selector; create a recording rule first |
| “Putting rules on the parent cuts raw data ingested by the parent.” | Only **leaf** rules generating outputs that the parent selects reduce parent ingestion |
| “The upper tier needs every Pod/route series to compute SLOs.” | It needs only sufficient statistics, not every raw dimension |
| “Sending per-Pod p95 up and taking `avg` yields service p95.” | Wrong; histogram buckets/distributions are required |
| “Error ratio is an additive metric.” | Wrong; retain numerator and denominator rates |
| “Summing Counters before `rate` makes no difference.” | Wrong when individual Counters reset independently |
| “Prefixing a name with `service:` drops `instance` automatically.” | No; the aggregation expression controls output labels |
| “Any metric carrying `service` is safe to federate.” | No; broad selectors can still pull raw high-cardinality metrics |
| “`honor_labels` creates `cluster` identity automatically.” | No; explicit external or source labels are needed |
| “External labels always appear in local rule evaluation.” | No, unless injected into local samples directly |
| “Two HA replicas can be summed like two clusters.” | No; that double-counts identical workloads |
| “`up=1` proves every recording rule exists.” | No; it only proves the scrape endpoint returned HTTP 200 |
| “Rule group `limit` keeps the top-N outputs.” | No; exceeding `limit` fails evaluation and drops all outputs |
| “Scraping the parent faster increases rule output resolution.” | Not beyond source cadence/semantics; it only repeats timestamps |
| “Cutting series 100× cuts RAM exactly 100×.” | No; overheads, CPU, types, GC, and caches differ |
| “Federation syncs full history across blocks.” | No; it takes scheduled instant-series snapshots |
| “Agent-mode leaves run local recording rules like Server mode.” | No; use Server mode or another rule engine |
| “Losing one cluster pushes error ratio to 100%.” | No; it drops both numerator and denominator, often making remaining ratios look fine |

## 33. Self-Check Questions

1. **What is hierarchical federation?** Upper tier scraping **selected time series** from lower tiers.
2. **Which endpoint serves federation?** `/federate` on lower-tier Prometheus Servers.
3. **Can `match[]` accept `sum(rate(...))`?** No; instant-vector selectors only.
4. **Do multiple `match[]` parameters mean OR or AND?** Union/OR of series sets.
5. **Where should recording rules sit to reduce parent data most effectively?** On the leaf before parent scraping.
6. **If rules run only on the parent while the parent still ingests raw series, does parent cardinality drop?** No.
7. **Does naming a rule `service:http_requests:rate5m` drop Pod labels automatically?** No; only the aggregation expression does.
8. **Is the output of `rate(counter)` still a Counter?** No; it is a Gauge-like rate value.
9. **Why apply `rate` before `sum`?** To handle Counter resets per raw series accurately.
10. **Why export numerator and denominator?** To compute traffic-weighted ratios accurately.
11. **Can regional p95 be computed by averaging Pod p95s?** No.
12. **Which label must classic histogram outputs keep?** `le`, alongside analytical dimensions like service/cluster.
13. **What should be exported for mean latency?** `_sum` rate and `_count` rate, or equivalent data.
14. **What does native histogram federation require?** `scrape_native_histograms: true` on parent and compatible protocol.
15. **Does `global.external_labels.cluster` appear automatically in local `sum by(cluster)`?** No.
16. **What does `honor_labels: true` do?** Keeps leaf sample labels when colliding with parent target labels.
17. **Should traffic from two HA replicas be summed?** No, if data is duplicated; use single-source selection or dedup.
18. **Does parent `up=1` guarantee rule outputs are fresh?** No.
19. **How does a 5m rate window differ from parent scrape interval?** 5m is the rule's PromQL lookback window; scrape interval sets how often the parent fetches outputs.
20. **Does a parent scraping every minute capture every 30s rule evaluation?** No.
21. **Why avoid calling `rate` again on `...:rate5m`?** It is already a rate, no longer a raw Counter.
22. **When a service has no 5xx series, is the numerator automatically zero?** No; usually absent, requiring total-based zero-fill if needed.
23. **What risk does zero-filling all no-data carry?** Hides dead clusters/targets and makes SLOs look artificially clean.
24. **Does exceeding a recording rule `limit` keep partial outputs?** No per docs: evaluation fails and outputs are discarded.
25. **Which metrics verify a lighter parent?** `head_series`, sample append rate, RSS, and scraped samples/duration.
26. **With 10 leaves × 1,000 outputs and 60s parent scrapes, what is the ideal sample rate?** Around 167 samples/s.
27. **Can saving parent cardinality raise leaf CPU?** Yes, because leaves evaluate the rules.
28. **What if one Pod is failing while service-wide error ratio looks fine?** Keep Pod-level alerts on the leaf or export a dedicated health signal.
29. **Can losing one leaf make the global ratio look better?** Yes, by dropping both numerator and denominator for that region.
30. **What is the final acceptance check?** Verify SLO accuracy, label coverage, freshness, series/sample reduction, alerts, and rollback.

## 34. Pre-Production Checklist for Rule-Only Federation

| Item | Acceptance criterion |
|---|---|
| Upper-tier queries | Listed SLOs, dashboards, alerts, and owners |
| Output contract | Documented names, units, value types, labels, windows, cadences |
| Label scope | Retains only needed `namespace`/`service`/`code`/`le` |
| Sensitive labels | No `request_id`, `user_id`, or raw URLs exposed via federation |
| Counters | `rate` before `sum`, reset-tested |
| Ratios | Numerator/denominator stored; ratios never averaged |
| Means | Sum/count stored; means never averaged |
| Histograms | Buckets/`le` preserved; sample types verified |
| Target health | Expected inventory tracked, not `sum(up)` alone |
| Rule engine | Leaves run Prometheus Server or compatible rule engine |
| Rule files | `promtool check rules` passes in authorized environment |
| Unit tests | `promtool test rules` covers outputs, labels, zeros, and no-data |
| Rule performance | Evaluation duration, failures, and missed iterations monitored |
| Rule limits | Budgeted without using `limit` to truncate partial results |
| Federation selectors | `match[]` selects approved rule names only |
| `honor_labels` | Enabled and verified against `job`/`instance` collisions |
| External labels | `cluster`/`region` accurate without unintended overlaps |
| HA/dedup | Replicas never summed as distinct workloads |
| Sampling | Leaf evaluation, rate window, and parent scrape aligned with SLOs |
| Freshness | Rule output timestamps and missing data monitored |
| Scrape health | `up`, scraped samples/duration, and full inventory verified |
| Parent resources | Head series, samples appended/s, RSS, and CPU measured before/after |
| Leaf resources | Rule evaluation CPU/latency and local TSDB within budget |
| Downgrade/rollback | Old selectors/configs and safe capacity caps ready |
| Drill-down | Leaves retain raw metrics long enough for incident debugging |
| Security | Federation endpoints restricted to authorized parents |
| Runbooks | Documented response for stale outputs, missing leaves, or wrong p95/ratios |
| Change records | Recorded versions, rule groups, label contracts, and baselines |

## 35. Quick Decision Matrix: What to Export, Which Labels to Keep, What to Pull

| Parent question | Leaf recording output | Remaining labels | Pull raw metrics? |
|---|---|---|---|
| How many req/s does service handle? | `service:http_requests:rate5m` | `namespace,service` | No |
| How many 5xx/s per service? | `service:http_requests_5xx:rate5m` | `namespace,service` | No |
| Regional 5xx ratio? | Both outputs above; parent sums numerator/denominator | `region,cluster,service` from external/source | No |
| Service p95 latency? | `service:http_request_duration_seconds_bucket:rate5m` | `namespace,service,le` | No, if buckets suffice |
| Service mean latency? | `..._sum:rate5m` and `..._count:rate5m` | `namespace,service` | No |
| How many targets are up? | `job:targets_up:sum` and `job:targets_seen:count` | `job` + cluster | No, though inventory needed |
| Which Pod returned 500s? | Keep raw Counter on leaf or export scoped signal | `pod/instance` at leaf | Usually not on parent |
| Which route is slowest? | Dedicated rule with route allowlist if needed | `service,route` with budget | Only with clear use case |

**Decision workflow:** start from the **actual questions the upper tier must answer**, identify mergeable statistics, pick the lowest meaningful dimensions, compute rules on leaves, and write precise `match[]` filters. If an SLO cannot be derived from the output contract, **do not drop that raw dimension until an alternative exists**.

## 36. Official References

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical/cross-service federation, `/federate`, `match[]` union, `honor_labels`, native histogram notes.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): syntax, rule group intervals, output series, evaluation order, `limit`, and evaluation errors.
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/): `level:metric:operations` naming, numerator/denominator rules, and ratio aggregation.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, input series, PromQL expression tests.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `check config`, and validation tools.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `honor_labels`, `honor_timestamps`, `external_labels`, `params`, relabeling.
- [Prometheus — PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant selectors, lookback, offset, sample types/staleness.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `timestamp`, `absent`.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `without`, vector matching, `or`, and aggregation semantics.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): merging buckets, quantiles, and means from sum/count.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): sample types and how native histogram federation works.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): designing labels/cardinality and avoiding sensitive data.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB/Head/blocks and ingestion/retention impact.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): comparing remote write architecture with federation pull.

**Remember:** Upper-tier federation should **pull only series already properly aggregated by lower-tier recording rules**, rather than pulling all raw metrics and computing `sum`/`rate` afterward. Output design must preserve **ratio numerators and denominators**, **mean sum and count**, **classic histogram buckets + `le`**, and **source identity/coverage** to keep SLO math sound. Parent configs use **`metrics_path: /federate`, `honor_labels: true`, and `match[]` targeting rule names**; validate end-to-end from raw metrics → leaf rules → `/federate` → parent queries. Success requires **both**: lower cardinality, sample volume, and cost at the parent **while preserving the accuracy, freshness, and completeness of critical metrics**.
