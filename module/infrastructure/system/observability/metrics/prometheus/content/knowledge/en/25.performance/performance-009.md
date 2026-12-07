# Reading Query Logs and Measuring Before and After Optimization

## Lesson Objectives

In the **Performance** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, PromQL optimization should not begin with a vague "the dashboard feels slow" and end with "edited the query and it looks faster." You need to answer: **which query is consuming resources, where was it called from, which stage incurs the cost, does the change preserve metric meaning, and are the gains repeatable under equivalent conditions?**

Prometheus simultaneously scrapes time-series metrics and serves queries from Grafana, APIs, recording rules, and alerting rules. A query consuming excessive CPU, RAM, or samples can degrade other queries and even contend for resources with ingestion/TSDB. **Query logs**, **HTTP API statistics**, **query engine self-metrics**, and **Grafana Query inspector** enable evidence-based investigation.

This lesson walks through an experimental loop: **measure before → analyze → change one variable → measure after → verify correctness → decide**. After studying it, you will be able to:

1. Enable/disable `global.query_log_file` safely and confirm whether query logging is active.
2. Read JSONL query logs: `params`, `stats.timings`, `ts`, `httpRequest`, `ruleGroup`, and limits on attributing a specific caller.
3. Distinguish `evalTotalTime`, `execQueueTime`, `execTotalTime`, and `innerEvalTime` from end-to-end browser and Grafana latency.
4. Use `/api/v1/query` and `/api/v1/query_range` HTTP APIs with `stats=all`; interpret `totalQueryableSamples`, `samplesRead`, `seriesTouched`, and `peakSamples` when supported.
5. Recognize when **per-step** statistics or `query-cost` require dedicated feature flags rather than assuming every server provides them.
6. Design reproducible baselines holding backend, dataset, timestamps, step, lookback, labels, access rights, system load, and Instant/Range mode constant.
7. Measure latency across multiple runs using median/p95, sample counts, output series, timeouts, and resources instead of drawing conclusions from one run.
8. Verify **semantic equivalence** before and after, especially Counter resets, histogram buckets, vector matching, `NaN`/No data, and cardinality.
9. Optimize by filtering labels early, controlling `by`/`without`, keeping sensible `rate` windows, adjusting `step` deliberately, and evaluating recording rules.
10. Diagnose slowness originating in the query engine, admission queue, TSDB storage, remote read, Grafana, query fan-out, or response payload size.
11. Apply runbooks, API labs, and evidence tables to support production optimization decisions.

**Scope and safety:** exercises use read-only APIs and hypothetical data without altering files outside the lesson. Enabling the query log is a **live Prometheus configuration change** that can record internal labels, addresses/IPs, and queries, so require approval, file permissions, retention, and a disable/rotation plan before production use. Never treat illustrative benchmark numbers below as universal SLO thresholds.

## 1. Distinguishing "Slow Query" Across Four Separate Layers

A dashboard may take three seconds to render while the PromQL engine spent only 150 ms. The rest may go to queue waiting, network transfer, Grafana proxy/datasource overhead, JavaScript processing, transformations, or browser rendering.

```mermaid
flowchart LR
  A["User opens dashboard"] --> B["Grafana query + variables"]
  B --> C["Network / proxy / auth"]
  C --> D["Prometheus HTTP API"]
  D --> E["Query queue"]
  E --> F["PromQL planner + evaluator"]
  F --> G["TSDB index/chunks/remote read"]
  G --> F
  F --> H["Serialize response"]
  H --> I["Grafana DataFrame"]
  I --> J["Transformations + rendering"]
  J --> K["Result seen by user"]
```

A change that speeds up browser rendering does not necessarily make Prometheus read fewer samples; conversely, a query precomputed by a recording rule may render fast while shifting steady background work onto rule evaluation.

### 1.1. Five Questions to Lock Down Before Optimizing

| Question | Example concrete answer |
| --- | --- |
| Which query? | HTTP p95 by `cluster,service,route` in panel 17 |
| Where does it run? | Local Prometheus, Thanos/Mimir gateway, or remote backend |
| When does it run? | 24-hour range query, 30s step, dashboard refreshing every 30s |
| What is correct? | p95 seconds, preserving route templates, never merging across clusters |
| What defines slow? | API engine p95 > 1.2s, Grafana TTFB p95 > 2s, rising error rate |

Values in this table are **measurement contract examples**, not default SLOs. Determine whether a query belongs to **API/Grafana**, **recording rules**, or **alerting rules** before intervening.

### 1.2. Average Latency Differs from p95

A query running nine times at 100 ms and once at 5 seconds has an **average of 590 ms**, yet users never experience 590 ms: most see 100 ms, while the slow outlier stalls a dashboard or alert. Report median, p95/p99 when sample size permits, min/max, and error counts rather than average alone.

With fewer than a few dozen runs, percentiles are unstable. Never compute "p99" from 5 runs and treat it as an official SLO measurement.

### 1.3. Query Volume and Per-Query Cost Are Two Axes

```text
Query A: 2s/call × 1 time/day   → low request frequency
Query B: 80ms/call × 100 calls/s → heavier background pressure

Query C: 10k series over 1 minute → may be light
Query D: 10k series over 30 days → scans vast samples
```

Prioritization often depends on **frequency × per-query cost**, not simply the slowest single log line. The query log records individual executions; dashboard refreshes, variables, and rules drive execution frequency.

## 2. Enabling the Prometheus Query Log in a Controlled Way

Prometheus supports query logging since version 2.16.0. Per official documentation, it **logs every query executed by the engine** as JSON lines and can be toggled via config updates and reload.

### 2.1. Configuring `global.query_log_file`

Example YAML snippet:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_log_file: /var/log/prometheus/query.log
```

This is **only a fragment** to merge into your existing `prometheus.yml`, ensuring the Prometheus user has write permissions on the path. In containers/Kubernetes, mount a writable volume with explicit log rotation and retention. Avoid placing query logs on a shared filesystem near capacity with WAL/TSDB unless space is strictly controlled.

**Do not confuse** `global.query_log_file` with `scrape_failure_log_file` under scrape configs or `--log.level` on process logs. Query logging is a dedicated stream for query engine activity.

### 2.2. Pre-Reload Checklist

1. Confirm Prometheus version, rendered final config from Helm/Operator, and change owner.
2. Verify the target directory/path exists and Prometheus can write to it.
3. Ensure log storage has capacity, retention, rotation, and restricted read permissions.
4. Validate file syntax with `promtool check config` for your version/tooling.
5. With HA replicas, clarify **which replica** enables logging; never assume one instance reflects all cluster queries.
6. Time-box how long query logging stays active during production investigations.

### 2.3. Reloading Configuration

Per Prometheus docs, if started with `--web.enable-lifecycle`, reload via POST:

```bash
curl -X POST 'http://127.0.0.1:9090/-/reload'
```

**This mutates live runtime state and is not a default lab command to run against production.** Lifecycle endpoints must sit behind TLS/auth/proxy, never exposed publicly just for convenience. On Linux, use `SIGHUP` per operational procedures; Prometheus Operator/GitOps tools have their own reload flows. Never attempt to bypass access controls.

Disable query logging by **removing `query_log_file` and reloading**; do not merely delete the file while Prometheus still holds an open file descriptor.

### 2.4. Confirming Logging Is Actually Active

Two self-metrics explicitly documented for query logging:

```promql
prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

- `prometheus_engine_query_log_enabled == 1`: query logging is enabled on that Prometheus instance.
- `query_log_failures_total`: Counter of failed log writes; `increase(...) > 0` requires inspecting permissions, disk space, or log rotation.
- If self-metrics are missing, Prometheus may not scrape itself or that version/backend does not expose them; **No data does not mean 0 errors**.

In a lab, run a quick `up` query and inspect the new log line; if missing, verify permissions, reload status, and target server address rather than only checking flags.

### 2.5. Rotation: Prometheus Does Not Rotate Query Logs Automatically

Official docs confirm **Prometheus does not rotate its query log**. Use external tools like `logrotate` or a log shipper and **reload/reopen the file safely**.

Reference `logrotate` template for Linux:

```text
/var/log/prometheus/query.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
    postrotate
        # Reopen via the reload mechanism approved by operations.
        # Do not signal every Prometheus process sharing the same binary name.
    endscript
}
```

**This template is incomplete for blind deployment**: replace the `postrotate` hook with the exact instance-safe reopen command. Documentation examples often show `killall -HUP prometheus`, which on multi-process hosts can hit unintended instances; avoid running that verbatim in multi-tenant hosts.

**`copytruncate` risk:** can drop or interleave partial lines between copy and truncate; prefer rotate + reopen per system runbook.

### 2.6. Protecting Data Inside Query Logs

Query text can contain:
- Service names, clusters, namespaces, tenants, hostnames, and internal IP addresses.
- User IDs or business paths accidentally baked into metric labels by flawed instrumentation.
- Sensitive attributes inadvertently included in selectors.
- Direct TCP client IPs; behind a reverse proxy, this is typically the proxy's IP.

Therefore:
- Restrict read access to authorized investigators with minimal retention.
- Enforce size caps, rotation, and cleanup so Prometheus volumes never fill up.
- Never paste raw query logs into public tickets or open channels.
- Scrub sensitive identifiers when sharing benchmarks, keeping query shape while hiding tenants/IPs/secrets.
- Never put `request_id`/`user_id` into metric labels just to trace queries; that also creates cardinality hazards.

## 3. Reading a Query Log Entry: JSONL and Query Origins

Prometheus writes **one JSON object per line per query**; entries are single-line JSONL, not pretty-printed across multiple lines as shown in examples for readability.

### 3.1. Range Query from HTTP API

One line pretty-printed for clarity:

```json
{
  "params": {
    "query": "sum by (service) (rate(http_requests_total[5m]))",
    "start": "2026-12-05T00:00:00Z",
    "end": "2026-12-05T01:00:00Z",
    "step": 30
  },
  "stats": {
    "timings": {
      "evalTotalTime": 0.42,
      "execQueueTime": 0.03,
      "execTotalTime": 0.46,
      "innerEvalTime": 0.36,
      "queryPreparationTime": 0.05,
      "resultSortTime": 0.01
    }
  },
  "httpRequest": {
    "clientIP": "192.0.2.10",
    "method": "GET",
    "path": "/api/v1/query_range"
  },
  "ts": "2026-12-05T01:00:02Z"
}
```

**This is a synthetic field example**, not real output. `stats.timings` values are in **seconds** and must not simply be summed together because phases can overlap or nest; illustrative numbers are not an exact additive trace.

| Field | Interpretation |
| --- | --- |
| `params.query` | PromQL expression evaluated by engine |
| `params.start/end` | Range query evaluation window |
| `params.step` | Spacing between evaluation timestamps; 30 seconds in this example |
| `stats.timings.evalTotalTime` | Expression evaluation duration (seconds) |
| `stats.timings.execQueueTime` | Time spent waiting in the query execution queue (seconds) |
| `stats.timings.execTotalTime` | Total execution time measured within engine scope (seconds) |
| `stats.timings.queryPreparationTime` | Expression/query preparation duration |
| `stats.timings.innerEvalTime` | Separately measured inner evaluator execution portion |
| `stats.timings.resultSortTime` | Result sorting phase where applicable |
| `ts` | Timestamp when **the query finished**, not sample timestamps |
| `httpRequest` | HTTP caller metadata if query arrived over HTTP |
| `ruleGroup` | File/group metadata if query came from a recording/alerting rule |

**Important:** not every field appears on every line, and fields can evolve across versions. Instant queries lack `start/end/step`; `ruleGroup` appears only for rules. Parse fields optionally rather than filling missing fields with 0.

### 3.2. `httpRequest.clientIP` Is the Network IP Seen by Prometheus

Per Prometheus docs, `clientIP` **does not automatically parse `X-Forwarded-For`**. When Grafana sits behind a proxy or ingress, you often see the proxy's IP rather than the end user's browser.

**Never infer individual identity from one IP** or assume all queries sharing a `clientIP` belong to one dashboard. Where authorized, correlate reverse-proxy/Grafana access logs using timestamps, paths, request IDs, or trace IDs under privacy policies.

### 3.3. `ruleGroup` Indicates Rules, Not Browsers

A rule-triggered log line may contain:

```json
{
  "ruleGroup": {
    "file": "/etc/prometheus/rules/checkout.yml",
    "name": "checkout-recording"
  }
}
```

Seeing `ruleGroup` tells you the evaluation came from a specific rule group, helping track down expensive **recording or alerting rules**. If editing Grafana panels fails to lower queries under `ruleGroup`, the load is background rule evaluation rather than panel traffic.

Compare rule group `interval` and rule count against query frequency. A recording rule running every 15s generates steady load unlike an ad-hoc API query run a few times a day.

### 3.4. Distinguishing `ts` from Evaluation Timestamps

`ts` is **when the query completed**. In a Range query with `start`/`end`, evaluation steps fall across that span—not at `ts`. A dashboard viewing last week's incident run today records today's `ts`.

When comparing before and after, pin **evaluation time / start / end / step**, not just log lines with nearby `ts` values.

### 3.5. Query Log Is Not a Complete HTTP Access Log

The query log focuses on **PromQL engine queries**. It does not log every HTTP request hitting Prometheus and does not trace the whole browser → Grafana → proxy → Prometheus path.

A query served by a proxy or Thanos cache may never reach the local Prometheus engine. Absence from the query log **does not prove users aren't opening dashboards**; inspect the actual datasource and caching layers.

## 4. Triaging Slow Queries from JSON Logs

Reading logs should answer: **what repeats, how long does it take, where does it run, and which category is it?**

### 4.1. Observation Unit Is One Execution, Not One Panel

Logs can mix:
- HTTP Instant queries from Prometheus Expression browser.
- HTTP Range queries from Grafana.
- Recording rule evaluations (`ruleGroup` present).
- Alerting rule evaluations (`ruleGroup` present).
- API queries from internal tools.

To rank workload, group by **query shape + source + span/step**. Two identical query strings—one spanning 1 hour at 60s step and another spanning 30 days at 15s step—**are completely different workloads**.

### 4.2. Why Rank by `evalTotalTime` First?

`evalTotalTime` reflects **expression evaluation**. When a query has high queue wait yet low eval time, rewriting PromQL helps far less than cutting dashboard concurrency/fanout.

Example:

| Query | `evalTotalTime` | `execQueueTime` | Initial diagnosis |
| --- | ---: | ---: | --- |
| Q1 | 1.9s | 0.01s | The query itself is heavy |
| Q2 | 0.08s | 2.3s | Queue contention |
| Q3 | 0.03s | 0.00s | Engine fast; check network/Grafana if UI is slow |
| Q4 | 1.5s | 0.8s | Both heavy query and concurrent system load |

These are **illustrative examples**, not live measurements. `evalTotalTime`, `execQueueTime`, and other phases have distinct boundaries; never assume `execTotalTime = evalTotalTime + queueTime` holds identically across versions.

### 4.3. Parsing One Log Entry When Authorized to Read Logs

Synthetic JSONL line:

```json
{"params":{"query":"up","start":"2026-12-05T00:00:00Z","end":"2026-12-05T00:10:00Z","step":30},"stats":{"timings":{"evalTotalTime":0.015,"execQueueTime":0.001}},"httpRequest":{"clientIP":"192.0.2.10","method":"GET","path":"/api/v1/query_range"},"ts":"2026-12-05T00:10:01Z"}
```

Using `jq` on an **approved log copy**:

```bash
jq -c '{
  completed_at: .ts,
  source: (if .ruleGroup then "rule" elif .httpRequest then "http" else "unknown" end),
  path: .httpRequest.path,
  query: .params.query,
  start: .params.start,
  end: .params.end,
  step: .params.step,
  eval_s: .stats.timings.evalTotalTime,
  queue_s: .stats.timings.execQueueTime
}' query.log
```

This illustrates inspecting an existing file rather than creating/editing logs or running commands here. Before moving logs to another analysis environment, redact sensitive data and follow organizational rules.

### 4.4. Ranking via a Simple Pipeline

On a safely copied file with `jq` installed:

```bash
jq -r '
  select(.stats.timings.evalTotalTime != null)
  | [.stats.timings.evalTotalTime, .params.query, (.httpRequest.path // "rule")]
  | @tsv
' query.log | sort -nr | head -n 20
```

**Limitations:** this ranks by **single slowest execution**, ignoring frequency and differing time ranges on the same query text. `@tsv` separates columns yet query strings can contain newlines/tabs. For production log analysis, use a schema-aware parser grouping by time range, step, and normalized query, computing distributions across multiple runs.

### 4.5. Avoid Over-Normalizing PromQL When Grouping

`service="checkout"` and `service="payments"` share a *query shape* yet can differ wildly in cardinality, target count, and workload. Never replace every literal with a placeholder and assume both have identical latency.

Likewise, `sum by(service)(rate(http_requests_total[5m]))` can fly on a small tenant and crawl on a tenant with dynamic labels. Keep query identity, data scope, time range, and backend together for meaningful comparisons.

## 5. HTTP API Statistics: Measuring Cost Without Depending on Query Logs

When profiling a single query on an authorized environment, HTTP API `stats=all` avoids needing server-wide query logging.

### 5.1. Instant Query with `stats=all`

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'time=2026-12-05T00:00:00Z' \
  --data-urlencode 'stats=all'
```

- `query`: PromQL expression.
- `time`: pins the evaluation timestamp for reproducibility.
- `stats=all`: asks Prometheus to return query statistics.
- Response contains `status`, `data.resultType`, `data.result`, and `data.stats` where supported.
- Also inspect `warnings`/`infos` if returned so "faster because data was dropped" isn't misread as an improvement.

### 5.2. Range Query with `stats=all`

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T02:00:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Over 2 hours at 30s step, there are **241 evaluation timestamps** when aligned and inclusive (`120×60/30 + 1`). An Instant query at `end` evaluates **once**, so **never compare its latency directly against Range** and conclude Instant is "faster" when the dashboard needs historical trends.

### 5.3. Stats Fields You Must Understand Clearly

| Field | Measures | What NOT to infer |
| --- | --- | --- |
| `timings.evalTotalTime` | Engine expression evaluation duration, seconds | Not total panel load time |
| `timings.execQueueTime` | Execution slot wait time | Not TSDB read time |
| `samples.totalQueryableSamples` | Total **logical** source samples consumed across windows | Not returned samples or physical disk reads |
| `samples.samplesRead` | Samples actually read by evaluator (accounting for overlapping windows per rules) | Not disk IOPS |
| `samples.seriesTouched` | Series consumed summed across selectors | Not output series count; may recount across selectors |
| `samples.peakSamples` | Peak samples in memory during evaluation | Not exact RSS bytes |
| `data.result` | Returned values and labels | Fewer rows never prove faster or more accurate |

**Per current HTTP API docs**, `totalQueryableSamples` tracks logical consumption across windows (one sample can be recounted across steps in `rate[5m]`). `samplesRead` tracks new reads across overlapping windows with distinct rules for subqueries. `seriesTouched` can recount the same series across repeated selectors. Native histograms are weighted by memory size rather than 1:1 with floats.

**Never assume** every field exists across all versions/backends; inspect live `stats=all` responses. Avoid building parsers that read only `totalQueryableSamples` and ignore `samplesRead`, as they capture different concepts.

### 5.4. Per-Step Stats Require a Specific Feature Flag

Prometheus feature flag:

```text
--enable-feature=promql-per-step-stats
```

When enabled, `stats=all` can populate `totalQueryableSamplesPerStep` and `samplesReadPerStep`. If disabled or unsupported by the backend, those arrays stay absent. **Never enable a feature flag solely to obtain routine latency numbers.**

Before enabling any flag in production, verify docs for your exact version, compatibility, overhead, and deployment approval.

### 5.5. `query-cost` Estimation Is Conditional and Has Overhead

Current Prometheus versions include the `query-cost` feature flag and endpoints/parameters like `cost=true` or `/api/v1/query_cost`, which **only work when enabled and supported by the backend**.

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'cost=true'
```

When enabled, `cost` compares `estimated.seriesTouched`/`estimated.samplesRead` against actuals. Estimates are **approximations**, not hard upper bounds—they can overshoot or undershoot actuals, and estimating (index enumeration / chunk density sampling) still uses a concurrency slot inside the timeout.

**Never enable `query-cost` or raise query limits across the board as a default benchmarking step.** Verify version, requirements, and overhead first. When enabled, the API also supports per-request caps; these are **guardrails**, not speed optimizations.

## 6. Self-Metrics for the Query Engine, Queue, and HTTP API

Query logs record individual executions. Self-metrics reveal **server-wide trends**, showing whether A and B ran under differing background loads.

### 6.1. Metrics to Know

| Metric | Typical type | Interpretation |
| --- | --- | --- |
| `prometheus_engine_query_duration_seconds` | Summary with `slice` label | Phases: `inner_eval`, `prepare_time`, `queue_time`, `result_sort` |
| `prometheus_engine_queries` | Gauge | Queries currently executing or queued |
| `prometheus_engine_queries_concurrent_max` | Gauge | Concurrent query execution limit |
| `prometheus_engine_query_samples_total` | Counter | Logical samples consumed by query engine |
| `prometheus_engine_query_samples_read_total` | Counter where supported | Samples actually read by evaluator |
| `prometheus_http_request_duration_seconds` | Histogram | HTTP request handling duration |
| `prometheus_http_requests_total` | Counter | HTTP request counts by handler/status |
| `prometheus_http_response_size_bytes` | Histogram where supported | HTTP response sizes |
| `prometheus_rule_group_iterations_missed_total` | Counter | Rule group cycles skipped due to slow runs |

Exact names/labels vary across releases or Prometheus-compatible backends. Inspect `/metrics` and HELP/TYPE on the **running Prometheus** rather than blindly copying sample queries.

### 6.2. Queue Saturation vs. Evaluation Work

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max

prometheus_engine_queries
/
prometheus_engine_queries_concurrent_max
```

The final ratio divides queries **running or queued** by the concurrency cap; it can exceed 1 when queueing occurs. It is **not CPU%**. When queue wait is high while `inner_eval` is low, trimming concurrent dashboard/rule queries often helps more than micro-optimizing a small query.

**Never blindly raise `--query.max-concurrency` to clear queues**: that can spike CPU, RAM, and TSDB I/O and degrade the entire server.

### 6.3. Query Sample Read Rate vs. Ingestion Rate

```promql
rate(prometheus_engine_query_samples_total[5m])

rate(prometheus_tsdb_head_samples_appended_total[5m])
```

The first measures logical samples/second consumed by the **query engine**. The second measures samples/second **appended to the Head** (varying by version/labels). Never label both "samples per second" and compare them directly without specifying read vs. write.

### 6.4. Mean of an Engine Phase

```promql
rate(prometheus_engine_query_duration_seconds_sum{
  slice="inner_eval"
}[5m])
/
rate(prometheus_engine_query_duration_seconds_count{
  slice="inner_eval"
}[5m])
```

This is **mean seconds/event**, not p95. If the summary exposes quantiles:

```promql
prometheus_engine_query_duration_seconds{
  slice="inner_eval",quantile="0.9"
}
```

that reflects Summary quantiles per client implementation/horizon; **never average quantiles across multiple Prometheus replicas** to claim a global p90.

### 6.5. API Latency and Grafana Overhead

A query taking 200 ms in engine eval yet returning hundreds of thousands of samples can spend far longer on serialization, network, Grafana transforms, or browser rendering. Combine:
- HTTP request duration/size and error counter self-metrics.
- Query log `evalTotalTime` and `execQueueTime`.
- Grafana panel Query inspector → Query/Stats/Data.
- Client wall-clock timing from the user's vantage point.

Never subtract `HTTP_duration - evalTotalTime` and call the remainder "exact network latency": the two instruments have different measurement boundaries.

### 6.6. Delayed Recording Rule Evaluations

Per Prometheus recording rules docs, if a rule group run hasn't finished when the next cycle arrives, the next cycle can be **skipped**.

```promql
increase(prometheus_rule_group_iterations_missed_total[1h])
```

When climbing, inspect durations, `ruleGroup` entries in query logs, group intervals, potential query timeouts, and gaps in recorded series. Editing dashboards will not lighten background rule groups running the same heavy expression.

## 7. Controlled Before/After Benchmarking Workflow

### 7.1. Experiment Contract Sheet

```text
BENCH_ID: checkout-rate-2026-12
Owner: observability
Prometheus version/backend/tenant: ...
Query mode: /api/v1/query_range
Start UTC: 2026-12-05T00:00:00Z
End UTC:   2026-12-05T06:00:00Z
Step: 30s
Lookback delta: ...
Source metric: http_requests_total
Scope: cluster=prod-a, namespace=payments, service=checkout
Output unit: requests/s
Output label keys: cluster,service
Variant A: original expression
Variant B: new expression
Warm-up: 5 runs each (excluded)
Measurement: >= 30 successful/attempted requests per variant
Order: ABBA / randomized matched pairs
Record: HTTP status, warnings, client wall time, engine eval/queue,
        totalQueryableSamples, samplesRead, seriesTouched,
        peakSamples, result count, data diff
Acceptance: semantic PASS + repeatable gains + no alert/recording regression
```

Values and schedules here are templates; scale them safely so production isn't overloaded.

### 7.2. Variables That Must Stay Fixed

| Variable | Why it matters |
| --- | --- |
| Query mode | Instant evaluates one timestamp; Range evaluates many steps |
| Start/end/step/time | Controls evaluation count and window samples |
| Lookback delta/offset | Affects sample matching and staleness |
| Backend/version/feature flags | Engine, caches, dedup, and limits can differ |
| Labels/tenant/cluster/namespace | Changes matched series count |
| Scrape interval/dataset | Changes density and Counter resets |
| Query timeouts/limits | Truncated/aborted queries mask true cost |
| Concurrency | Impacts queueing, CPU, memory, I/O |
| Client/proxy/Grafana settings | Changes end-to-end latency |

**Shrinking 24 hours to 1 hour** speeds things up yet answers a different question. Label that as a **product scope/resolution change**, not an equivalent optimization.

### 7.3. Warm-Up and Run Ordering

Never run A 30 times on a cold cache and then B 30 times on a warm cache and claim B is vastly faster. Use interleaved matched pairs:

```text
Warm-up A, B; excluded
A1 B1 B2 A2
B3 A3 A4 B4
...
```

TSDB/OS, Grafana, Thanos/Mimir, proxy caches, and server load all fluctuate. **Cold-cache** and **warm-cache** are two distinct workloads; document which you measured and track queue/CPU/disk I/O during runs.

### 7.4. Run Multiple Trials and Report Errors

If A times out 8/30 times and B times out 0/30, never throw out A's 8 timeouts and compare only successful latencies. Report:
- Total requests, successes, errors, and timeouts.
- Median/p95 of the successful subset clearly labeled.
- Success rate / error rate.
- Exact query time/step and output correctness.
- System resources and load during the runs.

Never compute p99 from 5 trials and claim reliable production p99 improvements.

### 7.5. Define PASS Criteria Upfront

**PASS** only when:
1. Output labels, timestamps, float/histogram values, and No data semantics match.
2. Latency/cost gains are repeatable under chosen criteria.
3. No alerting/recording rules, dashboard units, or access controls break.
4. Load wasn't merely shifted to degrade another workload.
5. Evidence and rollback plan are documented.

If a step/range edit drops points, explicitly evaluate **loss of temporal resolution** rather than reporting a default semantic PASS.

## 8. Quantifying Gains: Median, p95, Speedup, and Resource Cost

### 8.1. Quantitative Formulas

Example: Variant A median client wall time = **920 ms**, B = **380 ms**:

\[
\mathrm{Speedup}=\frac{920}{380}\approx2.42\times
\]

\[
\mathrm{Latency\ reduction}
=\frac{920-380}{920}\times100\%\approx58.7\%
\]

State "**median dropped 58.7%**" or "**~2.42× faster**"; keep absolute milliseconds alongside ratios to avoid ambiguous claims like "142% faster."

### 8.2. Illustrative A/B Table

| Metric | A: before | B: after | Interpretation |
| --- | ---: | ---: | --- |
| Successful | 30/30 | 30/30 | Equal sample size |
| Client median | 920 ms | 380 ms | Reduced ~58.7% |
| Client p95 | 1700 ms | 610 ms | Tail latency dropped |
| Engine median eval | 740 ms | 250 ms | Lower engine load |
| Queue median | 20 ms | 18 ms | Queue essentially unchanged |
| Logical samples | 12M | 3M | Less logical work |
| `samplesRead` | 2M | 0.8M | Fewer evaluator reads |
| `peakSamples` | 220k | 80k | Lower peak sample memory |
| Output series | 120 | 120 | Not yet proof of equivalence |
| Timestamps/labelsets/value diff | PASS | PASS | Semantics verified |

**Table is completely synthetic**, not real environment measurements. Stats availability depends on Prometheus version—never fill missing fields with 0.

### 8.3. Why Median Alone Is Insufficient

Variant B can look fast at the median yet time out when a user picks "All services." Also check:
- p95/p99 with adequate sample counts.
- Variance and p50/p95 separated into queue vs. eval.
- "All"/large-tenant scopes and missing-data edge cases.
- CPU/RAM/TSDB I/O when dozens of panels refresh together.

If latency dropped while `samplesRead` went up, suspect caching, background load, or lab artifacts. If `samplesRead` dropped while client latency stayed flat, the bottleneck sits outside the engine.

## 9. Semantic Diff: Fast AND Accurate Equals Optimized

### 9.1. Compare Like a Dataset, Not Just Like a Chart

Given two Range responses:
1. Verify `status=success`, `warnings`/`infos`, and `resultType`.
2. Compare full **labelsets** (never rely on JSON array order).
3. Compare timestamps point-by-point with identical `start/end/step`.
4. Compare units, float values within sensible tolerance, and `NaN`/`Inf`.
5. Compare present vs. missing elements and staleness markers where relevant.
6. For native histograms, compare sample types, buckets, count, and sum by semantics rather than coercing to floats.
7. Cross-check critical business metrics against at least one independent source.

### 9.2. Illustrative Tolerance Rules

```text
Pass for floats iff:
  abs(A - B) <= max(abs_tolerance, rel_tolerance * max(abs(A),abs(B)))
Missing vs present: FAIL unless explicitly approved
NaN vs finite: FAIL
Labelset mismatch: FAIL unless scope change approved
Timestamp mismatch: FAIL for strict semantic equivalence
```

Pick tolerances **matching units**; 0–1 ratios and multi-GB byte counters must not use the same absolute tolerance.

### 9.3. Never Swap the Order of `rate` and `sum`

Right:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Dangerous:

```promql
rate(
  (sum by (service) (http_requests_total))[5m:]
)
```

The second builds a subquery over already-summed Counters, masking **per-instance Counter resets**. Never trade correctness on process restarts for a shorter-looking expression.

### 9.4. Classic Histograms Must Preserve `le`

Right:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Wrong:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Dropping `le` strips classic histogram bucket bounds. If Variant B runs "faster" by returning empty/`NaN`, that is a regression.

### 9.5. Never Swap Percentile Meanings

- **Service-wide** p95: sum bucket rates by `service,le`, then call `histogram_quantile`.
- Average of **per-instance** p95s: compute quantile per instance, then `avg`.

These two quantities differ; a rewrite yielding fewer series does not prove business equivalence.

### 9.6. Handle Empty/Zero Results Properly

A Variant B that accidentally writes `status="500"` when the metric uses `code="500"` returns an empty vector instantaneously. Never report speedup for a query that lost its data.

Likewise, blindly appending `or vector(0)` hides scrape outages and produces samples stripped of label identities. Any zero-fill requires strict rules and missing-target tests.

## 10. Estimating Range Query Cost to Pick Optimization Targets

An intuitive model:

\[
Work \propto N_{\mathrm{series}} \times N_{\mathrm{samples/window}} \times N_{\mathrm{evaluation\ steps}}
\]

This is **not** an exact CPU/I/O formula because overlapping windows and storage/caches reuse data—evidenced by `totalQueryableSamples` differing from `samplesRead`.

### 10.1. Counting Evaluation Steps

Over 24 hours at 15s step:

\[
24 \times 3600 / 15 + 1 = 5761
\]

At 60s step:

\[
24 \times 3600 / 60 + 1 = 1441
\]

Cutting step density ~4× speeds up queries yet **can miss 15-second spikes**. That is a resolution change—apply only if viewers accept it and the dashboard documents it clearly.

### 10.2. `rate[5m]` Differs from Dashboard Time Range

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Each Range step computes average rate over the preceding 5-minute window. A 6-hour dashboard at 30s step runs ~721 overlapping evaluations. Never conclude Prometheus scraped 721 times or only reads samples once every 5 minutes over 6 hours.

### 10.3. Input Series Differ from Output Series

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

may return 20 services while reading 500,000 series across instance, route, status, and method. `sum by` shrinks output series, **not input scan cost**. Measure `seriesTouched`/`samplesRead` and real cardinality.

### 10.4. Matchers and Data Scope Drive Effectiveness

`route=~".*"` barely filters anything; `service=~"checkout|cart"` is narrower when scoped right, depending on those two services' series counts. Never claim regexes are universally slower than equality in all workloads; measure matched labelsets and index/postings performance.

When a query is slow, start by asking **whether the scope really needs all clusters/routes/statuses** rather than blindly adding matchers that drop required business data.

## 11. Optimization Case A — Narrowing Metric and Label Scope

### 11.1. When Logs Reveal Overly Broad Queries

Suppose a dashboard claims to show production checkout throughput, yet runs:

```promql
sum by (service, route) (
  rate(http_requests_total[5m])
)
```

If that metric spans clusters and namespaces across the org, the query scans unneeded series before aggregating. From query logs:
- `params.query` omits `cluster` and `namespace` selectors.
- `evalTotalTime` is high on multi-step Range requests.
- HTTP API `seriesTouched`/`samplesRead` are high (when supported).
- Grafana Query inspector shows an `All` variable opening scope across all tenants.

A tighter version for **production checkout**:

```promql
sum by (cluster, namespace, service, route) (
  rate(
    http_requests_total{
      cluster="prod-a",
      namespace="payments",
      service="checkout"
    }[5m]
  )
)
```

If the original business requirement **actually wanted the entire system**, A and B are **not equivalent**. Confirm true scope with the owner first. Narrowing scope to match new requirements is fine—just document it as a **scope correction**, not an equivalent optimization.

### 11.2. Testing Series Count per Selector

Before benchmarking, step through progressively:

```promql
count(http_requests_total)

count(http_requests_total{cluster="prod-a"})

count(http_requests_total{cluster="prod-a",namespace="payments"})

count(http_requests_total{
  cluster="prod-a",namespace="payments",service="checkout"
})
```

These return **series present at evaluation time**, not total requests or historical series. They quantify how much each matcher filters. Even running `count` across a whole massive metric can be expensive; test in staging or within limits.

### 11.3. Keeping Proper Identity in `by(...)`

```promql
sum by (service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

can merge `checkout` across multiple clusters if `cluster` exists. Changing to `sum by(cluster,service)` isolates clusters while altering output. That is **fixing a semantic bug**, not an equivalent rewrite of the flawed query.

Report structures should separate:
- **Performance change:** how many fewer samples B reads and how much latency dropped.
- **Correctness change:** which dimensions B adds/removes and the exact new business meaning.
- **Compatibility:** whether legends, alerts, recording rules, or downstream queries are affected.

### 11.4. Regex vs. Equality Must Be Measured Against Label Distribution

When a dashboard targets a known `service="checkout"`, equality is clearer and avoids matching extras. Still, not every regex needs rewriting out of fear:
- `service=~"checkout|payments"` is a clean multi-value selector.
- `route=~".*"` is usually needlessly broad; drop if unneeded.
- `route=~"/users/[0-9]+"` may expose high-cardinality path models.
- Whether a regex is fast or slow depends on postings, index, and distinct value count.

Measure matched series and latency for the **exact same question** before deciding. A matcher that cuts 90% of data by dropping 90% of needed results is not an optimization.

### 11.5. Cardinality as Root Cause Rather Than Query Syntax

A metric carrying `user_id`/`session_id`/`request_id` spawns millions of series, slowing every query on that metric. Don't tweak `sum by(service)` and hope that suffices; the engine still walks all input series. Sustainable fixes:
- Replace raw paths with route templates.
- Never place dynamic IDs into labels.
- Use sampling/tracing/logging for per-request lookup.
- Watch `prometheus_tsdb_head_series`, churn, and TSDB status/cardinality.

## 12. Optimization Case B — Eliminating Repeated Computation While Preserving Semantics

### 12.1. A Dashboard with Dozens of Panels Running the Same Base Expression

Suppose 12 panels each run variations of:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Query logs show dense repetition across matching time ranges. With a 15s refresh, one viewer creates steady query calls; many concurrent viewers create heavy load.

First verify **calls actually repeat** over matching data (different ranges/steps carry different costs). Then consider:
- Grafana query reuse / shared panel queries where supported.
- Removing redundant panels/queries.
- Adding a recording rule for hot, expensive expressions.

### 12.2. Recording Rule Precomputation Shifts Cost Rather Than Erasing It

```yaml
groups:
  - name: checkout-query-optimization
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{
              job="checkout"
            }[5m])
          )
```

Once loaded and populated, dashboards query:

```promql
cluster_service:http_requests:rate5m
```

Dashboards speed up markedly when the base query was heavy, yet:
- The rule **still runs every 30s**, spending its own CPU/I/O.
- The rule writes new time series to TSDB, adding ingestion/storage/cardinality.
- `query_range` resolution on the recorded metric is bounded by the **rule evaluation interval**.
- Slow or missed evaluations create gaps on dashboards.
- For Instant queries near "now," the latest recorded sample can lag raw evaluation at that exact second.

Thus B is **not strictly identical second-by-second** to A if B reads a 30s precomputed series while A evaluates at query time. Align benchmark timestamps to rule ticks and measure/accept data lag.

### 12.3. Measure Total Cost, Not Just Dashboard Latency

Assume:
- Before: 120 dashboard queries/min, each consuming 4 million logical samples.
- After: each dashboard call reads only 300 samples.
- New recording rule: evaluates twice/min, consuming 4 million samples each.

Estimated logical cost before:

\[
120 \times 4\,000\,000 = 480\,000\,000\ \text{samples/minute}
\]

After:

\[
120 \times 300 + 2 \times 4\,000\,000
=8\,036\,000\ \text{samples/minute}
\]

This **hypothetical example** shows huge savings when widely shared. Yet if the dashboard runs once a day, materializing **increases** total cost. Measure actual query frequency in logs before recommending recording rules.

### 12.4. When NOT to Create a Recording Rule

Avoid creating rules simply because:
- An ad-hoc query runs rarely.
- The expression is just `metric / (1024^3)` for unit conversion (Grafana unit formatting suffices).
- Output labelsets stay huge due to `route`, `pod`, or `user_id`.
- Nobody owns retention/cost budgets for the derived series.
- The expression depends dynamically on dashboard time ranges or variables.

### 12.5. Inspecting the Rule Group's Query Logs Post-Rollout

Look for entries containing:

```json
{
  "ruleGroup": {
    "file": "checkout-recording.yml",
    "name": "checkout-query-optimization"
  }
}
```

Measure `evalTotalTime` and frequency before/after, alongside `prometheus_rule_group_iterations_missed_total`. Verify **both sides of the ledger**: reduced dashboard queries **and** added rule evaluations / recorded series.

## 13. Optimization Case C — `step`, `rate` Windows, and Query Range

### 13.1. Lengthening `step` Is Only an Optimization If Lower Resolution Is Acceptable

A 7-day Time series dashboard with `step=15s` evaluates:

\[
7 \times 24 \times 3600 / 15 + 1 = 40\,321\ \text{steps}
\]

With `step=5m`:

\[
7 \times 24 \times 3600 / 300 + 1 = 2\,017\ \text{steps}
\]

Evaluations drop nearly 20×, yet **you lose visibility into spikes shorter than several minutes**. Acceptable for weekly trend overviews; unacceptable when investigating a 30-second latency incident.

### 13.2. `$__interval` Does Not Replace `$__rate_interval`

In Grafana, `$__interval` scales with time range and panel pixel width. `$__rate_interval` is built specifically for `rate`/`increase` using:

```text
max($__interval + scrape_interval, 4 * scrape_interval)
```

It depends on `scrape_interval` from Min step or datasource config. If real scrapes run every 60s while Grafana assumes 15s, `rate` can starve for samples.

**Benchmarks must use the post-interpolation query**, e.g. literal `[5m]` from the actual request, never comparing a line with `$__rate_interval` against raw PromQL.

### 13.3. Changing Windows Alters Statistical Meaning

```promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])

rate(http_requests_total[1h])
```

All three return requests/s yet with different smoothing. A 1h query looks smoother and may run faster or slower depending on steps/samples, yet **does not represent the same signal** as 1 minute. When picking ranges, factor in:
- Scrape interval, sample density, missed scrapes.
- Burst granularity required.
- Alert `for` / SLO windows.
- Alignment with logs/traces.

Changing `[1m]` to `[5m]` is a temporal design change, never "100% semantically equivalent."

### 13.4. `Both` / `Instant` / `Range` in Grafana

A current-status Table needs **Instant**, not Range. A historical Time series needs **Range**, rarely `Both`. Setting Grafana's Prometheus editor to `Type=Both` can send **two HTTP requests** per expression, doubling load.

In query logs, inspect `httpRequest.path` and `params.start/end/step`:
- `/api/v1/query`: Instant snapshot.
- `/api/v1/query_range`: Range history.
- If the same panel triggers both, verify whether both snapshot and trend are actually used.

**Switching `Both` to `Range` or `Instant`** when panels only use one cuts query counts **without rewriting PromQL**; still verify the panel renders accurately afterward.

### 13.5. Query `limit` Is Not Real Optimization

Passing `limit=100` in the API caps **output series**, without making the engine skip input calculation. If A returned 5,000 series and B returns 100, semantic diff FAILS unless scope truncation was approved.

When hitting `too many samples`, raising `--query.max-samples` silences the error at the cost of higher memory risk. That alters a guardrail rather than reducing query cost.

## 14. Optimization Case D — Histogram p95 and Joins

### 14.1. Classic Histograms: Mandatory Aggregation Order

Right:

```promql
histogram_quantile(
  0.95,
  sum by (service,route,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This estimates p95 from **aggregated bucket rates**. Dropping `route` from `by` gives service-level p95 yet **loses per-route breakdown**. That cuts output cardinality and post-processing cost while **changing the business question**.

Semantically wrong:

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

That averages per-series quantiles rather than computing the quantile of combined observations.

### 14.2. Native Histograms Have Distinct Sample Types

With native histogram Counter samples:

```promql
histogram_quantile(
  0.95,
  sum by (service,route) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Do not include `le` because native histograms embed buckets inside each sample. During migrations, mixed float and native histogram samples can cause `rate` to drop elements with warnings. A query running "faster because series vanished" is a regression, not an optimization.

### 14.3. Many-to-One Vector Matching Causes Both Errors and Cost

Container memory usage-to-limit ratio example:

```promql
container_memory_working_set_bytes
/
on(cluster,namespace,pod,container)
kube_pod_container_resource_limits{
  resource="memory",
  unit="byte"
}
```

This depends on **actual metric names/labels** and assumes RHS has a single unique series per join key. Never blindly slap `group_left` onto a many-to-many failure; inspect uniqueness, label filters, and target identity.

Wrongly reducing to `on(pod)` can cross-match same-named pods across namespaces or clusters. A query throwing fewer errors after stripping `namespace` from the key is not more accurate.

### 14.4. Inspecting RHS/LHS Cardinality

```promql
count by (cluster,namespace,pod,container) (
  container_memory_working_set_bytes
)

count by (cluster,namespace,pod,container) (
  kube_pod_container_resource_limits{
    resource="memory",unit="byte"
  }
)
```

If multiple series share the same key, check for extra labels/containers or duplicate scrapes. Never "fix" duplicates with `max by(...)` without understanding semantics; it can mask broken data sources.

## 15. When Slowness Lies Outside PromQL

### 15.1. Clues from Logs and Stats

| Symptom | Signal | Where to check |
| --- | --- | --- |
| Genuinely heavy query | High `evalTotalTime`, high samples/series | Query log + `stats=all` |
| Queue saturation | High `execQueueTime`, high `prometheus_engine_queries` | Engine metrics, concurrency |
| Network/proxy | Fast engine yet high client wall time | Gateway/proxy/Grafana logs |
| Serialization / huge response | Many output series/points, large body | HTTP response size + inspector |
| TSDB I/O contention | Query latency spikes during disk busy / compaction | Disk metrics, Head/TSDB logs |
| Remote read bottleneck | Queries waiting on remote backend / cache misses | Thanos/Mimir/remote backend telemetry |
| Grafana transformations | Fast Query API, slow browser rendering | Inspector Stats/Data/Transformations |
| Rule engine | Hot `ruleGroup` in logs, skipped evaluations | Rule group metrics / Rules UI |
| API errors/limits | HTTP 422/503, `errorType`/`warnings` | API response and server logs |

### 15.2. HA, Federation, and Caching

A query traversing Thanos or Mimir passes through multiple components, object storage, query frontends, and caches. **One Prometheus replica's query log misses queries routed elsewhere.**

Before finalizing any A/B conclusion:
- Verify exact backend URL/datasource and tenant.
- Account for HA replica dedup, federation, remote read, and caching.
- Record cold/warm cache state and frontend query splitting/downsampling if used.
- Never cite fast backend-cache hits as proof that PromQL lowered sample cost in local Prometheus.

### 15.3. Ingestion/TSDB Issues Can Slow Down Queries

Queries read both Head and completed blocks; sudden cardinality/churn spikes pressure memory, indexes, and WAL. Background compaction shares disk I/O, and remote read contends for bandwidth.

Correlate `prometheus_tsdb_head_series`, ingestion rate, disk latency, CPU/RSS, and compaction metrics alongside query log timestamps. Remember **correlation alone does not prove causation**—test or isolate confounding variables.

### 15.4. Do Not Blame Grafana for Everything

A panel with 10 transforms can render slowly on a lightweight query; conversely, a sluggish backend `query_range` lags even for a simple Table. Use Grafana **Inspect → Query/Stats/Data** to inspect raw requests and pre/post-transform payloads depending on Inspector mode.

Separate latency into:
1. Query backend execution/cost.
2. Network/gateway/proxy.
3. Grafana datasource processing.
4. Browser transformations/rendering.

Optimize a layer only once evidence proves that layer drives the bulk of the latency.

## 16. Complete A/B Case Study: Slow HTTP Requests/s Dashboard

### 16.1. Context and Goal

On-call reports the "Checkout throughput — prod-a" dashboard loads slowly at peak hours. The panel needs:
- Requests/s by `service` in cluster `prod-a` / namespace `payments`.
- Time picker: **Last 6 hours**.
- `step=30s`.
- Average rate via `rate[5m]`.
- No need to split by route, instance, method, or HTTP status.
- Must not drop `checkout` series while targets are healthy.

**Original Query A found in the query log:**

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

This is valid syntax, yet scans **every cluster, namespace, and service** in the metric and merges identically named services across clusters.

**Proposed Query B:**

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="prod-a",
    namespace="payments",
    service="checkout"
  }[5m])
)
```

### 16.2. Classifying the Change Accurately

**A and B are not strictly equivalent**: A aggregates all services by `service`, whereas B selects `prod-a/payments/checkout` and keeps `cluster/namespace`. Hence this is a **dashboard scope fix**, not a micro-optimization of identical logic.

To fairly compare query forms answering the same requirement, define **baseline A'** with matching scope while keeping the matcher form under evaluation:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster=~"prod-a",
    namespace=~"payments",
    service=~"checkout"
  }[5m])
)
```

`A'` and B share expected scope/labels, yet anchored regexes vs. equality shouldn't automatically be assumed identical across all TSDBs. Measure and run a semantic diff to confirm. If label values contain special characters or naming evolves, test against live selectors.

**Keep two conclusions separate:**
- Comparing **A vs. B**: large performance win while fixing panel logic/scope.
- Comparing **A' vs. B**: isolates the specific impact of matcher/query form under equivalent scope.

### 16.3. Building the Baseline

Document:

```text
Backend: prometheus-staging-main, version/pod pinned
Dataset: snapshot/retention containing those 6 hours
Start: 2026-12-05T00:00:00Z
End: 2026-12-05T06:00:00Z
Step: 30s
Window: [5m]
Expected output labels: cluster,namespace,service
Expected unit: requests/s
Scrape interval: 15s
Scenario: warm cache, controlled load
Runs: 30 A' and 30 B, alternating
```

Confirm the backend retains data for those timestamps; if staging lacks that retention, pick a **populated range** and log the actual timestamps.

### 16.4. Measuring via HTTP API with Stats

Query A':

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (cluster,namespace,service) (rate(http_requests_total{cluster=~"prod-a",namespace=~"payments",service=~"checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T06:00:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Query B:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (cluster,namespace,service) (rate(http_requests_total{cluster="prod-a",namespace="payments",service="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T06:00:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

These are **read-only** API examples and are not executed during lesson authoring. In production, verify permissions, timeouts, and load limits.

### 16.5. Illustrative Results Table

Assuming controlled conditions (not real measured data):

| Metric | A' exact regex | B equality | Interpretation |
| --- | ---: | ---: | --- |
| Runs | 30 | 30 | Sufficient for preliminary comparison |
| Engine median | 180ms | 167ms | B improved ~7.2% |
| Engine p95 | 330ms | 290ms | Tail dropped |
| Queue median | 11ms | 12ms | B did not change queue |
| `seriesTouched` | 5,200 | 5,200 | Matched identical series count |
| `samplesRead` | 25,000 | 25,000 | No sample read reduction |
| Result labelsets | 1 | 1 | Verify full detail table |
| Data equivalence | PASS | PASS | All timestamps/values match |

This illustrates a small gain from query form/index/normalization or noise; because `seriesTouched`/`samplesRead` matched, **there is no proof B scanned fewer samples**. Re-test under realistic load or adopt B mainly for readability without promising 50% CPU savings.

Meanwhile, if **A vs. B** dropped from 3 seconds to 200 ms, the main driver was simply A scanning vast out-of-scope data. That is a **high-value dashboard scope fix**, not a speedup between semantically equivalent queries.

### 16.6. Approval Workflow

1. Owner confirms the dashboard **strictly** wants `prod-a/payments/checkout`.
2. Verify A' matches B, and verify A differs from B as expected for scope correction.
3. Update panel legends to include `cluster`/`namespace` where helpful.
4. Check Query inspector post-interpolation; confirm `All`/multi-value variables don't reopen scope.
5. Keep identical step/resolution and data retention.
6. Cross-check traffic and 5xx baselines against an independent source like ingress logs over the same window.
7. Monitor query latency/errors/output post-rollout.
8. Keep a rollback if another dashboard relies on A's system-wide result.

### 16.7. Case Study Conclusion

If B ran far faster because it scoped down to the required single cluster, report:
- **Correctness:** fixed over-broad scope bug on the dashboard.
- **Performance:** cut workload and latency for the `prod-a` panel.
- **Trade-off:** panel no longer shows all clusters.
- **Evidence:** query log, API stats, semantic diff, and log cross-check.
- **Rollout:** updated dashboard, checked downstream links and consumers.

**Never** claim "optimized PromQL without changing data" in this scenario.

## 17. Safe Hands-On Lab: Reading Logs and Measuring via API

This lab has two tiers:
- **A — No config changes:** uses read-only Prometheus APIs and `stats=all`.
- **B — With query log:** run only in staging where logging is already permitted/enabled; never turn it on unapproved in production.

### 17.1. Preparation

- Prometheus server mode or compatible backend; know version and base URL.
- Read-only query API permissions; enabling query logs requires separate privilege.
- Fix namespace, backend, tenant, and source metrics.
- Pick a time range with data inside retention, not an empty window.
- Limit request counts so you don't trigger an unintended load test.
- When reading query logs, check filesystem permissions, retention, rotation, and redaction rules.

### 17.2. Lab A1 — Constant Instant Query as Control

```promql
vector(5)
```

Call:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'time=2026-12-05T00:00:00Z' \
  --data-urlencode 'stats=all'
```

**Expected:** `status=success`, `resultType=vector`, one sample with float value `"5"`. It reads no TSDB series like `up`, yet still traverses the query engine with parse/eval overhead.

Actual JSON fields depend on version. Seeing `samples.totalQueryableSamples=0` or absent sample stats is not an error—`5` did not come from TSDB.

### 17.3. Lab A2 — Constant Range Query

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T00:05:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all'
```

**Expected:** `resultType=matrix`, one series with six timestamps (00:00 through 00:05 inclusive) holding value `5`. Note this does not mean six `vector(5)` samples sit in the TSDB.

**Control check:** A1 and A2 are not two variants of one workload; they demonstrate Instant vs. Range behavior.

### 17.4. Lab A3 — Querying Real Metrics Across Scopes

If the server self-scrapes:

```promql
up

count(up)

sum by (job) (up)

count_over_time(up[5m])
```

Measure `stats=all` sequentially at the **exact same evaluation timestamp** and record:
- Which query has input series?
- Does `count` return fewer result series than `up`?
- Does sample cost drop proportionally to output count?
- How many samples does `count_over_time(up[5m])` read?

**Key takeaway:** `count(up)` returns a single number yet must inspect all input series; tiny output does not mean zero series reads.

### 17.5. Lab B1 — Verifying Query Log Is Enabled

```promql
prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

If disabled, **do not edit configuration just to complete the lab**; mark this step `NOT_APPLICABLE`. When validly enabled:
- Run a simple query like `vector(5)`.
- Read the new JSON line in the staging query log.
- Identify `params.query`, `ts`, `stats.timings`, and `httpRequest.path`.
- Check whether `clientIP` is a reverse proxy.

### 17.6. Lab B2 — Separating HTTP Queries from Rule Groups

If logs contain recording rule entries:
1. Pick one line with `httpRequest`.
2. Pick one line with `ruleGroup`.
3. Compare source names, occurrences in 5 minutes, and median `evalTotalTime`.
4. To trace a Grafana caller, correlate approved access logs—**never guess from a proxy IP**.
5. Note the query log is not a full HTTP access log and omits queries served by upstream caches.

If staging lacks rule groups, do not add a recording rule just to "populate every field"; inspect the sample JSON in this lesson and mark `NOT_APPLICABLE`.

### 17.7. Lab A4 — A/B Benchmark Without Changing Semantic Scope

Pick two expressions expected to be equivalent:

```promql
# A: anchored regex selecting one exact job.
sum by (job) (up{job=~"prometheus"})

# B: equality selecting the same job.
sum by (job) (up{job="prometheus"})
```

Because PromQL regexes match whole label values by default, A and B normally share labelsets/values; verify via API at identical `time`, especially if `prometheus` isn't a job name on your server. If both return empty, the benchmark is useless—pick a populated job.

Alternate 10–30 runs in staging. For tiny queries, differences fall within HTTP/noise variance. This exercise teaches **methodology** rather than a massive speedup.

### 17.8. Lab A5 — Building the Results Table

Fill template:

```text
Experiment ID:
Prometheus version/backend:
Query A:
Query B:
Timestamp/range/step:
Number of runs:
Source metrics and label scope:
Warm/cold cache:
A median/p95 client:
B median/p95 client:
A median/p95 engine eval:
B median/p95 engine eval:
A/B queue median:
A/B totalQueryableSamples:
A/B samplesRead:
A/B peakSamples:
A/B output series:
A/B labels/timestamps/values:
Warnings/infos:
Timeouts/errors:
Correctness verdict:
Performance verdict:
Decision: PASS / NO_CLEAR_GAIN / NEEDS_FIX / INSUFFICIENT_DATA
```

**Never fill unsupported stats fields with 0**; record `N/A` with the version. Never claim a lab was executed solely because example commands exist.

### 17.9. Lab A6 — Grafana Query Inspector

If Grafana is connected to the datasource:
1. Open the slow panel → Inspect / Query inspector.
2. Under **Query**, read the **interpolated** PromQL (`$service`/`$__rate_interval`), time range, step, and Type (`Instant`/`Range`/`Both`).
3. Under **Stats**, check request timing, query count, and response size/rows.
4. Under **Data**, inspect raw values, labels, nulls, and transformations.
5. Match the raw request against backend query logs; if seeing both Instant and Range, check if `Type=Both` is needed.
6. Record panel ID, datasource UID, and time picker so others can reproduce it.

**Note:** Inspector tabs vary across Grafana versions; never assume a query hit a cache just because a log line didn't appear on a different backend.

## 18. Runbook: Slow Queries, Reading Logs, and Deciding Changes

### 18.1. Ordered Diagnostic Flowchart

```mermaid
flowchart TD
  A["Slow dashboard/query reported"] --> B["Confirm backend, query, time, step"]
  B --> C{"Did API return success?"}
  C -->|No| D["HTTP status, timeout, auth, limits, errors"]
  C -->|Yes| E["Read query log + stats=all"]
  E --> F{"High eval or high queue?"}
  F -->|High queue| G["Check concurrency, dashboard fanout, rule groups"]
  F -->|High eval| H["Selectors, seriesTouched, samplesRead, TSDB/I/O"]
  F -->|Low engine| I["Network/proxy, response size, Grafana render"]
  G --> J["Design controlled intervention"]
  H --> J
  I --> J
  J --> K["Matched A/B benchmark + semantic diff"]
  K --> L{"Correctness PASS and repeatable gain?"}
  L -->|Yes| M["Canary rollout + monitor + rollback ready"]
  L -->|No| N["Do not merge; continue investigating / revise hypothesis"]
```

### 18.2. Symptom and Possible Cause Table

| Symptom | Likelihood | First check |
| --- | --- | --- |
| Slow API yet low `evalTotalTime` | Queue, serialization, proxy, network | `execQueueTime`, HTTP latency, Grafana Stats |
| High `evalTotalTime`, high `samplesRead` | Query too broad/long, many selectors | Labelsets, cardinality, start/end/step |
| High `seriesTouched` yet single output sample | Aggregation after scanning many series | Raw `count` by label / TSDB cardinality |
| Query log has no new lines | Disabled, wrong server, write error, backend cache | `query_log_enabled`, failures, path |
| Log shows only proxy IP | Reverse proxy/LB | Proxy HTTP access logs; never guess user |
| Queries slow during dashboard auto-refresh | Fanout across panels/users | Grafana Query inspector, refresh rate, queue |
| Queries slow on rule schedule | Recording/alerting rules | `ruleGroup`, group interval / missed iterations |
| 30d Range slow yet Instant fast | More evaluation steps and samples | `start/end/step`, `totalQueryableSamples` |
| Fast API, slow chart | Large response, Grafana transforms/browser | Inspector Stats/Data/Transformations |
| B faster than A yet fewer output series | Wrong selector / changed scope / dropped labels | Semantic diff of labelsets and timestamps |
| B faster yet emits `warnings`/`infos` | Invalid native histogram / mixed types | Raw API annotations, sample types |
| RAM climbs after raising `--query.max-concurrency` | More concurrent running queries | Head memory, RSS, query queue, OOM |
| Raising `max-samples` stops error | Changed guardrail without cutting work | Query stats and memory pressure |
| Dashboard fast after recording rule | Work moved to rule evaluation | Rule duration, missed intervals, storage growth |
| No data on short window | Fewer than two Counter samples | `count_over_time` and `scrape_interval` |
| Query succeeds yet `data.result=[]` | Unmatched selector / stale / missing | Raw metric / targets / labels |
| Query returns `NaN`/`Inf` | Division by zero or undefined operation | Inspect numerator/denominator separately |
| Fast sometimes, slow other times | Cache, load, compaction, remote backend | Paired runs, CPU/disk/network/queue |
| Log file balloons | Missing rotation, high query rate | Log rotation policy, permissions, disk quota |
| `stats=all` lacks per-step arrays | Flag/version unsupported | Version, `promql-per-step-stats` |
| `query_cost` estimate is slow | `query-cost` enumerates index/samples | Feature flag, overhead, cost-request timeout |

### 18.3. 15-Step On-Call Procedure

1. **Capture request details:** which panel/rule is slow, user impact, and UTC time.
2. **Identify exact backend:** Prometheus instance, Thanos/Mimir, tenant, Grafana datasource.
3. **Copy exact query:** post-interpolation PromQL, request path, start/end/step/time, timeout/limit.
4. **Separate frontend from backend:** measure client wall time, Grafana Stats, and engine eval.
5. **Read query log if enabled:** check `httpRequest` vs. `ruleGroup`, `ts`, timing slices.
6. **Verify log health:** `query_log_enabled`, `query_log_failures_total`, disk quota.
7. **Run read-only API with `stats=all`:** match timestamp/scope without raising concurrency.
8. **Check input/output:** `seriesTouched`, `samplesRead`, result series, warnings, errors.
9. **Investigate label cardinality:** labelsets/routes/statuses/namespaces driving fanout.
10. **Measure queue/TSDB:** self-metrics, CPU/RSS, disk I/O, WAL/compaction where needed.
11. **Form one hypothesis:** e.g., overly broad selector, dense step, duplicate panels, repeated rule.
12. **Pick one small edit:** explicitly note any change to scope, window, resolution, or units.
13. **Run A/B benchmark:** identical dataset/time/backend/step/load, multiple interleaved runs.
14. **Run semantic diff:** compare raw JSON labels/timestamps/values, No data, and alert behavior.
15. **Canary + rollback:** if passing, roll out with monitoring; otherwise hold merge and re-investigate.

### 18.4. When Must Stability Take Priority Over Benchmarking?

If Prometheus is actively experiencing:
- Repeated OOMs or memory exhaustion.
- TSDB disk nearly full and losing ingestion.
- Widespread HTTP query timeouts breaking alerts/rules.
- Continuous compaction failures, reload errors, or I/O errors.
- Severe SLO impact.

**do not run a 1,000-query load test.** Prioritize reducing blast radius, throttling/pausing non-critical dashboards per approved runbooks, restoring ingestion/alerting, and saving diagnostics. Save heavy benchmarks for staging or copies once production stabilizes.

### 18.5. Postmortem Template for a Successful Optimization

```text
INCIDENT:
DATE_UTC:
OWNER:
PROMETHEUS_VERSION / BACKEND / TENANT:
QUERY_SOURCE: Grafana API / recording rule / alerting rule
QUERY_A:
QUERY_B:
EXACT_TIME_OR_START_END_STEP:
LOOKBACK_AND_RATE_WINDOW:
SCOPES_AND_OUTPUT_LABELS:
WARMUP / RUN_ORDER / NUMBER_OF_RUNS:
CLIENT_MEDIAN_AND_P95_A_B:
ENGINE_MEDIAN_AND_P95_A_B:
QUEUE_TIME_A_B:
SAMPLES_LOGICAL_A_B:
SAMPLES_READ_A_B:
SERIES_TOUCHED_A_B:
PEAK_SAMPLES_A_B:
OUTPUT_RESULT_COUNT_AND_CHECKSUM:
LABELSET_TIMESTAMP_VALUE_DIFF:
WARNINGS_INFOS:
ERROR_TIMEOUT_COUNTS:
RESOURCE_SIDE_EFFECTS:
ROLLBACK_PLAN:
DECISION:
```

Never save raw labels holding user info or access tokens in tickets. If raw samples are needed for reproduction, redact them and store in an access-controlled location.

## 19. Scenario Exercises with Answers

Numbers below are **hypothetical data** for practicing diagnostics and benchmarking; they do not describe a real system.

### Exercise 1 — Fast Median Yet Slow Tail

Query A median 120 ms / p95 180 ms; B median 95 ms / p95 900 ms. Should B roll out?

**Answer:** Cannot decide on B's lower median alone. B's tail latency degraded severely; check run counts/errors, queueing, warm vs. cold cache, user workload, and SLO targets. If p95 is required, B fails.

### Exercise 2 — A Query Log Line Has `ts` at 15:00

`params.start` is 08:00, `params.end` is 09:00, `ts` is 15:00. What timestamps did the query evaluate?

**Answer:** The query **finished at 15:00**, while its evaluation timestamps span 08:00–09:00. Never mistake `ts` for sample time when setting up a benchmark.

### Exercise 3 — Same IP Across Many Clients

Prometheus logs show `clientIP="10.0.0.5"` for 300 requests. Conclude one user sent 300 queries?

**Answer:** No. That is likely a shared ingress, reverse proxy, or Grafana server; query logs do not automatically parse `X-Forwarded-For`. Correlate proxy access logs where permitted under privacy policy.

### Exercise 4 — `query_log_enabled=1` Yet File Is Empty

**Answer:** Verify whether any queries reached **that exact engine instance**, check file path/container volume, permissions, reload, `query_log_failures_total`, log rotation/reopen, and upstream caching. Do not screenshot an empty file and assume Prometheus isn't serving queries.

### Exercise 5 — `query_log_failures_total` Increases

**Answer:** Logging is failing due to permissions, disk full, rotation, or invalid path; investigate so important queries aren't lost from logs. This **does not prove query execution itself failed**; distinguish log errors from HTTP query errors.

### Exercise 6 — `execQueueTime=2.5s`, `evalTotalTime=0.05s`

**Answer:** Primary bottleneck points to **queueing** rather than a complex PromQL expression. Inspect concurrency, dashboard fanout, rule evaluations, load, and resource contention before rewriting the expression.

### Exercise 7 — `evalTotalTime=3s` and Very High `samplesRead`

**Answer:** Strong evidence of high engine/storage read work; check selectors, time window, step, `seriesTouched`, subqueries, TSDB/remote read, and data cardinality. Still check disk I/O metrics before blaming disk hardware.

### Exercise 8 — `totalQueryableSamples` Larger Than `samplesRead`

**Answer:** Often normal: logical query samples recount samples across overlapping windows, whereas `samplesRead` counts newly read points per evaluator rules. Never cite the difference as proof Prometheus "missed data."

### Exercise 9 — `seriesTouched=10,000` Yet Only One Output Value

**Answer:** Aggregations like `sum(...)` read thousands of input series and collapse them into one output. Returned row count reveals nothing about scanned series count.

### Exercise 10 — Range 24h Changing `step` 15s to 1m

**Answer:** Timestamps drop from 5,761 to 1,441, cutting cost at the risk of missing short spikes; **not semantically equivalent** if the requirement demands 15-second resolution. Requires owner approval.

### Exercise 11 — A Times Out 5/30, B Succeeds 30/30

**Answer:** Report success/timeout counts explicitly; never omit A's timeouts to polish its median. Verify identical timeouts, backends, load, and B's correctness. Improved success rate is itself a critical KPI.

### Exercise 12 — B Returns 15 Series, A Returns 150

**Answer:** Not ready to PASS. Check which label/selector B altered—did it drop cluster/route or properly enforce scope? If the output contract stayed unchanged, that is a semantic regression.

### Exercise 13 — Query Fast Because Wrong `status` Label Used

A filters `code=~"5.."`, while B filters `status=~"5.."` in an environment that only has `code`.

**Answer:** B is fast because it evaluates an empty vector. Semantic diff FAILS—not an optimization.

### Exercise 14 — Rate Computed Over Already-Summed Counters

`rate((sum by(service)(http_requests_total))[5m:])` runs faster than `sum by(service)(rate(http_requests_total[5m]))`.

**Answer:** Unacceptable whenever instances can reset Counters, since summing first masks per-instance resets. Always keep `rate` before aggregation.

### Exercise 15 — Classic Histogram Drops `le`

Query B drops `le` in `sum by` and p95 turns into `NaN`/No data.

**Answer:** B breaks classic histogram structure—not an optimization. Keep `le` before `histogram_quantile`; afterward `le` is naturally absent from output.

### Exercise 16 — Service p95 Replaced by Average of Pod p95s

**Answer:** Statistically different quantities, especially when Pods receive uneven traffic. Reject even if B is faster; aggregate buckets properly.

### Exercise 17 — B Hit Warm Cache While A Ran Cold

**Answer:** Experiment has cache bias. Use controlled warm-ups, matched ABBA pairs, or isolated snapshots, explicitly recording cold/warm conditions. Never purge a shared production cache just to test.

### Exercise 18 — B Cuts Client Latency While Engine Stats Stay Unchanged

**Answer:** Response size, network, Grafana transformations, or caching may have improved. That still benefits user experience, yet **do not claim the engine processed fewer samples** if stats show no drop.

### Exercise 19 — `stats=all` Lacks Per-Step Arrays

**Answer:** The version or backend may not support or enable `promql-per-step-stats`. Never write 0 into your table; record `N/A`, version, and rely on available aggregate stats.

### Exercise 20 — Enabling `cost=true` Raises Query Latency

**Answer:** Expected, because `query-cost` estimation enumerates indexes and samples chunk density inside a concurrency slot and timeout. Never run A without `cost=true` and B with `cost=true` and blame B's PromQL; keep request flags identical.

### Exercise 21 — Dashboard 10× Faster After Adding a Recording Rule

**Answer:** Also measure rule evaluation CPU/I/O, newly added series, storage/retention, recorded sample lag, and missed rule iterations. That **shifts compute elsewhere** rather than eliminating total cost automatically.

### Exercise 22 — Query Missing from Prometheus Log While Grafana Displays Data

**Answer:** Grafana may be hitting another Prometheus replica, Thanos/Mimir, a proxy cache, or a different datasource UID. Check request path, target backend, and Query inspector before concluding query logging is broken.

### Exercise 23 — Is Lowering `max-samples` an Optimization?

**Answer:** No. It is a safety guardrail that fails heavy queries earlier; it never lowers the cost of a successful query with identical semantics. Optimize the real workload or accept rejected queries per policy.

### Exercise 24 — When Is PASS Recorded?

B beats A by 60% median and 40% p95, yet nobody checked labels, timestamps, data types, or API warnings.

**Answer:** **Not PASS yet.** Record `INSUFFICIENT_DATA` for correctness; run semantic diff and verify scope, Counter resets, missing data/`NaN`, and histogram types. A benchmark passes only when both **correctness** and **performance** succeed.

## 20. Pre-Rollout Acceptance Checklist

- [ ] Clearly identified the exact business question the query answers.
- [ ] Confirmed whether query originates from Grafana/HTTP API or recording/alerting rules.
- [ ] Recorded Prometheus instance/backend/tenant, version, and feature flags.
- [ ] Captured exact PromQL **after Grafana interpolates variables**.
- [ ] Recorded query mode (`Instant`/`Range`/`Both`) and exact `time` or `start/end/step`.
- [ ] Held source metrics, label scope, scrape interval, and lookback delta constant before/after.
- [ ] Confirmed metric `TYPE`: Counter, Gauge, classic histogram, or native histogram.
- [ ] Enabled query logs only with approval and a rotation/retention/disable plan.
- [ ] Verified query log file permissions and avoided filling volumes shared with TSDB.
- [ ] Checked `prometheus_engine_query_log_enabled` and failure counter.
- [ ] Distinguished `params`, `stats.timings`, `ts`, and `httpRequest`/`ruleGroup` in log entries.
- [ ] Avoided assuming `clientIP` identifies end users behind proxies.
- [ ] Protected query text/labels from leaking internal info or sensitive PII.
- [ ] Separated engine eval, queue time, HTTP duration, client wall time, and Grafana rendering.
- [ ] Used `stats=all` where supported, inspecting `totalQueryableSamples`, `samplesRead`, `seriesTouched`, `peakSamples`.
- [ ] Avoided equating `totalQueryableSamples` with returned points or physical disk reads.
- [ ] Marked missing stats as `N/A` rather than 0.
- [ ] Documented feature flags, overhead, and versions when using per-step stats or `query-cost`.
- [ ] Monitored query engine, queue, HTTP, and rule-group self-metrics as applicable.
- [ ] Recorded run counts, warm-up, randomized/paired ordering, and cache warmth.
- [ ] Measured **median and p95**, never relying on one run or average alone.
- [ ] Reported timeout/error counts without discarding failed runs.
- [ ] Computed speedup/reduction properly alongside absolute before/after figures.
- [ ] Ran semantic diff over labels/timestamps/values/units on real data.
- [ ] Refused to declare success solely because B returned fewer rows.
- [ ] Distinguished zero, No data, stale, `NaN`/`Inf`, and `warnings`/`infos`.
- [ ] Kept Counter `rate` before `sum`, preserving per-series reset handling.
- [ ] Preserved `le` on classic histograms and proper sample types on native histograms.
- [ ] Never replaced service-wide p95 with averaged Pod p95s.
- [ ] Obtained owner sign-off as a **behavior change** if scope/filters changed.
- [ ] Assessed temporal resolution loss and SLO impact if `step`/window changed.
- [ ] Verified Grafana Type/Format and visuals if removing `Both` or panels.
- [ ] Measured rule-group load and new series storage if introducing recording rules.
- [ ] Avoided simply raising concurrency/max-samples/timeout and calling it "optimized."
- [ ] Routed investigation to proxy/Grafana/TSDB/backend when engine latency isn't the bottleneck.
- [ ] Prepared canary rollout, post-deploy monitoring, and rollback plan.
- [ ] Produced an evidence-backed verdict (`PASS` / `NO_CLEAR_GAIN` / `NEEDS_FIX` / `INSUFFICIENT_DATA`).
- [ ] Refused to declare completion without verifying both data accuracy and performance.

## 21. Official References

- [Prometheus — Using the query log](https://prometheus.io/docs/guides/query-log/): `global.query_log_file`, reload, `query_log_enabled`, JSONL `params`/`stats`/`httpRequest`/`ruleGroup`, rotation.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `stats=all`, timings, `samplesRead`, `seriesTouched`, `peakSamples`, and `query-cost`.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): `promql-per-step-stats` and `query-cost` where supported.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.query_log_file`, `query-cost` limits, evaluation interval, reload.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.max-concurrency`, `--query.max-samples`, `--query.timeout`, operational limits.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, `time`/`offset`, staleness.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `by/without` aggregation, vector matching, comparisons.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `count_over_time`, sample-type constraints.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing expressions, rule group intervals, missed evaluations.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing rule expressions and verifying outputs on logic changes.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): labels, cardinality, units, avoiding dynamic IDs.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histogram quantiles and bucket aggregation rules.
- [Grafana — Panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Query/Stats/Data tabs, raw requests, timings, transformations.
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/): request/response data, Stats, CSV.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Type Instant/Range/Both, Format, step, query debugging.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval`, `$__interval`, macro resolution, multi-value regexes.
- [Grafana — Prometheus troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): No data, intervals, time ranges, query performance.
