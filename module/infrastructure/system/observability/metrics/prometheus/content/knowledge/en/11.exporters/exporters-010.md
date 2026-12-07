# Evaluating Reliability, Collection Cost, and Semantics of Exporter Metrics

## Lesson Objectives

An exporter can respond to `/metrics` very quickly while serving stale data; it can keep returning HTTP 200 even when the backend system has failed; or it can emit thousands of metrics where only a small fraction helps operations. Therefore, evaluating an exporter should never stop at seeing the target **UP** in Prometheus.

This lesson belongs to the **Exporter** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It connects scraping, discovery, and relabeling to metric quality, TSDB cost, PromQL queries, and alerting/Grafana. After this lesson, you will be able to:

1. Distinguish the health of the **Prometheus scrape**, the **exporter process**, individual **collectors**, and the measured **data source**.
2. Validate metric correctness across naming, type, unit, scope, freshness, completeness, and labels.
3. Estimate sample rates, series counts, bandwidth, load placed on source systems, and TSDB impact.
4. Choose scrape intervals, timeouts, sample limits, and enabled collectors matched to real needs.
5. Use PromQL, `promtool`, and fault injection to verify an exporter without confusing 0 with missing data.
6. Design multi-layer dashboards/alerts and decide whether to keep, tune, or replace an exporter.

**Core principle:** A metric is useful only when you know **what it measures, from where, at what point in time, whether it remains trustworthy, and what it costs to keep collecting it**.

## 1. Where Does an Exporter Sit in a Prometheus System?

An **exporter** is a program that pulls state or statistics from a source lacking native Prometheus instrumentation and transforms them into metrics Prometheus can scrape. Sources can be an OS, DBMS, message broker, network device, SaaS platform, or legacy application.

Examples:

| Source | Common exporter/approach | Measured data |
|---|---|---|
| Linux host | Node Exporter | CPU, memory, disk, network, filesystem |
| Database | DBMS-specific exporter with vetted version | Connection counts, replication state, workload counters |
| HTTP/DNS/TCP service from outside | Blackbox Exporter | Probe success, per-phase probe latency |
| Switch/router or agentless device | SNMP Exporter | Counters/gauges from device OIDs/MIBs |
| JVM or legacy service | JMX Exporter or custom exporter | MBean telemetry and JVM state |
| Team-owned application | Direct client library **or** appropriate exporter | Requests, latency, errors, saturation |

**An exporter is not always required.** If you own the application source code, instrumenting directly with a Prometheus client library is usually simpler and closer to business semantics. Exporters shine when translating telemetry from external systems or software you cannot modify.

~~~mermaid
flowchart LR
    SRC["Host / DB / SaaS / Device"] -->|"API, query, sysfs, or SNMP"| EX["Exporter and collectors"]
    EX -->|"HTTP /metrics"| PR["Prometheus scrape"]
    PR --> REL["Metric relabeling"]
    REL --> DB["TSDB"]
    DB --> Q["PromQL / rules / Grafana"]
    EX --> HM["Exporter self-monitoring"]
    PR --> SM["up, scrape_duration, sample counts"]
    HM --> DB
    SM --> DB
~~~

### 1.1. Close to the Source or Centralized?

Prometheus guidelines generally prefer running one exporter per **monitored application instance**, placed close to the source when reasonable. This keeps targets clearly labeled and lets Prometheus handle discovery instead of hiding many instances behind one exporter.

Exceptions exist: Blackbox Exporter, SNMP Exporter, and certain remote-probing exporters normally run centrally and accept **the target to probe** via parameters. In that model, distinguish:

- **Exporter address:** where Prometheus sends HTTP scrapes.
- **Measured target address:** the real DB, website, or device.
- **`instance` label:** must reflect the monitored target itself; in the multi-target pattern, this usually differs from the exporter host.

An exporter that silently rotates across different DB replicas on each scrape while keeping the same `instance` label causes spurious counter resets and confusing charts. When per-instance visibility matters, monitor each instance with a stable identity.

## 2. Reliability Has Multiple Layers, Not Just `up`

### 2.1. Six Layers to Verify

| Layer | Question | Signals | Limitations |
|---|---|---|---|
| **1. Discoverability** | Does Prometheus still see the target? | `/targets`, discovery list, presence of `up` | Targets dropped from discovery may produce no `up=0` |
| **2. HTTP scrape** | Did Prometheus connect, fetch, and parse the response? | `up`, Last Scrape Error, `scrape_duration_seconds` | `up=1` does not prove backend health |
| **3. Exporter/collector** | Are the process and every collector working properly? | `process_*`/`go_*` if present; collector success/error | A live endpoint may emit an incomplete metric set |
| **4. Data source** | Is the measured DB, device, or endpoint reachable and queryable? | Exporter-specific `*_up`/`*_scrape_error`, `probe_success` | Semantics depend on exporter; never guess from names |
| **5. Freshness and completeness** | Is data current and are expected groups present? | Source timestamp, exporter refresh age, sample count, expected series | Stale samples can be re-served with valid values |
| **6. Semantics and integration** | Do values, labels, and PromQL match reality? | Metric contract, unit tests, dashboard/alert validation | Wrong units still scrape cleanly |

Evaluating reliability requires combining these layers. Never label an exporter "production-ready" solely because `curl /metrics` returns HTTP 200 and Prometheus displays `up=1`.

### 2.2. `up` Only Describes the Prometheus Scrape

Prometheus automatically generates:

~~~text
up{job="exampledb-exporter",instance="exampledb-exporter:9187"} 1
scrape_duration_seconds{job="exampledb-exporter",instance="exampledb-exporter:9187"} 0.43
scrape_samples_scraped{job="exampledb-exporter",instance="exampledb-exporter:9187"} 1200
scrape_samples_post_metric_relabeling{job="exampledb-exporter",instance="exampledb-exporter:9187"} 1000
~~~

Meaning:

- `up=1`: HTTP scrape was processed cleanly by Prometheus.
- `up=0`: scrape failed (timeout, bad HTTP status, invalid payload, TLS failure, sample limit, etc.).
- **No `up`:** selector mismatch, target dropped from discovery, or series became stale. Not the same as `up=0`.
- `scrape_duration_seconds` and sample counts measure **collecting metrics**, not business requests or transactions.

If an exporter stays running while failing to log into a DB, it can still serve a valid payload (`up=1`) containing a DB connection failure metric. Relying only on `up==0` alerts misses that backend outage completely.

### 2.3. Exporter-Specific `up` and Collector Success

A specific exporter may expose a dedicated metric, for instance:

~~~text
# HELP exampledb_exporter_backend_up Whether the last DB collection succeeded.
# TYPE exampledb_exporter_backend_up gauge
exampledb_exporter_backend_up 0
~~~

**This is a hypothetical custom exporter metric name**, not a universal standard across every database exporter. Always consult documentation for your exact exporter version for exact naming and semantics.

In **Node Exporter**, two project-documented metrics exist:

~~~text
node_scrape_collector_success{collector="filesystem"} 1
node_scrape_collector_duration_seconds{collector="filesystem"} 0.012
~~~

- `node_scrape_collector_success=1`: the named collector succeeded during the collection run.
- `node_scrape_collector_success=0`: the collector failed to gather data properly, even though the exporter returned HTTP 200.
- `node_scrape_collector_duration_seconds`: duration of **that collector**, not total scrape duration measured by Prometheus.

When an exporter enables multiple collectors, one failing collector can silently drop part of your telemetry while `up=1`. Assessing reliability requires watching **collector success** and missing metrics.

### 2.4. Blackbox Exporter: `up` Differs from `probe_success`

With Blackbox Exporter, Prometheus scrapes `/probe` on the exporter host while the exporter runs an HTTP/TCP/DNS probe against the chosen destination. These two layers report different statuses:

~~~text
up{job="blackbox-http",instance="https://example.invalid/health"} 1
probe_success{job="blackbox-http",instance="https://example.invalid/health"} 0
~~~

**How to read it:** Prometheus collected the probe result from the exporter, yet **the probe against the target service failed**. This points to a real issue with the target or path, not a scrape failure.

Conversely, when `up=0`, Prometheus failed to scrape the exporter itself or got an invalid probe response; `probe_success` may be absent rather than 0. Therefore, keep two separate alerts: scrape failure and probe failure.

### 2.5. Multi-Layer Health: Decision Table

| `up` | Backend/collector metric | Application data | How to interpret |
|---|---|---|---|
| 1 | 1 / success | Present and reasonable | Scrape and source collection appear healthy; still check freshness/semantics |
| 1 | 0 / failed | Partial | Exporter returns metrics, yet source/collector failed or omitted data |
| 0 | No new samples | No fresh data | Scrape failed; inspect Last Error rather than assuming backend is down |
| No series | No series | Likely no series | Target dropped from discovery, labels changed, or Prometheus stopped |
| 1 | 1 / success | Old value repeating | Possibly stale cache, refresh failure, or genuinely unchanged; check source timestamp |

## 3. Choosing How an Exporter Reflects Source Failures

According to Prometheus exporter-writing guidelines, when an exporter cannot reach its source, two common design patterns apply.

**Pattern A — return HTTP 5xx when no useful metrics can be produced:** Prometheus marks `up=0`. Easy to operate when "all source data failed," though it blurs whether the exporter itself is down vs. the backend.

**Pattern B — still return HTTP 200 with a dedicated error/`*_up` metric:** Prometheus marks `up=1`, while `exampledb_exporter_backend_up=0` or equivalent signals the source failed. Fits well when the exporter still emits **other useful metrics**, such as collector errors, process metrics, or healthy sibling sources.

Neither choice is universally right for every exporter. Clearly specify in the metric contract and tests:

1. When the source disconnects, which HTTP status does the exporter return?
2. What value does the error metric take? Are old metrics kept or dropped?
3. When unobservable, do metrics vanish or emit 0?
4. With multiple collectors, are errors reported per collector or only globally?
5. Are remaining metrics guaranteed **fresh** or potentially cached?

### 3.1. Never Turn "Unreadable" into Zero

Suppose a database normally reports `db_connections_active=134`. If the connection breaks and the exporter emits `db_connections_active=0`, dashboards falsely imply every connection vanished. Zero is a **meaningful measurement**, whereas "unreadable" means **invalid/unobserved state**.

Depending on the metric contract, you can:

- Omit unmeasurable samples and emit `*_up=0` or `*_scrape_error=1`.
- Serve a cache alongside a **last successful fetch timestamp** and explicit validity metric so queries reveal data age.
- If nothing is trustworthy, fail the scrape per exporter design.

Never emit `NaN` or `0` unconditionally to "fill gaps"; both distort PromQL and alerts unless explicitly defined.

### 3.2. Expired Data and Caching

An exporter may cache very expensive collections, provided it publishes the refresh cadence clearly. For example, a contract may define:

~~~text
# HELP exampledb_last_successful_collection_timestamp_seconds Unix time of last successful DB fetch.
# TYPE exampledb_last_successful_collection_timestamp_seconds gauge
exampledb_last_successful_collection_timestamp_seconds 1796510000

# HELP exampledb_exporter_backend_up Whether the last DB collection succeeded.
# TYPE exampledb_exporter_backend_up gauge
exampledb_exporter_backend_up 1
~~~

This is a sample custom exporter metric. Against that timestamp, query:

~~~promql
time()
-
exampledb_last_successful_collection_timestamp_seconds
~~~

If this exceeds 120 seconds on a system **expected to refresh every 30 seconds**, the data is stale **even though `up=1`**. Thresholds must match the actual source and caching policy rather than an arbitrary global constant. Update this timestamp **only when reading the source succeeds**, never merely when `/metrics` is served from cache.

Crucial distinction: **Prometheus's sample timestamp** records scrape time; if an exporter keeps re-serving old data without a source timestamp, new scrapes make stale numbers look current.

## 4. Evaluating What Each Metric Means, Not Just Its Name

A trustworthy exporter documents **what quantity each metric measures, its unit, its source, its scope, and when it updates**.

### 4.1. Semantic Inventory

| Attribute | Verification question | Example |
|---|---|---|
| **Name** | Accurately names the quantity and subsystem? | `exampledb_connections_active` |
| **Metric type** | Counter, gauge, histogram, summary, or untyped? | Active connections is a gauge |
| **Unit** | Seconds, bytes, ratio, count, or vendor unit? | Durations in seconds; sizes in bytes |
| **Source** | OS, API, DB query, cache, or exporter process? | Session count from DB instance |
| **Scope** | Single process, instance, cluster, or entire fleet? | Node-local vs. cluster-wide |
| **Timing** | Measured on scrape or from an earlier refresh? | Last successful fetch timestamp |
| **Time window** | Instantaneous, since restart, or trailing 1-minute sum? | Counter since restart |
| **Labels** | Which labels distinguish source and dimensions? | `instance`, `database`, `state` |
| **Failure behavior** | On read failure: omitted, zeroed, or stale cache? | `*_up=0` with absent samples |
| **Versioning** | Do definitions/labels shift across exporter/DB versions? | Renamed metrics after upgrade |

**Metric contracts** must be reviewed before driving SLOs or paging alerts. Identical names across two exporters do not guarantee identical units, scope, or measurement timing.

### 4.2. Distinguishing Counter, Gauge, and Histogram

Example text exposition from a hypothetical exporter:

~~~text
# HELP exampledb_connections_active Current active connections observed in one DB instance.
# TYPE exampledb_connections_active gauge
exampledb_connections_active{database="orders"} 134

# HELP exampledb_queries_total Total queries reported by the database since statistics reset.
# TYPE exampledb_queries_total counter
exampledb_queries_total{database="orders",result="ok"} 153290

# HELP exampledb_query_duration_seconds Query duration observations.
# TYPE exampledb_query_duration_seconds histogram
exampledb_query_duration_seconds_bucket{database="orders",le="0.01"} 100
exampledb_query_duration_seconds_bucket{database="orders",le="0.1"} 190
exampledb_query_duration_seconds_bucket{database="orders",le="+Inf"} 200
exampledb_query_duration_seconds_sum{database="orders"} 7.6
exampledb_query_duration_seconds_count{database="orders"} 200
~~~

**Important assumption:** this illustrates a hypothetical custom exporter. Never assume any real database exporter emits these exact metric names.

- `exampledb_connections_active` is a **gauge**: rises and falls with live state; never apply `rate()` to invent a "connection rate."
- `exampledb_queries_total` is a **counter**: counts queries from the source, resetting when DB stats reset or the server restarts; apply `rate()`/`increase()` before `sum()`.
- `exampledb_query_duration_seconds` is a **classic histogram**: `le` buckets are cumulative; take `rate()` of `_bucket` before `histogram_quantile()`. Histograms must originate from **actual observations**, never fabricated from a vendor's "average latency" gauge.

If the backend provides **only an average** without observation distributions, the exporter cannot reconstruct an accurate histogram from that average alone. Never label an inferred metric as an original distribution.

### 4.3. Resets, Scope, and Aggregability

Two `queries_total` counters from two DB replicas can be summed **only if** they track disjoint portions of workload. If each replica reports the **same cluster-wide total**, summing both double-counts.

Similarly:

- `sum(node_memory_MemAvailable_bytes)` reasonably totals available memory across selected hosts, yet **must not** be called one node's available memory.
- `avg(exampledb_connections_active)` computes "mean per instance," not total cluster connections.
- `max()` over queue depth spots the worst bottleneck, whereas `sum()` shows total backlog.
- Counter resets between scrapes affect rates; keep `instance` identities stable so Prometheus detects resets properly.
- Histograms/summaries carry distinct error bounds. Never sum or average precomputed per-replica p95 values to claim fleet-wide p95.

When reading HELP/TYPE, verify **what event increments the count**, **when it resets**, **whether sources overlap**, and **the unit**. A syntactically valid metric can still drive wrong decisions when aggregated without semantic clarity.

### 4.4. Avoid Redundant Metrics and Double-Counted Totals

Per Prometheus guidelines, exporters should avoid duplicating host/process metrics already collected by Node Exporter or client libraries without clear justification. Duplication wastes resources and creates competing sources of truth.

Bad example:

~~~text
# If the first two values already cover the entire workload:
exampledb_queries_total{result="ok"} 100
exampledb_queries_total{result="error"} 4
exampledb_queries_total{result="total"} 104
~~~

Querying `sum(exampledb_queries_total)` returns **208** instead of 104. Drop `result="total"` and let PromQL sum the partitions, or give a differently scoped total its own metric name.

Likewise, avoid emitting precomputed "1m/5m/15m averages" or unanchored min/max metrics when Prometheus can compute exact windowed rates from counters or `_sum`/`_count`. Avoid metrics lacking well-defined measurement windows.

## 5. Evaluating Collection Cost Across Every Layer

An exporter incurs cost at **multiple points simultaneously**: the source system handles API calls/SQL queries; the exporter process spends CPU/RAM; the network carries payloads; Prometheus parses and ingests samples; TSDB/WAL stores samples and indexes; and rules, Grafana, and remote write consume additional resources.

| Cost layer | Where it occurs | Metrics/evidence to inspect |
|---|---|---|
| **Source collection** | DB / device / vendor API | Query duration, query count, source CPU/IO, API quota |
| **Exporter process** | Exporter host/container | CPU/RAM, goroutine/process counts, collector errors and durations |
| **HTTP scrape** | Exporter + network + Prometheus | `scrape_duration_seconds`, response bytes, timeouts, failures |
| **Ingest** | Prometheus TSDB/head/WAL | `scrape_samples_post_metric_relabeling`, `scrape_series_added`, `prometheus_tsdb_head_series` |
| **Long-term storage** | TSDB blocks / remote backend | Disk footprint, retention, compression, queue lag, samples written |
| **Query/alerting** | Prometheus, Grafana, recording rules | Query duration, rule evaluation duration, label cardinality |
| **External integrations** | Remote write, Alertmanager, dashboards | Network/queue usage, read amplification, SLO adherence |

An exporter with a tiny payload that runs a full-table `COUNT(*)` query every 15 seconds can severely degrade a DB while sending Prometheus only a handful of samples. Conversely, Node Exporter imposes low source query cost, yet enabling expansive collectors can emit huge series counts that tax TSDB and queries.

### 5.1. Time Cost and Timeouts

Example job:

~~~yaml
scrape_configs:
  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    static_configs:
      - targets: ["exampledb-exporter:9187"]
~~~

Measure:

~~~promql
scrape_duration_seconds{job="exampledb-exporter"}
~~~

~~~promql
max_over_time(scrape_duration_seconds{job="exampledb-exporter"}[30m])
~~~

~~~promql
up{job="exampledb-exporter"} == 0
~~~

If scrapes take 13–14 seconds against a 15-second timeout, **headroom is dangerously thin**. No single 80% rule fits every exporter: workload spikes, variance, and failure patterns determine safe margins.

In versions supporting `extra_scrape_metrics`, enable:

~~~yaml
scrape_configs:
  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    extra_scrape_metrics: true
    static_configs:
      - targets: ["exampledb-exporter:9187"]
~~~

Then inspect the fraction of timeout consumed:

~~~promql
scrape_duration_seconds{job="exampledb-exporter"}
/
scrape_timeout_seconds{job="exampledb-exporter"}
~~~

**`scrape_timeout` must never exceed `scrape_interval`.** Blindly raising timeouts prolongs failures and hides slow queries/exporters; shrinking intervals multiplies upstream source queries.

### 5.2. Samples per Day Formula

A simple estimation model:

\[
N_{\mathrm{day}} \approx
N_{\mathrm{targets}}
\times N_{\mathrm{samples/scrape}}
\times \frac{86400}{\mathrm{scrape\ interval\ (s)}}
\]

Assume:

- **40 exporter targets**.
- Each target emits roughly **2,000 ingested samples** per scrape.
- `scrape_interval` = **15 seconds**.
- Every target scrapes continuously without failure.

Then:

\[
40 \times 2000 \times \frac{86400}{15}
= 460\,800\,000\ \text{samples/day}.
\]

This is an **estimate of exporter-provided samples**, excluding self-generated scrape metrics, recording rule outputs, staleness markers, and other jobs. It is **not** transaction count and **does not directly predict disk bytes**.

Changing the same workload from 15s to 30s:

\[
40 \times 2000 \times \frac{86400}{30}
= 230\,400\,000\ \text{samples/day}.
\]

In theory, scrape count and total samples drop by half. In return, temporal resolution falls, `rate()` over short windows risks missing samples, and detection latency increases. Choose intervals from observability requirements, not merely to save disk space.

### 5.3. Bandwidth ≠ TSDB Cost

Assume an uncompressed `/metrics` body of **500 kB** per target per scrape across 40 targets every 15 seconds. Estimated raw payload bandwidth:

\[
500\,000 \times 40 \times \frac{86400}{15}
=115\,200\,000\,000\ \text{bytes/day}
\approx 115.2\ \mathrm{GB/day}.
\]

This estimates **uncompressed response size** only. In practice, HTTP compression, headers, protocols, network topology, and caching alter actual wire traffic. WAL/TSDB storage also differs due to sample encoding, block compression, indexes, label counts, and series churn.

Two main factors make storage hard to predict purely from "sample count":

1. **Cardinality:** many series with few samples still incur heavy index and churn overhead.
2. **Per-sample and label footprint:** native histograms carry bucket structures, while label lengths and value counts vary widely.

Always measure **all** of sample rate, series count, payload bytes, disk usage, and query latency instead of trusting a fixed bytes-per-sample constant.

### 5.4. Series Cardinality and Dynamic Labels

Series count for a metric approximates the product of distinct label values if all combinations occur.

Suppose an exporter emits `exampledb_query_duration_seconds_bucket` across:

- 3 databases,
- 4 query classes,
- 5 status groups,
- 12 classic histogram buckets including `+Inf`.

Potential bucket series count:

\[
3\times4\times5\times12=720.
\]

Adding a `query_id` label with thousands of values multiplies cardinality by orders of magnitude. Series born when query IDs rotate are typically short-lived, causing **series churn** and straining TSDB head memory and indexing.

Labels that must never appear on exporter metrics: full SQL text, transaction IDs, rapidly rotating session IDs, request IDs, emails, access tokens, or raw error messages. Use bounded groupings like `query_class`, `result`, `database`, or `error_type`.

Monitor:

~~~promql
scrape_series_added{job="exampledb-exporter"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

**`scrape_series_added` is the estimated new series created during a scrape**, not a cumulative counter. Never apply `rate()` as with request counters. `prometheus_tsdb_head_series` reflects active head series across the **entire Prometheus server**, not just the exporter job; isolate scope when diagnosing.

### 5.5. Measuring Sample Counts Before and After Metric Relabeling

Self-generated scrape metrics:

~~~promql
scrape_samples_scraped{job="exampledb-exporter"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="exampledb-exporter"}
-
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
~~~

If a scrape yields 3,000 samples before relabeling and 2,000 afterward, **roughly 1,000 samples were dropped**. This cuts local ingestion cost, yet **does not reduce the work the exporter did or bytes sent over the network**—relabeling runs after scraping.

Never use `rate(scrape_samples_scraped[5m])` as an ingestion rate: it is a **per-scrape sample count gauge**, not a cumulative counter. For capacity estimates, divide samples per scrape by the **configured scrape interval**, while monitoring scrape failures and real variance.

### 5.6. Resource-Protection Limits

Reference configuration example:

~~~yaml
scrape_configs:
  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    sample_limit: 8000
    body_size_limit: 8MB
    extra_scrape_metrics: true
    static_configs:
      - targets:
          - "exampledb-exporter:9187"
~~~

- `sample_limit` caps samples **after metric relabeling**; exceeding it causes the **entire scrape to fail**, resulting in `up=0`.
- `body_size_limit` caps uncompressed response size; exceeding it also fails the scrape.
- `label_limit` plus label name/value length limits mitigate ingestion of oversized labels.
- Limits are guardrails, not substitutes for clean instrumentation. Limits set too low can drop critical scrapes completely.

With `extra_scrape_metrics: true`, inspect headroom via:

~~~promql
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
/
(scrape_sample_limit{job="exampledb-exporter"} > 0)
~~~

Filter `scrape_sample_limit > 0` because **0 means unlimited**, not that the exporter is banned from emitting samples.

Validate configuration with:

~~~bash
promtool check config prometheus.yml
~~~

Run `promtool` from the **same version** as the target server to avoid parser or option mismatches.

## 6. Collection Cost on the Source System

### 6.1. Every Scrape Can Trigger Expensive Queries

A database exporter may run numerous statistics queries per Prometheus scrape. If 3 Prometheus replicas or multiple independent workspaces scrape the same exporter, source query load multiplies silently without DB admins noticing.

Hypothetical example:

- Each scrape runs **8 queries** against the DB.
- Prometheus scrapes every **15 seconds**.
- **2 Prometheus servers** scrape the same exporter.

Stats queries per minute:

\[
8\times\frac{60}{15}\times2 = 64\ \text{queries/minute}.
\]

If each query hits a lightweight system view, cost is negligible. If a query scans huge tables or acquires locks, production impact can be severe. **Never judge an exporter's cost solely by returned sample count.**

When assessing source cost, measure at minimum:

1. Commands/queries/API calls executed per scrape and their execution duration.
2. CPU, disk IO, and lock contention induced on the source system.
3. Total number of Prometheus/agents scraping the same exporter.
4. API quotas and rate limits when reading SaaS or cloud provider APIs.
5. Ability to scope collectors and tune cadence to match source change rate.
6. During errors or timeouts, whether the exporter triggers a **retry storm** or leaks connections.

### 6.2. Scrape-Driven Collection, with Caching Only When Necessary

Prometheus exporter-writing guidance prefers collection **triggered on scrape**, rather than background timers serving unverifiably stale data. For unusually expensive operations, caching can make sense if clearly documented in HELP/docs and paired with a freshness metric.

When caching:

~~~text
# HELP exampledb_last_successful_collection_timestamp_seconds Unix time of the last successful backend fetch.
# TYPE exampledb_last_successful_collection_timestamp_seconds gauge
exampledb_last_successful_collection_timestamp_seconds 1796500000
~~~

Alert on staleness with:

~~~promql
time() - exampledb_last_successful_collection_timestamp_seconds > 120
~~~

120 seconds is an **illustrative threshold**; align it with the exporter's committed refresh interval. Update this timestamp **only when upstream fetching succeeds**; updating it on every `/metrics` request measures response age and hides stale data.

When upstream APIs respond slower than `scrape_timeout`, do not raise timeouts indefinitely. Evaluate freshness-tracked precomputation/caching, slower collector intervals, lighter stats endpoints, or splitting heavy collection into a separate job.

### 6.3. Enable Collectors One at a Time and Measure Before/After

Node Exporter includes collectors disabled by default due to **high cardinality, long runtime, or host resource cost**. When enabling an additional collector:

1. Record baseline `up`, `scrape_duration_seconds`, `scrape_samples_post_metric_relabeling`, `scrape_series_added`, and exporter CPU/RAM.
2. Enable **one** collector on one test host.
3. Inspect `node_scrape_collector_success{collector="..."}` and `node_scrape_collector_duration_seconds{collector="..."}`.
4. Check newly added metrics and labels, especially on hosts with many devices, filesystems, or containers.
5. Compare host, network, TSDB, and scrape-duration impact.
6. Keep the collector only if its incident-detection value justifies its cost.

Disabled collectors do not necessarily emit `node_scrape_collector_success=0`; an absent collector series may simply mean it is turned off. Never assume "collector failed" from absence without knowing expected enabled collectors.

## 7. Optimization Strategies Without Breaking Metric Semantics

| Strategy | Cuts source cost? | Cuts scrape bandwidth? | Cuts TSDB cost? | Risks |
|---|---|---|---|---|
| **Disable unneeded collectors** | Usually yes | Yes | Yes | Loses diagnostic signals |
| **Modify exporter/source to trim metrics & labels** | Possibly | Usually yes | Usually yes | Requires instrumentation edits and testing |
| **Increase scrape interval** | Usually yes | Yes | Yes | Lower time resolution, slower detection |
| **`metric_relabel_configs` drop action** | No | No | Yes | Can accidentally drop needed metrics/rules; payload unchanged |
| **`write_relabel_configs` before remote write** | No | No | Cuts remote storage only | Remote misses data while local TSDB stays unchanged |
| **Reduce histogram buckets/granularity** | Possibly | Usually yes | Usually yes | Higher quantile/SLO estimation error |
| **Keep low-churn labels** | Possibly | Possibly | Yes, lowers cardinality/churn | Loses breakdown dimensions or collides series if over-stripped |
| **Recording rules** | No | No | Adds precomputed series, may cut query CPU | Extra storage and rule-maintenance burden |
| **Sample/body/label limits** | Not directly | Does not avoid work before rejection | Protects against runaway ingest | Causes total scrape failure when exceeded |

**Never use `labeldrop` to "aggregate" series.** If series originally differed only by the dropped label, they collapse onto the exact same metric identity and get rejected as duplicate samples. To aggregate, keep valid series and use PromQL `sum by(...)`; to cut ingestion cost, fix the source or collector so excess series are never emitted.

When an exporter produces tens of thousands of series, optimize based on **each metric group's value to operational questions**: which drive SLOs/paging, which assist debugging, which are needed only during incidents, and which duplicate existing sources.

## 8. Lab: Evaluating Exporters End-to-End

The examples below use **hypothetical service names** on a network with matching DNS resolution. This configuration is instructional material, **not a tested production configuration**; substitute real hostnames, exporter versions, passwords/certificates, and network rules before applying.

### 8.1. Configuring Three Job Types

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          environment: lab

  - job_name: exampledb-exporter
    scrape_interval: 30s
    scrape_timeout: 15s
    sample_limit: 8000
    body_size_limit: 8MB
    extra_scrape_metrics: true
    static_configs:
      - targets: ["exampledb-exporter:9187"]
        labels:
          environment: lab

  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.invalid/healthz
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**Key points:**

- `node-exporter:9100` illustrates Node Exporter; verify enabled collectors and OS support.
- `exampledb-exporter:9187` represents a **hypothetical custom exporter**; `exampledb_*` metric names in this lesson illustrate a metric contract, not guarantees about real PostgreSQL/MySQL exporters.
- The Blackbox job scrapes `blackbox-exporter:9115` while passing the target URL via `__param_target` and copying it to `instance`. Thus `probe_success` reflects the probed target and `up` reflects scraping the probe endpoint.
- `example.invalid` is a placeholder domain; substitute an authorized reachable test endpoint if you want passing probes.
- Enable `sample_limit`, `body_size_limit`, and tight timeouts only after establishing a baseline; overly tight limits cause `up=0` even on healthy exporters.

For database exporters requiring TLS/auth, configure `scheme: https`, `authorization` or `basic_auth`, and `tls_config` to match your setup; never store secrets in target URLs or Git. Exporters should also use **least-privilege read-only credentials** against the measured source.

### 8.2. Checking Endpoints Outside Prometheus

From the same network as Prometheus:

~~~bash
# Check HTTP response and Content-Type via GET.
curl -sS -D - -o /dev/null \
  http://node-exporter:9100/metrics

# Fetch full exposition and run linting/compliance checks.
curl -fsS http://node-exporter:9100/metrics \
  | promtool check metrics --extended
~~~

`promtool check metrics` validates exposition compliance, and `--extended` adds cardinality analysis. It **does not** confirm backend health or value accuracy against the source. Because pipelines can return the exit code of the last command and mask download errors, verify **`curl`'s exit code** separately when failures occur.

Validate Prometheus configuration:

~~~bash
promtool check config prometheus.yml
~~~

Inspect discovery and relabeling results for a job:

~~~bash
promtool check service-discovery prometheus.yml blackbox-http
~~~

`check service-discovery` verifies how targets and labels transform, though it does not replace end-to-end probe tests or live network reachability checks.

### 8.3. Cross-Checking Against Source Truth

For a DB exporter, validate a metric like `exampledb_connections_active` by:

1. Picking a specific instance and point in time.
2. Querying the **official DB statistics view/command** directly using a read-only account (per DBMS docs).
3. Capturing exporter output over the same window.
4. Comparing **units**, **instance/database scope**, and refresh timing, checking for caches, sampling, or filters.
5. On discrepancies, reading the exporter's HELP/TYPE, unit conversions, and exporter/DB versions.
6. Testing edge cases: zero connections, DB offline, revoked permissions, slow queries, and counter resets on restart.

If metrics reflect **different sampling instants**, do not expect exact equality at every moment. Define acceptable tolerances and time-alignment rules before concluding an exporter is wrong.

## 9. PromQL Dashboard for Monitoring Exporter Health and Cost

To evaluate exporters in practice, organize a dashboard by **job** and **instance** with at least these panels:

| Group | Suggested PromQL | Meaning |
|---|---|---|
| Scrape success | `up{job=~"node|exampledb-exporter|blackbox-http"}` | 0/1 per target |
| Scrape duration | `scrape_duration_seconds{job=~"node|exampledb-exporter|blackbox-http"}` | Seconds |
| Sample volume | `scrape_samples_post_metric_relabeling{job=~"node|exampledb-exporter|blackbox-http"}` | Samples per scrape |
| New series added | `scrape_series_added{job=~"node|exampledb-exporter|blackbox-http"}` | New series per scrape |
| Node collector | `node_scrape_collector_success{job="node"}` | 0/1 per collector |
| Blackbox probe | `probe_success{job="blackbox-http"}` | 0/1 per probed target |
| DB source (custom example) | `exampledb_exporter_backend_up{job="exampledb-exporter"}` | 0/1 DB source health |
| DB freshness (custom example) | `time() - exampledb_last_successful_collection_timestamp_seconds` | Data age in seconds |

Illustrative queries:

~~~promql
# Active targets currently present per job.
count by (job) (
  up{job=~"node|exampledb-exporter|blackbox-http"}
)
~~~

~~~promql
# Successfully scraped targets per job.
sum by (job) (
  up{job=~"node|exampledb-exporter|blackbox-http"}
)
~~~

~~~promql
# Maximum scrape duration per target over 30 minutes.
max_over_time(
  scrape_duration_seconds{job="exampledb-exporter"}[30m]
)
~~~

~~~promql
# Failing Node Exporter collectors.
node_scrape_collector_success{job="node"} == 0
~~~

~~~promql
# Blackbox probe failed while exporter scrape succeeded.
(probe_success{job="blackbox-http"} == 0)
and on (job, instance) (up{job="blackbox-http"} == 1)
~~~

~~~promql
# Samples dropped by metric relabeling.
scrape_samples_scraped{job="exampledb-exporter"}
-
scrape_samples_post_metric_relabeling{job="exampledb-exporter"}
~~~

**Never read "no data" as 0.** If `probe_success` or `exampledb_exporter_backend_up` is absent, causes include exporter config, disabled collectors, failed scrapes, or renamed metrics. Comparing `metric==0` **never catches absent series**; check `up` and presence separately.

In Grafana:

- Match panel units (**seconds**, **bytes**, **samples per scrape**) to each metric.
- Label legends by `job`/`instance`; include `collector` for Node Exporter collectors.
- Place a **target count** panel beside the UP ratio so targets disappearing from discovery never go unnoticed.
- Use tables or time series for sample counts and added series, focusing on **post-deploy shifts** and sustained growth.
- Pair technical health panels with user-facing SLO/blackbox panels so healthy scrapes are never mistaken for a healthy service.

## 10. Example Layered Alerting Rules

The rules below are a **reference framework**. Use expressions only for metrics confirmed to exist in your exporter version; specifically, `exampledb_exporter_backend_up` is a hypothetical metric that a custom exporter must define first.

~~~yaml
groups:
  - name: exporter-quality
    interval: 30s
    rules:
      - alert: ExporterScrapeFailed
        expr: up{job=~"node|exampledb-exporter|blackbox-http"} == 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Exporter scrape failed at {{ $labels.instance }}"
          description: "Check target error, timeout, TLS, HTTP, and sample limits."

      - alert: NodeExporterCollectorFailed
        expr: node_scrape_collector_success{job="node"} == 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Collector {{ $labels.collector }} failed on {{ $labels.instance }}"

      - alert: BlackboxEndpointProbeFailed
        expr: |
          (probe_success{job="blackbox-http"} == 0)
          and on (job, instance)
          (up{job="blackbox-http"} == 1)
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Probe to {{ $labels.instance }} failed"

      - alert: ExampleDBSourceUnavailable
        expr: |
          (exampledb_exporter_backend_up{job="exampledb-exporter"} == 0)
          and on (job, instance)
          (up{job="exampledb-exporter"} == 1)
        for: 3m
        labels:
          severity: warning
          team: database
        annotations:
          summary: "DB source collection failed while exporter scrape succeeded"

      - alert: ExampleDBDataStale
        expr: |
          time()
          - exampledb_last_successful_collection_timestamp_seconds{
              job="exampledb-exporter"
            } > 120
        for: 3m
        labels:
          severity: warning
          team: database
        annotations:
          summary: "DB source data has not refreshed in over 120 seconds"
~~~

**Scope and limitations:**

- `for` dampens transient noise; it does not provide no-data detection.
- `up=0` misses when an entire job/target vanishes from discovery and produces no series. Use `absent(up{job="exampledb-exporter"})` for **entire job loss**, or compare target counts against expected inventory.
- `node_scrape_collector_success=0` catches enabled collectors that fail; disabled collectors may emit no series at all.
- `probe_success=0` does not replace `up=0`. A failed exporter scrape leaves `probe_success` without fresh samples.
- The stale rule works only if the exporter **actually emits** `exampledb_last_successful_collection_timestamp_seconds` with the stated semantics.
- The 120-second threshold is illustrative; sources refreshing every 10 minutes need a different threshold.
- Always validate rules with `promtool check rules` and test with realistic data rather than relying solely on YAML syntax checks.

Alert when an entire job loses all targets:

~~~promql
absent(up{job="exampledb-exporter"})
~~~

Reminder: this query **will not detect a single missing target when other targets in the job remain**. Monitor fleets against expected target counts from orchestrators or an independent inventory.

## 11. Testing Reliability and Performance Before Accepting an Exporter

A minimal acceptance test suite can be structured as follows:

| Test case | Simulated condition | Expected evidence |
|---|---|---|
| **Normal startup** | Exporter and backend healthy | `up=1`; valid metrics/HELP/TYPE; stable sample count |
| **Stop exporter** | Endpoint unreachable by Prometheus | `up=0` for target still in discovery; clear scrape error log |
| **Stop DB/source** | Exporter running yet unable to read backend | Per contract: `*_up=0`/scrape error/5xx; no fake zeros |
| **Single collector failure** | Permissions/endpoint fail for one collector | Collector success/error reflects failure; remaining valid metrics preserved per design |
| **Slow source** | Delayed upstream query/API | Duration rises without overloading backend; timeouts/cancellations behave cleanly |
| **Stale cache** | Block source reads across cycles | Age of `last_successful_collection` climbs; dashboards do not mark stale samples fresh |
| **Unexpected dynamic labels** | Rapidly growing ID/object count | Series count/churn rise is observable and bounded or mitigated |
| **Exceed `sample_limit`** | Emit more samples than allowed | Scrape rejected; `up=0` and clear error reported |
| **Exporter upgrade** | Collector added/removed or metric renamed | Dashboards/rules updated after diffing metric contract |
| **Parallel Prometheus scrapers** | Controlled increase in scraper count | DB/API, CPU, and network costs stay within budget |

When running fault tests, use **staging, isolated replicas, or mocks** whenever actions could impact production. Never intentionally bring down a production DB to test an exporter without an approved testing procedure.

### 11.1. Recording an Acceptance Summary

Keep a brief sign-off record per exporter, for example:

| Criterion | Evidence | Result |
|---|---|---|
| Valid endpoint | Output of `promtool check metrics` | PASS/FAIL |
| Metric semantics | Cross-checked against source stats and HELP/TYPE | PASS/FAIL |
| Failure behavior | Tested unreachable/timed-out DB | PASS/FAIL |
| Cache/freshness | Data age and refresh cadence verified | PASS/FAIL |
| Source cost | Query count, CPU/IO, API quota | PASS/FAIL |
| Prometheus cost | Duration, sample count, series count, TSDB baseline | PASS/FAIL |
| Security | TLS, tokens, RBAC/read-only, network policy | PASS/FAIL |
| Dashboards/alerts | SLOs, no-data handling, collector errors, routing | PASS/FAIL |

Never enter numbers or PASS statuses into documentation before measuring in the target environment. This table exists to form an **evidence-backed acceptance contract**.

## 12. Three Decision Scenarios

### Scenario A — Prometheus UP Yet DB Unreachable

- `up=1`.
- `exampledb_exporter_backend_up=0` (defined custom metric).
- `exampledb_connections_active` stops receiving fresh samples.

**Assessment:** Scraping works while DB statistics collection failed. Never report "DB has 0 connections." Check credentials, DB networking, collector logs, and query permissions. Alerts must cover both the scrape layer and the backend layer.

### Scenario B — Node Exporter Has a Slow Collector

- `up=1`.
- `node_scrape_collector_duration_seconds{collector="filesystem"}` climbs.
- `scrape_duration_seconds` approaches timeout.
- After enabling optional collectors, samples and series jump sharply.

**Assessment:** Pinpoint the expensive collector using collector metrics, measure CPU/IO and series counts, and disable or tune it. Avoid merely extending timeouts; if a collector scans too many mounts/devices, fixing collector configuration addresses the root cause.

### Scenario C — Blackbox Target Fails While Exporter Is Healthy

- `up{job="blackbox-http"}=1`.
- `probe_success{job="blackbox-http"}=0`.

**Assessment:** The exporter executed the probe technically and reported that the destination failed its checks. The primary outage alert is `probe_success==0`, while `up==0` signals collection/prober trouble. Across multiple URLs, confirm `instance` identifies the probed target rather than the exporter host.

## 13. Checklist for Choosing and Operating an Exporter

- [ ] Clear justification for using an exporter instead of direct instrumentation.
- [ ] Every exporter has a clear measurement scope; distinct targets are never hidden behind one `instance` confusing counters.
- [ ] Separately track scrape `up`, exporter process health, collector success, and backend/probe success.
- [ ] Tested exporter outage, source outage, collector errors, timeouts, and stale cached data.
- [ ] HELP/TYPE, units, metric types, scope, reset semantics, and label sets are documented.
- [ ] "Unable to collect data" is never emitted as a healthy 0.
- [ ] Cached metrics emit a freshness timestamp updated only upon successful source fetches.
- [ ] No dynamic labels like request ID, user ID, transaction ID, full SQL, or tokens.
- [ ] No `total` series overlapping slice labels that cause `sum()` to double-count.
- [ ] Measured scrape duration, sample count, series churn, DB/API cost, and collector efficiency.
- [ ] `scrape_interval`/`scrape_timeout` chosen from detection needs and actual collection runtime.
- [ ] `sample_limit`, body size, and label limits tuned carefully to avoid widespread scrape failures.
- [ ] Clear understanding of optimizing at source vs. metric relabeling vs. write relabeling.
- [ ] Ran `promtool check metrics --extended` and `promtool check config` matching the target server version.
- [ ] Dashboards/alerts cover both scrape health **and** source data quality.
- [ ] Least-privilege credentials, private metrics endpoints, TLS/auth, and proper secret storage enforced.
- [ ] Baseline captured before and after toggling collectors or upgrading exporter versions to compare cost and metric contracts.

**Conclusion:** A reliable exporter is not the one emitting the most metrics. It is the one emitting the **minimum necessary metrics that are accurate, fresh, semantically clear, and honest about errors**, all within acceptable CPU, IO, API call, bandwidth, series, TSDB, and query budgets. Always evaluate **Prometheus scrape → exporter/collector → source → data & freshness → queries/alerts** before basing operational decisions on a metric.

## References

1. [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/)
2. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
3. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
4. [Prometheus — Jobs and instances: up, duration, and scrape samples](https://prometheus.io/docs/concepts/jobs_instances/)
5. [Prometheus — Configuration reference: scrape limits, timeout, and relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
6. [Prometheus — Promtool: check metrics, check config, and cardinality](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
7. [Node Exporter — Collectors, success, and duration](https://github.com/prometheus/node_exporter)
8. [Blackbox Exporter — Probe metrics and multi-target pattern](https://github.com/prometheus/blackbox_exporter)
9. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)