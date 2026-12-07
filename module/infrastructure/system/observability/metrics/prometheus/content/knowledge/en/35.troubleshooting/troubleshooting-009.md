# High Memory Usage from High Cardinality or Continuous Label Churn

## 1. On-Call Scenario: Prometheus Memory Climbs Despite Flat Request Traffic

A Prometheus server normally using a few GiB of RAM starts climbing steadily in RSS right after an application deployment. Targets still report `up=1`, scrape duration stays under timeout, and SLI dashboards continue rendering. Yet an hour later, GC pressure mounts, queries slow down, the container gets `OOMKilled`, and Prometheus loses data during restarts.

The app just added a metric:

```text
http_requests_total{
  service="checkout",
  route="/orders/123456",
  request_id="request-2026-12-06-0001",
  user_email="student@example.invalid",
  status="200"
} 1
```

Each request carries a `request_id` or an ID-embedded `route`, meaning every request can mint **a brand-new time-series identity**. Prometheus does not merely append samples; it must manage additional series, labels, symbols, chunks, postings/indexes, and WAL records. Series that "vanish" from the exporter after one scrape are not automatically freed from the TSDB Head immediately either.

Within module **OBSERVABILITY_METRICS_PROMETHEUS**—covering scraping, discovery, relabeling, PromQL, label design, recording/alerting rules, TSDB, Grafana, and cardinality—this is a classic incident demanding an evidence-driven workflow: **contain blast radius → measure series counts/churn → isolate job/metric/label → fix at source → verify memory and observability stay healthy**.

### Lesson Objectives

After this lesson, you can:

1. Distinguish **standing cardinality**, **series churn**, sample ingestion rate growth, and alternative memory drivers.
2. Read `prometheus_tsdb_head_series`, `prometheus_tsdb_head_series_created_total`, `prometheus_tsdb_head_series_removed_total`, `prometheus_tsdb_head_chunks`, and `scrape_series_added`.
3. Analyze `process_resident_memory_bytes`, Go heap metrics, container memory/cgroup usage, and GC to avoid false conclusions.
4. Query `/api/v1/status/tsdb` to identify top metric families, label names, and label-value pairs without dumping PII.
5. Estimate order-of-magnitude series bounds and classic histogram/label multipliers.
6. Recognize churning labels such as `request_id`, `session_id`, `user_id`, raw URLs, Pod UIDs, build SHAs, and dynamic resource attributes.
7. Separate target relabeling, metric relabeling, write relabeling, and `sample_limit`.
8. Build a Docker Compose lab running **RAW reference Prometheus** and **PROTECTED filtered Prometheus** side-by-side against a purely synthetic exporter.
9. Design dashboards, recording/alerting rules, capacity budgets, regression tests, and on-call runbooks.
10. Know when adding RAM/sharding makes sense vs when instrumentation must be fixed instead of throwing hardware at it.

**Scope boundaries:** this lesson focuses on **memory growth driven by series counts and churn**, while always checking alternative drivers (query memory, heap retention, TSDB replay, dashboards, native histograms, remote-write queues). Never assume every RSS climb comes from labels.

## 2. Series Identity: Why a Varying Label Mints New Series

In Prometheus, **metric name plus exact label values** forms a time series's identity. Example:

```text
checkout_requests_total{service="checkout",route="/orders/{id}",code="2xx"} 120
checkout_requests_total{service="checkout",route="/orders/123",code="2xx"} 1
checkout_requests_total{service="checkout",route="/orders/124",code="2xx"} 1
```

The first series uses a **stable route template**. The next two represent separate strings even if engineers treat them as one logical endpoint. When `route` embeds a GUID or fresh customer ID per request, labelset counts scale with business transactions rather than operational endpoints.

### Upper-Bound Series Estimation Formula

For a metric carrying independent labels:

\[
N_{\text{series}}\leq \prod_{i=1}^{k}|\text{values}(label_i)|.
\]

Suppose 100 instances × 30 route templates × 5 status codes × 4 HTTP methods:

\[
100\times30\times5\times4=60{,}000\ \text{series}
\]

for **one family** if every combination occurs. Adding a `user_id` label with 10,000 values pushes the Cartesian upper bound to **600 million** series. Remember this is a **Cartesian product upper bound**, not a claim every tuple appears; verify live series via TSDB status.

### Why Cardinality Does Not Equal Request Throughput

- A single Counter `http_requests_total{service="checkout"}` can increment **1 million times/sec** while remaining just one time series.
- Conversely, 100 metric samples/sec each stamped with a fresh `request_id` generate **100 series/sec**.
- Raw request throughput shifts Counter values; **label-space growth** expands TSDB structural footprints.
- For Histograms, each label combination fans out across bucket series, multiplying costs.

## 3. Distinguishing High Cardinality from High Churn

**High cardinality**: a huge number of distinct series reside in the TSDB Head or are queried—for example, 500,000 combinations across `pod,route,method,status`.

**High churn**: new series are continually created while older ones stop emitting or get cleaned up from Head—for example, every 10 seconds an exporter emits 100 fresh `request_id` values that never reappear.

| Pattern | Head series | `rate(series_created_total)` | Common issue |
| --- | --- | --- | --- |
| 100,000 fixed series scraped steadily | High yet stable | Low post-warmup | Baseline sizing of large environments |
| 100 series rotating `request_id` each minute | Climbs toward plateau | Continuously high | Churn, memory/index/WAL overhead |
| Deployments churning random Pod labels continually | Spikes on overlap then drops | Spikes per rollout | Dynamic service discovery / Pod churn |
| Traffic doubles with unchanged labels | Nearly flat | Low | CPU/sample ingestion, not series growth |
| 100 heavy RAM dashboard queries | Head series stable | Low | Query execution allocations/cache |
| Remote write outage inflating queues | Head series stable | Low | Queue/WAL backlog/retry pressure |

**Series churn remains dangerous even when Head series plateaus.** Old series linger in Head for their lifecycle window while fresh series arrive; once Head cleanup catches up, both `created_total` and `removed_total` run high while total Head series hovers flat.

### Series Lifecycle Model

```mermaid
flowchart LR
  SRC["App / exporter\nchanging labels"] --> SCRAPE["Scrape payload"]
  SCRAPE --> RELABEL["Metric relabel"]
  RELABEL --> HEAD["TSDB Head\nseries + chunks + indexes"]
  HEAD --> WAL["WAL / checkpoint"]
  HEAD --> BLOCK["TSDB blocks / compaction"]
  RELABEL --> CREATED["head_series_created_total ↑"]
  HEAD --> REMOVED["head_series_removed_total ↑\nas series expire"]
  HEAD --> MEM["RAM / RSS / mmap"]
```

Notice from the flow: series creation triggers as ingestion hits a new labelset; the exporter **stopping emission** on the next poll **does not immediately free TSDB structures**.

## 4. Linux/Container Warning Signs

Signals frequently appearing together:

- `process_resident_memory_bytes` climbs steeply while container `working_set`/cgroup usage approaches limits.
- `prometheus_tsdb_head_series` climbs or oscillates heavily.
- `rate(prometheus_tsdb_head_series_created_total[5m])` stays elevated continuously.
- `scrape_series_added` spikes on specific jobs/instances.
- WAL/Head chunks, GC CPU, and startup replay durations increase.
- Query latency degrades; remote-write queues back up if throughput saturates.
- Logs report `OOMKilled`/GC pressure, ingestion limits exceeded, slow Head compaction, or failed scrapes.
- TSDB Status reveals one metric family holding disproportionate series or a label name with extreme distinct values.

### Separate Signals from Proof

**Rising RSS alone never proves cardinality growth.** Go runtimes retain reserved heap spans for reuse; memory-mapped chunks and page caches also skew resident totals. Container cgroup usage can rise from filesystem page cache or sidecars rather than Prometheus live heap objects.

Causality requires **time correlation** (deployment/scrape/creation rate/RSS/heap), **specific origin proof** (TSDB status/labelset), and **controlled churn reduction** (canary/filter/exporter fix) followed by verification.

## 5. Core Metrics to Inspect First

| Metric | Type/unit | Meaning and caveats |
| --- | --- | --- |
| `prometheus_tsdb_head_series` | Gauge, series | Active Head series count, not series in **the latest scrape alone** |
| `prometheus_tsdb_head_series_created_total` | Counter, series | Cumulative Head series created since startup; take `rate`/`increase` |
| `prometheus_tsdb_head_series_removed_total` | Counter, series | Cumulative Head series removed; **not** real-time exporter disappearances |
| `prometheus_tsdb_head_chunks` | Gauge, chunks | Active chunks in Head; tied to memory and mmap/chunk lifecycle |
| `scrape_series_added` | Gauge per target, series/scrape (approx.) | Estimated new series per scrape; not a cumulative Counter |
| `scrape_samples_scraped` | Gauge per target, samples | Raw samples emitted by exporter in one scrape |
| `scrape_samples_post_metric_relabeling` | Gauge per target, samples | Samples remaining after metric relabeling |
| `process_resident_memory_bytes` | Gauge, bytes | Process RSS; cross-check against cgroup/heap |
| `go_memstats_heap_alloc_bytes` | Gauge, bytes (if exposed by runtime/collector) | Live heap allocations; Go metrics vary across versions |
| `go_memstats_heap_inuse_bytes` | Gauge, bytes (if present) | In-use heap spans, not identical to RSS |
| `up` | Gauge 0/1 | 1: scrape succeeded; 0: failed; absent: dropped or no data |

**There is no universal "bytes per series" constant.** Series with long labels, dense chunks, and large postings differ from compact series; Prometheus/Go versions, native histograms, exemplars, and retention windows also shift footprints.

## 6. Rapid PromQL Diagnostic Suite

### A. Active Series in Head

```promql
prometheus_tsdb_head_series
```

### B. Series Creation Rate

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Unit is **series/s**; multiply by 60 for series/min:

```promql
60 * rate(prometheus_tsdb_head_series_created_total[5m])
```

### C. Series Removal Rate

```promql
rate(prometheus_tsdb_head_series_removed_total[5m])
```

### D. Net Creation vs Removal Trend

```promql
rate(prometheus_tsdb_head_series_created_total[15m])
-
rate(prometheus_tsdb_head_series_removed_total[15m])
```

This yields only an **approximate net rate** across counters over a shared window; it need not match exact derivatives of `prometheus_tsdb_head_series` due to compaction/truncation/GC cadences.

### E. Targets Generating New Series

```promql
topk(
  10,
  scrape_series_added{job!=""}
)
```

`scrape_series_added` is a per-scrape gauge—never wrap it in `rate(scrape_series_added[5m])` as if it were a Counter. To inspect sustained creation over 15 minutes:

```promql
topk(
  10,
  avg_over_time(scrape_series_added[15m])
)
```

### F. Raw vs Post-Metric-Relabeling Sample Counts

```promql
scrape_samples_scraped
-
scrape_samples_post_metric_relabeling
```

Both gauges normally share `job/instance` labels. Their difference confirms how many samples filters dropped—**without proving** surviving samples carry low cardinality.

## 7. TSDB Status API: Pinpointing the Exploding Family/Label

Prometheus exposes:

```text
GET /api/v1/status/tsdb?limit=20
```

Key fields:

| Field | Contents |
| --- | --- |
| `headStats.numSeries` | Series count in the Head block |
| `headStats.chunkCount` | Chunk count in Head |
| `seriesCountByMetricName` | Top metric names by series count |
| `labelValueCountByLabelName` | Top label names by distinct value count |
| `memoryInBytesByLabelName` | Total **label value string length** per label name, NOT total RSS consumed by that label |
| `seriesCountByLabelValuePair` | Top `label=value` pairs by number of carrying series |

Example against synthetic lab data:

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/status/tsdb?limit=20'
```

This endpoint returns **at most N entries per group** (default 10, max typically 10,000 per docs), never enumerating every label value. It can strain large TSDBs; invoke with bounded limits and proper authorization. Because responses reveal metric/label schemas and topology, keep JSON outputs restricted to authorized operators.

### Interpreting Output Accurately

A massive `seriesCountByMetricName` entry for `demo_request_by_id_total` proves **one metric family** dominates series counts.

A huge `labelValueCountByLabelName` for `request_id` points to extreme distinct values; yet distinct value counts **do not directly equal series count**, since one ID may span multiple metrics/jobs or multiply with extra labels.

`memoryInBytesByLabelName` is not a breakdown of Go heap or TSDB structures per label. It sums value lengths while ignoring index/postings/chunk overhead; never sum it up expecting to reconcile against `process_resident_memory_bytes`.

`seriesCountByLabelValuePair` measures how many series carry one fixed pair, not a **complete cardinality report** across every variant of a label. For a per-request `request_id` where each ID appears once, top pairs get crowded out by `job/service` tags while `labelValueCountByLabelName` cleanly flags `request_id`.

Official docs: https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats

## 8. Process RAM vs Container Cgroup Memory

During incidents, never divide instantaneous RSS by `head_series` and claim "each series costs X bytes." Prometheus memory spans distinct pools:

```mermaid
flowchart TB
  APP["Prometheus process"] --> HEAP["Go heap\nSeries / indexes / query objects"]
  APP --> MM["Mmap chunks, index files\naddress space / resident pages"]
  APP --> OTHER["Stacks, runtime, buffers\nWAL / networking"]
  CG["Container cgroup memory"] --> APP
  CG --> CACHE["Page cache / kernel accounted memory"]
  QUERY["PromQL queries / Grafana"] --> HEAP
  CHURN["Series creation / labels"] --> HEAP
  SCRAPE["Scrape + WAL chunks"] --> OTHER
```

### A. RSS vs Working Set

`process_resident_memory_bytes` tracks resident pages mapped into the Prometheus process. Docker/Kubernetes/cAdvisor report broader **cgroup memory** metrics encompassing filesystem page caches, so container `working_set` does not equal Go heap. Compare matching PIDs, containers, and cgroup limits before concluding "Prometheus exhausted all RAM."

### B. Go Heap Allocated vs Reserved

`go_memstats_heap_alloc_bytes` (when exposed by your Prometheus/collector build) measures live heap objects per Go runtime semantics; `go_memstats_heap_sys_bytes` often exceeds allocated bytes. Go GC frees objects without **immediately returning every OS memory page**. Consequently, stopping churn often drops live heap earlier than RSS returns to baseline.

### C. Memory-Mapped Chunks and Query Pressure

Prometheus TSDB mmaps chunk and index blocks, so RSS/page-cache dynamics diverge from Go heap objects. Broad regex selectors or `histogram_quantile` across millions of series trigger sharp transient heap spikes even while `prometheus_tsdb_head_series` stays flat.

### D. Garbage Collection

Go GC burns extra CPU whenever short-lived allocations surge. Never tweak `GOGC`/`GOMEMLIMIT` blindly to "treat" instrumentation minting millions of series: GC tuning **cannot erase root cardinality**. Check actual cgroup limits and allocations before touching GC knobs.

### Diagnostic Triage Table

| Signal | Likely driver | Verification |
| --- | --- | --- |
| Head series ↑, created rate ↑, RSS ↑ | Cardinality / churn | TSDB top metrics, per-target added |
| Head series flat, query spikes, short RSS/heap spikes | Query allocations | Active queries, query logs, request stats |
| Head series flat, queue ↑, RSS ↑ | Remote-write buffers | Queue metrics and receiver health |
| Post-restart RSS starts low then climbs fast | Head replay + ongoing churn | WAL replay logs, created rate, Head series |
| Heap allocated drops yet RSS stays elevated | Reserved spans / mmap / page cache | GC and cgroup metrics, observe trends |
| Container memory ↑ without matching RSS ↑ | Page cache or sibling container processes | Cgroup breakdown / container list |

## 9. Capacity Math: Sample Rate Differs from Series Count

Suppose each target exposes `10,000 series` scraped every 15s:

\[
10{,}000/15 \approx 667\ \text{samples/s}.
\]

Across 100 identical targets, active footprint approaches `1,000,000 series` at `≈66,667 samples/s`. Yet if every scrape replaces 10,000 old labelsets with 10,000 **brand-new labelsets**, **sample rate stays identical** while churn adds ~667 new series/s per target—forcing TSDB to allocate new metadata and retain dying entries until cleanup.

### Scope Every Memory Estimate Carefully

\[
\text{RAM overhead}\approx
\text{live/head series structs}
+\text{chunks/indexes}
+\text{query/remote buffers}
+\text{runtime/filesystem effects}.
\]

Never treat a generic rule of thumb like "2 KiB/series" as a binding SLA. Benchmark synthetic payloads mirroring your actual label lengths, histograms, scrape intervals, retention, query mix, and Prometheus version; record steady-state **RSS/`head_series`** strictly as an **observed system ratio** rather than a universal constant.

### How Classic Histograms Multiply Series

A classic histogram with 12 finite buckets plus `+Inf`, `_sum`, and `_count` generates **15 series per labelset** (excluding extra exporter metadata).

Across 100 pods × 20 routes × 4 status classes × 15:

\[
100\times20\times4\times15=120{,}000\ \text{series}.
\]

Adding `user_id` with 1,000 observed IDs per combination explodes upper bounds to 120 million—an **order-of-magnitude warning** proving user-level dimensions do not belong in Prometheus labels.

## 10. Why Label Churn Easily Slips Past Code Reviews

Common broken instrumentation:

```python
# DO NOT DO THIS — creates a new label value on every request.
counter.labels(
    path=request.path,
    request_id=request.headers.get("X-Request-ID"),
    user_id=request.user.id,
).inc()
```

The hazard lies in **label cardinality**, not label naming. `route` looks harmless, yet populating `"/orders/927487"` instead of `"/orders/{order_id}"` generates unbounded distinct values.

### Typical Unbounded Sources

| Label/source | Dangerous values | Proper design |
| --- | --- | --- |
| `path` | `/users/123/orders/456` | Router template `/users/{id}/orders/{id}` |
| `request_id`/`trace_id` | UUID per request | Controlled tracing/exemplars, **never series labels** |
| `session_id`/`user_id` | Per-user or per-session IDs | Aggregate metrics by route/status/service |
| `error` | Raw exception strings embedding IDs | Bounded `error_type`/`reason_category` enum |
| `sql` | Raw SQL containing literals | Controlled operation class / query template ID |
| `pod_uid`/`container_id` | Rotates every rollout/restart | Restrict strictly where essential; scope relabeling |
| `git_sha`/`build_id` | Replicated onto every series per deploy | Single low-cardinality `build_info` metric |
| `url_query` | Tokens, search terms, page IDs | Omit from metrics completely (security leak too) |
| OTel `resource attributes` | Dynamic device/user/session fields promoted | Explicit allowlist of operational attributes |
| Kubernetes `labelmap` | Blanket-copying Pod labels/annotations | Explicit allowlist (`namespace,app`) with review |

**Privacy and performance point to the exact same design:** per-user and per-request details belong in access-controlled, retention-bounded logs, traces, or analytics stores—not the Prometheus label index.

## 11. Separating Exporter Churn from Discovery Churn

Two distinct paths mint fresh series:

**A. Exporter labels shift:** target `instance="checkout:8080"` stays unchanged while each scrape outputs new `request_id` or raw path labels. `scrape_series_added` stays high despite static `job/instance`.

**B. Target labels shift:** Kubernetes Pod names/UIDs, ports, nodes, or `service discovery` metadata churn; stable application metrics inherit changing target labels and create new series. Rolling deployments create overlapping old/new targets and continuous target churn.

### Check Whether Targets Truly Churned

```promql
count by (job) (up)
```

Counts active instant targets without seeing **targets deleted from discovery** absent an expected inventory. Inspect:

```text
GET /api/v1/targets
GET /api/v1/targets/metadata
GET /api/v1/status/config
```

And check UI `Status → Service Discovery` to audit relabeling rules. An overly greedy `labelmap` copying Pod metadata multiplies cardinality across *every metric emitted by that target*, not just one family.

### Why Never Blindly Drop `pod`/`instance`?

Prometheus relies on identity labels to separate independent Counters. Dropping `instance` across targets sharing `service/route/status` triggers **duplicate series ingestion collisions** and corrupts Counter resets. For service-level totals, aggregate in a **bounded producer metric** with valid semantics or keep distinct raw series and use **PromQL recording rules** after `rate()` (noting ingested raw series still consume memory).

## 12. Three Intervention Points and Their Exact Scope

| Change location | Prevents local TSDB creating unsafe series? | Trade-offs |
| --- | --- | --- |
| **App/exporter**: template routes, drop `request_id` | **Yes, optimal** | Needs code edit/release; preserves sound semantics |
| **Target relabel** `relabel_configs` | Blocks noisy target metadata and drops unwanted targets | Cannot edit labels inside exporter payloads |
| **Metric relabel** `metric_relabel_configs` | **Yes**: drops unsafe families/samples pre-TSDB | Still pays HTTP scrape + parse cost; watch collisions |
| **Remote write relabel** `write_relabel_configs` | **No**: local TSDB already ingested | Shrinks outbound remote copies only |
| **Recording rules** post-ingest | **No**: raw series stay in Head | Adds derived aggregates for fast querying |
| **Grafana transforms** | **No** | Visual transformation only; raw index untouched |
| **Shortening retention** | **No new-series block** | Trims disk history; fails to stop ingress churn |

### Safe Emergency Filter When Exporter Patching Takes Time

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_request_by_id_total'
        action: drop
```

This filter **drops the entire unsafe metric family** prior to TSDB ingestion. In the lab below we run **RAW** (unfiltered) alongside **PROTECTED** (filtered) to compare cleanly. If the business still needs total request counts, the producer must emit a separate **safe aggregate Counter** free of `request_id`.

### `labeldrop` Does Not Sum Values

Suppose an exporter outputs:

```text
requests_total{service="checkout",request_id="a"} 1
requests_total{service="checkout",request_id="b"} 1
```

Applying `labeldrop request_id` collapses both onto `requests_total{service="checkout"}` within the same scrape. Prometheus **will not sum them to 2**; instead it triggers duplicate sample/ingest errors. Dropping the entire unsafe family is semantically far safer while awaiting exporter fixes.

## 13. `sample_limit` and Label Limits: Guardrails, Not Smart Filters

Prometheus supports per-job scrape limits, for example:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    sample_limit: 20000
    label_limit: 20
    label_name_length_limit: 120
    label_value_length_limit: 200
    body_size_limit: 10MB
    static_configs:
      - targets: ["checkout-exporter:8000"]
```

Per current docs, `sample_limit` checks sample counts **post metric relabeling**; exceeding it **fails the entire scrape**, rather than silently keeping the first 20,000 samples. `label_limit` and length limits also abort scrapes. `body_size_limit` caps uncompressed response size before parse/ingest (exact behavior varies by version).

### Pitfalls of Overly Tight Limits

- Targets flip to `up=0`, wiping dashboards and alerts for critical metrics too.
- `sample_limit` cannot stop **cross-scrape series churn** when each poll emits only a handful of constantly changing labelsets.
- Metric relabeling can keep post-filter counts under `sample_limit` while the exporter still burns CPU and bandwidth serializing junk.
- Every limit requires **alerts**, runbooks, and budgets—never rely on limits instead of instrumentation reviews.

### `target_limit` and `keep_dropped_targets`

When discovery explodes across pods/nodes, `target_limit` caps accepted targets; `keep_dropped_targets` bounds retained metadata in memory for dropped targets. Neither strips `request_id` from exporter payloads—apply the right control to the right source.

## 14. Why Lowering Retention Will Not Fix RAM Immediately

Prometheus holds recent ingestion in the TSDB **Head** (backed by WAL/chunks) before compacting to persistent blocks. Retention time/size controls long-term block deletion; it is **not a pre-ingestion labelset filter**.

During continuous label churn:

1. Each fresh labelset allocates a time series in Head.
2. Old data stays in Head/blocks across its compaction lifecycle.
3. Even once an exporter stops emitting old labelsets, Head does not drop structs instantaneously.
4. Prometheus reclaims structures during Head compaction/truncation and GC, so memory drops **after a lag**.
5. While new series keep arriving, RAM, WAL, and indexes keep growing.

**Never slash `--storage.tsdb.retention.time` from 15d to 1h expecting RSS to plunge in 60 seconds.** That wipes historical incident baselines without halting churn.

### Never Wipe WAL/TSDB to "Fix" Active Ingestion Growth

Deleting TSDB volumes and restarting drops series/heap **temporarily** until the same exporter restarts minting IDs, while destroying incident forensics. Reserve destructive TSDB operations strictly for approved backup/recovery procedures, never cardinality containment.

Reference: https://prometheus.io/docs/prometheus/latest/storage/

## 15. Recording Rules and Aggregation Help Queries, Not Ingestion

A sound recording rule:

```yaml
groups:
  - name: checkout-traffic
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, route, status_class) (
            rate(http_requests_total[5m])
          )
```

dramatically accelerates dashboards and trims query CPU. However, **raw `http_requests_total` carrying every `request_id` and raw route** already ingested into TSDB; recording rules only add **additional** derived series.

### Never Aggregate Counters Before `rate`

Avoid:

```promql
rate(
  sum by (service) (
    http_requests_total
  )[5m:]
)
```

Subqueries execute yet **summing before `rate`** hides independent instance resets. Always write:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Still, when a raw family attaches a fresh ID per request, individual series contain almost zero samples and `rate` is meaningless anyway—fix instrumentation at the source.

## 16. Incident Mindset: Contain Without Destroying Observability

When Prometheus nears its memory limit, restarting blindly is not step one. First evaluate **how to preserve critical telemetry** and proximity to OOM.

### Priority Order

1. **Stabilize:** check instance/Pod, cgroup limit, headroom, scrape/query health, and alerting coverage.
2. **Locate source:** inspect Head series/created rate, top metric families/label names, and per-target `scrape_series_added`.
3. **Block new churn:** patch exporter if fast; otherwise use `metric_relabel_configs` to **drop the full unsafe family** on the offending job.
4. **Preserve SLIs/SLOs:** ensure safe traffic, error, latency, and `up` metrics stay intact.
5. **Confirm recovery:** created rate drops cleanly, Head series stabilizes; watch RSS/heap drop gradually across Head truncation/GC.
6. **Prevent recurrence:** enforce label contracts, budgets, CI negative tests, canary gates, limits, and ownership.

### When Is Adding RAM Appropriate?

If headroom sits at single digits right before OOM, **temporarily raising limits or sharding** buys time under change approval. Yet if churn grows linearly with request IDs, no sensible RAM size suffices permanently—more RAM never slows series creation per second.

### When Is Reducing Query Pressure Appropriate?

If Head series stays steady while RSS spikes solely when Grafana evaluates `{__name__=~".+"}` or massive joins, tame expensive queries using `--query.max-samples`, timeouts, concurrency limits, and dashboard optimization instead of dropping healthy application metrics. That belongs to query performance tuning, not cardinality churn.

## 17. Hands-On Lab: Two Prometheus Servers Scraping One Churning Exporter

This lab runs **one shared synthetic Python exporter** scraped by two isolated Prometheus instances:

- **RAW** (`127.0.0.1:9091`): ingests every series, including an intentionally churning fake `request_id` metric.
- **PROTECTED** (`127.0.0.1:9090`): uses `metric_relabel_configs` to drop the **entire unsafe metric family** pre-TSDB while retaining operational metrics.

```mermaid
flowchart LR
  E["Python synthetic exporter\n100 fake request IDs / 10s"] -->|"scrape"| R["Prometheus RAW\n:9091"]
  E -->|"scrape"| P["Prometheus PROTECTED\n:9090"]
  R --> RM[("TSDB RAW\nseries_created ↑\nhead_series ↑")]
  P --> F["metric_relabel\nDROP request_by_id"]
  F --> PM[("TSDB PROTECTED\nseries near stable")]
  RM --> Q["TSDB Status + PromQL\nCompare"]
  PM --> Q
```

### Lab Outcomes to Verify

1. The exporter emits only ~**100 request-ID labelsets per scrape** (plus safe metrics), yet rotating all **100 labels every 10s** generates roughly **600 new series/min** in RAW.
2. RAW Head series climbs continually because expired labelsets linger in Head before cleanup.
3. PROTECTED scrapes cleanly, preserving `demo_http_requests_total` and `demo_queue_depth` while excluding `demo_request_by_id_total`.
4. PROTECTED still sees ~102 in `scrape_samples_scraped`, while `scrape_samples_post_metric_relabeling` drops cleanly—proving relabeling **does not shrink exporter wire payloads**.
5. TSDB status differences appear starkly within minutes even when short-lab RSS noise blurs exact MiB overhead.

### Safety Guardrails

- Strictly synthetic `LAB-000123-0042` identifiers—**zero** real UUIDs, emails, account IDs, or production logs.
- Prometheus ports bind strictly to loopback; exporter host port stays unpublished.
- No remote write, no Alertmanager notifications, no production volume mounts.
- Admin delete/lifecycle APIs stay disabled; verification uses read-only APIs exclusively.
- **Never** crank series counts to millions to "test OOM"; lab constants keep resource usage safe for local machines.

## 18. Lab Directory Layout and Component Versions

On a host with Docker Compose V2:

```bash
mkdir -p prometheus-cardinality-triage-lab/exporter
mkdir -p prometheus-cardinality-triage-lab/config
cd prometheus-cardinality-triage-lab
```

Structure:

```text
prometheus-cardinality-triage-lab/
├── compose.yaml
├── exporter/
│   └── exporter.py
└── config/
    ├── raw.yml
    ├── protected.yml
    └── alerts.yml
```

| Component | Image | Role |
| --- | --- | --- |
| Exporter | `python:3.12-alpine` | Pure Python stdlib emitting synthetic labels |
| Prometheus RAW | `prom/prometheus:v3.5.0` | Observes TSDB series growth |
| Prometheus PROTECTED | `prom/prometheus:v3.5.0` | Verifies pre-ingest filtering |

Image tags are **illustrative**, not claims of latest/hardened security status; pin digests and review versions for real environments. Files below are **for learners to create inside their lab directory**; authoring this lesson leaves the repository untouched outside assigned docs.

## 19. Python Exporter Generating Bounded Churn

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()
EPOCH_SECONDS = 10
SERIES_PER_EPOCH = 100


def exposition():
    elapsed = max(0, int(monotonic() - START))
    epoch = elapsed // EPOCH_SECONDS
    lines = [
        "# HELP demo_http_requests_total Stable aggregate request counter.",
        "# TYPE demo_http_requests_total counter",
        'demo_http_requests_total{service="checkout",route="/orders/{id}",status_class="2xx"} '
        + str(10 * elapsed),
        "# HELP demo_queue_depth Stable queue gauge.",
        "# TYPE demo_queue_depth gauge",
        'demo_queue_depth{service="checkout",queue_role="processing"} 3',
        "# HELP demo_request_by_id_total Synthetic high-churn anti-pattern.",
        "# TYPE demo_request_by_id_total counter",
    ]

    for i in range(SERIES_PER_EPOCH):
        # Strictly synthetic per-epoch ID, unrelated to real requests.
        synthetic_id = f"LAB-{epoch:08d}-{i:04d}"
        lines.append(
            'demo_request_by_id_total{service="checkout",'
            f'request_id="{synthetic_id}"'
            "} 1"
        )

    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        payload = exposition()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Verify Exporter Semantics

- `demo_http_requests_total` stays **one stable series** incrementing roughly 10/s.
- `demo_queue_depth` is a **steady Gauge** at 3 (never run `rate` to read current queue depth).
- `demo_request_by_id_total` exposes **100 active series at any instant**, rotating every 10s to 100 fresh labelsets fixed at 1—unsuitable for business `rate` calculations.
- Across a minute, roughly 600 **unique** request-ID series appear steadily (± startup/scrape phase alignment). That is **churn**, distinct from sending thousands of samples in a single payload.
- Prefix `LAB-` confirms purely synthetic test data free of customer PII.

### Why Avoid Emitting Thousands of IDs Per HTTP Request?

The lesson demonstrates **series identity**. Generating millions of labels per poll risks OOM and disk exhaustion on developer laptops without adding insight beyond what `created_rate` and TSDB status already show clearly.

### Separate Client Traffic from Synthetic Counters

`demo_http_requests_total` scales off Python process uptime, **not** live user clicks, resetting whenever the container restarts. Per-ID Counters stay 1 solely to demonstrate cardinality churn.

## 20. Two Prometheus Configs: RAW vs PROTECTED

### A. Create `config/raw.yml`

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prom-raw:9090"]

  - job_name: demo-churn
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

RAW omits filtering **strictly as a synthetic reference setup**. Never mirror an unfiltered setup against production exporters emitting PII, secrets, or real request IDs.

### B. Create `config/protected.yml`

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prom-safe:9090"]

  - job_name: demo-churn
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_request_by_id_total'
        action: drop
```

One unsafe family drops cleanly while safe metrics survive. Because `metric_relabel_configs` spares Prometheus-generated `up`, both RAW and PROTECTED keep `up{job="demo-churn"}=1`.

### Do Not "Hide" Unsafe Exports Behind Metric Relabeling Permanently

The exporter still renders raw `/metrics` containing fake IDs; PROTECTED merely stops ingesting them. Permanent production remediation fixes instrumentation and protects exporter endpoints. Metric relabeling acts as **emergency containment or policy enforcement**, never permission for code to keep emitting user IDs.

### What If Total Request Counts Were Missing?

Here `demo_http_requests_total` already exists cleanly. If a broken exporter emitted *only* the per-ID family without an aggregate Counter, **never strip `request_id` via `labeldrop` hoping it yields total requests**; patch the exporter or insert a proper semantic aggregator upstream.

## 21. Lab Alerts for Churn and OOM Risk

Create `config/alerts.yml`, shared by both Prometheus servers:

```yaml
groups:
  - name: synthetic-cardinality
    interval: 15s
    rules:
      - alert: PrometheusHeadSeriesChurnHighLab
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{
              job="prometheus-self"
            }[1m]
          ) > 5
        for: 2m
        labels:
          severity: warning
          scenario: synthetic-churn
        annotations:
          summary: "Prometheus is minting many new series"
          description: "Inspect /api/v1/status/tsdb and scrape_series_added"

      - alert: PrometheusHeadSeriesAboveLabBudget
        expr: |
          prometheus_tsdb_head_series{
            job="prometheus-self"
          } > 2000
        for: 1m
        labels:
          severity: warning
          scenario: synthetic-cardinality
        annotations:
          summary: "Head series count exceeded demo budget"
```

### Why These Two Rules Measure Different Things

- **ChurnHighLab** watches creation speed >5/s; at ~10 series/s from the exporter, RAW fires post-warmup while PROTECTED stays quiet.
- **HeadSeriesAboveLabBudget** checks standing Head size >2,000, catching static high-cardinality growth too—run **both** together to choose the right fix.
- `5/s` and `2,000` are **lab-only demo values**, never production SLOs or budgets.
- Recording rules also increment Head series in real clusters (unused here).

**Alertmanager is omitted**, so alerts surface under `/api/v1/alerts` without external notifications. Shorter lab runs see Pending before Firing; inspect raw expressions first.

### Production Needs More Than RSS Alone

Production alerting combines:

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
prometheus_tsdb_head_series
```

```promql
process_resident_memory_bytes
```

alongside cAdvisor/Kubernetes **container memory vs limit** and external `up` checks—since a dead Prometheus cannot fire self-alerts.

## 22. Docker Compose with Isolated TSDB Volumes

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prom-raw:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/raw.yml:/etc/prometheus/prometheus.yml:ro
      - ./config/alerts.yml:/etc/prometheus/alerts.yml:ro
      - tsdb-raw:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --storage.tsdb.retention.time=24h
    depends_on:
      - demo-exporter

  prom-safe:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/protected.yml:/etc/prometheus/prometheus.yml:ro
      - ./config/alerts.yml:/etc/prometheus/alerts.yml:ro
      - tsdb-safe:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --storage.tsdb.retention.time=24h
    depends_on:
      - demo-exporter

volumes:
  tsdb-raw:
  tsdb-safe:
```

### Why Separate Named Volumes?

RAW and PROTECTED require **wholly independent TSDB storage directories**; sharing a TSDB directory corrupts files and blurs filtered vs unfiltered results. Compose scopes `tsdb-raw` and `tsdb-safe` cleanly per project.

### What This Lab Does Not Claim

- Runs one test exporter and two test Prometheus containers—**not** a production HA architecture.
- Does not measure exact per-version MiB/series overhead; RSS carries runtime noise.
- Does not enforce tight RAM caps to force destructive OOM on student workstations.
- `depends_on` skips readiness probing, so initial polls may briefly record `up=0`.
- Binds strictly to loopback; localhost Compose ports never substitute for production TLS/auth.

## 23. Validate Configs and Rules Before Startup

Inside `prometheus-cardinality-triage-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-raw \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-safe \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-raw \
  check rules /etc/prometheus/alerts.yml
```

Fix any non-zero exit before starting. `promtool check config` verifies syntax/schema only—it cannot prove exporter payload safety or flat RAM usage.

### Launch

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=60 demo-exporter
docker compose logs --tail=80 prom-raw
docker compose logs --tail=80 prom-safe
```

### Readiness Checks

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
```

`/-/ready` returning 200 never guarantees cardinality budgets are healthy—always check **Head series trends** and **TSDB top labels**.

### Inspect Container Exposition Safely

```bash
docker compose exec demo-exporter python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode()[:2500])'
```

Prints strictly the **first 2,500 characters** of synthetic output, showing `demo_request_by_id_total` carrying `request_id="LAB-..."`. Never dump production payloads containing PII or secrets to consoles or public tickets.

## 24. Measurement 1: Compare Head Series and Creation Rate

Open both Prometheus UIs:

- RAW: `http://127.0.0.1:9091`.
- PROTECTED: `http://127.0.0.1:9090`.

Run **identical PromQL** on each after self-scrapes settle:

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

```promql
rate(
  prometheus_tsdb_head_series_created_total{
    job="prometheus-self"
  }[1m]
)
```

```promql
rate(
  prometheus_tsdb_head_series_removed_total{
    job="prometheus-self"
  }[5m]
)
```

```promql
prometheus_tsdb_head_chunks{job="prometheus-self"}
```

### Order-of-Magnitude Expectations

| Signal | RAW | PROTECTED |
| --- | --- | --- |
| Head series | Climbs as each epoch introduces fresh IDs | Mostly self-metrics + stable demo series |
| Created rate | ~**10 unique series/s** from unsafe family plus baseline noise | Low post-warmup |
| Removed rate | Initially **0** prior to Head cleanup | Low |
| Head chunks | Climbs with new series/chunks | Mostly steady |
| RSS | Higher trend, yet noisy under short-run GC/mmap | Close to RAW in brief tests |

These are **theoretical expectations**, not executed test measurements. If RAW Head series stays flat, confirm the exporter epoch advances over time, target `up=1`, no accidental `metric_relabel_configs` copy-paste, and sufficient observation duration.

### Watch Startup Window Lag

`rate(...[1m])` needs **at least two samples**. Immediately after startup it returns empty; wait a few minutes for steady-state comparisons. Prometheus also initializes internal metrics on boot, giving PROTECTED a brief initial created bump before settling.

## 25. Measurement 2: Isolate Offending Jobs with `scrape_series_added`

On RAW:

```promql
scrape_series_added{job="demo-churn"}
```

With the exporter rotating 100 IDs every 10s under 5s scrapes, polls landing in fresh epochs spike near **100**, alternating with near-0 polls (phase-dependent). On PROTECTED, the unsafe family drops pre-ingest so `scrape_series_added` stays near 0 post-warmup.

Smooth poll-to-poll jitter with:

```promql
avg_over_time(
  scrape_series_added{job="demo-churn"}[2m]
)
```

Never wrap `scrape_series_added` in `rate()`—it is a **per-scrape gauge, not a Counter**. In production:

```promql
topk(
  20,
  avg_over_time(scrape_series_added[15m])
)
```

pinpoints targets steadily adding series. For ephemeral targets leaving discovery rapidly, inspect SD/release metadata and expected inventories alongside.

### Caution Reading Head Created Rate

`prometheus_tsdb_head_series_created_total` is emitted at **TSDB Head scope** covering every scrape job, recording rule, and ingestion path—it **never carries the application job label causing churn**. Its `job="prometheus-self"` tag identifies Prometheus's self-scrape job, not the culprit exporter. Isolate source jobs using `scrape_series_added`, TSDB top families, and target configs.

## 26. Measurement 3: TSDB Status Top Metrics and Labels

Query both RAW and PROTECTED:

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/status/tsdb?limit=10'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=10'
```

### RAW: One Dominant Family Appears

After several epochs:

```json
{
  "status": "success",
  "data": {
    "headStats": {
      "numSeries": 2650,
      "chunkCount": 3200,
      "minTime": 1760000000000,
      "maxTime": 1760000600000
    },
    "seriesCountByMetricName": [
      {"name": "demo_request_by_id_total", "value": 2400}
    ],
    "labelValueCountByLabelName": [
      {"name": "request_id", "value": 2400}
    ]
  }
}
```

**Numbers strictly illustrate response shape** after a few minutes; actual counts and timestamps vary by scrape alignment, startup metrics, and `limit`. Live JSON also returns `memoryInBytesByLabelName` and `seriesCountByLabelValuePair`. Never paste sample mock numbers claiming live observations.

### PROTECTED: Unsafe Family Absent

`seriesCountByMetricName` on PROTECTED omits `demo_request_by_id_total` when built cleanly with the filter enabled, and `request_id` disappears from `labelValueCountByLabelName`. Still, if a production PROTECTED instance ingested unsafe metrics *prior* to filtering, legacy series persist in Head/blocks until lifecycle cleanup—never mistake an empty instant query for deleted TSDB history.

### Avoid Leaking Sensitive Values in Production Debugging

Instead of dumping `/api/v1/label/user_email/values` into Slack, rely on **cardinality counts and label keys** from TSDB status, redacted logs, and source instrumentation reviews. Lab `LAB-...` values are purely synthetic; production enforces full privacy policies.

## 27. Measurement 4: Confirm Sample Drop Post-Relabeling

On each instance:

```promql
scrape_samples_scraped{job="demo-churn"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-churn"}
```

```promql
scrape_samples_scraped{job="demo-churn"}
-
scrape_samples_post_metric_relabeling{job="demo-churn"}
```

RAW retains pre ≈ post (~102 samples: 100 unsafe + 2 stable, excluding Prometheus internal scrape metrics), while PROTECTED scrapes ~102 pre-filter and retains ~2 stable post-filter. Units are **samples per scrape**, not bytes or cumulative series.

### Why Wire Traffic Stayed Unchanged

PROTECTED still fetches and parses `/metrics`, since metric relabeling runs **after scraping and parsing**. Those 100 fake IDs still traverse the Compose network. True exporter CPU/bandwidth relief and PII suppression require **patching instrumentation** so unsafe families are never serialized.

### Watch for Overly Aggressive Drops

If `scrape_samples_post_metric_relabeling` drops to 0 on PROTECTED when `demo_http_requests_total` should survive, your regex stripped too much or scraping failed. Check `up`, `metric_relabel_configs`, and raw exposition cleanly.

## 28. Measurement 5: Confirm Business Metrics Remain Intact

On both RAW and PROTECTED:

```promql
demo_queue_depth{job="demo-churn"}
```

Expect Gauge = **3**.

```promql
sum by (service) (
  rate(demo_http_requests_total{job="demo-churn"}[1m])
)
```

Expect roughly **10 requests/s** per script logic once ≥2 samples exist (varying slightly by integer truncation and scrape timing). This **stable Counter** preserves throughput visibility even after dropping the per-ID family.

### Never Compute Throughput from Per-Request Counters

```promql
rate(demo_request_by_id_total[1m])
```

is useless for total throughput: each per-ID series emits barely once or twice at value 1 before vanishing, and disappears entirely on PROTECTED. Total throughput must come from a **properly aggregated Counter**.

### Acceptance Criteria for Filtering

1. `up{job="demo-churn"}=1`.
2. `demo_queue_depth` and `demo_http_requests_total` continue updating in PROTECTED.
3. `demo_request_by_id_total` **never enters** the fresh PROTECTED TSDB.
4. `scrape_series_added` and `head_series_created_total` stop climbing due to the churn family.
5. `scrape_samples_post_metric_relabeling` drops accurately by the unsafe sample count.
6. **Raw exporter itself stays flagged unsafe**, preserving tracking until patched at source.

## 29. Follow-Up Experiment: Why RSS Does Not Drop Immediately When Churn Stops

To observe Head retention directly, students can **stop the exporter** after a few minutes:

```bash
docker compose stop demo-exporter
```

On RAW, `up{job="demo-churn"}` drops to `0` while configured scrapes fail. `prometheus_tsdb_head_series_created_total` stops climbing rapidly, yet `prometheus_tsdb_head_series` **does not drop instantaneously**: old labelsets stay inside the Head block.

### What Happens When an Exporter Stops?

- Prometheus stops ingesting new series from it, yet TSDB retains chunks/indexes in Head until compaction/truncation triggers.
- `process_resident_memory_bytes` may **stay elevated** due to Go runtime heap spans, mmap, and page caches.
- `prometheus_tsdb_head_series_removed_total` lags behind exporter shutdown.
- PromQL lookback/range queries continue seeing recent historical data briefly.
- `up` and scrape failure signals separate "churn fixed cleanly" from "exporter died."

### When Is a Fix Truly Validated?

**Never** declare victory simply because creation rate drops to zero after killing the exporter—that is a **telemetry outage**. A fix succeeds only while the producer **remains UP and emitting valid business SLIs** with dynamic ID creation stopped.

Restart the exporter:

```bash
docker compose start demo-exporter
```

Because `exporter.py` seeds epochs from process uptime, synthetic IDs restart from epoch 0 and may temporarily overlap old lab labels—avoid reading lifetime unique counts across exporter restarts here.

## 30. Testing `sample_limit` in Lab to Prevent Misconceptions

**Inside Compose lab only**, add to RAW's `demo-churn` job:

```yaml
sample_limit: 50
```

Because the exporter emits ~**102 samples** post-relabeling (>50), **the entire scrape fails**, driving `up` to `0` after a controlled reload/restart.

### Why Not Rely on `sample_limit` to "Cure" Cardinality?

1. It wipes **safe business metrics** alongside unsafe ones from the same target.
2. It fails to catch **cross-scrape churn** emitting just a few rotating IDs per poll.
3. It creates blind spots instead of cutting serialization cost upstream.
4. Limits require alerts for scrape failures rather than silent dropping.
5. It leaves raw payloads and high-cardinality SDK contracts intact.

Restore valid RAW config and check with `promtool` before restarting. Because `--web.enable-lifecycle` stays off here, file edits alone do not hot-reload—use controlled container restarts post-validation. Never force production scrapes to breach limits as an experiment.

### Comparing `sample_limit` vs `metric_relabel_configs`

PROTECTED drops the unsafe family **before post-relabeling `sample_limit` evaluation**, leaving only ~2 safe samples so `sample_limit: 50` scrapes cleanly. Even so, keep regex drops targeted and tested rather than blanketing every job.

## 31. Proper Instrumentation Fixes and Migration Plan

### A. Replace Per-Request Labels with Aggregate Counters

**Avoid:**

```python
request_counter.labels(
    request_id=request.headers.get("X-Request-ID"),
    path=request.url.path,
    user_id=request.user.id,
).inc()
```

**Prefer:**

```python
request_counter.labels(
    service="checkout",
    route="/orders/{order_id}",
    method="GET",
    status_class="2xx",
).inc()
```

This pseudo-code shows the intended schema (real Python `prometheus_client` Counters pre-declare label names at initialization). Populate `route` directly from router templates rather than fragile post-hoc number regexes that miss non-numeric IDs.

### B. Keep Deep Debugging Intact via Traces/Logs

Use retention-bounded, access-controlled **traces and structured logs** for single-request inspection. Keep Prometheus metrics focused on:

- Total requests by route template / status class.
- Duration histograms by route template / status class.
- Errors grouped by finite reason/category enums.
- Queue depth by queue role / service.
- Low-cardinality `build_info` deployment markers.

Ensure IDs inside traces/logs also follow redaction, authorization, and retention controls.

### C. Canary Using a New Safe Metric Name

When changing schemas alters semantics, emit a **new safe aggregate metric** alongside the legacy one under protected canary rules:

1. Drop the legacy unsafe family pre-ingest on target backends.
2. Validate counts/rates of the new aggregate metric in staging.
3. Cut over dashboards, recording rules, and alerts to the new metric.
4. Remove the unsafe metric from exporter code.
5. Monitor creation rates and raw exposition post-release.
6. Handle historical PII/secrets in TSDB/WAL/backups per security policy if sensitive data leaked.

**Never** sum both legacy and new families together during migration, doubling traffic counts.

## 32. Kubernetes: Pod Churn and `labelmap` Can Multiply the Whole TSDB

Kubernetes discovery attaches temporary metadata:

```text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_uid
__meta_kubernetes_pod_label_app_kubernetes_io_name
__meta_kubernetes_pod_label_team
__meta_kubernetes_pod_annotation_build_sha
```

`__meta_*` labels stay temporary unless promoted. A wildcard rule copies volatile metadata onto every series:

```yaml
# AVOID when Pod labels contain arbitrary values:
relabel_configs:
  - action: labelmap
    regex: __meta_kubernetes_pod_label_(.+)
```

### Replace with Explicit Allowlists

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace

  - source_labels: [__meta_kubernetes_pod_label_app_kubernetes_io_name]
    target_label: app
```

Keep strictly labels **required to separate series cleanly and route alerts**. Avoid stripping `instance` overly aggressively and colliding Pod Counters—always verify resulting target labels in `/api/v1/targets`.

### Pod Names Churn Naturally During Rollouts

Every Deployment rollout rotates `pod`/`instance`, generating expected transient churn. Correlate created rates against rollout schedules before alerting on any new series.

### Watch `keep_dropped_targets`

`keep_dropped_targets` retains dropped-target metadata in memory for debugging, and huge SD inventories carry footprint too. Audit target counts alongside TSDB Head series whenever discovery scales sharply.

## 33. OpenTelemetry, Remote Write, and Histograms: Three Cardinality Multipliers

### A. OTel Resource Attribute Promotion

Promoting every OTel resource attribute in Collector or Prometheus OTLP receivers copies `k8s.pod.uid`, `service.instance.id`, `container.id`, `request.id`, or custom tenant keys onto every series identity.

**Fix:** maintain a tight reviewed allowlist (`service.name`, `service.namespace`, `deployment.environment.name`, `k8s.cluster.name`) and avoid unguarded `promote_all_resource_attributes`. Check `target_info` emission and strip unbounded attributes in the SDK/Collector cleanly.

### B. Remote Write Does Not Shrink Local Head Memory

`write_relabel_configs` filters solely **outbound copies**. Local Prometheus still pays Head/WAL/index costs for everything passing `metric_relabel_configs`. During remote outages, retry queues and WAL backlogs compound local RAM pressure.

### C. Histogram Buckets Multiply Labelsets

A classic histogram with 10 finite bounds plus `+Inf`/`_sum`/`_count` creates **13 series per labelset**. Across 1,000 session IDs × 20 routes × 10 instances:

\[
1000\times20\times10\times13=2{,}600{,}000\ \text{series}
\]

for **one histogram family**. Native histograms pack buckets efficiently into single samples yet **still fail if dynamic user/session labels mint brand-new series identities**, still adding native bucket and remote-write overhead.

### Architectural Takeaway

Switching classic→native histograms, pausing remote write, or piling on Grafana recording rules never cures per-request dynamic labels. **Fix the series identity contract first.**

## 34. Dashboards and Alerts for Series Growth and Churn

An on-call dashboard tracks along one timeline:

| Panel | PromQL / source | Purpose |
| --- | --- | --- |
| Current Head series | `prometheus_tsdb_head_series` | Total active Head cardinality |
| Series created/s | `rate(prometheus_tsdb_head_series_created_total[5m])` | Ingress churn rate |
| Series removed/s | `rate(prometheus_tsdb_head_series_removed_total[5m])` | Head cleanup pace |
| Head chunks | `prometheus_tsdb_head_chunks` | Chunk count lifecycle |
| RSS | `process_resident_memory_bytes` | Resident memory footprint |
| Go heap | `go_memstats_heap_alloc_bytes` (if exposed) | Live heap allocations/GC |
| Top series-adding targets | `topk(10,avg_over_time(scrape_series_added[15m]))` | Offending scrape targets |
| Raw vs post-relabel samples | `scrape_samples_scraped` / `...post_metric_relabeling` | Filter efficiency |
| Target scrape health | `up`, `scrape_duration_seconds` | Confirm observability intact |
| Top TSDB families/labels | `/api/v1/status/tsdb` | Root-cause drilldown |
| Pod/cgroup memory | Container memory vs limit & OOMs | Immediate OOM risk |
| Deployment events | CD/Helm/K8s audit log | Correlate rollout timing |

### Budget-Calibrated Alerts

Illustrative PromQL only (not ready-made production rules):

```promql
rate(prometheus_tsdb_head_series_created_total[10m]) > 100
```

```promql
prometheus_tsdb_head_series > 1000000
```

`100 series/s` and `1,000,000 head series` are **examples requiring calibration** per cluster size, shard budget, and expected deployment bursts.

### Never Paper Over Missing Self-Metrics with `or vector(0)`

When Prometheus crashes, self-metrics go absent. Filling absent with 0 tells on-call churn dropped to zero while the server is dead. Monitor `up` and expected instances externally.

### Query Logs and `pprof` Follow Initial Head Checks

When RSS climbs despite flat Head series, consult version-matching **Prometheus query logs** and protected `pprof`/heap profiles to catch massive queries/allocations—protecting outputs carefully since profiles leak labels, URLs, and topology.

## 35. 10-Step Runbook: Troubleshooting Cardinality/Churn Memory Spikes

### Quick Triage Matrix

| Observation | Priority branch | Mistake to avoid |
| --- | --- | --- |
| Head ↑ + created/s ↑ + RSS ↑ | High cardinality / churn | Bumping RAM without checking source |
| Head flat + created/s high + removed/s high | Steady-state high churn | Assuming plateau means healthy |
| Head ↑ + created/s low | Standing cardinality growth; check baseline/retention | Wiping WAL to cut series |
| Head flat + RSS spikes with Grafana queries | Query allocations | Dropping healthy app metrics |
| Head flat + remote queue ↑ | Remote-write backlog/memory | Widening queues indefinitely |
| Post-release created/s jumps | Instrumentation/label/SD regression | Skipping deploy diff |
| Brief bump during rolling rollout | Normal overlapping old/new Pod churn | Declaring permanent churn prematurely |
| `scrape_series_added` high on one job | Target-specific payload churn | Blaming self-scrape metrics |
| High `scrape_samples_scraped`, low `series_added` | High static volume, stable labels | Misdiagnosing as churn |
| `up=0` after adding `sample_limit` | Scrape rejected over limit | Treating rejection as clean filtering |
| `labeldrop` causes ingest errors | Collision after stripping identity label | Summing dropped series blindly |
| Queries empty while TSDB Head large | Stale/historical/index retention | Claiming data vanished |

### Step 1 — Assess Urgency

Check cgroup limits, `OOMKilled` counts, query latency, scrape health, alerting coverage, and external monitors. If OOM is imminent, prepare controlled mitigation (dropping unsafe metric family, capping query concurrency, temporary memory bump, or planned sharding).

**Never** impulsively restart or wipe TSDB/retention while incident evidence is still needed.

### Step 2 — Pin Target Process and Time Window

Record `cluster,environment,job,instance,pod`, Prometheus version, memory limit, symptom start time, deployments, and recent scrape config edits. In HA setups, connect directly to the affected replica rather than going through a load balancer.

### Step 3 — Gather TSDB and Memory Evidence

Query:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
rate(prometheus_tsdb_head_series_removed_total[5m])
```

```promql
process_resident_memory_bytes
```

alongside `prometheus_tsdb_head_chunks`, Go heap, and cgroup metrics. Capture **before-and-after deployment timelines**, never a lone point.

### Step 4 — Isolate Offending Metrics and Labels

Query `GET /api/v1/status/tsdb?limit=20` via authorized access to read `seriesCountByMetricName`, `labelValueCountByLabelName`, and `memoryInBytesByLabelName` without dumping PII values. Pair with:

```promql
topk(20,avg_over_time(scrape_series_added[15m]))
```

If many new targets appeared, inspect `/api/v1/targets`, service discovery, and relabel configs rather than stopping at one exporter.

### Step 5 — Classify Cardinality Driver

Identify category:

- **Per-request/PII labels:** `request_id`, `user_id`, raw URL, `session_id`.
- **Deployment identity churn:** Pod UID, build SHA, container ID, node/target labels.
- **Exporter buckets/cardinality:** histogram buckets × routes/statuses/instances.
- **OpenTelemetry resource promotion:** unbounded resource attributes entering labels.
- **Query/remote buffers:** flat Head with memory spent in queries/queues.

Fix as close to the origin as possible: instrumentation, Collector, target relabel, metric relabel, global rules, or query limits.

### Step 6 — Contain Safely

When an unsafe high-churn family backs no irreplaceable critical SLO, temporarily **drop the entire family** pre-ingest via `metric_relabel_configs`. Preserve KPIs via proper upstream aggregate metrics. Validate with matching `promtool`, reload via authorized mechanisms, and **avoid** blanket `labeldrop` risking Counter collisions.

### Step 7 — Confirm Critical Metrics Survived

Check `up`, `scrape_samples_scraped`/`scrape_samples_post_metric_relabeling`, `rate(requests_total)`, error/latency SLIs, and alert health. Roll back immediately if filters blind key KPIs.

### Step 8 — Monitor Gradual Recovery

Expected post-containment trajectory:

1. `scrape_series_added` drops on offending targets.
2. `rate(head_series_created_total)` falls after scrape/self-scrape delay.
3. `head_series` stops climbing and trends down once Head compaction/truncation runs.
4. `process_resident_memory_bytes`/Go heap taper asynchronously alongside GC and query load.
5. `up` and core SLIs stay steady.

**Never demand RSS drop within 2 minutes** while Head/Go runtime retain historical structs. Still, if `created_rate` remains high, re-check config reloads and secondary churn sources.

### Step 9 — Handle History, Capacity, and Security

If PII or secrets entered metrics, engage security/incident procedures across TSDB/WAL/backups/remote stores and rotate exposed credentials. If approved stable series exceed capacity, adjust scrape scope, remote/write paths, or functional sharding cleanly rather than invoking destructive admin APIs.

### Step 10 — Postmortem and Regression Prevention

Document timeline, offending family/label, pre/post creation rates, Head/RSS curves, SLO impact, root cause, regression tests, owner, rollback plan, and alert budgets. Gate CI/staging on explicit label allowlists and cardinality tests so deployments stop repeating incidents.

## 36. Edge Scenarios and How to Separate Them

### Scenario A — High Head Series While `scrape_series_added` Sits Near Zero

The cluster may hold **hundreds of thousands of stable standing series** whose creation finished long ago—or remote write, OTLP, or recording rules mint series invisible to `scrape_series_added`. Check top TSDB families, remote ingest paths, and Head lifecycle rather than assuming cardinality is safe just because churn is zero.

### Scenario B — High `created_total` While Head Series Plateaus

Steady churn paired with ongoing Head cleanup (`created/s ≈ removed/s`) stabilizes total Head count while burning heavy CPU, index, and WAL I/O. Track per-job baselines via `scrape_series_added` and source identity.

### Scenario C — Sudden `scrape_samples_scraped` Jump After SDK Upgrade

Framework/exporter upgrades add default metrics, denser histogram bounds, or new static dimensions. With **stable labelsets**, this represents a one-time step increase in standing cardinality rather than unbounded churn—review new families and size capacity accordingly rather than cutting retention.

### Scenario D — Query Memory Spikes During Dashboard Hours

`prometheus_tsdb_head_series` stays flat and creation rate stays low, yet RSS jumps whenever users fire broad regexes, `group_left`/`group_right` joins, or `histogram_quantile` across millions of series. Inspect query logs/profiling safely, tune `--query.max-samples`/timeouts/concurrency, and optimize PromQL instead of blaming instrumentation.

### Scenario E — Remote-Write Queues Balloon During WAN Outages

Remote-write retries and WAL backlogs expand sender RAM/disk while local Head stays level. Inspect release-specific `prometheus_remote_storage_*` metrics and size queues/WAL durability thoughtfully without endless buffer growth.

### Scenario F — Kubernetes Rolling Deploy Triggers Brief Series Burst

Rolling updates run old and new Pods concurrently, temporarily climbing `created/s` as `pod`/`instance` shift until old Pods terminate. Expected unless `created/s` stays elevated for hours from crash loops, autoscaler thrash, `labelmap`, or dynamic exporter labels.

### Scenario G — Histogram p95 and Memory Climb Together

Finer bucket bounds multiply series cleanly once without creating ongoing churn—until combined with per-request `route`/`request_id`, which **multiplies the hazard**. Audit `_bucket` families and `labelValueCountByLabelName` to align bucket granularity around SLOs free of raw URLs.

### Scenario H — Offending Label Missing from `/status/tsdb` Top 10

`limit=10` cuts off long tails; a label with 15,000 distinct values can rank #12 on huge servers. Query `limit=50` or `100` carefully and audit exporter schemas rather than pulling `/api/v1/label/request_id/values` into public tickets.

### Scenario I — Head Remains High Right After Applying Metric Relabeling

Filters block only **new samples**; already-ingested series stay in Head until compaction/truncation. Verify `created_rate` dropped, post-relabel sample counts dropped, and active config loaded properly before waiting out Head cleanup.

### Scenario J — Stopping the Exporter Stabilizes Memory

Killing a broken exporter drops creation rate to zero and stops RSS climbing, yet drops `up=0` and blinds critical SLIs. Never mark outages as fixes; targets must stay **UP emitting safe labels**.

## 37. Regression Testing When Fixing Label Contracts

### A. Allowed-Label Contract Table

Define allowed schemas per metric family:

| Family | Allowed labels | Forbidden/unbounded labels |
| --- | --- | --- |
| `http_requests_total` | `service,method,route,status_class` | `request_id,user_id,raw_path` |
| `http_request_duration_seconds` | `service,method,route,status_class,le` (classic) | `session_id,trace_id,full_url` |
| `process_queue_depth` | `service,queue_role,region` | `order_id,task_payload` |
| `build_info` | `service,version` (budgeted) | `commit_per_request`, raw config |
| `exporter_errors_total` | `service,error_category` | `exception_message,customer_email` |

Checking label keys alone misses GUIDs stuffed inside `route`; verify **values match router templates**, count distinct values, and enforce upper bounds.

### B. Synthetic Fixture Tests

1. Replay 1,000 synthetic HTTP requests carrying 1,000 unique IDs.
2. Assert `http_requests_total` series counts do not grow linearly with request IDs.
3. Assert stable metric names, types, and labelsets across scrapes 1, 2, and 3.
4. Assert total Counter equals +1,000 and histogram `_count` aligns.
5. Feed edge routes with Unicode, GUIDs, emails, and query params confirming collapse to templates or `unmatched`.
6. Run canary Prometheus scrapes checking `scrape_series_added` and Head creation rate post-warmup.
7. Test upgrades, Kubernetes metadata relabeling, OTel transforms, and rollbacks.
8. Never log real IDs or PII into CI artifacts or traces.

### C. Prometheus Preflight and Runtime Checks

```bash
promtool check config prometheus.yml
promtool check rules alerts.yml
```

`promtool` checks YAML/PromQL syntax rather than exporter memory or live cardinality; pair it with separate schema/fixture load tests and `promtool test rules` using synthetic inputs to guard alerts against false negatives.

### D. Measurable Acceptance Criteria

Example criteria for a small service post-canary:

```text
Desired metric contract:        /orders/{order_id}, not /orders/<id>
Known stable series families:   42
Unexpected dynamic labels:      0
Added series per scrape:        near 0 after warm-up
Head series growth from app:    bounded by known rollout churn
Stable Counter rate:            remains correct
Alerting:                       still has traffic/error/latency SLIs
Verdict:                        PASS only with evidence
```

Numbers above illustrate **hypothetical acceptance baselines**; calibrate per cluster/service baseline without setting quotas so tight critical alerts go blind.

## 38. Practice Exercises with Answers

All exercises use **synthetic metric/label data**. No production Prometheus access or customer label dumps are required.

### Exercise 1 — Determine Series Identity

Do two samples sharing `requests_total` with different `request_id` values belong to one time series?

**Answer:** **No**. Metric name + complete labelset define identity; changing any single label value mints a new series.

### Exercise 2 — Does a Fast-Climbing Counter Mean High Cardinality?

A single Counter climbs 0 → 10 million in 1 minute with fixed labels. Are there 10 million series?

**Answer:** **No**. It remains one series updated frequently; cardinality counts **distinct labelsets**, not Counter magnitudes or request volume.

### Exercise 3 — Order-of-Magnitude Math

100 instances × 30 routes × 5 status codes × 4 methods. Upper bound of series for one Counter family?

**Answer:** `100 × 30 × 5 × 4 = 60,000 series` if every combination exists; actual live count may be lower.

### Exercise 4 — Adding User ID

Adding `user_id` with 10,000 distinct values across every tuple in Exercise 3 raises the upper bound to what?

**Answer:** `60,000 × 10,000 = 600,000,000 series`—a mathematical upper bound showing why it must never be deployed.

### Exercise 5 — Churn vs Standing Cardinality

Both servers hold 300,000 Head series. Server A shows `created_rate ≈ 0/s`; Server B shows `created_rate ≈ 500/s` and `removed_rate ≈ 500/s`. Which suffers churn?

**Answer:** **B**; total Head count plateaus while creation and cleanup churn heavily. Server A holds standing cardinality needing capacity without ongoing churn evidence.

### Exercise 6 — Head Series Metric

Which metric reports series currently held in TSDB Head?

**Answer:** `prometheus_tsdb_head_series` (distinct from series seen in the **latest scrape alone** or historical disk blocks).

### Exercise 7 — Series Creation Rate Query

Write PromQL measuring new series created per minute on a Prometheus server.

**Answer:**

```promql
60 * rate(prometheus_tsdb_head_series_created_total[5m])
```

This Counter tracks **TSDB level**, carrying no label identifying the originating application job.

### Exercise 8 — Difference Between Creation and Removal Rates

`created_rate = 80/s` and `removed_rate = 50/s`. Does Head series climb strictly by exactly 30/s every second?

**Answer:** **Not strictly exact**. `~30/s` estimates net series event rate over that window; the `head_series` gauge follows Head compaction/truncation/scrape cadence independently, so inspect `head_series` directly too.

### Exercise 9 — Top Target Churn

Which per-target metric estimates new series added on each scrape, and should you run `rate()` on it?

**Answer:** `scrape_series_added`, a **per-scrape gauge**. Never wrap in `rate()` like a Counter; use `avg_over_time`/`topk` to isolate churning targets.

### Exercise 10 — Why High Sample Counts Do Not Prove High Churn

An exporter steadily emits 100,000 fixed series per scrape while `scrape_series_added` stays near 0 post-startup. Interpretation?

**Answer:** Large **sample throughput and standing cardinality** without ongoing churn; scale capacity/scrape intervals rather than assuming dynamic IDs purely from sample count.

### Exercise 11 — Diagnosing via TSDB Status

In `/api/v1/status/tsdb`, which field lists top metric names by series count, and which lists distinct value counts per label name?

**Answer:** `seriesCountByMetricName` and `labelValueCountByLabelName`. Pair with `headStats.numSeries` and `seriesCountByLabelValuePair` for full distribution context.

### Exercise 12 — Does `memoryInBytesByLabelName` Equal RSS?

TSDB status reports `memoryInBytesByLabelName: 1000000` for one label. Does that prove that label uses exactly 1 MB of RSS?

**Answer:** **No**. It measures API-computed string lengths for label values while omitting Go structs, postings, chunks, mmap/page cache, and runtime overhead—never add it as resident RAM.

### Exercise 13 — Can Target Relabeling Drop Exporter Payload Labels?

`relabel_configs` only handles `__meta_kubernetes_pod_label_*`, while the exporter emits `metric{request_id="LAB-A"}`. Will target relabeling strip `request_id`?

**Answer:** **No**. Target relabeling acts pre-scrape on target metadata, leaving exporter payload labels untouched. Fix the producer or apply `metric_relabel_configs` pre-TSDB.

### Exercise 14 — Does Metric Relabeling Stop Local Ingestion?

`metric_relabel_configs` drops the full family `demo_request_by_id_total`. Will new series from that family still enter TSDB Head?

**Answer:** **No**, assuming config reloaded cleanly and no alternate ingest path feeds it. The raw exporter still transmits the bytes, and previously ingested series linger until Head/retention cleanup.

### Exercise 15 — Remote Write Filtering

You add `write_relabel_configs` dropping an unsafe family. Does local TSDB Head memory shrink because local ingestion skips it?

**Answer:** **No**. Local ingestion finishes before remote-write relabeling runs; only outbound remote copies get filtered.

### Exercise 16 — `labeldrop` Collisions

Two samples: `counter{request_id="a"} 1` and `counter{request_id="b"} 1`. After `labeldrop request_id`, can Prometheus automatically sum them into `counter=2`?

**Answer:** **No**. Both collide on identical metric name + labelset, causing duplicate ingestion errors; `labeldrop` never aggregates. Emit a true aggregate Counter upstream or drop the unsafe family.

### Exercise 17 — Does `sample_limit` Truncate or Fail?

Exporter emits 102 samples post-metric-relabeling against `sample_limit: 50`. Does Prometheus keep the first 50?

**Answer:** **The entire scrape fails** per configuration docs, flipping `up` to 0 rather than keeping 50 samples. Pair limits with alerting so critical metrics are never lost silently.

### Exercise 18 — Lab Unique Series Rate

Exporter rotates 100 fresh `request_id` labelsets every 10s. Expected new-series rate on RAW assuming few missed scrapes?

**Answer:** `100 / 10 = 10 series/s` ≈ `600 series/min` of **unique labelsets** for the unsafe family, distinct from total samples/s.

### Exercise 19 — Sample Counts Across RAW vs PROTECTED

Exporter emits 100 unsafe ID series plus 1 aggregate Counter and 1 Gauge per scrape; PROTECTED drops the unsafe family. Expected `scrape_samples_post_metric_relabeling`?

**Answer:** RAW ≈ `102`, PROTECTED ≈ `2` (excluding self-generated scrape metrics), while `scrape_samples_scraped` stays ~102 on both.

### Exercise 20 — Interpreting RSS in a 2-Minute Lab

RAW Head series grew by ~1,200 yet RSS nearly matches PROTECTED. Does that prove series consume negligible RAM?

**Answer:** **No**. A few hundred/thousand series hide under baseline RSS, Go heap spans, mmap, and cache noise in brief labs; Head series and creation rate prove cardinality impact directly. Benchmark footprint over longer runs with matching workloads/versions.

### Exercise 21 — Is Stopping the Exporter a Fix?

After `docker compose stop demo-exporter`, creation rate drops to 0. Is churn resolved?

**Answer:** **No**. Stopping the exporter blinds telemetry (`up=0` and missing SLIs). True fixes keep the exporter **running and emitting safe Counters/Gauges** with zero dynamic ID churn.

### Exercise 22 — Why Has Head Count Not Dropped Right Away?

Two minutes after dropping an unsafe family in metric relabeling, new series stop appearing yet `prometheus_tsdb_head_series` stays elevated. Did the filter fail?

**Answer:** **Insufficient evidence to claim failure.** Legacy Head series/chunks persist across Head lifecycle until compaction/truncation; verify `scrape_series_added`, `rate(head_series_created_total)`, and post-relabel counts dropped while waiting for cleanup.

### Exercise 23 — Does Shrinking Retention Cure Churn?

A team cuts `--storage.tsdb.retention.time` from 15d to 1d because Head series rises every scrape. Does this help?

**Answer:** Retention mainly governs **persistent historical block cleanup**, failing to block fresh series entering Head while erasing operational history.

### Exercise 24 — Queries Driving RSS Spikes

Head series and creation rate stay flat, yet RSS jumps whenever Grafana fires huge queries. Should we blame dynamic labels immediately?

**Answer:** **No**. Inspect transient query allocations, concurrency, protected query logs/`pprof`, `--query.max-samples`/timeouts, selectors, vector matching, and cgroup metrics.

### Exercise 25 — Remote-Write Queue Memory Growth

The remote-write receiver goes down; local Head stays flat while sender memory climbs. Where should investigation go?

**Answer:** Remote-write queues, backlogs, retries, WAL shipping, and receiver throughput via version-matching `prometheus_remote_storage_*` metrics—never confuse queue memory with label churn.

### Exercise 26 — Kubernetes `labelmap`

What risk comes from `action: labelmap` matching `__meta_kubernetes_pod_label_(.+)`?

**Answer:** Promotes every Pod label onto every scraped series—including volatile build SHAs, deployment hashes, or arbitrary tags—multiplying target cardinality. Use explicit allowlists and review Kubernetes manifests.

### Exercise 27 — Classic Histogram Multiplication Factor

A classic histogram uses 10 finite buckets. How many series does each labelset create, and how many across 1,000 labelsets?

**Answer:** `10 + 1(+Inf) + 1(sum) + 1(count) = 13 series/labelset`, totaling **13,000 series** before extra metadata. Combining with per-request IDs multiplies danger across observations.

### Exercise 28 — Missing Target Hidden in Dashboards

Target B drops from discovery so `sum(up)` falls 10 → 9. Does `sum(up)` tell you **which** target vanished?

**Answer:** Targets deleted from discovery leave no `up=0` row; combine expected-target inventories with deployment/SD labels. `up` alone only covers targets currently within monitoring scope.

### Exercise 29 — Criteria Proving Filtering Succeeded

List at least four signals verifying an unsafe family drop worked safely.

**Answer:** `scrape_series_added` dropped, `rate(head_series_created_total)` dropped, the unsafe family ingests zero **new series**, `scrape_samples_post_metric_relabeling` dropped accurately, `up=1`, and safe traffic/error/latency SLIs remain live (allowing lifecycle lag for Head/RSS cleanup).

### Exercise 30 — Full Incident Response Sequence

A Prometheus server OOMs post-deploy as `created_rate` jumps and TSDB status flags `request_id`. Outline a safe response.

**Answer:** (1) Check instance, cgroup memory limit, and availability; (2) capture timeline of Head/RSS/created/removed rates; (3) pinpoint offending family/target via TSDB status and `scrape_series_added`; (4) audit deploy diffs and instrumentation for dynamic labels; (5) contain via source patch or temporary `metric_relabel_configs` dropping the full unsafe family (avoiding `labeldrop` collisions); (6) validate config/reload; (7) verify `up` and safe SLIs intact; (8) track falling `created_rate` then delayed Head/RSS cleanup; (9) assess remote copies/PII/security/capacity obligations; (10) commit label contracts, CI negative tests, budget alerts, and postmortem.

## 39. Production Checklist: Diagnosing and Preventing Churn Memory Growth

### A. Operational Foundation and Signals

- [ ] Pinpointed exact Prometheus instance/Pod/shard, environment, cluster, and version.
- [ ] Recorded baseline RSS, container memory limit, Go heap, and TSDB Head series/chunks.
- [ ] Distinguished process RSS, container cgroup memory, Go heap allocations, and page cache/mmap.
- [ ] `prometheus_tsdb_head_series` scraped and charted over time.
- [ ] `prometheus_tsdb_head_series_created_total` and `removed_total` tracked via `rate`/`increase`.
- [ ] Checked **creation/removal rates** alongside current Head series count.
- [ ] Used per-job/instance `scrape_series_added` to locate series-generating targets.
- [ ] Compared `scrape_samples_scraped` vs `scrape_samples_post_metric_relabeling` to audit filters.
- [ ] Maintained expected target/replica inventory rather than counting surviving `up` rows alone.
- [ ] Calibrated capacity baselines for Prometheus version, TSDB schema, query mix, and retention.

### B. Isolating Cardinality or Churn Sources

- [ ] Inspected `GET /api/v1/status/tsdb` with safe bounded `limit`.
- [ ] Reviewed `headStats.numSeries`, `seriesCountByMetricName`, and `labelValueCountByLabelName`.
- [ ] Recognized `memoryInBytesByLabelName` does **not** equal RSS bytes consumed by a label.
- [ ] Verified offending metric family and dynamic label **directly at the exporter**.
- [ ] Audited raw path/query strings, `request_id`, `trace_id`, `session_id`, and user/account IDs.
- [ ] Checked Kubernetes rollout Pod UID/container ID/build SHA churn.
- [ ] Audited `labelmap` rules and overly broad target-label promotion.
- [ ] Reviewed OTel Collector resource attributes and `target_info` emission.
- [ ] Evaluated classic histogram `buckets × labels` and native histogram schemas.
- [ ] Distinguished rising **standing cardinality** from rising **new series per second**.
- [ ] Correlated release, rollout, scrape config, traffic, and query timelines.
- [ ] Kept PII/secret label values out of tickets, logs, and debug reports.

### C. Containment and Scrape Policies

- [ ] Prioritized patching instrumentation upstream to emit bounded aggregate labels.
- [ ] Enforced router templates instead of raw request URLs in `route`.
- [ ] Constrained error labels to finite enums/categories rather than raw exceptions/user input.
- [ ] Isolated build/deploy revisions inside single low-cardinality info metrics if needed.
- [ ] Used `metric_relabel_configs` to drop entire unsafe families pre-ingest when containment is urgent.
- [ ] Recognized metric relabeling **does not reduce exporter HTTP payload sizes**.
- [ ] Avoided `labeldrop` causing duplicate series/collisions or pretending it sums values.
- [ ] Avoided misusing `write_relabel_configs` expecting local TSDB memory relief.
- [ ] Avoided thinking recording rules or Grafana transforms delete raw ingested series.
- [ ] Calibrated `sample_limit`/`label_limit`/`body_size_limit` carefully rather than breaking safe scrapes unpredictably.
- [ ] Reviewed `target_limit`/`keep_dropped_targets` when discovery scales up.
- [ ] Validated all configs with matching `promtool` versions before reload/rollout.
- [ ] Re-verified `up`, core SLIs/SLOs, and alerts post-filter.
- [ ] Attached rollback procedures and change tickets.

### D. Memory, TSDB Lifecycle, and Alternative Drivers

- [ ] Confirmed `created_rate` and `scrape_series_added` dropped noticeably after blocking the source.
- [ ] Confirmed Head series stopped climbing endlessly, allowing lag for cleanup.
- [ ] Understood `removed_total` measures Head eviction, **not** immediate exporter suppression.
- [ ] Avoided demanding immediate RSS plunges while Go runtime/Head retain legacy metadata.
- [ ] Audited query pressure/`--query.max-samples`/concurrency whenever Head series stays steady.
- [ ] Audited remote-write queues/backlogs during WAN/backend failures.
- [ ] Audited WAL replay, compaction, and restarts during startup memory spikes.
- [ ] Refrained from cutting TSDB retention or wiping WAL/volumes to treat active churn.
- [ ] Refrained from treating a server restart as a fix while exporters continue churning labels.
- [ ] Treated RAM increases/sharding strictly as evaluated mitigations rather than source fixes.
- [ ] Maintained external monitoring in case self-monitoring Prometheus OOMs silently.

### E. Instrumentation Contracts and CI/CD

- [ ] Assigned every metric family an owner, label allowlist, and cardinality budget.
- [ ] Added schema tests asserting series counts do not scale linearly with request IDs.
- [ ] Built synthetic fixtures with fake GUIDs, URLs, emails, and query params (zero real data).
- [ ] Configured CI scanners logging keys/counts while **redacting offending values**.
- [ ] Added regression checks for SDK/exporter/Collector upgrades and histogram bucket edits.
- [ ] Tested source restarts, Pod rollouts, autoscaling, and mixed versions.
- [ ] Reviewed OTel attribute transforms per pipeline and context.
- [ ] Budgeted series counts, WAL, and remote-write impact before adding histogram resolution.
- [ ] Migrated dashboards, recording rules, and alert rules cleanly onto safe aggregate families.
- [ ] Prevented double-counting old + new families during migration.
- [ ] Stored changes and before/after proofs under access-controlled repositories.

### F. RAW vs PROTECTED Lab Checklist

- [ ] `docker compose config`, two `promtool check config` runs, and `check rules` all PASS.
- [ ] Python exporter serves two stable metrics + 100 fake ID series on `/metrics`.
- [ ] RAW on `127.0.0.1:9091` and PROTECTED on `127.0.0.1:9090` use separate TSDB volumes.
- [ ] Both report `up{job="demo-churn"}=1` post-startup.
- [ ] `demo_http_requests_total` retains ~10/s rate in PROTECTED.
- [ ] `demo_queue_depth` stays 3 in PROTECTED.
- [ ] RAW ingests `demo_request_by_id_total`; PROTECTED drops that family cleanly.
- [ ] RAW records ~10 new series/s from ID churn post-warmup.
- [ ] PROTECTED keeps low creation rate and minimal `scrape_series_added` post-warmup.
- [ ] RAW post-relabel ≈ 102, PROTECTED ≈ 2, while pre-relabel stays ~102 on both.
- [ ] TSDB status flags `request_id` on RAW and omits it on clean PROTECTED.
- [ ] `prometheus_tsdb_head_series` climbs on RAW while staying nearly steady on PROTECTED.
- [ ] Avoided judging RAM reductions solely from short-run RSS without heap/GC/Head context.
- [ ] Classified exporter shutdown cleanly as **source lost**, never remediation.
- [ ] Used strictly `LAB-` synthetic IDs—zero real PII or credentials.
- [ ] Kept exporter port internal to Compose and avoided destructive OOM stress tests.
- [ ] Refrained from running `docker compose down --volumes` without checking ownership/data needs.

### G. Incident Closure Evidence

- [ ] Before/after charts capturing Head series, creation/removal rates, and RSS/cgroup usage.
- [ ] Exact offending metric family, label name, and growth cause identified.
- [ ] Timeline linking deployments/SD changes and containment steps.
- [ ] Reviewed config/source patch with post-rollout runtime verification.
- [ ] Critical jobs, traffic/error/latency metrics, and alert routing verified intact.
- [ ] Remote copies, backups, and any leaked PII/secrets addressed under security rules.
- [ ] Lingering Head/index memory cleanly distinguished from new series generation.
- [ ] Cardinality regression tests and budget alerts added to block recurrence.

## 40. Official References, Lab Teardown, and Summary

### Prometheus Documentation

- **Prometheus data model — metric name + labels define series:** https://prometheus.io/docs/concepts/data_model/
- **Metric and label naming — avoiding unbounded user IDs/emails/labels:** https://prometheus.io/docs/practices/naming/
- **Instrumentation best practices — counters, gauges, histograms, avoiding over-labeling:** https://prometheus.io/docs/practices/instrumentation/
- **Configuration — `metric_relabel_configs`, `sample_limit`, `label_limit`, `body_size_limit`, `target_limit`, `keep_dropped_targets`:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **HTTP API — `/api/v1/status/tsdb` and top cardinality stats:** https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats
- **HTTP API — `/api/v1/targets`, `/api/v1/series`, label values:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Storage — TSDB Head, WAL, block compaction, and retention semantics:** https://prometheus.io/docs/prometheus/latest/storage/
- **Query functions — `rate`, `increase`, `resets`, `avg_over_time`, `topk`:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Query basics — series selectors, lookback/staleness/range:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Histograms and summaries — bucket costs and quantile aggregation:** https://prometheus.io/docs/practices/histograms/
- **Remote write tuning — queues, WAL, sender memory:** https://prometheus.io/docs/practices/remote_write/
- **Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus security model — securing query/status/admin APIs:** https://prometheus.io/docs/operating/security/

### Exporters, Go Runtime, and Resource Attributes

- **Prometheus Jobs and Instances — `up`, scrape sample gauges, `scrape_series_added`:** https://prometheus.io/docs/concepts/jobs_instances/
- **Prometheus Go runtime/process collectors:** https://github.com/prometheus/client_golang/tree/main/prometheus/collectors
- **OpenTelemetry Collector configuration:** https://opentelemetry.io/docs/collector/configuration/
- **Prometheus as OpenTelemetry backend — resource attributes and `target_info`:** https://prometheus.io/docs/guides/opentelemetry/
- **Kubernetes service discovery configuration:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config
- **Kubernetes ConfigMaps and projected volumes:** https://kubernetes.io/docs/concepts/configuration/configmap/
- **Grafana Prometheus data source:** https://grafana.com/docs/grafana/latest/datasources/prometheus/

### Version Notes

Exact metrics and behavior vary across Prometheus, Go runtime, and exporter versions:

1. Check `prometheus_build_info` and `/api/v1/status/buildinfo` to confirm running versions.
2. While `prometheus_tsdb_head_series_created_total`/`removed_total` span many releases, Head, native histogram, and GC metrics evolve across builds—verify live `/metrics`.
3. `go_memstats_heap_alloc_bytes`/heap-inuse vary or are replaced across Go versions; never assume identical sets everywhere.
4. `scrape_series_added` is a per-target **approximate gauge**, not an exact cumulative Counter.
5. `/api/v1/status/tsdb` caps output by `limit` and should not be polled every few seconds on massive TSDBs.
6. `query.max-samples`, remote-write queue flags, scrape limits, and native histogram support vary; validate with matching `promtool`.
7. Never compare Go heap footprints across Prometheus 2.x vs 3.x without factoring in SDK, runtime, TSDB format, and memory-limit changes.

### Lab Teardown

Inside `prometheus-cardinality-triage-lab`:

```bash
docker compose down
```

This stops containers and networks while **preserving named volumes** `tsdb-raw` and `tsdb-safe` by default. For fresh trials, spin up a clean Compose project or delete **only verified lab-owned volumes**. Never delete volumes/WAL/TSDB on shared or production environments. Studying cardinality never requires causing OOMs or wiping real data.

### Quick Reference Table

| Question | Core answer |
| --- | --- |
| How many series sit in Head? | `prometheus_tsdb_head_series` |
| How fast are new series created? | `rate(prometheus_tsdb_head_series_created_total[5m])` |
| How fast does Head evict series? | `rate(prometheus_tsdb_head_series_removed_total[5m])` |
| Which target creates new series? | `scrape_series_added` with `avg_over_time`/`topk` |
| Which metric family has the most series? | `/api/v1/status/tsdb` → `seriesCountByMetricName` |
| Which label has the most distinct values? | `labelValueCountByLabelName` |
| Does metric relabeling cut local ingestion? | **Yes**, when dropping families/samples pre-ingest |
| Does write relabeling cut local Head RAM? | **No**, filters outbound remote copies only |
| Does `labeldrop` sum Counters automatically? | **No**, causes collisions |
| Does `sample_limit` keep first N samples? | **No**, breaching it fails the whole scrape |
| Does cutting retention fix dynamic `request_id`? | **No** |
| Does stopping churn drop RSS instantly? | **Not guaranteed**, Head/GC/mmap lag lifecycle cleanup |
| Series flat yet RSS climbs? | Check query allocations, queues, heap/page cache |
| Is churn gone because exporter died a fix? | **No**, observability must stay alive |
| Best long-term fix? | **Fix instrumentation, bound labels upstream, verify runtime** |

### Conclusion

**High memory usage from high cardinality or continuous label churn** is rarely a simple "not enough RAM" issue. Because Prometheus anchors **time-series identity** on metric name plus labels, even low-volume scrapes carrying request IDs, sessions, raw URLs, Pod UIDs, or dynamic attributes mint huge streams of new series. Effective diagnosis pairs **Head series, series creation/removal rates, per-target `scrape_series_added`, TSDB cardinality stats, and RSS/heap/cgroup views** against instrumentation and SD diffs.

Lasting fixes **stop unbounded labels at the source** with templated routes, enums, and proper aggregate Counters; urgent containment uses **metric relabeling to drop entire unsafe families pre-ingest** rather than risking collisions via `labeldrop`. `sample_limit` breaks whole scrapes, `write_relabel_configs` spares local Head zero memory, recording rules and Grafana transforms leave raw series intact, and cutting retention or wiping WAL never blocks returning churn. The RAW vs PROTECTED lab proves this firsthand: rotating **100 new labelsets every 10 seconds** drives ~**600 series/min** into RAW while PROTECTED preserves KPIs cleanly without ingesting fake `request_id` metrics. Close incidents only once **creation rates fall, targets/SLIs stay healthy, and memory stabilizes over its lifecycle**, locking label contracts and negative CI tests into place before the next deploy.
