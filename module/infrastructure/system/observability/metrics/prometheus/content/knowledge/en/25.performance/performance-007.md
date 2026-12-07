# Query Timeout, Sample Budget, and Concurrency Limits

## 1. Why Does Prometheus Need Query Resource Limits?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics via scraping and service discovery, applies relabeling, writes them to the TSDB, and serves PromQL to Grafana dashboards, recording/alerting rules, and API clients. As metric counts, labels, instances, and query spans grow, a single query can consume substantial CPU, memory, and TSDB reads.

Imagine a system with 50,000 `http_requests_total` series. A Grafana dashboard displays all of them broken down by `route,method,code,instance` over 30 days at a 15-second step. Multiple on-call engineers open this dashboard concurrently. Even though every query is syntactically valid, Prometheus can overload, delay other queries, and disrupt rule evaluation.

To protect the server, Prometheus enforces three key limits:

1. **Query timeout** — how long a query may run before being canceled?
2. **Samples loaded into memory** — how many samples may one query consume under the PromQL engine's sample counter?
3. **Concurrency** — how many queries may execute simultaneously inside the PromQL engine?

These are **three complementary guardrails**, not three ways of expressing the same quota. Adjusting one limit does not automatically resolve the other two.

### Learning Objectives

After this lesson in the **Performance** chapter, you will be able to:

- Explain `--query.timeout`, `--query.max-samples`, and `--query.max-concurrency`, including common defaults.
- Distinguish **samples returned to the client**, **samples read/evaluated inside the engine**, **peak samples in memory**, **series count**, and **concurrent requests**.
- Estimate `query_range` result size from series count, time span, and `step`, while knowing why this calculation is **not** an exact memory/CPU forecast.
- Distinguish server timeout, API `timeout`, Grafana data source timeout, reverse-proxy/client timeout, and waiting for a concurrency slot.
- Recognize that API `limit` caps **output series count** rather than replacing engine sample-budget limits.
- Optimize PromQL via selectors, cardinality, time range, step, and recording rules before raising quotas.
- Interpret HTTP errors, query statistics, query logs, and metrics to build an incident troubleshooting runbook.
- Identify **query-cost** capabilities on supporting Prometheus versions and distinguish them from traditional limits.

**Lesson scope:** the commands and job names below are examples for test environments. Never change production limits or run load tests without the infrastructure owner's approval.

## 2. Four Cost Layers of a PromQL Query

An HTTP request to `/api/v1/query_range` is not merely a single series read returning a response. It spans multiple layers:

```mermaid
flowchart LR
    A["Grafana / API client"] --> B["HTTP endpoint<br/>query or query_range"]
    B --> C["Wait for admission slot<br/>max-concurrency"]
    C --> D["PromQL engine<br/>parse/select/evaluate"]
    D --> E["TSDB / remote read<br/>series, chunks, samples"]
    E --> D
    D --> F["Vector / matrix result"]
    F --> G["Result limits<br/>API limit, encoding"]
    G --> H["HTTP JSON response"]
    T["Timeout deadline"] -.-> C
    T -.-> D
    M["Max samples in memory"] -.-> D
```

| Layer | Question to ask | Example measurement |
| --- | --- | --- |
| **Input** | How many series does the selector touch? How many samples per series in the window? | Matching series count, scan window |
| **Execution** | How many evaluation steps? Are there joins, subqueries, or range functions? | Engine evaluation duration, query stats |
| **Memory** | How many samples and intermediate vectors does the query load/hold? | `--query.max-samples`, peak samples stats |
| **Output** | How many series/points are serialized over JSON? | `series × evaluation steps`, response size |
| **Contention** | How many queries are queued or running? | Concurrency slots, queue time |

Even if `sum(rate(counter[5m]))` ultimately returns **one number**, the engine may still read **vast numbers of series and samples** to compute it. Conversely, a simple query returning many JSON points can cost less CPU than a complex expression with joins or nested subqueries. Never infer processed samples from output element counts.

### 2.1. Instant Queries vs. Range Queries

**Instant query**:

```http
GET /api/v1/query?query=<PromQL>
```

Evaluates the expression at **a single timestamp**. Returns a scalar, vector, matrix, or string depending on expression type, though for an instant vector it usually contains one value per matching series.

**Range query**:

```http
GET /api/v1/query_range?query=<PromQL>&start=...&end=...&step=...
```

Evaluates the expression repeatedly at timestamps:

```text
t0 = start
t1 = start + step
t2 = start + 2 × step
...
tk <= end
```

Per the API, `start` and `end` are inclusive bounds, and `step` is the evaluation resolution. A range request **does not mean** "read only raw samples scraped exactly at `t0...tk`"; range-vector functions like `rate(metric[5m])` still inspect **the lookback window before each step**.

### 2.2. Do Not Confuse `step` with Scrape Interval

- **Scrape interval**: how often Prometheus pulls samples from exporters, e.g., 15 seconds.
- **Query step**: spacing between evaluation timestamps in `query_range`, e.g., 60 seconds.
- **Range-vector window**: minutes of data looked back at each step by a function like `rate(metric[5m])`.
- **Evaluation interval**: how often Prometheus runs recording/alerting rules, e.g., 30 seconds.

These are independent. Increasing `step` reduces returned result points, yet **does not cut scrape cardinality or series stored in the TSDB**. Conversely, changing scrape interval degrades input data resolution and is not a safe fix for an overly broad dashboard query.

### 2.3. Same Output, Vastly Different Cost

Example query:

```promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
```

For one evaluation, it returns a single **requests/second** value. Yet if `job="checkout"` has 100,000 distinct series across `route,method,code,instance`, the engine must still walk all selected series to compute `rate` and `sum`. Output cardinality drops to 1 without dropping **input** cardinality to 1.

Proper mental model:

```text
Result cardinality     ≠ Input cardinality
Returned sample count  ≠ Samples read by engine
Scrape sample limit    ≠ Query sample limit
Query rate limit       ≠ Query concurrency limit
```

## 3. Three Core Prometheus Query Limits

Per current Prometheus command-line docs, common defaults are:

| Prometheus flag | Default | Applies to | When exceeded |
| --- | ---: | --- | --- |
| `--query.timeout` | `2m` | Maximum wall time a query may use | Query aborted with timeout error |
| `--query.max-samples` | `50000000` | Maximum samples one query can load into memory during execution | Query rejected/aborted for exceeding sample budget |
| `--query.max-concurrency` | `20` | Maximum queries executing concurrently in the engine | Excess queries wait for an admission slot; may time out waiting |

These defaults **are not recommendations to leave identical for every deployment**. Check your **actual version and active flags**, since servers may be customized or managed by Prometheus Operator/Helm, and newer releases also add the `query-cost` feature with additional limit types.

### 3.1. Three Different Bottlenecks in One Example

Suppose a Grafana query has:

```text
query_range:
  duration = 24h
  step = 15s
  selected series ≈ 20,000
  measured execution = 80s
  estimated peak samples = 25 million
  simultaneous active queries = 25
```

- If **timeout = 60s**, the query fails due to time before returning.
- If **max-samples = 10 million**, the query fails due to sample budget even though time remains.
- If **max-concurrency = 10**, only ten queries run concurrently; the rest **wait for a slot**, raising total latency and timeout risk.
- Raising all three limits together without trimming query cost forces the server to shoulder **heavier concurrent queries**, increasing RAM/CPU overload risk.

Never tune flags blindly by guesswork; identify **which layer** is failing.

## 4. Time Limit: `--query.timeout`

`--query.timeout` caps the maximum time a PromQL query is allowed to run before cancellation. Current Prometheus docs list a default of **2 minutes**. It acts as a **wall-clock deadline** on the query, not a CPU-time cap.

Illustrative config **solely to explain flag syntax**:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.timeout=45s
```

**Do not execute this command in this lesson.** When Prometheus is managed by systemd, Kubernetes, or Operator, update flags via your organization's deployment mechanism; never start a second Prometheus pointing at a live instance's TSDB directory.

### 4.1. Timeout Measures Elapsed Time, Not Returned Point Count

A tiny-output query can still run slowly due to:

- Waiting in the admission queue while other queries occupy all slots.
- CPU/memory contention driving up garbage collection and I/O.
- Slow TSDB/remote read, cold caches, or scanning many blocks.
- Regex label selectors expanding large series sets.
- PromQL joins or subqueries generating huge intermediate vectors.
- Ongoing compaction or container CPU quota throttling.

A query returning one series can time out; a query returning thousands of series can finish quickly when data is sparse and well-scoped.

### 4.2. Server Timeout vs. Per-Request Timeout

The `/api/v1/query` and `/api/v1/query_range` HTTP APIs accept:

```text
timeout=15s
```

This sets a deadline for **that request**, yet cannot exceed the server's ceiling. Assuming `--query.timeout=2m`:

| Request | Typical effective timeout |
| --- | --- |
| Omit `timeout` | Uses server ceiling, e.g., 2m |
| `timeout=15s` | Capped at 15 seconds |
| `timeout=5m` | Cannot raise server ceiling 2m; capped at ceiling |

On versions with `query-cost` enabled and `global.query_max_duration` configured, that setting can override the `--query.timeout` ceiling; see Section 14.

### 4.3. HTTP Clients, Grafana, and Reverse Proxies Have Their Own Timeouts

A common request path:

```mermaid
flowchart LR
    U["Browser"] --> G["Grafana<br/>data source timeout"]
    G --> N["Reverse proxy / gateway<br/>request timeout"]
    N --> P["Prometheus HTTP API<br/>request timeout"]
    P --> Q["PromQL engine<br/>server query.timeout"]
```

**The effective deadline is usually dictated by the earliest layer to expire.** For example:

```text
Grafana timeout: 60s
Proxy timeout:   45s
Prometheus:     120s
```

A panel can disconnect around ~45 seconds even though Prometheus allows 120 seconds. Raising `--query.timeout` does not fix a proxy timeout. Conversely, raising Grafana's timeout cannot push a query past the Prometheus server ceiling.

These numbers are **strictly illustrative**. Never assume every Grafana or reverse proxy uses these exact defaults.

### 4.4. Timeouts Can Occur While Waiting for a Concurrency Slot

When all query slots are occupied, incoming requests queue up. **The deadline can expire while sitting in the queue**, so a timeout error does not always mean the query spent all that time executing PromQL.

In the query log, fields like `execQueueTime` distinguish queue wait from execution time. See Section 12 for diagnostics.

### 4.5. Do Not Treat Raising Timeout as Query Optimization

Merely raising timeout from 2m to 10m causes:

- Dashboards to hang longer before surfacing errors.
- Overly broad queries to hold memory and CPU longer.
- Slow requests to starve other clients waiting behind them.
- Auto-refreshes to pile up extra workload even after users leave the panel.

**Proper order:** narrow the query, shorten time range, raise step sensibly, check cardinality, apply recording rules, and measure real execution time; only then reconsider timeout against SLOs and capacity.

## 5. Sample Limit: `--query.max-samples`

`--query.max-samples` caps the **maximum samples a single query can load into PromQL engine memory**. The common default is **50,000,000**. Exceeding this limit aborts the query cleanly instead of letting the server buffer unbounded samples in RAM.

Illustrative flag **not for unvetted production runs**:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.max-samples=10000000
```

Setting a lower cap protects memory yet may cause previously working queries/rules to fail. Setting a very high cap does not guarantee the server has enough RAM for native histograms, intermediate vectors, or concurrent queries.

### 5.1. `max-samples` Is Not Displayed Point Count

Separate four quantities:

| Quantity | Meaning | Equal to `query.max-samples`? |
| --- | --- | --- |
| **Series touched** | Input series accessed by selector/engine | **No** |
| **Samples read** | Samples read by the engine during evaluation | **Not necessarily** |
| **Peak/loaded samples** | Samples held/accounted in memory per budget semantics | **Directly tied** to traditional limit |
| **Returned samples** | Points emitted in HTTP response (matrix/vector) | **Not equal** to samples processed |

Example:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

With 100,000 input series each holding ~20 samples in a 5-minute window, the query still processes roughly **~2 million input samples** even though it returns just one or a few `service` series. Actual RAM usage depends on engine implementation, sample types, compression, iterators, and evaluation order—never equate this arithmetic with exact peak memory.

### 5.2. `--query.max-samples` Differs from Scrape `sample_limit`

Two easily confused settings:

```yaml
scrape_configs:
  - job_name: checkout
    sample_limit: 100000
    static_configs:
      - targets: ["checkout-a:8080"]
```

`scrape_configs[].sample_limit` caps **accepted samples in a single scrape** post metric relabeling; exceeding it **fails the whole scrape**. By contrast, `--query.max-samples` caps **resources used by one PromQL evaluation** on already-ingested data. They operate at completely different stages:

```text
Exporter -> scrape sample_limit -> TSDB -> query.max-samples -> query result
```

Never shrink `sample_limit` to "speed up PromQL" without weighing data loss, and never raise `query.max-samples` expecting an exporter to emit more metrics.

### 5.3. Impact of Regexes, Range Vectors, and Subqueries

Different expressions generate vastly different costs:

**Scoped query:**

```promql
rate(http_requests_total{
  job="checkout",
  environment="production",
  service="checkout"
}[5m])
```

**Broad query:**

```promql
rate(http_requests_total{job=~".*"}[1h])
```

The broad expression pulls in multiple jobs, services, and route/status values. Moreover, `job=~".*"` can match series missing the `job` label under Prometheus's empty-matching regex semantics; in practice scraped targets carry `job`, yet an unrestricted wildcard is a poor protective filter.

**Nested subquery:**

```promql
max_over_time(
  rate(http_requests_total{service="checkout"}[5m])[24h:15s]
)
```

This pattern evaluates the inner expression across **24 hours every 15 seconds**, then aggregates the results. With high input series counts, cost multiplies far beyond an instant rate. **Do not run this blindly in production**; it illustrates how subquery resolution and span drive the sample budget.

### 5.4. Native Histograms Do Not Cost the Same as Float Samples

A native histogram sample is more complex than a float sample and can occupy much more memory depending on bucket count and encoding. Therefore:

- Never use `N samples × 8 bytes` to predict engine RAM.
- Never equate one float counter sample with one native histogram sample in byte cost.
- Under the `query-cost` feature, documentation describes sample accounting in **engine sample units**, weighting native histograms by memory footprint.

Numeric estimates in this lesson are **learning models** and must be verified against live server stats/metrics.

### 5.5. Recognizing Sample-Budget Errors

A typical API/Grafana error message:

```text
query processing would load too many samples into memory
```

or similar wording depending on version. When encountered:

1. Inspect the actual executed query, including selectors expanded by Grafana variables.
2. Check matched series count and cardinality across `route/instance/pod`.
3. Shorten time range or raise `step` if plotting historical trends.
4. Inspect range-vector windows, subqueries, and joins.
5. Move repeated heavy expressions into recording rules where appropriate.
6. Raise `query.max-samples` only after verifying RAM/CPU headroom and dependent rules.

Never pass HTTP API `limit=100` and assume the query "only used 100 samples"; output limiting **does not work that way**.

## 6. Concurrency Limit: `--query.max-concurrency`

`--query.max-concurrency` sets the maximum number of **PromQL queries executing concurrently**. The common default is **20**. This is an engine-wide admission limit, not "20 series per query" or "20 HTTP requests per client."

Example:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.max-concurrency=10
```

**Never push a new flag to a running instance without measuring and planning rollout.** Ensure Grafana, rules, and automation still meet deadlines with fewer slots.

### 6.1. Concurrency Slots and Queueing

Suppose `--query.max-concurrency=4`. In one second, 10 people open the same dashboard:

```text
Running queries: Q1 Q2 Q3 Q4   (4 slots)
Queued queries:  Q5 Q6 Q7 Q8 Q9 Q10
```

Extra requests wait for a free slot. Waiting does not burn CPU immediately upon arrival, yet raises **wall-clock latency** and risks hitting timeouts. When earlier queries stall, lightweight queries behind them suffer too.

### 6.2. Concurrency Is Not Throughput

**Concurrency** is how many queries are actively executing at once. **Throughput** is how many queries finish per unit of time. A simple steady-state relationship:

```text
Throughput ≈ concurrency / average service time
```

For instance, if four slots stay busy and each query averages 2 seconds to execute, ideal maximum throughput is around:

```text
4 / 2 = 2 queries/second
```

This is an **intuitive approximation**, not a guaranteed Prometheus SLO: query durations vary widely, and queueing, caches, CPU, memory bandwidth, and I/O introduce wide deviations.

### 6.3. Raising `max-concurrency` Can Slow Every Query Down

Suppose a server has 4 vCPUs and 8 GiB RAM, and heavy queries consume significant memory. Raising concurrency from 20 to 100 causes:

- Dozens of queries contending for CPU and memory bandwidth.
- Peak memory spiking as intermediate vectors coexist simultaneously.
- Go GC inflating CPU and pause latencies.
- TSDB reading many blocks/chunks concurrently, straining I/O and caches.
- Query timeouts rising rather than falling.
- Rule evaluations and vital dashboards degrading.

**There is no universal formula like `max-concurrency = cores × N`.** Choose it based on real workloads, query footprints, memory, SLOs, and available headroom.

### 6.4. `max-concurrency` Differs from HTTP Connections

Prometheus also has HTTP server flags such as `--web.max-connections`. HTTP connection limits and PromQL execution concurrency limits are **two distinct mechanisms**:

- A browser may hold open multiple HTTP connections without executing PromQL on all of them at once.
- One query evaluation serves a single HTTP request while reading vast series.
- Non-PromQL endpoints do not consume PromQL execution slots the way `/query` does.
- Remote read has separate concurrent-call and sample limits on the remote-read interface.

Hence high HTTP connection counts do not automatically prove `query.max-concurrency` is saturated; inspect query logs, engine metrics, and server state.

### 6.5. Dashboard Refreshes and Request Bursting

A 25-panel dashboard with 2 queries per panel refreshing every 10 seconds generates:

```text
25 × 2 = 50 PromQL requests per refresh
50 / 10 = average 5 requests/second
```

In practice, requests **burst together** right at each refresh tick, creating spikes far above the average. Multiple viewers or repeated panels multiply this further. Never look solely at average QPS and assume concurrency cannot saturate.

## 7. Estimating `query_range` Point Counts

For a query window from `start` to `end` with a positive fixed step and regular spans, the ideal evaluation timestamp count is:

```text
K = floor((end - start) / step) + 1
```

If the expression returns **S series at every step**, approximate returned points:

```text
Returned points ≈ S × K
```

This is an **output matrix estimate**, not the number of samples the engine read or held in memory. It assumes every series exists at every step; staleness, `NaN`, sparse series, and filter conditions reduce actual output.

### 7.1. Example: 2,000 Series Over 6 Hours

Given:

```text
S = 2,000 series
Window = 6 hours = 21,600 seconds
Step = 15 seconds
```

Calculate:

```text
K = floor(21,600 / 15) + 1
  = 1,441 evaluation timestamps

Returned points ≈ 2,000 × 1,441
                = 2,882,000 points
```

If the viewer switches `step` from 15s to 60s:

```text
K = floor(21,600 / 60) + 1 = 361
Returned points ≈ 2,000 × 361 = 722,000
```

**Output points** drop from 2.882 million to 722 thousand—roughly **4×**. Yet the TSDB still stores 2,000 series, and cutting output does not guarantee exact 4× savings in I/O, RAM, or latency.

### 7.2. Why Range-Vector Functions Read More Than K Points

Consider:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

With a 15-second scrape interval, one 5-minute window spans ~20–21 samples per series. Each time the engine evaluates at `tk`, it inspects **data across the window preceding `tk`**, not just the sample at `tk`.

Across 2,000 series and 1,441 steps, theoretical **sample-window uses** reach roughly:

```text
2,000 series × 1,441 steps × 21 samples/window
≈ 60,522,000 sample-window uses
```

**Do not interpret 60.5 million as distinct samples forced into memory simultaneously.** Adjacent windows overlap heavily, the engine reuses iterators/data and frees intermediates, and internal metrics count peak samples differently. This calculation illustrates **workload depth**, not a proof that the query must trip `--query.max-samples=50000000`.

### 7.3. Smaller Steps Do Not Always Add New Information

If scraping runs every 60 seconds while a dashboard queries `step=1s`, Prometheus still evaluates the expression at every timestamp. Neighboring steps merely inspect **the same latest sample** via lookback or nearly identical range-vector windows.

Rather than generating millions of redundant points, choose `step` based on:

- Scrape interval and metric type.
- Viewed time range.
- Panel pixel width / Max data points.
- Required incident-detection speed under SLOs.
- Processing capacity and missing-sample tolerance.

Do not push `step` up to multiple hours when debugging a few-minute outage, or **signals will be missed**.

### 7.4. Table Comparing Step Impact

| Range | Step | Evaluation steps K | Points with S=2,000 | Notes |
| --- | --- | ---: | ---: | --- |
| 1 hour | 15s | 241 | 482,000 | Good for short debugging if scraping is dense enough |
| 6 hours | 15s | 1,441 | 2,882,000 | Large output |
| 6 hours | 1m | 361 | 722,000 | Substantially smaller output |
| 24 hours | 1m | 1,441 | 2,882,000 | Often reasonable for daily charts |
| 7 days | 5m | 2,017 | 4,034,000 | Still large if keeping 2,000 series |
| 7 days | 1h | 169 | 338,000 | Lighter yet can hide short spikes |

Numbers assume start/end align cleanly to step multiples; real data may be sparse and yield fewer than S series per step.

### 7.5. Return `limit` Does Not Replace `step`

If `/api/v1/query_range` includes `limit=10`, Prometheus caps output at **10 series in the response**, **not 10 points**, and does not select 10 series before executing. If each series has 1,441 points, the body still holds up to ~14,410 points, and the engine may have evaluated far more series before truncating.

To cut query resource usage, narrow selectors, time ranges, steps, range windows, or optimize the expression. `limit` only trims response payload size for API consumers; it is not an engine safety cap.

## 8. Controlling Timeouts and Results via HTTP API

Prometheus exposes two PromQL execution endpoints. Request parameters control scope and deadlines at the **request** layer without raising server-side caps.

```http
GET  /api/v1/query
POST /api/v1/query

GET  /api/v1/query_range
POST /api/v1/query_range
```

### 8.1. Instant Query with a Short Timeout

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'timeout=10s'
```

Meaning: evaluate at one timestamp with a 10-second deadline requested, bounded by the server ceiling. `timeout=10s` does not force the query to take 10 seconds.

### 8.2. Range Query with `step`, `timeout`, and `limit`

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=20'
```

UTC timestamps above are illustrative; lab data may not exist for that date. With continuous series:

- `start/end`: one-hour span.
- `step=60s`: 61 theoretical evaluation timestamps.
- `timeout=15s`: max 15-second deadline, bounded by server ceiling.
- `limit=20`: returns at most 20 **series**, not 20 samples and not 20 series "filtered before evaluation."

Never use `limit=20` expecting "the top 20 heaviest series." Use PromQL like `topk(20, ...)` with the proper metric and labels.

### 8.3. Long Queries: POST Form-Urlencoded

When expressions or label selectors are long, URLs can exceed reverse-proxy length limits. The API accepts POST form data:

```bash
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/query_range' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (service) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'timeout=20s'
```

POST **does not make the expression consume less CPU**. It merely changes HTTP parameter transport and avoids URL length limits. Do not send arbitrary JSON bodies when the endpoint expects form-urlencoded data.

### 8.4. Reading HTTP and JSON Errors

An **illustrative** error response:

```json
{
  "status": "error",
  "errorType": "timeout",
  "error": "query timed out in expression evaluation",
  "data": null
}
```

Exact message strings can differ across versions. Per the HTTP API contract:

| HTTP status | Common meaning | What to check |
| --- | --- | --- |
| `400 Bad Request` | Invalid/missing API parameters | Check query/start/end/step/duration |
| `422 Unprocessable Entity` | Expression cannot execute; some cost limits | Inspect `errorType` and message |
| `503 Service Unavailable` | Query timed out or aborted | Distinguish server deadline from network/gateway |
| `502/504` at proxy | Upstream error or timeout at proxy | Check proxy and backend logs, not just query flags |

Always inspect both **HTTP code and `status/errorType/error`**. When Grafana or a proxy times out first, Prometheus may never deliver an error JSON to the client, or the request gets canceled mid-run.

### 8.5. Using `stats=all`

The HTTP API returns statistics in the response:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all' \
  | jq '.data.stats'
```

Per current docs, `stats=true` returns basic stats while `stats=all` can add per-step stats; available fields vary by version, mode, and feature flags. Timings may include `evalTotalTime`, `execQueueTime`, and `execTotalTime`; sample statistics break down samples read/held per engine accounting.

**Never equate sample counts in query statistics with JSON response element counts.** They measure different things. Do not hardcode a single invariant stats schema across all Prometheus releases.

### 8.6. Response Limits Do Not Make Heavy Queries "Safe"

A very expensive query with `limit=1` can still scan millions of series and samples before returning. Optimize **selectors, time ranges, steps, range windows, subqueries**, or expressions rather than relying on `limit` to protect the engine.

## 9. Checking Active Server Limits

Never guess flags from an old Dockerfile or Helm chart. Clusters can run replicas with different args. The read-only status API reports what the server **currently enforces**.

### 9.1. Status Flags API

```http
GET /api/v1/status/flags
```

Example:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      timeout: ."query.timeout",
      maxSamples: ."query.max-samples",
      maxConcurrency: ."query.max-concurrency"
    }'
```

Values reflect the running server. Behind a load balancer, requests hit **one of several Prometheus replicas**; verify each instance during HA audits.

### 9.2. Updating Command-Line Flags

The three traditional limits are **process startup flags**, typically requiring updating deployment/service args and a rolling restart. Do not assume adding an arbitrary `query.max-concurrency: 20` line to `prometheus.yml` takes effect.

Before changing flags:

1. Check version, active flags, and metric baselines.
2. Evaluate RAM, CPU quota, memory limits, query duration, and concurrency.
3. Test new values in an authorized staging/replica environment.
4. Confirm recording/alerting rules do not start failing.
5. Roll out and verify `/api/v1/status/flags` afterward.
6. Prepare a rollback if query latency or process memory degrades.

Never run two Prometheus processes pointing at the same local TSDB directory.

### 9.3. Similar-Sounding Settings at Different Stages

| Configuration | Applied layer | Do not confuse with |
| --- | --- | --- |
| `--query.timeout` | Query engine deadline | Grafana/proxy/client timeout |
| `--query.max-samples` | Samples loaded into memory by query | `scrape_configs[].sample_limit` |
| `--query.max-concurrency` | Concurrently executing queries | `--web.max-connections` |
| `--query.lookback-delta` | Lookback window for instant selectors | Range query `step` |
| `--storage.remote.read-concurrent-limit` | Concurrent remote-read calls | Global PromQL concurrency |
| `--storage.remote.read-sample-limit` | Remote-read interface sample cap | Query `max-samples` |
| `--rules.max-concurrent-evals` | Max concurrent evals of independent rules when supported | HTTP query slots |
| `global.evaluation_interval` | Rule group schedule | Maximum allowed query duration |

Record **full flag name, version, and scope**—never write vague notes like `max=20` in operations tickets.


## 10. Optimizing PromQL Before Raising Limits

When queries run slowly, cutting the data read is usually better than raising timeouts or RAM. Yet any edit must preserve **metric correctness**, especially for counters, histograms, and identifying labels.

### 10.1. Select Exact Metrics and Labels

**Too broad:**

```promql
sum(rate(http_requests_total{job=~".*"}[1h]))
```

**Better for production checkout QPS:**

```promql
sum(
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
```

Narrow selectors cut input series substantially **when those labels actually exist on the metric**. If data lacks `environment`, the tighter query returns empty; verify label coverage first.

### 10.2. `rate` Before `sum`

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment="production"
  }[5m])
)
```

`rate()` must run on each individual counter series before aggregation to catch per-instance resets. Aggregating counters first and taking `rate` afterward hides resets and corrupts results.

**Note:** `sum by(service)` shrinks **output** series while the engine still scans every selected **input** series. To avoid recalculating repeatedly across dashboards, consider recording rules.

### 10.3. Recording Rules When Many Viewers Query the Same Metric

Example:

```yaml
groups:
  - name: service-query-performance
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{job="app"}[5m])
          )
```

Dashboards then query:

```promql
service:http_requests:rate5m{
  environment="production",
  service="checkout"
}
```

Benefit: dashboards stop re-scanning/re-computing every raw HTTP series on every refresh. Trade-offs:

- The rule engine still evaluates the base expression on schedule under resource limits.
- Outputs are ingested as new series, consuming TSDB storage.
- Recording resolution is bounded by group `interval`; zooming tighter than `interval` does not recover aggregated raw detail.
- If a rule group runs longer than its interval, subsequent evaluations may be **missed**.
- Keep labels like `cluster/environment/service` so distinct sources are not merged.

Create recording rules only for frequently reused expressions with stable definitions.

### 10.4. Be Careful with Subqueries

```promql
max_over_time(
  rate(http_requests_total{job="app"}[5m])[7d:15s]
)
```

This evaluates massive step counts over a 7-day subquery and processes the resulting range vector. Before running on high-cardinality data:

1. Does the query truly need 7 days at 15-second resolution?
2. Can `job/environment/service` be narrowed?
3. Can pre-aggregated recording rules be used?
4. Can resolution be coarsened while still catching target events?
5. Are there joins on non-unique labels blowing up intermediate vectors?

Never "fix" a many-to-many join by arbitrarily dropping distinguishing labels. Identify exact matching keys and preserve business semantics.

### 10.5. Inspect Cardinality in Small Scopes

```promql
count(http_requests_total{job="app"})
```

```promql
count by (service) (
  http_requests_total{job="app"}
)
```

To count distinct `route` values on a metric carrying `route`:

```promql
count(
  count by (route) (
    http_requests_total{job="app",route!=""}
  )
)
```

Even these queries cost resources when metrics hold huge series counts. Scope them narrowly and never put them on fast auto-refresh across the whole TSDB.

A common root cause of excessive cardinality is `route="/orders/12345"` instead of `route="/orders/{id}"`, or `user_id`/`request_id` labels. Fixing cardinality in instrumentation cuts ingestion, Head/WAL, and query costs together. Raising `--query.max-samples` never fixes dynamic label generation.

### 10.6. Align Time Range and Step to SLOs

If a panel only monitors 5xx errors over 6 hours, avoid requesting 30 days at 15s step. Conversely, when debugging a 45-second outage, a 30-minute step can hide the signal. Choose range and step based on analysis needs, scrape interval, and panel width.

## 11. Grafana: One Dashboard Can Multiply Queries Rapidly

Every panel, Query variable, repeated row, and auto-refresh sends requests to Prometheus.

### 11.1. Burst Example When Multiple Users View a Dashboard

Suppose:

```text
24 panels / dashboard
2 PromQL expressions / panel
Refresh interval = 15s
8 concurrent viewers
```

Potential requests per refresh wave:

```text
24 × 2 × 8 = 384 requests
384 / 15 = average 25.6 requests/second
```

In practice, requests **cluster near refresh boundaries**, pushing peak concurrency well above average QPS. Caching, background tabs, and Grafana request batching alter real numbers. This is an **estimation scenario**, not production telemetry.

### 11.2. Min Step, Max Data Points, and Query Type

Per Grafana's Prometheus query editor docs:

- **Max data points** helps determine the query resolution/step needed by the panel.
- **Min step** sets a floor on spacing between evaluated points.
- Longer **Time range** with a small step increases evaluation count.
- **Query type Range/Instant/Both** changes request count and type; `Both` sends both instant and range queries.
- **Repeated panels** multiply workload by selected variable values.

A 500-pixel panel rarely needs 100,000 data points to plot a trend line. Still, never set Min step so high that brief incidents disappear.

### 11.3. Using `$__rate_interval` in the Right Place

Counter panel:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

Grafana computes `$__rate_interval` from panel interval and scrape interval using the standard formula:

```text
max($__interval + scrape_interval, 4 × scrape_interval)
```

It guards against overly short `rate()` windows, **not as a free tool to cut query costs**. Configure the datasource Scrape interval accurately. Never copy `$__rate_interval` into Prometheus recording/alerting rules, because the rule engine does not resolve Grafana macros; use explicit fixed durations.

### 11.4. Grafana Timeout vs. Prometheus Timeout

Example:

```text
Grafana data source timeout: 60s
Proxy timeout:               45s
Prometheus query timeout:   120s
```

The panel can fail near 45 seconds at the proxy even though the server permits 120 seconds. Inspect:

1. Timeout configured on the Grafana data source.
2. Reverse-proxy deadline/gateway status.
3. HTTP `timeout` query parameter.
4. Server `--query.timeout` or `query_max_duration` if enabled.
5. Time spent queued for slots vs. actual execution.

Do not raise all timeouts blindly before pinpointing which layer expired.

### 11.5. Query Inspector Reveals the Actual Executed Query

In a Grafana panel, open **Query inspector** to see:

- Expression after interpolating `${service:regex}` and `$__rate_interval`.
- `start/end/step` and request type (instant/range).
- HTTP status, latency, and response size.
- Data source UID, returned series count, and no-data cases.
- Whether `All`/regex variables blew up query scope.

If an `All` variable pulls every service over 30 days or a panel omits `environment` filtering, fix the selector and dashboard UI before raising query quotas.

### 11.6. Bound Refresh Rates and Repeats by Goal

Well-designed dashboards show a **service-level overview**, drilling down per-instance only on demand. Avoid generating hundreds of repeated panels refreshing every second. Use cascading variables (`environment` → `service` → `instance`) and align refresh rates with scrape interval, SLOs, and viewer counts.

Grafana variables **are not access-control boundaries**: anyone permitted to query the datasource can craft broader expressions manually, so enforce authorization at the backend/datasource if multi-tenant isolation is required.


## 12. Observing the Query Engine with Metrics, Statistics, and Query Logs

Before adjusting any limit, determine how long queries **queued, ran, how much data they read, and who triggered them**.

### 12.1. Query Statistics Are Not Result Point Counts

With `stats=all` in the HTTP API, responses can include:

```text
timings:
  evalTotalTime          engine evaluation time
  execQueueTime          admission slot wait time
  execTotalTime          total execution portion
  queryPreparationTime   query preparation

samples:
  peakSamples            peak sample count accounted by engine
  totalQueryableSamples  samples computed across range windows
  samplesRead            samples read per engine accounting
```

This list is a **conceptual guide**, not a guarantee every field exists in every version. Sample accounting, native histograms, and subqueries can be tallied differently across releases. Never treat `samplesRead` as disk bytes read or `peakSamples` as series returned to Grafana.

### 12.2. Useful Internal Metrics

When Prometheus self-scrapes `/metrics`, check:

```promql
prometheus_engine_query_duration_seconds
```

Query duration metrics often carry a `slice` label separating phases; check actual label values before building queue-time or execution alerts/charts.

```promql
prometheus_engine_queries
```

Where available, this tracks active queries per engine accounting. Read alongside concurrency caps and query logs without inferring from a snapshot metric alone which user issued which query.

For process health:

```promql
process_resident_memory_bytes{job="prometheus"}
```

```promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
```

For Head cardinality:

```promql
prometheus_tsdb_head_series
```

These process/TSDB metrics show resource trends yet **do not identify which query caused a peak**. Depending on version, additional metrics track query concurrency, timeouts, rejections, GC, and HTTP handlers. Verify exact names/labels via `/metrics` on the live instance.

### 12.3. Query Log and Slot Wait Time

Prometheus supports a **query log**, configured in `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_log_file: /prometheus/query.log
```

The path is illustrative; Prometheus needs write permissions and a config reload. Query logs add disk I/O, consume space, and can log sensitive label expressions. Enforce log rotation, permissions, retention, and disabling post-investigation.

An **abbreviated simulated entry** illustrating structure:

```json
{
  "params": {
    "query": "sum by (job) (up)",
    "start": "2026-12-06T00:00:00Z",
    "end": "2026-12-06T01:00:00Z",
    "step": 60
  },
  "stats": {
    "timings": {
      "execQueueTime": 0.020,
      "evalTotalTime": 0.150
    }
  },
  "ts": "2026-12-06T01:00:01Z"
}
```

This is **simulated data**, not output from a live server. Query logs record HTTP client info, method, path, and `ruleGroup` for rule evaluations. Compare:

- **High `execQueueTime`:** queries waited heavily for admission slots, pointing to concurrency saturation.
- **High execution/evaluation:** querying/reading TSDB is slow; check selectors, subqueries, storage, CPU/RAM.
- **Slow response yet low engine timings:** bottleneck lies in network, proxy, serialization, or client—not the engine.

### 12.4. Recognizing Sample-Budget Errors

Messages like:

```text
query processing would load too many samples into memory
```

indicate the query hit the engine's sample-memory limit or equivalent version check. Inspect live `query.max-samples` via `/api/v1/status/flags`, label cardinality, window, and query expression. Only raise `max-samples` after confirming process RAM headroom and concurrency.

**Allowing one query to load 50 million samples does not mean 20 concurrent queries cap at 50 million total.** A *per-query* limit is not a global process RAM budget.

### 12.5. Sampling and Histogram Accounting

A native histogram carries a different memory cost than a float sample. Know which sample types reside in your TSDB when sizing query workloads. Never predict RAM as `number_of_samples × 8 bytes` universally; actual memory includes label structures, vectors, iterators, histogram buckets, Go overhead, and caching.

## 13. Impact on Recording and Alerting Rules

Prometheus serves more than HTTP clients. Recording and alerting rules also run PromQL periodically; heavy queries inside rule groups can disrupt recorded data and alerts.

### 13.1. Rule Groups Execute on an Interval

Example:

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )

      - alert: CheckoutRequestRateHigh
        expr: checkout:http_requests:rate5m > 1000
        for: 5m
        labels:
          severity: warning
```

The rule group runs every 30 seconds; rules within it execute in order. The 1000 requests/s threshold is hypothetical and should reflect real SLOs.

### 13.2. When a Rule Group Runs Longer Than Its Interval

If a rule group with a 30s interval takes 55s to evaluate, scheduled ticks falling while the previous run is still active can be **skipped**. Prometheus docs document:

```promql
rule_group_iterations_missed_total
```

Where supported and scraped, this reveals groups falling behind. Consequences include:

- Recording rules develop **data gaps** at skipped cycles.
- Alerts are checked later than scheduled; `for`, detection latency, and notifications shift.
- Dashboards reading recording rules see stale series or delayed updates.
- Lowering query timeout too aggressively can break rules even when HTTP dashboards barely notice.

Do not blindly raise `evaluation_interval` to mask heavy rules, since that delays alert detection.

### 13.3. Rule Concurrency Is Not Completely Isolated

Depending on version and feature flags, Prometheus supports concurrent evaluation of independent rules via `--rules.max-concurrent-evals`. When enabled, review interactions with `--query.max-concurrency` and overall memory budget.

Even without concurrent rule evaluation, HTTP queries and rules share CPU, RAM, and TSDB I/O. Under overload, raising `query.max-concurrency` for Grafana can destabilize rule scheduling if the host lacks capacity.

### 13.4. Rule Group `limit` Differs from `max-samples`

A rule group can declare:

```yaml
groups:
  - name: limited-rule-output
    limit: 1000
    rules:
      - record: checkout:up:by_instance
        expr: up{job="checkout"}
```

On supporting versions, rule group `limit` caps **output series of recording rules or alerts of alerting rules**. It **does not** cap TSDB input samples at 1,000. Exceeding `limit` can fail evaluation and discard the rule's output; check docs for your running version.

This is completely distinct from HTTP API `limit` and engine `--query.max-samples`.

### 13.5. Protecting Alerting SLOs

- Favor alert expressions tied to **SLOs/business impact** with tight scopes.
- Use well-governed recording rules for shared expressions without building overly heavy query chains.
- Monitor evaluation duration, missed iterations, and failures.
- Keep evaluation durations well below the interval and detection requirements.
- Never raise concurrency or `max-samples` before checking RAM headroom and impact on other consumers.
- Offload heavy ad-hoc investigations to dedicated sources or clusters when architecture permits.

## 14. Conditional Advanced Topic: The `query-cost` Feature

Recent Prometheus releases can support the feature flag:

```text
--enable-feature=query-cost
```

**This feature is neither universally available nor enabled by default across all Prometheus builds.** Verify version, feature flags, and live APIs first. It adds **query cost estimation** and enforcement on actual series touched / samples read, distinct from the traditional sample-memory cap.

### 14.1. Comparing Traditional vs. `query-cost` Models

| Mechanism | Tracks/caps what? | Meaning |
| --- | --- | --- |
| `--query.max-samples` | Samples a query can load into memory per engine accounting | Protects peak/intermediate memory |
| `query_max_series` | Series loaded/read per feature accounting | Guards against scanning too many series |
| `query_max_samples_read` | Sample units actually read by query | Guards against reading excessive samples across steps/windows |
| `query_max_duration` | Max query duration when feature is on and non-zero | Can override `--query.timeout` ceiling |
| `/api/v1/query_cost` | Estimates series/samples **without executing result** | Helps analyze scope pre-run, not a hard guarantee |

**Do not equate `query_max_samples_read` with `--query.max-samples`.** One caps input read volume; the other applies to in-memory sample accounting.

### 14.2. Conditional Limit Configuration

On supported versions with `query-cost` enabled, settings go under `global`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_max_series: 200000
  query_max_samples_read: 5000000
  query_max_duration: 45s
```

These are **illustrative keys and values**, not production recommendations. When the feature flag is off, cost-specific limits are inactive; verify config and behavior for your exact version. Per docs, 0 for series/samples-read means no new cap; 0s duration falls back to `--query.timeout`.

Depending on version, `global` settings reload dynamically on valid config reloads, unlike command-line flags that require a rollout restart. Never write production automation assuming `query-cost` before verifying server support.

### 14.3. Estimating Cost Before Execution

When enabled, you can call:

```http
GET /api/v1/query_cost
GET /api/v1/query_range_cost
```

Lab example:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="node"}' \
  | jq '.data.estimate'
```

Simulated response:

```json
{
  "seriesTouched": 42,
  "samplesRead": 42
}
```

This is an **estimate** that can overshoot or undershoot actuals since it uses index enumeration and chunk sampling—especially with sparse series, native histograms, or remote read. Estimation **also consumes resources and a concurrency slot**; it is not free. **Estimates do not reject queries automatically**; limits are enforced against actual execution cost.

### 14.4. Clients Can Only Tighten Limits

When `query-cost` is on, HTTP API queries accept parameters:

```text
max_series
max_samples_read
max_query_duration
```

These let a client **set a lower ceiling** than the operator policy for that request; clients cannot raise limits above operator policy. Requesting above the ceiling can return HTTP 400 per API rules. The traditional `timeout` parameter still behaves differently: values above the effective ceiling are **capped** down to the ceiling rather than rejected by default.

Lab example requesting **lower caps**:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'max_samples_read=10000' \
  --data-urlencode 'max_query_duration=10s'
```

If the feature is disabled, cost-specific parameters may be ignored per contract; never assume a client is protected without verifying feature status.

### 14.5. `query-cost` Errors

When a running query exceeds series or samples-read caps, supporting version docs describe an **HTTP 422** response with `errorType="cost_limit"`. Duration expiry returns timeout (often HTTP 503), though deadlines hit while loading storage series can produce different execution errors.

Feature metrics like:

```promql
prometheus_engine_query_rejected_total
```

can track rejections via a `reason` label (`max_series`, `max_samples_read`, `max_duration`). Never assume these metric names exist without `query-cost`; verify live `/metrics` and `/api/v1/features` where supported.

**Advanced features do not replace foundational hygiene:** fix selectors, time ranges, steps, and cardinality before raising caps.


## 15. Runbook: Query Timeouts, Sample Overflows, or Long Queue Waits

When a panel or API client fails, **do not hastily raise all three flags**. Follow the path: **client → HTTP API → concurrency admission → PromQL execution → TSDB/remote read → response**.

```mermaid
flowchart TD
    A["Slow or failing query"] --> B{"HTTP status and errorType?"}
    B -->|400| C["Check PromQL / time, step, limit params"]
    B -->|422| D["Check execution / cost / sample errors"]
    B -->|503, timeout| E["Compare client / proxy / server deadlines"]
    B -->|200 yet slow| F["Read stats and Query inspector"]
    D --> G{"Exceeded sample/cost limit?"}
    G -->|Yes| H["Reduce input series, window, subquery<br/>or use recording rule"]
    G -->|No| I["Check vector matching, TSDB, and logs"]
    E --> J{"execQueueTime high?"}
    J -->|Yes| K["Cut bursts, refresh rate, repeat panels;<br/>review concurrency slots"]
    J -->|No| L["Check eval time, storage I/O,<br/>CPU, RAM, and query shape"]
    F --> M["Compare input vs. output, step,<br/>cardinality, Query stats"]
```

### 15.1. Step 1 — Identify the Actual Query

In Grafana Query inspector, record:

```text
Data source / Prometheus replica
PromQL after variable interpolation
Request path: query or query_range
start, end, step
timeout, limit, stats
HTTP status / JSON errorType
Response time, response size
Time range and refresh interval
```

For API clients, log debugging parameters while **never logging tokens, credentials, or sensitive label values**. If the query reads a recording rule, record the rule name and data source too.

### 15.2. Step 2 — Separate API Errors from Empty Data

- **HTTP 200 and `result=[]`**: query succeeded with no matching series in that time/range; inspect selectors, staleness, and target scrapes. Never call that a timeout.
- **HTTP 400**: invalid params or syntax; raising sample budgets will not fix it.
- **HTTP 422**: inspect `errorType` and message; could be PromQL execution error, sample budget, or cost limit.
- **HTTP 503**: likely query timeout/abort; find which deadline expired.
- **Proxy HTTP 502/504**: proxy/gateway aborted before Prometheus responded.
- **Client-side cancellation**: user switched tabs, Grafana canceled the request, or client deadline fired; do not blame the server engine without logs/stats.

### 15.3. Step 3 — Compare Timeout Deadlines

Document each layer:

| Layer | Example limit | Question |
| --- | --- | --- |
| Browser/client | 30s | Did the user or app cancel? |
| Grafana data source | 60s | Does the client backend enforce its own limit? |
| Reverse proxy | 45s | Are there 504/499/cancelled entries in proxy logs? |
| HTTP API `timeout` | 20s | Did the request ask for a shorter deadline? |
| `--query.timeout` | 120s | What is the active server query timeout? |
| `global.query_max_duration` | Feature-dependent | Is `query-cost` enabled with an override? |

Values are illustrative. **Never sum** these timeouts into a combined allowed runtime. Almost always, the earliest layer to expire terminates the request.

### 15.4. Step 4 — Distinguish Slot Queueing from Slow Execution

When query logs/stats report:

```text
execQueueTime = 18s
evalTotalTime = 0.3s
```

query logic itself is fast, yet spent most of its time **waiting in line**. Check dashboard refreshes, repeated panels, concurrency settings, and heavy slot-hogging queries.

When:

```text
execQueueTime = 0.01s
evalTotalTime = 75s
```

the bottleneck is evaluation/TSDB work; raising concurrency will not help and may strain resources further. Trim selector cardinality, time range, subquery resolution, joins, or investigate remote read.

Both examples are **illustrative values**, not live measurements.

### 15.5. Step 5 — Check Sample Budget

When seeing `query processing would load too many samples`:

1. Read actual `--query.max-samples` via `/api/v1/status/flags`.
2. Check if the query pulls thousands of series by `route/pod/user ID`.
3. Estimate output `S × K` while remembering the engine may read far more internal samples.
4. Run a narrower selector on one service/instance and small range to compare.
5. With `stats=all`, compare sample statistics across safe queries.
6. With `query-cost`, check `cost_limit` and distinct series/samples-read caps.
7. Optimize expressions/recording rules first; only after verifying RAM and concurrent workload consider raising flags.

**Never use `limit=1` as a safety switch to run an expensive expression.**

### 15.6. Step 6 — Check CPU, RAM, and Storage

Evidence sources:

- `process_resident_memory_bytes` and container memory limit.
- `rate(process_cpu_seconds_total[5m])` or host CPU metrics.
- `prometheus_tsdb_head_series` and cardinality shifts.
- Engine query duration metrics and query logs.
- Remote storage latency/health if using remote read.
- Disk I/O, cache/page faults, compaction, and TSDB read activity.
- Rule evaluation failures and missed iterations.

If container CPU throttling is high, raising concurrency makes more queries fight over scarce CPU. If memory nears its limit, raising `query.max-samples` can push the process to OOM.

### 15.7. Step 7 — Optimize Before Tuning Flags

Priority order:

1. **Fix selectors** and drop out-of-scope series.
2. Shorten **time range** from 30d to 6h when sufficient for debugging.
3. Raise **step** sensibly for panel pixel width and scrape interval.
4. Remove **overly fine subqueries** and unneeded vector joins.
5. Cut dynamic labels at **instrumentation** for lasting cardinality relief.
6. Precompute repeated expressions via **recording rules** after cost review.
7. Throttle Grafana refreshes, repeated panels, and Query variables.
8. Only if still needed, measure capacity first before tuning timeout/samples/concurrency flags and testing rollout.

### 15.8. Step 8 — Verify Accuracy Was Not Sacrificed

An optimization **passes** only when:

- New outputs preserve **units, meaning, and scope**.
- `environment/service/cluster` isolation labels remain intact.
- Counter resets stay handled via `rate` before `sum`.
- Histogram quantiles were not replaced with averaged per-instance p95s.
- Short outages are not hidden by an overly coarse step.
- Error ratios are not distorted when spanning multiple services.
- Rules and notifications do not lag under dashboard load.
- Latency and resource cost genuinely drop under equivalent workload.

## 16. Root-Cause and Remediation Matrix

| Symptom | Likely condition | First check | Priority remediation |
| --- | --- | --- | --- |
| Query timed out | Client/proxy/engine deadline | HTTP code, queue/eval stats, logs | Cut query cost; fix right timeout layer |
| `max samples limit reached` | Engine memory sample budget | Server `max-samples`, selector cardinality | Narrow inputs, step/window, recording rules |
| HTTP 422 `cost_limit` | `query-cost` enabled and cap hit | `errorType`, feature flags, rejection reason metric | Cut series/samples read; raise policy only after review |
| Long wait, fast eval | Query admission saturation | `execQueueTime`, dashboard bursts | Cut concurrent requests and query duration |
| Long eval, short queue | TSDB scans, joins, subqueries, I/O | Engine stats, query structure | Optimize expression/scope/time |
| Grafana times out before server | Low data source/proxy timeout | Query inspector, proxy logs | Align right timeout layer post-optimization |
| Range query returns too many points | Tiny step, long span, many series | `S × K` and response bytes | Adjust step, time range, aggregation |
| `limit=10` yet query stays slow | `limit` only trims output | Query plan, engine stats | Trim inputs; never rely on response `limit` |
| Prometheus uses heavy RAM | Many concurrent heavy queries | Process memory, GC, `max-samples` | Reduce queries, concurrency, cardinality |
| High query CPU | Broad regexes, joins, or subqueries | CPU + query log | Narrow selectors, precompute selectively |
| Gaps in recording rules | Evaluations exceed interval/limits | Missed iterations, failures | Optimize rules, review schedule/concurrency |
| Alerts fire late | Overloaded rule expression/evaluation | Rule duration, queue, Prometheus health | Protect rule workload and detection |
| Dashboard shifts when zooming | Auto step/`$__rate_interval` shifts | Query inspector, scrape interval | Configure Min step / Scrape interval accurately |
| Empty source metric | Unmatched selector, stale/missing data | Raw metric, `up`, Targets | Do not mislabel as timeout |
| Native histogram query eats RAM | Large histogram samples | Sample type + engine memory | Optimize scope / histogram structure |
| `All` variable scans too wide | Regex `.*` and omitted parent filter | Post-interpolation query | Enforce tight environment/service scopes |
| Multiple dashboard viewers cause errors | Bursty refreshes/repeated panels | Request concurrency, queue time | Slow refreshes, trim panels, add caching |
| Different API response shape | Version/stats schema differences | JSON `status/data`, version | Defensive parsing, feature detection |
| `query-cost` estimate differs from actual | Estimation uses sampling / gaps | `query_cost` docs, `cost=true`/stats | Never treat estimates as hard budgets |
| Raising timeout worsens things | Heavy queries hold resources longer | p95 latency, memory, queue | Roll back, cut query cost first |


## 17. Safe Lab: Measuring the Impact of `step`, `timeout`, and Selectors

**Goal:** on a **lab or staging Prometheus you are allowed to query**, compare output point counts, latency, and statistics when changing `step` or selectors. This lab **does not** modify server flags, run concurrent load tests, or require enabling `query-cost`.

### 17.1. Prerequisites

- Access to a Prometheus HTTP API, e.g. `http://127.0.0.1:9090`.
- Scraped `up` metric; use a small job like `job="prometheus"` or a test job.
- `curl` and optionally `jq` for parsing JSON.
- Pick a time range with real data; timestamps below are purely illustrative.
- Never loop 100–1,000 parallel queries to "test concurrency" on a shared system.
- Never raise production flags or point a second Prometheus at the same data path.

### 17.2. Step 1 — Verify Instance and Flags

Query status API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      timeout: ."query.timeout",
      maxSamples: ."query.max-samples",
      maxConcurrency: ."query.max-concurrency"
    }'
```

**Record:** actual values rather than assuming doc defaults reflect the running deployment. Check the target metric in Prometheus UI:

```promql
up{job="prometheus"}
```

If that job has no samples, pick another low-series test job and keep selectors consistent throughout the lab.

### 17.3. Step 2 — Baseline Instant Query

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'stats=all' \
  | jq '{status: .status, data: .data}'
```

Record:

- How many `up` series returned?
- Did the query return `status="success"`?
- Which fields appear in `data.stats` on this version?
- `evalTotalTime` and `execQueueTime` if present.
- `up=1` means scrape succeeded; `up=0` means scrape failed. Never equate empty `up` with 0.

For a small job, the query finishes very quickly; the aim is **learning to read stats**, not forcing timeouts.

### 17.4. Step 3 — Range Query with 15-Second Step

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=15s' \
  --data-urlencode 'stats=all' \
  | jq '{
      status: .status,
      series: (.data.result | length),
      points: ([.data.result[].values | length] | add // 0),
      stats: .data.stats
    }'
```

**Note:** the timestamps above are examples and may lack data. Pick a one-hour span **with actual samples in your lab** before comparing. Theoretical formula for one continuous series:

```text
K15s = 3600/15 + 1 = 241 points
```

With two populated series across the whole range, expected output is roughly `2 × 241 = 482` points. Stale/sparse series produce fewer points.

### 17.5. Step 4 — Change Step from 15 Seconds to 60 Seconds

Keep **query/start/end/job** identical to Step 3, changing only `step`:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'stats=all' \
  | jq '{
      status: .status,
      series: (.data.result | length),
      points: ([.data.result[].values | length] | add // 0),
      stats: .data.stats
    }'
```

Formula:

```text
K60s = 3600/60 + 1 = 61
Output ratio (one populated series): 241 / 61 ≈ 3.95
```

Compare:

- Series count stays unchanged.
- Point count generally falls proportionally to K when series exist at every step.
- Query latency may drop, though not necessarily by exactly 3.95×.
- Short events may become invisible at a 60s step.
- Response payload shrinks, while TSDB/index cost may not drop proportionally.

### 17.6. Step 5 — Compare 1-Hour vs. 6-Hour Range

In a populated lab, keep `step=60s` while changing the range from 1 hour to 6 hours. Predict upfront:

```text
K1h = 61
K6h = 361
K6h / K1h ≈ 5.92
```

Cross-check output points, stats, and timings. Never turn this exercise into scanning every metric over 30 days on a shared instance.

### 17.7. Step 6 — Safely Inspecting `limit`

On an `up` metric with multiple instances in the lab, run:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'limit=1' \
  | jq '{status: .status, returnedSeries: (.data.result | length)}'
```

If that job has no data, substitute a lab job with multiple series. Output holds at most **one series**, yet this test **does not prove** the engine read only one series. Use stats, selectors, and proper profiling to understand real cost.

### 17.8. Step 7 — A Short Timeout Does Not Mean a Query Must Fail

Test a lightweight query with `timeout=10s`:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(up{job="prometheus"})' \
  --data-urlencode 'timeout=10s'
```

Succeeding is completely normal when execution finishes under 10s. **Never try to manufacture a timeout by scanning the entire TSDB** just to "prove the limit works." For an actual staging timeout, inspect post-incident logs/stats rather than blasting uncontrolled lab load.

### 17.9. Step 8 — Query Log (Optional, Authorized Only)

If the platform owner already enabled query logging in the lab, inspect an entry from Steps 3–4:

```text
query, start, end, step
execQueueTime
evalTotalTime
client/source if present
```

Compare query timings between stats and log. Never enable production query logging for a lab exercise without write-permission controls and label-privacy protections.

### 17.10. Step 9 — `query-cost` Only If Supported

If the server **already enables** `query-cost`, test an estimate on a tight selector:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="prometheus"}' \
  | jq '.data.estimate'
```

If the endpoint does not exist, is restricted, or the feature is off, record **"not applicable"**—never enable it in production for a lab. Compare estimated `seriesTouched/samplesRead` with query stats where available, and explain why they need not match.

### 17.11. Comparison Results Table

| Run | Selector | Range | Step | Series | Points | Queue time | Eval time |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| A | `up{job="prometheus"}` | 1h | 15s | Measure | Measure | Measure | Measure |
| B | Same as A | 1h | 60s | Measure | Measure | Measure | Measure |
| C | Same as A | 6h | 60s | Measure | Measure | Measure | Measure |
| D | Instant query | Single timestamp | N/A | Measure | Measure | Measure | Measure |

Never fabricate numbers as "measured." If `stats` omits a field, record the version and **N/A** instead of entering 0. If a range lacks data, pick a populated time span and note the adjustment.

### 17.12. Lab Completion Criteria

Demonstrate that you:

1. Read live timeout, `max-samples`, and `max-concurrency` flags **from a real instance**.
2. Calculated K from range/step before executing.
3. Read series and point counts from JSON responses without conflating them.
4. Explained why raising `step` cuts output without guaranteeing proportional CPU/memory savings.
5. Recognized `limit` caps response series, not engine samples.
6. Distinguished request vs. server deadlines and queue vs. evaluation durations.
7. Executed zero destructive/admin operations or uncontrolled concurrent load tests.
8. Proposed query/range optimizations before requesting higher quotas.


## 18. Applied Exercises with Answers

### Exercise 1 — Range Query Step Count

Query from 10:00 to 16:00 same day, `step=30s`. Theoretical number of evaluation timestamps?

**Answer:**

```text
6 hours = 21,600 seconds
K = floor(21,600/30) + 1 = 721 timestamps
```

Includes both `start` and `end` when evenly divisible by `step`.

### Exercise 2 — Returned Points

1,200 series always return points at every step over a 6h range with `step=30s`. Estimated points?

**Answer:**

```text
1,200 × 721 = 865,200 points
```

This is an **output estimate**, not the engine's in-memory sample counter.

### Exercise 3 — One Day with 7,500 Series

24-hour range, 1-minute step, expression returns 7,500 continuous series.

**Answer:**

```text
K = floor(86,400/60)+1 = 1,441
Points ≈ 7,500 × 1,441 = 10,807,500
```

If viewers only have a 1,000-pixel panel, consider raising `step`, narrowing series count, or aggregating across useful dimensions.

### Exercise 4 — Does a 4× Larger Step Make the Query Exactly 4× Lighter?

A 6h query returns S continuous series: `step=15s` → 1,441 steps; `step=60s` → 361 steps.

**Answer:** Output points drop by `1441/361 ≈ 3.99×`. **Never claim RAM, CPU, or latency drops by exactly 3.99×**: the TSDB still selects series, range windows read overlapping data, and expression evaluation has fixed costs.

### Exercise 5 — Can a Single-Value Output Exceed Sample Limit?

Expression:

```promql
sum(rate(http_requests_total{job="app"}[1h]))
```

returns a single-element scalar-like vector. Is it guaranteed not to exceed `query.max-samples`?

**Answer:** **No.** The engine may still evaluate vast input series and samples to compute that single number. Result cardinality of 1 does not prove small input/peak samples.

### Exercise 6 — Does `limit=10` Mean 10 Points?

One-hour range, 30s step, `limit=10`, every series populated.

**Answer:** `limit=10` caps **10 series in the response**; each series spans up to `3600/30+1=121` timestamps, so the response can hold ~**1,210 points**. The engine may also have evaluated far more series before applying the response cap.

### Exercise 7 — Which Timeout Layer Fires First?

Client timeout 30s, proxy 45s, server query timeout 120s. Query needs 70s.

**Answer:** The client likely aborts around **30 seconds**, before the proxy or server query timeout fires. Raising server timeout to 300s will not fix a client timeout. Exact timing depends on cancellation propagation and connection handling.

### Exercise 8 — Queue Time 18 Seconds, Eval Time 0.2 Seconds

A query takes 18 seconds while `execQueueTime≈18s` and `evalTotalTime≈0.2s`.

**Answer:** Primary suspect is **waiting for concurrency admission**, likely from too many simultaneous queries. Inspect Grafana refreshes/panels, long slot-holding queries, and concurrency settings rather than rewriting a tiny fast expression before looking at overall workload.

### Exercise 9 — Tiny Queue Time, Eval Time 75 Seconds

`execQueueTime≈0.01s`, `evalTotalTime≈75s`.

**Answer:** Slot queueing is not the bottleneck; inspect selectors, cardinality, long ranges, subqueries, vector matching, TSDB/remote read, CPU, and memory. Raising `max-concurrency` may make matters worse.

### Exercise 10 — Scrape Sample Limit vs. Query Sample Limit

A job sets `sample_limit: 100000`, while Prometheus runs `--query.max-samples=50000000`. A scrape yields 120,000 samples post metric relabeling.

**Answer:** The scrape is **marked failed** for exceeding the job's `sample_limit`. Query `max-samples` does not let a scrape accept 120,000 samples. These two limits protect completely different stages.

### Exercise 11 — Should Timeout Jump from 2m to 10m Immediately?

A 30-day, 15s-step dashboard selecting All services times out.

**Answer:** **Not yet.** Audit the `All` scope, time range/step, cardinality, expensive subqueries, Query inspector, engine stats, queue, and RAM. Optimize first; raise timeout only after confirming the query legitimately needs longer and capacity headroom exists.

### Exercise 12 — How Many Requests Can One Dashboard Create?

18 panels, 2 queries/panel, 6 viewers, 20s refresh.

**Answer:**

```text
Potential requests per refresh wave = 18 × 2 × 6 = 216
Average if evenly spread = 216/20 = 10.8 requests/s
```

**Bursts** can spike higher because refreshes cluster together. Caching, idle tabs, and backend behavior alter actual traffic.

### Exercise 13 — Does a Per-Query Budget Protect Global Server RAM?

Server sets `max-samples` 20M and `max-concurrency` 20. Does that cap total query memory at 20M samples?

**Answer:** **No.** `max-samples` is a **per-query** cap, and multiple queries run concurrently. Actual RAM also holds Head, WAL, caches, Go heap, histogram objects, and overhead. Measure RSS/GC and concurrency before raising budgets.

### Exercise 14 — Do `query-cost` and `max-samples` Measure the Same Thing?

A server enables `query-cost` with `query_max_samples_read` alongside `--query.max-samples`.

**Answer:** **No.** One caps **samples read** during execution; the traditional flag caps **samples loaded into memory**. Both can apply simultaneously and cannot be converted by a fixed ratio.

### Exercise 15 — Client Requests 5m Timeout When Server Cap Is 2m

HTTP API request sends `timeout=5m`, server sets `--query.timeout=2m` with no `query_max_duration` override.

**Answer:** The request cannot expand the server ceiling to 5 minutes; effective timeout is capped around 2 minutes. To request a 20-second deadline, the client can pass `timeout=20s` to tighten its cap.

### Exercise 16 — Can Recording Rules Fail Due to Query Limits?

Rule group interval 30s; evaluations take 45s or exceed `max-samples`.

**Answer:** Yes. A rule evaluation can be rejected/aborted, and the group can **miss subsequent iterations** while the prior run finishes. Check rule evaluation failures and missed iterations, optimize the expression first, and only then tune settings.

### Exercise 17 — Why Can `service=~".*"` Pull Extra Series?

A Grafana `All` panel sends `service=~".*"` while some series lack a `service` label.

**Answer:** In PromQL, regexes matching the empty string match series lacking that label. To select only non-empty `service` values, consider `service=~".+"` where appropriate; even better, restrict `job`/`environment` and fix label coverage in instrumentation.

### Exercise 18 — Counter Resets and Aggregation

A teammate writes a recording rule summing raw counters across instances first, then taking the rate of the sum.

**Answer:** This can mask individual resets and corrupt rates. For counters, apply `rate()` per series before `sum by(...)`. Performance rewrites must never drop reset semantics.

### Exercise 19 — `query_cost` Returns Missing Endpoint When Disabled

A script calls `/api/v1/query_cost` on an older server and gets an unknown endpoint error.

**Answer:** That likely indicates the **feature is unsupported or disabled**, not a TSDB failure. Check version, feature flags, and docs; use `stats=true/all`, query logs, and existing metrics. Never enable features in production just to fetch estimates.

### Exercise 20 — Fixing an Overly Heavy p95 Panel

A panel computes:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{job="app"}[5m])
  )
)
```

across hundreds of services over 30 days at 15s step. Propose two improvements.

**Answer:** Options include:

1. Narrow selectors to `environment/service` or specific services actually needed.
2. Raise `step` to fit the time range and panel width; create a recording rule aggregating bucket rates with proper labels if reused widely.
3. Separate overview dashboards from per-service drilldowns instead of rendering thousands of series at once.
4. Keep uniform bucket boundaries and maintain `rate` before `sum by(service,le)`.

Never replace service-wide p95 with `avg(p95_per_instance)` because quantiles do not combine linearly.

## 19. Production Query-Limit Deployment Checklist

| Question | Pass criteria |
| --- | --- |
| Version and flags verified? | Read `/api/v1/status/flags` and recorded per deployment/replica |
| Real server timeout known? | `--query.timeout` or `query_max_duration` override identified |
| Client/proxy timeouts known? | Grafana data source, reverse proxy, and API request deadlines checked |
| `max-samples` sized to RAM? | Peak RSS/GC, native histograms, and concurrent query load measured |
| Concurrency sized to CPU/RAM? | Baselines captured for queue time, throughput, and latency |
| Not confused with scrape `sample_limit`? | Ingestion limits separated from query limits |
| Range/step calculated? | K and output points estimated before opening broad queries |
| Input vs. output cardinality clear? | Small output series count never treated as proof of cheap query |
| API `limit` understood? | Caps response series count only, not engine scan work |
| HTTP errors classified? | 400/422/503 and proxy errors distinguished |
| Query statistics read properly? | `eval/queue/samples` interpreted per active schema |
| Query log secured? | Enabled only when needed; log rotation/permissions/PII protected |
| `query-cost` gated properly? | Used only where version/feature supports it |
| Per-query cap not confused with global quota? | Combined memory and concurrent workload monitored |
| Grafana refreshes controlled? | Bursts, repeated panels, and `All` variables constrained |
| Query type and resolution intentional? | Instant/Range/Both, Max data points, and Min step verified |
| `$__rate_interval` configured accurately? | Datasource Scrape interval / Min step match reality |
| Recording rules lightweight? | No rise in missed iterations/failures post-rollout |
| Source cardinality audited? | No dynamic `request_id`/`user_id` labels in metrics |
| Histogram semantics preserved? | Aggregated buckets before quantile; no wrong p95 averages |
| Time steps don't hide outages? | Step fine enough for incidents that must be detected |
| Rollback plan ready? | Flags managed via deployment with baselines recorded |
| Tested in staging? | Latency/RAM/query correctness compared before production |
| No ad-hoc load tests? | Safe limits and platform owner approval enforced |
| Incident runbook exists? | Monitoring covers query errors, queue time, eval time, and targets/datasources |

## 20. Summary

Prometheus's three core query limits address **three distinct risks**:

```text
1. query.timeout
   How long may a query run?
             |
             v
2. query.max-samples
   How many samples may one query load into memory?
             |
             v
3. query.max-concurrency
   How many queries may execute at the same time?
```

With current Prometheus defaults described in documentation:

```text
--query.timeout=2m
--query.max-samples=50000000
--query.max-concurrency=20
```

**These are reference defaults, not blind production recommendations.** Running servers may differ, and versions enabling `query-cost` add dedicated series, samples-read, and duration limits.

Five key takeaways:

1. **Optimize query cost before raising limits.** Selectors, cardinality, time ranges, steps, subqueries, joins, and recording rules matter far more than a bigger timeout flag.
2. **Output sample count differs from samples read or buffered by the engine.** `S × (floor(range/step)+1)` estimates output points, not memory budgets.
3. **HTTP `limit` caps only response series.** It does not pre-filter input series for the engine and cannot make a heavy query safe.
4. **Concurrency introduces queueing and shared contention.** Heavy dashboards/refreshes stall lightweight queries in the queue; raising concurrency under CPU/RAM pressure worsens latency.
5. **Protect alerting and recording rules.** Query surges can delay or skip rule groups, leaving data gaps and late alerts. Track whole-system SLOs, not just one Grafana panel.

When overloaded, measure **query shape + input cardinality + engine stats + queue time + RSS/CPU + rule health**, validate fixes in staging, and roll out small reversible changes. A healthy metrics platform doesn't just make one query fast—it preserves reliable **scraping, TSDB, Grafana queries, and alerting** within one shared resource envelope.

### Official References

- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-samples`, `--query.max-concurrency`, and related flags.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, `timeout`, `limit`, `stats`, `query_cost`, and error codes.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `query_log_file`, `evaluation_interval`, `sample_limit`, and `query-cost` limits when enabled.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): enabling and scoping `query-cost`, compatibility requirements.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): JSON timings, queue time, rule groups, and operating query logging.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, `limit`, missed evaluation iterations, impact of slow rules.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, range vectors, staleness, and evaluation timestamps.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, vector matching, and label selector rules.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Range/Instant/Both, Min step, Query inspector, Max data points, and query troubleshooting.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` and aligning rate windows with scrape intervals.
- [Grafana — Prometheus data source configuration](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): query timeout and interval behavior.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): query timeouts, max samples, no data, and query performance.
