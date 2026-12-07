# Hierarchical Federation for Cross-Region Aggregated Metrics

## 1. The Problem: Dozens of Regions, One Global Operational View

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus is operated from scraping, service discovery/relabeling, label design, and PromQL through recording/alerting rules, TSDB, Grafana, and performance/cardinality tuning. In a single cluster, Prometheus can directly scrape applications and evaluate dashboards/rules over detailed data. When scaling to **multiple geographic regions or data centers**, having “one central Prometheus scrape every Pod/host” runs into limits:

- Central lacks direct network reachability to internal exporters in every region.
- Cross-region network traffic scales with **series count × scrape frequency**, rather than the number of KPIs actually needed.
- Central must retain granular labels like `instance`, `pod`, `container`, `route`, or `node`, straining TSDB and PromQL.
- When a cross-region link fails, detailed scrapes lose data and reliability even while regional Prometheus servers continue running.
- Global NOC/SRE teams usually need **throughput, error ratio, latency distribution, and health per region**, while instance-level debugging happens on the source region's Prometheus.

**Hierarchical federation** solves this by having lower-tier Prometheus servers **collect detailed data and build aggregated recording rules**, while upper-tier Prometheus servers **selectively scrape** those aggregated time series via `/federate`. Data still follows Prometheus's pull model, arranged in a multi-tier observation tree.

For example, region **north** has 300 Pods and region **south** has 450 Pods, each emitting thousands of metrics. The global operations dashboard needs only:

| Analysis dimension | On regional Prometheus | On global Prometheus |
| --- | --- | --- |
| Pod/container/instance | Retained for debugging | **Not pulled wholesale** |
| Requests by service/status | Raw data + rates/aggregates | Only aggregated rates by region/service/status |
| Latency histogram buckets | Raw per-instance buckets | Only bucket rates summed by region/service/`le` |
| Queue depth | Raw per-instance gauges | Sum or max by region/service |
| Target failures | Per-target detail | Federation target signal and aggregated health metrics |
| Retention and diagnostic logs | Per local policy | Per global aggregation needs |

### Lesson Objectives

After studying this lesson, you will be able to:

1. Distinguish **hierarchical federation** from cross-service federation, remote write, remote read, and Thanos/Mimir-style global querying.
2. Explain `/federate`, the `match[]` parameter, `honor_labels: true`, and how source and destination handle series identity.
3. Design **local → regional → global** or **regional → global** topologies so upper tiers receive **aggregated series** rather than blindly copying all raw metrics.
4. Write semantically sound recording rules: **`rate` each Counter before `sum`**, retain required dimensions, and **never average percentiles**.
5. Aggregate multi-region **request rates, error ratios, histogram buckets/p95, and Gauges** without double-counting or losing weights.
6. Understand how evaluation/scrape intervals, staleness, timestamps, region outages, and partial global data affect dashboards, SLOs, and alerts.
7. Build a lab with **two regional Prometheus servers + one global Prometheus + two exporters**, verified with `promtool`, `/federate`, and the PromQL Query API.
8. Follow a runbook checking `region`/`cluster` labels, duplicate series, high cardinality, query cost, and endpoint security.

## 2. What Is Federation? Not All Data Belongs in One Place

**Prometheus federation** lets one Prometheus **scrape existing series** from another Prometheus. Every Prometheus server exposes the endpoint:

```text
GET /federate?match[]=<instant-vector-selector>
```

The upper-tier Prometheus acts as a **scraper**: it calls the lower-tier server's `/federate` on a schedule, parses returned metrics, and writes them into the **upper tier's own TSDB**.

Data path:

```text
exporter -> regional Prometheus local TSDB
                     |
                     | regional recording rules
                     v
              aggregated time series
                     |
        global Prometheus GET /federate
                     |
                     v
               global TSDB -> Grafana / global rules
```

### Federation Receives **Series Values**, Not Arbitrary PromQL Queries

A URL like:

```text
/federate?match[]=region_service:requests:rate2m
```

serves to **select exported series**, not to ask “evaluate an arbitrary `sum(rate(...))` over historical data.” `match[]` is an **instant vector selector**—such as a metric name, `up`, or `{__name__=~"region_service:.*"}`—not a place to write `sum(rate(metric[5m]))`.

To run complex aggregations, compute them upfront via **regional recording rules**, then federate the **recorded results**. That avoids shipping large numbers of raw Counter and histogram series over cross-region links.

### Federation **Does Not Backfill History**

`/federate` emits **current values of selected series** on each scrape. Enabling global federation today does not pull months of historical data stored regionally. If global goes down for one hour, federation does not replay that hour of missing samples simply because sources have longer retention. Historical migration/backfill or an appropriate remote-storage/query architecture must be designed separately.

## 3. Two-Tier and Three-Tier Models

### Two-Tier: Regional → Global

```mermaid
flowchart TB
  E1["North region exporters"] --> RN["Prometheus North\nscrape + rules + local TSDB"]
  E2["South region exporters"] --> RS["Prometheus South\nscrape + rules + local TSDB"]
  RN -->|"/federate: selected aggregates"| G["Prometheus Global\naggregated TSDB + PromQL"]
  RS -->|"/federate: selected aggregates"| G
  G --> D["Global Grafana / Alerting"]
  RN --> DN["North Grafana / runbooks"]
  RS --> DS["South Grafana / runbooks"]
```

This fits well when the number of regions is moderate and the global Prometheus can connect directly to each region's `/federate` endpoint.

### Three-Tier: Site → Region → Global

```mermaid
flowchart TB
  A1["Site A1 detailed metrics"] --> RA["Region A federation + rollups"]
  A2["Site A2 detailed metrics"] --> RA
  B1["Site B1 detailed metrics"] --> RB["Region B federation + rollups"]
  B2["Site B2 detailed metrics"] --> RB
  RA -->|"Only region-level KPI series"| G["Global aggregation layer"]
  RB -->|"Only region-level KPI series"| G
  G --> GO["Company-wide SLO / capacity dashboards"]
```

At every tier, ask: **does this aggregate stay meaningful if aggregated again?** For example, region-level **request rates** sum cleanly into a global request rate; region-level **p95 latencies** cannot simply be summed or averaged into a global p95. You must forward **bucket rates** or compatible distribution data to recompute quantiles at the higher tier.

### Separation of Responsibilities

| Tier | Data source | Outputs and consumers |
| --- | --- | --- |
| Site/cluster | Raw counters, gauges, histograms, target discovery | Instance-level troubleshooting and local alerts |
| Region | Local queries or site federation; regional recording rules | Service-level traffic, errors, bucket rates, resource totals |
| Global | Only aggregates approved for federation | Global SLOs, cross-region comparisons, rollout/incident overview |

**Adding tiers does not make the system scale infinitely.** Every tier has its own scraping, ingestion, TSDB cardinality, HA, retention, query/rule costs, and failure domains; a single global Prometheus still has scaling limits.

## 4. Two Federation Patterns and Why This Lesson Focuses on Hierarchy

Prometheus documentation highlights two primary patterns:

**Hierarchical federation:** many lower-tier Prometheus servers collect detailed data; the upper tier pulls only a **small set of aggregated series** for a regional or system-wide operational view.

**Cross-service federation:** service A's Prometheus needs additional data held by service B's Prometheus (e.g., combining service metrics with cluster resource usage). It federates the relevant series into one place for querying and alerting.

This lesson focuses deeply on **hierarchical federation for cross-region aggregated metrics**. Cross-service federation is referenced in architectural comparisons without shifting the lesson's goal toward copying arbitrary metrics between systems.

## 5. The `/federate` Endpoint Contract and `match[]`

On a **source Prometheus**, the endpoint:

```text
GET http://source:9090/federate
```

requires **at least one `match[]` parameter**. Each value is an **instant vector selector**.

Single specific metric example:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  'http://127.0.0.1:9091/federate'
```

Multiple selectors example:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  --data-urlencode 'match[]=region_service:duration_bucket:rate2m' \
  'http://127.0.0.1:9091/federate'
```

Metric-name regex selector example:

```bash
curl -fsSG \
  --data-urlencode 'match[]={__name__=~"region_service:.*"}' \
  'http://127.0.0.1:9091/federate'
```

### What Happens with Multiple `match[]` Parameters?

Matching series are **combined as a union**; a series matching multiple selectors does not require the endpoint to emit duplicate copies. In production, **specific selectors** prevent accidentally pulling raw metrics, inflating network/cardinality, or leaking sensitive metadata.

### Why Use `-G --data-urlencode`?

`curl -G` puts form parameters into the GET URL query string; `--data-urlencode` encodes braces, quotes, spaces, and characters like `&` or `+` inside selectors. Never concatenate raw `?match[]={__name__=~"..."}` strings hoping every shell and proxy preserves them verbatim.

### Not the `query_range` API

`/federate` differs from:

- `/api/v1/query` — executes a PromQL instant query and returns JSON.
- `/api/v1/query_range` — evaluates PromQL over `start/end/step` and returns JSON.
- `/api/v1/write` — binary remote-write receiver, not federation.
- `/api/v1/read` — remote-read protocol for raw samples/chunks, not federation.

A global scrape job needs **`metrics_path: /federate`**, not `/api/v1/query`.

## 6. Standard Global Federation Config and the Role of `honor_labels`

On the **destination** Prometheus, add a scrape job:

```yaml
scrape_configs:
  - job_name: federate-regions
    scrape_interval: 30s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'region_service:requests:rate2m'
        - 'region_service:duration_bucket:rate2m'
        - 'region_service:queue_depth:sum'
    static_configs:
      - targets:
          - 'prom-north:9090'
          - 'prom-south:9090'
```

Key points:

1. **`job_name`** names the scrape job on global for monitoring target health.
2. **`metrics_path: /federate`** points to the source's selected-series exposition endpoint.
3. **`honor_labels: true`** preserves label values supplied by the source on collision with target labels assigned by global (e.g., `job`/`instance`). This is recommended by Prometheus docs for federation.
4. **`params: 'match[]'`** contains at least one selector. Each entry generates one occurrence of the parameter.
5. **`static_configs.targets`** lists **regional Prometheus** addresses, not original exporter addresses.
6. **`scrape_interval: 30s`** sets the global snapshot cadence, not the underlying raw metric resolution in the regions.

### Why Does `honor_labels: false` Corrupt Context?

If the source emits:

```text
region_service:requests:rate2m{job="checkout",region="north"} 10
```

and global scrape job `federate-regions` attaches `job="federate-regions"`, then under `honor_labels: false` on collision, the source label can be renamed to `exported_job="checkout"` while server-side `job="federate-regions"` takes over. Dashboards and recording rules expecting `job="checkout"` stop matching. With `true`, source labels are preserved.

In this lab, recording rules intentionally drop `job`/`instance` via aggregation, yet we still set `honor_labels: true` to uphold the **federation contract** and stay safe if other metrics are added later.

### Federation Should Not Blindly Trust Arbitrary Sources

`honor_labels: true` means the destination trusts labels returned by the source; therefore **restrict sources and validate labels**, rather than federating untrusted endpoints into the global TSDB. To bind `region` reliably, authenticate source identity with TLS/auth/network policies and data contracts instead of trusting a label value alone.

## 7. What Actually Moves Upstream: Designing “Aggregates Only”

A region has 3,000 raw series for:

```text
demo_checkout_requests_total{
  service="checkout",
  instance="pod-017",
  method="GET",
  code="200"
}
```

If global selects broadly with `{__name__=~".+"}` or `{job=~".+"}`, the system ships nearly all raw series upward. That **defeats the purpose of hierarchical federation**.

Instead, define a regional recording rule:

```promql
sum by (service, code) (
  rate(demo_checkout_requests_total[2m])
)
```

and record it under a dedicated metric name:

```text
region_service:requests:rate2m{region="north",service="checkout",code="200"}
```

Global now scrapes only a handful of series by service/status/region instead of thousands of per-Pod series.

### Rules for Selecting Dimensions to Keep

| Dimension | Keep in regional aggregate? | Rationale |
| --- | --- | --- |
| `region` | **Required** for cross-region comparisons | Isolates sources and prevents collisions |
| `service` | Yes | Compares services and computes global totals |
| `code` or status class | Yes when computing error ratios | Separates 5xx errors from total requests |
| `le` | **Required** for classic histogram buckets | Needed to recompute global p95/p99 |
| `instance`/`pod`/`container` | Usually dropped at global tier | Reduces series cardinality |
| `request_id`/`user_id` | No | Cardinality and privacy unsuitable for metrics |
| `cluster`/`zone` | Keep when a clear use case exists | Intra-region cross-cluster drill-down |
| `replica` | Only if needed for HA/dedup | Never sum replicas blindly |

**Aggregation intentionally discards detail** that cannot be “reconstructed” with PromQL at global. Design global dashboards with drill-down links back to regional Prometheus instances for root-cause investigation.

## 8. Crucial Semantics: Aggregating a Rate Differs from Aggregating a Counter

With a Counter across multiple instances:

```text
requests_total{instance="a"} = 1000
requests_total{instance="b"} = 400
```

If instance `a` restarts, Counter `a` resets to 0. Writing:

```promql
rate(
  sum by (service) (
    demo_checkout_requests_total
  )[5m:]
)
```

is **not recommended** for computing regional request rates: Counter resets are mixed together when `sum` runs first, preventing `rate` from detecting individual resets. The subquery syntax here simply illustrates the hazard of calculation order.

Correct approach:

```promql
sum by (service, code) (
  rate(demo_checkout_requests_total[2m])
)
```

**Run `rate` on each Counter series first, then `sum`.** At the global tier, you already have **per-second rates (Gauge-like recorded series)**, so:

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

accurately sums throughput across regions. **Never** call `rate(region_service:requests:rate2m[5m])`: a recorded rate is no longer a monotonically increasing Counter; taking `rate` again computes the rate of change of the rate, not requests/s.

## 9. Global Request Rate and Error Ratio: Sum Numerator and Denominator First

Suppose regional recording rules are standardized:

| Region | 2xx rate (requests/s) | 5xx rate (requests/s) | Total rate | Error ratio |
| --- | ---: | ---: | ---: | ---: |
| North | 8 | 2 | 10 | 20% |
| South | 5 | 1 | 6 | 16.67% |
| **Global** | **13** | **3** | **16** | **18.75%** |

Global total:

\[
R_\mathrm{global} = \sum_{\mathrm{region}, \mathrm{code}} R_{\mathrm{region},\mathrm{code}} = 16\ \mathrm{requests/s}
\]

Global error ratio:

\[
\mathrm{ErrorRatio}_\mathrm{global}=\frac{\sum R_{\mathrm{5xx}}}{\sum R_\mathrm{all}}=\frac{3}{16}=18.75\%.
\]

In global-tier PromQL:

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

```promql
sum by (service) (
  region_service:requests:rate2m{code=~"5.."}
)
/
sum by (service) (
  region_service:requests:rate2m
)
```

This is a **request-weighted ratio**: regions carrying different traffic volumes contribute proportionally.

### Mistake: Averaging Regional Error Ratios

```text
(20% + 16.67%) / 2 = 18.335%   <-- not the global request-weighted ratio
```

The error becomes huge if one region handles a few requests/s while another handles thousands/s. For composable ratios, **expose numerator and denominator at the regional tier** rather than exporting only a weightless scalar ratio.

### Handling Zero Denominators

When a region/service receives no requests, the denominator may be 0, absent, or yield NaN/+Inf depending on expression and vector matching. Never default **No data** to a 0 ratio. If you want to avoid division-by-zero in dashboards, handle “no traffic” states explicitly (via panel transformations or guarded expressions) while maintaining separate alerts for missing expected metrics.

### Status Labels Must Be Standardized

If North emits `code="500"` and South emits `status="500"`, `{code=~"5.."}` misses South. Standardize recording rules and label dimensions regionally or normalize them in a tested step before federation; never sum unconditionally across metrics with mismatched data contracts.

## 10. Global p95 Latency: Do Not Average Regional p95s

**Percentiles are not linearly additive.** If North p95 = 150 ms and South p95 = 600 ms, computing:

```text
(150 ms + 600 ms) / 2 = 375 ms
```

does not produce the global p95. It ignores each region's request volume and individual request latency distributions.

### Use Classic Histogram Bucket Rates

Regionally, define the recording rule:

```promql
sum by (service, le) (
  rate(demo_checkout_duration_seconds_bucket[2m])
)
```

Stored as:

```text
region_service:duration_bucket:rate2m{
  region="north",
  service="checkout",
  le="0.5"
}
```

Globally, sum **bucket rates with matching `le` thresholds**, then compute the quantile:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    region_service:duration_bucket:rate2m
  )
)
```

Buckets must have **consistent boundaries and identical units** across regions (e.g., all in seconds, not one region in milliseconds). Histogram buckets are **cumulative**: bucket `le="0.5"` counts observations with duration ≤ 0.5 seconds, not disjoint intervals. `histogram_quantile` interpolates from the merged histogram, so the result remains an **estimate bounded by bucket resolution**.

### Why Must `le` Be Kept?

If the regional rule wrote:

```promql
sum by (service) (
  rate(demo_checkout_duration_seconds_bucket[2m])
)
```

and dropped `le`, you would no longer know which bucket threshold each value represents. Global cannot reconstruct the histogram distribution to compute quantiles. That is an aggregation error that **drops a mandatory dimension** and cannot be repaired afterward with `label_replace`.

### What About Native Histograms?

Native histograms use a different data model from classic `_bucket` series. In supporting Prometheus versions, aggregations and `histogram_quantile` operate directly on native histogram samples per native semantics; however, federating native histograms requires **`scrape_native_histograms: true`** on the upper-tier Prometheus plus compatible exposition/Protobuf negotiation. Do not apply classic bucket rules to native histograms without verifying emitted metrics and schema compatibility.

## 11. Gauges: Choose `sum`, `max`, or Weighted `avg` by Semantics

**Gauges do not have Counter semantics**, so never apply `rate` mechanically before aggregating. For a service with multiple queues:

```text
demo_checkout_queue_depth{instance="a"} = 3
demo_checkout_queue_depth{instance="b"} = 4
```

if the business metric represents “jobs waiting across all workers,” the regional rule:

```promql
sum by (service) (demo_checkout_queue_depth)
```

matches the **total backlog** goal. After federation, global can run:

```promql
sum by (service) (
  region_service:queue_depth:sum
)
```

to compute backlog across all regions, provided **no worker/queue is double-scraped**.

### Not Every Gauge Should Be Summed

| Gauge | Usually meaningful aggregation | Watch out for |
| --- | --- | --- |
| In-flight requests across pods | `sum` | Valid only when pods are independent |
| Queue depth of separate queues | `sum` | Do not double-sum one queue reported by multiple exporters |
| Node disk bytes | `sum` by design | Avoid summing replicas/overcommit if KPI differs |
| Per-instance CPU usage ratio | Contextual `avg` or weighted | Never treat simple mean as global CPU utilization |
| Memory utilization percentage | Weighted by bytes/capacity | Averaging percentages can be misleading |
| Temperature | `max` or observation histogram, per use case | Do not sum degrees Celsius |
| Active region count | `count` or expected inventory | Do not rely solely on arriving data |

To compute region-wide utilization ratios, regional recording rules should expose **used bytes** and **capacity bytes** separately so global computes `sum(used)/sum(capacity)`. That applies the principle of **keeping additive components** for weighted ratios.

## 12. Naming Contract for Cross-Region Recording Rules

Avoid naming an aggregated series identically to a raw Counter, which misleads readers. A clear naming convention:

```text
region_service:requests:rate2m
region_service:duration_bucket:rate2m
region_service:queue_depth:sum
```

In this lesson, names use the `region_service:` prefix for easy selection via `/federate`; this is a lab convention, **not a mandatory format** enforced by Prometheus. Recording rule names simply must be valid metric names. Keep names and labels consistent across regions so global queries honor a stable contract.

| Metric | Post-recording type/semantics | Kept labels | Unit |
| --- | --- | --- | --- |
| `region_service:requests:rate2m` | Recorded rate (Gauge-like) | `region,service,code` | requests/s |
| `region_service:duration_bucket:rate2m` | Recorded cumulative bucket rate | `region,service,le` | observations/s |
| `region_service:queue_depth:sum` | Summed Gauge | `region,service` | queued items |

A name containing `rate2m` is only honest if the expression actually uses a `[2m]` window. When changing from 2m to 5m, consider renaming the metric and migrating dashboards/rules with explicit versioning; never silently alter the definition while keeping the old name, or pre/post-migration data will be misinterpreted.

### Where Should Regional Rule Labels Be Set?

In the lab:

```yaml
labels:
  region: north
```

is attached on the **rule** so the aggregated series carries `region` directly in the regional TSDB. This keeps both local dashboards and federation unambiguous.

In production, `global.external_labels.region` is another mechanism for attaching labels when communicating with external systems, including federation. However, **external labels do not automatically appear on all raw series in local PromQL**. If you set both a rule label and an external label with the same name, ensure identical values and do not assume external labels “override” rule labels. Use a single **source of truth** to avoid region identity mismatches.

## 13. Choosing Labels to Prevent TSDB Collisions When Global Scrapes Multiple Regions

Suppose two servers both emit:

```text
region_service:requests:rate2m{service="checkout",code="200"} 8
region_service:requests:rate2m{service="checkout",code="200"} 5
```

If the global tier does not receive `region` or another source-identifying label, the two streams can be treated as **the same time series**. Consequences:

- Samples with the same timestamp and different values trigger **duplicate timestamp conflicts**.
- Samples with interleaved timestamps across sources can cause **out-of-order** ingestion errors.
- Ingested values may oscillate between regions and corrupt global sums.
- Alerts cannot tell which region caused an incident.

Fix this in the **label contract**: every regional aggregate must carry an authentic, stable `region`. Never attach a `random_id` per scrape to dodge conflicts; that triggers cardinality explosions and breaks the time-series model.

### Should Federation Target Labels Override `region`?

Do not arbitrarily set:

```yaml
static_configs:
  - targets: ["prom-north:9090"]
    labels:
      region: some-other-region
```

expecting it to act as the authoritative source. With `honor_labels: true`, if the source already returns `region="north"`, the source value wins on conflict. Therefore **verify endpoint identity** using trust policies and label cross-checks rather than conflicting target labels.

### HA Prometheus Replicas

Suppose two replicas `north-a` and `north-b` both compute regional aggregates:

- If global scrapes **both** with the same `region="north"` labelset, duplicate/out-of-order errors or unstable scrapes occur.
- If global attaches `replica=a/b` to separate series, `sum by(region)` will **double-count**.
- Federation **does not perform automatic HA deduplication** by logical source.

A straightforward design is scraping **one active logical representative** per region with managed failover, or using a query layer/backend supporting HA deduplication. If federating multiple HA replicas, explicitly handle missing data, overlaps, and deduplication per your product/topology instead of blindly stripping labels.

## 14. Rule Evaluation Cadence vs. Federation Scrape Cadence: Skew Is Normal

In the lab:

```text
Regional exporter scrape:      every 5s
Regional recording rules:      every 15s
Global /federate scrape:       every 30s
Global recording/alert rules:  every 30s (if any)
```

Global receives **samples present at scrape time** from regional recorded series, not every point generated over the preceding 30 seconds. Thus global has **lower temporal resolution** and additional pipeline latency.

### Illustrative Timeline

```text
12:00:05  Regional scrapes demo metrics
12:00:15  Regional recording rules evaluate
12:00:30  Global /federate scrapes regional aggregates
12:01:00  Global /federate scrapes again
```

If regional rule evaluation fails or source data goes stale, global may receive an older series still within lookback or no series at all; a successful HTTP scrape **does not guarantee every KPI has a fresh sample**. Global alert `for` durations must account for pipeline latency and jitter, and must never treat a missing aggregate sample as zero workload.

### `honor_timestamps` and Source Timestamps

Federation scrapes carry source sample timestamps; by default Prometheus respects explicit timestamps in exposition depending on config. Do not switch to `honor_timestamps: false` just to “hide lag”: that **rewrites timestamp meaning** to global scrape time, making stale data look fresh. When troubleshooting, compare **evaluation timestamps**, **scrape timestamps**, and **latest source data** rather than blaming every delay on bugs.

### Cadence Recommendations

Choose a global scrape interval comparable to or slightly slower than the regional aggregate evaluation interval so costs remain reasonable while freshness meets SLOs. A 1s global scrape creates no useful extra resolution if regional rules only run every 30s; conversely, a 5m global scrape will miss short swings even when local data is complete.

## 15. A Missing Region Makes Global KPIs “Look Better”

Suppose North reports an error rate of 2/s and South reports 1/s. When South loses federation, the global query:

```promql
sum by (service) (
  region_service:requests:rate2m{code=~"5.."}
)
```

drops from **3/s to 2/s**, even though South is actually **not reporting data** rather than becoming error-free. A global dashboard displaying 2/s alone risks misleading conclusions.

### Monitor Completeness in Parallel

Checking:

```promql
up{job="federate-regions"}
```

shows whether global successfully scraped each regional Prometheus. Yet `up=1` does not confirm **regional recording rules ran properly** or that aggregated metrics are actually emitted.

When **2 regions** are expected:

```promql
sum(up{job="federate-regions"})
```

returns 2 when both scrape targets are UP. In production, track **expected regions** from an independent inventory; if a region drops completely from service discovery, `sum(up)` will not tell you a region was supposed to exist. Never hardcode a static expectation like `2` in a dynamic fleet without inventory versioning.

### “Aggregate Present” Differs from “Scrape Source UP”

```promql
count by (region) (
  region_service:requests:rate2m
)
```

helps observe which aggregate series are present. Still, series count does not prove all services are accounted for: if a service stopped reporting due to an outage or was validly retired, you need an **expected service inventory** to tell the difference. **No data** must be surfaced and alerted visibly rather than coerced to 0.

### Global Alerts Should Pair with Data-Quality Alerts

Global SLO alerts typically need both:

1. **Metric violation:** global error ratio or p95 breaches threshold.
2. **Input completeness:** missing region, stale regional aggregate, rule evaluation failures, or failed federation scrapes.

Never use a single aggregated expression that silently masks a down region.

## 16. Lab Design: Two Regional Sources, One Global Federation

This lab simulates **two regions, North and South**, each with one exporter, one Prometheus, and a set of regional recording rules. Global Prometheus scrapes only **aggregated recorded series** from the two regional Prometheus servers:

```mermaid
flowchart LR
  EN["exporter-north\nCounter + Histogram + Gauge"] --> PN["prom-north\nTSDB + recording rules"]
  ES["exporter-south\nCounter + Histogram + Gauge"] --> PS["prom-south\nTSDB + recording rules"]
  PN -->|"/federate\nmatch[]=region_service:*"| PG["prom-global\nTSDB aggregate"]
  PS -->|"/federate\nmatch[]=region_service:*"| PG
  PG --> Q["Global PromQL / Grafana"]
```

### Synthetic Data Generation

| Metric/KPI | North | South | Expected Global |
| --- | ---: | ---: | ---: |
| Status 200 requests/s | 8 | 5 | 13 |
| Status 500 requests/s | 2 | 1 | 3 |
| Total requests/s | 10 | 6 | **16** |
| Error ratio | 20% | 16.67% | **18.75%** |
| Queue depth (Gauge) | 5 | 3 | **8** |
| Histogram `le="0.1"` rate/s | 6 | 3 | 9 |
| Histogram `le="0.5"` rate/s | 8 | 5 | 13 |
| Histogram `le="1"` rate/s | 10 | 6 | 16 |
| Histogram `le="+Inf"` rate/s | 10 | 6 | 16 |

From the merged histogram, interpolated global p95 is approximately **0.87 seconds** under steady synthetic load. This is a **classic histogram estimate**, not an exact per-request sample latency p95.

### Key Goals to Prove

1. **Raw metrics live only on regional Prometheus servers**, never scraped directly by global.
2. Regional recording rules distill raw Counters, Histogram buckets, and Gauges into a **small set of KPI series**.
3. `/federate` exposes only those aggregates matching `match[]`.
4. Global TSDB preserves `region` and needed `service`/`code`/`le` dimensions for querying.
5. Global computes **properly weighted aggregates matching metric types**.
6. When one region goes down, global surfaces `up=0` or missing metrics rather than presenting partial numbers as complete global state.

### Limitations

This lab uses local Docker Compose without TLS/auth, HA deduplication, multi-tenancy, disaster recovery, or production SLOs. Examples **do not replace production configs**, do not require exposing Prometheus to the Internet, and do not simulate multi-hour WAN partitions. The files below are **learner-created files**, not files written into any repository outside the assigned Markdown.

## 17. Creating the Lab Directory and File Layout

In a Bash/zsh terminal with Docker Compose:

```bash
mkdir -p prometheus-federation-regions-lab/exporter
mkdir -p prometheus-federation-regions-lab/config
mkdir -p prometheus-federation-regions-lab/rules
cd prometheus-federation-regions-lab
```

Structure:

```text
prometheus-federation-regions-lab/
├── compose.yaml
├── exporter/
│   └── exporter.py
├── config/
│   ├── north.yml
│   ├── south.yml
│   └── global.yml
└── rules/
    ├── north.yml
    └── south.yml
```

Configs are separated to keep **source vs. destination** responsibilities clear; avoid reusing a single config file with container-name overrides, since each region needs its own region identity and exporter target.

### Versions and Prerequisites

- Docker Engine or Docker Desktop with Compose V2.
- Host ports **9090, 9091, 9092** free.
- Example container images `prom/prometheus:v3.5.0` and `python:3.12-alpine`. These are **illustrative pinned tags**, not claims of latest; review release notes and registry security before production use.
- All endpoints bound to host loopback `127.0.0.1`; internal traffic uses Docker Compose service names.
- Log access and sufficient disk space for **three separate TSDB volumes**.

## 18. Writing a Shared Python Exporter for Both Regions

Create `exporter/exporter.py`. Both containers run the **same code** with different rates passed via environment variables:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()
SERVICE = "checkout"

OK_RATE = int(os.environ["OK_RATE"])
ERROR_RATE = int(os.environ["ERROR_RATE"])
FAST_BUCKET_RATE = int(os.environ["FAST_BUCKET_RATE"])
MED_BUCKET_RATE = int(os.environ["MED_BUCKET_RATE"])
QUEUE_DEPTH = int(os.environ["QUEUE_DEPTH"])

TOTAL_RATE = OK_RATE + ERROR_RATE

assert 0 <= FAST_BUCKET_RATE <= MED_BUCKET_RATE <= TOTAL_RATE


def render_metrics():
    elapsed = max(0, int(monotonic() - STARTED))

    ok = elapsed * OK_RATE
    errors = elapsed * ERROR_RATE
    total = elapsed * TOTAL_RATE
    fast = elapsed * FAST_BUCKET_RATE
    medium = elapsed * MED_BUCKET_RATE

    # Approximate mean duration while respecting bucket boundaries:
    # <=0.1s assumed 0.08s; (0.1,0.5] assumed 0.30s;
    # (0.5,1] assumed 0.75s.
    duration_per_second = (
        0.08 * FAST_BUCKET_RATE
        + 0.30 * (MED_BUCKET_RATE - FAST_BUCKET_RATE)
        + 0.75 * (TOTAL_RATE - MED_BUCKET_RATE)
    )
    total_duration = elapsed * duration_per_second

    lines = [
        "# HELP demo_checkout_requests_total Synthetic completed requests.",
        "# TYPE demo_checkout_requests_total counter",
        f'demo_checkout_requests_total{{service="{SERVICE}",code="200"}} {ok}',
        f'demo_checkout_requests_total{{service="{SERVICE}",code="500"}} {errors}',

        "# HELP demo_checkout_duration_seconds Synthetic request durations.",
        "# TYPE demo_checkout_duration_seconds histogram",
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="0.1"}} {fast}',
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="0.5"}} {medium}',
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="1"}} {total}',
        f'demo_checkout_duration_seconds_bucket{{service="{SERVICE}",le="+Inf"}} {total}',
        f'demo_checkout_duration_seconds_sum{{service="{SERVICE}"}} {total_duration:.6f}',
        f'demo_checkout_duration_seconds_count{{service="{SERVICE}"}} {total}',

        "# HELP demo_checkout_queue_depth Synthetic queue depth.",
        "# TYPE demo_checkout_queue_depth gauge",
        f'demo_checkout_queue_depth{{service="{SERVICE}"}} {QUEUE_DEPTH}',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return

        body = render_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Why Does This Code Omit Explicit Sample Timestamps?

Because the exporter omits explicit Unix timestamps, the regional Prometheus stamps each sample with its scrape timestamp. This avoids unrelated clock-skew/out-of-order errors and keeps lab results predictable. Values are derived from `monotonic()` so Counters grow with **process uptime**; if an exporter container restarts, Counters reset—Prometheus `rate` handles per-series resets automatically.

### Two Containers Share Python Source Without Sharing State

`exporter-north` and `exporter-south` are **two independent processes** with separate `STARTED` times and environment variables. Neither attempts to push samples to global Prometheus; they simply expose `/metrics` for regional Prometheus scraping.

### Histogram Matches Request Counts

`_bucket{le="+Inf"}` equals `_count`, each bucket is non-decreasing as `le` increases, and `_sum` grows monotonically over time in this scenario. Thus it is a **valid classic histogram for demonstrating bucket-rate aggregation**. Rather than randomizing per-request latencies, it generates steady rates so PromQL outputs stay predictable.

## 19. North Recording Rules: Aggregating at the Source

Create `rules/north.yml`:

```yaml
groups:
  - name: region-service-rollups
    interval: 15s
    rules:
      - record: region_service:requests:rate2m
        expr: |
          sum by (service, code) (
            rate(demo_checkout_requests_total{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:duration_bucket:rate2m
        expr: |
          sum by (service, le) (
            rate(demo_checkout_duration_seconds_bucket{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:duration_sum:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_sum{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:duration_count:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_count{job="demo-checkout"}[2m])
          )
        labels:
          region: north

      - record: region_service:queue_depth:sum
        expr: |
          sum by (service) (
            demo_checkout_queue_depth{job="demo-checkout"}
          )
        labels:
          region: north
```

### Each Rule Has a Specific Role

| Recording rule | Input | Why aggregate regionally? |
| --- | --- | --- |
| `requests:rate2m` | 200/500 Counters | Preserves numerator/denominator and proper Counter reset handling |
| `duration_bucket:rate2m` | Classic histogram buckets | Preserves `le` so global can recompute quantiles |
| `duration_sum:rate2m` | Histogram sum Counter | Allows global to compute weighted mean latency |
| `duration_count:rate2m` | Histogram count Counter | Denominator for global mean |
| `queue_depth:sum` | Gauge | Total backlog across regional instances |

### These Recorded Rates Are No Longer Counters

`rate` turns a Counter into a per-second estimate that can go up or down with workload. When global reads `region_service:requests:rate2m`, it must **sum those values**—never apply `rate` again or `increase` as if it were a raw Counter.

### Why Do Rule Labels Include `region: north`?

`service` and `code`/`le` come from source metrics; `region` is attached post-aggregation so every regional aggregate carries a clear identity directly inside the local TSDB. When global scrapes federation, `region` is preserved via `honor_labels: true`.

## 20. South Recording Rules: Same Schema, Different Region

Create `rules/south.yml`:

```yaml
groups:
  - name: region-service-rollups
    interval: 15s
    rules:
      - record: region_service:requests:rate2m
        expr: |
          sum by (service, code) (
            rate(demo_checkout_requests_total{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:duration_bucket:rate2m
        expr: |
          sum by (service, le) (
            rate(demo_checkout_duration_seconds_bucket{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:duration_sum:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_sum{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:duration_count:rate2m
        expr: |
          sum by (service) (
            rate(demo_checkout_duration_seconds_count{job="demo-checkout"}[2m])
          )
        labels:
          region: south

      - record: region_service:queue_depth:sum
        expr: |
          sum by (service) (
            demo_checkout_queue_depth{job="demo-checkout"}
          )
        labels:
          region: south
```

These use the **exact same expressions, metric names, labels, and units**, changing only the `region` value. A sound production workflow generates rules from a **tested template** so North never runs `rate[2m]` while South runs `increase[5m]` under the same output name.

### Why Not Compute Both Regions in One Global Rule?

The goal here is **regional aggregation before cross-region transfer**. If global scraped raw Counters from North and South directly before building regional rules, the network and global TSDB would still carry all high-cardinality series. Upper-tier federation stays lightweight only when regional sources **already emit aggregated series**.

## 21. Configuring Regional Prometheus North and South

Create `config/north.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: lab-north

rule_files:
  - /etc/prometheus/rules/region.yml

scrape_configs:
  - job_name: region-self
    static_configs:
      - targets: ["prom-north:9090"]

  - job_name: demo-checkout
    scrape_interval: 5s
    static_configs:
      - targets: ["exporter-north:8000"]
```

Create `config/south.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: lab-south

rule_files:
  - /etc/prometheus/rules/region.yml

scrape_configs:
  - job_name: region-self
    static_configs:
      - targets: ["prom-south:9090"]

  - job_name: demo-checkout
    scrape_interval: 5s
    static_configs:
      - targets: ["exporter-south:8000"]
```

### Meaning of These Configurations

- `demo-checkout` scrapes only **that region's own exporter**, with no cross-region direct scraping.
- `region-self` exposes metrics to debug TSDB/rules on each source.
- `rule_files` points to the rule file **mounted into the corresponding Prometheus container**.
- `external_labels.cluster` distinguishes the cluster in external communication like federation. Regional rules also carry explicit `region=north/south`, so `region` already exists locally.
- Both regions share identical `scrape_interval`/`evaluation_interval` for clean comparison; production regions may differ if SLOs allow and the data contract documents it.

### Do Not Confuse `external_labels` with Raw Metric Labels

In local North PromQL:

```promql
demo_checkout_requests_total{job="demo-checkout"}
```

may lack `cluster="lab-north"` because external labels are attached on external egress rather than retrofitted onto all raw series in the local TSDB. On recorded series:

```promql
region_service:requests:rate2m{region="north"}
```

`region` is present because of **rule labels**, not global external labels. When federated outward, the source's `cluster` label may appear too; verify actual `/federate` output in the lab before hardcoding global selectors.

### Do Recording Rules Emit Samples Immediately at Startup?

The rule engine evaluates on a schedule, and `rate[2m]` requires at least two raw samples in the window. Right after startup, **recorded series may be absent** for the first several seconds. That is normal, not a `/federate` bug. Check `/api/v1/rules`, rule evaluation metrics, and raw samples before troubleshooting.

## 22. Configuring Global Prometheus to Scrape Regional Aggregates Only

Create `config/global.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: global-self
    static_configs:
      - targets: ["prom-global:9090"]

  - job_name: federate-regions
    scrape_interval: 30s
    scrape_timeout: 10s
    honor_labels: true
    honor_timestamps: true
    metrics_path: /federate
    params:
      'match[]':
        - 'region_service:requests:rate2m'
        - 'region_service:duration_bucket:rate2m'
        - 'region_service:duration_sum:rate2m'
        - 'region_service:duration_count:rate2m'
        - 'region_service:queue_depth:sum'
    static_configs:
      - targets:
          - "prom-north:9090"
          - "prom-south:9090"
```

### Why Explicitly Select **Five Metric Names**?

Two Counter-derived rates and two histogram-derived rate families preserve all **additive components** for global throughput, error ratio, p95, and mean latency. The queue-depth Gauge supports summing total backlog. A regex selector `{__name__=~"region_service:.*"}` is shorter yet risks pulling unintended future metrics; an explicit allowlist keeps contract changes deliberate.

### Global Does Not Scrape Exporters Directly

Notice there is no:

```yaml
# Absent from global lab config:
# - job_name: demo-checkout
#   static_configs:
#     - targets: ["exporter-north:8000", "exporter-south:8000"]
```

The objective is for global to ingest only **regional aggregate recorded series**. Raw metrics `demo_checkout_requests_total`, `demo_checkout_duration_seconds_bucket`, and `demo_checkout_queue_depth` remain strictly on regional Prometheus servers; they do not belong in the global TSDB.

### Do Not Rely on `metric_relabel_configs` to Fix KPI Bloat

For defense in depth, global could add a metric relabel rule keeping only the `region_service:` prefix, but that **never replaces `match[]`**: the source still builds and sends the full response for selected series prior to relabeling. Bandwidth savings must happen via selectors on `/federate`, not by dropping bytes after transfer.

### Note on `scrape_timeout`

`scrape_timeout: 10s` does not exceed `scrape_interval: 30s`. That is a lab choice; production WANs have different latency profiles and need appropriate network/query/bandwidth bounds. If `/federate` runs too long due to broad selectors, cut exported series before blindly raising timeouts.

## 23. Docker Compose: Five Containers, Three TSDB Volumes

Create `compose.yaml`:

```yaml
services:
  exporter-north:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      OK_RATE: "8"
      ERROR_RATE: "2"
      FAST_BUCKET_RATE: "6"
      MED_BUCKET_RATE: "8"
      QUEUE_DEPTH: "5"
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  exporter-south:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      OK_RATE: "5"
      ERROR_RATE: "1"
      FAST_BUCKET_RATE: "3"
      MED_BUCKET_RATE: "5"
      QUEUE_DEPTH: "3"
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prom-north:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/north.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules/north.yml:/etc/prometheus/rules/region.yml:ro
      - north-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-north

  prom-south:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9092:9090"
    volumes:
      - ./config/south.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules/south.yml:/etc/prometheus/rules/region.yml:ro
      - south-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-south

  prom-global:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/global.yml:/etc/prometheus/prometheus.yml:ro
      - global-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - prom-north
      - prom-south

volumes:
  north-data:
  south-data:
  global-data:
```

### Three Easy-to-Remember Ports

| Prometheus | Host URL | Data ownership |
| --- | --- | --- |
| Global | `http://127.0.0.1:9090` | Only federated regional aggregated series |
| North | `http://127.0.0.1:9091` | North raw metrics, regional rules, self-monitoring |
| South | `http://127.0.0.1:9092` | South raw metrics, regional rules, self-monitoring |

Neither exporter publishes a host port; each is scraped only by its regional Prometheus inside the Docker Compose network. If host ports collide, change the **left-hand host port** under `ports` without changing internal service names `prom-north:9090` and `prom-south:9090`.

### Why Three Separate TSDB Volumes?

Every Prometheus process needs its own TSDB directory and lock. `north-data` stores North raw + aggregate data; `south-data` stores South; `global-data` stores series ingested by global via federation. **Never mount the same writable volume** into multiple Prometheus instances, and never copy TSDB blocks by sharing a live filesystem.

### `depends_on` Is Not a Health Check

Compose creates containers in dependency order, yet does not guarantee regional rule evaluations have emitted samples before global's first scrape. During the first few cycles, global may show `up=1` for sources while **lacking aggregate series**. Once exporters provide enough samples and regional rules evaluate, global picks up data on the next federation cycle.

## 24. Validating and Starting the Lab

Inside `prometheus-federation-regions-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-north \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-south \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-global \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-north \
  check rules /etc/prometheus/rules/region.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-south \
  check rules /etc/prometheus/rules/region.yml

docker compose up -d
docker compose ps
```

`promtool check config`/`check rules` catches syntax, schema, and PromQL errors in rules; it does not prove networking, sample density, or KPI accuracy. Runtime rules, metrics, and Query API results can only be verified after startup.

### Readiness Checks

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
curl -fsS 'http://127.0.0.1:9092/-/ready'
```

If any server is not ready, inspect logs:

```bash
docker compose logs --tail=80 prom-north
docker compose logs --tail=80 prom-south
docker compose logs --tail=80 prom-global
```

### Target Checks

On North and South, **Status → Targets** must show `job="demo-checkout"` UP once exporters are ready. On Global, job `federate-regions` lists targets `prom-north:9090` and `prom-south:9090`.

Troubleshoot sequentially: exporter scrape → raw metric → regional rules → `/federate` response → global scrape → global PromQL; avoid jumping straight to `histogram_quantile` when raw Counters are missing.

### Rule Evaluation Checks

On North/South, query the HTTP API:

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/rules'
curl -fsS 'http://127.0.0.1:9092/api/v1/rules'
```

Inspect groups and rule health/errors. If recorded metrics do not appear right after startup, check whether `rate[2m]` has enough raw samples and whether group evaluation ran; never assume a configured rule has already emitted samples.

## 25. Experiment 1: Raw Series in Regions, Not on Global

### Checking North Raw Counters

```bash
curl -fsSG \
  --data-urlencode 'query=demo_checkout_requests_total{job="demo-checkout"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

Expect two series (status codes 200 and 500) increasing over time with labels such as `job="demo-checkout"` and `instance="exporter-north:8000"`.

On South:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_checkout_requests_total{job="demo-checkout"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Expect two series there too, rising at South's different rate.

### The Same Selector on Global Must Return No Raw Data

```bash
curl -fsSG \
  --data-urlencode 'query=demo_checkout_requests_total' \
  'http://127.0.0.1:9090/api/v1/query'
```

In a properly configured lab, the PromQL response will look like:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

**An empty success vector here proves the design works**, not a federation failure: Global scrapes only recorded aggregates and does not select `demo_checkout_requests_total`.

### Why Does This Result Matter?

If raw metrics unexpectedly appear on Global, look for another scrape job hitting exporters or an overly broad federation `match[]`. The architectural objective is **having complete data to compute KPIs** while **never copying raw time series** up to the global tier.

## 26. Experiment 2: Regional Recording Rules Emit Proper Labels

On North:

```bash
curl -fsSG \
  --data-urlencode 'query=region_service:requests:rate2m{region="north"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

On South:

```bash
curl -fsSG \
  --data-urlencode 'query=region_service:requests:rate2m{region="south"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Once regional rule engines have run with enough raw samples, expect:

| Where queried | `code=200` | `code=500` |
| --- | ---: | ---: |
| North local | ≈8/s | ≈2/s |
| South local | ≈5/s | ≈1/s |

Values are **`rate` estimates** and will not be exact integers every second because the exporter increments in whole seconds, scrapes do not align to exact ticks, and PromQL extrapolates. Verify trends and units rather than treating tiny deltas as federation bugs.

### Querying Aggregated Gauges

```promql
region_service:queue_depth:sum{region="north"}
```

```promql
region_service:queue_depth:sum{region="south"}
```

Expect **5** and **3** respectively, since each region runs one exporter/queue in the lab. With multiple workers, the regional rule `sum by(service)` sums all queue depths for that service.

### Querying Regional Duration Buckets

```promql
region_service:duration_bucket:rate2m{region="north"}
```

Expect four bucket series with `le=0.1,0.5,1,+Inf`. If `le` is missing, the histogram can no longer compute percentiles globally; revert the rule expression to `sum by(service, le)`.

## 27. Experiment 3: Calling `/federate` Directly to Inspect the Payload

On North:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  --data-urlencode 'match[]=region_service:queue_depth:sum' \
  'http://127.0.0.1:9091/federate'
```

On South:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  --data-urlencode 'match[]=region_service:queue_depth:sum' \
  'http://127.0.0.1:9092/federate'
```

This is an **exposition payload**, not the JSON response of `/api/v1/query`. You will see lines representing selected metric series with labels and timestamps. Never send them to `/api/v1/write` via curl JSON; global Prometheus scrapes using the configured protocol.

### What to Verify in the Payload

- Presence of `region="north"` or `region="south"` matching the source.
- Presence of `service="checkout"`, `code="200"/"500"`.
- Values from regional recorded series after rule evaluation.
- External label `cluster="lab-north"` or `cluster="lab-south"` if appended per source federation policy.
- Absence of raw metric `demo_checkout_requests_total` when selecting only those two recording metric names.

### Making `match[]` More Specific

You can target a specific region on the endpoint:

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m{region="north"}' \
  'http://127.0.0.1:9091/federate'
```

The selector is an **instant vector selector** and must reference labels actually stored at the source—not `label_replace` or aggregation expressions. Selecting `region="south"` on North normally returns an empty payload for that metric without throwing an HTTP error.

### If `curl` Returns HTTP 400

Common causes are missing `match[]`, invalid PromQL selector syntax, or unencoded query strings. Use `-G --data-urlencode` and test a single fixed metric name before introducing regexes.

## 28. Experiment 4: Global PromQL Cross-Region Aggregations

On Global `http://127.0.0.1:9090`, run:

### Total Request Rate by Region

```promql
sum by (region, service) (
  region_service:requests:rate2m
)
```

Expect North ≈10/s, South ≈6/s.

### Global Total Request Rate

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

Expect **≈16 requests/s** when both regions are ingesting cleanly.

### Error Rate by Region

```promql
sum by (region, service) (
  region_service:requests:rate2m{code=~"5.."}
)
```

Expect North ≈2/s, South ≈1/s.

### Global Error Ratio

```promql
sum by (service) (
  region_service:requests:rate2m{code=~"5.."}
)
/
sum by (service) (
  region_service:requests:rate2m
)
```

Expect approximately **0.1875** (18.75%). If the number is off, check regional recordings per status code and ensure no duplicated regions or missing sources.

### Global Queue Depth

```promql
sum by (service) (
  region_service:queue_depth:sum
)
```

Expect **8**. This is total **queued items**, not throughput; never run `rate` on this Gauge.

### Queries via HTTP API

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (region,service)(region_service:requests:rate2m)' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=sum by (service)(region_service:queue_depth:sum)' \
  'http://127.0.0.1:9090/api/v1/query'
```

`--data-urlencode` ensures braces, spaces, and colons in metric names are handled as a **single HTTP query parameter**. Never build raw URLs manually and confuse HTTP parsing with PromQL parsing.

### Do Not Call `rate` a Second Time on Global

A common mistake:

```promql
# SEMANTICALLY WRONG for requests/s:
rate(region_service:requests:rate2m[5m])
```

Regional `region_service:requests:rate2m` is already requests/s. Global only **sums/aggregates** or analyzes that Gauge-like rate rather than treating it as a fresh Counter. Calling `rate` on a varying rate measures acceleration of traffic, not request throughput.

## 29. Experiment 5: Properly Weighted Histogram p95 and Mean Latency

### Global Histogram p95

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    region_service:duration_bucket:rate2m
  )
)
```

Keeping `le` in the `by` clause is mandatory. Under our steady synthetic load:

```text
le=0.1    → 9 observations/s
le=0.5    → 13 observations/s
le=1      → 16 observations/s
le=+Inf   → 16 observations/s
```

The 95th percentile of 16/s is **15.2/s**. It falls inside the cumulative bucket interval from 13/s to 16/s (0.5–1 second), so linear interpolation yields:

\[
0.5 + \frac{15.2 - 13}{16 - 13}(1-0.5) \approx 0.867\ \mathrm{s}.
\]

This is a **classic histogram estimate**, not an exact per-request quantile. Lab values may wobble slightly due to scrape/rule timing; interpolation is valid only when buckets share schemas and source data is complete.

### Global Mean Latency

Because regional rules also export `_sum` and `_count` rates:

```promql
sum by (service) (
  region_service:duration_sum:rate2m
)
/
sum by (service) (
  region_service:duration_count:rate2m
)
```

From the exporter parameters:

```text
North duration_sum_rate ≈ 2.58 seconds/s; count_rate ≈ 10 req/s
South duration_sum_rate ≈ 1.59 seconds/s; count_rate ≈ 6 req/s
Global duration_sum_rate ≈ 4.17 seconds/s; count_rate ≈ 16 req/s
Global mean ≈ 4.17 / 16 = 0.260625 s
```

Never average per-region mean latencies when request volumes differ. The global formula divides **total duration sum / total count** to preserve proper weights.

### You Cannot Derive p95 from `_sum`/`_count`

`_sum` and `_count` alone compute the **mean**, never the p95 distribution. Classic histogram buckets or compatible native histograms/summaries provide the distribution detail needed. A Prometheus Summary with client-side quantiles from each region **has no direct aggregation** into a global p95 via averaging quantiles.

### Monitoring Consistency Across Count Rates

In this workload, `region_service:duration_count:rate2m` should closely match total `region_service:requests:rate2m`. If they diverge, instrumentation may not record all requests, exclusions (status codes, routes) may exist, bucket schemas may differ, or recording rules may miss labels/targets. Never force two metrics to match by scaling units before finding the root cause.

## 30. Experiment 6: South Offline and Global Metric Skew

**Run this only in the lab project—never stop a production regional Prometheus.**

### Step 1 — Capture Healthy Baseline

On Global, run:

```promql
up{job="federate-regions"}
```

```promql
sum by (region) (
  region_service:requests:rate2m
)
```

When both regions are healthy, expect `up=1` for both federation targets, North ≈10/s, and South ≈6/s.

### Step 2 — Stop South Prometheus

```bash
docker compose stop prom-south
```

Note: `exporter-south` may still be running, yet **regional Prometheus South** stopped evaluating recording rules and serving `/federate`. This simulates a **regional source outage**, not reduced traffic in the application.

### Step 3 — Observe the Federation Target Signal

```promql
up{job="federate-regions"}
```

After one or more global scrape cycles, `instance="prom-south:9090"` transitions to `up=0` while North stays UP. If the UI still displays the old value until the next scrape, do not conclude Prometheus missed the outage.

### Step 4 — Observe Aggregate Results and Staleness

```promql
sum by (service) (
  region_service:requests:rate2m
)
```

Once South data drops out of instant queries via staleness/lookback or scrape failures, the global total drops from ≈16/s to ≈10/s, and error ratio shifts toward North's ≈20%. **Do not interpret this as lower system traffic or a real business SLO shift.** It is **partial data**.

Exactly when series turn stale or disappear depends on timestamps, scrape failures, stale markers, and Prometheus version. Never promise every graph disappears at exactly 30 seconds, and never insert `or vector(0)` to paper over missing regions.

### Step 5 — Recover South

```bash
docker compose start prom-south
docker compose ps
```

Once South becomes ready, rules resume evaluating and global scrapes succeed, regional KPIs reappear. **Federation does not backfill samples missed during downtime**, even though North/South retain historical data locally.

### Step 6 — Capture the Incident Signal

A good runbook logs:

```text
South target UP/DOWN timeline
Last regional rule evaluation
Last global successful /federate scrape
Time series missing/stale timeline
Global error ratio before/during/after
Data completeness status
Whether notification was emitted
```

These records distinguish **observability outages** from **real traffic shifts** in SLO reports.

## 31. Monitoring Every Tier: Scraping, Rules, Federation, and Global TSDB

A hierarchy requires dedicated telemetry per responsibility, not merely monitoring CPU on global Prometheus.

| Tier | Metric/API | Question answered |
| --- | --- | --- |
| Regional exporter scrape | `up{job="demo-checkout"}` | Is the exporter still being scraped? |
| Regional sample count | `scrape_samples_scraped{job="demo-checkout"}` | Did the source sample count change? |
| Regional recording rule health | `/api/v1/rules` | Are recording groups healthy? |
| Regional rule failures | `prometheus_rule_evaluation_failures_total` | Are rules failing evaluation? |
| Regional missed iterations | `prometheus_rule_group_iterations_missed_total` | Are rule evaluations overloaded/skipped? |
| Federation target | `up{job="federate-regions"}` | Which sources can global reach? |
| Federation payload sample count | `scrape_samples_scraped{job="federate-regions"}` | Is the aggregate payload unusually large/small? |
| Federation scrape duration | `scrape_duration_seconds{job="federate-regions"}` | Is WAN or query response slow? |
| Global cardinality | `prometheus_tsdb_head_series` | Is the global TSDB growing unexpectedly? |
| Global query | Query API, rule evaluation metrics | Are dashboards and alerts evaluating cleanly? |
| KPI age | `time() - timestamp(recorded_metric)` | Were aggregate series updated recently? |

### Checking Source Completeness

On global:

```promql
sum by (instance) (
  up{job="federate-regions"}
)
```

Values of 1 on `instance="prom-north:9090"` and `instance="prom-south:9090"` only prove scrape targets are reachable. If global sees only one target instead of two, inspect **target inventory, config, and discovery**; `up==0` does not catch targets missing from discovery altogether.

### Checking Recorded Series Presence

```promql
count by (region) (
  region_service:requests:rate2m
)
```

In the lab dataset, each region has two `code` series for `service=checkout`. A region with `up=1` yet missing recorded series indicates rules aren't running, rate ranges lack samples, rule expressions don't match, or metrics were filtered out.

### Checking Aggregated Sample Age

```promql
time() - timestamp(
  region_service:requests:rate2m{service="checkout"}
)
```

This returns the **age of the sample selected by the instant selector**, not pure WAN latency. When a series disappears or goes stale, the expression may return an **empty vector** rather than rising infinitely to trigger alerts. Pair it with `absent`/expected-inventory monitoring, and never interpret No data as 0 seconds.

### Measuring Federation Payload

```promql
scrape_samples_scraped{job="federate-regions"}
```

If payload jumps from dozens to tens of thousands of samples after a selector edit, investigate overly broad `match[]` filters or increased labels/cardinality in recording rules. `scrape_samples_scraped` measures scraped sample volume only; it **does not validate metric semantics**.

### Querying Labels Without Mixing Source Instances

On global, aggregated series might carry scrape-added labels like `instance="prom-north:9090"`. Use `sum by (region,service)` listing needed dimensions rather than `sum without(...)`, which can accidentally retain `instance` and split results unexpectedly.

## 32. Alerting on Federation Data Quality and Global SLOs

The examples below are **reference rule snippets**, not mounted/loaded automatically in the lab global server. To run them, create a separate rule file, configure `rule_files`, run `promtool check rules`, configure Alertmanager routing, and tune thresholds appropriately.

### Alert 1 — Losing a Federation Source

```yaml
groups:
  - name: global-federation-health
    interval: 30s
    rules:
      - alert: RegionalFederationSourceDown
        expr: |
          up{job="federate-regions"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Global cannot scrape regional Prometheus"
          description: "Check /federate endpoint, WAN, TLS, and regional server."
```

This alert detects only **targets still in inventory returning `up=0`**. If service discovery deletes a target, no `up=0` series exists. In production, track expected regions independently or test `absent` across defined regions.

### Alert 2 — Fewer Regions Than the Fixed Lab Inventory

```yaml
groups:
  - name: global-federation-completeness
    rules:
      - alert: GlobalFederationIncompleteLab
        expr: |
          (sum(up{job="federate-regions"}) or vector(0)) < 2
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Fewer than two healthy federation sources in lab"
```

The number **2** is the expected target count **valid only for this lab**. Hardcoding a static count in production when regions scale up/down causes false positives or missed missing sources. Maintain an independently managed inventory or expected-target metrics instead.

### Alert 3 — Target Up, Yet a Key Recorded KPI Is Missing

```yaml
groups:
  - name: global-regional-kpi-presence
    rules:
      - alert: NorthRegionalKpiMissingLab
        expr: |
          absent(
            region_service:requests:rate2m{
              region="north",service="checkout"
            }
          )
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "North regional request rate missing"
```

Across many regions and services, hardcoding rules like this does not scale; generate rules from an **expected region/service inventory**, or build independently monitored sentinel metrics per region. `absent` only indicates the selector returned no series—not why.

### Alert 4 — Global Error Ratio Only When Sources Are Complete

To avoid firing SLO alerts over **partial regions** in the lab, an expression can be gated:

```promql
(
  (
    sum by (service) (
      region_service:requests:rate2m{code=~"5.."}
    )
    /
    sum by (service) (
      region_service:requests:rate2m
    )
  ) > 0.05
)
and on() (
  sum(up{job="federate-regions"}) == 2
)
```

**This is logic demonstration only**, not a universal alerting policy: gating on `up==2` does not confirm every KPI is fresh/valid, and when data goes missing it can make the **SLO alert vanish**. You must pair it with **dedicated data-quality alerts** so federation failures are never hidden. Likewise, the 5% threshold is illustrative; the lab workload produces an 18.75% error ratio and would fire if loaded.

### Avoid Repeating Recording Rule Mistakes on Global

If global records:

```yaml
- record: global_service:requests:rate2m
  expr: |
    sum by (service) (
      region_service:requests:rate2m
    )
```

that is a **per-service rate estimate**. If forwarded to an even higher tier, never treat it as a raw Counter and run `rate` again. If a global error ratio is needed, record both **error numerator and total denominator rates**, or document clearly if precomputed ratios cannot be simply averaged.

## 33. Cost and Cardinality Estimates: Why Aggregate Before Federation?

Suppose there are **20 regions**, each holding:

```text
2,000 instances × 15 routes × 5 status codes = 150,000 raw series
```

If global federates all of them (excluding other histograms):

```text
20 × 150,000 = 3,000,000 raw series
```

and global scrapes every 30s, samples from that family alone total roughly:

\[
3{,}000{,}000 / 30 = 100{,}000\ \text{samples/s}.
\]

If regions aggregate **5 services × 5 status codes = 25 series/region**:

```text
20 × 25 = 500 aggregate series
500 / 30 ≈ 16.7 aggregate samples/s
```

The massive drop in series and samples illustrates the benefit of hierarchical federation. **This is a hypothetical sizing model**, not a real Prometheus benchmark; actual byte, network, and CPU costs depend on metric types, labels, scrape payloads, WAL, compression, histogram schemas, sample density, and source resources.

### Real Workloads Have Many Aggregated Metric Types

Systems need request rates, histogram bucket rates, queue metrics, CPU/memory gauges, and SLO counters. Global series still scale with:

```text
regions × services × statuses × histogram bucket bounds × selected dimensions
```

If regional recorded series retain `pod`, `path`, or `user_id`, “aggregation” saves very little; the hierarchy merely moves where scraping happens while dragging high cardinality up to global.

### Impact of Rule Evaluation

Regional recording rules read raw data and compute `rate/sum`, increasing **regional CPU and TSDB query load**. In return, they cut WAN sample transfer and global query cost. Never claim total system cost drops to zero; shifting work from global down to regional sources requires regional resource budgets and monitoring.

### Retention

Regional TSDBs may retain raw metrics for 7–15 days for debugging while global retains aggregates for 30–90 days per business requirements. Federation **does not** dictate retention at each tier. If multi-year long-term storage is required, evaluate dedicated backends, remote write, object storage, and query layers rather than treating federation as an archive.

## 34. Cross-Region Security and Access Control for `/federate`

`/federate` can **export time series matching arbitrary selectors**. Anyone authorized to call the endpoint with a broad `match[]` can retrieve far more data than the global scrape job requests. **The `match[]` list in global's config restricts only what global asks for**, not what the source endpoint enforces.

### Required Protection Layers

1. **Network segmentation:** allow only trusted global Prometheus / query gateways to reach regional Prometheus servers; never open `/federate` to the public Internet.
2. **TLS + authentication:** use a reverse proxy or web config with TLS and appropriate auth; cross-region links require proper cert/CA governance.
3. **Per-tenant/region authorization:** Prometheus's HTTP endpoint is not a fine-grained per-metric/selector RBAC system by default. Enforce row/tenant-level policies via a suitable gateway or backend.
4. **Scrape limits:** monitor response size, `sample_limit`, and timeouts to prevent broad selectors from overloading the global TSDB.
5. **Metric label policy:** never emit PII, user IDs, request IDs, or unbounded dynamic URLs in exported series.
6. **Auditing:** track endpoint access and config/rule/label changes without logging secrets.
7. **Change management:** test with `promtool` and canary before adding regions or widening `match[]`.
8. **HA design:** know which source replica is scraped and how failover works to avoid duplicate ingestion.

### Example HTTPS Federation with File-Based Credentials

An **illustrative** global snippet:

```yaml
scrape_configs:
  - job_name: federate-secure
    metrics_path: /federate
    scheme: https
    honor_labels: true
    params:
      'match[]':
        - 'region_service:requests:rate2m'
    basic_auth:
      username: federation_reader
      password_file: /run/secrets/federation-password
    tls_config:
      ca_file: /etc/ssl/certs/regional-ca.crt
    static_configs:
      - targets: ["regional-prometheus.internal:443"]
```

The secret and CA files must be mounted properly, and the endpoint must actually serve TLS/auth. This is **not a runnable snippet** without real credentials and certificates. Never copy production secrets into repos, lessons, or dashboards. When using Bearer tokens or mTLS, verify current config schema and organizational security policies.

### Preserving Labels Does Not Mean Unlimited Source Trust

`honor_labels: true` makes sense for federation, yet if an untrusted source emits `region="prod"` while actually being staging, global ingests mislabeled data. Protect identity through endpoint trust, inventory-verified mappings, and authorization—not merely by trusting source-asserted label values.

## 35. Federation, Remote Write, Remote Read, and Global Query Backends

| Mechanism | Primary data path | Strengths | What it does NOT do automatically |
| --- | --- | --- | --- |
| **Hierarchical federation** | Global **pulls** selected current series from regional `/federate` | Pulls aggregates while retaining local drill-down | Historical backfill, automatic HA dedup |
| **Remote write** | Source **pushes** samples via WAL/queue to receiver | Centralizes ingest; suited for long-term storage | Query federation, copying old TSDB blocks |
| **Remote read** | Querying server reads raw series/chunks from remote | Extends PromQL data sources | Importing into local TSDB |
| **Distributed query layer** | Queries across stores/replicas per backend architecture | Multi-cluster querying and HA dedup where supported | Ensuring rule quality or clean label policies |
| **Object-storage block shipping** | Uploads TSDB blocks via compatible backend | Long-term storage/archival by design | Replacing all scrape/query/rule semantics |

### When to Prefer Federation

- Global only needs **a handful of aggregated KPIs** by service/region.
- Regions run healthy local Prometheus servers and rules.
- Global connectivity to regional endpoints is permitted and meets SLAs.
- Sample-by-sample backfill across WAN outages is not required.
- Raw instance-level cardinality should stay local rather than moving centrally.

### When to Choose Remote Write or Another Backend

- You need to **stream large volumes of raw series** to a backend with its own retention, HA, and query engine.
- You need long-term storage using a system with dedicated query federation, deduplication, and replication.
- Global data cannot depend on polling current snapshots from individual sources.
- Per-tenant/multi-cluster query permissions or dynamic discovery exceed what a single Prometheus provides.

### Never Mix Two Mechanisms Without Clear Ownership

If global both federates aggregates from regions and receives remote-written **identical aggregate metrics/labels** into its TSDB, duplicate series, double counting, or overlapping timestamps can occur. Each metric family must have **one authoritative ingestion path** or a proven HA deduplication/query-ownership design.

## 36. Runbook: Global No Data, Missing Regions, or Wrong Numbers

| Symptom | Possible cause | First check |
| --- | --- | --- |
| Global `up{job="federate-regions"}=0` | Regional Prometheus down, WAN/TLS/DNS | Source `/-/ready`, global scrape error |
| Target `up=1` yet missing recorded metric | Rule hasn't emitted samples, selector mismatch | Query regional `region_service:*`, Rules API |
| Raw metrics appear on Global | Overly broad `match[]` or extra scrape job | Global config and metric-name inventory |
| Raw metrics missing Regionally | Exporter down, discovery/target relabeling | Regional targets, `up{job="demo-checkout"}` |
| `/federate` returns HTTP 400 | Missing `match[]` or invalid selector | Use `curl -G --data-urlencode` |
| Global scrape gets 404 | Wrong `metrics_path` / proxy base path | Verify `/federate`, not `/api/v1/query` |
| Global scrape gets 401/403 | Credentials or ingress policy | Secret mounts, CA/certs, auth gateway |
| Global scrape times out | Heavy source query/response, slow WAN | `scrape_duration_seconds`, selector breadth |
| Rule file fails to load | Invalid YAML/rule syntax | `promtool check rules`, Prometheus logs |
| Regional `rate` empty at startup | Fewer than two Counter samples in range | Raw samples, interval, rule evaluation |
| Global data lags behind region | Rule evaluation + federation scrape cadence | Evaluation timestamps and scrape times |
| Missing `region` label | Missing rule/external label | Regional output and `/federate` payload |
| Two regions share labels | Source identity collision | `region`/`cluster` labels, final series |
| Global throughput doubled | Both HA replicas sending / being scraped | Federation targets, dedup/`replica` labels |
| Global error ratio suddenly drops | One region dropped out; partial denominator | `up`, expected inventory, KPI presence |
| Global p95 empty/NaN | `le` dropped, missing/invalid buckets | Regional bucket rates and schema |
| Global p95 looks off | Mismatched bucket boundaries, approximation | Inspect each region's buckets and units |
| Global mean latency wrong | Unweighted average of regional means | `sum(_sum rates)/sum(_count rates)` |
| Global queue depth wrong | Queue double-scraped or non-additive | Gauge data contract and replicas |
| Grafana shows only North | Region filter/selector or South stale | Data source query/labels, global target |
| Global lacks history before enabling | Federation does not backfill old blocks | Retention/migration architecture |
| Data gaps after WAN outage | Polling missed intermediate ticks during outage | Scrape history and known limitation |
| `honor_labels=false` yields `exported_job` | Label collision | Set `honor_labels: true`, review labels |
| Metric count jumps after adding a rule | Widened matchers/labels | `scrape_samples_scraped`, TSDB head series |
| Newly added cluster missing on Global | Static configs/inventory not updated | Job target list and endpoint readiness |

### Step 1 — Trace the Data Path

```text
Exporter -> Regional scrape -> Regional TSDB
  -> Regional recording rule -> /federate
  -> Global scrape -> Global TSDB -> PromQL / Grafana
```

Pick **one failing metric family** and walk hop-by-hop from left to right. Never modify global `match[]` before confirming whether the regional recording rule actually outputs valid time series.

### Step 2 — Check Regional Raw Data

On North/South, query:

```promql
up{job="demo-checkout"}
```

```promql
demo_checkout_requests_total{job="demo-checkout"}
```

If raw metrics are missing, the root cause lies in the exporter, scraping, or metric relabeling. Federation cannot invent missing source data.

### Step 3 — Check Regional Recorded Aggregates

```promql
region_service:requests:rate2m
```

```promql
region_service:duration_bucket:rate2m
```

If rules return empty, check `/api/v1/rules`, `prometheus_rule_evaluation_failures_total`, missed iterations, and selector/rate-range validity. If rules produce results lacking `region` or `le`, fix the **regional data contract**.

### Step 4 — Call `/federate` Directly

```bash
curl -fsSG \
  --data-urlencode 'match[]=region_service:requests:rate2m' \
  'http://127.0.0.1:9091/federate'
```

If the regional Query API has data yet `/federate` returns empty, inspect selectors, labels, timestamps/lookback, content negotiation, and auth/proxy layers. If `/federate` returns accurate data, move on to the Global scrape job.

### Step 5 — Check Global Targets and Payload Counts

```promql
up{job="federate-regions"}
```

```promql
scrape_samples_scraped{job="federate-regions"}
```

If a target is UP yet sample count is low, matchers may miss metrics or source rules aren't ready. If the target is DOWN, fix network/source issues before debugging global PromQL.

### Step 6 — Compare Final Labels at Global

```promql
region_service:requests:rate2m
```

Check `region`, `cluster`, `job`, `instance`, and `code`. With `honor_labels: true`, global must keep source-emitted labels on conflict. If a region shows `region=north` at the source yet ends up wrong on global, inspect rule labels, external labels, metric relabeling, and source identity.

### Step 7 — Verify KPI Math

Cross-check:

```promql
sum by (region,service) (region_service:requests:rate2m)
```

```promql
sum by (service) (region_service:requests:rate2m)
```

```promql
histogram_quantile(
  0.95,
  sum by (service,le) (region_service:duration_bucket:rate2m)
)
```

If both regions have data yet global rates diverge from regional sums, check for duplicate sources, mismatched types/units, time skew, staleness, or filters dropping series.

### Step 8 — Check Completeness Before Reporting “Healthy Global SLO”

Compare healthy regions against the **expected inventory**. Never convert missing series to 0 and declare falling traffic or errors an improvement. When a region is down, clearly label the dashboard as a **partial view**.

### Step 9 — Review History and Retention

If historical queries miss data on Global, check global TSDB retention and federation outage windows; local regional history does not mean Global federated those historical points. If complete history is required, use backfill, remote write, or another storage architecture.

### Step 10 — Document Root Cause and Regression Tests

Record source configs, selected matchers, rule versions, sample labels, cutover timestamps, query outputs, and SLO impact. Add regression tests for error-prone changes: renaming recording rules, modifying buckets, adding status labels, changing external labels, HA failover, and altering evaluation/scrape frequencies.

## 37. Practice Exercises and Answers

Exercises use the lab architecture and numbers unless stated otherwise. Never answer from a PromQL expression alone; always check **metric semantics, labels, and which data actually reached global**.

### Exercise 1 — Is Federation Remote Write?

Global Prometheus actively calls North's `/federate`. Is this pull or push?

**Answer:** **Pull.** Global scrapes selected current series from the regional Prometheus. `remote_write` is a sender pushing samples via a separate protocol and is not equivalent to federation.

### Exercise 2 — Purpose of Tiering

Why not let Global scrape every exporter/instance across all regions?

**Answer:** To reduce cross-region network traffic and global TSDB cardinality/query pressure, keep local drill-down capability, and let each region operate independently. Global only needs aggregated KPIs for cross-region visibility.

### Exercise 3 — Correct Endpoint

Should Global configure `metrics_path: /federate` or `/api/v1/query`?

**Answer:** `/federate`. It is the exposition endpoint for selected time series; `/api/v1/query` is the PromQL JSON Query API.

### Exercise 4 — Required Parameter

Is calling `/federate` without `match[]` valid under the contract?

**Answer:** No. At least **one `match[]`** is required, each being an instant vector selector.

### Exercise 5 — Using PromQL Aggregation Directly in `match[]`?

Can you pass `match[]=sum(rate(http_requests_total[5m]))` so the source executes the aggregation?

**Answer:** **No.** `match[]` accepts selectors, not arbitrary PromQL expressions. Create a recording rule at the source first, then select the **recorded metric name**.

### Exercise 6 — Two `match[]` Parameters

If two `match[]` parameters both match the same series, is global forced to ingest two copies from the payload?

**Answer:** Under the federation contract, the endpoint returns the **union** of matching series, so each `match[]` does not create a separate logical copy. Still, avoid unnecessary overlapping matchers for clarity.

### Exercise 7 — Why `honor_labels: true`?

Source has `job="checkout"`, while the destination scrape job is named `federate-regions`. What is the purpose of enabling `honor_labels: true`?

**Answer:** Preserves the source label when it collides with a label the destination wants to attach. When false, the source job may be renamed to `exported_job="checkout"` while `job` gets the federation job name.

### Exercise 8 — Does Selecting Raw Metrics Fit Hierarchical Goals?

How would you evaluate `match[]: ['{__name__=~".+"}']` against a source holding hundreds of thousands of series?

**Answer:** Far too broad for an aggregates-only hierarchy. It can pull nearly all metric names, spiking network/TSDB/cardinality load and risking label exposure. Select specific recording metric names instead.

### Exercise 9 — Order of Counter Rate Calculation

Across multiple instances with Counter resets, does `rate(sum(counter)[5m:])` or `sum(rate(counter[5m]))` have better semantics?

**Answer:** **`sum(rate(counter[5m]))`** with an appropriate `by(...)` clause, so each Counter reset is handled individually before aggregating.

### Exercise 10 — Should You `rate` a Recorded Rate?

Regional rule `region_service:requests:rate2m` is in requests/s. Should Global run `rate(region_service:requests:rate2m[5m])` to compute requests/s?

**Answer:** **No.** That metric is already a rate; **sum** across regions to get total requests/s. The rate of a rate is no longer throughput.

### Exercise 11 — Global Throughput

North has status 200 rate 8/s and status 500 rate 2/s; South has 5/s and 1/s. What is global requests/s?

**Answer:** **8+2+5+1 = 16 requests/s** when both sources provide complete data.

### Exercise 12 — Global Error Rate

Using the numbers above, what is the total 5xx error rate?

**Answer:** **2+1 = 3 errors/s.**

### Exercise 13 — Global Error Ratio

Using the numbers above, what is the global error ratio?

**Answer:** **3/16 = 0.1875 = 18.75%.** Never average 20% and 16.67%.

### Exercise 14 — Ratio-Averaging Mistake

Region A handles 10,000 requests/s with a 1% error ratio; Region B handles 10 requests/s with a 50% error ratio. Is `(1%+50%)/2 = 25.5%` the global error ratio?

**Answer:** **No.** Total errors/s = 100 + 5 = 105, total traffic = 10,010; true ratio ≈ **1.049%**. Ratios must be volume-weighted, not averaged across percentages.

### Exercise 15 — Histogram `le`

Why is `sum by(service)(rate(duration_bucket[2m]))` unsuitable when you need global p95?

**Answer:** It drops the `le` label, losing bucket thresholds so `histogram_quantile` lacks distribution data to compute quantiles. Keep `le` in regional recorded bucket rates.

### Exercise 16 — Mixing Different Bucket Schemas

North exports buckets 0.1/0.5/1/+Inf, while South exports 0.2/0.7/1/+Inf. Can a classic histogram global p95 be merged accurately?

**Answer:** **No.** Differing boundaries cannot be assumed to merge into a valid shared distribution. Standardize bucket schemas and units when designing cross-region aggregation.

### Exercise 17 — Can Regional p95s Be Averaged?

North p95=0.2s, South p95=0.8s. Is `avg` of those two values the global p95?

**Answer:** **No.** Percentiles are not linearly additive; merge compatible bucket rates/histograms first and recompute `histogram_quantile`.

### Exercise 18 — Computing p95 from Lab Buckets

Global cumulative bucket rates at 0.1/0.5/1/+Inf are 9/13/16/16 observations/s. Roughly what is the interpolated classic histogram p95?

**Answer:** `0.95 × 16 = 15.2` lies between 13 and 16 in the 0.5–1s bucket:

\[
0.5+(15.2-13)/(16-13)\times0.5 \approx 0.867\ \mathrm{s}.
\]

This is a **bucket-based estimate**, not an exact p95.

### Exercise 19 — Computing Mean Latency

Regional duration sum rates are 2.58 and 1.59 seconds/s; count rates are 10 and 6/s. What is the global mean latency?

**Answer:** **(2.58+1.59)/(10+6) = 0.260625 seconds.** Do not average regional means when observation counts differ.

### Exercise 20 — Querying Gauges

North queue depth is 5, South queue depth is 3, across two independent queues. What is the global backlog?

**Answer:** **8** items via `sum(region_service:queue_depth:sum)`. Do not call `rate` on a queue-depth Gauge.

### Exercise 21 — CPU Utilization Percentages

Region A has 10 cores and uses 9 cores (90%); Region B has 100 cores and uses 10 cores (10%). Is the average of 90% and 10% the global CPU utilization?

**Answer:** **No.** Capacity-weighted ratio is `(9+10)/(10+100) ≈ 17.27%`. Regional aggregates should expose used cores and total capacity, not percentages alone.

### Exercise 22 — Missing Region Identifying Label

Two sources emit identical metric name/labels without `region`, one at 10/s and the other at 6/s. What is the risk?

**Answer:** **Same-series collisions**, duplicate timestamp/out-of-order errors, or corrupted values because global cannot distinguish sources. A stable `region` label and identity testing are required.

### Exercise 23 — HA Replicas

North runs two Prometheus replicas both producing rates, and Global scrapes both. If each replica carries a distinct `replica` label and Global runs `sum` without deduplication, what happens?

**Answer:** North traffic is **double-counted**. Federation does not automatically deduplicate HA replicas; failover to one logical source or use an HA-dedup backend/query layer.

### Exercise 24 — Evaluation Window vs. Scrape Interval

Regional recording rules evaluate every 15s; Global scrapes federation every 30s. Does Global receive every 15s recording sample?

**Answer:** **No.** Global scrapes **current values** on its 30s schedule and does not fetch full source history.

### Exercise 25 — Newly Enabled Global Federation

Sources hold two months of raw and recorded data. Global enables federation today. Does it immediately see all two months of history?

**Answer:** **No.** `/federate` does not backfill history. Separate storage migration, backfill, or remote storage is needed if required.

### Exercise 26 — Losing One Region

South becomes unreachable while North keeps sending a 2/s error rate. Global error rate drops from 3 to 2 errors/s. Can you conclude the system has fewer errors?

**Answer:** **No.** The data is **partial**; inspect `up{job="federate-regions"}`, KPI presence, and expected regions. The drop may simply reflect South missing from results.

### Exercise 27 — `up=1` Yet KPI Missing

Global scrape of North has `up=1`, yet `region_service:requests:rate2m{region="north"}` is missing. Possible causes?

**Answer:** Regional recording rules lack raw samples yet, rule evaluation failed/lagged, metric name/selector mismatch, stale data, or modified recording rules. `up=1` only proves the scrape endpoint succeeded, not metric coverage.

### Exercise 28 — `honor_timestamps: false`

An operator wants to set it false so global metrics always show the current timestamp. What is the risk?

**Answer:** It replaces the **source sample timestamp** with global scrape time, masking stalled/stale regional rules and corrupting data-freshness checks. Understand the data contract before changing it.

### Exercise 29 — Native Histogram Federation

To federate native histograms in a supported Prometheus version, which scrape setting must you watch?

**Answer:** Set `scrape_native_histograms: true` in the destination scrape config, and verify protocol negotiation/Protobuf, histogram support, and source/version compatibility.

### Exercise 30 — Verifying a Complete Hierarchy

A team reports “Global shows 16 requests/s” after enabling federation. What additional evidence is needed to sign off on the design?

**Answer:** Verify (1) raw metrics reside in regions; (2) recording rules are healthy with proper rate/count/`le`; (3) source `/federate` exposes only selected aggregate series; (4) Global does not ingest raw metrics; (5) `region`/`cluster` labels are accurate without HA double counting; (6) both federation targets are UP and KPI presence is complete; (7) error ratio/p95/mean math is valid; (8) stopping South triggers partial-data signals; (9) resources, retention, alerts, and security are monitored.

## 38. Cross-Region Hierarchical Federation Deployment Checklist

### A. Architecture Selection

- [ ] Need a **global aggregate view** while keeping raw instance/pod-level drill-down in regions.
- [ ] Federation chosen over full remote-write ingestion because requirements cover a specific set of aggregatable KPIs.
- [ ] Understood `/federate` **pulls selected current series**, not historical backfills.
- [ ] Defined 2-tier or 3-tier topology, ownership, and query data sources per tier.
- [ ] Evaluated WAN outage recovery needs and avoided treating federation as replication/backup.
- [ ] Verified global query/retention/HA capacity handles aggregate scale.
- [ ] Avoided mixing federation and remote-write paths into the same labelset without deduplication/ownership.

### B. Recording Rules and Metric Contracts

- [ ] Regional rules compute `rate(Counter[W])` **before `sum`**, preserving required dimensions.
- [ ] Recorded rates are treated as **requests/s**, never wrapped in `rate` again at global.
- [ ] For ratios, numerator and denominator rates are kept separate and **summed before dividing**.
- [ ] For classic histograms, `le` is preserved with identical bucket boundaries and units across regions.
- [ ] Global p95 is computed from **sum(bucket rates)**, never averaging regional p95s.
- [ ] For mean latency, sum and count rates are kept for weighted division.
- [ ] For Gauges, `sum/max/avg` matches semantics; unweighted percentages are never summed.
- [ ] Recorded metric names reflect windows/units consistently across regions.
- [ ] Rule labels `region`/`service`/`code`/`le` follow a reviewed data contract.
- [ ] `pod`, `request_id`, `user_id`, and dynamic raw URLs are excluded from global aggregates.
- [ ] `promtool check rules`, `/api/v1/rules`, and rule evaluation health verified.

### C. Federation Scrape Config

- [ ] `metrics_path: /federate` correct and `params: 'match[]'` has at least one selector.
- [ ] Every `match[]` is an **instant vector selector**, never `sum(rate(...))`.
- [ ] Explicit metric-name allowlists used where possible; `{__name__=~".+"}` avoided.
- [ ] `honor_labels: true` preserves source labels on collision.
- [ ] `honor_timestamps` configured deliberately without “freshening” stale data.
- [ ] Global targets are **regional Prometheus servers**, not original exporters.
- [ ] Source scrape, rule evaluation, and federation scrape intervals meet freshness needs.
- [ ] `scrape_timeout` fits network latency rather than masking broad queries.
- [ ] Federated sample/byte volume, global TSDB head, and resource load remain within budget.
- [ ] Adding a new region includes a change request, target inventory update, labels, and dashboard/rule tests.

### D. Source Identity and HA

- [ ] Each region carries an authentic, consistent `region` between regional TSDB and federation payload.
- [ ] `external_labels` are not confused with local raw metric labels.
- [ ] No two regions write **identical metric name + identical labels** to global.
- [ ] HA replicas are not double-counted globally; failover/dedup is clearly designed.
- [ ] `instance`/`replica`/`region` are never dropped blindly, preventing out-of-order ingestion.
- [ ] Independent expected inventory exists for critical regions/services, not relying solely on discovered targets.

### E. Data Quality, Alerts, and SLOs

- [ ] Global monitors `up{job="federate-regions"}` per target.
- [ ] Dedicated signals track **KPI presence and freshness** for regional recorded series.
- [ ] When a region goes missing, dashboards indicate **partial data** rather than zero-filling and claiming traffic dropped.
- [ ] SLO alerts are paired with data-quality alerts rather than silently suppressed by missing inputs.
- [ ] `scrape_samples_scraped` and `scrape_duration_seconds` of the federation job are monitored.
- [ ] Regional rule evaluation failures and missed iterations are monitored independently.
- [ ] Drill-down dashboards link from global regions to regional Prometheus instances for root-cause analysis.
- [ ] Query windows, staleness/lookback, and evaluation delays are clearly documented for users.
- [ ] If using native histograms, `scrape_native_histograms` and schema support are verified per version.

### F. Security, Operations, and Lab Verification

- [ ] Regional `/federate` endpoints are accessible only to trusted callers, never public without auth.
- [ ] TLS/auth/CA and secrets are securely configured across untrusted networks.
- [ ] Source labels are verified; `honor_labels` is not treated as an authentication mechanism.
- [ ] North, South, and Global TSDB volumes are **independent**.
- [ ] `docker compose config` and `promtool check config/rules` pass.
- [ ] North/South hold raw counters, histogram buckets, and regional recorded metrics.
- [ ] Global holds only selected regional aggregate series, with no raw `demo_checkout_requests_total`.
- [ ] Global rate ≈16/s, error ratio ≈18.75%, queue depth = 8 when data is complete.
- [ ] Global p95 derived from shared `le` buckets, mean from summed sum/count.
- [ ] Stopping South in the **lab** surfaces data-quality signals and recovers cleanly afterward.
- [ ] Never delete or modify production TSDB volumes to fix broken histograms or federation.
- [ ] Runbooks, rollback/config versioning, and post-change regression tests are in place.

## 39. Wrapping Up the Lab, References, and Operational Principles

### Stopping Containers Without Deleting TSDBs

Inside `prometheus-federation-regions-lab`:

```bash
docker compose down
```

This stops and removes containers and the Compose network while **preserving named volumes by default**. If you restart with the same volumes, exporter raw Counters reset because processes restart, while regional/global TSDBs keep prior history; you may observe a reset or gap in queries. That is not necessarily a federation bug.

To start from a clean slate, use a **new lab Compose project and volumes**, or clean up *only volumes verified to belong to the demo project*. **Never** run `docker compose down --volumes` on production or any project holding data you intend to keep.

### Quick Reference Card

| Question | Answer to remember |
| --- | --- |
| What is hierarchical federation? | Global Prometheus scrapes **selected aggregate series** from lower-tier Prometheus servers |
| Source endpoint? | `/federate` |
| Mandatory parameter? | At least one `match[]` instant vector selector |
| Can you pass `sum(rate(...))` in `match[]`? | **No**; requires a recording rule at the source |
| Is there historical backfill? | **No** by default; federation pulls selected current values at scrape intervals |
| `honor_labels`? | Typically set to **`true`** to keep source labels |
| Need a region label? | **Yes**, to distinguish data sources and prevent collisions |
| Global rate? | `sum(regional recorded rates)` |
| Global error ratio? | `sum(error rates)/sum(total rates)` |
| Global p95? | Merge histogram bucket rates sharing `le`, then `histogram_quantile` |
| Can you average regional p95s? | **No** |
| Global mean latency? | Total duration sum rates / total count rates |
| One region drops, global sum falls? | Likely **partial data**; never conclude workload improved |
| Do HA replicas deduplicate automatically? | **No**; requires topology/HA dedup contract |
| Does federation replace remote write? | **No**; direction and goals differ |
| Where to debug raw instance metrics? | On the regional/source Prometheus |

### Official References

- **Prometheus Federation — hierarchical federation, `/federate`, `match[]`, `honor_labels`, and native histograms:** https://prometheus.io/docs/prometheus/latest/federation/
- **Prometheus Configuration — scrape intervals, labels, `metrics_path`, `params`, TLS, relabeling, and external labels:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Recording Rules — `rule_files`, `record`, evaluation intervals, and `promtool`:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus Unit Testing for Rules — writing test cases and expected outputs:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **PromQL Operators — `sum by`, `avg`, vector matching, and aggregation semantics:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL Functions — `rate`, `histogram_quantile`, `timestamp`, and histogram helpers:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus Histograms and Summaries — aggregation, percentiles, and proper weighting:** https://prometheus.io/docs/practices/histograms/
- **Prometheus Alerting Rules — `for` and configuring alert policies:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus HTTP API — `/api/v1/query`, `/api/v1/query_range`, `/api/v1/rules`:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus Storage — TSDB/retention, remote write/read:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Data Model — time series identity from metric name and labels:** https://prometheus.io/docs/concepts/data_model/

The `latest` pages describe capabilities of current releases and may differ from versions deployed in production. Specifically, **native histogram federation/Protobuf negotiation**, mixed-type exposition, rule evaluation flags, and scrape limits vary by version. In real deployments, verify `prometheus --version`, `promtool`, the **actually loaded config**, actual sample counts, and logs rather than copying a modern snippet into an older binary.

### Final Decision Table for Cross-Region Architecture

| Real requirement | Approach to consider |
| --- | --- |
| Global needs only aggregatable KPIs; regions need detail | Hierarchical federation with regional recording rules |
| Need all raw series in a central backend long-term | Remote write to a backend meeting retention/HA/tenant controls |
| Need flexible queries across many stores/HA replicas | Query layer/backend with query federation & dedup |
| Regions must alert locally even during WAN outages | Full regional servers/rulers keeping critical alerts local |
| Need properly weighted global p95 | Export compatible bucket rates/histograms, never p95-only |
| Need historical backfill after outages | Dedicated backfill/long-term storage workflow; do not rely on `/federate` |
| Regions hold sensitive data | Limit exported metrics, enforce network ACLs/auth/TLS and label policies |
| Global data may miss a region | Data-quality alerts + inventory/expected region coverage |

**Conclusion:** **Hierarchical federation for cross-region aggregated metrics** lets each regional Prometheus **scrape and retain detailed data**, precompute statistically valid metrics via **recording rules**, and allow the global Prometheus to **pull only the aggregated series** over `/federate` using `match[]` and `honor_labels: true`. This design cuts cardinality and cross-region bandwidth while preserving local drill-down. Making global numbers trustworthy requires a **consistent `region/service/code/le` label contract**, computing `rate` on Counters before `sum`, weighting error ratios and means properly, merging histogram buckets before computing percentiles, and avoiding double-counting HA replicas. Federation **does not backfill history, does not deduplicate automatically, and does not turn missing regional data into valid zeros**. To operate safely, monitor the entire chain—**regional scrape → regional rules → `/federate` → global scrape → PromQL/SLOs**—secure every federation endpoint, and surface **partial data** explicitly whenever a region drops out of the global result.
