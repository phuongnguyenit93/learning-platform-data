# Monitoring Query Latency, Concurrency, and Canceled Queries

## Lesson Objectives and Context

Within the **Internal Monitoring** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus serves both as a time-series metrics collector and as a **PromQL query engine** powering Grafana, APIs, recording/alerting rules, and operational tooling. A system that scrapes normally yet suffers **slow queries, long queues, or canceled queries** can break dashboards, delay rule evaluation, and starve incident response of data at the worst possible moment.

This lesson addresses three operational questions:

1. **Which phase is consuming query time?** Waiting for a slot, preparing the query, evaluating PromQL, or HTTP/network/response transfer?
2. **Is concurrency hitting its ceiling?** How do running queries differ from waiting queries? When does raising `--query.max-concurrency` help, and when does it simply worsen OOM/CPU spikes?
3. **Why are queries getting canceled?** Client disconnects, Grafana changing panels/time ranges, proxy timeouts, Prometheus `--query.timeout`, max-samples, query-cost guardrails, or storage errors? Which evidence sources measure each, and what are each metric's limitations?

After this lesson, learners will be able to:

- Understand the query lifecycle from HTTP/PromQL to TSDB and three log sources: Prometheus, reverse proxy, and Grafana.
- Properly explain `prometheus_engine_query_duration_seconds` as a **Summary by `slice`**, and never average p99 across replicas.
- Separate `queue_time`, `prepare_time`, `inner_eval`, and `result_sort` from end-to-end HTTP latency.
- Read `prometheus_engine_queries` (running **or waiting**) and `prometheus_engine_queries_concurrent_max` (execution concurrency ceiling).
- Use the `prometheus_http_request_duration_seconds` histogram, the `prometheus_http_requests_total` counter, and PromQL broken down by `handler` and `code`.
- Explain why **no single default metric accurately captures all client-canceled queries**, and how to correlate API errors, logs, and proxy statuses.
- Enable/disable query logging (`global.query_log_file`) safely, monitor `prometheus_engine_query_log_enabled`, and identify slow queries.
- Use `stats=all` in the API to inspect timings and samples of **a specific query**.
- Distinguish `timeout`, `canceled`, `execution`, `too many samples`, and version-dependent `query-cost` rejections.
- Choose sensible `--query.timeout`, `--query.max-concurrency`, `--query.max-samples`, and optional `query-cost` guardrails.
- Build dashboards and recording/alerting rules that neither overload the engine nor hide a failing replica.
- Execute safe staging labs, incident analysis runbooks, solved exercises, and acceptance checklists.

**Scope:** Prometheus **Server mode** includes the PromQL engine, covering self-monitoring, Grafana, and the API. **Agent mode does not provide local PromQL, query APIs, or a rule engine**; for Agent deployments, monitor querying on the central backend rather than copying Server query metrics and assuming they exist. Metric names, API fields, and feature flags must be verified against the **running binary version**; do not assume all environments expose every series. Numbers, queries, and sample outputs in this lesson are **illustrative, not production measurements or test benchmarks**.

## 1. Map of a Query's Path and Where Slowdowns Occur

### 1.1. Processing Pipeline

```mermaid
flowchart TD
    C["Grafana / curl / automation / rule evaluator"] --> P["Ingress / LB / proxy / auth"]
    P --> H["Prometheus HTTP handler"]
    H --> Q["PromQL engine / query parser"]
    Q --> W["Concurrency tracker / queue"]
    W --> E["Prepare query, selectors, TSDB querier"]
    E --> X["Evaluate ranges, joins, aggregates, functions"]
    X --> S["Sort / encode response"]
    S --> H
    H --> P
    P --> C
    R["Recording & alerting rules"] --> Q
    T["Local TSDB / remote read / store"] <--> E
```

Clicking a single Grafana panel can generate **multiple API requests** (multiple panel targets, multiple datasources, refreshes, instant + range). Rules also invoke the query engine without coming through the browser HTTP API.

### 1.2. Distinct Time Spans

| Span | From where to where | Observation tool |
| --- | --- | --- |
| Browser end-to-end | Click Run → full render | Browser DevTools / Grafana trace |
| Reverse proxy | Proxy receives request → finishes downstream response | Nginx/Envoy/Ingress duration and status code |
| HTTP handler | Prometheus handles request/response | `prometheus_http_request_duration_seconds` |
| Query queue | Waiting for a slot from the concurrency tracker | Engine `slice="queue_time"`, API `execQueueTime` |
| Query preparation | Parse/preprocess/prepare/selectors per instrumentation | Engine `slice="prepare_time"`, API `queryPreparationTime` |
| Evaluation | Evaluate expression, read samples/aggregate | `slice="inner_eval"`, API `innerEvalTime` |
| Result sort | Sort output | `slice="result_sort"`, API `resultSortTime` |
| Query total | Total query time per engine/stats definition | API `evalTotalTime`, `execTotalTime` |
| JSON/network/render | Encode response, transfer, draw panel | HTTP/proxy/Grafana metrics |

**Do not** expect summing the four Summary series `queue_time + prepare_time + inner_eval + result_sort` to match HTTP p99 accurately: quantiles are non-additive, timing scopes differ, and encoding/network/proxy time sit outside.

### 1.3. Four Situations Not to Conflate

1. **Queue-bound:** `queue_time` climbs and outstanding queries are high, while individual query evaluation time is normal.
2. **Compute-bound:** `inner_eval` climbs, CPU/throttling and query samples are high, and concurrency hits max.
3. **Storage-bound:** `prepare_time`/`inner_eval` climb alongside I/O/remote read latency or disk/TSDB errors.
4. **Network/proxy-bound:** PromQL stats are fast, yet HTTP/proxy/Grafana latency is high with 499/504 upstream codes.

Each case requires a different fix. Simply raising `--query.timeout` rarely eliminates the root cause.

### 1.4. Independent Monitoring When Prometheus Is Overloaded

Self-monitoring has limits: when the query engine slows down or a Pod dies, it may **fail to query its own self-metrics**. For reliable incident response:
- Another Prometheus replica or independent backend/monitor scrapes `/metrics`.
- Observe `up`, `prometheus_ready`, Node CPU/memory/disk, and Kubelet readiness alongside it.
- Preserve `cluster`/`instance`/`replica` labels to see which source is slow.
- Maintain an HA Alertmanager/notification path independent of the congested query API.

Never interpret a "No data" dashboard as every query running in 0ms.

## 2. Query Engine Self-Metrics: Essential Catalog

### 2.1. Major Metric Families

| Metric | Type | Accurate meaning | Limitations |
| --- | --- | --- | --- |
| `prometheus_engine_query_duration_seconds` | Summary | Duration of each phase, split by `slice` | Quantiles cannot aggregate accurately across replicas |
| `prometheus_engine_query_duration_seconds_sum` | Summary sum | Total seconds observed for a `slice` | Not total API/network request time |
| `prometheus_engine_query_duration_seconds_count` | Summary count | Observation count for a `slice` | Do not treat as total HTTP requests |
| `prometheus_engine_queries` | Gauge | Queries currently **executing or waiting** | Not running-only concurrency |
| `prometheus_engine_queries_concurrent_max` | Gauge | Max queries allowed to execute concurrently per tracker | `-1` when no active query tracker exists in recent source; do not read -1 as "negative capacity" |
| `prometheus_engine_query_samples_total` | Counter | Total logical samples consumed by queries (full windows per step) | Does not equal physical disk reads |
| `prometheus_engine_query_samples_read_total` | Counter | Total samples actually read by evaluator, counting new points across overlapping windows | Not I/O bytes |
| `prometheus_engine_query_log_enabled` | Gauge | 1 if query log enabled, 0 if disabled | Does not prove every log line saved cleanly |
| `prometheus_engine_query_log_failures_total` | Counter | Query log write errors | Not canceled query count |
| `prometheus_engine_query_rejected_total` | Counter by `reason` | Rejected by **query-cost** guardrails (when feature enabled) | Excludes ordinary timeouts/cancellations |

**Inspect `/metrics` before building dashboards.** Not every Prometheus version exposes all metrics in this table, especially `query_samples_read_total` and newer `query-cost` metrics. If a metric is absent, mark it *unavailable* rather than substituting a fake 0.

### 2.2. Why Is There No Universal Default "canceled_total" Metric?

The query engine distinguishes errors like `ErrQueryCanceled` and `ErrQueryTimeout`. However, **there is no guaranteed standard self-metric counter** across all Prometheus releases named `prometheus_engine_query_canceled_total` covering **all** client disconnects, proxy timeouts, and user cancellations.

To estimate canceled/aborted queries, combine:
- HTTP API **error responses** when clients still receive them.
- Prometheus logs / query logs when recorded.
- Proxy access logs, `499` responses (on Nginx), and client abort metrics.
- Grafana query/cancellation logs and request correlation IDs.
- Timeout/guardrail flags, latency histograms, and saturation metrics.

**Never** write `rate(prometheus_engine_query_canceled_total[5m])` and treat No data as 0 incidents. If accurate cancellation counts are required for an SLO, build **instrumentation at the proxy/client/gateway** with a clear contract for "canceled".

### 2.3. Prometheus HTTP Metrics Live at a Different Layer

- `prometheus_http_requests_total{handler,code}` is a Counter by HTTP handler and status code.
- `prometheus_http_request_duration_seconds{handler}` is a Histogram measuring HTTP handling time.
- `prometheus_http_response_size_bytes{handler}` is a Histogram of response sizes.

`prometheus_http_requests_total{handler="/api/v1/query_range",code="503"}` can correlate with timeouts/aborts, yet **HTTP 503 has more than one cause**, and a proxy 504 may never even reach the Prometheus handler. Always inspect `errorType`, error text, and logs.

### 2.4. Preserve Replica Identity

Self-metrics usually carry `job`/`instance`/`cluster`/`prometheus_replica` from scrape/external labels depending on setup. Preserving them lets you:
- Detect Prometheus A stalling while B stays healthy.
- Compare different concurrency limits during flag rollouts.
- Avoid invalid p99 aggregation.
- Avoid hiding a down replica inside a cluster-wide average.

**Note:** `external_labels` usually **do not appear automatically in local TSDB series** like remote-write client labels; check real labels in the datasource. Do not hardcode `prometheus_replica` in every selector if self-scrape lacks that label.

## 3. `prometheus_engine_query_duration_seconds`: Summary by Phase

### 3.1. Data Format

In versions exposing this metric, Prometheus typically outputs:

```text
# TYPE prometheus_engine_query_duration_seconds summary
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.5"} ...
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.9"} ...
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.99"} ...
prometheus_engine_query_duration_seconds_sum{slice="queue_time"} ...
prometheus_engine_query_duration_seconds_count{slice="queue_time"} ...
```

This is a **Summary**, distinct from a Histogram:
- Summaries compute quantiles **server-side** over observations.
- Summaries provide `_sum` and `_count` to compute **mean duration**.
- Summary quantiles **cannot be summed or averaged across replicas** to get an accurate cluster p99.
- `quantile="0.99"` can be `NaN` when no samples occurred in the internal observation window; that is not p99 = 0.
- The Go client Summary quantile window/age buckets need not match an arbitrary PromQL query range.

### 3.2. Four Key `slice` Values

| `slice` | Interpretation | When spiking sharply |
| --- | --- | --- |
| `queue_time` | Time waiting for a query slot from the concurrency limiter | High concurrent queries, slots held too long |
| `prepare_time` | Preparing execution/query plan/storage querier per instrumentation | Selector/index setup, storage/TSDB pressure |
| `inner_eval` | Evaluating the PromQL expression itself | Heavy range vectors, joins, aggregates, regex/cardinality |
| `result_sort` | Sorting results | Large output vectors/matrices, many series |

**Do not confuse `queue_time` with the remote-write queue**, which uses separate `prometheus_remote_storage_*` metrics. This lesson covers query concurrency.

### 3.3. Querying p50/p90/p99 of *One* Replica

```promql
prometheus_engine_query_duration_seconds{
  slice="queue_time",
  quantile="0.99"
}

prometheus_engine_query_duration_seconds{
  slice="inner_eval",
  quantile="0.99"
}
```

These are **Summary-computed internal quantiles**, not p99 over strictly the last 5 minutes. A Grafana panel showing multiple `instance` values must keep those series separate; never write `sum(...)` or `avg(...)` and label it "global p99".

### 3.4. Mean Queue Time Over a 5-Minute Window

```promql
rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="queue_time"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  ),
  1e-9
)
```

Unit is **seconds/observation**. For instance, `0.18` means ~**180ms** average queue wait. `clamp_min` avoids division by zero, yet without traffic both counters can yield NaN/0; add `rate(_count[5m]) > 0` or display No data.

### 3.5. Mean `inner_eval`

```promql
rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="inner_eval"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="inner_eval"
    }[5m]
  ),
  1e-9
)
```

If queue time is small while `inner_eval` climbs, focus on **PromQL complexity, series/sample counts, CPU, and storage I/O**. Raising query concurrency is generally counterproductive, since running more heavy queries simultaneously can cause a memory/CPU disaster.

### 3.6. Computing Fleet Mean from `_sum`/`_count`, Never Quantiles

If all replicas share identical metric semantics:

```promql
sum(
  rate(
    prometheus_engine_query_duration_seconds_sum{
      slice="inner_eval"
    }[5m]
  )
)
/
clamp_min(
  sum(
    rate(
      prometheus_engine_query_duration_seconds_count{
        slice="inner_eval"
      }[5m]
    )
  ),
  1e-9
)
```

This yields the **weighted fleet mean**, summing durations and observation counts before dividing. It does not represent fleet p99. Keep per-instance panels too so outliers stand out; a fleet mean can mask a single congested replica.

### 3.7. Query Phase Histograms in Some Newer Releases

In certain newer Prometheus releases, the engine also exposes `prometheus_engine_query_duration_histogram_seconds` by `slice`. Once **verified that the metric has classic histogram `_bucket` series**, you can compute p95 queue time via:

```promql
histogram_quantile(
  0.95,
  sum by (le, instance) (
    rate(
      prometheus_engine_query_duration_histogram_seconds_bucket{
        slice="queue_time"
      }[5m]
    )
  )
)
```

**Do not copy blindly across versions**: this metric may not exist on your running binary; if an exporter emits native histogram samples without classic `_bucket` series, use native-histogram-compatible `histogram_quantile` syntax. Only aggregate histograms sharing identical bucket boundaries and semantics. **Never pass Summary `quantile` samples into `histogram_quantile`.**

## 4. HTTP Histograms: Real API Time Differs from Engine Time

### 4.1. Why Does HTTP Latency Need Its Own Panel?

The query engine is only one stage. The HTTP handler also spends time on:
- Decoding/validating parameters.
- JSON encoding/serializing results.
- Response transfer or stalling on slow client reads.
- Compression / body size.
- Metadata endpoints that do not evaluate PromQL.
- Web auth/proxy path (depending on instrumentation).

`prometheus_http_request_duration_seconds` measures **handler latency**, excluding browser rendering and client-to-ingress network transit; pair it with proxy/Grafana SLIs.

### 4.2. Finding Exact `handler` Labels

Some releases expose handler labels such as:

```promql
count by (handler) (
  prometheus_http_requests_total
)
```

Depending on Prometheus/router, labels may be `/api/v1/query` and `/api/v1/query_range`. Do not assume every handler appears if there is no traffic, or that prefixes/routes never change. Check Table mode before locking selectors.

### 4.3. QPS and Errors by Handler

```promql
sum by (instance, handler) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"2.."
    }[5m]
  )
)

sum by (instance, handler, code) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"4..|5.."
    }[5m]
  )
)
```

HTTP status groups:
- 2xx: Request served—**does not guarantee the dashboard rendered well**.
- 4xx: Invalid input, auth errors, or certain execution errors; do not automatically assume client cancel.
- 5xx: Timeout, abort, internal, or upstream service errors depending on handler; inspect error bodies/logs.
- Proxies can return 502/504 without Prometheus ever recording those codes.

### 4.4. HTTP Latency p95 by Handler/Instance

For classic histogram `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, instance, handler) (
    rate(
      prometheus_http_request_duration_seconds_bucket{
        handler=~"/api/v1/query(_range)?"
      }[5m]
    )
  )
)
```

Result is in seconds. If only native histograms exist without `_bucket`, use PromQL-version-compatible native histogram syntax. **Do not** add `query` p95 and `query_range` p95 into a single combined latency.

### 4.5. Request 5xx Ratio Is Not Cancellation Rate

```promql
sum by (instance, handler) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"5.."
    }[5m]
  )
)
/
clamp_min(
  sum by (instance, handler) (
    rate(
      prometheus_http_requests_total{
        handler=~"/api/v1/query(_range)?"
      }[5m]
    )
  ),
  1e-9
)
```

This is the ratio of HTTP 5xx **recorded by Prometheus HTTP instrumentation**. It may include timeouts and other failures; it omits client aborts closed at a proxy before reaching/completing on Prometheus.

### 4.6. Distinguishing Engine vs HTTP Metrics by Example

| Assumption | `queue_time` | `inner_eval` | HTTP p95 | Suspect |
| --- | --- | --- | --- | --- |
| A | 2s | 100ms | 3s | Concurrency queue |
| B | 5ms | 3s | 4s | Query/TSDB/CPU |
| C | 5ms | 100ms | 4s | Serialization, response size, HTTP path |
| D | 5ms | 100ms | 200ms at Prometheus; 5s in Grafana | Proxy/network/Grafana |
| E | No data | No data | No data | Self-scrape/Prometheus down or version lacks metric |

Numbers above are **hypothetical**, not benchmarks. When a phase lacks observations, never treat it as 0ms.

## 5. Concurrency: `prometheus_engine_queries` Is Not Running-Only

### 5.1. Two Important Gauges

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max
```

Per the current PromQL engine:
- `prometheus_engine_queries`: **current number of queries being executed or waiting**—includes queries that entered the engine and have not finished, whether already executing or still queued.
- `prometheus_engine_queries_concurrent_max`: maximum **concurrently executing queries** from the active query tracker.
- `--query.max-concurrency`: configures the PromQL engine execution ceiling; documented CLI default is **20** for Server mode (verify actual flags).
- When the engine has no query tracker, source code may set `concurrent_max=-1`; never use -1 as a denominator.

**Important:** if `queries=30` and `concurrent_max=20`, **it does not mean 150% CPU capacity**. It roughly indicates 20 queries executing and around 10 waiting (simplified model), though these two gauges alone do not separate waiting count precisely.

### 5.2. Why Not Subtract Gauges for Exact Queue Length?

It is tempting to write:

```promql
clamp_min(
  prometheus_engine_queries
  -
  prometheus_engine_queries_concurrent_max,
  0
)
```

This expression can yield an **approximate lower bound** on outstanding queries exceeding the ceiling, **not** true queue length:
- Even when `queries=15` and `max=20`, queries can still wait on sub-mechanisms (TSDB locks/proxy/remote read) unmeasured here.
- When `queries=30` and `max=20`, it signals outstanding queries exceed execution slots, yet tracker/phase internals mean you cannot assert exactly 10 are queued at every instant.
- Multiple query callers (rules/query API) compete for slots; this gauge does not classify clients.
- Gauges are sampled at discrete scrape points, so brief bursts can be missed entirely.
- Across replicas, PromQL vector matching must align `job`/`instance`/`cluster` and guard `-1`/No data.

**Reliable diagnosis:** combine `prometheus_engine_queries` **with** `queue_time`, HTTP QPS/latency, query logs, and per-replica CPU/TSDB. Never announce "query queue size = N" solely from subtracting those two gauges.

### 5.3. Observing Concurrency Pressure per Replica

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max

(
  prometheus_engine_queries
  /
  prometheus_engine_queries_concurrent_max
)
and
(
  prometheus_engine_queries_concurrent_max > 0
)
```

The last formula is an **outstanding-to-limit ratio**, used as a **pressure indicator**, **not** "percentage of execution slots active". Because `queries` includes waiting requests, the ratio can **exceed 1**. Title the panel clearly: "Outstanding queries / execution limit". When labels differ, division matches only with compatible labelsets; otherwise use verified explicit selectors and matching like `on(job,instance)`.

### 5.4. Peaks Within a Window

```promql
max_over_time(
  prometheus_engine_queries[5m]
)

max_over_time(
  prometheus_engine_queries[30m]
)
```

These peaks are **maximums among scraped samples**, not true peaks between scrapes. If scrape interval is 30s and a concurrency burst lasts 2s, you can miss it completely. Use higher-frequency proxy logs/metrics or tracing when tight SLOs require it.

### 5.5. Example of Identifying Saturation

Assume:
- `max_concurrency=20`.
- Normally, `engine_queries` fluctuates 0–6, queue p99 ~10ms.
- When Grafana refreshes 100 panels simultaneously, `engine_queries` jumps to 35, queue p99 hits 2s.
- `inner_eval` p90 remains ~150ms, CPU still has headroom.

Suspect **concurrency slot contention**. Steps:
1. Check Grafana refresh schedules and parallel panel counts.
2. Check whether rule evaluation collides with dashboard load.
3. Inspect query logs by API/rule caller and query patterns.
4. Optimize sampling/refresh, recording rules, caching/query frontend before changing limits.
5. If CPU/RAM/TSDB have ample headroom and benchmarks prove it helps, raise concurrency **step by step** on a canary.

Never jump straight from 20 to 200: each heavy query consumes memory and intermediate samples; OOM is far worse than a couple seconds of queuing.

### 5.6. Concurrency Slots and "Busy" Differ from Prometheus Process Utilization

Other Prometheus workers also consume resources: scrape/ingest, WAL/compaction, `remote_write`, HTTP, Go GC, and rules. A process at 100% CPU does not necessarily have `prometheus_engine_queries=20`; CPU might be spent on ingestion or compaction. Conversely, `engine_queries≈20` with low CPU can mean queries are blocked waiting on storage I/O.

Read **CPU usage, throttling, memory working set, disk IOPS/latency, and query samples/s** together with engine gauges before concluding root cause.

### 5.7. HA Replicas and Query Routing

A Prometheus HA pair may have:
- P-A capped at 20 queries, P-B capped at 20 queries.
- Grafana datasource hitting a load balancer that sends all traffic to P-A due to connection stickiness.
- P-B sits idle while P-A queues heavily.

Never compute `sum(prometheus_engine_queries)` and assume "40 slots available". Inspect **per-replica** routing/latency, noting recording/alerting rules still evaluate independently on each replica. A query frontend or Thanos/Mimir query scheduler adds its own external queue tier outside Prometheus.

## 6. Queuing: What Does Rising `queue_time` Indicate?

### 6.1. Contention Limiting Mechanism

The Prometheus active query tracker limits how many queries execute simultaneously. A query arriving when all slots are busy **waits**; that wait counts against the timeout budget per engine/API semantics. If canceled while queued, it may never reach evaluation.

```mermaid
sequenceDiagram
  participant G as Grafana/API
  participant P as Prometheus
  participant T as Query tracker (max=20)
  participant E as PromQL evaluator
  G->>P: /api/v1/query_range
  P->>T: Request execution slot
  alt Slot available
    T-->>P: acquired
    P->>E: evaluate
    E-->>P: result
    P-->>G: JSON success
  else All slots busy
    T-->>P: wait / queue
    Note over G,T: Query deadline/client cancel can expire here
    alt Slot becomes available
      T-->>P: acquired
      P->>E: evaluate
      E-->>P: result
      P-->>G: JSON
    else Deadline/cancel
      T-->>P: context ended
      P-->>G: timeout/abort if connection still open
    end
  end
```

**Do not** mistake queue timeouts for "slow PromQL evaluation"; the expression may be lightweight yet never get a slot.

### 6.2. Scenario A: High Queue, Low Eval

Example signals:
- P-A `queue_time` mean 0.8s, `inner_eval` mean 0.05s.
- `prometheus_engine_queries` frequently exceeds max.
- Grafana issues 150 concurrent panel fetches.
- CPU still has plenty of headroom.

Prioritize locating **burst fanout** and throttling client-side concurrency: Grafana max concurrent requests, dashboard refresh rates, query fanout, and query frontend caching. Only raise `--query.max-concurrency` when RAM/CPU and tests prove safe headroom.

### 6.3. Scenario B: High Queue, High Eval

Signals:
- Query eval mean 5s, queue p99 10s.
- `prometheus_engine_query_samples_total` climbs steeply.
- CPU is high and memory nears its limit.

Here slots are held long by heavy queries. **Raising concurrency runs even more heavy queries simultaneously**, spiking memory and risking OOM. Optimize PromQL, narrow selectors/time ranges, cut cardinality, or offload expensive queries to recording rules or distributed query backends.

### 6.4. Scenario C: High Queue Despite Low Query QPS

Possible causes:
- A few massive queries hold slots for a very long time.
- Large rule evaluation groups consume capacity.
- Storage I/O or remote-read latency is high.
- Overly long query timeouts keep requests outstanding.
- One Prometheus replica is down, dumping all traffic onto the survivor.

Do not rely solely on requests/second. Combine **duration**, in-flight gauges, and query logs / top query exemplars (if supported).

### 6.5. Dashboarding Queue Pressure Gated by Active Traffic

```promql
(
  rate(
    prometheus_engine_query_duration_seconds_sum{
      slice="queue_time"
    }[5m]
  )
  /
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  )
)
and
(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  ) > 0
)
```

This filters out windows with zero new observations. If Summary labels include additional fields or the metric is absent, adapt selectors; never interpret No data as `queue=0`.

### 6.6. Measuring Query Sample Scale Rates

```promql
rate(prometheus_engine_query_samples_total[5m])

rate(prometheus_engine_query_samples_read_total[5m])
```

Unit is samples/second per **query engine definitions**. `query_samples_total` counts logical underlying samples, where overlapping range windows count the same sample multiple times. `query_samples_read_total` counts newly read points per evaluator semantics (with differences under `query-cost` for subqueries), **not** exact bytes read from disk.

Correlate sample rate jumps with queue/eval to detect workload shifts. Never announce "disk I/O = 2 GB/s" from either counter.

## 7. Distinguishing Canceled, Timed-Out, and Guardrail-Rejected Queries

### 7.1. Origin and Signal Matrix

| Category | Typical signal | Who stopped the query? | Where measured |
| --- | --- | --- | --- |
| **Client cancellation** | Browser/Grafana closes request or switches dashboard, log `context canceled`/`query was canceled` | Client context canceled | Client/proxy logs; Prometheus logs if logged |
| **Prometheus timeout** | API `503` + `errorType="timeout"` if connection still open | `--query.timeout` or per-request `timeout` budget | HTTP counter/log/error JSON, query timings |
| **Proxy timeout** | Nginx/Ingress returns `504` or gateway-specific code | Proxy deadline expired before upstream | Proxy logs/metrics, request correlation |
| **Client disconnect** | Nginx may log `499` (nonstandard) | Client closed before proxy response | Proxy access logs; Prometheus may have no HTTP response recorded |
| **Max samples in memory** | Query error "would load too many samples" | `--query.max-samples` | API error/log; memory/query size |
| **Query-cost guardrail** | `422 errorType="cost_limit"` for max series/samples read | Optional `query-cost` config | `prometheus_engine_query_rejected_total{reason=...}` |
| **Query-cost duration** | Often `503 timeout`, sometimes execution/storage error | Optional max duration (`query-cost`) | API, `query_rejected_total{reason="max_duration"}` when applicable |
| **Storage/execution** | `422`/`errorType="execution"` or other error | Query/storage layer | API error/logs/TSDB health |
| **Invalid PromQL** | `400 bad_data` or `422 execution` depending on error | Parser/validation/evaluator | API error text, dashboard |
| **Too many requests** | `429` at proxy/gateway if configured | Rate-limit policy | Proxy telemetry, not engine gauges |

There is no immutable 1:1 mapping between HTTP codes and root causes. Intermediate layers can rewrite status codes, and when a client closes the socket the server cannot always send a response.

### 7.2. What Is `ErrQueryCanceled`?

In the PromQL engine, cancellation is represented through Go context:
- `context.Canceled` → `ErrQueryCanceled`.
- `context.DeadlineExceeded` → `ErrQueryTimeout`.
- A query object can also have `Cancel()` invoked by client/request lifecycle.
- Both queued queries waiting for a slot and actively evaluating queries can be halted if their context ends.

Thus, a canceled query might already have consumed CPU/samples or merely waited in the queue. You cannot conclude "canceled = Prometheus bug" from the string alone; verify **who** canceled and **why**.

### 7.3. When Is Client Cancellation Normal?

- User changes time range or switches dashboards before the previous query completes.
- Grafana refreshes a panel while a previous request is still outstanding.
- User closes a browser tab or navigates away.
- Automation client enforces a shorter deadline than the server and cancels proactively.
- A query frontend performs hedging/retries and cancels redundant requests.

This can be **healthy resource-saving behavior**. However, if cancellation rates rise alongside latency while users see broken dashboards and repeated retries, investigate saturation, proxy, or service SLOs.

### 7.4. What Does Server Timeout Mean?

Reference Prometheus CLI flags:
- `--query.timeout`: maximum time before a query aborts; documented default **2m** on current CLI docs (check your running binary).
- Request parameter `timeout=<duration>` can **shorten** the deadline, never extend past the server ceiling.
- The timeout budget can include **queue wait time**, not solely inner evaluation.
- 503 `errorType="timeout"` typically indicates a Prometheus API timeout, though some errors during storage series expansion can surface as 422 execution depending on the case.

**Do not** jump `--query.timeout` from 2m to 20m without analyzing queue/eval causes. Doing so keeps heavy queries holding resources longer and worsens saturation.

### 7.5. `--query.max-samples` and Query-Cost `samples-read` Differ

- `--query.max-samples`: limits how many samples a single query may load into memory during evaluation, documented default **50,000,000**; queries exceeding it error out.
- `global.query_max_samples_read` under the `query-cost` feature: caps **samples read** per feature semantics, distinct from the exact in-memory sample ceiling.
- `global.query_max_series`: caps series touched/read per feature semantics.
- `global.query_max_duration`: duration guardrail that can override timeout ceiling when enabled.

**Never** alter `--query.max-samples` based on `samples_read_total` assuming they share the same budget; they measure two distinct budgets.

### 7.6. 499 Is a Proxy Code, Not a Standard Prometheus API Code

Nginx logs **499** when a client closes the connection before Nginx sends a response (a status extension), useful for measuring client aborts at ingress. **499 is not a standardized HTTP status** and is not emitted by Prometheus's HTTP handler.

Example proxy correlation:

```text
Nginx access log:
  request_id=abc route=/api/v1/query_range
  upstream_response_time=4.2s
  status=499

Prometheus:
  engine query_queue_time climbs
  query canceled / context canceled in logs if present

Grafana:
  panel request canceled when user changed time range
```

You cannot conclude Prometheus failed solely from 499; separate normal user cancellations from genuine queue/latency anomalies.

### 7.7. Not Every Canceled Query Appears in the Query Log

`global.query_log_file` is very helpful, yet:
- Queries blocked before entering the engine or failing auth at a proxy **do not appear** as executed queries.
- Queries canceled early during setup or lost during a process crash may not write a complete JSON line, depending on version.
- A log line with timings does not prove the client received the response.
- Query logs need external rotation and may contain **full PromQL expressions**, which can be sensitive data.

Combine query logs, HTTP responses, and client/proxy telemetry rather than treating one log file as absolute truth.

## 8. Query Concurrency and Limits: Flags to Understand Before Tuning

### 8.1. Prometheus Server CLI Flags

```text
--query.max-concurrency=20
--query.timeout=2m
--query.max-samples=50000000
```

These are **reference defaults from official CLI documentation**, not live flags verified on your cluster. Check `prometheus --help`, `/api/v1/status/flags`, and binary version in reality. These flags belong to Server mode and have no local query role on Agent.

### 8.2. Trade-Offs of Raising Concurrency

When raising `max_concurrency=20` to `40`:
- Can lower **`queue_time`** if CPU/RAM/TSDB have spare headroom and queries are short.
- Can increase **CPU contention, peak memory, and TSDB read amplification** if queries are heavy.
- Can speed up some clients while increasing overall timeouts due to overload.
- Can cause rule evaluations to contend harder against dashboard queries.
- Higher concurrency adds zero extra CPU cores or PVC/remote-backend bandwidth.

Run a **canary benchmark under identical workload**, comparing request rates/errors, queue/`inner_eval`, memory, CPU, and missed rule iterations.

### 8.3. Query Timeout Is Not an End-to-End SLA

A Grafana panel involves:
- Grafana client timeout 30s.
- Ingress timeout 20s.
- Prometheus `--query.timeout=2m`.

A 25s query gets cut by the proxy at 20s even though the server allows 2m. When canceled via context, engine/HTTP metrics reflect an abort; align deadlines across layers.

**Deadline diagram:**

```text
Browser panel deadline = 30s
        |
Ingress proxy timeout = 20s  <-- deadline that wins first
        |
Prometheus query timeout = 120s
        |
Query queue + eval + response
```

Fix root causes by tuning layers cohesively; raising every timeout infinitely is never a sustainable strategy.

### 8.4. Query-Cost Is an Optional Feature, Not Enabled by Default

Some recent Prometheus versions support `--enable-feature=query-cost`; when enabled, it exposes **reloadable limits in `prometheus.yml`**:

```yaml
global:
  query_max_series: 250000
  query_max_samples_read: 20000000
  query_max_duration: 45s
```

**This example is not a production recommendation:** numbers are hypothetical; the feature works only if supported by your binary/version and explicitly enabled. Crucial details:
- Applies to **all** queries evaluated by the engine, including **recording/alerting rules**—not just anonymous API requests.
- Exceeding series/samples-read limits can return `422 errorType="cost_limit"`.
- Duration guardrails usually return `503 timeout`, though storage expansion cases can yield `422 execution`.
- Per-request parameters `max_series`, `max_samples_read`, and `max_query_duration` can only **tighten below** operator ceilings, never expand them; exceeding a ceiling returns `400 bad_data`.
- `prometheus_engine_query_rejected_total` with `reason=max_series|max_samples_read|max_duration` is **only registered when the feature is enabled** in reference source code.
- `reason="max_duration"` **does not count** ordinary `--query.timeout` or per-request `timeout` expirations.

### 8.5. Measuring Guardrail Rejections Appropriately

```promql
sum by (instance, reason) (
  increase(
    prometheus_engine_query_rejected_total[15m]
  )
)
```

Use only after verifying the metric exists and the feature is active. Rising `reason="max_samples_read"` means queries read past the guardrail, **not that clients canceled queries**.

When the feature is disabled:
- An absent metric is expected behavior, not verifiable zero rejections.
- Use HTTP/API error logs and legacy `--query.max-samples`/timeouts for diagnosis.
- Never build a "cost rejection = 0" alert relying on `absent()` and assume the guardrail is active.

### 8.6. Query Limits Can Stop Rules from Evaluating

If you newly enforce low `query_max_series` or `query_max_samples_read`:
- Alerting rules with broad selectors can get rejected.
- Output series fail to write or `for` durations fail to progress.
- Recording rules lose outputs/updates.
- `prometheus_rule_evaluation_failures_total` or rule group missed iterations may rise.

**Therefore, changing limits requires testing rules**, covering both dashboard queries and alerting pipelines; never roll out a guardrail threshold based solely on UI panels succeeding.

## 9. API `stats=all`: Inspecting Timings and Samples of a Specific Query

### 9.1. Why Do API Stats Complement Self-Metrics?

Self-metrics are **aggregated statistics** by instance and phase, omitting raw query text and caller identity to avoid cardinality explosion. When `inner_eval` climbs, you need to know **which query** caused it. The Prometheus HTTP API supports `stats` on `/api/v1/query` and `/api/v1/query_range`, returning timings and sample statistics for **that specific query**.

Do not pass `stats=all` on every dashboard query unnecessarily, because extra logging/stats add overhead; enable intentionally during debugging.

### 9.2. Instant Query with Statistics

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'stats=all'
```

This is a read request targeting an internal/authorized staging endpoint. In production with TLS/SSO, use proper service credentials and avoid pasting sensitive queries/labels into tickets.

### 9.3. Illustrative `data.stats` Response

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [],
    "stats": {
      "timings": {
        "evalTotalTime": 0.009,
        "execQueueTime": 0.001,
        "execTotalTime": 0.010,
        "innerEvalTime": 0.007,
        "queryPreparationTime": 0.001,
        "resultSortTime": 0.0001
      },
      "samples": {
        "totalQueryableSamples": 14,
        "samplesRead": 14,
        "peakSamples": 14
      }
    }
  }
}
```

**This JSON is an abridged illustrative sample**, not live captured output. Exact `stats` fields/semantics vary by version/feature; check real responses. If a query errors out, `stats` may not populate as fully as in a successful response.

### 9.4. Meaning of the Timings

| JSON `data.stats.timings` | Interpretation |
| --- | --- |
| `execQueueTime` | Waiting for a query slot from the concurrency tracker |
| `queryPreparationTime` | Preparing evaluation (selectors/query plan per engine) |
| `innerEvalTime` | Expression evaluation time |
| `resultSortTime` | Sorting output |
| `evalTotalTime` | Total evaluation time per engine stats |
| `execTotalTime` | Total execution time per engine stats |

Use phase breakdowns to see whether a query is slow from **slot queuing** or **heavy execution**. Never equate `execTotalTime` with end-to-end HTTP time, since JSON serialization, proxy/network, and Grafana rendering lie outside.

### 9.5. Meaning of Sample Stats

- `totalQueryableSamples`: logical underlying sample consumption; range windows can logically count the same samples repeatedly across steps.
- `samplesRead`: samples read by the evaluator per engine semantics, avoiding re-counting points in overlapping range windows; does not represent physical storage I/O bytes.
- `peakSamples`: peak in-memory samples during execution when provided by API/version; relevant to `--query.max-samples`.
- `seriesTouched`: series touched during execution, **summed across selectors**; repeated selectors can count the same series more than once.
- `totalQueryableSamplesPerStep` and `samplesReadPerStep`: depend on `stats=all` and feature flags/per-step stats config.

For native histograms, one in-memory histogram carries a different resource weight than a float sample; do not treat raw sample count as an exact RAM estimate.

### 9.6. Range Queries and Choosing `step`

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by(job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T08:10:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

This example uses a **fixed 10-minute window** to keep load low. Do not assume every environment has `http_requests_total` or data on this date. For the same query and time range:
- `step=15s` evaluates more points than `step=60s`.
- Range vectors/subqueries read overlapping windows, so cost does not always scale linearly with step.
- `limit=<N>` caps **returned series** on certain query types, **without guaranteeing** the query reads fewer samples.
- Optimize high-cardinality selectors; never scan the entire cluster across years in one request.

### 9.7. Enable `cost=true` Only When Supported

With `--enable-feature=query-cost` and a supporting API version:

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'cost=true'
```

`data.cost` can compare `estimated.seriesTouched/samplesRead` against `actual`. This estimate is informational, **not** used directly to reject queries; guardrails enforce actual running cost. Cost estimation adds overhead and holds a concurrency slot. If the feature is off, do not interpret missing `data.cost` as zero cost.

### 9.8. Comparing the Same Expression Across Two Replicas

To diagnose why P-A is slower than P-B, verify:
- Identical expression, start/end/step/`stats`, and data/retention state.
- Identical version, query flags, and `remote_read` config.
- Identical target/series cardinality, or understand differences.
- No load imbalance caused by Grafana or proxy routing.
- Aligned clocks and comparable sample freshness.
- Multiple observations, never concluding from a single random request.

`execQueueTime` of 2s on P-A vs 5ms on P-B signals concurrency contention to investigate, yet does not prove P-A lacks CPU if P-B simply receives less dashboard traffic.

## 10. Query Log: Finding Which PromQL Queries Take Time

### 10.1. Enabling Query Logging Under `global`

In **`prometheus.yml`**:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_log_file: /prometheus/query.log
```

`query_log_file` belongs under `global`. After updating config, trigger a valid Prometheus **reload** via your operational tool (SIGHUP / Operator config reloader; `/-/reload` only when lifecycle is enabled over a trusted channel). Never open the lifecycle API publicly just to debug.

**Important:** `query_log_file` does **not** belong in `web.yml` TLS/Basic Auth, is not CLI `--query.max-concurrency`, and does not exist unless explicitly configured.

### 10.2. Confirming the Query Log Actually Works

```promql
prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

- `query_log_enabled=1`: query logging is enabled per self-metric.
- `query_log_enabled=0`: disabled (normal when logging is off).
- `query_log_failures_total` climbing: query log write errors; check file permissions, disk, and path.
- `No data`: self-scrape down, metric absent, or uncollected; do not replace with 0.

Enabling logging without writable storage can lose diagnostic data; monitor filesystem space and rotation.

### 10.3. JSON Lines Format per Documentation

Example JSON for one query:

```json
{
  "params": {
    "query": "up == 0",
    "start": "2026-12-06T08:00:00Z",
    "end": "2026-12-06T08:00:00Z",
    "step": 0
  },
  "stats": {
    "timings": {
      "evalTotalTime": 0.012,
      "execQueueTime": 0.003,
      "execTotalTime": 0.015,
      "innerEvalTime": 0.008,
      "queryPreparationTime": 0.002,
      "resultSortTime": 0.0001
    }
  },
  "ts": "2026-12-06T08:00:01Z",
  "httpRequest": {
    "clientIP": "10.0.0.15",
    "method": "GET",
    "path": "/api/v1/query"
  }
}
```

**Hypothetical example**, not a real log line. Depending on version, fields may vary or appear only for specific request types. Query logs can also include `ruleGroup` with `file` and `name` for recording/alerting rule evaluations.

### 10.4. Questions the Query Log Answers

- Which PromQL expressions have high `execQueueTime`?
- Are there range queries with tiny `step` and huge `start-end`?
- Is a rule group causing unusual load during evaluations?
- Is a particular caller IP continuously firing slow queries?
- Did a recent config change spike `queryPreparationTime` or `innerEvalTime`?
- Were queries failing/canceled before being logged? Correlate HTTP/proxy/logs.

**Never** treat `httpRequest.clientIP` in the query log as the end user: docs note it is the **network client IP** seen by Prometheus, ignoring `X-Forwarded-For`. Behind a reverse proxy, client IP will be the proxy's IP. Identifying actual users/services requires audit logs **at the trusted proxy/SSO**.

### 10.5. Distinguishing Query Log from Active Query Tracker

There are **two easily confused mechanisms**:
- `global.query_log_file`: JSON log of queries per query logging docs, containing timings and query text.
- **Active query tracker**: tracks in-flight queries and concurrency, optionally persisting state to report active queries after a crash per runtime/version structure.

Do not assume the active-query tracker file is a JSON query log you can tail instead. Never edit or delete active-query state files just to shrink queues; doing so risks query engine consistency and crash diagnostics.

### 10.6. Use Query Logging Temporarily When Needed, Protecting Data

Query text can expose:
- Internal hostnames, namespaces, and service paths.
- Sensitive label values, tenants, or PII if instrumentation leaked them.
- Rule names, filenames, or route context.
- Time ranges and user query habits.

Requirements:
1. Place the query log on a sized volume so it cannot fill the TSDB PVC.
2. Enforce minimal file permissions; never log raw secrets.
3. Rotate externally, because Prometheus **does not rotate the query log itself** per official docs.
4. Set retention per policy.
5. Extract redacted evidence; never paste full logs into public chats/tickets.
6. Disable query logging once resolved if policy permits short-term debugging only.
7. Monitor `query_log_failures_total` and disk usage.

### 10.7. Query Log Is Not a Perfect Cancellation Meter

A canceled request may:
- Enter the engine and produce a log line.
- Cancel while queued/parsing without logging as a completed query.
- Receive 499 from a proxy before ever reaching Prometheus.
- Time out on the client while Prometheus continues processing briefly in its pipeline.
- Hit server timeout and log an error JSON if the client socket stayed open.

Define a consistent contract for **what counts as a "canceled query"** before putting a cancellation rate in an SLO.

## 11. Grafana, Proxies, API, and Recording Rules: Where Does Query Load Come From?

### 11.1. One Grafana Dashboard Can Fan Out Many Requests

Consider a dashboard with:
- 25 panels, 2 expressions each.
- Refresh every 10 seconds.
- 10 concurrent viewers.
- Some panels calling `/query_range`, others `/query`.

Simple upper-bound estimate: `25 × 2 × 10 = 500` target query evaluations per refresh if every panel/viewer fires independently without caching/dedup. In practice, Grafana applies caching, batching, and data frame optimizations; use **API/proxy telemetry** to measure real QPS.

Simultaneous refreshes can create **burst queues** even when average QPS looks modest. Before raising concurrency, consider lengthening refresh intervals, tuning interval/step, adding sensible recording rules, and using controlled query-frontend caching.

### 11.2. Inspecting the Grafana Query Inspector

Grafana Query Inspector / browser Network tab reveals:
- Datasource, request path, and exact query expression.
- Request timing, status, and response size.
- Time range, step, `maxDataPoints`, and interval.
- Timeouts, cancellations, or backend error bodies.
- Duplicate queries emitted by multiple panels.

Never copy tokens, cookies, or sensitive labels when exporting from the Inspector. When Grafana reports a canceled request, check whether **the user switched dashboards**, polling restarted, or the backend actually timed out.

### 11.3. Proxies Provide Complementary Metrics

At Nginx/Envoy/Ingress/Gateway, monitor per route/datasource:
- Request rate and 2xx/4xx/5xx/499/504 (proxy-dependent).
- `request_time`, `upstream_response_time`, or HTTP server duration histograms.
- Active connections, retries, rate limiting, and upstream errors.
- Request ID, authenticated client identity, and source network.
- Upstream target (Prometheus A vs B).

**Nginx 499** usually means the client closed the connection; **504** usually means a gateway timeout. Neither is a default status inside `prometheus_http_requests_total`. Correlate by time window and request ID rather than looking only at total 5xx.

### 11.4. Query Frontends and Long-Term Backends Add Extra Queues

With Thanos/Mimir/Cortex or a query frontend:
- Query schedulers and frontends maintain their own concurrency limits, queues, and rate limits.
- Local Prometheus metrics do not cover the **central query path**.
- Grafana querying a Mimir datasource does not run the local scraper Prometheus's PromQL engine.
- Raising `--query.max-concurrency` on local Prometheus **will not fix** backend scheduler queuing.

Identify the **datasource** Grafana points to and the actual query execution owner. For Prometheus Agent, metrics and querying belong to the remote backend, never the local Agent.

### 11.5. Recording Rules Also Invoke the Engine Without HTTP Traffic

A recording/alerting rule:
- Is triggered by the Prometheus rule manager on `evaluation_interval`.
- Invokes the query engine to evaluate expressions.
- Competes for CPU, memory, and query concurrency with API calls.
- Exposes metrics such as `prometheus_rule_group_last_duration_seconds`, `prometheus_rule_group_interval_seconds`, `prometheus_rule_group_iterations_missed_total`, and `prometheus_rule_evaluation_failures_total` (verify version).
- Does not count as an HTTP request to `/api/v1/query` even when running identical PromQL.

Thus, when `prometheus_engine_queries` climbs while HTTP QPS barely changes, inspect **rule group execution** rather than suspecting broken HTTP metrics.

### 11.6. Consequences of Slow Rule Evaluations

If a 30s rule group takes 45s to evaluate:
- It risks missed iterations.
- Alert `for` progression becomes irregular.
- Recording rule outputs lag, making dashboards relying on them stale.
- CPU and `inner_eval` climb simultaneously.

Do not optimize dashboards while ignoring rules. For continuous reliability, prioritize restoring rule evaluator SLAs over boosting API limits.

### 11.7. Comparing Rule Duration Against Rule Interval

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
and
(
  prometheus_rule_group_interval_seconds > 0
)
```

This is the **ratio of last evaluation duration / interval** (when metrics/labels match), not CPU percentage or p99. When approaching or exceeding 1, inspect rule group pressure and missed iterations. Account for whether groups/rules run concurrently or sequentially per config and version.

## 12. Designing a Query Self-Monitoring Dashboard

### 12.1. A Dashboard Must Answer Four Questions

Minimum layout:

| Section | Recommended panels | Action on anomaly |
| --- | --- | --- |
| Query traffic | HTTP QPS/error ratio by `handler/code`, per-instance | Identify which client/backend increased load |
| Latency | HTTP p50/p95/p99, engine `queue_time` and `inner_eval` Summary | Separate queue-bound vs compute-bound |
| Concurrency | `engine_queries`, `concurrent_max`, outstanding/limit indicator | Spot slot pressure, bursts, and replica imbalance |
| Cost & failures | Logical/read sample rates, rule failures, timeouts/499/504, query log health | Pinpoint expensive queries and cancel origins |
| Infrastructure | CPU usage/throttling, memory, disk I/O, TSDB head series, restarts/`up` | Separate compute, storage, and capacity limits |

Keep `cluster`/`instance`/`replica` labels per actual datasource labels. Under HA, a cluster average can look green while P-A times out on every request.

### 12.2. Panel 1 — Engine Outstanding and Limit

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max
```

Plot both lines in **queries**. Title the panel "Outstanding queries (running + waiting) vs execution limit", not "Active CPU query utilization".

### 12.3. Panel 2 — Queue Mean and Evaluation Mean

```promql
rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="queue_time"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="queue_time"
    }[5m]
  ), 1e-9
)

rate(
  prometheus_engine_query_duration_seconds_sum{
    slice="inner_eval"
  }[5m]
)
/
clamp_min(
  rate(
    prometheus_engine_query_duration_seconds_count{
      slice="inner_eval"
    }[5m]
  ), 1e-9
)
```

Unit is **seconds per observation**. When count rates are low, averages get noisy; display observation QPS and a No data indicator alongside.

### 12.4. Panel 3 — HTTP Request p95, QPS, 5xx

```promql
histogram_quantile(
  0.95,
  sum by (le, instance, handler) (
    rate(
      prometheus_http_request_duration_seconds_bucket{
        handler=~"/api/v1/query(_range)?"
      }[5m]
    )
  )
)

sum by (instance, handler) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?"
    }[5m]
  )
)

sum by (instance, handler, code) (
  rate(
    prometheus_http_requests_total{
      handler=~"/api/v1/query(_range)?",
      code=~"5.."
    }[5m]
  )
)
```

API 503 rising alongside queue p95 suggests saturation timeouts, yet logs/`errorType`/proxy timeouts are still needed to confirm.

### 12.5. Panel 4 — Query Samples Consumed

```promql
sum by (instance) (
  rate(prometheus_engine_query_samples_total[5m])
)

sum by (instance) (
  rate(prometheus_engine_query_samples_read_total[5m])
)
```

Display as separate series; never add them into "total samples", as they measure **two distinct counting models**. Rate surges synchronized with dashboard reloads point to eval cost increases even when storage cardinality is flat.

### 12.6. Panel 5 — Rules and Log Health

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])

increase(prometheus_rule_evaluation_failures_total[15m])

prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

Do not put four metrics with different units on one shared axis. Use table or stat panels. `query_log_enabled=0` is normal when policy leaves logging off; never alert "query_log_enabled=0" unless policy mandates it stays on continuously.

### 12.7. Panel 6 — Failure Classification Sourced Appropriately

- **Prometheus HTTP 503/5xx:** from `prometheus_http_requests_total`, status evidence only.
- **Proxy 499/504:** from proxy logs/metrics, not Prometheus HTTP metrics.
- **Grafana errors/cancellations:** from datasource/plugin logs or telemetry.
- **Query-cost rejections:** from `prometheus_engine_query_rejected_total` only when enabled.
- **Server query timeouts:** from JSON `errorType`/request logs; no guaranteed universal timeout-specific self-counter exists.

Include log/correlation links in the Grafana dashboard. Never title a panel "Canceled queries/s" built purely from all 5xx codes.

### 12.8. Preventing the Dashboard from Adding Load

A self-monitoring dashboard refreshing every 5s with heavy `histogram_quantile` queries across dozens of replicas can worsen an incident. Recommendations:
- Refresh every 30s/1m or per alerting SLO.
- Use recording rules for valid aggregations when expressions are expensive.
- Scope selectors by `job`/`instance`.
- Point to an independent monitoring backend if the local query engine is overloaded.
- Avoid scanning days of historical queries on every refresh.
- Keep triage panels and queries minimal yet sufficient.

## 13. Alerting and Recording Rules for Query Performance

### 13.1. Thresholds Are Examples Only

These expressions are templates requiring **metric, label, version, and SLO verification** before production use. Specifically, `prometheus_engine_queries` counts **running + waiting**, so its threshold reflects outstanding pressure rather than exact % busy slots. Alerting rules evaluated by the congested Prometheus itself can also stall; critical alerts need an independent observer or HA peer.

### 13.2. Example Rule Group

```yaml
groups:
  - name: prometheus-query-self-monitoring
    interval: 30s
    rules:
      - alert: PrometheusQueryOutstandingNearLimit
        expr: |
          (
            prometheus_engine_queries
            /
            prometheus_engine_queries_concurrent_max
          ) > 0.85
          and
          prometheus_engine_queries_concurrent_max > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus {{ $labels.instance }} outstanding queries high'
          description: >-
            Outstanding/execution limit > 85%.
            NOT percentage of active slots;
            check queue time and CPU/memory.

      - alert: PrometheusQueryQueueMeanHigh
        expr: |
          (
            rate(
              prometheus_engine_query_duration_seconds_sum{
                slice="queue_time"
              }[5m]
            )
            /
            clamp_min(
              rate(
                prometheus_engine_query_duration_seconds_count{
                  slice="queue_time"
                }[5m]
              ), 1e-9
            )
          ) > 0.5
          and
          rate(
            prometheus_engine_query_duration_seconds_count{
              slice="queue_time"
            }[5m]
          ) > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus {{ $labels.instance }} waiting long for query slots'
          description: >-
            Mean queue_time > 0.5s, evaluate
            QPS, query limits, and rule engine load.

      - alert: PrometheusQueryHTTP5xxHigh
        expr: |
          (
            sum by (job, instance, handler) (
              rate(
                prometheus_http_requests_total{
                  handler=~"/api/v1/query(_range)?",
                  code=~"5.."
                }[5m]
              )
            )
            /
            clamp_min(
              sum by (job, instance, handler) (
                rate(
                  prometheus_http_requests_total{
                    handler=~"/api/v1/query(_range)?"
                  }[5m]
                )
              ), 1e-9
            )
          ) > 0.05
          and
          sum by (job, instance, handler) (
            rate(
              prometheus_http_requests_total{
                handler=~"/api/v1/query(_range)?"
              }[5m]
            )
          ) > 0.1
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus HTTP API query 5xx elevated'
          description: >-
            5xx ratio >5% with sufficient traffic.
            Do NOT assume 5xx = client canceled.
            Correlate errorType, logs, and proxy 499/504.

      - alert: PrometheusQueryLogWriteErrors
        expr: |
          increase(prometheus_engine_query_log_failures_total[15m]) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: 'Query log write errors'
          description: >-
            Check query.log path/permissions,
            disk free, and log rotation.

      - alert: PrometheusRuleEvaluationFailures
        expr: |
          increase(prometheus_rule_evaluation_failures_total[15m]) > 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: 'Prometheus rule evaluation failed'
          description: >-
            Check rule expressions, query-cost limits,
            TSDB, and engine saturation.
```

**Deployment caveats to note:**
- `job`/`instance`/`handler` may differ in real self-scrapes; missing series will not fire alerts.
- With `concurrent_max=-1` or No data, the ratio is invalid; filter `>0` and keep separate `up`/inventory alerts.
- `HTTP5xxHigh` omits errors generated by a proxy before requests reach Prometheus.
- `0.5s` queue, `85%` outstanding/limit, and `5%` 5xx are illustrative; calibrate to baseline/SLO.
- Rule groups running on the overloaded server itself can miss iterations. Deploy an external monitor for independent on-call alerting.
- Run `promtool check rules`, rule unit tests, and staged rollouts; never assume YAML is verified before running those checks.

### 13.3. Recording Rules for Dashboards

```yaml
groups:
  - name: prometheus-query-recording
    interval: 1m
    rules:
      - record: prometheus:query_queue_seconds:mean5m
        expr: |
          rate(
            prometheus_engine_query_duration_seconds_sum{
              slice="queue_time"
            }[5m]
          )
          /
          clamp_min(
            rate(
              prometheus_engine_query_duration_seconds_count{
                slice="queue_time"
              }[5m]
            ), 1e-9
          )

      - record: prometheus:http_query_requests:rate5m
        expr: |
          sum by (job, instance, handler) (
            rate(
              prometheus_http_requests_total{
                handler=~"/api/v1/query(_range)?"
              }[5m]
            )
          )
```

These metric names are **custom operator-defined names**, not built-in metrics. Across multiple clusters, keep `cluster`/`replica` identity as required by your datasource; never collapse identically named jobs/instances. Add low-traffic label guards when you prefer No data over a 0 mean.

### 13.4. Meaningless Alerts to Avoid

- "Canceled queries/s" from `sum(rate(prometheus_http_requests_total{code=~"5.."}[5m]))`: 5xx does not equal cancellation.
- "Global p99" from `avg(prometheus_engine_query_duration_seconds{quantile="0.99"})`: Summary quantiles cannot be aggregated that way.
- "Concurrency utilization" from `engine_queries/max`: the numerator includes waiting queries.
- "Query log disabled = critical" when logging is intentionally enabled only during incidents.
- "No query samples = 0 resource consumption" when the metric is missing due to self-scrape being down.

Set severity by real user impact—query SLOs, Grafana timeouts, missed rules, failed alert evaluations—rather than just a ratio nearing a cap.

## 14. Optimization Workflow: Fix Root Causes Before Raising Limit Flags

### 14.1. Decision Sequence for Slow Queries

1. **Locate query owner:** Grafana datasource pointing to local Prometheus, Thanos/Mimir/query frontend, API automation, or rule engine?
2. **Compare HTTP vs engine:** How does Prometheus HTTP p95 compare to proxy/Grafana p95?
3. **Separate phases:** Is queue time or inner evaluation dominant?
4. **Measure contention:** `engine_queries`, `concurrent_max`, slot queuing, per-replica routing.
5. **Measure cost:** `samples_total/read_total`, `stats=all`/query log, cardinality.
6. **Measure infrastructure:** CPU/throttling, RAM, GC, disk/TSDB IOPS, remote read.
7. **Classify errors:** Client cancel, timeout, cost-limit, too-many-samples, proxy timeout, or storage error.
8. **Pick smallest mitigation:** Cut Grafana fanout/range/step, optimize expressions, add recording rules, add capacity, or canary concurrency.
9. **Verify:** HTTP p95 SLO, queue/`inner_eval`, `errorType`, rules, `remote_write`, resource headroom.
10. **Roll back:** Restore flags/datasources/workloads if rules/alerts degrade or memory spikes dangerously.

### 14.2. Quick Diagnostic Table

| Signal | Do NOT do immediately | Check/fix first |
| --- | --- | --- |
| High queue, low eval, spare CPU/RAM | Raise timeout indefinitely | Grafana refresh/bursts, queue contention, canary `max-concurrency` |
| High queue and high eval | Raise `max-concurrency` sharply | Heavy query selectors, cardinality, disk/CPU, scaling |
| High HTTP p95, low engine time | Raise `max-samples` | Serialization/response size, proxy/network, client render |
| Missed rules rising | Inspect only Grafana | Rule groups, evaluation interval, engine/query-cost pressure |
| 503 timeout | Assume user cancel | API `errorType`, queue/eval, client/proxy deadlines |
| High proxy 499 | Blame Prometheus 499 | Client cancellations and Grafana navigation/retry behavior |
| 422 `cost_limit` | Raise all limits | Query scope/series touched and policy, impact on rules |
| One replica failing | Cluster-sum and mask it | Compare flags, routing, TSDB, CPU per replica |
| Self-metrics No data | Fill with zeros | `up`, discovery, metric version, external observer |

### 14.3. Adjusting Query Range/Step Correctly

For a 30-day range query:
- `step=1s` yields roughly **2,592,001 evaluation points per series**.
- `step=60s` yields roughly **43,201 points per series**.
- Queries still scan underlying data for range selectors/subqueries, so savings are not strictly linear in step.
- Do not make steps too coarse if dashboards must catch sub-minute spikes.

Example expression with targeted selectors:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

If a dashboard genuinely needs all services, do not hardcode `service="checkout"` and break its intent. Precompute common aggregations via recording rules when output cardinality is bounded.

### 14.4. Raising Concurrency Is a Trade-Off Experiment

**Hypothetical** example:
- Baseline `max=20`: mean queue 400ms, eval 100ms, memory 50% of limit.
- Staging `max=24`: mean queue 170ms, eval 120ms, memory 65%.
- Staging `max=32`: mean queue 80ms, eval 260ms, memory 92%.

`max=32` cuts queuing yet pushes eval and peak memory dangerously; `max=24` balances better. **Never** copy these figures as real benchmark results or universal defaults.

### 14.5. Deadlines Across Three Layers

```text
Grafana timeout = 30s
  → Proxy timeout = 20s
    → Prometheus --query.timeout = 120s
      → Queue + evaluation
```

A 25s query gets **cut by the proxy at 20s** before Prometheus hits 120s. Raising server timeout will not fix the client error. Check retries and cancellation propagation; uncontrolled proxy retries multiply load.

### 14.6. Actions That Do Not Fix Root Causes

- Deleting `queries.active`, WAL, TSDB, or PVC to "drain the query queue".
- Disabling all recording/alerting rules to speed up dashboards without an incident owner.
- Setting `--query.max-samples` arbitrarily huge without benchmarking.
- Removing all proxy timeouts/cancellations, letting requests hold resources forever.
- Leaving full query logs on forever without rotation or access controls.
- Treating Agent mode as a local query server; Agent provides no PromQL query engine.

## 15. Independent Monitoring of Prometheus When the Query Engine Fails

### 15.1. Limits of Self-Monitoring

When Prometheus is overloaded:
- `/metrics` may still emit self-metrics even while local `/api/v1/query` times out.
- Recording/alerting rules on the failing Prometheus may fail to fire alerts about **rule engine health**.
- Grafana dashboards pointing at the broken Prometheus show No data; that **does not prove latency = 0**.
- A server experiencing OOM, downtime, or WAL replay emits no fresh self-metrics; old series vanish or go stale past lookback.
- Both HA replicas can fail together if sharing CPU/volume/network failure domains or receiving the same expensive queries.

Therefore, use an **independent Prometheus / central monitor** scraping each Prometheus Server's `/metrics`, tracking `up`, readiness, resource/cgroup metrics, and query HTTP SLIs. Alertmanager must also have an HA notification path.

### 15.2. Basic Self-Scrape Configuration

```yaml
scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ['localhost:9090']
        labels:
          role: prometheus-server
```

If the listener enforces TLS/Basic Auth/mTLS, configure `scheme: https` and client `tls_config`/`basic_auth` properly—never open `/metrics` publicly just for self-scrape. A self-scrape job **never replaces** an external observer when the process dies.

### 15.3. Independent Signals to Collect

| Level | Signals | Meaning |
| --- | --- | --- |
| Process/network | `up` from external observer, `prometheus_ready`, connection probes | Is the process reachable? |
| Query API | Small synthetic `up`/short query probe with proper auth | Is the query path serving? |
| Engine | `engine_queries`, `concurrent_max`, duration slices | Queue/eval saturation |
| Resources | CPU usage/throttling, memory working set, OOM, disk latency | Compute/storage bottlenecks? |
| Rules | Missed iterations / evaluation failures | Are alerting/recording rules evaluating? |
| Proxy/Grafana | 499/504/error rates, latency, retries | Upstream cancellations/drops? |
| HA topology | Replica/service health, datasource routing | Is one replica masking another's failure? |

Synthetic queries should use small expressions and sensible cadences; never fire multi-day range queries every few seconds against an overloaded Prometheus. To measure user-perceived SLOs, place probes in the same failure domain as Grafana/clients, not solely on localhost.

### 15.4. Rule Group Duration/Interval

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
)
and
(
  prometheus_rule_group_interval_seconds > 0
)

increase(
  prometheus_rule_group_iterations_missed_total[15m]
)
```

That ratio is **last evaluation duration / interval**, not CPU utilization or p99. If >1 or `missed` increases, alert evaluation SLAs are at risk even if simple HTTP queries still return 200. Verify labels and availability per version.

### 15.5. Do Not Turn Query Logging Into a New Load Source

Avoid:
- Calling `/api/v1/series` across an entire namespace every 5s to hunt expensive queries.
- Passing `stats=all` on every 5s panel refresh unnecessarily.
- Enabling `query_log_file` permanently without rotation and filling up the PVC.
- Treating total HTTP requests as proxy 499 counts when they belong to different layers.

Choose **cheap, sufficient** self-metrics, temporary query logging, and separation between the query engine and its monitoring source.

## 16. Hypothetical Case Study: "Grafana Takes 20 Seconds, One Prometheus Replica Is Congested"

### 16.1. Scenario

Two Prometheus HA replicas share identical targets yet receive unequal query traffic:
- P-A: `--query.max-concurrency=20`, primary upstream for Grafana.
- P-B: limit 20, yet Grafana sends almost no queries to it.
- Dashboards have 30 panels refreshing every 10s with large range queries.
- A newly deployed rule runs a join over high-cardinality range data.

Illustrative observation table:

| Metric | P-A | P-B |
| --- | ---: | ---: |
| `engine_queries` peak | 38 | 7 |
| `queries_concurrent_max` | 20 | 20 |
| Mean `queue_time` 5m | 2.1s | 0.02s |
| Mean `inner_eval` 5m | 1.8s | 0.3s |
| HTTP query p95 | 18s | 1s |
| HTTP 503 (5m) | 17 | 0 |
| CPU throttled periods | 45% | 8% |
| Rule missed iterations | 3 | 0 |

These numbers are **purely hypothetical** for analysis, not benchmarked.

### 16.2. Diagnosis

1. P-A `engine_queries=38 > max 20`: clear outstanding pressure. **Never** call this "190% running slots used".
2. Mean queue 2.1s and `inner_eval` 1.8s: **both slot contention and expensive queries** are present.
3. HTTP 503 evidences probable timeouts/aborts; inspect `errorType`/logs to classify.
4. P-B lightly loaded: inspect Grafana datasource routing, sticky connections, proxy load balancing, and HA differences.
5. Missed rules: can degrade alert freshness; prioritize fixing over dashboard polish.
6. 45% CPU throttled periods slow throughput further; inspect CPU cores, memory/disk, and query samples.
7. `stats=all` and query logs identify the exact heavy range queries and recording rule group.
8. Cut refresh/fanout, tune `step`, optimize joins; use query frontend/caching if available in the architecture.
9. Raise max concurrency **only via canary and backed by resource headroom**.
10. Re-measure post-canary: HTTP p95, queue/eval, HTTP errors, proxy 499/504, missed rules, and per-replica resource usage.

### 16.3. Why Not Jump `max=20` Straight to `max=100`?

Because `inner_eval` is already long and CPU is throttling. Setting concurrency too high causes:
- Many heavy queries scanning TSDB simultaneously, spiking peak samples and GC.
- RAM OOM risk and Node pressure.
- Increased disk/remote-read contention.
- Rule evaluations starved of slots and higher missed iterations.

Prioritize cutting **workload cost** and balancing traffic before touching concurrency. A tuning change that shrinks queue time by breaking availability is not an optimization.

### 16.4. Recovery Criteria

- HTTP query p95/p99 and user-perceived Grafana latency meet defined SLAs/SLOs.
- `queue_time` and outstanding pressure stop climbing persistently.
- 503/504 drop and client cancellations are classified separately.
- Rule evaluation misses/errors return to baseline.
- Both P-A and P-B emit self-metrics and keep healthy scraping/TSDB.
- Query optimizations did not strip meaningful expressions/labels.
- Owners exist for Grafana refresh policy, recording rules, and query capacity.

## 17. Read-Only Staging Lab and Test Matrix

### 17.1. Safety Before Starting

The commands below are provided for learners to execute in **authorized staging**, **not executed during content authoring**. The goal is diagnosing via **read-only API calls** and small synthetic queries. Never run concurrency floods, expensive full-range queries, or intentional OOMs in production just to "test timeout".

If the environment uses TLS/SSO, use internal endpoints and secret-store-managed credentials; never skip TLS verification or print tokens in commands/logs. If lacking permissions, record **NOT_RUN**.

### 17.2. Step 1 — Record Version, Flags, Mode

```bash
prometheus --version

curl -sS 'http://127.0.0.1:9090/api/v1/status/flags'
```

Verify `--agent` is disabled on the target Server, and inspect `--query.max-concurrency`, `--query.timeout`, `--query.max-samples`. If the flags API is auth-protected, use valid read-only credentials or reviewed config. Never open public APIs to bypass 401.

### 17.3. Step 2 — Inspect Self-Metrics Types and Labels

```bash
curl -sS 'http://127.0.0.1:9090/metrics' |
  grep -E '^(# TYPE prometheus_engine_query_duration_seconds|# TYPE prometheus_http_request_duration_seconds|prometheus_engine_queries|prometheus_engine_query_log_enabled)'
```

This is a read-only check **when authorized to read `/metrics`**. With TLS/mTLS enabled, pass matching curl client flags.

Record:
- Is `query_duration_seconds` a Summary?
- Does `duration_histogram_seconds` exist in this version?
- Is `engine_queries_concurrent_max` positive?
- Are `query_samples_read_total` and `query_cost` metrics present?
- Do HTTP handler labels match `/api/v1/query_range` or differ?
- Is `/metrics` UP with adequate scrape coverage?

### 17.4. Step 3 — Capture PromQL Baselines

```promql
prometheus_engine_queries
prometheus_engine_queries_concurrent_max
prometheus_engine_query_duration_seconds{slice="queue_time",quantile="0.99"}
prometheus_engine_query_duration_seconds{slice="inner_eval",quantile="0.99"}
rate(prometheus_engine_query_samples_total[5m])
sum by(instance, handler, code) (rate(prometheus_http_requests_total[5m]))
```

Record `job/instance`, 5m window, and UTC timestamp. Avoid wiping out replica identity via fleet-wide aggregation.

### 17.5. Step 4 — Test an Instant Query with `stats=all`

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-self"}' \
  --data-urlencode 'stats=all'
```

If the job differs, substitute an authorized existing series selector. Read `data.stats.timings` and `samples` without confusing units. Never post unredacted internal labels publicly.

### 17.6. Step 5 — Small Range Query, Comparing `step`

```bash
curl -sSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T08:05:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Sample timestamps may fall outside actual retention: choose a **recent 5-minute staging window** if output is needed. Never widen ranges to months or shrink steps to milliseconds just to provoke timeouts.

### 17.7. Step 6 — Compare Engine vs HTTP vs Proxy

Across two Prometheus replicas:
- Select identical time range and query.
- Read `engine_queries/max` per instance.
- Compare mean `queue_time` and `inner_eval`.
- Compare HTTP p95 by `query`/`query_range` handler.
- If a proxy exists, compare upstream duration and `499/504` statuses.
- Inspect CPU, memory, and missed rules.

**Never** equate Nginx 499 with 499 in `prometheus_http_requests_total`. Document exact metric sources and semantics.

### 17.8. Step 7 — Controlled Query Logging

If query logging is already enabled, inspect **authorized** JSON lines and rank top slow queries by `execQueueTime`/`innerEvalTime`. If disabled, modifying `global.query_log_file` is a **config change** needing approval, not a read-only operation; mark `NOT_RUN` if unapproved. Check:
- `query_log_enabled` = 1 when enabled.
- `query_log_failures_total` not incrementing.
- Log rotation and permissions configured on the file.
- Sensitive details redacted.

### 17.9. Step 8 — Catalog Cancellations/Timeouts Across All Three Sides

- Prometheus API error body: `errorType` and message.
- Proxy status: 499/504/502 if present.
- Grafana datasource/client errors and navigation/cancel logs.
- Query log, version flags, and `query-cost` rejection metrics when enabled.

Aim for an **incident taxonomy**, not "count all 5xx as canceled". Claim an exact cancellation rate only when backed by contracted instrumentation.

### 17.10. Safe Test Matrix

| Test | Input/condition | Expected |
| --- | --- | --- |
| T1 | Small `up` query | Succeeds, `stats` contains version-appropriate timings |
| T2 | Compare P-A and P-B | Preserves identity, reveals queue/eval per replica |
| T3 | Zero query traffic | Count rate near/at 0, mean may be No data/NaN |
| T4 | Query log disabled | `Enabled=0` expected, not a failure |
| T5 | Query log enabled (if permitted) | `Enabled=1`, failures flat, rotated externally |
| T6 | HTTP query handlers | `handler,code` Counter reflects real labels |
| T7 | Small valid API timeout (staging) | Properly classifies response without flooding |
| T8 | Grafana client cancel in staging | Correlate client/proxy/logs without expecting a universal counter |
| T9 | Proxy generates 504 | Distinguishes proxy failure from Prometheus HTTP 503 |
| T10 | `query-cost` toggled by version | Guardrail metrics appear only when feature enabled |
| T11 | Rule evaluation during dashboard peak | Compares missed iterations and query pressure |
| T12 | One Prometheus replica unqueryable | Independent observer detects and alerts |

T7–T9 may be skipped if staging lacks an approved fault/test harness. Never induce real outages or block production networks to check boxes; mark **NOT_RUN** with reason.

### 17.11. Lab Report Template

```text
TEST_ID:
UTC_TIME_RANGE:
PROMETHEUS_VERSION_AND_MODE:
INSTANCE / CLUSTER / REPLICA:
QUERY_MAX_CONCURRENCY / QUERY_TIMEOUT / QUERY_MAX_SAMPLES:
QUERY_COST_FEATURE_ENABLED:
QUERY_EXPRESSION (redacted):
CLIENT / DATASOURCE:
HTTP_HANDLER_AND_STATUS:
PROXY_STATUS / REQUEST_ID:
STATS_EXEC_QUEUE / INNER_EVAL / TOTAL:
ENGINE_QUERIES / CONCURRENT_MAX:
QUERY_SAMPLE_LOGICAL / READ_RATE:
QUERY_LOG_ENABLED / FAILURES:
ERROR_TYPE_AND_MESSAGE (redacted):
RULE_MISSED_ITERATIONS:
CPU / MEMORY / DISK:
OUTCOME: PASS | NEEDS_FIX | INSUFFICIENT_DATA | NOT_RUN
ROOT_CAUSE_HYPOTHESIS:
OWNER_AND_NEXT_ACTION:
```

Record evidence from authorized environments; never fabricate outputs or paste raw user data/credentials. The ultimate goal is answering **where slowness sits, who canceled, and whether flag tuning genuinely improved SLOs**.

## 18. 15-Step Runbook When Queries Are Slow or Canceled

### 18.1. Start from User Scope

1. **Log incident ID + UTC:** Which dashboard, datasource, request path, and how many users affected?
2. **Pick exact query owner:** Does Grafana point to local Prometheus, Thanos/Mimir query frontend, or a remote backend?
3. **Classify status:** Browser/client cancel, proxy `499/504`, API `503 timeout`, `422 cost_limit/execution`, `400 bad_data`, or "No data"?
4. **Identify server:** Are P-A/P-B both taking traffic? Is one replica down or traffic pinned via stickiness?
5. **Check `/metrics`/`up`:** Are query engine self-metrics available? If not, switch to an external observer.
6. **Compare engine gauges:** Outstanding `queries` and `concurrent_max` (check limit >0; never call ratio "slot utilization").
7. **Read phase durations:** Per-instance `queue`/`prepare`/`inner_eval`/`result_sort` p99 and `_sum/_count` means.
8. **Check HTTP:** `prometheus_http_request_duration_seconds` p95 and `http_requests_total{handler,code}`.
9. **Check proxy/Grafana:** Request ID, upstream response time, 499/504, Grafana cancellations, client timeouts.
10. **Inspect query shape/cost:** `stats=all` on a small matching-pattern query; query logs if enabled, logical/read samples, selectors/range/step.
11. **Check rule engine:** Missed iterations/evaluation errors, `query-cost` guardrails impacting rules.
12. **Check resources:** CPU/throttling, memory/GC/TSDB Head, disk/remote read, network.
13. **Pick mitigation:** Cut refresh/fanout, optimize PromQL/recording rules, rebalance routing, scale capacity, or canary concurrency.
14. **Verify no regression:** UI p95, timeouts, cancellations per layer, rule health, alerts, resource headroom, both replicas.
15. **Hand over:** Root cause, owner, redacted query patterns, new limits/alerts, rollback plan, and follow-up.

### 18.2. Scenario A — Queue Climbing, Evaluation Normal

**Signals:** `queue_time` p99/mean up, `inner_eval` steady, `queries` near/above `concurrent_max`. HTTP p95 climbs alongside simultaneous Grafana refreshes.

**Diagnosis:** Concurrency demand or burst fanout exceeds execution slots; query logic is not necessarily expensive.

**Actions:** Throttle Grafana refresh/parallel requests, add caching/recording rules, check concurrent rule schedules. Only raise concurrency after verifying RAM/CPU headroom on a canary.

### 18.3. Scenario B — Slow Evaluation, High Sample Cost

**Signals:** `inner_eval` and `samples_total`/`samples_read_total` climb; CPU/memory/disk latency rise. Queuing may follow.

**Diagnosis:** Heavy range/regex/join/high-cardinality queries or slow storage/remote read.

**Actions:** `stats=all`, query logs, inspect expressions/time ranges/steps. Optimize selectors/aggregations; never raise `max-concurrency` indefinitely due to multiplied peak memory risk.

### 18.4. Scenario C — Proxy 499 Spiking

**Signals:** Nginx access log 499, Grafana cancels/refreshes, Prometheus HTTP 503 flat.

**Diagnosis:** Clients actively closing connections or frontend deadlines; Prometheus fault not proven.

**Actions:** Correlate request IDs/timeouts/URLs to tell user dashboard switching apart from high backend p95. Set SLOs on **involuntary failed requests**, never paging on normal user navigation cancellations.

### 18.5. Scenario D — API 503 Timeout

**Signals:** JSON `status=error,errorType=timeout`, HTTP 503 from Prometheus, high query p95/queue.

**Diagnosis:** `--query.timeout` or shorter request `timeout` expired; much of the budget may have been spent queued. For `query-cost` duration limits, check feature flags and rejection metrics.

**Actions:** Separate queue vs eval, trim expressions/ranges or burst concurrency, measure resource headroom. Adjust timeouts only after aligning deadlines across Grafana/proxy/Prometheus.

### 18.6. Scenario E — 422 `cost_limit` and Rule Evaluation Failures

**Signals:** API `errorType=cost_limit` (series/samples-read), `query_rejected_total` rising when enabled; rule failures spiking after a config change.

**Diagnosis:** `query-cost` guardrails are tighter than valid queries, or queries genuinely exceed resource budgets. Guardrails apply to rules too.

**Actions:** Compare feature flags, `global.query_max_series`/`query_max_samples_read`, actual query cost, and rule needs. Fix queries or adjust policy per SLO; never disable guardrails without mitigation.

### 18.7. Scenario F — Proxy 504 Yet Prometheus Query Finishes

**Signals:** Grafana 504, Prometheus query log shows 15s execution, proxy timeout is 10s, server timeout is 2m.

**Diagnosis:** Proxy deadline is shorter than backend execution; not necessarily a Prometheus timeout error.

**Actions:** Align deadlines to workload/SLO or optimize the query below proxy budget. Avoid infinite retries and do not simply raise `--query.timeout`.

### 18.8. Scenario G — System Has No Query Metrics

**Signals:** `prometheus_engine_queries` and `query_duration_seconds` absent; Grafana datasource points to Agent or a remote backend.

**Diagnosis:** Wrong query owner/mode, version lacks metric, or self-scrape is down.

**Actions:** Check `--agent` vs Server, datasource URL, and `/metrics` directly with authorization. If another backend executes queries, monitor that backend/query frontend instead of the local Agent.

### 18.9. Scenario H — One Replica Failing, Cluster Looks Fine

**Signals:** P-A HTTP 503 rises, P-B healthy, `sum(rate(...))` across the cluster hides the gap.

**Diagnosis:** Load imbalance, mismatched resources/configs, or one replica on a slow node/volume.

**Actions:** Compare per-instance `queries/max`, `query_duration`, QPS, flags, CPU/storage, datasource routing, and targets. Never compute fleet p99 by averaging Summary quantiles.

### 18.10. Scenario I — Query Log Errors or Filling Disk

**Signals:** `query_log_enabled=1` yet failures climb and filesystem nears full.

**Diagnosis:** Wrong path/write permissions, missing rotation/retention, pressure on logging volume or TSDB PVC.

**Actions:** Curb logging per policy, rotate externally, and protect sensitive query data; never delete WAL/TSDB blocks to make room for query logs.

### 18.11. Incident Triage Template

```text
INCIDENT_ID:
UTC_START/END:
PROMETHEUS_VERSION / MODE:
CLUSTER / REPLICA / DATASOURCE:
HTTP_PATH / REQUEST_ID:
HTTP_CODE / API_ERROR_TYPE:
PROXY_STATUS_499_504 / CLIENT_CANCEL:
QUERY_FLAGS / QUERY_COST_FEATURE:
ENGINE_QUERIES / CONCURRENT_MAX:
QUEUE_P95_OR_MEAN:
INNER_EVAL_P95_OR_MEAN:
HTTP_QUERY_P95:
QUERY_STATS_SAMPLE_COUNT / PEAK:
QUERY_LOG_ENABLED / FAILURES:
RULE_MISSED / EVALUATION_FAILURES:
CPU / MEMORY / DISK_IO:
ROOT_CAUSE_CLASS:
AUTHORIZED_MITIGATION / CANARY:
ROLLBACK:
AFTER_SLO_AND_ALERTING_CHECK:
EVIDENCE_LINKS_REDACTED:
OWNER:
```

Root cause classifications can be `QUEUE_SATURATION`, `EVALUATION_COST`, `CLIENT_CANCEL_EXPECTED`, `SERVER_TIMEOUT`, `PROXY_DEADLINE`, `QUERY_GUARDRAIL`, `STORAGE_IO`, or `INSUFFICIENT_DATA`. Never write "canceled by Prometheus" just because a user saw an error.

## 19. Scenario Exercises with Answers

### Exercise 1 — Outstanding Exceeds Max

`prometheus_engine_queries=30`, `prometheus_engine_queries_concurrent_max=20`. Are 150% of CPU slots actively executing?

**Answer:** No. `queries` includes both running and waiting, so a 1.5 ratio signals **outstanding queries exceeding the execution ceiling**. Check `queue_time` and infrastructure to confirm saturation.

### Exercise 2 — Low Queue, High Eval

Mean queue=2ms, mean `inner_eval`=4s, and CPU/throttling rise. Should concurrency be increased?

**Answer:** Not as a first step. Look for expensive PromQL/selectors/time ranges/cardinality, TSDB/I/O, and CPU headroom; raising concurrency can worsen overload.

### Exercise 3 — High Queue, Low Eval

Mean queue=1.5s, `inner_eval`=40ms, `queries` frequently above limit. What do you suspect?

**Answer:** Slot contention / client bursts; inspect Grafana refreshes, rule engine, request fanout, and routing; canary higher concurrency only if spare capacity exists.

### Exercise 4 — Summary p99 Across Two Replicas

P-A p99=1s, P-B p99=3s. Can you use `avg()` to report global p99=2s?

**Answer:** No. Summary quantiles cannot be aggregated accurately across replicas; compare per instance, or use compatible histogram buckets if available in your version.

### Exercise 5 — Mean Across Replicas

Given `_sum` and `_count` for `inner_eval` across two replicas, what is the fleet mean formula?

**Answer:** `sum(rate(_sum[5m])) / sum(rate(_count[5m]))` for the same `slice`, checking labels/traffic. Never average two pre-computed means directly when query counts differ.

### Exercise 6 — HTTP p95 ≠ Engine p95

HTTP p95=6s, engine eval p99=200ms, queue=10ms. What should you investigate?

**Answer:** Serialization/response size, reverse proxy/network, slow response transfer, Grafana rendering; do not rush to raise `max-concurrency`.

### Exercise 7 — Nginx 499

Nginx status 499 climbs while users switch dashboards, yet Prometheus HTTP 503 stays flat. Can you say the server aborted queries due to errors?

**Answer:** Not yet. 499 is a proxy code when the client closes the connection; it can be expected behavior. Correlate logs and backend latency.

### Exercise 8 — Prometheus 503 Timeout

API returns `errorType=timeout` after 2 minutes. Should you immediately bump `--query.timeout` to 10 minutes?

**Answer:** No. Measure queue/eval and client/proxy deadlines, optimize the workload, and avoid holding heavy requests longer.

### Exercise 9 — Query-Cost `max_duration`

`prometheus_engine_query_rejected_total{reason="max_duration"}=0`, yet `--query.timeout` expirations happen. Is that a contradiction?

**Answer:** No. The feature-gated `max_duration` Counter **does not count** ordinary `--query.timeout` or per-request `timeout` expirations.

### Exercise 10 — Query-Cost Not Enabled

`prometheus_engine_query_rejected_total` does not appear on `/metrics`. Can you claim zero queries were ever rejected?

**Answer:** No. This metric only exists when the `query-cost` feature is enabled in a supporting version. `max-samples` and timeout errors can still occur.

### Exercise 11 — Query Log Disabled

`prometheus_engine_query_log_enabled=0` and no JSON query log exists. Is Prometheus broken?

**Answer:** No, if logging was intentionally left disabled. Check failures/paths only after `global.query_log_file` is configured.

### Exercise 12 — Query Log Filling the Disk

Query logging runs continuously without rotation and fills the PVC. Who is responsible for rotating it?

**Answer:** Prometheus does not auto-rotate query logs; use an external rotation mechanism. Restrict permissions, enforce retention/redaction, and protect TSDB capacity.

### Exercise 13 — Does Grafana Login Mean Queries Run on Local Prometheus?

The Grafana datasource points to Mimir / a query frontend. Will raising `--query.max-concurrency` on the scrape-only Prometheus improve p95?

**Answer:** Not necessarily. The query owner is Mimir/frontend; measure queuing/latency and tune at the actual query backend.

### Exercise 14 — Rules Run Yet HTTP QPS Stays Flat

A rule group just ran an expensive query; `engine_queries` and `inner_eval` rose, yet `prometheus_http_requests_total{handler="/api/v1/query"}` did not move. Are the metrics broken?

**Answer:** No. The rule evaluator calls the PromQL engine directly without going through HTTP API requests.

### Exercise 15 — `stats=all`

Why use `stats=all` on a slow query instead of looking only at p95 panels?

**Answer:** It breaks down `execQueueTime`, `innerEvalTime`, and sample cost for **a single specific query**, separating queue delay from evaluation cost.

### Exercise 16 — Differing Sample Counters

`query_samples_total` is higher than `query_samples_read_total`. Are samples being lost?

**Answer:** No. The first Counter counts logical underlying sample consumption across every range window/step, while the second counts newly read points per evaluator semantics; they are not two sides of a data-loss reconciliation.

### Exercise 17 — Query Error 422 `cost_limit`

A dashboard query gets 422 after enabling `query-cost`, while a recording rule also errors. What should you do?

**Answer:** Compare actual series/samples-read against `query_max_series`/`query_max_samples_read`, check rule impact, and optimize queries or adjust policy safely. Guardrails apply to rules too.

### Exercise 18 — Query Traffic Burst Missed by Scrape

A query burst lasts 2 seconds, yet Prometheus metrics scraped every 30s show no spike in `engine_queries`. Is the metric broken?

**Answer:** No. The Gauge is sampled every 30s and missed the short peak. Inspect query/proxy logs and duration distributions.

### Exercise 19 — No Data on Query Metrics

The self-monitoring dashboard shows No data while the Pod OOMs and self-scrape stops. Should we zero-fill?

**Answer:** No. Use an independent observer/`up`/expected inventory plus restart/OOM logs; zero conveys a false message.

### Exercise 20 — Setting a Canceled Queries SLO

A team sets "cancellation rate under 1%" using only Prometheus HTTP `code=5..` and Nginx 499, with no client identity. Is that enough for an SLO?

**Answer:** Not yet. Define expected user-initiated vs involuntary cancellations, instrument proxy/client with request correlation, and avoid equating all 5xx with cancellations.

## 20. Acceptance Checklist for Monitoring Query Latency, Concurrency, and Cancellations

### 20.1. Right Metrics, Right Semantics

- [ ] Verified Prometheus **Server mode** and the actual PromQL execution backend, without mistaking Agent for a query service.
- [ ] `prometheus_engine_query_duration_seconds` is treated as a **Summary**, not a Histogram.
- [ ] `queue_time`, `prepare_time`, `inner_eval`, `result_sort`, and HTTP latency are kept distinct.
- [ ] Summary quantiles are never averaged/summed across replicas for a fleet-wide p99.
- [ ] Fleet mean uses summed `rate(_sum)` divided by summed `rate(_count)` for the same `slice`, guarding zero traffic.
- [ ] `prometheus_engine_queries` is understood as **executing or waiting**, not running-only.
- [ ] `prometheus_engine_queries_concurrent_max` is the execution limit; `-1`/No data are never used as denominators.
- [ ] Outstanding/max ratio is never mislabeled "slot utilization".
- [ ] Per-instance panels and external monitors exist; failing P-A is not masked by cluster sums.
- [ ] `prometheus_http_requests_total` uses `handler,code` matching actual labels.
- [ ] HTTP histograms compute quantiles via `histogram_quantile` over `_bucket` only when buckets truly exist.
- [ ] Logical/read sample rates are never confused with bytes/second or lost-sample counters.

### 20.2. Timeouts, Cancellations, and Feature Flags

- [ ] Actual `--query.timeout`, `--query.max-concurrency`, and `--query.max-samples` read from running binary/flags.
- [ ] Deadlines reconciled across Grafana, proxy, Prometheus, and query frontend if present.
- [ ] Server `503 timeout`, proxy `499/504`, client cancel, execution errors, and max-samples distinguished.
- [ ] HTTP 5xx is **never** treated wholesale as a canceled-query counter.
- [ ] Never rely on an unguaranteed `prometheus_engine_query_canceled_total` metric.
- [ ] Query-cost `query_rejected_total` used only when feature/version supports it; `max_duration` does not count ordinary timeouts.
- [ ] Impact of `query-cost` limits on recording/alerting rules verified.
- [ ] JSON `errorType`, query stats, and proxy/Grafana logs checked during error classification.
- [ ] Routine user navigation cancellations separated from involuntary failed queries in SLOs.

### 20.3. Operations, Labs, and Security

- [ ] `stats=all` used on selected queries only; no query flooding.
- [ ] `global.query_log_file` enabled only when authorized, with disk budget, rotation, retention, and redaction.
- [ ] `query_log_enabled`/`query_log_failures_total` monitored whenever logging is enabled.
- [ ] Query logs not treated as an absolute ledger of all client aborts, and never expose public secrets.
- [ ] Grafana refresh/fanout/range/step and rule-group evaluation loads inventoried.
- [ ] Alerting rules guard against No data, low counts, low traffic, and rely on an external observer.
- [ ] Never delete WAL/active-query tracker or raise concurrency blindly to clear backlogs.
- [ ] Baseline, canary, rollback, and post-change measurements cover HTTP/queue/eval p95, errors, rule health, CPU/memory.
- [ ] Never stress-test or inject chaos into production just to complete a lab; unrun tests marked `NOT_RUN`.
- [ ] Final verdict `PASS / NEEDS_FIX / INSUFFICIENT_DATA` backed by evidence, owner, and SLO scope.
- [ ] Authoring documentation does not substitute for executing labs or STEP 6 technical Content QA.

## 21. Official References

Cross-check the sources below against your **running Prometheus/Grafana/Prometheus Operator version**, especially the `query-cost` feature and histogram metric types.

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query/query_range`, `timeout`, `stats=all`, sample statistics, error types, optional `query-cost` parameters.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): `global.query_log_file`, JSON timings, `query_log_enabled`, `query_log_failures_total`, `clientIP` semantics, and rotation.
- [Prometheus — CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.max-concurrency`, `--query.timeout`, `--query.max-samples`, and Server/Agent flags.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): `query-cost`, per-query guardrails, and rule evaluation impact.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.query_log_file`, optional query cost ceilings, and reloadable config.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation intervals, rule groups, and output series.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing alerting/recording rules before rollout.
- [Prometheus — PromQL engine source](https://github.com/prometheus/prometheus/blob/main/promql/engine.go): `engine_queries`, `queries_concurrent_max`, duration Summary slices, query cancellations/timeouts, and optional feature metrics.
- [Prometheus — Web handler source](https://github.com/prometheus/prometheus/blob/main/web/web.go): `prometheus_http_requests_total` and `prometheus_http_request_duration_seconds` labels/types.
- [Grafana — Prometheus datasource troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): datasource errors, query timeouts, and panel inspection.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): evaluation timestamps, selectors, range query semantics, and lookback.
- [Prometheus — Agent mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): local query/rule limitations and identifying the true query owner.
