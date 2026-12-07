# History, Scrape Cadence, and Multi-Tier Latency Limitations

## 1. Scenario: Global Prometheus Sees the Metric, Yet Graphs Lose Detail

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics from exporters, handles service discovery and relabeling, stores them in TSDB, evaluates PromQL and recording/alerting rules, and connects to Grafana. A large infrastructure may run **per-cluster Prometheus**, **regional Prometheus**, and a **global Prometheus**.

Suppose a payments app exposes a Counter scraped by the cluster Prometheus every 15 seconds; regional Prometheus pulls via `/federate` every 60 seconds; and global Prometheus federates from regional every 120 seconds. On global Grafana:

- **Short 15–30 second spikes can vanish** because upper tiers never see every sample.
- **Latest data can lag by several minutes** even when all federation targets show `UP`.
- **History prior to creating the federation job does not appear automatically**, even though cluster Prometheus retains 30 days of data.
- Counter resets, disappearing series, and `replica`/`cluster` labels can easily be misinterpreted.
- A long-term panel may render a smooth line that **misrepresents source resolution**.

This is about more than picking `scrape_interval`. This lesson builds a clear model of **historical limits, sampling/cadence, timestamps, lookback/staleness, multi-tier latency, and SLO design**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain what Federation is and why `/federate` is **not** a historical backfill endpoint.
2. Calculate sampling opportunities across tiers from each hop's scrape interval.
3. Estimate **data age** under normal operation and during outages.
4. Distinguish **source timestamp**, **federation scrape time**, **query evaluation time**, and **in-metric event time**.
5. Recognize information lost to downsampling, especially Counter resets, spikes, and histogram buckets.
6. Configure `match[]`, `honor_labels`, and `honor_timestamps` to preserve series identity across tiers.
7. Use PromQL and scrape self-metrics to monitor freshness, gaps, and federation errors.
8. Decide where to evaluate recording/alerting rules and where to retain granular data.
9. Compare Federation against Remote Write, Remote Read, or multi-backend global querying.
10. Practice read-only labs, incident analyses, and pre-rollout checklists.

## 2. Federation Is a Pull Flow from One Prometheus to Another

Prometheus supports **Federation** by letting Prometheus B scrape **Prometheus A's `/federate` endpoint**, selecting a set of series emitted by A. This is a **scheduled pull model**, not a bulk historical transfer upon connecting.

```mermaid
flowchart LR
    E["Exporters /metrics"] -->|"Scrape 15s"| L["Leaf Prometheus<br/>local TSDB"]
    L -->|"/federate<br/>parent scrape 60s"| R["Regional Prometheus<br/>separate TSDB"]
    R -->|"/federate<br/>global scrape 120s"| G["Global Prometheus<br/>separate TSDB"]
    G --> A["Grafana / global alerts"]
    L --> D["Local troubleshooting<br/>15s data"]
```

**Core limitation:** at every hop, the upper tier sees only **values currently matching instant vector selectors** at the moment it scrapes the lower tier. Samples occurring between two federation scrapes may never propagate upward.

### Federation Has Two Common Patterns

| Pattern | Flow | Goal |
| --- | --- | --- |
| **Hierarchical federation** | Cluster → regional → global | Higher tiers store aggregated series to save cost |
| **Cross-service federation** | Service A Prometheus → Service B Prometheus | One system gains selected metrics from another system for queries/alerts |

Both share one trait: **they pull only the selected current set**; neither copies full history or replays every source sample. See the [official Federation documentation](https://prometheus.io/docs/prometheus/latest/federation/).

## 3. Differences Among Federation, Remote Write, Remote Read, and Centralized Querying

| Mechanism | Who initiates? | Payload transferred | Transfers prior history automatically? | Characteristics |
| --- | --- | --- | --- | --- |
| Federation `/federate` | **Destination** Prometheus pulls | Current values of selected series | **No** | Can cut cardinality via source recording rules |
| Remote Write | **Source** Prometheus pushes | Newly ingested samples via queue/WAL | Does not backfill old TSDB blocks | Streams into remote backend with retries |
| Remote Read | Query-capable Prometheus queries remote store | Data for queried time ranges | Reads history **if remote store holds it** | Does not populate local TSDB permanently |
| Global query layer | Query frontend merges multiple backends | Query/range results from stores | Reads history **still retained** on each store | Depends on backend, dedup, and query federation |

**Misconception:** running Federation at a 15-minute interval and believing the global backend holds 30 days of 15-second detail. It retains **30 days of federated samples**, never reconstructing skipped samples.

### Architecture Selection Rules

- Need a **global service-level overview**: Federation of **recorded aggregates** is a strong candidate.
- Need **Pod/instance-level queries across clusters**: consider a global query layer or a backend storing granular samples.
- Need to **replicate nearly every sample as generated**: evaluate Remote Write with adequate capacity and data-loss policies.
- Need **historical backfill**: use dedicated historical migration tools/processes, never `/federate` as a `query_range`.

## 4. What Does `/federate` Return and Not Return?

`/federate` returns **current values** of source series matching at least one `match[]` parameter. Each `match[]` must be an **instant vector selector**, such as:

```text
up
{job="api"}
{__name__=~"service:.*"}
http_requests_total{environment="production"}
```

Multiple `match[]` selectors combine via **union**. Selectors need not be disjoint; a series matching multiple selectors still belongs to the selected set.

**Not valid inputs:**

```promql
rate(http_requests_total[5m])        # function expression, not a selector
sum by (service) (up)                # aggregation, not a selector
http_requests_total[7d]              # range vector, not an instant selector
```

To federate **the result of an expression**, compute it first with a **recording rule** at the source, then have `match[]` select that recorded metric name.

### Example URL

```bash
# Use URL and credentials authorized for read access in your environment.
curl -fsSG 'http://leaf-prometheus:9090/federate' \
  --data-urlencode 'match[]={job="api"}' \
  --data-urlencode 'match[]={__name__=~"service:.*"}'
```

`curl` illustrates syntax only. A large source can return huge payloads consuming CPU/RAM/network; **never test `{__name__=~".+"}` across production**.

## 5. Configuring Hop One: Cluster Prometheus to Regional Prometheus

On a **regional Prometheus** running in **server mode**:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: federate-clusters
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
        - 'up{job="api"}'
    static_configs:
      - targets:
          - prom-cluster-a.monitoring.svc:9090
          - prom-cluster-b.monitoring.svc:9090
        labels:
          federation_source: regional-input
```

**Explanation:**

| Field | Role |
| --- | --- |
| `metrics_path: /federate` | Reads the federation endpoint instead of scraping the source's `/metrics` |
| `params."match[]"` | Selects only instant vectors permitted upward |
| `honor_labels: true` | Keeps original `job/instance` labels on collision with regional target labels |
| `honor_timestamps: true` | Respects sample timestamps emitted by the source |
| `scrape_interval: 60s` | Regional tier pulls a snapshot roughly every 60 seconds |
| `scrape_timeout: 20s` | Per-scrape deadline; must not exceed interval |
| `federation_source` | Secondary target label, added only if it does not corrupt identity |

**Note:** With `honor_labels: true`, if a source sample already carries `federation_source`, the target label with the same name **does not overwrite the sample label**. Before relying on it to audit sources, inspect actual output labels. Maintain stable `cluster` labels on **source series or external labels**, rather than expecting `job=federate-clusters` to replace source `job=api`.

### No Guarantee of “Reading Every Point” at a 60s Interval

If the source scrapes a Counter every 15s, roughly 4 points appear per minute, yet regional federation stores only **one** of those points. There is no built-in mechanism asking the source for the 4 intermediate historical samples between scrapes.

## 6. Configuring Hop Two: Regional to Global

On **global Prometheus**:

```yaml
scrape_configs:
  - job_name: federate-region
    scrape_interval: 120s
    scrape_timeout: 30s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets:
          - prom-regional-1.monitoring.svc:9090
```

From global's perspective, **regional is just another source Prometheus**. Looking solely at metric names and labels, global cannot tell whether a metric at regional was:

- scraped directly from an exporter,
- computed by a regional recording rule, or
- federated to regional from a cluster.

That is why **metric naming conventions, cluster labels, and provenance documentation** matter deeply across multi-tier setups.

### Why Does Global Select Only `service:.*`?

At higher tiers, goals are service/region dashboards and alerting, not raw Pod-level detail. Passing raw `{job="api"}` through all three tiers drives cardinality near leaf levels, **negating the benefits of hierarchical federation**.

## 7. `honor_labels`: Preserving Source Identity Across Tiers

A leaf series:

```text
http_requests_total{
  job="api",
  instance="10.0.1.5:8080",
  cluster="cluster-a",
  service="orders"
}
```

On regional, the federation target carries `job="federate-clusters"` and `instance="prom-cluster-a:9090"`. With **`honor_labels: false`**, scrape target labels win and source labels move to `exported_job`/`exported_instance`. Then:

- Global filters `{job="api"}` fail to match as expected.
- Two leaf instances may merge improperly if remaining labels do not separate them.
- Runbooks may confuse API failures with federation link errors.

Hence official guidance recommends **`honor_labels: true`** for federation.

**However, `honor_labels` does not guarantee disjoint labelsets across two sources.** Two leaf Prometheus servers sharing `job/instance/service` without `cluster` will still collide when scraped by the same parent. Design unique source labels explicitly.

## 8. Source and Upper-Tier `external_labels`: Understanding “External Labels”

Example on **leaf Prometheus**:

```yaml
global:
  external_labels:
    cluster: prod-a
    region: hcm
```

When Prometheus communicates with external systems—including Federation—`external_labels` are added to series lacking those label names.

### Rules to Avoid Confusion

1. `external_labels` are not necessarily present on every sample in local leaf queries.
2. When serving Federation, the leaf attaches those external labels to emitted series.
3. The parent's `external_labels` apply **when the parent communicates outward**, rather than rewriting newly scraped TSDB labels locally.
4. If a sample already has `cluster`, the external label `cluster` does not overwrite it.

**Do not treat `honor_labels: true` and `external_labels` as two names for the same feature.** One resolves label collisions on scrape; the other appends labels during external communication when absent.

## 9. `honor_timestamps`: Preserving Original Observation Times

In federation, `/federate` emits samples carrying **source sample timestamps**. Per Prometheus config docs, `honor_timestamps` defaults to `true`:

```yaml
honor_timestamps: true
```

When enabled, the parent records the timestamp emitted by the source rather than stamping the metric with the parent's scrape time.

### Example

```text
12:00:00  Leaf scrapes exporter: metric=10 @12:00:00
12:00:47  Regional scrapes /federate
12:00:47  Regional receives metric=10, keeping original timestamp 12:00:00
12:01:02  Global scrapes regional /federate
12:01:02  Global can preserve metric=10 @12:00:00
```

As a result:

```promql
time() - timestamp(service:http_requests:rate5m)
```

reflects **the age of the sample recorded at the source** across multiple tiers (provided timestamps are honored at every hop).

### Disabling `honor_timestamps` Has Serious Consequences

```yaml
honor_timestamps: false
```

Regional/global stamps samples with the **federation scrape time**, making stale samples look **fresher**. This leads to:

- inaccurate freshness metrics;
- altered Counter/reset and `rate` semantics under parent sampling;
- artificially “smoothed” data gaps;
- harder tracing from global alerts back to raw leaf data.

**Never disable timestamp preservation just to silence a stale-data dashboard.** Fix the root scrape/lag issue; if restamping deliberately, document the contract and verify outputs.

## 10. Distinguishing Four Types of Time

| Time type | Example | Purpose |
| --- | --- | --- |
| **Business event time** | A payment failed at 11:59:59 | Lives in event metrics/logs if instrumented |
| **Leaf sample timestamp** | Metric scraped at 12:00:00 | Time-series sample timestamp |
| **Federation scrape time** | Regional read at 12:00:47 | When the upstream HTTP request happened |
| **Query evaluation time** | Grafana query at 12:01:10 | Evaluation timestamp used by PromQL `time()` |

**Never equate event time with sample timestamp.** A Counter incremented by events moves between scrapes; the sample timestamp is when Prometheus observed the Counter, unless an exporter emits explicit timestamps.

In a standard timestamp-preserving federation chain:

\[
\mathrm{age}_{\mathrm{sample}}(t)=
t_{\mathrm{query}}-t_{\mathrm{sample\ origin}}.
\]

This age includes wait time from leaf to parent/global, yet **does not isolate** per-hop HTTP latency. You also need federation scrape metrics to tell which hop slowed down.

## 11. History Limit #1: `/federate` Does Not Backfill Automatically

Suppose the leaf retains **30 days** of history. Regional configures federation today:

```text
Leaf TSDB:      [30 days ago ------------------------- today]
Regional TSDB:                                        [starts...]
                                                          ^
                                               new federation job starts
```

Regional **does not inherit the 30 days of older samples**. It begins storing current samples fetched on each `/federate` scrape, building history solely from **completed federation scrapes**.

### Why?

`/federate` evaluates **instant vector selectors** at current time, not `query_range` with `start/end/step`. Each scrape does not stream past samples of a series.

### Two Conclusions to Keep Separate

- **Long leaf retention** does not automatically populate parent history.
- **Long parent retention** preserves only samples the parent actually ingested; it does not recover previously skipped points.

To transfer older history, use a dedicated **backfill/migration/query aggregation mechanism** with verified labels, timestamps, and compatibility; never pass `start=...` to `/federate` expecting `query_range` behavior.

## 12. History Limit #2: Each Hop Has Independent Retention

A hypothetical topology:

| Tier | Source scrape | Local retention | Expected granularity |
| --- | --- | --- | --- |
| Leaf | 15s from exporter | 7 days | Pod/instance-level |
| Regional | 60s from leaf | 30 days | Recorded service-level or selected raw |
| Global | 120s from regional | 180 days | Region/service-level |

### Question: Does Global Hold 180 Days of 15s Granular Data?

**No.** Global holds up to 180 days of **points ingested at its 120s federation cadence**, and even fewer if outages dropped scrapes. Intermediate 15s points skipped along the path never enter the global TSDB.

### What If Leaf Retention Is Shorter Than Regional?

A 7-day leaf retention does not delete data **already federated and stored on regional**. Regional keeps its sampled/aggregated points for 30 days. However, regional cannot retrieve missing intervals from the leaf once the leaf expires them.

**Retention is storage depth; scrape/federation interval is sampling resolution.** Neither axis substitutes for the other.

## 13. Cadence Limit: Skipped Points Cannot Be “Read Back Later”

Given a simple metric whose source value changes every 15 seconds:

| Leaf timestamp | Value |
| --- | ---: |
| 12:00:00 | 10 |
| 12:00:15 | 15 |
| 12:00:30 | **100** (spike) |
| 12:00:45 | 14 |
| 12:01:00 | 16 |

If regional scrapes only at **12:00:05** and **12:01:05**, it receives **10** and then **16**. The **100** point at 12:00:30 **is never transferred**. Global scraping regional cannot reconstruct that lost spike.

### Sampling vs. Aggregation

- **Sampling:** picking discrete snapshots in time; can miss peaks and troughs.
- **Aggregation:** computing meaningful summaries over a window or series set, e.g., `max_over_time`, `sum by`, `increase`.
- **Recording rule:** storing scheduled aggregation outputs at the source before federation.

To capture brief spikes, record **window max/min** or histogram/counter summaries on the leaf rather than expecting global to infer them from sparse snapshots.

## 14. Sampling Opportunity Formula Across Multiple Tiers

Assuming each tier grabs the latest snapshot at roughly regular intervals:

- `I_0`: leaf scraping exporter.
- `I_1`: regional scraping leaf.
- `I_2`: global scraping regional.

Over observation duration `T`, the **number of global scrape opportunities** is approximately:

\[
N_{\mathrm{global\ scrapes}}\approx \frac{T}{I_2}.
\]

Yet the count of **new samples with distinct timestamps** actually ingested by global can be **even lower** if regional had no new sample, source timestamps stayed unchanged, targets went down, or samples were filtered out.

### One-Hour Example

```text
I0 = 15s  -> ~240 leaf scrapes per hour
I1 = 60s  -> ~60 regional scrapes per hour
I2 = 120s -> ~30 global scrapes per hour
```

Global gets roughly **30 snapshot opportunities per hour**, not 240. **Never assume exactly 30 unique samples**: phase offsets, missed scrapes, duplicates, stale lookback, and recording rule intervals all affect the actual count.

### Opportunity Ratio Across Two Tiers

If every hop succeeds and source values update frequently enough, global's sampling opportunity relative to the leaf is roughly:

\[
\frac{I_0}{I_2}=\frac{15}{120}=12.5\%.
\]

**12.5% is merely an opportunity ratio in a uniform model**, not a fidelity score and not “87.5% of business value is guaranteed lost.” A steadily growing Counter can still yield decent overall rates, while a 10-second spike can vanish completely.

## 15. Multi-Tier Sample Timestamps Can Be Uneven

Suppose regional scrapes leaf out of phase with leaf scrapes:

```text
Leaf samples:     00s    15s    30s    45s    60s    75s
Regional scrape:    05s                52s           81s
Regional gets:    @00s               @45s          @75s
```

Spacing between regional samples becomes **45s, then 30s**, even without jitter—and worse if scrapes drift. When original timestamps are preserved, regional queries reflect **actual timestamp spacing of fetched source samples**.

### Impact on PromQL

1. `rate(metric[1m])` requires **at least two eligible points in the window**; otherwise it returns empty.
2. `increase` over sparse Counter points depends on interpolation/extrapolation and whether resets were observed.
3. `irate` uses the **last two points** and turns volatile across interval jitter or federation gaps.
4. `avg_over_time` averages **by sample count**, not always an exact time-weighted integral.
5. `histogram_quantile` needs complete, consistent bucket/histogram samples at each evaluation step.

Setting a dashboard `step=15s` **does not synthesize 15s raw samples** on the parent. It merely evaluates the query more frequently over existing sparse points, often repeating the same older value across steps via lookback.

## 16. Multi-Tier Latency Model: Cumulative Sampling Delays

Consider a metric value changing immediately after the leaf just scraped. For that change to be recorded on global, it may wait for:

1. The next **leaf exporter scrape**.
2. The next **regional `/federate` scrape**.
3. The next **global regional `/federate` scrape**.
4. Scrape, processing, and TSDB ingestion time until queries can read it.

Assuming all three schedules succeed with negligible internal queuing, a **simple upper-bound model for schedule-induced wait** is:

\[
L_{\mathrm{schedule}} \lesssim I_0+I_1+I_2.
\]

This is **not a Prometheus SLA guarantee**: timeouts, retries, missing labels, ingestion errors, missed scrapes, stale sources, or network partitions create much longer delays or permanent gaps.

### Example

```text
Leaf scrape interval     I0 = 15s
Regional federation      I1 = 60s
Global federation        I2 = 120s
-----------------------------------
Total schedule wait         ≈ 195s = 3 minutes 15 seconds
```

Under a model of **uniform random arrivals and independent phases**, rough expected schedule wait is:

\[
E[L_{\mathrm{schedule}}]\approx
\frac{I_0+I_1+I_2}{2}=97.5\ \mathrm{s}.
\]

**Never use 97.5s as a real p50/p95 SLA**: scrape schedules often have fixed phases that align or drift together, and processing/failure times are not uniformly distributed.

## 17. Detailed Timeline: A Change at 12:00 May Not Appear Right Away

Suppose schedules align as:

| Event | Timestamp | Visible value |
| --- | --- | --- |
| Payment failures start | 12:00:01 | App Counter starts rising |
| Leaf scrape | 12:00:15 | Leaf reads new Counter, sample @12:00:15 |
| Regional federate | 12:01:00 | Regional pulls sample @12:00:15 |
| Global federate | 12:02:00 | Global pulls sample @12:00:15 |
| Global Grafana query | 12:02:10 | Reads point @12:00:15 |

Querying at 12:02:10:

```promql
time() - timestamp(http_requests_total{service="payments"})
```

returns **115 seconds** — sample age from 12:00:15 to 12:02:10. Because the business failure started at 12:00:01, **event-to-visible** latency is ~129 seconds here, slightly larger than sample age.

### Why Separate These Two Latencies?

- **Sample age** answers “when was this metric point observed?”
- **Event-to-query delay** also includes app metric update lag and waiting for the leaf scrape.
- **Federation transport delay** measures from when a sample existed at the source until the destination sees it.

If you rely solely on `time()-timestamp` when a new series takes minutes to show up, you may miss issues in **discovery or exporters**. Pair it with link/scrape health and independent telemetry.

## 18. Latency Is Not Simply “Sum of Fixed Per-Hop Intervals”

The `I_0+I_1+I_2` model helps **size expected freshness**, yet has many exceptions:

- When schedules **align closely**, a sample crosses two hops very fast.
- With bad phase alignment, every hop waits nearly a full interval.
- When regional retains the same timestamp, repeated global scrapes **create no new samples**.
- When one scrape times out or fails, you wait another **full cycle**, adding one or more intervals.
- When a source returns 429/503 or TSDB queries stall, the parent aborts the request.
- In Grafana, query intervals and panel refresh add **user-observed delay**.

### More Complete Operational Model

\[
L_{\mathrm{end\!-\!to\!-\!end}}
\approx L_{\mathrm{producer}}+
\sum_i(L_{\mathrm{wait},i}+L_{\mathrm{scrape},i}+L_{\mathrm{ingest},i})
+L_{\mathrm{query/refresh}}.
\]

**Do not use this formula to promise a hard bound:** a single sustained target outage makes `L` unbounded for missing upper-tier samples. Use it to pinpoint **what to instrument and which components sit outside scrape intervals**.

## 19. Choosing Cadences: What Intervals Fit Each Tier?

A reference design:

| Tier | Example scrape interval | Purpose |
| --- | --- | --- |
| Leaf → exporter | 15s | Fast diagnostics, local alerts, granular latency/CPU |
| Regional → leaf | 30–60s | Service-level rollups, regional dashboards |
| Global → regional | 60–120s | Global overview, trends, capacity, and suitable business SLOs |

**There is no mandatory “15/60/120” standard.** Choose based on detection latency needs, metric semantics, query volume, target counts, `/federate` payload sizes, and CPU/network budgets.

### Minimum Resolution Check

If a global alert must detect an issue within **60 seconds**, a topology with `I_2=120s` already fails that requirement even if regional and leaf run instantaneously. Pick one of:

- run the alert on **leaf/regional** closer to the source;
- shorten federation cadence if budgets allow;
- route near-real-time data via a backend/remote write meeting the SLO;
- use a dedicated alerting pipeline not bound to multi-hop polling.

## 20. Scrape Interval Is Not Dashboard Query Step

Three common knobs:

- **`scrape_interval`:** how often Prometheus polls a target.
- **`evaluation_interval`:** how often Prometheus evaluates recording/alerting rules.
- **`query_range.step`:** how closely spaced timestamps Grafana/HTTP API requests engine evaluation for.

Example:

```text
Leaf: scrape 15s, rule evaluation 30s
Regional: federation scrape 60s
Global: federation scrape 120s
Grafana: query_range step 10s
```

Grafana displays hundreds of evaluation timestamps spaced 10s apart, **yet global source points still arrive only every ~120s**. The instant selector inside `query_range` repeatedly picks the **most recent sample**, making the graph look “smooth” despite having no fresh data.

### Count Distinct Points Instead of Trusting Chart Smoothness

```promql
count_over_time(service:http_requests:rate5m[1h])
```

When sample timestamps are preserved without duplicates, the point count over 1 hour approximates how many distinct samples global **actually ingested**. **Never assume exactly 30**, because missed scrapes, slow sources, empty vectors, and window boundaries cause variance.

## 21. Counter Rates Can Skew When Intermediate Samples Are Skipped

A Counter scraped at the leaf:

| Timestamp | Counter | Interpretation |
| --- | ---: | --- |
| 12:00:00 | 1000 | Normal |
| 12:00:15 | 1050 | +50 |
| 12:00:30 | 3 | Replica restart, Counter reset |
| 12:00:45 | 30 | Rising after restart |
| 12:01:00 | 80 | Continues rising |

The leaf evaluates `rate(http_requests_total[5m])` and **observes the reset** because it holds samples before and after.

If regional pulls only **12:00:00=1000** and **12:01:00=80**, intermediate points are gone. `rate` detects the drop as a reset and estimates growth between the two points, yet it **misses increments before the reset** and cannot tell whether one or multiple resets occurred.

### Worse Case: Masked Reset

```text
12:00:00  Counter = 1000
12:00:30  Restart -> Counter = 0
12:01:00  Counter = 1200
```

If regional sees only `1000 → 1200`, **the reset is completely hidden** and `rate` severely undercounts real events.

**Conclusion:** Snapshot-based federation degrades raw Counter rate accuracy whenever resets or bursts occur between scrapes. Compute `rate` **close to the source** and federate pre-recorded rates, or ship full raw samples via another mechanism if exact fidelity is needed.

## 22. Leaf Recording Rules Cut Load Without Removing Sampling Limits

On **leaf Prometheus**, create key recording rules:

```yaml
groups:
  - name: api-sli-local
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
```

Regional federation selects only:

```yaml
params:
  "match[]":
    - '{__name__=~"service:http_requests.*:rate5m"}'
```

**Benefit:** The leaf executes heavy calculations on dense raw samples and sends compact service-level series upward. Regional avoids scanning every instance/route raw Counter to draw service charts.

### Remaining Limitations

- Recording metrics update **only on the 30s group interval**.
- A 60s regional scrape still **skips half the recorded rate points**.
- Global scraping regional every 120s skips even more intermediate points.
- A brief input spike is already smoothed by `rate[5m]` prior to federation.

**Pre-aggregation changes what information survives; it does not turn Federation into streaming or historical replay.**

## 23. Preserving Ratio Semantics: Numerator and Denominator

If a leaf records only **per-service 5xx ratio**, global cannot average ratios across services with unequal traffic to get an accurate regional error ratio.

A sounder design federates both:

```promql
service:http_requests:rate5m
service:http_requests_5xx:rate5m
```

Then at regional/global:

```promql
sum by (region) (
  service:http_requests_5xx:rate5m
)
/
sum by (region) (
  service:http_requests:rate5m
)
```

**Note:** `region` must exist on the series via proper source and federation labels. When clusters report with uneven freshness, the regional ratio is an **estimate across federated sampled rates**, not an exact synchronous ratio over every request in an identical interval.

### Avoid This

```promql
# WRONG when service traffic volumes differ
avg by (region) (service:http_5xx_ratio:rate5m)
```

**Rule:** store additive components (numerator and denominator) and divide at the higher tier while keeping time skew bounded.

## 24. Histograms and p95: Never Average Quantiles

Classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

On the leaf, record **properly scoped bucket rates keeping `le`**:

```yaml
groups:
  - name: latency-buckets
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, service, le) (
            rate(http_request_duration_seconds_bucket{job="api"}[5m])
          )
```

On global:

```promql
histogram_quantile(
  0.95,
  sum by (region, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

**You cannot average per-service p95s** to get global p95, nor drop `le` before calling `histogram_quantile`. For native histograms, `sum(rate(native_histogram[5m]))` differs by sample type; when federating, current Prometheus requires **`scrape_native_histograms: true`** on the scraping parent to receive native histogram Protobuf payloads—verify version and protocol support.

### Timestamp Alignment Across Buckets

If all bucket series on a single source are recorded at one evaluation timestamp, a federation response carries them at that shared timestamp. However, if regions skew by minutes, a global query can sum **histogram rates from different source timestamps**, yielding an inconsistent “current global p95.” Strict SLOs require timestamp alignment, completeness checks, and an appropriate query backend.

## 25. Spiky Gauges and Resetting Counters — Choose Matching Aggregations

| Metric | If federating current value only | Better way to preserve signal |
| --- | --- | --- |
| CPU usage gauge | 10s spike can vanish | Record `max_over_time`/quantile over window at leaf |
| Memory working set gauge | Looks flat despite brief peaks | Record window max; alert locally if needed |
| HTTP Counter | Missed samples/resets between scrapes | Record `rate`/`increase` close to the source |
| Histogram buckets | Sparse snapshots; misaligned global p95 | Record aggregated bucket rates keeping `le` |
| `up` | Rapid leaf target flaps can be missed | Multi-tier meta-monitoring |
| Recorded ratio | Keeps value yet loses traffic weights | Record numerator and denominator for roll-ups |

**No single recording pattern fits all goals.** Use Counter rates for throughput, histograms for latency distributions, window max for spikes, and size intervals to SLO needs.

## 26. Staleness: A Disappearing Metric Differs from a Down Federation Target

Prometheus must distinguish two distinct issues:

1. **Source metric stopped being emitted** (app stopped or measurement dropped).
2. **Federation link failed** (parent cannot scrape `/federate`).

They are **not synonymous**. A `/federate` link can return HTTP 200 while omitting a series that went stale on the leaf; conversely, a link can have `up=0` while historical series remain in the parent TSDB.

### Under Instant Vector Selectors

PromQL at time `t` selects the most recent sample prior to `t` within the **lookback period**—roughly **5 minutes** by default—unless a staleness marker terminates it earlier. Once a staleness marker is written, instant selectors skip the series afterward.

### Original Timestamps Through Federation Need Special Care

Because `/federate` emits **explicit timestamps**, staleness behavior on the parent can **differ** from normal scrapes stamped at scrape time. Do not assume missing series vanish identically across all versions and configs.

Specifically check `track_timestamps_staleness` (see section 28) and distinguish:

- metric omitted from response;
- entire federation target failing;
- source repeatedly emitting the **exact same stale timestamp**.

## 27. Default 5-Minute Lookback: Why Charts Show “Ghost Values”

Suppose global stored its final sample:

```text
12:00:00  metric=42 @12:00:00
12:01:00  global query => may still return 42
12:03:00  global query => may still return 42
12:06:00  global query => no fresh-enough sample (if nothing new arrived)
```

With a ~5-minute lookback, instant selectors keep returning the stale value across that window unless a stale marker hides it.

### Trap

```promql
service:http_requests:rate5m > 0
```

A service can **still appear to serve traffic** for several minutes after stopping updates. If Grafana connects lines across gaps, operators may miss degrading freshness.

### Essential Companion Query

```promql
time() - timestamp(service:http_requests:rate5m)
```

Check sample age, **not just sample value**. Because this expression also goes empty once the series leaves lookback, pair it with explicit **absence** and federation job health monitoring.

### Never Stretch Lookback to “Fix” Missing Data

Increasing `--query.lookback-delta` keeps stale data alive longer in instant queries and makes dead services look healthy. It **is not** a freshness improvement or backfill tool.

## 28. `track_timestamps_staleness`: Key Option for Federation

Current `scrape_config` docs define:

```yaml
track_timestamps_staleness: true
```

Per official documentation, when enabled, Prometheus tracks staleness for **metrics with explicit timestamps** and inserts stale markers when a metric disappears from the response or the target goes down. The documented default is `false`.

### A Federation Job Explicitly Tracking Missing Series

```yaml
scrape_configs:
  - job_name: federate-services
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    track_timestamps_staleness: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["prom-leaf:9090"]
```

### What Does This Solve?

If a metric **vanishes from the response** or the **federation target fails**, tracked series are marked stale per design rather than lingering as current values for the remainder of the lookback window.

### What Does This NOT Solve?

If the endpoint keeps returning **a sample with the same old timestamp** on new scrapes (because the source metric never refreshed), that series **still appears in the payload**. Staleness tracking never replaces checking freshness via `time()-timestamp`.

**Test behavior against your exact Prometheus version and workload** before rolling out; do not flip it on as a “magic fix” for all gaps.

## 29. Link `up` vs. Application `up`

When global scrapes regional:

- Global generates `up` for the **federation target** from global's own scrape loop.
- Regional may export via `/federate` the `up` series of **applications or leaf targets**.

With `honor_labels: true`, source `up` series preserve source `job`/`instance`, whereas the federation link's `up` carries `job=federate-region` and `instance=prom-regional-1:9090`.

### Two Different Questions

```promql
# On global: can Global -> Regional scrape cleanly?
up{job="federate-region"}

# On global: did the leaf scrape the app successfully at the source?
up{job="api",cluster="prod-a"}
```

**Link `UP=1` does not mean every app is `UP=1`.** Furthermore, federated app `up` series are **delayed** by multi-tier cadences even when the latest link scrape succeeded.

### If Global Does Not Federate App `up`

Querying app `up` returns **empty** because `match[]` excluded it. That is a topology choice, not proof the app is down. Higher tiers can record and federate **health summaries**, backed by independent meta-monitoring of each link.

## 30. Freshness via PromQL: Measuring What Matters

A panel on **global**:

```promql
# Age of present sample, in seconds.
time() - timestamp(service:http_requests:rate5m)
```

Monitoring age by cluster:

```promql
max by (cluster) (
  time() - timestamp(service:http_requests:rate5m)
)
```

Checking **currently visible series coverage**:

```promql
count by (cluster) (service:http_requests:rate5m)
```

And the federation link:

```promql
up{job=~"federate-.*"}
```

### Two Traps

1. `max by(cluster)` evaluates only over **series present in the instant vector**. If a cluster's series disappeared completely, it drops out of `max`. Always pair with expected target/series inventory and absence alerts.
2. `time()-timestamp(...)` does not measure **event age** or pure HTTP transport latency; it measures the age of the sample selected at evaluation time.

If requirements say “global data no older than 2 minutes,” you cannot configure three tiers with `scrape_interval=120s` and assume compliance. Benchmark end-to-end including leaf scrapes and user refresh.

## 31. Recording Rule Freshness Can Help, Yet Requires Tracking Two Cadences

If the leaf writes:

```yaml
groups:
  - name: service-rate
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

then even when the source scrapes Counters every 15s, recorded outputs only get **fresh points every ~30s**. Regional federating every 60s and global every 120s widen the lag further.

### Why Does Recording Input Also Add Apparent Lag?

`rate(...[5m])` smooths Counters over a **5-minute window**, so the value recorded at 12:00 does not represent requests **solely at 12:00**; it estimates rate from samples across that trailing window.

Keep three concepts distinct:

- **Computation window**: 5 minutes of source data.
- **Recording evaluation cadence**: 30 seconds.
- **Federation scrape cadence**: 60 or 120 seconds.

Do not add the **5-minute rate window** to transport latency as if every rate waits 5 minutes after an event to emit anything; with prior history available, `rate` evaluates at the next rule tick. Still, smoothing means sudden spikes take time to fully register in the rate.

## 32. Alerting via Global Federation: Place Alerts by Required Response Time

A paging alert for 30-second CPU throttling may specify:

```text
Detect within at most 60s of incident start
```

With **60s regional + 120s global** federation, polling schedules alone exceed 60s before even counting leaf scrapes or rule evaluation. Move **time-critical alerting rules down to the leaf** or wherever data is sufficiently fresh.

### Alert Placement Guidelines

| Alert type | Usually best tier | Why |
| --- | --- | --- |
| Target down, sudden app errors | **Leaf** | Granular visibility and low latency |
| Fast SLO burn rate | Leaf / near-real-time query backend | Avoids multi-hop polling lag |
| Region losing multiple services | Regional | Aggregates across clusters while staying close |
| Fleet-wide capacity trends | Global | Second-level reaction not needed |
| Monthly traffic trends | Global/reporting | Long-term coverage matters more than 15s raw points |
| Federation link failure | **Parent monitoring link** + external | Independent of federated app metrics |

### Sample Freshness Alert (Customize Before Use)

```yaml
groups:
  - name: global-federation-freshness
    interval: 30s
    rules:
      - alert: GlobalFederatedSampleTooOld
        expr: |
          max by (cluster) (
            time() - timestamp(service:http_requests:rate5m)
          ) > 240
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Cluster federation data older than 4 minutes"

      - alert: GlobalFederationLinkDown
        expr: |
          up{job="federate-region"} == 0
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Cannot scrape regional /federate"
```

**This is not copy-paste production config.** `max` misses a cluster that disappeared completely; missing-cluster and expected-inventory checks must be separate. Nor does a 240s threshold fit every interval. Add independent meta-monitoring in case global Prometheus itself goes down.

## 33. Detecting “No Data” Using Expected Inventory, Not Guessing with `absent()`

`absent(service:http_requests:rate5m)` helps when **the entire metric name has zero series**. However, it **does not notice** when cluster A disappears while cluster B still exists.

### Scenario

```text
Expected clusters: prod-a, prod-b, prod-c
Actual federation: prod-a, prod-c
```

```promql
absent(service:http_requests:rate5m)
```

**will not alert** on missing `prod-b` because other clusters still emit that metric.

### Comparing Against an Inventory Metric in the Same Backend

Suppose a trusted **expected inventory** metric is supplied independently:

```text
monitoring_cluster_expected{cluster="prod-a"} 1
monitoring_cluster_expected{cluster="prod-b"} 1
monitoring_cluster_expected{cluster="prod-c"} 1
```

You can compare:

```promql
monitoring_cluster_expected
unless on (cluster)
count by (cluster) (
  service:http_requests:rate5m
)
```

This returns **expected clusters missing series** for the checked metric. Note: if a cluster legitimately does not run that service (e.g., batch-only cluster), this produces a false positive. Inventory and metric contracts must match.

### Better Multi-Tier Monitoring Design

- Keep cluster/service inventory independent of the federation path being monitored.
- Have a meta-monitoring system track link `up`, expected series, and data age.
- Alert separately on **total metric absence**, **a single missing cluster**, and **a recently disappeared metric**, with appropriate thresholds.

**Never wrap every dashboard query in `or vector(0)` to “clean up No Data”**: that masks real data loss and skews severity calculations.

## 34. PromQL `offset` and `@` Do Not Recover Skipped Samples

When comparing raw vs. federated series, you may write:

```promql
service:http_requests:rate5m offset 5m
```

to query the value 5 minutes prior to evaluation time, or:

```promql
service:http_requests:rate5m @ 1796553600
```

to query at a fixed timestamp (example Unix timestamp).

**Limitations:**

- `offset 5m` does not ask upstream for **points skipped during the federation scrape 5 minutes ago**.
- `@` picks the query evaluation time; it does not restore missing source samples.
- Range queries with `step=15s` on global still cannot synthesize 15s raw samples.

If comparing components arriving at different lags, you can align queries using offsets or source recordings, **yet test consistency carefully and remember offsets shift the time question**—they never transfer missed history.

## 35. Why Increasing `--query.lookback-delta` Usually Hurts Observability

In Prometheus, default instant-vector lookback delta is **5 minutes**. If global loses data for 7 minutes, an operator might think:

```text
Bump lookback to 15 minutes -> chart lines connect -> incident fixed.
```

In reality:

- Stale series linger longer in instant queries, making dashboards **look falsely healthy**.
- `rate` and `histogram_quantile` still lack the missing raw samples.
- Federation jobs remain broken or lagging.
- Instant-selector alerts suffer **delayed No Data detection**.

**When deliberately analyzing gaps**, range selectors such as `last_over_time(...[15m])` can report “latest point seen within 15 minutes,” provided it is **explicitly labeled as potentially stale data**, never current state.

## 36. Stale Data and Out-of-Order Ingestion Limits

With `honor_timestamps: true`, the parent receives explicit source timestamps. While essential for correctness, this brings constraints:

1. If a source clock jumps backward or emits an older timestamp than already stored for that labelset, the parent hits **out-of-order samples**.
2. If two federation sources send the same metric/labels/timestamp with different values, the parent hits **duplicate timestamp conflicts**.
3. If a source repeatedly emits identical timestamps and values, the parent gains no new data points; never count repeated scrapes as independent observations.
4. If a source timestamp is too old relative to TSDB retention/head/WAL bounds, ingestion fails per TSDB config/version.
5. Switching to `honor_timestamps: false` stamps fresh scrape times, only **changing the symptom** without fixing source collisions or clock drift.

### Useful Self-Monitoring Metrics

```promql
# Are scrape targets hitting out-of-order or duplicate timestamp samples?
increase(prometheus_target_scrapes_sample_out_of_order_total[30m])
increase(prometheus_target_scrapes_sample_duplicate_timestamp_total[30m])
```

**Metric names and labels vary by version**, and some builds may not expose every counter. Inspect `/metrics`, logs, and `/targets`. On errors, verify source identities and `honor_labels` collisions before expanding TSDB out-of-order windows.

## 37. Cardinality and `/federate` Payload Size

Each federation scrape must:

1. Evaluate instant selectors on the source.
2. Materialize matching series, labels, and timestamps.
3. Serialize exposition (text or Protobuf per negotiation).
4. Stream HTTP response body to parent.
5. Parse and ingest series on the parent.

Broad matchers burn CPU, RAM, and network on both sides; oversized responses exceed `scrape_timeout` or `sample_limit`.

### Rough Sizing Calculation

Suppose matchers select **200,000 active series**, each serialized sample averaging **100 bytes** (illustrative assumption, not TSDB compressed size):

\[
D_{\mathrm{response}}\approx
200000\times100=20000000\ \mathrm{bytes}
\approx20\ \mathrm{MB}.
\]

Scraping regionally every 60s yields average egress of:

\[
20\,\mathrm{MB}/60s\approx0.33\,\mathrm{MB/s}
\]

before compression, protocol overhead, or retries. Yet **peak response size** stays ~20 MB per request; the source must finish within timeout, and concurrent parents multiply load.

### Use Recording Rules to Shrink Series Count

If 200,000 raw series aggregate down to 200 service-level series, responses shrink dramatically. The trade-off is **losing Pod/instance detail** at the upper tier; keep raw data on leaves or a separate backend for drill-down.

## 38. `sample_limit`, Body Size, and Scrape Timeouts

A federation job can enforce guardrails:

```yaml
scrape_configs:
  - job_name: federate-regions
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    sample_limit: 10000
    body_size_limit: 16MB
    static_configs:
      - targets: ["prom-leaf:9090"]
```

**10,000 and 16 MB are illustrative thresholds**, not universal defaults. Exceeding a guardrail causes **the entire scrape to fail**, never cleanly accepting “just the first 10,000 samples.”

### Balancing Guardrails

| Tightening | Benefit | Risk |
| --- | --- | --- |
| `sample_limit` | Protects ingestion cardinality | Drops entire scrape if source series grow |
| `body_size_limit` | Caps oversized payloads and memory spikes | Large histograms or verbose labels can trip it even at low series counts |
| `scrape_timeout` | Bounds hung requests | Fails when source queries run slowly |
| `scrape_interval` | Lowers QPS when increased | Increases freshness lag and skips more samples |

**Never treat limits as an orderly “downsampling” mechanism.** Downsampling intentionally selects or aggregates data; hitting a limit causes abrupt scrape-level data loss.

## 39. Multi-Source Federation and HA: Avoiding Duplicate Ingestion

Suppose regional scrapes **two Prometheus replicas** monitoring the same app:

```text
Leaf A (replica=a) -> /federate
Leaf B (replica=b) -> /federate
               \      /
                Regional
```

When both return series sharing `job/instance/service`:

- With **identical labels**, the parent hits duplicate-timestamp/different-value errors or out-of-order rejections.
- With differing `replica` labels, the parent stores **two series**; blind `sum` queries double-count.
- If a remote backend or global frontend deduplicates HA replicas, verify **exactly where deduplication occurs**; Prometheus federation itself provides no built-in HA deduplication.

### Three Architectural Options

| Option | Pros | Trade-offs |
| --- | --- | --- |
| Federate only one active leader/source | Minimal duplicates | Requires failover when that source fails |
| Federate both with `replica` labels | Redundant data | Requires deliberate deduplication in queries or backend |
| Federate regional recording aggregates from one clear owner | Low series count, clean contract | Must ensure rule owner availability |

**Never strip `replica` unconditionally via relabeling** to make two streams “look identical.” That produces worse collisions.

## 40. Securing Federation Across Clusters and Regions

`/federate` can **expose sensitive metric data and topology labels**. Never expose it to the public Internet or leave selectors unrestricted.

### HTTPS Parent Configuration Example

```yaml
scrape_configs:
  - job_name: federate-secure
    metrics_path: /federate
    scheme: https
    scrape_interval: 60s
    scrape_timeout: 20s
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federate-token
    tls_config:
      ca_file: /etc/prometheus/certs/source-ca.pem
      server_name: prom-leaf.example.invalid
    static_configs:
      - targets: ["prom-leaf.example.invalid:9090"]
```

### Pre-Production Security Checklist

1. Source enforces TLS and authentication via reverse proxy or Prometheus web config.
2. Network policies/firewalls allow only authorized parents to reach `/federate`.
3. Tokens grant read-only metric scope, never shared admin credentials.
4. Never place tokens inside `prometheus.yml` or public URLs.
5. Never default to `insecure_skip_verify: true`.
6. Constrain `match[]` both in client config and via source/gateway policy where supported.
7. Protect sources against high-cardinality query resource exhaustion.
8. Monitor TLS certificate expiration and 401/403 errors.

**Parent `match[]` expresses client intent, not server-side access enforcement.** Any other authorized caller hitting the source can pass different `match[]` filters.

## 41. Can a Prometheus Running in Agent Mode Serve Federation?

Prometheus Agent mode **lacks local PromQL querying and TSDB blocks**, so it cannot act as a `/federate` source like **Prometheus server mode**. Never build:

```text
App exporter -> Prometheus Agent -> /federate -> Regional
```

expecting Regional to scrape instant vectors from the Agent.

The proper Agent-mode architecture is:

```text
App exporter -> Prometheus Agent -> Remote Write backend
                                    |
                                    v
                           Global query / ruler
```

To federate from a specific server, run **Prometheus server mode** or a queryable component supporting a compatible `/federate` endpoint with clear semantics. **Never assume every Remote Write receiver acts as a `/federate` source.**

## 42. Does Replacing Federation with Remote Write Prevent All Data Loss?

Remote Write streams generated samples via WAL and queues, preserving finer granularity than federation snapshots **when both sender and receiver are healthy and adequately provisioned**. Still:

- Prolonged receiver outages exceed WAL retention (~2 hours), dropping data.
- Write relabeling can intentionally drop metrics.
- Receivers enforce quotas (429/5xx), add latency, and have separate ingest/query delays.
- Enabling Remote Write does not backfill older local TSDB history.
- HA replicas still require deduplication and tenant labeling.

**Never equate “Remote Write pushes samples” with “zero sample loss ever.”** Choose based on fidelity, retention, and SLO requirements, and operate both sender and receiver diligently.

### A Pragmatic Hybrid Strategy

- **Leaf**: Prometheus server keeps a few days of raw detail for incident response and fast local critical alerts.
- **Global**: Remote Write backend or global query tier handles multi-cluster queries needing high resolution.
- **Federation**: pulls a small **pre-aggregated, latency-tolerant** subset where architecturally suitable.

You can combine mechanisms, provided you avoid **double-ingesting the same metric** via both Federation and Remote Write into identical series identities without partitioning or deduplication.

## 43. “History” Must Be Defined Across Three Dimensions

When stakeholders ask for “90 days of global history,” clarify and document all three dimensions:

| Dimension | Example | Why it matters |
| --- | --- | --- |
| **Retention duration** | 90 days | How long ingested samples remain queryable |
| **Resolution / fidelity** | 15s raw vs. 5m aggregate | Determines which spikes and resets remain visible |
| **Completeness / coverage** | 99.99% of expected points | Reveals gaps caused by federation outages |

A global TSDB holding **90 days of 120s snapshots** misses thousands of source points. It is not equivalent to **90 days of raw 15s samples**.

### Example Data Contract

```text
Local Prometheus:
  7-day retention
  15s raw scrape resolution
  intended for instance-level troubleshooting

Regional:
  30-day retention
  30s service rates recorded at leaf
  60s federation fetch
  freshness SLO <= 3 minutes when links are healthy

Global:
  180-day retention
  service/region aggregates federated every 120s
  no guarantee of recovering raw 15s history
  alerts configured for data age and missing clusters
```

These numbers are an **illustrative draft**. Notice that a 3-minute freshness SLO fails validation here (worst-case schedule wait 15+30+60+120 already hits 225s before overhead), so **cadences or the SLO would need tuning** before sign-off rather than blindly approving the draft.

## 44. Lab A — Verifying `/federate` Returns Current State Only

**Goal:** confirm `/federate` evaluates current instant vectors rather than `query_range`.

**Prerequisites:** one active **lab** Prometheus server self-scraping; read-only API access suffices.

### Step 1 — Inspect Current Values

```bash
curl -fsSG 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}'
```

Expect near-current `up` samples for `job="prometheus"` with source labels and timestamps. Exact series count depends on your environment's jobs.

### Step 2 — Compare with an Instant Query

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
```

Both endpoints reflect the **same set of current values**, differing in exposition vs. JSON formatting. Never expect byte-identical output.

### Step 3 — Fetch a Historical Range

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:10:00Z' \
  --data-urlencode 'step=15s'
```

This is the **historical range query API**, not federation. If your lab lacks samples at the example timestamps, substitute a window where your lab has data.

### Lab Question

If the source holds 41 points over 10 minutes yet `/federate` returns only one current point, is `/federate` broken?

**Answer:** No. That follows Federation's **exact contract**. Backfilling 41 points requires a dedicated historical mechanism, not tweaking `match[]`.

## 45. Lab B — Setting Up a One-Hop Staging Federation

**Prerequisites:** two **server-mode** lab Prometheus instances, `leaf:9090` and `regional:9090`, with separate networking and storage. Never use production configs.

### Leaf

Leaf scrapes a lab exporter every 15s:

```yaml
# Excerpt of prometheus.yml on leaf
global:
  scrape_interval: 15s
  external_labels:
    cluster: lab-a
    region: lab-region

scrape_configs:
  - job_name: demo-api
    static_configs:
      - targets: ["demo-exporter:8080"]
```

### Regional

Regional selectively pulls source metrics from leaf:

```yaml
# Excerpt of prometheus.yml on regional
scrape_configs:
  - job_name: federation-leaf
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - 'up{job="demo-api"}'
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["leaf:9090"]
```

### Validate Configs Before Running Lab

```bash
promtool check config ./prometheus.yml
```

The two snippets belong in **two separate files/processes**. `promtool` checks syntax and schema, **not** exporter reachability or network connectivity. Deploying them into processes/containers occurs strictly in an authorized lab.

### After Both Are Running

On regional, check:

```promql
up{job="federation-leaf"}
up{job="demo-api",cluster="lab-a"}
time() - timestamp(up{job="demo-api",cluster="lab-a"})
```

**Do not confuse them:** `up{job="federation-leaf"}` is regional's scrape health for the leaf; `up{job="demo-api"}` is the app target's health **forwarded from the leaf**.

## 46. Lab C — Calculating Three-Tier Schedule Delay

**Illustrative dataset:**

```text
I0 (leaf -> exporter):          15s
I1 (regional -> leaf):          60s
I2 (global -> regional):       120s
Grafana refresh:                30s
Scrape/network/ingest overhead: assumed small, omitted initially
```

### Q1 — Preliminary Worst-Schedule Bound

\[
L_{\mathrm{schedule,max}}\approx15+60+120=195s.
\]

**195s** is the ideal schedule-wait ceiling excluding network failures/timeouts, not a real SLO.

### Q2 — Expected Delay Under Uniform Independent Phases

\[
E[L]\approx(15+60+120)/2=97.5s.
\]

**Never treat this average as a p95.** With fixed scrape schedules, arrival phases may be correlated.

### Q3 — Including Grafana Refresh

If an operator watches a panel refreshing every 30s, UI refresh adds **0–30s** after a sample becomes queryable. Total delay under this **failure-free model** reaches roughly **225s** (195+30) before network/processing overhead.

### Q4 — Requirement: End-to-End p95 Under 60s

With `I2=120s`, this topology **cannot guarantee** a 60s detection SLO. Redesign the topology, move alerts closer to sources, or use a faster data path, then benchmark.

## 47. Lab D — Proving Skipped Samples Cannot Be Reconstructed Globally

Suppose a gauge at the leaf records:

```text
t= 0s -> 10
t=15s -> 12
t=30s -> 90  # peak
t=45s -> 11
t=60s -> 13
```

Regional scrapes `/federate` at `t=5s` and `t=65s`:

```text
Regional points:
t=0s  -> 10
t=60s -> 13
```

### Question

**Does regional query `max_over_time(gauge[2m])` return 90?**

**Answer:** No, because 90 was never ingested regionally. `max_over_time` cannot find data that does not exist.

### A Well-Defined Solution

On the leaf, create a recording rule storing the window peak:

```yaml
groups:
  - name: app-peaks
    interval: 30s
    rules:
      - record: service:request_queue_depth:max2m
        expr: |
          max by (cluster, service) (
            max_over_time(request_queue_depth[2m])
          )
```

Federate `service:request_queue_depth:max2m` instead of the raw gauge if global needs **peaks over a 2-minute window**. **Never treat it as a raw 15s gauge**; naming and docs must state clearly it is a rolling maximum.

### One Additional Caveat

Evaluating the rule every 30s lets `max_over_time(...[2m])` retain the spike across several evaluations, yet sparse regional scrapes can still miss specific points if windows and intervals drift. Tune window and cadence to the minimum spike duration you must catch and test on real timelines rather than treating rolling maximums as absolute guarantees.

## 48. Lab E — Source Timestamps vs. Parent Timestamps

A leaf sample:

```text
metric=7, timestamp 12:00:00
Regional scrape 12:00:42
Global scrape 12:01:52
Grafana query 12:02:00
```

### With `honor_timestamps: true` at Both Hops

Global preserves **sample timestamp 12:00:00** if propagated end-to-end; `time()-timestamp(metric)` at 12:02:00 equals **120 seconds**.

### With `honor_timestamps: false` on Regional

Regional restamps it to **12:00:42**. Global (`honor_timestamps: true`) sees 12:00:42; age at 12:02:00 drops to **78 seconds** — yet that is **no longer the leaf sample's true age**.

### With `honor_timestamps: false` on Global

Global restamps it to **12:01:52**. Age at 12:02:00 looks like **8 seconds**, creating an illusion of near-real-time freshness even though the leaf observation is 2 minutes old.

**Conclusion:** never compare freshness panels between setups with differing timestamp policies without accounting for restamping. To monitor source lag accurately, preserve timestamps or emit a dedicated source-observation timestamp metric under a clear contract.

## 49. Lab F — Series Loss and Lookback/Staleness Effects

**Paper simulation** (no need to take down production targets):

```text
12:00:00  Global holds metric=1 @12:00:00
12:01:00  Regional federate response omits metric
12:02:00  Global federate response omits metric
12:03:00  Grafana query
```

### Without Explicit Stale Markers

An instant query at 12:03 can still select the 12:00 sample because it lies within the **5m lookback**. A “current” dashboard keeps displaying the stale `1`.

### When the Parent Tracks Timestamp Staleness

Once the series is **absent from the response** or the target goes down, the parent injects a stale marker (per version behavior), causing instant queries after the marker **to stop returning the series**.

### When Responses Keep Emitting the Metric at @12:00

This is **not a missing-series payload**. Staleness tracking does not verify freshness; use `time()-timestamp(metric)` to check sample age.

### Lesson

Inspect **hop-by-hop**. If regional marks a series stale, global reflects only what it scrapes. When samples stall or turn stale upstream, the upper tier cannot automatically tell whether the target died, metrics dropped, rules broke, or selectors changed.

## 50. Runbook A — Global Charts Show Data, Yet Lag Over 5 Minutes

**Symptom:** Global dashboards still render lines, yet `time()-timestamp` grows and alerts react sluggishly.

### Sequential Diagnosis

1. Verify **the exact Grafana data source**: global Prometheus or another backend?
2. Check `time()-timestamp(metric)` on global for real series and clusters.
3. Check `up{job="federate-region"}` for global → regional.
4. Check `time()-timestamp(metric)` on regional; if already stale there, the fault lies **at or before regional**.
5. Check `up{job="federate-clusters"}` for regional → leaf.
6. On the leaf, inspect raw metrics and recording rule evaluation health.
7. Compare source `scrape_interval`, federation `scrape_interval`, rule intervals, scrape failures, and query time.
8. Inspect logs, `scrape_duration_seconds`, sample/body limits, and network.
9. Check `honor_timestamps` and `track_timestamps_staleness` for your version.
10. Verify data becomes **fresh and steady** after fixing, rather than masking gaps by stretching lookback.

### Signals for Isolating the Layer

| Global age | Regional age | Leaf age | Likely location |
| --- | --- | --- | --- |
| High | Low | Low | Global → regional scrape/ingest/labels |
| High | High | Low | Regional → leaf federation/recording |
| High | High | High | Exporter / leaf scrape / leaf recording |
| Low | Low | Low | Likely normal; still check gaps and coverage |

This is a logical model; if timestamp policies differ across tiers, **ages cannot be compared directly**.

## 51. Runbook B — Federation `up=1`, Yet One Cluster Is Missing

**Symptom:** global link shows `up=1`, yet `service:...` returns cluster A only, missing cluster B.

### Checks

1. Does `match[]` cover cluster B's metrics and labels?
2. Does parent set `honor_labels: true`, or was `job` rewritten to `exported_job`?
3. Does source B emit a stable `cluster` external/metric label?
4. Did source B's recording rule stop writing, or did targets turn stale?
5. Did `track_timestamps_staleness` mark the series stale as designed?
6. Does calling source B's `/federate` directly with a **narrow** selector return the metric?
7. Does parent `metric_relabel_configs` drop cluster B?
8. Did `sample_limit` or timeouts fail some scrapes?
9. Did two sources share identical labelsets, triggering duplicate-timestamp errors?
10. Is cluster B in expected inventory, and should that service metric exist on B?

**Never declare cluster B down** before checking selectors and label contracts. Cluster B might be healthy yet not run that service.

## 52. Runbook C — Global Counter Rate Unusually Low After Rollout

**Symptom:** Leaf traffic looks normal, yet `rate(http_requests_total[5m])` on global reads low or erratic.

### Hypotheses to Test

- Global federates too sparsely and missed a Counter reset between snapshots.
- Leaf changed scrape intervals, leaving the `rate` window short on samples.
- Does global hold at least two samples in range? Check with `count_over_time`.
- `honor_timestamps: false` restamped source timestamps, distorting sample spacing.
- Parent match/relabel rules missed certain instances.
- HA duplicate labels merged or double-counted improperly.
- Recorded rates were averaged/aggregated wrongly at regional or global.
- Source experienced a real Counter reset, not a network issue.

### Resolution Steps

1. Compare raw leaf Counter samples with federated samples.
2. Compare `resets(counter[1h])` on leaf vs. global; global may observe fewer resets if samples are sparse.
3. Move `sum(rate(...[5m]))` into a leaf recording rule and federate the output.
4. For strict SLO accuracy, evaluate a backend receiving full samples rather than snapshots.
5. Benchmark across multiple windows and traffic regimes, not a single timestamp.

**Never call `rate(recorded_rate[5m])` to “smooth or fix accuracy”**: a recorded rate is Gauge-like, not a monotonically increasing Counter.

## 53. Runbook D — Duplicate/Out-of-Order Samples Across Multiple Sources

**Symptom:** Logs report out-of-order or duplicate timestamp errors during Federation scrapes.

### Checks

1. List all federation targets and scraped Prometheus HA replicas.
2. Compare `job`, `instance`, `cluster`, `region`, and `replica` labels emitted by each source.
3. Verify whether `honor_labels` and `external_labels` cause two sources to produce identical labelsets.
4. Inspect source sample timestamps with `curl /federate` using a narrow selector.
5. Check `prometheus_target_scrapes_sample_out_of_order_total` and `prometheus_target_scrapes_sample_duplicate_timestamp_total`.
6. Check host NTP/clock sync and exporter explicit timestamps.
7. Pick a single owner/dedup architecture or contract-backed `replica` label—**never strip all distinguishing labels via relabeling**.
8. Inspect ingested TSDB series after fixing; do not claim “rejected samples were automatically recovered.”

### What Not to Do

Do not enlarge the TSDB out-of-order window as a **first resort** when the root cause is identity collisions. That adds storage complexity without making colliding streams valid.

## 54. Runbook E — `/federate` Queries Are Slow or Return Too Many Series

**Symptom:** `scrape_duration_seconds` nears timeout, source CPU/query load spikes, and parent reports `up=0` or `sample_limit` errors.

### Remediation

1. Check if `match[]` selectors are overly broad.
2. Count raw series on the source with a **narrow** selector—never query the entire TSDB at once.
3. Precompute aggregated recording rules on the leaf.
4. Shrink series counts instead of merely raising timeouts.
5. If high-cardinality detail is required, use a dedicated query backend or query the leaf directly.
6. Protect `/federate` with auth, TLS, rate limits, and network boundaries.
7. Split federation jobs by source/scope if helpful for isolation, **never letting two jobs write identical labelsets**.
8. Monitor source query latency, memory, body size, and parent sample counts after rollout.

### What Not to Do

`match[]: '{__name__=~".*"}'` is unsafe for global production. It pulls debug metrics and high-cardinality labels, defeating lightweight federation.

## 55. Operational Dashboards per Hop and System-Wide

A healthy dashboard covers **two halves**: federation link health and end-to-end data quality.

| Panel | Example PromQL / source | How to read it |
| --- | --- | --- |
| Federation link UP | `up{job=~"federate-.*"}` | Can parent scrape the source? |
| Scrape duration | `scrape_duration_seconds{job=~"federate-.*"}` | Is it approaching timeout? |
| Samples scraped | `scrape_samples_scraped{job=~"federate-.*"}` | How many samples per scrape? |
| Post-relabel samples | `scrape_samples_post_metric_relabeling` | Is parent filtering heavily? |
| Source metric age | `time()-timestamp(metric)` | How old is the underlying source sample? |
| Output series coverage | `count by(cluster)(metric)` | Which clusters have/lack series? |
| Points per hour | `count_over_time(metric[1h])` | How many points ingested in window? |
| Scrape failures | `up==0`, scrape logs | Any down targets or timeouts? |
| Duplicates / out-of-order | `increase(prometheus_target_scrapes_sample_..._total[30m])` | Any timestamp collisions? |
| Source query load | Prometheus HTTP/query self-metrics | Is `/federate` overloading sources? |
| Retention / time coverage | TSDB status / range queries | Is expected history actually kept? |
| Expected inventory | External inventory metric | Did a cluster/service disappear completely? |

### Display Rules

- Separate **leaf**, **regional**, and **global** dashboards for clean root-cause navigation.
- Annotate edits to `match[]`, scrape intervals, retention, recording intervals, and HA topology.
- Display **sample age** alongside key metric values.
- Never interpolate continuous lines across “No data” gaps without marking them.
- Watch display **`step`**: a 15s step does not equal source resolution when global receives ~120s samples.
- Monitor global Prometheus self-metrics independently so you still notice if global itself goes down.

## 56. Defining Data Contracts and SLOs Across Federation

Before turning on multi-tier Federation, document:

| Contract field | Example | Acceptance check |
| --- | --- | --- |
| Scope | `cluster,region,service` | Query selector/label inventory |
| Metric type | 5m Counter rate, service-level | Verify source recording expression |
| Cadence | Leaf record 30s, regional 60s, global 120s | Count timestamps/points |
| Freshness SLO | Max sample age < Xs normally | `time()-timestamp` + synthetic probe |
| Completeness | Missing at most N expected clusters | Compare inventory vs. actual |
| History | 90 days of **sampled aggregates** | Retention + `query_range` coverage |
| Non-guarantees | No 15s raw history on global | Documented in docs and dashboards |
| Alert placement | Critical on leaf, trends on global | Outage drills |
| Ownership | Team owning each leaf/regional/global | Runbook routing |
| HA strategy | One active source or explicit dedup | Zero duplicate samples/series |
| Security | TLS, auth, allowed selectors/network | IAM/firewall checks |

### A Verifiable Objective Example

```text
Global availability:
  99.9% of federation scrapes succeed during core business hours

Data freshness:
  99% of essential service-level metric samples are < 5 minutes old
  while leaf/regional/global and network are healthy

Completeness:
  no cluster missing from expected inventory for > 10 minutes

Fidelity:
  service-level 5m rates; no promise of raw per-request/per-Pod detail
```

**Thresholds are discussion examples.** Any 99% statistic must define the **unit of observation** (series, cluster, query, or time slot), time window, and how No Data counts; otherwise the SLO is unverifiable.

### Two-Sided SLO Evaluation

Checking only link `up` can show 99.99% scrape success while data goes stale because sources stopped updating. Checking only sample age on present series misses a **cluster that lost every series**. Track **freshness + completeness + link availability** together.

## 57. Rolling Out and Rolling Back a Federation Change

```mermaid
flowchart TD
    A["Inventory sources + labels + retention"] --> B["Define metric contract<br/>and freshness SLO"]
    B --> C["Choose match[] and recordings<br/>to limit cardinality"]
    C --> D["promtool check config<br/>staging/read-only tests"]
    D --> E["One regional canary<br/>test phase/interval"]
    E --> F["Compare leaf vs. regional<br/>labels/time/series count"]
    F --> G["Global canary<br/>observe multiple cycles"]
    G --> H{"Meets SLO and resource budget?"}
    H -->|Yes| I["Roll out per region<br/>and alerts"]
    H -->|No| J["Roll back<br/>without deleting data"]
    I --> K["Monitor 24h/7d<br/>check for data gaps"]
```

### Pre-Rollout

1. Store current configs in source-of-truth; never hand-edit production Pods.
2. Check Prometheus versions, `/federate` behavior, and native histogram needs.
3. Baseline source/parent CPU/RAM, series count, scrape duration, and network.
4. Document expected output labels and **avoid mixing clusters**.
5. Identify alerts that must not wait across multiple hops.
6. Set per-tier retention to match the **fidelity contract**, not vague day counts.

### Validating Config Files

```bash
promtool check config ./prometheus.yml
```

Once valid, deploy via an authorized workflow. Reload via SIGHUP or HTTP `POST /-/reload` **only when `--web.enable-lifecycle` is enabled and secured**. Never expose lifecycle endpoints publicly for lab convenience.

### Post-Rollout

1. Compare source and parent metric labels.
2. Measure `count_over_time` and `time()-timestamp` at every tier.
3. Verify expected clusters and link `up`.
4. Confirm alerts never silently consume missing or stale data.
5. Compare source CPU/network and parent ingestion during peak hours.
6. Watch for duplicate/out-of-order errors, sample/body limits, and staleness.

### Rollback

Reverting `match[]`/intervals/labels in source-of-truth stops future unintended series, yet **does not delete or repair previously stored bad samples**. Never run TSDB admin delete to “scrub history” without backups, owner sign-off, and impact analysis.

## 58. Comprehension Exercises (with Answers)

### Exercise 1 — Does Federation Transfer All 30 Days of History?

**Answer:** No. `/federate` returns current samples matching selectors. The parent retains only samples scraped after the job started; it never backfills old samples.

### Exercise 2 — Does `match[]` Accept `rate(counter[5m])`?

**Answer:** No. `match[]` requires an instant vector selector. To federate a rate, define a source recording rule and match its output metric name.

### Exercise 3 — Can Multiple `match[]` Parameters Be Provided?

**Answer:** Yes. The result is the **union** of series selected by all instant selectors.

### Exercise 4 — Why Use `honor_labels: true`?

**Answer:** Preserves source `job/instance` and labels on collision with federation scrape target labels. Still pair it with `cluster`/`replica` identities to prevent collisions across sources.

### Exercise 5 — What Does `honor_timestamps: false` Do?

**Answer:** Ignores source timestamps and uses the parent's scrape timestamp, making old samples look fresh and skewing `rate`/freshness semantics.

### Exercise 6 — Event Time vs. Sample Time?

**Answer:** Event time is when the business event happened; sample time is normally when the source was scraped/recorded, lagging behind the event.

### Exercise 7 — Leaf 15s, Regional 60s, Global 120s. How Many Global Scrape Opportunities per Hour?

**Answer:** Around `3600/120 = 30` scrape opportunities. **Not guaranteed 30 unique samples** due to missed scrapes or repeated timestamps.

### Exercise 8 — Global-to-Leaf Sampling Opportunity Ratio?

**Answer:** `15/120 = 12.5%` under a uniform model—not an accuracy or completeness percentage across all metrics.

### Exercise 9 — Ideal Worst-Schedule Delay for 15s + 60s + 120s?

**Answer:** Roughly **195s**, excluding timeouts, retries, network, and UI refresh—and not a hard bound under failures.

### Exercise 10 — Expected Delay Under Uniform Independent Phases?

**Answer:** Roughly `(15+60+120)/2 = 97.5s` in the illustrative math model, not real p95 latency.

### Exercise 11 — Can Global Miss a 15s Spike When Federating Every 120s?

**Answer:** Yes, it can **miss it completely** if the spike falls between snapshots; place spike alerts or rolling-max recording rules at the leaf.

### Exercise 12 — Can Counter Resets Be Masked?

**Answer:** Yes. If a source resets and climbs back past its prior value between two federation snapshots, the parent misses the reset and sparse `rate` undercounts.

### Exercise 13 — Using `rate(recorded_rate[5m])` to “Improve Accuracy”?

**Answer:** Wrong. A recorded rate is Gauge-like, not a Counter; calling `rate` on it no longer measures requests/s.

### Exercise 14 — Why Federate Both Numerator and Denominator?

**Answer:** To compute traffic-weighted ratios accurately at regional/global tiers. `avg(ratios)` across services with uneven traffic is wrong.

### Exercise 15 — Compute Regional Histogram p95 via `avg(service p95s)`?

**Answer:** No. Record and federate bucket rates keeping `le`, then `sum by(region,le)` before `histogram_quantile`, or use compatible native histograms.

### Exercise 16 — What Do Native Histograms Need over Federation?

**Answer:** In current Prometheus, the parent needs `scrape_native_histograms: true` plus compatible Protobuf protocol/versions. Never assume all clients/backends treat native histograms identically.

### Exercise 17 — Does Federation Link `up=1` Mean the App Is `up=1`?

**Answer:** No. Link and app are two distinct scrape paths. Federated app `up` can also lag behind current state.

### Exercise 18 — Why Does 12:00 Data Still Appear at 12:03 After the Source Stopped?

**Answer:** Due to default ~5m lookback if no stale marker was written. That does not prove the metric is fresh.

### Exercise 19 — Does `track_timestamps_staleness: true` Mark a Series Stale When Payloads Keep Emitting the Old Timestamp?

**Answer:** Not automatically just because a timestamp is old. That setting handles series **missing from responses or down targets**; use dedicated freshness checks for unchanging timestamps.

### Exercise 20 — Does `count_over_time(metric[1h]) = 30` Mean “Exactly One Event Every 2 Minutes”?

**Answer:** No. It counts **stored sample points**, not business events. One Counter point can represent thousands of events.

### Exercise 21 — Is 180d Global Retention with 7d Leaf Retention Invalid?

**Answer:** Not necessarily. Global retains **180d of sampled/aggregated history** even after the leaf expires raw data older than 7d—it simply lacks 15s raw resolution.

### Exercise 22 — Does `step=5s` on Global Pulling Every 120s Reconstruct 5s Data?

**Answer:** No. The query engine repeats the last sample in lookback across evaluation steps without creating 5s observations.

### Exercise 23 — Two HA Leaf Replicas Federate Without a `replica` Label?

**Answer:** Labelsets and timestamps collide, causing duplicate/out-of-order errors or mixed values; enforce single-source ownership, dedup, or explicit `replica` identities.

### Exercise 24 — Global Missing Cluster B, Yet `absent(metric)` Does Not Fire?

**Answer:** `absent(metric)` fires only when **zero series exist** for the metric. Compare active clusters against expected inventory or monitor cluster B explicitly.

### Exercise 25 — High Source Metric Age While Link `up=1`

**Answer:** The link successfully scrapes payloads holding stale samples. Inspect leaf scrapes, rule evaluations, and explicit timestamps rather than raising lookback.

### Exercise 26 — When `sample_limit` Is Exceeded, Does the Parent Keep the First N Points?

**Answer:** Typically **the entire scrape fails**, rather than truncating to N series. Cut match cardinality or aggregate further.

### Exercise 27 — Should Production Use `{__name__=~".*"}` for Convenience?

**Answer:** No. Risks exploding cardinality, huge payloads, high CPU/memory, and leaking sensitive labels. Select only the needed metric contract.

### Exercise 28 — Can Agent Mode Serve as a Federation Source?

**Answer:** Not under standard Prometheus server `/federate` design, since Agent lacks local PromQL/TSDB querying. Use server mode, a queryable backend, or Remote Write.

### Exercise 29 — Need Outage Detection Under 30s While Global Scrapes Every 120s

**Answer:** Impossible via global federation alerts. Evaluate at the leaf or use a near-real-time pipeline meeting the SLO.

### Exercise 30 — What Must Be Verified After Editing `match[]`?

**Answer:** Received labels and series, data freshness, expected cluster coverage, miss/timeout rates, missing/duplicate data, and source/parent resource usage—not just config syntax.

## 59. Acceptance Checklist for History, Cadence, and Multi-Tier Latency

### Architecture and Goals

1. Clarified **why Federation is chosen** over Remote Write, global querying, or querying leaves directly?
2. Diagrammed leaf → regional → global topology with **all hops**?
3. Distinguished hierarchical federation from cross-service federation?
4. Assigned data owners, on-call owners, and rollback owners per tier?
5. Separated metrics needing current overview from metrics needing raw historical detail?
6. Documented that `/federate` **is not a historical backfill API**?
7. Defined retention per tier alongside resolution and coverage contracts?
8. Avoided advertising “90 days full resolution” when storing 120s snapshots?

### Selectors, Labels, and Timestamps

9. Every `match[]` is an **instant vector selector**, never a function/aggregation/range expression?
10. `match[]` list selects owned metrics without being overly broad?
11. Verified the union of multiple `match[]` filters does not leak sensitive out-of-scope data?
12. `honor_labels: true` configured and verified?
13. `cluster`/`region`/`service`/`replica` identities stable and collision-free?
14. Source `external_labels` distinguished from local metric labels?
15. `honor_timestamps: true` preserves source sample times per contract?
16. Verified **actual timestamps** in federation responses and parent TSDB?
17. If restamping deliberately, documented how that alters freshness semantics?
18. Checked NTP/clock skew and explicit timestamps from sources?
19. Understood default staleness/lookback and `track_timestamps_staleness` behavior?
20. Never stretched lookback to mask data gaps?

### Sampling and Latency

21. Recorded `I0/I1/I2` alongside rule evaluation intervals, query steps, and dashboard refresh?
22. Computed **preliminary worst-schedule delay** plus overhead/network/failure margins?
23. Tested **data visibility lag** across real phase offsets?
24. Understood Grafana `step` never recreates skipped samples?
25. Monitored `count_over_time` and sample timestamp age across tiers?
26. Recognized brief spikes can vanish completely under coarse sampling?
27. Handled Counter resets at tiers with sufficient sample density?
28. Never called `rate(recorded_rate[5m])` on pre-recorded rates?
29. Preserved ratio numerator/denominator for properly weighted roll-ups?
30. Preserved `le`/bucket rates in classic histogram federation for global p95?
31. Enabled `scrape_native_histograms` and verified version compatibility for native histograms?
32. Checked timestamp consistency across sources/regions during global aggregations?

### Data Correctness and Meta-Monitoring

33. Tracked federation **link `up`** separately from **application `up`**?
34. Tracked `time()-timestamp(metric)` alongside metric values?
35. Maintained expected inventory to catch **a single missing cluster/metric**, not global `absent(metric)` alone?
36. Understood stale/No Data metrics never equal 0?
37. Maintained independent meta-monitoring if global Prometheus itself goes down?
38. Placed fast-response alerts near sources or on sufficiently fresh backends?
39. Tested source unavailable, target missing, and stale timestamps in staging?
40. Configured alerts for scrape timeouts, sample limits, source query load, and duplicates/out-of-order?

### Capacity, Security, and Deployment

41. `/federate` payloads fit CPU/RAM/network budgets?
42. `scrape_timeout` ≤ `scrape_interval` with headroom for peak responses?
43. `sample_limit`/`body_size_limit` sized from measurements so scrapes don't drop unexpectedly?
44. Source `/federate` protected by TLS, auth, and network restrictions?
45. Avoided exposing sensitive metadata via overly broad selectors?
46. HA source replicas have clear ownership/dedup without duplicate streams?
47. Never mistaken Prometheus Agent for a queryable `/federate` source?
48. Ran `promtool check config` and verified labels/timestamps in canary?
49. Observed rollout through ≥1 cycle per tier with source-of-truth rollback ready?
50. Signed off on **freshness + completeness + fidelity + retention**, not merely `up=1`?

## 60. Conclusion: Federation Provides an Aggregated View, Not a Full Sample Copy

**Federation enables one Prometheus to scrape current series from another Prometheus** via `/federate`. It fits **global** visibility over pre-aggregated metrics—service request rates, error ratio inputs, cluster capacity, and low-cardinality signals—provided you respect three core limits:

1. **History:** `/federate` pulls **instant-vector snapshots**, never copying TSDB historical ranges or backfilling missed intervals.
2. **Cadence:** Every hop **downsamples** according to the parent's `scrape_interval`. Intermediate samples, Counter resets, and spikes may be lost to upper tiers. Source recording rules preserve **intentional aggregates**, not raw points.
3. **Latency:** Leaf scrape + regional federation + global federation + query/refresh schedules create **cumulative, variable delay that grows unbounded during outages**. When source timestamps are preserved, `time()-timestamp(metric)` indicates stale data; when metrics vanish, you still need staleness tracking, expected inventory, and link health.

In production, **keep detail at the leaf**, federate only truly needed global metrics, preserve `honor_labels`/timestamps properly, secure endpoints, measure lag at **every hop**, and run fast-response alerts close to fresh data. Declare success only after verifying **freshness, completeness, metric math, and historical retention match your contract**.

### Official Documentation and References

- [Prometheus — Federation: hierarchical federation, cross-service federation, match[], honor_labels, and native histograms](https://prometheus.io/docs/prometheus/latest/federation/)
- [Prometheus — Configuration: scrape_interval, scrape_timeout, honor_labels, honor_timestamps, track_timestamps_staleness](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Querying basics: lookback, staleness, offset, and @ modifier](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — HTTP API: instant queries and range queries](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Command-line flags: query lookback delta, limits, and timeouts](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — Storage: TSDB block retention and compression](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Recording rules: evaluation interval, syntax, and dependencies](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules: evaluation and missing series](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Remote Write tuning: differences from Federation](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Agent mode and local query limits](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Security model and public endpoints](https://prometheus.io/docs/operating/security/)
- [PromLabs — Duplicate samples and out-of-order timestamps (technical analysis)](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/)
