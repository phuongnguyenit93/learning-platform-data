# Distinguishing Scrape, Ingestion, Rule Evaluation, and Query Load

## 1. One Prometheus, Four Different Types of Load

The operations team notices Prometheus CPU rising from 1 to 6 cores after a Grafana dashboard is opened. One person proposes increasing `scrape_interval` from 15 seconds to 60 seconds; another wants to reduce TSDB retention to three days; a third blames Alertmanager. If the real cause is the dashboard running dozens of PromQL queries over 30 days with `step=5s`, all three proposals may **fail to address the actual bottleneck**.

Prometheus typically handles four categories of work simultaneously:

1. **Scrape:** discover targets, open HTTP connections, download and parse `/metrics`, apply limits, and perform metric relabeling.
2. **Ingestion/TSDB:** create or look up time series, append samples to the Head, manage WAL/chunks, compaction, and retention.
3. **Rule evaluation:** run scheduled PromQL expressions for recording rules and alerting rules; recording rules also produce new samples.
4. **Interactive query:** serve `/api/v1/query` and `/api/v1/query_range` API requests from Grafana, operators, scripts, and other systems.

These are **four related but non-identical load sources**. Scraping less often can reduce network/parse/ingest, yet it does not necessarily fix overly expensive queries. Slow queries do not necessarily mean the WAL is corrupted. A rule group taking a long time may be due to an expensive expression, even when HTTP scrapes are fast.

This lesson belongs to the **Performance** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module, where Prometheus is studied from the time series data model, scraping, discovery/relabeling, PromQL, recording/alerting rules, and TSDB to Grafana integration, label design, and cardinality handling.

**After this lesson, you will be able to:**

- Trace the path of a sample and pinpoint the exact type of cost incurred at each step.
- Measure scrape load using `up`, `scrape_duration_seconds`, `scrape_samples_scraped`, and `scrape_samples_post_metric_relabeling`.
- Distinguish **samples/s**, **active Head series**, **series churn**, and WAL/chunk/compaction I/O.
- Monitor rule group evaluation duration, missed iterations, and failures.
- Analyze `query_range` load using time range, `step`, series count, point count, and range selector window.
- Formulate testable hypotheses instead of tuning every parameter at once.
- Run a lab with two targets having the same series count but different scrape intervals; compare recorded metrics against raw Counters.
- Write a runbook and optimization plan that balance resource usage with observability quality.

## 2. Data Flow Map and Where Load Originates

~~~mermaid
flowchart LR
    SD["Discovery / Relabel targets"] --> SC["Scrape HTTP + Parse"]
    EX["Exporter /metrics"] --> SC
    SC --> MR["Metric relabel / limits"]
    MR --> IN["TSDB appender"]
    IN --> HEAD["Head / Index / Chunks"]
    IN --> WAL["WAL"]
    HEAD --> BLK["Blocks / Compaction / Retention"]
    HEAD --> ENGINE["PromQL Engine"]
    BLK --> ENGINE
    ENGINE --> RULE["Rule groups by evaluation interval"]
    RULE -->|"Recording samples"| IN
    RULE -->|"Firing alerts"| AM["Alertmanager"]
    ENGINE --> API["Query API / query_range"]
    API --> GF["Grafana / clients"]
~~~

**Note the recording rule → TSDB loop:** a rule both **reads** many series with PromQL and can **write** new recorded samples. An alerting rule also incurs evaluation cost, but it does not write a new output sample per result into the TSDB the way a recording rule does; alert states and related information have their own mechanisms.

| Load source | Trigger | Main dependencies | Common symptoms |
| --- | --- | --- | --- |
| **Scrape** | Scrape scheduler per target/interval | Target count, exposition size, network, parse/relabel | Increasing scrape duration, high sample count/scrape, target timeouts |
| **Ingestion/TSDB** | Samples accepted after scrape | Samples/second, series count, churn, WAL/chunks, disk | Rising Head series, append rate, RAM, and WAL/I/O |
| **Rule evaluation** | Group evaluation scheduler | Rule/group count, PromQL cost, interval, labels | Rule duration close to interval, missed iterations/failures |
| **Query** | API/Graph/Grafana/users | Query count, time range, step, series matched, range window | Query latency, CPU/RAM spikes when dashboards are opened |

A single Prometheus instance can bottleneck in multiple rows at once. If heavy queries cause CPU contention, they can **slow down rule evaluation**, even if the initial load source came only from Grafana. Concluding root cause requires observing **timing, scope, and recent changes**, not just looking at a single CPU graph.

## 3. Scrape Load: Targets, Scrape Cadence, and Exposition Size

### 3.1. What a Single Scrape Actually Does

With the configuration:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: app-http
    static_configs:
      - targets:
          - api-a:8000
          - api-b:8000
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Prometheus must:

1. Know which targets are managed via discovery and target relabeling.
2. Establish a connection, send an HTTP request, and receive the `/metrics` response.
3. Read/decode the exposition and validate metrics, labels, timestamps, and limits.
4. Apply metric relabeling before accepting samples into the TSDB.
5. Generate internal metrics for that scrape, such as `up` and sample count statistics.

**Scrape load** depends on target count, scrape rate, metrics volume per scrape, payload size, network/parsing overhead, and exporter slowness. If a target takes 9.5 seconds to respond with `scrape_timeout=10s`, Grafana queries are not necessarily the culprit.

### 3.2. Estimating Scrapes per Second

If there are `N` targets with an interval of `S` seconds, the approximate scrape request rate is:

\[
\text{scrapes/s}\approx\frac{N}{S}.
\]

Suppose 900 targets are each scraped every 15 seconds:

\[
\frac{900}{15}=60\ \text{scrapes/second}.
\]

Changing to 30 seconds, assuming the target count stays the same:

\[
\frac{900}{30}=30\ \text{scrapes/second}.
\]

This is an **average**, not the number of concurrent HTTP requests in flight. Concurrent scrapes depend on the scheduler, duration of each scrape, target count, and execution timing. With 60 scrapes/second and an average duration of 0.4 seconds each, theoretical concurrency is roughly 24, though in practice there are variance, timeouts, and bursts.

### 3.3. Estimating Samples per Second from Scraping

If each target returns `M` samples on average and none are dropped:

\[
\text{samples/s}\approx\frac{N\times M}{S}.
\]

For example, 900 targets × 2,000 samples/target every 15 seconds:

\[
\frac{900\times2000}{15}=120{,}000\ \text{samples/second}.
\]

If each target returns 10,000 samples, expected load becomes 600,000 samples/second even though target count and interval did not change. **Target count alone is not enough to measure load.**

TSDB load also depends on whether samples are actually ingested, whether new series are created, and whether samples are rejected. The numbers above are **preliminary estimates**, not a substitute for actual `append rate` metrics.

### 3.4. Four Metrics to Inspect Scraping

~~~promql
# Is the target still managed and did the most recent scrape succeed?
up{job="app-http"}

# Duration of the most recent scrape, in seconds.
scrape_duration_seconds{job="app-http"}

# Number of samples returned by the exporter in one scrape.
scrape_samples_scraped{job="app-http"}

# Number of samples remaining after metric relabeling in the scrape.
scrape_samples_post_metric_relabeling{job="app-http"}
~~~

| Metric | Semantic type | Things to remember |
| --- | --- | --- |
| `up` | 0 or 1 per scrape | `up=1` does not prove the business API is healthy |
| `scrape_duration_seconds` | Gauge reflecting last scrape duration | Not business query latency |
| `scrape_samples_scraped` | Gauge of samples in the last scrape | Not a cumulative Counter of requests |
| `scrape_samples_post_metric_relabeling` | Gauge of samples after filtering | Not identical to total samples successfully committed |

The metrics listed above are typically generated by Prometheus per target and can exist in the TSDB under appropriate configuration. Verify exact names/labels in the running version.

### 3.5. Detecting Targets with Slow Scrapes

~~~promql
topk(
  10,
  scrape_duration_seconds{job="app-http"}
)
~~~

If scrape duration approaches the timeout, inspect the timeout config and the speed/size of the exporter endpoint. A ratio check, in environments that expose `scrape_timeout_seconds`:

~~~promql
scrape_duration_seconds{job="app-http"}
/
scrape_timeout_seconds{job="app-http"}
~~~

This is **proximity to the scrape timeout**, not CPU%. A target at 95% of its timeout needs investigation even if total TSDB samples/s is not high yet.

### 3.6. Dropping Targets vs. Dropping Metrics

**Target relabeling (`relabel_configs`)** can eliminate a target before scraping. This saves HTTP requests, network payload, parsing, and ingestion for that target:

~~~yaml
scrape_configs:
  - job_name: nodes
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
~~~

**Metric relabeling (`metric_relabel_configs`)** happens after the response has been downloaded and parsed. Dropping metrics here reduces the number of samples passed into the TSDB and stored cardinality, but **does not eliminate exporter generation cost, network payload transfer, or parsing prior to relabeling**.

~~~yaml
scrape_configs:
  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'experimental_.*'
        action: drop
~~~

Therefore, if the bottleneck is exporter CPU or overly large network payloads, fix **instrumentation** or reduce/drop targets upfront; do not expect metric relabeling to solve all scrape load.

### 3.7. Increasing Scrape Interval Has Trade-offs

Increasing `scrape_interval` from 15s to 60s can reduce average scrapes/s and samples/s by roughly four times **if everything else remains constant**. However:

- You lose resolution for fluctuations shorter than one minute.
- `rate(counter[1m])` may lack enough samples, producing No data or poor estimates.
- Alerting rules using `rate[5m]` behave differently with fewer samples.
- Short counter resets or scrape gaps become harder to detect.
- Time-sensitive SLIs, latency histograms, and runbooks must be re-evaluated.

Do not increase the scrape interval across the board just because CPU is high; first determine whether CPU is going to scraping, rule evaluation, queries, or TSDB.

## 4. Ingestion Load: samples/s, Head Series, Churn, and WAL

### 4.1. Ingestion Starts After Data Is Selected to Keep

Once the scrape response is processed, valid samples are passed to the TSDB appender. The storage layer:

- Looks up or creates the **series identity** from metric name + labels.
- Appends samples to the **Head** and chunks.
- Maintains recovery data in the **WAL** and related structures.
- Manages Head chunks, compression, and compaction into persistent blocks.
- Removes old data according to retention and manages indexes/disk.

**Head is not just RAM:** series indexes and active chunks consume memory, while older Head chunks can be memory-mapped from `chunks_head/`. The WAL exists for crash recovery after restarts, not as the primary source for historical queries.

### 4.2. Samples/s and Series Count Are Not the Same Number

| Workload | Series count | Scrape interval | Approximate sample rate |
| --- | ---: | ---: | ---: |
| A | 1,000 | 1s | 1,000 samples/s |
| B | 10,000 | 15s | 667 samples/s |
| C | 100,000 | 60s | 1,667 samples/s |

Workload B has **lower samples/s than A**, yet must manage **10 times as many identities**. Workload C has a very large number of series even though each series gets few samples. Head memory, WAL metadata, index, and startup replay are heavily driven by series count and churn and cannot be measured by samples/s alone.

### 4.3. Series Churn: Same Samples/s, Higher Cost

When instrumentation uses labels like:

~~~text
http_requests_total{request_id="2e9f...",status="200"} 1
http_requests_total{request_id="4ca1...",status="200"} 1
http_requests_total{request_id="d103...",status="200"} 1
~~~

every request creates **a new series**. Even when throughput stays flat, the system continuously allocates series labels/index/WAL references; the Head can grow in memory and startup replay slows down.

Replace with bounded labels:

~~~text
http_requests_total{route="/api/orders/{id}",method="GET",status_class="2xx"} 420980
~~~

**Do not** use raw URLs, user IDs, emails, order IDs, tokens, session IDs, request IDs, or exception messages as labels to trace individual requests. Traces and logs are more appropriate channels for per-request detail.

### 4.4. Typical Ingestion/Head Metrics

~~~promql
# Number of series currently managed by the Head.
prometheus_tsdb_head_series

# Number of chunks belonging to the Head.
prometheus_tsdb_head_chunks

# Samples actually appended to the TSDB per second (if the version exposes this metric).
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Rate of new series creation, when available in the running version.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Read them together:

- `append rate` rises while `head_series` stays mostly flat: load comes primarily from **each series being scraped more often** or more samples per series.
- `head_series` rises and `created rate` is high: likely new **cardinality/churn**; inspect labels.
- `head_chunks` rises: chunks associated with Head are growing; inspect compaction, sample rate, and ingestion.
- RAM rises while query traffic is steady but Head series grows: ingestion/cardinality is the stronger hypothesis.

Names and exposition of some self-metrics can vary across versions; if a query returns empty, verify Prometheus's own `/metrics` instead of **filling zeros**.

### 4.5. WAL, Disk, and Compaction Are Ingestion Costs

Higher samples/s generates WAL writes, chunks, and storage work. Series churn further increases metadata and index write costs. Persistent blocks are created/compacted on TSDB schedules and policies, which can produce **CPU/I/O spikes** that do not line up exactly with scrape spikes.

Costs to monitor:

| Component | When it tends to rise | What to check |
| --- | --- | --- |
| Head index/RAM | Creating many series and labels | `head_series`, process RSS, series churn |
| WAL I/O | High append/metadata rate | TSDB logs, disk I/O, WAL metrics per version |
| Head chunks / mmap | Many samples in the Head window | `head_chunks`, safe read inspection of `chunks_head/` disk usage |
| Compaction CPU/I/O | Block closing/merging cycles, large datasets | Compaction metrics/logs, disk headroom |
| Retention | Old data reaching deletion age | Storage path, block metadata, free space |

**Do not delete `wal/`, `chunks_head/`, or blocks from a running TSDB to "improve performance."** Manual deletion can cause data loss or break crash recovery. If disk runs out of space, follow a dedicated storage runbook with backups and a change owner.

### 4.6. Metric Relabeling Affects Ingestion, Not for Free

If an exporter returns 10,000 samples/scrape and metric relabeling drops 8,000, you will observe:

~~~text
scrape_samples_scraped                   ≈ 10000
scrape_samples_post_metric_relabeling    ≈  2000
~~~

The difference reflects the filter's effect, not a proof that network or parse work dropped by 80%. If reducing data written to storage is the goal, metric relabeling helps; if reducing exporter CPU or network bandwidth is the goal, fix the metric source or target scheduling.

## 5. Rule Evaluation Load: Scheduled PromQL Execution

### 5.1. The Rule Evaluator Is a Separate Workload

A recording rule:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="app-http"}[5m])
          )
~~~

Every 30 seconds, Prometheus executes a PromQL query to compute RPS, then writes **new recorded samples**. If the expression has to scan millions of raw samples or the output keeps tens of thousands of labels, the rule increases both query CPU and additional ingestion.

An alerting rule:

~~~yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - alert: Checkout5xxRatioHigh
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{job="app-http",status=~"5.."}[5m])
            )
            /
            sum by (service) (
              rate(http_requests_total{job="app-http"}[5m])
            )
          ) > 0.03
        for: 5m
        labels:
          severity: warning
          team: payments
~~~

Alerting rules use the engine to evaluate and maintain pending/firing state. Alertmanager only handles **routing/grouping/silences/inhibition/notifications**; it does not evaluate this condition on Prometheus's behalf. Slow rules cannot be fixed by increasing Alertmanager's `group_wait`.

### 5.2. Rule Group Interval and Cost

With 120 rules evaluated every 15 seconds:

\[
\frac{120}{15}=8\ \text{rule evaluations/second}
\]

on average. Switching all of them to 5 seconds:

\[
\frac{120}{5}=24\ \text{rule evaluations/second}.
\]

Actual cost also depends on series count and the `[W]` range of each expression; one very expensive rule query can exceed dozens of simple rules. Increasing evaluation frequency increases work **even when the scrape interval does not change**.

### 5.3. Duration, Missed Iterations, and Failures

Common self-metric names (verify on your running Prometheus version):

~~~promql
# Duration of the most recent group evaluation, in seconds.
prometheus_rule_group_last_duration_seconds

# Configured interval of the group, if the metric exists.
prometheus_rule_group_interval_seconds

# Number of times the group failed to run on schedule; check 5-minute rate.
rate(prometheus_rule_group_iterations_missed_total[5m])

# Rule evaluation errors.
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

If group duration regularly approaches or exceeds the group interval, there is risk of **missed iterations** and gaps in recorded samples; alert firing may be delayed or intermittent. Check `/rules`, `/api/v1/rules`, and logs to identify the specific group/rule.

### 5.4. Evaluation Duration / Interval Ratio

~~~promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
~~~

For example, a 9-second duration with a 10-second interval gives a ratio of 0.9 (90% of interval). This is **the fraction of the interval spent by one evaluation**, not CPU utilization percentage, and it does not prove a single core is 90% busy. A system has multiple groups, query concurrency, and other schedulers.

Because metric names and labels can vary, a prerequisite is that both series match and share the same group instance; inspect raw labels before using this expression in an alert.

### 5.5. Optimizing Rules Properly

- **Isolate the issue:** is one rule actually slow, or are all groups delayed due to CPU/TSDB contention?
- **Keep scope tight:** filter by `job/environment/service` before aggregation, and avoid regexes scanning all series when unnecessary.
- **Rate before sum:** Counters must have `rate` applied per series before aggregation to handle resets.
- **Save worthwhile results:** recording rules reduce repeated query cost, though they also consume compute and storage themselves.
- **Avoid overly short intervals:** balance scrape cadence, required data freshness, and cost.
- **Keep output labels controlled:** `sum by(service,environment)` can produce far fewer series than `sum by(service,instance,route,method,status)`.
- **Check consumers:** dashboards or alerts depending on new recording series will lack history prior to the day the rule was added; there is no automatic backfill.

## 6. Query Load: query_range, Time Range, Step, and Series Cardinality

### 6.1. Same Expression, Two Different Load Levels

A query:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

can be called as an instant query at the current timestamp or as a range query evaluated at thousands of timestamps. Query API:

~~~text
GET /api/v1/query?query=...

GET /api/v1/query_range?query=...&start=...&end=...&step=...
~~~

An **instant query** evaluates at a single timestamp. A **range query** evaluates the same expression at many timestamps across the chosen range. A `query_range` with many steps can consume substantial resources even when the PromQL expression is identical.

### 6.2. Query Step and Number of Evaluation Timestamps

With a 24h time range and a 15s step:

\[
\frac{86{,}400}{15}=5{,}760\ \text{intervals},
\]

which corresponds to roughly 5,761 evaluation timestamps if both aligned start and end are included. With a 2-minute step:

\[
\frac{86{,}400}{120}=720\ \text{intervals},
\]

which corresponds to roughly 721 timestamps. The number of points drops by roughly eight times, **without changing scrape rate or stored samples**.

If the output has 500 series, the number of returned points is approximately:

\[
500\times5761\approx2.88\ \text{million points}
\]

at step 15s, compared to about 360,500 points at step 2m. That is only the **result** size; PromQL must still read/scan raw series across the calculation window.

### 6.3. Rate Window and Step Are Two Separate Parameters

~~~promql
rate(http_requests_total[5m])
~~~

`[5m]` is the window of samples read for **each evaluation**, whereas `step` is the spacing between evaluations in `query_range`. Lowering `step` from 60s to 5s does not cause Prometheus to scrape more samples, though it forces PromQL to compute more timestamps. Increasing `[5m]` to `[1h]` makes each timestamp look at more samples and smooths traffic, even if `step` stays unchanged.

In Grafana:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

`$__rate_interval` is a variable **interpolated by Grafana** to pick a window matching the step and scrape interval known to Grafana. **Do not use `$__rate_interval` in Prometheus recording/alerting rule files** because the server rule evaluator does not understand Grafana variables.

### 6.4. One Dashboard Can Generate Heavy Query Traffic

Example:

~~~text
30 panels per dashboard
10 concurrent viewers
refresh every 5s
average 1 PromQL request per panel per refresh
~~~

Theoretical average query requests:

\[
\frac{30\times10}{5}=60\ \text{requests/second}.
\]

In reality, caching, collapsed panels, query batching, and retries come into play; a single panel can also trigger **multiple queries**. Do not treat 60 as an exact benchmark. Still, the example shows that **without adding any new exporter or recording rule**, an overly aggressive dashboard refresh rate alone can drive a sharp spike in query CPU.

### 6.5. Query Engine and HTTP Metrics

Useful metrics on supported versions:

~~~promql
# Number of queries currently being processed by the engine.
prometheus_engine_queries

# Distribution of processing time across query phases, by version-specific labels.
prometheus_engine_query_duration_seconds

# HTTP API request rate by handler; check actual label names.
rate(prometheus_http_requests_total[5m])

# HTTP handler request duration, if the metric exists.
prometheus_http_request_duration_seconds
~~~

These names and labels **depend on the version**. Some are Summaries or Histograms; **do not take `avg()` of summary quantiles across multiple Prometheus instances** and treat it as a global p95. If you need to track a specific `query_range` endpoint, check the actual `handler` label via a raw query before filtering.

Besides Prometheus self-metrics, inspect **Grafana Query Inspector**: interpolated expression, time range, step, series/point counts, query duration, and errors/warnings. When query latency rises alongside dashboard viewers while scrape sample count stays stable, **query workload** is the better-supported hypothesis.

### 6.6. Query Engine Safeguard Flags

Important flags (read your version's documentation before using):

~~~text
--query.max-concurrency=20
--query.max-samples=50000000
--query.timeout=2m
--query.lookback-delta=5m
~~~

These are **example values** to illustrate the flags, not blanket recommendations or guaranteed defaults across all versions:

- `max-concurrency` caps concurrently executing queries; setting it too high can cause CPU/RAM contention with scrapes and rules.
- `max-samples` limits the number of samples a single query can load/process; raising it arbitrarily can push the process toward OOM.
- `timeout` caps query duration; raising the timeout does not reduce CPU usage.
- `lookback-delta` affects how instant selectors pick the most recent sample, **not** a general speed optimization knob.

When a query is rejected for hitting sample limits or timeouts, prioritize **narrowing scope/cardinality/time range/step or semantically valid pre-aggregation** before raising limits.

### 6.7. Heavy Queries Slow Down Rule Evaluation

Prometheus shares process and TSDB resources across subsystems. A `query_range` spike can cause:

1. Sharp CPU increases and memory working set expansion.
2. Increased disk/mmap reads if queries scan large blocks.
3. Slowed rule evaluator execution, or even missed iterations under severe resource contention.
4. Delayed alerting queries and missing timestamps in recorded samples; Grafana may time out at the same time.

Thus, observing **increased rule duration** alone is not enough to conclude a newly added rule is the culprit. You must check correlation with `engine queries`, Grafana refreshes, scrapes, and TSDB I/O at the same timestamp.

## 7. Putting All Four Load Sources on the Same Timeline

### 7.1. Build a Hypothesis Table Before Optimizing

| Initial observation | Suspected load source | Signals to cross-check | What not to rush into |
| --- | --- | --- | --- |
| `scrape_duration_seconds` rises on a job | **Scrape**: slow exporter, network, large body | `up`, duration, samples/scrape, exporter logs | Raising `query.timeout` |
| Sample count/scrape rises after a release | **Scrape + ingest** | Sample count pre/post-relabeling, Head append rate | Scaling Prometheus up while ignoring metric schema |
| Head series grows steadily, CPU/RAM/replay rise | **Ingestion/cardinality** | `head_series`, created-series rate, new labels | Slowing dashboard refresh without checking labels |
| Disk writes/compaction spike periodically | **TSDB/WAL/compaction** | Disk I/O, free space, blocks, logs | Manually deleting `wal/` or blocks |
| Rules lag despite healthy scrapes | **Rule evaluation** or query contention | Group duration/interval, missed iterations, engine queries | Tweaking Alertmanager silence/group_wait |
| CPU spikes only when Grafana is open | **Query** | Active queries, HTTP API duration, step, selected series | Raising scrape interval system-wide |
| 30-day query times out while 5-minute is fast | **Query volume / retention** | start/end/step, matched raw series, storage/query limits | Raising `max-samples` indefinitely |
| 5xx SLI suddenly looks great after exporter loss | **Coverage loss**, not a successful optimization | `up`, expected targets, denominator | Filling no-data as 0 errors |
| Alerts not sent when server is overloaded | **Rule pipeline/query contention/network** | Rule errors/missed iterations, Alertmanager delivery | Raising alert thresholds without measuring cause |

One million samples/s ingested is a different workload from one million samples repeatedly read by queries. Counters, summaries, and gauges only make sense when you know **which layer** and **which time window** are being measured.

### 7.2. Sample Timeline of a CPU Spike

~~~text
09:00  Scrape sample count stable; Head series ≈100k
09:15  Rule evaluation duration steady at 0.3s/group
09:30  15 users open a 30-day Grafana dashboard, refreshing every 10s
09:31  prometheus_engine_queries and query duration spike
09:31  CPU rises; rule group duration rises along with it
09:32  Some rules miss iterations; scrape duration starts showing a bad tail
09:40  Overly broad queries trimmed / step adjusted sensibly; query load drops
09:42  Rule duration and CPU recover, without changing any exporter
~~~

This is a **hypothetical scenario**, not real production telemetry. From this timeline, you can hypothesize that query workload is the **primary trigger**, while rule lateness and scrape slowness are **contention side effects**. You must still correlate with deploy logs, traffic changes, and actual telemetry before confirming.

### 7.3. When Multiple Changes Happen Together

If at exactly 09:30 an exporter was rolled out, 50 recording rules were added, and a new dashboard was enabled, **isolate the changes into controlled experiments**:

1. Compare sample count/target and series count before vs. after rollout.
2. Compare new rule groups against group durations and missed iterations.
3. Compare active queries/API request rate and Grafana Query Inspector.
4. Compare disk/WAL/I/O and memory before vs. after.
5. Disable or canary **one change in a lab or safe environment**, rather than changing three variables at once in production.

The goal is to isolate root cause and trade-offs; "CPU dropped after deleting the dashboard" does not prove the exporter has safe cardinality.

## 8. A PromQL Panel Set Observing All Four Load Types

A Prometheus **performance dashboard** should place these signal groups side by side rather than showing only a CPU/RAM chart. The examples below assume Prometheus **scrapes itself** under job `prometheus`:

~~~yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

### 8.1. Scrape Group

~~~promql
# Count of targets currently UP, grouped by job.
sum by (job) (up)

# Count of targets failing scrape while still managed by discovery.
# == bool produces 1 for DOWN, 0 for UP.
sum by (job) (up == bool 0)

# 10 longest scrape durations.
topk(10, scrape_duration_seconds)

# Total samples from targets after relabeling in the last scrape.
sum by (job) (scrape_samples_post_metric_relabeling)

# Difference in samples before and after metric relabeling.
sum by (job) (
  scrape_samples_scraped - scrape_samples_post_metric_relabeling
)
~~~

`sum(scrape_samples_post_metric_relabeling)` is the **sample count of the most recent scrapes**, not an exact "ingested samples/second" if jobs have different intervals. A 5s job requires a different time weighting than a 60s job; to measure **actual overall TSDB append rate**, use the Head self-metric.

### 8.2. Ingestion Group

~~~promql
prometheus_tsdb_head_series

prometheus_tsdb_head_chunks

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Plot **samples/s rate** and **Head series count** on separate panels/units. When one increases while the other stays flat, that signal helps distinguish more samples/series from series churn.

### 8.3. Rule Evaluation Group

~~~promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds

rate(prometheus_rule_group_iterations_missed_total[5m])

rate(prometheus_rule_evaluation_failures_total[5m])
~~~

Include actual group name and file labels in the legend; a dashboard that only plots total failures can hide one badly failing group among many. A high duration/interval ratio is not 90% CPU, but a **warning of risk of missing scheduled evaluations**.

### 8.4. Query Group

~~~promql
prometheus_engine_queries

prometheus_engine_query_duration_seconds

rate(prometheus_http_requests_total[5m])
~~~

For `prometheus_engine_query_duration_seconds`, many versions expose **phase/slice** labels and Summary type; inspect raw metrics and proper aggregation rules before relying on server-exported quantiles. For the HTTP API, identify the `handler` values for `query` and `query_range` in your specific version to break down load sources; do not guess a handler filter and interpret an empty result as zero queries.

### 8.5. CPU, RAM, Filesystem, and Logs as Cross-Cutting Signals

~~~promql
# Process CPU in core-seconds/second, commonly interpreted as cores used.
rate(process_cpu_seconds_total{job="prometheus"}[5m])

# Resident memory of the process, bytes.
process_resident_memory_bytes{job="prometheus"}

# Time since process startup (seconds).
time() - process_start_time_seconds{job="prometheus"}
~~~

For host/volume:

- Use node exporter or infrastructure telemetry to measure free disk space, disk write latency, and read-only errors.
- Check logs for scrape timeouts, WAL replay, TSDB compaction, rule evaluation failures, and query errors.
- Compare dashboards before and after deploys over the same time range.
- Check Grafana Query Inspector to get **PromQL after variable interpolation**.
- Monitor **completeness of the telemetry itself**; if Prometheus dies completely, it will stop evaluating its own alerts.

### 8.6. Units and Common Statistical Pitfalls

| Expression | Correct unit | Common mistake |
| --- | --- | --- |
| `scrape_duration_seconds` | Seconds/scrape | Calling it business request latency |
| `scrape_samples_scraped` | Samples/last scrape | Calling it samples/second |
| `rate(tsdb_appended_total[5m])` | Samples/second | Calling it time series count |
| `prometheus_tsdb_head_series` | Series | Calling it target count |
| `rule_group_last_duration_seconds` | Seconds/evaluation | Calling it CPU% |
| `prometheus_engine_queries` | Active queries count | Calling it query requests/s |
| `rate(process_cpu_seconds_total[5m])` | Equivalent CPU cores | Multiplying by 100 and calling it % of a multi-core machine without specifying |
| `process_resident_memory_bytes` | Resident RAM bytes | Calling it total TSDB size on disk |

## 9. Optimization Levers and Real Impact

### 9.1. Optimizing Scraping

| Action | Reduces | Possible trade-off |
| --- | --- | --- |
| Drop unneeded targets via discovery/target relabeling | Network, parsing, ingestion | Loss of coverage if misconfigured |
| Selectively increase scrape interval | Scrapes/s, samples/s, disk | Loss of resolution; `rate` needs longer W |
| Reduce metric families at exporter | Payload, parsing, TSDB | Loss of debug dimensions if wrong metrics dropped |
| Drop rarely used series via metric relabeling | Post-filter ingestion/storage | Does not remove initial exporter/network/parse cost |
| Trim histogram buckets sensibly | Series count and payload | Percentile/SLI precision at thresholds |
| Keep sensible `scrape_timeout` | Detects slow targets, bounds scrape runs | Too low timeout causes false-negative scrapes |

If an objective is a **request-based latency SLO ≤300ms**, do not remove the `le="0.3"` bucket just to save a few series; it is essential SLI data. Never trade SLO measurement capability for a green CPU chart.

### 9.2. Optimizing Ingestion/TSDB

| Action | Reduces | What to verify |
| --- | --- | --- |
| Standardize bounded labels | Head cardinality/churn/index/WAL | Still covers service, route template, method, status class |
| Remove user ID/request ID/raw URL from labels | Series explosion and PII risk | Use traces/logs for per-request lookup |
| Drop metrics with no consumers | Ingestion, retention, remote write | Inventory dashboards/alerts/rules before dropping |
| Plan retention adjustments | Long-term blocks/disk | SLO windows, forensic history, backups |
| Optimize WAL/disk via proper infrastructure | I/O latency and recovery | Do not directly delete WAL/blocks |
| Split workload across multiple Prometheus/shards | Smaller per-instance ingest/Head | Operational overhead, rules, query federation/dedup |

Short retention reduces **long-term history**, yet **does not automatically fix Head series count for brand-new high-cardinality series**. If a source creates 1 million series in minutes, Head/WAL pressure hits before day- or week-level retention can help.

### 9.3. Optimizing Rule Evaluation

- Measure duration/interval for **each group** before changing anything.
- Isolate truly expensive rules; filter `job/service` scope precisely before aggregation.
- Use recording rules **deliberately** for expressions shared across many consumers.
- Trim unnecessary output labels (often using `sum by(service,environment)`).
- Increase evaluation interval for rules that do not need fast reaction, while assessing alert delay and recorded cadence.
- Avoid duplicating the same expensive expression across multiple rules when consistent recorded series can be reused.
- When renaming/refactoring a recording rule, plan migration around the fact that the new metric **has no automatic backfill history**.

### 9.4. Optimizing Query/API/Grafana

- Narrow `job/environment/service` and label selectors.
- Scope time range to investigation needs rather than defaulting every panel to 30 days.
- Tune `step`/Max data points to avoid millions of unnecessary result points.
- Use `$__rate_interval` in **Grafana visualizations**, checking the assumed scrape interval.
- Avoid overly fast refreshes across many panels/viewers; consider caching/recording/appropriate backends.
- Choose recording rules for heavy repeated queries while preserving semantics and history requirements.
- For a 30-day SLO, aggregate the **numerator and denominator** of a request-based ratio rather than simply averaging 5-minute ratios.

### 9.5. Trade-offs of Optimizing Queries with Recording Rules

A repeated dashboard query:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

can be converted into a recording rule:

~~~yaml
groups:
  - name: dashboard-traffic
    interval: 30s
    rules:
      - record: service_env:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{environment="prod"}[5m])
          )
~~~

The updated dashboard only queries:

~~~promql
service_env:http_requests:rate5m
~~~

Pros: dashboard queries are lighter if output has few series and many consumers reuse it. Trade-offs: the rule evaluator still runs the expression every 30s, adds recorded samples, and **does not automatically provide historical data** prior to enabling. If a dashboard is opened only once a month, recording may **consume more resources regularly** than querying directly on demand.

## 10. Quantitative Synthesis Problem: Targets, Series, Rules, Dashboards

Assume a test cluster:

~~~text
120 targets
3,000 series/target
scrape interval = 20s
60 recording/alert rules, evaluated every 30s
8 Grafana dashboards; 20 panels per dashboard
5 users each have one dashboard open, refreshing every 10s
~~~

### 10.1. Scraping and Ingestion

~~~text
scrapes/s ≈ 120 / 20 = 6
samples/s before filtering ≈ 120 × 3,000 / 20 = 18,000
Nominal total series ≈ 120 × 3,000 = 360,000
~~~

This is only an estimate **if each target has 3,000 distinct series identities**. If relabeling drops 50% of samples, expected ingestion drops, while scrape network/parse remains. If many series continuously change labels, created-series rate can climb even at the same total sample count.

### 10.2. Rule Evaluation

~~~text
60 rules / 30s ≈ 2 rule evaluations/s
~~~

The number 2 is **insufficient to predict CPU**: one rule querying 30 days over millions of series can cost more than 60 simple rules. Measure group duration and query complexity, not just YAML rule counts.

### 10.3. Query Traffic

Assume 5 users, each viewing one 20-panel dashboard with one query per panel and 10s refresh:

~~~text
queries/s ≈ 5 × 20 / 10 = 10
~~~

If each `query_range` evaluates 2,000 timestamps over 100 series, total **theoretical output samples per refresh** can be huge. Yet output count does not capture all query CPU; joins, regexes, histogram buckets, and raw scans all generate internal cost.

### 10.4. Choosing Changes Based on Measurements

| If you observe... | Try first | Verify after change |
| --- | --- | --- |
| High sample count and ingest disk pressure | Drop unneeded metrics, trim label cardinality, or raise S on insensitive jobs | Samples/s, Head series, `up`, query fidelity |
| Spike in new Head series after deploy | Fix dynamic labels in instrumentation | Created rate, Head RAM, churn, queries needing labels |
| Group evaluation duration near interval | Optimize rule expression/aggregation or cadence | Missed iterations, rule duration, alert timing |
| CPU rises only when 30d dashboard is open | Reduce query range, increase step, narrow scope | Query duration, active queries, CPU, panel output |
| Block compaction fails due to full disk | Storage capacity/recovery plan | Free disk, compaction logs, retention, backups |

**Do not reduce scrape frequency of SLO-critical metrics without checking the impact on histogram buckets, `rate()`, latency, and temporal accuracy.**

## 11. Lab: Separating Scrape, Ingestion, Rule Evaluation, and Query Load

### 11.1. Experiment Design

The Docker Compose lab creates:

- **`demo-fast`:** Python exporter exposing 250 Gauge series plus a Counter; Prometheus scrapes every **5 seconds**.
- **`demo-slow`:** Python exporter exposing **the exact same Gauge series count**, but Prometheus scrapes every **30 seconds**.
- **Prometheus:** scrapes both exporters and itself; writes data to a named volume; runs two rule groups.
- **Fast rule group:** evaluates every **15 seconds**, recording 2-minute job-level RPS.
- **Slow rule group:** evaluates every **60 seconds**, recording the sum of `demo_queue_depth` by job.
- **Query workload:** executes a few PromQL/HTTP API queries at different `step` values to compare query-side cost **without generating flood load**.

The goal is not an absolute CPU/disk benchmark across machines. The lab uses bounded series counts, does not require generating a million labels, and sends no traffic to the Internet aside from pulling images/packages at startup.

### 11.2. Expected Synthetic Numbers

The **fast** exporter adds 25 request events per 5-second tick; the **slow** exporter adds 50 events per 5-second tick:

| Profile | Status 200/tick | Status 500/tick | Total/tick | Expected RPS |
| --- | ---: | ---: | ---: | ---: |
| fast | 24 | 1 | 25 | **5 RPS** |
| slow | 48 | 2 | 50 | **10 RPS** |
| **Total** | 72 | 3 | 75 | **15 RPS** |

Total request error ratio:

\[
\frac{3}{75}=0.04=4\%.
\]

Important: **both exporters update their Counters every 5 seconds**, yet Prometheus **scrapes them on different cadences**. Therefore, even though samples/scrape from both targets are similar, the fast target generates far more **scraped samples per minute**.

If each exporter has 250 stable `demo_queue_depth` series:

\[
\text{fast Gauge samples/min}\approx250\times\frac{60}{5}=3{,}000,
\]

\[
\text{slow Gauge samples/min}\approx250\times\frac{60}{30}=500.
\]

That is roughly a **6× difference**, before counting Counters, Python/process runtime metrics, Prometheus self-scrapes, and recorded samples. The exact same metric family can produce **far more ingestion load solely due to a shorter scrape interval**.

### 11.3. File `app.py`: Bounded-Cardinality Exporter

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "fast")
SERIES_COUNT = int(os.getenv("SERIES_COUNT", "250"))

if PROFILE not in ("fast", "slow"):
    raise ValueError("PROFILE must be fast or slow")
if not 1 <= SERIES_COUNT <= 2000:
    raise ValueError("For this lab, SERIES_COUNT must be in [1, 2000]")

EVENTS_PER_TICK = {
    "fast": {"200": 24, "500": 1},
    "slow": {"200": 48, "500": 2},
}

requests = Counter(
    "demo_requests",
    "Synthetic request events; not real business requests.",
    ["status"],
)
queue_depth = Gauge(
    "demo_queue_depth",
    "Synthetic gauge with bounded shard label cardinality.",
    ["shard"],
)
tick_number = Gauge(
    "demo_tick_number",
    "Synthetic tick index since exporter process start.",
)

# Initialize a bounded set of shard labels; DO NOT create labels per request ID.
shards = [
    queue_depth.labels(shard=f"s{i:04d}")
    for i in range(SERIES_COUNT)
]
ok = requests.labels(status="200")
errors = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")

tick = 0
while True:
    tick += 1
    ok.inc(EVENTS_PER_TICK[PROFILE]["200"])
    errors.inc(EVENTS_PER_TICK[PROFILE]["500"])
    for i, shard in enumerate(shards):
        shard.set((tick + i) % 17)
    tick_number.set(tick)
    time.sleep(5)
~~~

Explanation:

- `demo_requests_total{status="200|500"}` is a Counter, resetting if the Python process restarts.
- `demo_queue_depth{shard="s0000" ...}` consists of 250 Gauge series per exporter, updated every 5s.
- `demo_tick_number` shows whether the exporter loop is advancing.
- `shard` is a **bounded**, stable set of values. Do not replace it with a random `request_id`, as the lab does not need to simulate a dangerous cardinality incident.
- `SERIES_COUNT` is capped at 2,000 in code to prevent accidentally running with millions of series.

### 11.4. File `rules.yml`: Two Rule Groups with Different Cadences

~~~yaml
groups:
  - name: demo-fast-rule-group
    interval: 15s
    rules:
      - record: job:demo_requests:rate2m
        expr: |
          sum by (job) (
            rate(demo_requests_total{
              job=~"demo-fast|demo-slow"
            }[2m])
          )

  - name: demo-slow-rule-group
    interval: 1m
    rules:
      - record: job:demo_queue_depth:sum
        expr: |
          sum by (job) (
            demo_queue_depth{
              job=~"demo-fast|demo-slow"
            }
          )
~~~

The two groups have both different query costs (Counter rate vs. sum of 250 Gauge series/job) and different cadences. The objective is to observe **when recorded samples appear** and group durations; do not claim the 15s group always uses more CPU than the 1m group when their expressions differ in complexity.

The `rate(...[2m])` rule is chosen because `demo-slow` is only scraped every 30s; too short a window like `[30s]` might not contain two samples.

### 11.5. File `prometheus.yml`: Two Scrape Intervals on the Same Server

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-fast
    scrape_interval: 5s
    scrape_timeout: 4s
    static_configs:
      - targets: ["api-fast:8000"]
        labels:
          service: demo
          environment: lab

  - job_name: demo-slow
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["api-slow:8000"]
        labels:
          service: demo
          environment: lab
~~~

`scrape_timeout` is smaller than `scrape_interval` on every job. Prometheus scrapes itself at the default 15s cadence, and the two exporters at 5s and 30s. Do not assume `global.evaluation_interval=30s` makes both rule groups evaluate every 30s: both groups **override `interval`** to 15s and 1m.

### 11.6. File `compose.yaml`

~~~yaml
services:
  api-fast:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: fast
      SERIES_COUNT: "250"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-slow:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: slow
      SERIES_COUNT: "250"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-fast
      - api-slow

volumes:
  prometheus-data:
~~~

**Lab safety:** Prometheus port binds only to `127.0.0.1` on the host, and exporters are not published directly. The lab uses `latest`, installs packages at startup, and sets a 6h retention for brevity; in production, pin images/dependencies, protect the HTTP API with network/TLS/auth, plan disk headroom, and size retention to investigation/SLO needs.

### 11.7. Startup and Syntax Validation

In a **separate lab directory** containing the four files above:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-fast
docker compose logs --tail=40 api-slow
docker compose logs --tail=40 prometheus

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/rules
http://127.0.0.1:9090/graph
~~~

Verify both `demo-fast` and `demo-slow` are `UP`, along with the Prometheus self-target. Initially the exporters may still be installing packages, causing a temporary `up=0`; check logs to distinguish startup from a persistent scrape failure.

### 11.8. Step A — Scrape Load

In the Prometheus Table view:

~~~promql
up{job=~"demo-fast|demo-slow"}

scrape_duration_seconds{job=~"demo-fast|demo-slow"}

scrape_samples_scraped{job=~"demo-fast|demo-slow"}

scrape_samples_post_metric_relabeling{
  job=~"demo-fast|demo-slow"
}
~~~

Key expectations:

- `scrape_samples_scraped` for both exporters is **nearly equal**, since both share `SERIES_COUNT=250` and the same Python client instrumentation (differing only in Counter values).
- `scrape_duration_seconds` may differ slightly due to scheduling, but will not be 6× larger.
- **Scrapes per minute** differ clearly: fast has ~12 scrapes/min, slow has ~2 scrapes/min.
- Our estimate for `Gauge samples/min` from `demo_queue_depth` alone is 3,000 vs. 500 as calculated in section 11.2.

Do not take `sum(scrape_samples_scraped)` across both targets and call it samples/s; the jobs have different cadences, so you must multiply by each job's scrape frequency if you want to **estimate per-target throughput**.

### 11.9. Step B — Ingestion Load

~~~promql
# Series count in Head, including self-metrics and recorded output.
prometheus_tsdb_head_series

# Samples actually appended/second in TSDB.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# New series created/second.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Total append rate includes `demo_queue_depth` from both exporters, Counters, Python/process metrics, Prometheus self-metrics, and recorded samples; **do not expect it to equal exactly `(3000+500)/60 ≈ 58.33 samples/s`**.

The 500 Gauge series (250 × 2) alone push Head series above 500 because of other metric families. The exercise asks you to distinguish **Head series** from **sample append rate**, not measure absolute CPU across machines.

### 11.10. Step C — Rule Evaluation and Recorded Cadence

~~~promql
# Check fast rule output.
job:demo_requests:rate2m

# Check slow rule output.
job:demo_queue_depth:sum

# Check group timing.
prometheus_rule_group_last_duration_seconds

# If available, compare against evaluation interval.
prometheus_rule_group_interval_seconds

# Check missed iterations/failures.
rate(prometheus_rule_group_iterations_missed_total[5m])
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

Expected RPS from the application, using the raw Counter query:

~~~promql
sum by (job) (
  rate(demo_requests_total{
    job=~"demo-fast|demo-slow"
  }[2m])
)
~~~

Average results close to:

~~~text
{job="demo-fast"}  ≈ 5 requests/s
{job="demo-slow"}  ≈ 10 requests/s
~~~

Compare with the recorded `job:demo_requests:rate2m`; values may differ slightly due to timescale, tick/scrape jitter, and evaluation order, yet the contract is the same. The fast rule group writes a metric every 15s and the slow group every 60s **when `expr` returns results**; this does not cause `demo-slow` to suddenly be scraped every 60s.

To inspect recorded sample density over 5 minutes:

~~~promql
count_over_time(job:demo_requests:rate2m[5m])

count_over_time(job:demo_queue_depth:sum[5m])
~~~

In steady state with sufficient history, the 15s group has ~20 samples per 5 minutes per series, and the 60s group has ~5; exact counts depend on boundaries and evaluation timing. `count_over_time` counts **samples**, not requests.

### 11.11. Step D — Query Engine: Small Step vs. Large Step

In Prometheus Graph, try querying:

~~~promql
sum by (job) (
  rate(demo_requests_total{
    job=~"demo-fast|demo-slow"
  }[2m])
)
~~~

In Grafana (if you have Grafana connected to the lab Prometheus) or via the HTTP API, compare two range queries with **identical start/end/expr** but different `step`. The example below runs in **Bash on Linux/macOS/WSL**, not PowerShell:

~~~bash
END="$(date -u +%s)"
START="$((END - 900))"

# 15-minute query, 5s step.
curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=5s'

# Same query/range, 60s step.
curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=60s'
~~~

If the 15-minute range has complete data:

~~~text
step=5s:  900 / 5 + 1 = 181 timestamps per series
step=60s: 900 / 60 + 1 = 16 timestamps per series
~~~

Both queries return nearly identical RPS values because the synthetic Counters advance steadily, yet the point counts differ by **more than 11×**. Do not infer from point count that query CPU must differ by exactly 11×: the TSDB engine has caching/chunk reuse and fixed overhead.

**Do not run stress loops firing thousands of concurrent queries.** The lab is for comparing a few controlled requests, not DoSing Prometheus or a shared machine.

### 11.12. Step E — Trying an Overly Short Rate Window

~~~promql
# With demo-slow scraped every 30s, a 10s window usually lacks two samples.
rate(demo_requests_total{job="demo-slow"}[10s])

# A 2-minute window has a better chance of having enough samples.
rate(demo_requests_total{job="demo-slow"}[2m])
~~~

Do not conclude the slow exporter has 0 RPS when `[10s]` returns empty. Its Counter is still incrementing per tick; the issue is that **Prometheus has not collected enough samples within the function window**.

This is the trade-off of reducing scrape load via longer scrape cadences: **resolution and short-window rate calculation change**.

### 11.13. Step F — Testing Bounded Cardinality Increase

In an **isolated lab**, you can change `SERIES_COUNT` of **api-fast** from `250` to `500` in `compose.yaml` and recreate just that service:

~~~bash
docker compose up -d --force-recreate api-fast
~~~

Observe:

~~~promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

scrape_samples_scraped{job="demo-fast"}

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Creating 250 new series for the fast target increases fast's sample count/scrape by roughly 250; sample append/s also rises by roughly `250/5=50 samples/s` (excluding other metrics). **Head series count can retain old series/metadata for a while**, so do not expect it to shift by exactly 250 instantaneously after a restart.

This is a **bounded cardinality** experiment and does not require creating unbounded labels. Restore `SERIES_COUNT=250` and recreate when finished; in production, changing instrumentation/label schemas requires reviewing impacts on queries, alerting, and TSDB.

### 11.14. Safely Cleaning Up the Lab

~~~bash
docker compose down
~~~

By default, `docker compose down` **does not delete** the named volume `prometheus-data`. Subsequent runs may still retain samples from earlier experiments within the 6h retention. Do not delete the volume unless you are sure it only holds disposable lab data; never apply destructive volume deletions to a production TSDB.

## 12. Interpreting Lab Results: Diagnosing Each Cost Type Correctly

| Experiment | Changing quantity | Quantity expected to remain unchanged by mechanism | Conclusion |
| --- | --- | --- | --- |
| Fast scrape 5s, slow scrape 30s | Scrapes/min and samples appended/min | Counter increments every 5s tick in exporter | Scrape cadence differs from app event cadence |
| Increasing fast `SERIES_COUNT` | Sample count/scrape, Head series/ingest | `scrape_interval` stays 5s | Higher cardinality makes ingestion heavier |
| Rule group 15s vs. 60s | Evaluation frequency/recorded cadence | Scrape schedule of both jobs | Rules have an independent clock |
| `query_range` step 5s vs. 60s | Query evaluation points/response size | Raw samples already scraped into TSDB | Query load is separate and creates no raw samples |
| `rate(slow[10s])` empty, `rate(slow[2m])` populated | Whether W contains enough data | Counter source is still running | No data does not mean RPS=0 |

### 12.1. When Might an Experiment Not Yield Expected Results?

- **Targets DOWN:** check container logs, networking, and `/targets` first before interpreting rule/query performance.
- **Insufficient observation time:** `rate[2m]` can produce results with under two minutes of data if at least two samples exist, but for stable comparisons wait until the window spans multiple scrapes.
- **Recorded metric lacks prehistory:** a new rule only starts recording from the time it is enabled; it does not backfill history.
- **Imprecise timing:** `scrape_interval` and exporter ticks are not phase-aligned; `rate()` uses interpolation/extrapolation.
- **Different self-metric versions:** if a Head/rules/engine metric is missing, check `/metrics` instead of forcing zero.
- **Resource-constrained machine:** Docker, package installation, or OS scheduling can introduce noise that skews benchmarks; this lab tests functional behavior and the relationships among the four workloads.

### 12.2. What Results Do NOT Prove What?

Some faulty inferences:

- `up=1` **does not** prove the query engine is fast or the business API is healthy.
- `scrape_samples_scraped=250` **does not** prove the TSDB only has 250 series.
- Decreasing `head_series` **does not** prove all business requests are still being measured.
- A recorded metric showing a value **does not** prove the rule group always evaluates on time.
- Fast-refreshing dashboards returning numbers **do not** prove CPU/IO have spare headroom.
- `query_range` with a large step returning few points **does not** prove short spikes never happened.
- A firing alert in Prometheus **does not** prove Alertmanager/receivers notified the on-call engineer.

## 13. Recording and Alerting Under Prometheus Load: Quality Boundaries

### 13.1. When Recording Rules Are Used to Reduce Query Load

A recording rule can replace a dashboard running an expensive query dozens of times per minute. Yet the decision should rest on comparing:

\[
\text{cost of repeated consumer queries}
\quad\text{vs.}\quad
\text{cost of periodic rule evaluation + writing output}.
\]

For example, an expensive expression queried by 20 panels every 10s incurs **about 120 requests/minute** if each panel sends an independent query. If a recording rule evaluates every 30s, there are roughly **2 evaluations/minute** while consumers read the precomputed value. Still, that is a **comparison of execution counts**, not proof of an exact 60× CPU savings, because query caching, output size, internal evaluation, and reading recorded series all have different costs.

Do not create a recording rule just because an expression appears once in documentation. For rarely used expressions, periodic recording can increase total load rather than reduce it.

### 13.2. Recording Output Also Costs Ingestion

If a recording rule outputs 20,000 series every 30 seconds:

\[
\frac{20{,}000}{30}\approx667\ \text{samples/second}
\]

of new recorded samples, on top of exporter ingestion. If a rule group has many large expressions, they can pressure WAL/chunks/head. A rule keeping `instance,route,method,status,cluster` in its output can cost thousands of series, whereas a rule aggregating `by(service,environment)` creates only hundreds.

**However**, over-aggregating destroys drill-down capability. Design recording output around actual data consumers, not simply the smallest series count.

### 13.3. Alerting Rules Should Prioritize Stability

An alert:

~~~yaml
groups:
  - name: query-performance-alerts
    interval: 30s
    rules:
      - alert: PrometheusRuleGroupMissedIterations
        expr: |
          increase(
            prometheus_rule_group_iterations_missed_total[10m]
          ) > 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Prometheus rule group missed evaluation iterations"
          description: "Check group duration, query load, CPU, and TSDB disk"
~~~

is an example meant to **detect degraded rule evaluator progress**, not measure request-based availability of checkout. Thresholds and `for` durations should be reviewed against internal monitoring SLIs, actual volume, and false-positive rates. If this self-metric does not exist in the running version, the alert stays empty rather than erroring automatically; verify schema before deploying.

### 13.4. Scrape Duration Close to Timeout

~~~yaml
groups:
  - name: scrape-performance-alerts
    rules:
      - alert: PrometheusScrapeCloseToTimeout
        expr: |
          (
            scrape_duration_seconds{job="app-http"}
            /
            scrape_timeout_seconds{job="app-http"}
          ) > 0.8
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "A target scrape is slower than 80% of timeout"
~~~

This condition works when both `scrape_duration_seconds` and `scrape_timeout_seconds` have samples, label sets match, and timeout is non-zero. **Do not** interpret 0.8 as 80% CPU; it is the ratio of scrape duration to timeout.

### 13.5. Do Not Rely on Self-Alerting Instead of External Monitoring

If Prometheus itself OOMs, runs out of disk, or loses network, its alerting rules can stop evaluating. You need an independent source (another HA Prometheus, a heartbeat/dead-man's switch, or an external monitoring system) to detect **loss of observability**. Alertmanager routing/grouping/silences cannot fix a PromQL expression that Prometheus can no longer execute.

## 14. Real Performance Scenarios and Triage

### 14.1. An Exporter Has Many Metrics, Yet Head Does Not Grow Proportionally

After a release, `scrape_samples_scraped` rises from 2,000 to 10,000; `scrape_samples_post_metric_relabeling` stays 2,000. Scraper CPU and network can increase because Prometheus still reads and parses the 10,000-sample payload, while post-filter ingested samples stay nearly flat.

**Hypothesis:** too many metrics are generated at the exporter and dropped after scraping.

**Action:** inspect raw exposition; if those metrics serve no consumer, remove them **at instrumentation/exporter** to reduce network and parsing. Then verify you did not accidentally drop SLO or alert metrics.

### 14.2. Samples/s Stays Flat, RAM Rises After Deployment

`rate(tsdb_head_samples_appended_total)` is stable, yet `head_series` and `head_series_created_total` climb. The application may have added a `customer_id` label with constantly changing values.

**Hypothesis:** cardinality/churn, not just sample throughput.

**Action:** compare label schemas before and after deployment, identify the metric label set creating new series, and fix metric names/route templates at the source. Monitor RAM recovery and created-series rate; do not expect Head series to drop back immediately the moment labels are fixed.

### 14.3. A Rule Group Is Too Slow Despite Having Few Rules

There are only three recording rules, yet each executes:

~~~promql
topk(
  100,
  sum by (service, instance, route, method, status) (
    rate(http_requests_total{environment=~".*"}[1h])
  )
)
~~~

across millions of series. The expression can be expensive even with `topk(100)` in the output because **the engine must evaluate most of the series before selecting the top 100**.

**Action:** restrict environment/service, standardize labels, shorten the window if appropriate, and consider sensible pre-aggregation; measure rule duration and missed iterations afterward. `topk` does not stop the TSDB from reading all matching series just because the output has 100 elements.

### 14.4. A p95 Dashboard Has Thousands of Series and Is Too Slow

The expression:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, instance, route, method, status, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

can return a huge result at the instance/route/method/status level. If the dashboard's goal is **service-level p95**, a better expression may be:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

With classic histograms, you must **keep `le`** when aggregating before `histogram_quantile`. Never average `p95_by_instance` because quantiles do not combine linearly. Also keep bucket schemas consistent across instances.

### 14.5. Recording Metric Saves Queries but Lacks History

A new rule `service:http_requests:rate5m` was turned on today. A Grafana query for "Last 30 days" shows data only starting today. This is typically **expected recording behavior**, not the TSDB losing raw samples: rules only record from the day they start evaluating, with no automatic backfill.

**Action:** use raw queries for history before cutover (if still within retention), run v1/v2 in parallel, and plan consumer migration; avoid stitching two metrics with different semantics just to make a chart continuous.

### 14.6. TSDB Compaction Causes Periodic CPU Spikes

If CPU/disk spike cyclically while query traffic and samples/s stay mostly steady, suspect compaction. Check logs, relevant TSDB self-metrics, free disk, and I/O. Compaction needs temporary resources and can be affected by series/block counts.

**Action:** capacity planning, workload partitioning, disk throughput, and fixing cardinality at the source; **do not manually delete live WAL or block directories** to fix spikes.

## 15. Architecture When One Prometheus No Longer Has Enough Headroom

### 15.1. Scaling Up Is One Option, Not Every Solution

Adding CPU/RAM and faster disks can help when workloads are measured and demand is legitimate. However:

- More CPU does not fix a user ID label creating unbounded series.
- More RAM does not recover samples lost to slow/missing scrapes.
- Larger disks do not fix overly broad PromQL `query_range` queries.
- Increasing `query.max-concurrency` can worsen RAM/CPU contention.
- Increasing retention indefinitely can drive unsustainable query/storage costs.

Prioritize fixing **waste from metric schemas, scopes, and cadence** first, then size according to real benchmarks.

### 15.2. Federation, Sharding, and Remote Storage

A large architecture can split responsibilities:

- **Multiple Prometheus scrape shards:** each instance manages its own target subset and TSDB; reduces per-process Head/WAL pressure.
- **Federation/aggregation:** collects metrics at an aggregated tier, paying close attention to labels and ratio semantics.
- **Remote write and long-term store:** sends samples to another backend for long-term retention/querying; monitor queues, lag, failures, and cardinality.
- **Query layer:** serves broad/historical dashboards without piling every query onto local Prometheus ingesters.
- **HA Prometheus:** two independent replicas scrape the same targets for high availability, paired with proper query-tier deduplication; **never** have two processes write to the same local TSDB directory.

These are **architectural directions**, not advice that "turning on federation eliminates query load." Federation has its own query/ingest cost; remote storage brings network/queue/retention semantics; sharding adds operational work and requires clear target ownership and alert deduplication.

### 15.3. When Should You Make an Architectural Change?

After instrumentation and queries are optimized:

1. Measure peak samples/s, Head series, churn, CPU/RAM, WAL/disk, and query latency.
2. Measure rule evaluation health and alerting timeliness.
3. Simulate target count, retention, and query load growth in a representative environment.
4. Determine which load needs isolation: ingest isolation or query isolation?
5. Set SLOs for the monitoring platform itself (scrape coverage, query latency, rule evaluation completeness).
6. Choose a scaling strategy with rollback and monitoring for the long-term backend/HA setup.

A monitoring platform where dashboard queries cause missed alert evaluations is a sign that you need **workload isolation** or query-load limits, not blanket scrape-frequency reductions.

## 16. Runbook for Investigating Prometheus Overload

### 16.1. Triage Table

| Symptom | First layer to investigate | Verification query/action |
| --- | --- | --- |
| `up=0` on many targets | Scrape/network/exporter | Targets UI, `scrape_duration_seconds`, logs |
| Scrape duration near timeout | Scrape/endpoint size | Body size, sample count, exporter CPU, network |
| `scrape_samples_scraped` rises after deploy | Scrape source | Compare metric families/labels, post-relabel count |
| Post-relabel much lower than scraped | Active ingest filter | Check `metric_relabel` rules, expected coverage |
| TSDB append rate rises while Head series is flat | Sample throughput/cadence | Scrape intervals, exporter sample counts |
| Head series and created-series rate rise | Cardinality/churn | Label schema, raw URLs, IDs, pod churn |
| Sudden spike in WAL/disk I/O | Ingest/TSDB | Appends, compaction logs, free disk |
| Prometheus restarts very slowly | Head/WAL replay, disk | Startup logs, series churn, storage throughput |
| Rules miss iterations | Rule/query contention | Group duration/interval, engine queries, CPU |
| Alerts fire late | Rule evaluator or scrape | Evaluation cadence, `for`, freshness, missed runs |
| Grafana 30d query times out | Query range/step/cardinality | Inspector, query duration, max-samples |
| CPU spikes when many viewers open dashboards | Query traffic | Engine queries, API rate, refresh, step |
| Heavy p95 query | Overly granular histograms and labels | `_bucket` count, group-by, query scope |
| Recorded metric starts today | New rule lacks prehistory | `/rules`, deploy timestamp, raw history |
| Server disk full despite bounded retention | TSDB overhead and headroom | Filesystem, WAL/head chunks, compaction |
| OOM despite low sample rate | High cardinality or query working set | Head series/churn, active queries, pprof if permitted |
| Grafana No data despite `up=1` | Too-short W, wrong selector, staleness | Raw metric, `count_over_time`, Inspector |
| HTTP query errors while scrapes stay UP | Query engine/API layer | API error, timeout, concurrency, logs |

### 16.2. Ordered Investigation Procedure

1. **Identify timing and impact:** CPU, RAM, disk, scrape failures, query timeouts, alert delays; is it happening on one shard or system-wide?
2. **Confirm recent changes:** exporter rollouts, target discovery, rules, dashboards, retention, Grafana refreshes.
3. **Check scraping:** target count/`up`, duration and sample count by job, timeouts/limits, metric relabeling.
4. **Check ingestion:** Head series/chunks, samples appended/s, series created/s; look for high-cardinality labels.
5. **Check TSDB:** WAL/compaction logs, disk usage/free space, I/O latency; do not modify live data.
6. **Check rules:** `/rules`, group duration/interval, missed iterations/failures, expression scopes.
7. **Check queries:** active queries, Query Inspector, `query_range` API start/end/step, response size, client refresh.
8. **Separate effects:** a query surge can delay rules; network/storage faults can slow scrapes; maintain a timeline so cause and effect are not reversed.
9. **Test one controlled change:** slow the refresh of one canary dashboard or fix one metric family/recording rule rather than changing three things at once.
10. **Measure before/after over the same period:** CPU cores, RAM, Head series, samples/s, rule duration, and query latency; ensure SLI/scrape coverage did not silently drop.
11. **Prepare rollback:** if SLO metrics disappear, query semantics shift, or alerts are missed, restore the config matching the contract.
12. **Write a postmortem:** primary load source, secondary impacts, telemetry evidence, recurrence prevention, and owner.

### 16.3. Do Not Turn a Performance Incident into a Data-Loss Incident

Actions to **avoid** without an approved procedure:

- Deleting `wal/` or `chunks_head/` to free disk space.
- Disabling all alerting rules to save CPU without alternative monitoring.
- Dropping labels needed for SLOs or Alertmanager routing just to reduce series.
- Increasing `query.max-samples` indefinitely when Prometheus is near OOM.
- Stretching scrape intervals from 15s to 5m for all jobs while keeping `rate[1m]` unchanged.
- Stitching old and new recorded series with different meanings to report a single historical SLO.

The goal of recovery is **reducing the right load source while preserving observability reliability**, not merely lowering CPU on a dashboard.

## 17. Designing Quality Monitoring for Prometheus Itself

### 17.1. Four Internal Objective Categories

A metrics platform is only useful if **data is collected and queryable on time**. Therefore, beyond CPU/RAM, you can define operational objectives:

| Category | Suggested signal | What must be clearly defined |
| --- | --- | --- |
| **Scrape coverage** | Fraction of expected targets scraped successfully | Independent inventory, handling targets missing from discovery |
| **Ingestion health** | Samples appended, series churn, disk headroom, WAL/compaction errors | Whether critical targets have data, not just total sample rate |
| **Rule timeliness** | Fraction of evaluations completing on schedule or missed iterations | Priority groups, interval, evaluation window |
| **Query responsiveness** | Fraction of API queries finishing under latency threshold without timeout | Grouping query/query_range, clients, requested time range |

Do not treat `up=1` from **Prometheus scraping itself** as proof that all four categories are healthy. Prometheus can scrape its own self-metrics fine while 30-day `query_range` calls time out or a rule group misses iterations.

### 17.2. Inventory Is Required to Compute Coverage Accurately

Suppose 10 targets are expected, yet two targets **disappear from discovery**. Computing:

~~~promql
avg(up{job="checkout"})
~~~

can still return 1 if the remaining eight targets are all `up=1`. This average measures **the `up` series currently visible to the query**, unaware that two targets vanished. Measuring scrape coverage of expected targets requires an **independent inventory/expected count** or a source defining which instances must be present.

This is the difference between a performance measurement and a **completeness** measurement: total samples/s might drop because an important target was missed while CPU looks "better."

### 17.3. Query SLO and Error Budget

Suppose the platform sets a target of **99% of PromQL API requests** succeeding in under 2 seconds. That requires telemetry measuring:

- **Valid API requests** by endpoint/tenant type, excluding probes or out-of-scope workloads if policy defines so.
- **Good responses** with success status **and** duration ≤2s.
- **Time window** such as 30 days and measurement point (at Prometheus server, gateway, or client).
- **Telemetry completeness**, avoiding missing heavy queries right when the process OOMs.

Do not use a summary quantile `p95<2s` and conclude "99% of queries are faster than 2 seconds." For a request-based latency SLI, a histogram bucket at the 2s threshold or good/bad counters with **matching definitions and populations** are far more appropriate. Verify metric types and endpoint labels on the running Prometheus/Gateway version.

### 17.4. Prioritizing Responses

When the query SLO degrades while scrapes and rules remain healthy, optimize Grafana clients/limits first. When rule timeliness or scrape coverage degrades, severity can be higher due to lost data or **missed alerts**. If ingestion hits disk-full, prioritize preserving the TSDB, resolving capacity, and relying on alternate monitoring sources.

Incident procedures must state who owns the **Prometheus server**, who manages **Grafana dashboards**, who owns **exporters/metric schemas**, and who is authorized to change **Alertmanager routes**. One team should not silently drop another team's metrics without notifying dependent SLOs and alerts.

## 18. Self-Check Questions and Exercises

1. Name the four primary load sources in this lesson and one trigger for each.
2. Why can a new Grafana dashboard increase Prometheus CPU without changing the target count?
3. Draw the path of a sample from exporter to Head/WAL and persistent block.
4. Besides reading data, what other load does a recording rule generate?
5. Is an alerting rule evaluated in Prometheus or Alertmanager?
6. How do `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` differ?
7. Why doesn't metric relabeling automatically eliminate all exporter HTTP/network/parse costs?
8. To exclude a target from collection entirely, use target relabeling or metric relabeling?
9. 900 targets, each scraped every 15 seconds: roughly how many scrape requests/second?
10. If each target in question 9 exposes 2,000 samples, roughly how many samples/s before filtering?
11. If scrape interval increases from 15s to 60s, by what ratio does samples/s change when other conditions remain constant?
12. Why might `rate(counter[1m])` be empty after changing scrape interval to 60s?
13. How does Head load differ between 10,000 series every 15s and 1,000 series every 1s?
14. What does series churn mean? Why does a `request_id` label cause churn?
15. What unit does `prometheus_tsdb_head_series` have, and how does it differ from `rate(prometheus_tsdb_head_samples_appended_total[5m])`?
16. Can `scrape_samples_scraped` be used directly as samples/second when jobs have different intervals?
17. What role does the WAL play? Why shouldn't you manually delete the WAL to reduce I/O or disk usage?
18. Why won't cutting retention from 15 days to 3 days automatically cure an active Head series explosion?
19. Is `prometheus_rule_group_last_duration_seconds` a CPU percentage?
20. What risk is indicated by a group with an 8s duration and a 10s interval?
21. State the meaning of `prometheus_rule_group_iterations_missed_total`.
22. Why can 100 simple rules be lighter than one rule scanning millions of series?
23. Prometheus receives a `query_range` with a 1h range and 10s step: theoretically how many evaluation timestamps when boundary-aligned?
24. Why doesn't reducing query step alter raw scrape samples?
25. Distinguish `rate(counter[5m])` from query range `step=5m`.
26. With 30 panels × 10 viewers / 5s refresh, what is the theoretical query requests/second if each panel makes one request?
27. When a 30-day `query_range` hits the sample limit, what should you do before increasing `--query.max-samples`?
28. Why can `topk(100, expensive_expression)` still be very heavy even though output has at most 100 series?
29. When calculating service-level p95 for a classic histogram, why keep `le` in the aggregation?
30. Why can't you take `avg(p95_by_instance)` to get service-wide p95?
31. Does a dashboard showing `up=1` prove no targets were lost from discovery?
32. In what situation can using a recording rule **cost more resources** than running raw queries on demand?
33. Does adding a recording rule generate historical data before the day it was enabled?
34. Why must Grafana's `$__rate_interval` not be used in Prometheus alerting rules?
35. In the lab, why are the 250 `demo_queue_depth` series on fast scraped more often than the same 250 series on slow?
36. In the lab, what are the expected Gauge samples/min from fast and slow, excluding other metrics?
37. In the lab, what are the respective RPS values of the fast and slow exporters? What is the total error ratio?
38. If `rate(demo_requests_total{job="demo-slow"}[10s])` is empty, what should you check?
39. Which samples do the 15s and 60s rule groups affect?
40. For the same 15-minute `query_range`, how many evaluation timestamps do step 5s and step 60s produce?
41. Increasing fast's `SERIES_COUNT` from 250 to 500 changes samples/s by roughly how much from the 250 new Gauge series alone?
42. Why doesn't `head_series` necessarily drop immediately after fixing dynamic labels?
43. Name three metrics that help distinguish a query surge from an ingestion surge.
44. Why can't a Prometheus self-monitoring alert guarantee notification when the process itself dies?
45. When disk is full and WAL corruption occurs, what actions must you strictly avoid doing arbitrarily?
46. Outline a plan to investigate rising CPU right after adding a dashboard and a group of recording rules.

**Answer Key:**

- (1) Scrape scheduler, TSDB appender, rule evaluator, and query/API clients. (2) `query_range`/refreshes raise CPU even when ingestion is unchanged. (3) Discovery → scrape/parse → relabel → TSDB Head/WAL/chunks → block compaction.
- (4) Evaluation CPU and ingestion of recorded samples. (5) Prometheus; Alertmanager dispatches notifications. (6) Sample counts before and after metric relabeling.
- (7) The payload is still generated, transferred, and parsed. (8) Target relabeling. (9) `900/15=60` scrapes/s. (10) `900×2000/15=120,000` samples/s.
- (11) Roughly one-quarter. (12) W may lack two samples due to boundaries/jitter. (13) Similar sample rates (667 vs. 1,000/s), yet 10,000 series requires managing far more identities.
- (14) New series identities generated frequently; `request_id` is unbounded. (15) Series count vs. samples/s. (16) No; each job's cadence must be accounted for.
- (17) Head recovery log; deleting it risks data loss/corruption. (18) Retention affects historical blocks, not newly arriving Head series immediately.
- (19) No, it is the duration of a group evaluation. (20) Close to interval; prone to missed iterations under jitter/contention. (21) Number of times a group failed to run on schedule.
- (22) PromQL complexity/series count matters more than rule count. (23) `3600/10+1=361` when inclusive. (24) It only changes evaluation timestamps of the query output.
- (25) `[5m]` is the raw sample window for each rate calculation; `step` is the spacing between query evaluations. (26) `30×10/5=60` queries/s.
- (27) Narrow scope, range, step, series cardinality, or use proper pre-aggregation. (28) It must evaluate the inputs before picking the top items. (29) Classic histograms need `le` to distinguish bucket bounds.
- (30) Quantiles are non-linear. (31) No, `up` only knows about targets that currently have series. (32) When the expression is rarely queried while the rule runs continuously.
- (33) No. (34) Grafana interpolates it client-side; Prometheus rules need fixed W. (35) S=5s vs. S=30s.
- (36) Fast ≈3,000, slow ≈500 samples/minute. (37) Fast≈5, slow≈10, total≈15 RPS; error ratio=3/75=4%.
- (38) 30s scrape interval, `up`, sample counts, window W ≥ enough for two samples. (39) Create recorded samples on evaluation cadence; do not change raw scrape cadence.
- (40) Step 5s≈181, step 60s≈16 timestamps when inclusive. (41) Roughly `250/5=50` samples/s. (42) Head retains old series metadata/chunks until the appropriate lifecycle step.
- (43) Head append rate, Head series, active query count/query duration; compare against scrape sample count. (44) When the process stops, rules stop; external HA/heartbeat is needed.
- (45) Do not manually delete WAL/chunks_head/blocks or alter the live TSDB. (46) Build a timeline; check engine query activity, rule duration, Head append/series, scrape metrics; canary one change at a time and compare.

## 19. Prometheus Performance Operations Checklist

### 19.1. Before Changing Scraping

- [ ] Know expected targets, `up`, scrape duration, `scrape_timeout`, and sample count per job.
- [ ] Measure both `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling`.
- [ ] Understand that metric relabel drops do not eliminate prior network/parse costs.
- [ ] Identify which metrics are actually required by SLOs, recording/alerting rules, and Grafana.
- [ ] Increase scrape interval only on jobs that can tolerate lower resolution; adjust rate windows accordingly.
- [ ] Keep route templates, bounded label domains, and no PII/secrets in labels.

### 19.2. Before Modifying TSDB/Ingestion

- [ ] Have baselines for samples appended/s, Head series, created-series rate, and Head chunks.
- [ ] Distinguish throughput from series cardinality and churn.
- [ ] Know which metric families/labels are driving series explosions.
- [ ] Monitor WAL, compaction, free filesystem space, and disk I/O; maintain storage headroom.
- [ ] Never manually delete or edit managed WAL, `chunks_head`, or block files.
- [ ] Design retention for SLO/history requirements rather than slashing it arbitrarily to fix Head RAM.
- [ ] Maintain version-appropriate backup/snapshot and restore procedures before touching data.

### 19.3. Before Changing Recording/Alerting Rules

- [ ] Inspect rule group durations/intervals, missed iterations, and evaluation failures.
- [ ] Every PromQL expression has scope filters and output labels matching its contract.
- [ ] Counter `rate()` before `sum()`; classic histograms preserve `le` for quantiles.
- [ ] Evaluation interval fits scrape cadence and alert sensitivity.
- [ ] Added ingestion/storage cost of recorded metrics has been estimated.
- [ ] Plan dual-run/consumer migration if changing names/schemas/semantics; do not expect automatic backfill.
- [ ] Ensure alerts are not dropped under heavy Prometheus load; maintain appropriate external/HA monitoring.

### 19.4. Before Optimizing Grafana/Queries

- [ ] Confirm a query surge via active queries/API duration rather than looking only at CPU.
- [ ] Inspect Query Inspector: post-interpolation query, start/end, step, and response size.
- [ ] Distinguish query `step` from `rate[W]`; do not lower `step` to "scrape faster."
- [ ] Query scope uses proper `service/environment/job` filters and avoids broad regexes.
- [ ] Max data points, refresh interval, and dashboard time range stay within actual needs.
- [ ] Do not raise query concurrency/max-samples/timeout as the first optimization step.
- [ ] Use recording/pre-aggregation for multi-consumer workloads when benefits are measured.
- [ ] RPS, p95, and SLI dashboards have accurate units, labels, histogram schemas, and data coverage.
- [ ] No data, NaN, and stale metrics are not replaced with 0 in ways that hide incident signals.

### 19.5. After Every Change

- [ ] Compare baselines **before/after over the same time window and traffic profile**.
- [ ] Compare CPU/RAM, scrape success/duration, append rate, Head series, rule duration, and query latency.
- [ ] Ensure SLO-critical metrics were not lost and Alertmanager routing labels were not broken.
- [ ] Ensure dependent recorded metrics/alerts do not lack required historical data.
- [ ] Have an owner, change record, rollback plan, and fallback if the observability platform itself breaks.
- [ ] Adjust capacity from real measurements; never infer from a single metric.

## 20. Official References and Conclusion

Syntax, metric names, and engine limits can vary across **Prometheus and Grafana versions**. Verify these official sources before applying configurations or alerts in production:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_interval`, `scrape_timeout`, discovery, relabeling, and limits.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — metric design and avoiding unbounded labels.
- [Prometheus — Naming and labels](https://prometheus.io/docs/practices/naming/) — naming rules, units, and label schema stability.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, range selectors, step, and staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, histogram queries, and over-time functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregation, `topk`, and vector matching.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `query`, `query_range`, limits, and warnings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — group evaluation cadence, output samples, and limits.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for`, labels, notification inputs.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — Head, WAL, chunks, compaction, and retention.
- [Prometheus — Storage operational guidance](https://prometheus.io/docs/prometheus/latest/storage/#operational-aspects) — storage forecasting, retention, and TSDB efficiency.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — `query.max-samples`, `query.max-concurrency`, `query.timeout`, and version-specific flags.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — data source and query editor.
- [Grafana — Query Inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/) — PromQL, time range, step, response, and dashboard performance.

**Conclusion:** Prometheus performance must be analyzed across **four independent yet resource-competing loads**. **Scraping** consumes network/HTTP/parsing according to targets, metric volume, and cadence; **ingestion** consumes Head/WAL/chunks/disk according to samples/s, active series, and churn; **rule evaluation** consumes PromQL CPU by interval and complexity while recording rules add samples; **querying** consumes CPU/RAM/I/O by request volume, scope, window, time range, and step. Measure each layer, read timelines, run controlled experiments, and preserve complete SLO-critical telemetry. **A high CPU graph alone never points to the fix**; the right fix depends on exactly which stage is generating the load and what observability guarantees you must protect.
