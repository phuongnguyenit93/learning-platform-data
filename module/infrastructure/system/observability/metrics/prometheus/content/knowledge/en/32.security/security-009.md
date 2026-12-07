# Limiting Resources Against Expensive Queries or Targets Emitting Too Many Samples

## 1. The Security Problem: A Single PromQL Query or Metrics Endpoint Can Overload the Monitoring System

Within the **OBSERVABILITY_METRICS_PROMETHEUS** module, we have progressed from the time-series data model, scraping, service discovery, and relabeling to PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. In the **Security** chapter, a critical risk is **resource exhaustion**: overly heavy query requests, overly frequent dashboard refreshes, an exporter emitting hundreds of thousands of samples, or a label change generating millions of new series.

For example, in a cluster, Prometheus serves SLO dashboards and alerts for the Checkout service. A user runs:

```promql
sum by (pod, route, status) (
  rate(http_requests_total[30d])
)
```

against a dataset with very high series cardinality. The PromQL query may be syntactically valid, yet it must read huge historical volumes, allocate many groups in memory, and consume CPU time. If several dashboards auto-refresh at the same time or multiple users send similar queries, the query engine can contend for resources with recording and alerting rules.

In the opposite direction, a misconfigured exporter begins emitting:

```text
http_requests_total{user_id="user-1",request_id="req-1",...} 1
http_requests_total{user_id="user-2",request_id="req-2",...} 1
...
```

Each new label combination creates a new time series. Prometheus must accept the exposition, process the labels, update the TSDB Head/WAL/index, and potentially remote-write far more samples. Without budgets and guardrails, **the very system relied upon to detect incidents** can slow down, get OOMKilled, fill disks, or lose observability data.

Prometheus security documentation notes that overload frequently stems from **mistakes by trusted users** rather than only malicious attackers. Resource protection must therefore be treated as part of **availability and security engineering**, not merely performance tuning.

> **Lesson goal:** set sensible limits **before** queries or scrapes cause an outage; understand which limits halt work, which ones only alter output, and which belong to the network/authentication layer; and verify behavior via metrics and HTTP APIs instead of assuming "having a limit means we are safe."

### 1.1. After This Lesson, You Can

1. Distinguish limits for **query execution**, **query response**, **scrape samples/bytes/labels/targets**, **push ingestion**, and **TSDB/storage**.
2. Design baselines for `--query.timeout`, `--query.max-concurrency`, and `--query.max-samples`, and explain why no single value fits every workload.
3. Correctly use `/api/v1/query`, `/api/v1/query_range`, `timeout`, `limit`, `step`, and query statistics.
4. Understand that `query_max_series`, `query_max_samples_read`, and `query_max_duration` **only take effect when experimental `query-cost` is enabled** on supported versions.
5. Configure `sample_limit`, `body_size_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit`, and `target_limit` per scrape scope.
6. Explain why exceeding `sample_limit` **fails the entire scrape**, rather than keeping "the first N samples."
7. Contrast filtering targets before scraping against `metric_relabel_configs` after scraping, along with costs that late filtering cannot eliminate.
8. Protect HTTP APIs with auth/TLS/network/rate limits without confusing engine-wide query limits with per-user or per-tenant quotas.
9. Apply controls on Prometheus Operator/Kubernetes, preserve CPU/RAM/PVC headroom, and alert accurately on missing data.
10. Execute a read-only lab, tiered runbook, and production checklist without generating destructive load on live systems.

**Scope:** hostnames, metric names, thresholds, series counts, and durations in examples are **lab assumptions**, not production measurements. Newly introduced or experimental features must be checked against the **exact running Prometheus/Operator version** before rollout.

## 2. Four Load Sources and Protection Boundaries to Distinguish

Flow diagram:

```mermaid
flowchart LR
    USERS["Grafana / users / query API"] --> GATE["Auth / rate limit / ingress"]
    GATE --> QE["PromQL query engine"]
    QE --> TSDB["TSDB Head / blocks<br/>memory, CPU, disk"]

    EXP["Exporters / /metrics"] --> SCR["Prometheus scrape<br/>target, body, sample, label limits"]
    SCR --> TSDB

    PUSH["Remote Write / OTLP clients"] --> ING["Write receivers / ingest quotas<br/>backend-specific"]
    ING --> TSDB

    RULE["Recording / alerting rules"] --> QE
```

### 2.1. Limits and Effects Table

| Plane | Overload Source | Typical Limits / Controls | What It Does Not Solve |
| --- | --- | --- | --- |
| **Query engine** | Queries over many series, long windows, subqueries, concurrency | `--query.timeout`, `--query.max-concurrency`, `--query.max-samples`; `query-cost` where supported | Does not limit ingestion; does not isolate per user/tenant |
| **Query API/response** | Huge responses, excessive polling frequency | API `limit`, `timeout`, reverse proxy/rate limiting, time range policy | `limit` does not cut input expression evaluation cost |
| **Scrape/discovery** | Target emits excessive samples/bytes/labels; target explosion | `sample_limit`, `body_size_limit`, label limits, `target_limit`, relabel/allowlists | Does not stop POST OTLP or Remote Write |
| **TSDB/storage** | Excessive active series, churn, WAL, or blocks | Cardinality budgets, CPU/RAM/PVC sizing, retention + monitoring, instrumentation policy | Retention is not an instant ingestion cap |
| **Push ingress** | Client spikes via OTLP/Remote Write | Backend receiver quotas, gateway auth/rate limits, tenant policies | `scrape_configs.sample_limit` has no effect on push streams |
| **Workload scheduling** | Pod OOM, CPU starvation, disk pressure | Kubernetes requests/limits, node/zone placement, PVC quotas | Does not fix abusive PromQL or uncontrolled labels |

### 2.2. "Many Samples" Means Three Different Concepts

1. **Samples per scrape:** the number of samples an exporter exposes in *one scrape*; governed by `sample_limit` after metric relabeling.
2. **Samples read/loaded per query:** the volume of samples the query engine must process from TSDB; governed by query limits.
3. **Samples ingested/second:** the ingestion rate across multiple scrape jobs and/or push writers; impacts RAM/WAL/disk and may require separate global or tenant policies.

Suppose one job has 1,000 targets, each returning 8,000 samples:

```text
Per-target samples       = 8,000
Number of targets        = 1,000
Samples per scrape cycle ≈ 8,000,000
Interval                 = 30s
Approx. ingest rate      ≈ 266,667 samples/s
```

If `sample_limit: 10000`, **every single target stays below the limit** and passes. That limit does **not** become a 10,000-sample quota across the whole job or whole Prometheus server. You also need `target_limit`, metric contracts, and TSDB resources.

### 2.3. What Constitutes a "Hard" Limit?

| Measure | Behavior When Exceeded | What Hard Limit Is It? |
| --- | --- | --- |
| `--query.timeout` | Query is canceled/times out at deadline | **Query execution duration** |
| `--query.max-samples` | Query fails if too many samples must be loaded into memory | **In-memory samples per query** |
| `--query.max-concurrency` | Caps concurrent query engine executions; other requests wait or time out | **Query engine concurrency** |
| API `limit=100` | Returns at most 100 result series for vectors/matrices | **Output size**, does not cut input evaluation cost |
| `sample_limit: 10000` | Whole scrape fails if post-metric-relabel samples exceed 10,000 | **Accepted samples per scrape** |
| `body_size_limit: 10MB` | Scrape fails if decompressed body exceeds limit | **Uncompressed response size** |
| `target_limit` | Exceeding targets after target relabeling → targets marked failed, not scraped | **Targets per scrape pool/job** |
| PVC 100Gi | Running out of filesystem space can crash/break Prometheus | **Storage capacity**, does not guarantee "sufficient retention" |

Setting a limit too low can cause **intentional policy-driven data loss**. Distinguish system self-protection events from an exporter genuinely going down; both can set `up=0` and leave dashboards/alerts missing samples.

## 3. User Classes and Attack Surfaces

A Prometheus architecture typically has several distinct callers and producers:

- **On-call engineers:** run PromQL to trace incidents; may open 30 days of data in Grafana.
- **Dashboard viewers:** auto-refresh panels, with many users viewing simultaneously.
- **Rule authors:** add recording/alerting rules whose queries are expensive and run periodically.
- **Application teams:** operate exporters/ServiceMonitors; may inadvertently introduce high-cardinality labels.
- **Gateway/remote-write/OTLP clients:** push data continuously and can spike suddenly.
- **Unauthorized callers:** may attempt API access if Prometheus is publicly exposed.

### 3.1. Least-Privilege Principle for Both Queries and Scrapes

A traditional standalone OSS Prometheus server does not provide a full **per-user multi-tenancy authorization/quota layer** like a dedicated query frontend. Engine query limits apply mainly across **all queries on the server**, rather than automatically allocating a 20-concurrent-query quota per team.

Therefore:

- Protect HTTP APIs with TLS, authentication, and network policies/gateways.
- Grant query or rule-modification rights only to required users/service accounts.
- Use recording rules, scoped datasource read permissions, or dedicated query frontends when multiple tenants need separate budgets.
- Restrict which ServiceMonitors/targets teams may add to shared Prometheus instances; review unstable labels.
- Keep Admin API, lifecycle API, and write receivers disabled unless there is an explicit use case and proper auth.

### 3.2. Accidental Outages Are a Realistic Threat Scenario

Consider a Grafana dashboard configured with:

```text
Time range: 90 days
Refresh: 5s
Panels: 20
Users simultaneously opening: 50
```

In the worst case, hundreds of concurrent or queued requests can hit the backend. Requests may be split, batched, or cached by Grafana, yet **you must never rely on assuming perfect caching** as an excuse to omit server-side limits.

The operational goal is **monitoring availability**: ensure the query engine retains enough headroom so critical incident queries and recording/alerting rules are never starved of CPU/RAM by ad-hoc exploration.

### 3.3. Never Judge an "Expensive Query" Solely by String Length

```promql
sum(rate(http_requests_total{job="checkout-api"}[5m]))
```

can be very cheap if there are only 20 series. Meanwhile:

```promql
count({__name__=~".+"})
```

can touch a huge number of series despite being a short expression. Cost also depends on label matchers, TSDB index structure, time ranges, range-vector windows, sample types, and query operators.

Do not measure query cost by character count or treat expression regex length as a reliable firewall. Combine **engine limits + runtime measurement + query scoping**.

## 4. Core Limits of the PromQL Query Engine

Prometheus exposes flags controlling query engine time, concurrency, and memory. These are **server-side guardrails**, not just Grafana settings.

### 4.1. `--query.timeout` — Execution Time Limit

```text
--query.timeout=30s
```

The query is canceled once the deadline expires. Current Prometheus documentation states a `2m` default for this flag, but never assume that exact value applies to every server or managed backend—read `/api/v1/status/flags`.

**Limitation:** timeout measures **wall-clock duration**, not RAM safety—nothing prevents a query from consuming huge memory or CPU during its 29 seconds before cancellation.

Setting timeouts too low can break legitimate dashboards, recording rules, and alerting rules. Measure the duration of critical workloads before lowering it.

### 4.2. `--query.max-concurrency` — Concurrent Query Executions

```text
--query.max-concurrency=8
```

Limits the number of **PromQL queries executed concurrently by the engine**. Current Prometheus docs state a default of `20`; actual running values may differ.

When many requests arrive simultaneously, active queries are capped while additional requests queue, wait, time out, or get canceled. This is not "8 queries per user" and not "8 HTTP connections"—contrast it with `--web.max-connections` (concurrent HTTP connections).

Too high: multiple concurrent queries contend for CPU/RAM/TSDB, risking OOM. Too low: long dashboard/query queues build up, causing timeouts even when each individual query is cheap.

### 4.3. `--query.max-samples` — Samples a Query Can Load into Memory

```text
--query.max-samples=1000000
```

This is a **per-query threshold** governing **how many samples the query engine can load into memory**, not:

- Total active time series in TSDB.
- Total samples ingested per day.
- Total samples per exporter.
- Final series count returned by PromQL.
- A per-tenant/per-user quota.

Current Prometheus docs publish a default of `50,000,000` samples for `--query.max-samples`; **1,000,000 in the example is a conservative test figure for illustration**, not a production recommendation.

If a query exceeds the limit, it **fails**; Prometheus does not return the first 1,000,000 samples as a partial answer. Notably, a query returning a single scalar can still fail if it must load too many input samples.

### 4.4. Sandbox Example of Running Prometheus Flags

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.timeout=30s \
  --query.max-concurrency=8 \
  --query.max-samples=1000000
```

**Never run this command against a data path already in use by another Prometheus process**; local TSDB does not support two concurrent writers. This only illustrates query flags and omits production listeners, auth, storage, and sizing.

In Kubernetes/Prometheus Operator environments, place supported flags into the **Operator/Helm configuration source**, rather than editing container args directly on the StatefulSet and expecting them to survive reconciliation.

### 4.5. Read Live Effective Values Rather Than Imagining Manifests

Prometheus HTTP API (if granted read permission):

```http
GET /api/v1/status/flags
```

Lab inspection example:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      "query.timeout": .["query.timeout"],
      "query.max-concurrency": .["query.max-concurrency"],
      "query.max-samples": .["query.max-samples"],
      "web.max-connections": .["web.max-connections"]
    }'
```

If your backend/proxy hides this endpoint, ask the platform owner to inspect flags/config in an authorized environment. **Never expose the HTTP API publicly** just for inspection convenience.

### 4.6. No Single Query Limit Replaces the Other Two

| Scenario | `timeout` | `max-concurrency` | `max-samples` |
| --- | --- | --- | --- |
| One very long-range query over few series | **Helpful** | Little effect | May not trigger |
| 50 medium queries running concurrently | Doesn't cap request count | **Helpful** | Scoped per query |
| Instant query loading millions of samples | May cancel too late | Insufficient | **Helpful** |
| Exporter emitting 1 million samples | Does not apply | Does not apply | Does not apply |
| Grafana returns 10 series computed from 200,000 series | Helpful | Helpful | Can block despite small output |

Size all three according to actual **capacity** and query priority policy. Too small disrupts rule evaluation; too high lets memory exhaust before timeout triggers.

## 5. Experimental `query-cost`: Limiting Series and Samples Read, Not Just In-Memory Samples

Current Prometheus documentation introduces an **experimental** feature:

```text
--enable-feature=query-cost
```

When enabled, Prometheus provides **query cost estimation** and reloadable limits under the `global:` section of `prometheus.yml`. Do not assume this feature exists or is enabled on older servers or managed backends.

### 5.1. Three Cost Limits in `global:`

Example **strictly for testing**:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

  # Effective only when --enable-feature=query-cost is enabled.
  query_max_series: 200000
  query_max_samples_read: 10000000
  query_max_duration: 25s
```

Meaning:

| Configuration | Meaning | Distinct From |
| --- | --- | --- |
| `query_max_series` | Number of series a query may **load/touch** before rejection under query-cost | Not the number of series returned via API `limit` |
| `query_max_samples_read` | Number of samples a query may **read from input storage** | Not identical to `--query.max-samples` (memory accounting) |
| `query_max_duration` | Wall-clock duration limit per query when enabled; can effectively override `--query.timeout` | Not an exporter scrape timeout |

Zero values for series/samples-read limits mean unlimited; `query_max_duration: 0s` falls back to `--query.timeout`. **These keys have zero effect unless `query-cost` is enabled**. Because it is experimental, schemas and behavior may change in newer releases.

### 5.2. When Is a Query Rejected?

Prometheus documents:

- The engine **rejects at execution time** once actual series/samples read cross the limit, not solely from pre-execution estimates.
- Cost-limit rejections typically return HTTP `422` with `errorType="cost_limit"`.
- Query timeouts typically return `timeout` with HTTP `503` (certain series-loading paths may surface execution/context deadline errors under HTTP `422`).
- With `query_max_duration`, the deadline applies to **every query evaluated by the engine**, including recording and alerting rules, whenever the feature is enabled.

**Never treat cost estimation as a firewall guaranteed to reject bad queries beforehand.** Estimates can overestimate or underestimate reality and are informational only. **Runtime limits perform the actual enforcement**.

### 5.3. Pre-Execution Query-Cost Estimation API

When the feature is enabled:

```http
GET /api/v1/query_cost
GET /api/v1/query_range_cost
```

Example **narrowly scoped query**:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="checkout-api"}'
```

Simulated response:

```json
{
  "status": "success",
  "data": {
    "estimate": {
      "seriesTouched": 24,
      "samplesRead": 24
    }
  }
}
```

Real values depend on your dataset. Estimation itself must enumerate index entries and inspect chunk samples: **estimation has a real cost**, occupies a query-concurrency slot, and obeys deadlines. Do not spam thousands of cost estimates as a substitute for rate limiting.

### 5.4. Per-Request API Parameters Can Tighten Ceilings, Never Raise Operator Limits

With the feature enabled and server-side ceilings active:

```http
GET /api/v1/query?query=...&max_series=1000&max_samples_read=50000&max_query_duration=5s
```

Clients can request thresholds **lower** than server ceilings; requesting higher values may cause the API to reject with `400 bad_data` rather than silently raising or clamping. These parameters **do nothing** unless `query-cost` is enabled.

Contrast this with the query API `timeout` parameter: client-supplied `timeout` also cannot exceed the effective server timeout, but exceeding the ceiling caps it per docs rather than behaving identically to the three cost parameters above.

### 5.5. Rejection Statistics and Metrics

When `query-cost` is available:

```promql
sum by (reason) (
  rate(prometheus_engine_query_rejected_total[5m])
)
```

Documented reasons include `max_series`, `max_samples_read`, and `max_duration`. This metric **is only emitted when the feature is enabled**; an empty vector on a server without the feature does not mean "zero query cost rejects."

Distribution metrics such as `prometheus_engine_query_series_touched` and `prometheus_engine_query_samples_read` also help profile workload behavior. The API offers `stats=true`/`stats=all` and `cost=true` where supported; **statistics are not hard caps**.

### 5.6. Recording Rules Are Still Queries

A recording rule:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

runs on schedule and faces the same query cost/timeout caps as interactive queries. If ceilings are set too low:

- Rule evaluations can fail.
- New recording rule samples are not written for that evaluation interval.
- Dependent alerts can miss data or fire late.
- Protecting the engine can inadvertently **degrade incident detection** if not properly validated.

Before activating stricter limits, test **all critical rule groups**, not just one lightweight sample query.

## 6. HTTP Query API: Time Range, Step, Timeout, and Output Limits

Prometheus provides:

```http
GET /api/v1/query
GET /api/v1/query_range
```

`/query` evaluates an expression at a single timestamp. `/query_range` evaluates it across multiple steps spaced by `step`; consequently, wide time ranges and fine steps multiply the number of evaluations.

### 6.1. Budget Calculation Before Running `query_range`

Approximate evaluation count (for valid start/end/step):

```text
N ≈ floor((end - start) / step) + 1
```

Examples:

| Time Range | Step | Approximate Steps |
| --- | --- | ---: |
| 1 hour | 60s | 61 |
| 24 hours | 60s | 1,441 |
| 7 days | 30s | 20,161 |
| 30 days | 15s | 172,801 |

If each step returns 1,000 series, a 30-day/15-second query **could** produce up to roughly `172,801,000` result points (assuming every series has samples throughout), even before considering missing series at individual timestamps.

**Important:** steps × series does not measure exact CPU/IO because the query engine optimizes data scans, range-vector windows overlap, and histogram samples vary in footprint. Treat this strictly as an **output-scale estimate and early warning**, never as a query-cost estimator.

### 6.2. Bounded `query_range` Example

Suppose a lab endpoint holds metrics from this illustrative window:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (service) (rate(http_requests_total{job="checkout-api"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=10s' \
  --data-urlencode 'limit=10'
```

This is a **read-only API request** using a fixed illustrative window. When practicing on another date, choose timestamps containing real authorized data; an empty result is normal if no samples exist in that window.

### 6.3. API `timeout` Can Only Tighten Server Limits

If `--query.timeout=30s`, a client sending `timeout=10s` stops sooner; sending `timeout=5m` **cannot raise** the server cap to 5 minutes. With `query-cost` enabled and non-zero `query_max_duration`, the effective server ceiling follows that configured value.

Query timeouts **do not control** scrape request timeouts (`scrape_timeout`), nor do they restrict which historical time range users *may request* (enforce range limits separately at the gateway/Grafana/backend if needed).

### 6.4. API `limit` Caps Returned Series Only

```http
GET /api/v1/query_range?...&limit=10
```

Does `limit=10` minimize cost? **No.** It **truncates the returned series count**, without causing Prometheus to read only 10 input series inside a `sum`, `topk`, or regex selector. For instant queries, it does not affect scalar/string results.

A query like:

```promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
```

returns just 5 routes, yet still must locate and compute rates for **every series matching the selector**. Nor does API `limit=5` turn that calculation into a five-series query.

### 6.5. Query Statistics Are Evidence, Not a Firewall

On supported API versions, `stats=true`/`stats=all` reports samples read/timings and potentially peak in-memory samples and series touched. With `query-cost`, `cost=true` returns estimates alongside actual costs, though estimates **do not auto-reject queries**.

Example:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  --data-urlencode 'stats=true'
```

Profile only narrowly scoped expressions in the lab. Post-execution statistics do not make it safe to let users run unconstrained queries against production TSDBs.

### 6.6. Metadata Endpoints Also Need Access Policies

These endpoints:

```http
GET /api/v1/series
GET /api/v1/labels
GET /api/v1/label/<label_name>/values
```

can scan index/metadata across huge numbers of series even without a heavy PromQL expression. Some support `match[]`, time bounds, and `limit` to narrow output; authentication, rate limiting, and timeouts remain essential at the network or query layer.

Never assume `--query.max-samples` acts as an umbrella quota across **all HTTP endpoints**. It applies specifically to the query engine; metadata endpoints and read/ingress paths need separate review.

## 7. Recognizing Expensive PromQL and Writing Leaner Expressions

No syntax blacklist separates "good vs. bad queries" completely. Cost depends on dataset size, selectors, series count, evaluation steps, range length, histograms, joins, and caching.

### 7.1. Overly Broad Selectors

Pattern **never to run blindly on large production TSDBs**:

```promql
count({__name__=~".+"})
```

It can match vast numbers of metrics. A properly scoped form:

```promql
count(
  http_requests_total{
    cluster="test-east",
    namespace="checkout",
    job="checkout-api"
  }
)
```

This merely illustrates **filtering directly in the vector selector**. If labels like `cluster`/`namespace` do not exist in your dataset, select labels that actually exist; an overly strict wrong selector returns empty.

### 7.2. Overly Long Range Vectors on High-Cardinality Metrics

An example requiring great caution:

```promql
sum(
  rate(container_cpu_usage_seconds_total[30d])
)
```

Versus short-term analysis with proper scoping:

```promql
sum by (cluster, namespace) (
  rate(container_cpu_usage_seconds_total{
    cluster="test-east",
    namespace="checkout",
    container!="",
    container!="POD"
  }[5m])
)
```

When you genuinely need a 30-day trend, swapping `30d` for `5m` alone won't answer the historical question. Instead:

- Evaluate 5m rates at reasonable `query_range` steps.
- Use recording rules or downsampled backend metrics where appropriate.
- Narrow down `cluster`/`namespace`/`service` first.
- Enforce policy limits on time range/step and benchmark cost.

**Do not preaggregate with recording rules if doing so drops labels needed for forensic investigation**; retain raw data in an appropriate protected store when required.

### 7.3. Regexes and Labels with Many Values

```promql
http_requests_total{route=~".*"}
```

matches all routes, though regex matching isn't inherently "slow" if the matched set is small. The real hazard is **high label cardinality** combined with under-scoped selectors. More targeted:

```promql
http_requests_total{
  job="checkout-api",
  method="POST",
  route=~"/checkout/.*"
}
```

Still ensure `route` holds **static route templates**, not raw URLs containing user/order IDs. If an exporter emits dynamic paths, fix instrumentation upstream rather than adding another regex.

### 7.4. Joins Without Clean Keys or High-Cardinality Many-to-Many Joins

Joining HTTP requests per route with CPU per pod can collide on keys or trigger huge fan-out:

```promql
http_requests_total * on (instance) group_left (pod) container_cpu_usage_seconds_total
```

This expression can also be **semantically broken** because `instance` on an app target is its HTTP endpoint whereas `instance` on cAdvisor is the kubelet, and both sides are raw counters with mismatched labels. Adding `group_left` does not automatically make a join valid.

A clean service-level alternative:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

paired with a service-level CPU recording rule:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Displaying them side by side often suffices—or join only after guaranteeing **one series per side on `cluster/namespace/service`**. Standardizing labels at the source lowers both query cost and miscalculation risk.

### 7.5. `topk()` and `sum()` Shrink Output, Not Input

```promql
topk(10, sum by (pod) (rate(container_cpu_usage_seconds_total[5m])))
```

still must compute CPU rates across all matching series before discovering which 10 Pods rank highest. Always:

1. Add `cluster`/`namespace`/`job` selectors upfront.
2. Keep rate windows reasonable.
3. Move repeated heavy aggregations into owned, budgeted recording rules.
4. Enforce engine limits even when final outputs contain only 10 series.

### 7.6. Subqueries and Nested Range Functions

Example:

```promql
max_over_time(
  sum by (service) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )[30d:15s]
)
```

A subquery with `15s` resolution over 30 days generates enormous evaluation steps. Final output may hold only a handful of series, yet evaluation cost stays high.

To answer "max QPS over 30 days," consider precomputing a recording rule `service:http_requests:rate5m` every 1–5 minutes and querying:

```promql
max_over_time(
  service:http_requests:rate5m{service="checkout-api"}[30d]
)
```

**Trade-off:** results reflect the recorded evaluation cadence and may differ from the exact maximum over every 15-second sub-window; document those semantics instead of claiming optimization never changes numbers.

### 7.7. Histograms, Bucket Labels, and Query Cost

A classic histogram with 20 finite buckets produces around 22 time series per label combination (`_bucket`, `_sum`, `_count`). Querying:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket{
      job="checkout-api",
      cluster="test-east"
    }[5m])
  )
)
```

can scan dozens of times more series than a counter with the same labels. Control cardinality **at instrumentation** with fewer, meaningful route/status combinations, or evaluate native histograms once your entire pipeline and versions support them cleanly and benchmarks confirm gains. Never drop `le` before calling `histogram_quantile` on classic histograms.

### 7.8. Query Optimization Means Measuring Real Work

For every important query, document:

| Attribute | Example |
| --- | --- |
| Operational question | "Checkout 5xx ratio over the last 15 minutes" |
| Scope | `cluster=test-east,namespace=checkout,job=checkout-api` |
| Query type | Instant or range |
| Range/step | 15m / 30s |
| Expected output | One series per service |
| Est. input cardinality | Pre-aggregation series count |
| Measured duration | API stats / engine metric |
| Cost/limit | Samples loaded/read; timeout; rejection reason |
| Owner | Service/platform owner |

Never extrapolate from a 10-series sandbox dataset to millions of production series and declare a 1-million-sample limit sufficient.

## 8. Dashboards, Recording Rules, and Alerting Need Separate Workload Quotas

### 8.1. Grafana Refresh Is Not Automatically Made Safe by Max Data Points

Grafana can adjust intervals/steps based on max data points and minimum intervals. Those UI settings **reduce returned data points** or query step resolution, but do not substitute for server-side CPU/RAM guardrails. A query scanning millions of series prior to aggregation remains expensive.

Practices:

- Restrict default dashboard time ranges to everyday operational needs.
- Avoid 1–5s auto-refresh across dozens of panels when scrape intervals are 30s and real-time refresh isn't required.
- Avoid repeating identical heavy subqueries across panels; share recording rules instead.
- Keep queries scoped by cluster/service/tenant; avoid opening everything via an "All" variable option.
- Enforce reverse proxy/ingress rate limiting when many users or bots can fire API calls.

### 8.2. Recording Rules Reduce Query Duplication, but Add Periodic Load

A recording rule:

```yaml
groups:
  - name: checkout-resource-budget
    interval: 60s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{
              job="checkout-api",
              cluster="test-east"
            }[5m])
          )
```

Dashboard query:

```promql
service:http_requests:rate5m{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

is typically much lighter than recomputing raw series in every panel. However:

- Rule evaluation still scans raw data **every 60 seconds**.
- Outputs add new series and TSDB storage usage.
- If the rule fails due to query limits, dashboards go stale or empty.
- If the rule drops labels distinguishing clusters/services, numbers merge incorrectly.
- A 60-second rule interval adds slight evaluation latency ahead of dashboard refreshes.

**Do:** build rules with explicit owners, expected series counts, query budgets, freshness/error checks, and failure alerts. **Don't:** create unbounded recording rules for every ad-hoc chart.

### 8.3. Alerting Is a High-Priority Workload

Suppose Prometheus handles 20 concurrent dashboard queries while evaluating alert rules every 30 seconds. If the query engine, CPU, or RAM is saturated, rule evaluations can fall behind, miss iterations, or fail under cost/time limits.

Raising limits blindly risks OOM; cutting limits blindly risks dropping P0 alerts. You need to:

1. Baseline query costs and rule evaluation durations.
2. Isolate workloads or reserve dedicated resources/instances for critical alerting at scale.
3. Constrain dashboard workloads at the gateway and use recording rules for repeated aggregations.
4. Maintain dedicated alerts for rule evaluation failures and missed iterations.
5. Test alert failure modes whenever query limits are tightened.

### 8.4. Do Not Gate Critical Alerts on Fragile Context Metrics

If an exporter fails `sample_limit`, its metrics turn missing or stale. An alert like:

```promql
(app_error_ratio > 0.05)
and on (cluster, service)
(external_cpu_pressure > 0.8)
```

turns empty whenever `external_cpu_pressure` vanishes, **silencing genuine 5xx outages**. Resource protection matters, so keep **critical application alerts independent**, pair them with dedicated alerts for missing scrapes/metrics, and treat contextual metrics purely as enrichment.

## 9. Scrape Limits: Stopping Exporters Emitting Too Many Samples or Abusive Metadata

Prometheus supports scrape limits in `global:` (defaults across jobs) and/or inside **individual `scrape_config` blocks**. Size them around normal exporter footprints plus headroom—never impose arbitrary fixed numbers across every job.

### 9.1. Job-Level Limit Configuration

Example for a **staging/test Checkout job**:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s

    sample_limit: 10000
    body_size_limit: 10MB
    label_limit: 40
    label_name_length_limit: 200
    label_value_length_limit: 1024
    target_limit: 50
    keep_dropped_targets: 100

    static_configs:
      - targets:
          - checkout-a.internal.example.org:8080
          - checkout-b.internal.example.org:8080
```

Hostnames are synthetic, and `sample_limit=10000` plus the remaining numbers are **illustrative examples**, not production benchmarks. Current Prometheus docs list `body_size_limit` and `target_limit` as **experimental**, so verify your exact version/config. Never scrape out-of-policy targets.

### 9.2. `sample_limit` — "Exceeding It Fails the Whole Scrape"

Per Prometheus documentation:

```yaml
sample_limit: 10000
```

caps the number of **samples remaining after `metric_relabel_configs`** accepted during **one scrape of one target**.

| Samples from Exporter | Samples After Metric Relabeling | Limit | Outcome |
| ---: | ---: | ---: | --- |
| 5,000 | 5,000 | 10,000 | Scrape not rejected by sample limit |
| 15,000 | 8,000 | 10,000 | Scrape not rejected by sample limit |
| 20,000 | 12,000 | 10,000 | **Entire scrape fails** |
| 10,001 | 10,001 | 10,000 | **Entire scrape fails** |

**It does not keep "the first 10,000 samples"** and is not a 10,000-sample cap across the whole job. Exceeding it can set `up=0` for that target even while its HTTP endpoint returns 200 OK; always distinguish "policy sample violation" from "service crash."

When a scrape fails, missing series eventually go stale per Prometheus semantics. Do not coerce missing data to 0, and never assume `up=0` automatically proves the exporter process is down.

### 9.3. `body_size_limit` — Decompressed Body Cap

```yaml
body_size_limit: 10MB
```

If the uncompressed response body exceeds this threshold, the scrape fails. Units such as `MB` follow Prometheus's size parser; distinguish **byte size** from sample counts and never assume a 1MB gzipped response decompresses below 10MB.

This protects against exporters returning massive expositions, especially where HTTP compression masks raw payload size in transit.

**Limitation:** `body_size_limit` does not reduce CPU spent by the exporter computing millions of labels before sending, nor does it solve upstream cardinality growth; fix instrumentation concurrently. Verify exact body-limit behavior against your version and protocol by testing.

### 9.4. `label_limit` — Maximum Labels per Sample

```yaml
label_limit: 40
```

If a sample after metric relabeling carries **more than 40 labels**, the scrape fails. It does not limit **how many distinct values** any label takes, so it is not a cardinality quota.

For instance, a metric with just 10 labels where `user_id` takes 1,000,000 values **is not stopped** by `label_limit: 40`. Fix instrumentation and enforce label-value bounds in code.

### 9.5. Label Name and Label Value Length Limits

```yaml
label_name_length_limit: 200
label_value_length_limit: 1024
```

Both limits count **UTF-8 bytes**, not Unicode character count. If any post-relabel sample has a label name or value exceeding its limit, the scrape fails.

Purpose:

- Block expositions with huge label names/values from bloating RAM/indexes.
- Catch instrumentation bugs such as stuffing raw JSON, long URLs, or exception stacks into labels.
- Protect the parser/TSDB per sample.

Still, a **short label unique per request** (`request_id="a1", "a2", ...`) can generate millions of series. Length caps never replace cardinality governance.

### 9.6. `target_limit` — Discovery / Scrape Pool Size Cap

```yaml
target_limit: 50
```

Sets the ceiling on **unique targets after target relabeling within a scrape config**. When exceeded, Prometheus marks targets unscraped/failed under policy rather than silently picking "the best 50" targets.

This protects against overly broad service discovery—such as a ServiceMonitor accidentally matching Pods across 100 namespaces instead of 1.

Never treat `target_limit` as an autoscaler or load balancer cycling through 50 targets per interval.

### 9.7. `keep_dropped_targets` — A *Different* Limit

```yaml
keep_dropped_targets: 100
```

Caps how many targets **dropped by target relabeling** Prometheus **retains in memory** for diagnostics. It is **not** the allowed active target count, does not replace `target_limit`, and never shrinks exporter responses.

In many scrape limit fields, `0` means **unlimited**; never set `0` expecting to "ban all targets/samples" when documented semantics define 0 as no limit.

### 9.8. Summary Table of Limit Enforcement Points

| Field | What It Measures / Caps | When Applied | If Exceeded |
| --- | --- | --- | --- |
| `sample_limit` | Samples per scrape | **After metric relabeling** | Entire scrape fails |
| `body_size_limit` | Decompressed response bytes | While reading scrape response | Scrape fails |
| `label_limit` | Labels per sample | After metric relabeling | Entire scrape fails |
| `label_name_length_limit` | UTF-8 bytes per label name | After metric relabeling | Entire scrape fails |
| `label_value_length_limit` | UTF-8 bytes per label value | After metric relabeling | Entire scrape fails |
| `target_limit` | Unique targets in scrape pool | After **target relabeling** | Targets marked failed/unscraped |
| `keep_dropped_targets` | Dropped targets retained for inspection | After target relabeling | Fewer dropped targets stored in metadata |
| `scrape_timeout` | HTTP scrape duration | During target scrape | Scrape fails on timeout |

## 10. Target Relabeling, Metric Relabeling, and Protection Ordering

A scrape pipeline:

```mermaid
flowchart TD
    D["Service discovery / static targets"] --> T["Target relabeling<br/>keep/drop/labels"]
    T --> TL{"target_limit<br/>and target selection"}
    TL -->|Target permitted| GET["HTTP GET /metrics<br/>scrape_timeout, body_size_limit"]
    GET --> PARSE["Parse/OpenMetrics samples"]
    PARSE --> MR["metric_relabel_configs<br/>drop/keep/map"]
    MR --> LIM["sample_limit, label limits<br/>post metric relabel"]
    LIM -->|PASS| TSDB["Append samples to TSDB"]
    LIM -->|FAIL| FAIL["Scrape failed<br/>target up=0"]
```

The diagram shows **conceptual order** and limit checkpoints, not every internal branch of every version. Key point: **dropping a target before HTTP** differs fundamentally from **dropping samples after downloading the response**.

### 10.1. Filtering Targets Before Sending Scrape Requests

Example where service discovery emits a `namespace` label:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: checkout
    action: keep
```

Works only in jobs using **Kubernetes service discovery** that emits `__meta_kubernetes_namespace`; do not copy this into `static_configs` where that meta label does not exist. Dropping early means Prometheus skips out-of-scope HTTP calls, saving network, parsing, and TSDB overhead.

Similarly, under Prometheus Operator, scope ServiceMonitor/PodMonitor selectors and namespaces **before** scrape jobs are even generated; never discover 1,000 unwanted targets and expect `metric_relabel_configs` to fix everything later.

### 10.2. Filtering Metrics After Downloading the Exposition

Suppose an exporter emits noisy debug metrics that should not be stored:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
```

This reduces **appended samples** and helps keep the post-relabel count below `sample_limit`. However, Prometheus must still issue the request, download the body, decompress, and parse every sample prior to metric relabeling.

If an exporter returns a 200 MB exposition and you drop 99% of its metrics:

- TSDB stores fewer samples.
- **Network traffic, exporter CPU, and parser/allocation overhead stay high**.
- `body_size_limit` can fail the scrape **before metric relabeling even runs**.

The real fix is **disabling debug metrics or dynamic-label instrumentation at the exporter**, or splitting endpoints cleanly by scope.

### 10.3. `labeldrop` Can Create Collisions

Consider:

```text
http_requests_total{service="checkout",instance="pod-a",route="/pay"} 100
http_requests_total{service="checkout",instance="pod-b",route="/pay"} 200
```

If you drop `instance` prior to ingestion:

```yaml
metric_relabel_configs:
  - regex: instance
    action: labeldrop
```

both targets collapse into **identical metric name + label sets**, causing duplicate/out-of-order samples or corrupted totals. **Never drop identifying labels** solely to trim cardinality across genuinely distinct sources.

Preserve instance identity and aggregate **at query time**:

```promql
sum by (service, route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Alternatively, preaggregate safely at the source with clear ownership rules—never strip raw identity arbitrarily.

### 10.4. `up` and Self-Generated Scrape Metrics

Metrics like `up`, `scrape_duration_seconds`, and `scrape_samples_scraped` are **generated by Prometheus about the scrape itself**, not parsed from exporter payloads. `metric_relabel_configs` operates on exposition samples and **is not a reliable filter to strip `up` or these self-scrape metrics**.

This helps during incidents: an exporter can fail `sample_limit`, yet target health and scrape telemetry remain available to diagnose why.

### 10.5. Choosing Limits from Baselines and Headroom

Suppose an exporter normally returns 6,000–7,000 samples, peaking legitimately at 8,200 after rollout. A 10,000 ceiling gives initial headroom, yet:

- Organic growth to 11,000 causes scrape failures and data loss.
- A dynamic-label bug spiking from 7,000 to 900,000 should trigger protection and remediation.
- If a release legitimately adds metrics or buckets, review evidence and adjust budgets intentionally.

**Workflow:** measure per-target baseline, p95/p99 sample counts, and byte sizes → set SLO/peak budgets → test limits in staging → test exporter/cardinality changes → monitor violations → roll out gradually with rollback ready.

## 11. Exporter Cardinality Budgets: Preventing Explosions Before Samples Are Emitted

A time series is uniquely keyed by **metric name + label set**. Per-scrape sample caps and length bounds help, but most TSDB meltdowns originate from **combinatorial growth of label values**.

### 11.1. Math Example with an HTTP Histogram

Suppose Checkout instruments a classic request-duration histogram with:

```text
Pods                 = 40
HTTP methods         = 4
Status codes         = 6
Route templates      = 12
Finite bucket counts = 10
```

If every combination receives traffic:

```text
40 × 4 × 6 × 12 = 11,520 label combinations
(10 finite buckets +Inf bucket + sum + count) = 13 series/combination
Theoretical total = 11,520 × 13 = 149,760 series
```

**Note:** classic histograms include a `_bucket{le="+Inf"}` series beyond finite boundaries, plus `_sum` and `_count`, so count buckets carefully. This is an illustrative upper bound; real workloads may leave sparse combinations empty, add more labels, or adopt native histograms.

At 30s scrapes, if all 149,760 series came from one target, `sample_limit=10000` would fail that scrape. If those 40 Pods are **40 distinct targets**, each serves roughly `4 × 6 × 12 × 13 = 3,744` samples—meaning **every target passes `sample_limit`**, while aggregate ingestion still hits:

```text
149,760 / 30 ≈ 4,992 samples/s
149,760 × 2,880 scrape cycles/day ≈ 431.3 million samples/day
```

Thus **per-target limits never substitute for an aggregate ingestion budget**.

### 11.2. Labels That Are Dangerous Even When Very Short

```text
request_id="a1", "a2", ..., "z9"
user_id="1001", "1002", ...
session="1", "2", ...
url_path="/orders/123", "/orders/124", ...
```

A label only a few bytes long can still spawn millions of distinct values. `label_value_length_limit: 1024` will not stop it; `sample_limit` only drops a target once a single scrape breaches the threshold—and the exporter still wastes resources constructing huge payloads.

Recommendations:

- Use **route templates** such as `/orders/{orderId}`, never raw URLs.
- Keep unique IDs inside authorized traces, logs, or exemplars.
- Never copy unnormalized/unallowlisted user input into labels.
- Define value/series budgets per service and metric family.
- Audit metrics combining high bucket counts with redundant labels.
- Track series churn across releases, not just static active series.

### 11.3. Fix at the Source Before Raising Limits

Priority order:

1. **Remove unsuitable labels** in instrumentation libraries.
2. **Replace raw paths with route templates**, normalize error/status categories.
3. **Trim histogram bucket counts** where SLA/precision permits and tests validate.
4. **Separate debug metrics** onto dedicated endpoints/instances with distinct policies.
5. **Preaggregate at the source or via recording rules**, preserving true identity.
6. Use metric relabeling and scrape guardrails as secondary defense layers.
7. **Raise limits** only after verifying legitimate need and available cluster capacity.

### 11.4. Broken Ways to "Shrink Cardinality"

| Approach | Problem |
| --- | --- |
| `labeldrop(instance)` across multiple Pods | Collides distinct targets into identical series |
| Merging `cluster` labels across clusters | Corrupts identity, double-counts, or drops attribution |
| Dropping `le` on classic histograms | Makes quantile calculation impossible |
| Collapsing every error type into one constant | May blind root-cause diagnostics |
| Setting ultra-low `sample_limit` to "lighten TSDB" | Causes failed scrapes and loses vital metrics |
| Enabling OTel `promote_all_resource_attributes` | Multiplies label churn and risks metadata leaks |

**Proper goal:** cut **wasteful cardinality** without erasing real distinction between independent data sources.

## 12. Service Discovery, Federation, and Push Ingestion: Never Confuse Limit Layers

### 12.1. Service Discovery Can Multiply Targets Unexpectedly

Suppose a Kubernetes ServiceMonitor previously selected only namespace `checkout`, then gets edited to select all namespaces. Scraping 20 services × 40 pods jumps targets to 800 against a 50-target budget.

Controls needed:

- Restrict namespace/Service/Pod selectors and RBAC on who can edit monitors.
- Set `target_limit` per job after target relabeling as a fail-safe.
- Inspect generated `scrape_configs` and discovered target counts after changes.
- Watch Prometheus CPU, memory, and TSDB metrics before and after rollout.

Never treat `target_limit` as governance: once exceeded, the job breaks rather than politely picking the 50 most important targets.

### 12.2. Federation Is One Scrape Target Whose Response Can Be Massive

A federation job:

```yaml
scrape_configs:
  - job_name: federate-infra-checkout
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    body_size_limit: 20MB
    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",namespace="checkout"}'
    static_configs:
      - targets: ['infra-prometheus.monitoring.svc:9090']
```

It scrapes just one HTTP target, yet `/federate` can return **vast numbers of time series** from the upstream TSDB. `sample_limit` and `body_size_limit` remain crucial, paired with very specific `match[]` selectors. Never write wildcard metric selectors and assume "only one scrape target means light load."

**Security note:** client-side `match[]` is not an ACL on the upstream Prometheus. If the source exposes broad access, another caller can pass wider selectors. Restrict network, authentication, and tenancy on the source or via a gateway.

### 12.3. Push Receivers Bypass `scrape_config` Limits

If Prometheus enables:

```text
--web.enable-remote-write-receiver
--web.enable-otlp-receiver
```

it exposes **POST** ingestion endpoints. Clients can push samples directly into TSDB outside scraping:

```text
/api/v1/write
/api/v1/otlp/v1/metrics
```

**Never assume** `sample_limit`/`body_size_limit` inside `scrape_configs` protects these POST receivers. You must:

- Enable receivers only when explicitly required.
- Enforce auth, TLS, private networking, and allowed source restrictions.
- Configure payload limits, ingest quotas, and rate limits at the gateway/receiver/backend per product capability.
- Monitor accepted/rejected samples, TSDB Head series, WAL/storage, and OOO errors.
- Evaluate multi-tenancy needs; standalone single-instance Prometheus does not provide isolated quotas per user/tenant.

### 12.4. Remote Write Sender Queues Do Not Fix Receiver Overload

A sender queue/retry buffer bridges transient network blips, but if the **receiver stays overloaded**:

- Queue lag and backlogs build up.
- WAL retains pending data, creating disk pressure.
- Receivers still need proper capacity and limits.
- Cranking up sender shards/retries blindly hammers the receiver even harder.

Evaluate the whole pipeline end-to-end: instrumentation → Collector/scrape/remote write → backend → query; **no single limit protects everything**.

## 13. Network, Auth, and API Exposure: Protect Before Queries Execute

### 13.1. Never Expose Prometheus HTTP APIs Publicly by Default

OSS Prometheus query and status endpoints reveal rich infrastructure topology, resource labels, service versions, and sometimes sensitive labels if instrumentation errs. Broad API exposure also invites arbitrary expensive queries.

Production posture:

1. Restrict access via private networks, Kubernetes NetworkPolicies, or firewalls.
2. Require TLS and authentication at a reverse proxy or Prometheus web config where supported.
3. Grant read-only query identities to viewers—never configuration/admin powers.
4. Enforce per-user/IP/service rate limits and time-range/query-cost quotas where supported by the query layer.
5. Cap request body sizes, query URL lengths, and gateway concurrency/connection pools.
6. Audit sensitive query traffic responsibly in compliance with privacy policies.

### 13.2. Flags Not to Enable Without Strong Justification

```text
--web.enable-admin-api
--web.enable-lifecycle
--web.enable-remote-write-receiver
--web.enable-otlp-receiver
```

Each serves specialized admin, lifecycle, or POST-ingestion functions. **Read-only querying never requires these flags**. Leaving them enabled without strict segmentation and authorization opens data modification, deletion, or push-flooding vectors.

### 13.3. Reverse Proxies Can Rate Limit, but Do Not Replace Engine Limits

Suppose a gateway enforces:

```text
User/team:                 checkout-oncall
Allowed query requests:    30/minute
Maximum HTTP body:         32KB
Maximum active connections: 8
```

This is an **illustrative policy**, not a built-in Prometheus setting. It stops request spamming, yet **a single** PromQL expression can still exhaust resources. Pair it with engine timeouts, max-samples, and experimental cost limits where available.

Conversely, `--query.max-concurrency=8` limits the query engine **globally**, ignoring user/tenant identity. One team saturating all 8 slots starves everyone else. In multi-team environments, look into admission control and fair scheduling in a query frontend/gateway, and separate critical monitoring workloads if needed.

### 13.4. HTTP Connection Limits Are Not PromQL Concurrency

Prometheus provides `--web.max-connections` and `--web.read-timeout` in current CLI flags. These safeguard HTTP networking, not PromQL execution cost.

| Limit | Stops | Does Not Stop |
| --- | --- | --- |
| `--web.max-connections` | Concurrent TCP/HTTP connections | One expensive query arriving over a valid connection |
| `--web.read-timeout` | Slow request reads / idle connections | Long PromQL evaluation time once read completes |
| Gateway per-user rate limit | Rapid request flooding from an identity | One massive single query |
| `--query.max-concurrency` | Concurrent query engine executions | HTTP connection counts; per-user fairness |
| `--query.max-samples` | In-memory samples loaded per query | Oversized scrapes or exporter payloads |

### 13.5. Treat Exporter Endpoints as Untrusted Input Too

Even internal exporters can develop bugs, leak label values, dump JSON into labels, or have cardinality inflated by external callers. Scrape only **approved targets**, enforce TLS/auth where needed, restrict Prometheus Pod egress via NetworkPolicy, and bound scraped paths/targets.

Never turn service-discovery labels into arbitrary user-controlled scrape URLs or proxy targets without strict validation: because Prometheus performs outbound HTTP requests across internal networks, letting untrusted teams declare arbitrary scrape targets or probe parameters creates **SSRF or internal network scanning** risks.

### 13.6. Query Logs and Privacy

Prometheus supports `global.query_log_file` to log executed queries. While helpful for diagnosing slow queries:

- Logged expressions can contain service identifiers, tenant labels, or leaked sensitive literals from flawed queries/labels.
- Log files consume disk space and generate I/O.
- Read access, retention, and log rotation must be restricted.
- Avoid unrestricted logging of tokens, cookies, or full HTTP bodies at gateways.

Never enable always-on verbose query logging globally without clear purpose and ownership; favor scoped or temporary diagnostics under approved workflows.

## 14. Prometheus Operator / Kubernetes: Enforcing Limits per Team

When running under **Prometheus Operator**, configuration lives in **Prometheus Custom Resources (CRs)**, `ServiceMonitor`/`PodMonitor`/`ScrapeConfig`/`Probe` objects, and Helm/GitOps manifests—not directly edited `prometheus.yml` files.

### 14.1. ServiceMonitor-Level Limits

Example lab `ServiceMonitor`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s

  sampleLimit: 8000
  targetLimit: 30
  labelLimit: 30
  labelNameLengthLimit: 200
  labelValueLengthLimit: 1024
  bodySizeLimit: 8MB
```

**Prerequisite:** your CRD, Operator, and Prometheus versions must support these fields; label-length and body-size fields have **minimum version requirements** and must not be pasted into older clusters without verifying via `kubectl explain servicemonitor.spec`. `metrics` refers to a **Service port name**, not an arbitrary numeric port.

These limits apply to scrape jobs generated from that `ServiceMonitor`. Note that the `ServiceMonitor` selects target **Services**, while the `Prometheus` CR must itself select the `ServiceMonitor` via matching labels/namespace selectors.

### 14.2. Enforced Policies on the Prometheus CR

On a multi-team Prometheus, letting individual teams set `sampleLimit: 0` defeats guardrails. The Operator supports **enforced limits** so platform owners cap teams:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  enforcedSampleLimit: 15000
  enforcedTargetLimit: 60
  enforcedLabelLimit: 40
  enforcedBodySizeLimit: 12MB
```

This is an **illustrative snippet of Operator enforced fields**, not a complete Prometheus CR. Typically, a `ServiceMonitor` limit lower than the enforced ceiling stays as-is, while a higher setting gets clamped down to policy. Because **exact precedence across global, per-object, enforced fields, and versions varies** (notably pre- vs. post-Prometheus 2.45), verify your exact Operator API reference, CRD schema, and **generated Prometheus config**.

**Never interpret** `enforcedSampleLimit: 15000` as 15,000 samples total across the cluster. It enforces per-scrape-config/per-target limits per Prometheus semantics; aggregate ingest rates must still be monitored separately.

### 14.3. Query Flags in the Operator Are Not ServiceMonitor Fields

`--query.max-samples` and `--query.max-concurrency` belong to the **Prometheus server process**, not `ServiceMonitor.spec.sampleLimit`. When additional CLI flags are supported by your Operator version, platform admins may configure `Prometheus.spec.additionalArgs`:

```yaml
spec:
  additionalArgs:
    - name: query.timeout
      value: 30s
    - name: query.max-concurrency
      value: "8"
    - name: query.max-samples
      value: "1000000"
```

**Warning:** this is a **partial snippet** to merge carefully; some flags may already be managed by Operator fields or unsupported by your binary version. The Operator may **refuse to reconcile conflicting args**. Never place these in `ServiceMonitor` or hand-edit StatefulSet container args. Inspect Helm chart values / Operator API docs, rendered StatefulSet args, and `/api/v1/status/flags` post-rollout.

### 14.4. Enabling `query-cost` Under Operator Requires Two Separate Steps

To adopt experimental `query-cost`:

1. **Enable the feature flag** on the Prometheus binary (via supported Operator mechanisms such as `enableFeatures`/`additionalArgs` if compatible with your version).
2. **Declare `global.query_max_*` limits** inside the Operator-managed Prometheus configuration cleanly.

Merely adding `query_max_series` to an unmanaged file that Prometheus never loads **does nothing**; enabling the feature flag while leaving limits at `0` enforces no series/samples-read cap either. Because the Operator renders configuration from CRDs, verify **your exact Operator/Helm version's field support** rather than breaking ownership by editing Operator-generated Secrets directly.

Rule groups are also constrained by query-cost caps; validating **rule evaluations** is mandatory during rollout.

### 14.5. Pair Scrape Guardrails with Access Control on Monitors

If a team can create a `ServiceMonitor` matching every namespace or add arbitrary URLs inside `ScrapeConfig`, they can explode targets or point scrapes at unintended endpoints. Therefore:

- Restrict `ServiceMonitor`/`PodMonitor`/`ScrapeConfig` create/update RBAC per namespace.
- Enforce admission policies or GitOps reviews on selectors, `metricRelabelings`, and endpoints.
- Narrow `serviceMonitorSelector` and `serviceMonitorNamespaceSelector` on the Prometheus CR.
- Apply `enforcedSampleLimit`/`TargetLimit`/`BodySizeLimit` as safety nets.
- Track discovered target counts and failed scrapes after every change.
- Keep Kubernetes egress `NetworkPolicy` blocking unauthorized scrape destinations.

**Never let individual teams disable enforced limits** on a Prometheus shared with high-priority services; budget increase requests require platform owner review.

### 14.6. Prometheus Pod Resources and Storage

A Prometheus CR may specify:

```yaml
spec:
  resources:
    requests:
      cpu: "1"
      memory: 4Gi
    limits:
      memory: 8Gi
  retention: 15d
  retentionSize: 70GB
  storage:
    volumeClaimTemplate:
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: standard
        resources:
          requests:
            storage: 100Gi
```

These are **demo budget figures**, not production sizing recommendations. Kubernetes memory limits protect the node from runaway Pods, yet hitting the limit triggers **OOMKilled** and interrupts monitoring. CPU requests/limits must accommodate query + scrape + compaction peaks; CPU throttling triggers query timeouts and missed rule evaluations.

Memory caps never substitute for cardinality and query budgets. With HA replicas, each replica normally scrapes and stores its own dataset copy, so size PVC/RAM/CPU across the entire topology.

### 14.7. Verify Operator Reconciliation

In a cluster with read-only permissions:

```bash
kubectl -n monitoring get prometheus observability -o yaml
kubectl -n apps get servicemonitor checkout-api -o yaml
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods
kubectl -n monitoring get pvc
```

Then confirm on the live Prometheus runtime:

```http
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/targets
GET /api/v1/rules
```

If Helm values state `sampleLimit=8000` yet generated config shows `sample_limit: 0` or omits the job, **the policy is not verified active**. Declarative manifests and runtime targets must align.

## 15. RAM, CPU, TSDB, and Retention Limits: Post-Ingest Defense Layers

### 15.1. Memory Scales with Head Series and Query Allocations

Prometheus uses memory for:

- TSDB Head series, labels/chunks, symbol tables, and indexes.
- Query execution (range vectors, joins, aggregations, histograms).
- Scrape parsing, buffering, and service discovery metadata.
- Recording rules and runtime housekeeping.

Hence even with a low `--query.max-samples`, TSDB Head can still bloat from **ingestion cardinality**. Conversely, even with modest Head series, scanning 30 days of histograms in one query can spike query heap. Track **both metrics families independently**.

### 15.2. Time and Size Retention Are Not Hard RAM Caps

In modern Prometheus configurations, TSDB retention can be set via:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 70GB
```

alongside the configured TSDB path/PVC. Note this YAML block reflects **newer Prometheus config syntax**; under Prometheus Operator use the CR `retention`/`retentionSize` fields so the Operator generates flags/configs matching your binary version.

Key caveats:

- Time retention deletes blocks only when eligible after block boundaries/compaction.
- Size retention governs **TSDB blocks**, excluding portions of WAL, Head, snapshots, or temporary compaction files.
- A low `retentionSize` can purge blocks earlier than 15 days; it never guarantees 15 full days remain available.
- If disk fills before retention/compaction frees space, Prometheus can still crash.
- Retention cannot prevent an exporter from spawning millions of active series in a few minutes.

**Never treat "cutting retention to 1 day" as the primary fix for ingestion memory spikes caused by label churn.**

### 15.3. CPU and I/O Can Bottleneck Before RAM

CPU/I/O-intensive paths include:

- Decompressing and parsing huge exporter payloads.
- Regex label matchers and PromQL joins.
- Reading disk TSDB blocks over long query ranges.
- WAL writes during sample-rate spikes.
- TSDB compaction and remote-write shipping.

CPU throttling elevates `scrape_timeout` and query timeouts even with free memory. Slow disk IOPS delays queries and compaction, building backlogs. Monitor **all resource dimensions**, not just bumping memory limits on every HTTP 503.

### 15.4. HA and Sharding Are Capacity Designs, Not Quotas

Under Prometheus Operator:

- `replicas: 2` typically runs two copies scraping identical targets for HA; **total scrape/TSDB footprint doubles**.
- `shards: 2` splits targets across shards, cutting per-instance ingest load without providing HA on its own.
- Query layers merging multiple replicas/shards require deduplication and identity-safe aggregation.

Doubling replicas does not neutralize a **broken dynamic-label exporter**: every replica still ingests the bad cardinality. Fix the exporter and enforce budgets.

### 15.5. Why Workload Prioritization Matters

When a single Prometheus server handles all of these together:

```text
Critical on-call alerts
Ad-hoc developer queries
Auto-refreshing Grafana dashboards
Large reports/backfills
Experimental OTel exporters
```

one noisy workload class can degrade all others. Beyond per-query caps, consider:

- Isolating **critical alerting Prometheus** instances from exploratory queries.
- Adopting a query frontend with per-user/per-tenant fairness on supported backends.
- Offloading multi-week historical scans to dedicated long-term query tiers.
- Placing experimental exporters on staging/quarantined receivers with strict quotas.
- Preserving HA while budgeting capacity per replica and failover state.

No single `--query.max-samples` value works universally when workload mixes shift.

## 16. Measuring Real Limits: Health, Cost, and Alerting Signals

An effective policy tracks **both sides**:

1. Does it **stop runaway workloads** before Prometheus fails?
2. Does it avoid **dropping legitimate metrics/alerts** or creating false app-down alarms?

### 16.1. What a "Query Protection" Dashboard Should Include

| Column | Meaning | Signal Examples |
| --- | --- | --- |
| Query concurrency | Active / queued queries | `prometheus_engine_queries` and related engine metrics if exposed |
| Query duration | Query p95/p99 and timed-out requests | Prometheus engine duration / HTTP metrics, gateway telemetry |
| Query rejection | Queries blocked by cost limits | `prometheus_engine_query_rejected_total` when `query-cost` enabled |
| Samples loaded/read | Query work vs. budgets | API stats, query-cost distributions, peak samples |
| Rule evaluation | Failed or missed critical rules | `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total` |
| TSDB Head | Active series / Head scale | `prometheus_tsdb_head_series` |
| Ingest rate | Samples appended per second | `prometheus_tsdb_head_samples_appended_total` |
| Scrape health | Failing targets | `up` and Targets API |
| Scrape volume | Samples pre/post metric relabeling | `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling` |
| Scrape duration | Proximity to `scrape_timeout` | `scrape_duration_seconds` |
| Disk/PVC | Free capacity, WAL/blocks | Filesystem / node_exporter / kubelet metrics per environment |
| Auth/rate limit | Gateway-rejected requests | Reverse proxy/ingress metrics and audit logs |

Exact metric names vary with Prometheus version, flags, and scrape configuration. Verify that **Prometheus is actually scraping its own internal metrics** before writing alerts referencing those names.

### 16.2. Monitoring Active Series

```promql
prometheus_tsdb_head_series
```

If a deployment drives Head series from 500,000 up to 2,000,000, suspect a label change, churn, or target proliferation rather than assuming traffic grew 4×.

Track recent peaks:

```promql
max_over_time(prometheus_tsdb_head_series[1h])
```

Compare before and after deployment on the same Prometheus instance/shard; never add Head series from two HA replicas and treat the sum as unique metrics.

### 16.3. Estimating Ingest Rate

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

This reflects sample append rate into the instance's Head. Target growth or new exporter labels raise it. By itself it **does not identify the offending target/job**; combine it with per-job scrape metrics, TSDB status, and deploy history.

### 16.4. Monitoring Sample Volume per Target

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Per-target 1-hour p95:

```promql
quantile_over_time(
  0.95,
  scrape_samples_post_metric_relabeling{job="checkout-api"}[1h]
)
```

With `sample_limit=10000`, an early **near-threshold warning** might look like:

```promql
scrape_samples_post_metric_relabeling{
  job="checkout-api"
} > 9000
```

A 90% threshold is purely an **early-warning example**. Once a scrape actually fails the sample limit, sample metrics may change or disappear per scrape semantics; **never rely exclusively on a ">90%" alert**. Pair it with `up` and Targets `lastError`/logs.

### 16.5. Watching Scrape Timeout Headroom

```promql
scrape_duration_seconds{job="checkout-api"} > 8
```

Assuming `scrape_timeout=10s`, this warns when scrapes near timeout. It does not prove immediate exporter failure, but signals investigating network latency, exporter speed, payload bytes, or parsing load. Never bump timeouts to 60s while leaving `scrape_interval=30s`; align cadence, capacity, and policy together.

### 16.6. Query-Cost Rejection Metrics

When the experimental feature is active:

```promql
sum by (reason) (
  increase(prometheus_engine_query_rejected_total[15m])
)
```

Rising counts indicate:

- `max_series`: queries touching too many series relative to budget.
- `max_samples_read`: queries scanning too many samples.
- `max_duration`: queries exceeding the query-cost duration ceiling.

These classify rejections **by reason**, without attributing which user sent the query. For team/user attribution, rely on gateway access/audit logs or a tracing-enabled query frontend under proper privacy governance.

### 16.7. Rule Evaluation Failures / Missed Iterations

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Tightening `--query.max-samples` or `query_max_series` can break previously working rules. Monitor this **closely**, because failed rules impair alerting—not merely dashboards.

### 16.8. Detecting Over-Budget Exporters via Target Failures

```promql
up{job="checkout-api"} == 0
```

Remember `up=0` only signals a failed scrape—whether from network, HTTP, parsing, timeout, sample, label, or body limits. Inspect `/api/v1/targets?state=active` and `lastError` to pinpoint the cause.

When a job disappears or targets vanish from discovery, `up` may turn **absent rather than 0**. `absent(up{job="checkout-api"})` detects only when *the entire* scoped group vanishes, not individual missing targets; catching single missing targets requires an inventory or expected-target check.

### 16.9. Guardrail Metrics Need Explicit Owners

Every limit needs:

```text
Policy owner        : Platform Monitoring
Service owner       : Checkout
Limit scope         : scrape job / engine instance / API gateway
Baseline            : measured metrics
Warning threshold   : headroom, p95/p99
Failure threshold   : enforced limit
Expected failure    : scrape fail / query error
Incident response   : alert route, rollback, owner
Review cadence      : post-change and periodic
```

Never "set and forget" because cardinality, traffic, SDK releases, dashboards, and querying teams evolve continuously.

## 17. Tiered Runbook When Prometheus Slows Down, Rejects Queries, or Fails Scrapes

```mermaid
flowchart TD
    A["Prometheus query slow<br/>or metrics missing"] --> B{"Query API returning errors?"}
    B -->|422 cost_limit / timeout| C["Check engine/query-cost ceilings<br/>expression, time range, series scope"]
    B -->|No| D{"Scrape target UP?"}
    D -->|No| E["Check /targets.lastError<br/>sample/label/body/timeout/target limit"]
    D -->|Yes| F{"Expected metrics really present?"}
    F -->|No| G["Exporter exposition, metric relabel<br/>labels, staleness, push path"]
    F -->|Yes| H{"TSDB/CPU/RAM/Disk healthy?"}
    H -->|No| I["Head series, query load, WAL,<br/>compaction, PVC/cgroup"]
    H -->|Yes| J["Check Grafana step/time range,<br/>recording rules, and gateway"]
```

### 17.1. Scenario A — Queries Return Timeout or Cost Limit

**Step 1: classify the error code.**

- Under experimental `query-cost`, `422 cost_limit` typically reflects breaching `query_max_series` or `query_max_samples_read`.
- `503 timeout` typically signals deadline expiration; some data-loading paths surface HTTP `422 execution: context deadline exceeded`.
- HTTP 400 can indicate bad syntax/`bad_data` or a client supplying `max_series`/`max_samples_read` above server ceilings (when `query-cost` is enabled).

**Step 2: reduce query cost properly.**

1. Add `cluster`/`namespace`/`service`/`job` label matchers.
2. Shorten the time range or raise `step` appropriately for the use case.
3. Reduce unnecessary range-vector/subquery resolution.
4. Move long historical reports onto a higher-capacity query backend.
5. Use recording rules for repeated aggregations; quantify interval accuracy trade-offs.
6. Verify rule evaluations—never raise limits 100× just to "make one query succeed."

**Step 3:** compare API stats/costs against baselines and verify critical dashboards and alerts stay healthy afterward.

### 17.2. Scenario B — Exporter Returns HTTP 200 Yet `up=0`

Inspect the Targets API:

```http
GET /api/v1/targets?state=active
```

Check `scrapeUrl`, `lastError`, and `lastScrapeDuration` for the affected target:

| `lastError` / Symptom | Likely Cause |
| --- | --- |
| Sample limit exceeded | Samples post metric relabeling exceed budget |
| Body size exceeded | Decompressed exposition exceeds byte cap |
| Label limit/length violation | A post-relabel sample has too many or overly long labels |
| Context deadline exceeded | Scrape timeout; slow exporter or network |
| HTTP 500 | Exporter internal error; unrelated to sample limit |
| TLS/authorization error | Invalid credentials, certificate, or policy |
| Target dropped/not discovered | Selector or target relabeling issue, not necessarily exporter crash |

**Do not blindly raise all limits first.** Check recent exporter deploys and label cardinality spikes, roll back buggy instrumentation if needed, and preserve an independent health view.

### 17.3. Scenario C — A Job Loses Targets After a Discovery Change

After widening a `ServiceMonitor` scope:

- Compare discovered targets **before vs. after target relabeling**.
- Inspect `target_limit` and target failures.
- Verify namespace/Service labels and permissions.
- Narrow selectors back if a CR unintentionally matched the whole cluster.
- Assess whether one over-budget job impacted important targets.

Never expect Prometheus to pick "the 50 highest-priority targets" when `target_limit=50` triggers.

### 17.4. Scenario D — Prometheus Pod OOMKilled Despite Low Query Timeout

Inspect:

1. Spikes in TSDB Head series and appended samples.
2. Unusual sample/label churn in specific scrape jobs.
3. Active queries and peak query memory—whether many ran concurrently.
4. Memory cgroup limits, node memory pressure, and CPU throttling.
5. Whether WAS/caches/query backends share pressure—do not infer from one chart alone.

Timeouts cannot stop Head memory exhaustion caused by ingestion explosions. Without global series governance, fix noisy exporters/scrape scope and scale or partition workloads cleanly.

### 17.5. Scenario E — Tightening Query Limits Silences Alerts

If dashboards become snappier while an important recording rule starts failing:

- Inspect `prometheus_rule_evaluation_failures_total` and rule group errors.
- Review old vs. new limit values.
- Measure the rule's input series/samples via stats/cost in a lab.
- Narrow the rule's scope/preaggregates or increase budgets cautiously with reviewed headroom.
- Maintain independent alerts on rule evaluation failures and missing data.

**Never** equate "no firing alerts" with "system healthy" while rule evaluations are failing.

### 17.6. Scenario F — Grafana Refreshes Cause a Query Backlog

- Check panel time ranges, steps, refresh intervals, and polling rates.
- Identify top requesting users/teams from gateway logs.
- Pause or slow low-priority dashboards via UI/gateway policy.
- Add caching or recording rules where suitable while keeping server-side query limits active.
- Ensure critical on-call dashboards and rules maintain protected query capacity.

### 17.7. Scenario G — After Enabling Remote Write / OTLP Receivers, TSDB Grows Without Scrape Changes

This points to ingestion arriving over the **push path**:

- Verify enabled receiver flags and network/auth controls.
- Inspect ingest samples/s, Head series, and WAL/OOO metrics.
- Identify active senders, tenants, and duplicate writers.
- Throttle or block runaway sources via gateway/receiver policy.
- **Never** adjust scrape `sample_limit` expecting POST ingestion to stop.

### 17.8. Scenario H — Blocking a Bad Exporter Causes Dashboards to Show 0% CPU

Because the failing exporter leaves contextual metrics missing/stale, a dashboard expression containing `or vector(0)` renders CPU = 0.

This is **semantically false**: "no samples" ≠ "zero." Configure dashboards to show No Data/Unknown properly, alert separately on exporter guardrail failures, and never let a failing auxiliary metric mask a P0 app outage.

### 17.9. Troubleshooting Decision Table

| Symptom | Where to Check | Do First | Never Do |
| --- | --- | --- | --- |
| Query 422 cost limit | Engine flags, global query-cost config, API stats | Scope query/rule; review budget | Raise limits to infinity |
| Query 503 timeout | Range/step, CPU/IO, concurrency | Measure cost + widen step | Increase timeout while RAM is full |
| HTTP 200 scrape yet `up=0` | Targets `lastError` | Inspect sample/body/label limits | Assume app crashed immediately |
| `up=1`, metric missing | Raw exporter + metric relabeling | Inspect schema/labels/staleness | Coerce missing to 0 blindly |
| Sample volume rising | Per-job/target scrape metrics | Inspect recent releases/label churn | Raise `sample_limit` first |
| Sudden target surge | Discovery/relabeling/`target_limit` | Narrow selectors | Accept cluster-wide scraping |
| Head memory climbing | `prometheus_tsdb_head_series` | Fix cardinality at source | Only lower query timeout |
| Disk pressure | PVC, WAL, blocks, compaction | Size ingest/retention/headroom | Delete PVC without backups |
| Recording rules failing | Rule evaluation metrics + query errors | Optimize or adjust budgeted limits | Ignore broken critical alerts |
| Remote-write sender lag | Queue lag/receiver quotas | Balance sender vs. receiver capacity | Increase sender concurrency blindly |
| Customer IDs leaked in labels | Source instrumentation + API access | Stop source, restrict access, remediate | Treat query logs as access control |

## 18. Safe Verification Lab: Testing Limits Without Destructive Queries

**Objective:** against a lab Prometheus or **read-only cluster**, inspect version, flags, config, query API, scrape volumes, TSDB Head, and rule health; predict limit behavior via **paper scenarios**, never executing a 30-day scan across a live production TSDB or forcing an exporter to dump millions of samples.

### 18.1. Lab Fixtures and Boundaries

Assumptions:

```text
Prometheus lab URL:      http://127.0.0.1:9090
Target job to inspect:   checkout-api
Cluster:                 test-east
Namespace:               checkout
Normal samples/scrape:   6,000–7,000 / target
Staging sample_limit:    10,000
Staging timeout:         30s
Staging max-concurrency: 8
Staging max-samples:     1,000,000
```

These are **illustrative fixtures**, not claims about any real running server. If practicing against a production cluster, run **strictly read-only, narrowly scoped queries** and observe existing configuration; changing limits, restarting processes, generating synthetic load, or modifying access controls requires separate owner approval.

### 18.2. Step 1 — Confirm Target Server and Version

In an authorized lab:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
```

Record the Prometheus version and endpoint. Under Operator, also record the Prometheus CR/chart/backend version; never apply docs from a newer release to an older instance without cross-checking.

### 18.3. Step 2 — Read Active Query Flags

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      "query.timeout": .["query.timeout"],
      "query.max-concurrency": .["query.max-concurrency"],
      "query.max-samples": .["query.max-samples"]
    }'
```

Expected: record observed runtime values. If endpoint access is restricted, mark **NOT TESTED** instead of guessing values from old manifests.

### 18.4. Step 3 — Read Effective Configuration

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml'
```

**Never paste full config output into public tickets or wide logs**: configs can contain sensitive endpoint or auth metadata. Extract only the sections needed for review—such as global query-cost limits, scrape job limit fields, target selectors, and retention.

Against an **approved staging configuration file**, validate syntax:

```bash
promtool check config prometheus.yml
```

Do not copy production configs onto unapproved personal workstations in violation of policy. `promtool PASS` proves syntax/rule validity only—not that selectors match real targets or data arrives.

### 18.5. Step 4 — Measure TSDB Baseline

In PromQL Explore:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Record metrics per Prometheus instance/shard with timestamps. Never sum Head series across two HA replicas and present it as a single unique dataset.

### 18.6. Step 5 — Measure Target Sample Baseline

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

```promql
scrape_duration_seconds{job="checkout-api"}
```

Inspect several targets rather than assuming uniformity. Record p95 and maximum samples observed during the window. If the job returns empty, verify the actual `job` label and discovery status before assuming "0 samples."

### 18.7. Step 6 — Check Active Targets and Scrape Errors

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] | {scrapeUrl, health, lastError}'
```

Locate the Checkout target and record:

- `scrapeUrl` and target labels.
- `health` and `lastError`.
- Scrape duration relative to `scrape_timeout`.
- Whether targets were dropped by target relabeling.

If a limit triggers failures, logs/`lastError` should confirm why. **Never call `/federate` with broad selectors** to "count all metrics" without capacity clearance.

### 18.8. Step 7 — Run a Narrowly Scoped Instant Query

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  --data-urlencode 'timeout=5s' \
  --data-urlencode 'stats=true'
```

This is lightweight because it scopes to an illustrative job rather than wildcarding metric names. Record duration, returned series count, and stats if supported. An empty vector is normal if no matching job exists.

### 18.9. Step 8 — Run a Bounded Range Query

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:15:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=5s' \
  --data-urlencode 'limit=10'
```

This tests a fixed **15-minute** window yielding 16 evaluation points. On other dates, substitute a valid window containing data. Practice computing step counts with `floor((end-start)/step)+1` rather than running giant ranges just to verify 30d/15s yields many points.

### 18.10. Step 9 — Inspect Optional `query-cost` Without Enabling Features Unilaterally

If the server/version already enables experimental `query-cost`:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="checkout-api"}'
```

If it returns 404/unavailable, mark **NOT AVAILABLE** and rely on existing flags/metrics; **never enable experimental flags in production solely for a lab exercise**.

Where active, record `seriesTouched`/`samplesRead` estimates and distinguish them from actual execution costs. Check server `global.query_max_*` effective ceilings rather than assuming estimates reject requests automatically.

### 18.11. Step 10 — Analyze `sample_limit` Scenarios on Paper

Never inject anomalous exporter spikes into live systems. Given:

```text
Case A: raw=8,000,  post metric relabel=7,500,  sample_limit=10,000
Case B: raw=16,000, post metric relabel=9,000,  sample_limit=10,000
Case C: raw=16,000, post metric relabel=11,000, sample_limit=10,000
```

**Answers:**

- Case A passes `sample_limit`.
- Case B passes `sample_limit`, though raw payload download/parsing still incurs cost and `body_size_limit` could intervene.
- Case C **fails the entire scrape** because post-relabel samples exceed the threshold; it does not ingest the first 10,000 samples.

Note how `up=0` alerts and `lastError` classify Case C—no need to emit 16,000 real samples to break a system.

### 18.12. Step 11 — Analyze Body/Label/Target Limit Scenarios on Paper

Given:

```text
Uncompressed response body: 12MB, body_size_limit: 10MB
One sample labels:          41,   label_limit: 40
Targets after relabel:      55,   target_limit: 50
```

**Answers:** Each case breaches its configured ceiling, failing the scrape or target pool per Prometheus semantics. **None** keep "the first 10MB," "first 40 labels," or "top 50 preferred targets" as healthy output. Exact evaluation precedence under simultaneous failures may vary by version/pipeline, yet the outcome **policy breach = failure** stays unchanged.

### 18.13. Step 12 — Verify Rule Health and Critical Queries

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Combine with HTTP checks:

```http
GET /api/v1/rules
GET /api/v1/alerts
```

If failures appear after tightening limits, investigate the rule query and ceilings; never assume alerts still fire simply because a dashboard loads.

### 18.14. Step 13 — Check Network, Auth, and Receivers

Review configuration and network policies:

- Is the Prometheus API reachable solely over valid auth + TLS paths?
- Are per-user/service rate limits enforced at the gateway/ingress?
- Are Query, admin, and lifecycle endpoints no more exposed than needed?
- Are `--web.enable-admin-api` and write receivers left disabled unless justified?
- If OTLP/Remote Write clients exist, do they have dedicated ingest quotas?
- Is Prometheus Pod egress restricted to approved scrape targets?

**Never run port scans or auth bypass probes** against systems outside authorized scope.

### 18.15. Step 14 — Document Capacity and Rollback Readiness

Record:

```text
Memory limit/headroom:
CPU throttling:
Disk/PVC free space:
Active series and ingest rate:
Query concurrency and timeout:
P95/P99 scrape samples:
Query-cost reason counts (if enabled):
Rule evaluation failures:
Versioned config/rollout:
Rollback owner and trigger:
```

A policy succeeds when it **caps runaway load** while keeping critical scrapes and rules intact, with a clear rollback trigger if valid metrics get blocked.

### 18.16. Step 15 — Verification Sign-Off Sheet

| Criterion | Evidence | Status |
| --- | --- | --- |
| Server/version and flags known | `buildinfo`, `status/flags` | PASS/FAIL/NOT TESTED |
| Query limits accurate | Timeout/concurrency/samples | PASS/FAIL/NOT TESTED |
| `query-cost` clearly understood | Feature enabled? Limits effective? | PASS/FAIL/NOT AVAILABLE |
| Query API tests bounded | Query/range/step/stats | PASS/FAIL/NOT TESTED |
| Scrape sample/size limits right | Config & post-relabel metrics | PASS/FAIL/NOT TESTED |
| Target/label limits right | Config, generated scrape jobs | PASS/FAIL/NOT TESTED |
| Exporters within cardinality budget | Active series, raw/post samples | PASS/FAIL/NOT TESTED |
| Rule evaluations healthy | Rule errors, missed iterations | PASS/FAIL/NOT TESTED |
| API/ingress protected | Auth/TLS/network policy review | PASS/FAIL/NOT TESTED |
| Push receivers carry own quotas | Receiver config and telemetry | PASS/FAIL/N/A |
| RAM/disk headroom sufficient | Container/PVC metrics | PASS/FAIL/NOT TESTED |
| Paper failure scenarios solved | Cases A/B/C, body/target cases | PASS/FAIL |
| Rollback plan & owner defined | Config diff, checklist/approval | PASS/FAIL/NOT TESTED |

**Never mark runtime checks PASS if they were not actually run.** The lab is designed for safe, reproducible evidence—not crashing production Prometheus to "prove security."

## 19. Applied Exercises and Answers

### Exercise 1 — How do the three query limits defend against different risks?

A Prometheus instance sets:

```text
--query.timeout=30s
--query.max-concurrency=8
--query.max-samples=1000000
```

What does each flag cap?

**Answer:** `timeout` caps duration per query, `max-concurrency` caps concurrent query engine executions **across the whole server**, and `max-samples` caps samples one query can load into memory. None stop an exporter from emitting 1 million samples or divide quotas per user/team.

### Exercise 2 — Does `max-concurrency=8` give each user eight concurrent queries?

100 users share one Prometheus instance.

**Answer:** **No.** It is a **server-wide query engine cap**, not a per-user quota. If one team saturates all slots, others queue or time out; multi-tenant fairness requires a gateway or query frontend enforcing identity quotas.

### Exercise 3 — Can a 5-second query OOM even with a 30-second timeout?

A query reads huge numbers of series and allocates vast memory within its first few seconds.

**Answer:** Yes. Timeout enforces only elapsed time, never memory safety before the deadline expires. Pair it with `--query.max-samples`, `query-cost` controls where supported, concurrency caps, and memory headroom.

### Exercise 4 — Does `--query.max-samples=1000000` cap ingestion at 1 million samples/day?

**Answer:** **No.** It limits **in-memory samples loaded per query**. Daily sample ingestion depends on scrape/push rates and TSDB capacity and must be budgeted separately.

### Exercise 5 — Does API `limit=10` force Prometheus to scan only 10 series?

Expression:

```promql
topk(10, sum by (pod) (rate(container_cpu_usage_seconds_total[5m])))
```

**Answer:** No. `topk(10)` and API `limit=10` trim only the output series count; the engine still reads and calculates all matching input series before selecting the top 10. Scope selectors upfront and enforce engine cost caps.

### Exercise 6 — Evaluation points for 7 days at a 30-second step?

Start and end span exactly 7 days with `step=30s`.

**Answer:**

```text
7 × 24 × 3600 / 30 + 1 = 20,161 evaluation timestamps
```

If 1,000 series appear at every step, theoretical output reaches ~20.161 million points. Actual CPU/IO work must be measured separately due to engine optimizations, overlapping windows, and sample layouts.

### Exercise 7 — Why might `query-cost` settings appear in config yet do nothing?

The config has:

```yaml
global:
  query_max_series: 100000
  query_max_samples_read: 5000000
```

yet queries still face no cost cap.

**Answer:** Those keys are enforced only if your Prometheus version supports them and `--enable-feature=query-cost` is turned on. Verify version, CLI flags, effective config, and behavior via API/metrics; never treat a YAML snippet alone as proof of enforcement.

### Exercise 8 — Does the `query-cost` estimator block a query before execution?

The estimator reports `estimated.samplesRead=10000000`, while policy cap is `5000000`.

**Answer:** **Not necessarily rejected on estimate alone.** Prometheus docs state estimates are advisory and can over- or under-shoot. Rejection happens when **runtime actual series touched / samples read** crosses the cap; estimation also consumes query resources itself.

### Exercise 9 — How does `422 cost_limit` differ from `503 timeout`?

Users run the same query against Prometheus with `query-cost` enabled.

**Answer:** `422 cost_limit` usually means the query breached series or samples-read caps; `503 timeout` usually reflects a deadline timeout. Some deadlines expiring during sample loading can appear as `422 execution/context deadline`; inspect the actual `errorType`/`error` payload rather than relying on HTTP status code alone.

### Exercise 10 — Can a client raise `max_series` via an API query parameter?

Server sets `query_max_series=100000`; client passes `max_series=500000` with `query-cost` active.

**Answer:** No. Clients can only **lower** ceilings; requesting higher values yields `400 bad_data`, never raising limits silently. API `timeout` has slightly different semantics: requests above the effective server ceiling get capped.

### Exercise 11 — Tightening query limits breaks recording rules

A recording rule every minute previously read 2 million samples, while `--query.max-samples=1000000`.

**Answer:** The rule gets **rejected** just like any query, leaving the recorded metric stale/missing and blinding downstream alerts. Optimize the rule or adjust budgets with measured headroom; watch `prometheus_rule_evaluation_failures_total` and missed iterations. Never mistake fewer firing alerts for success.

### Exercise 12 — Total ingest rate when every target stays under `sample_limit`

A job has 100 targets emitting 8,000 samples every 30s, with `sample_limit=10000`.

**Answer:**

```text
100 × 8,000 = 800,000 samples/cycle
800,000 / 30 ≈ 26,667 samples/second
```

Every target **passes `sample_limit`**, yet aggregate ingest stays heavy. You still need `target_limit`, query/storage capacity, and cardinality governance.

### Exercise 13 — Raw samples 15,000, post-relabel 9,000

`sample_limit=10000`, exporter sends 15,000 samples, metric relabeling drops down to 9,000.

**Answer:** It does not trip `sample_limit` because counting happens post metric relabeling. Still, HTTP download, decompression, and parsing process all 15,000 samples upfront, and `body_size_limit` or parser limits could fail the scrape independently.

### Exercise 14 — Post-relabel 10,001 samples against a 10,000 limit

A target leaves 10,001 samples after metric relabeling.

**Answer:** **The entire scrape fails**—it neither keeps the first 10,000 samples nor drops just the 10,001st. Inspect Targets `lastError` and fix the source or budget; expect `up` and series staleness impacts.

### Exercise 15 — Does `label_limit` prevent one million distinct `user_id` values?

Each sample has just 8 labels; `label_limit=40`.

**Answer:** **No.** `label_limit` bounds **label keys per sample**, not distinct values per key. Unique `user_id` values explode series counts even with few labels; fix instrumentation and exclude IDs under privacy and cardinality policies.

### Exercise 16 — Decompressed body exceeds cap despite tiny gzip size

An exporter sends 1MB gzipped HTTP data decompressing to 12MB, with `body_size_limit: 10MB`.

**Answer:** The scrape can be **rejected** because the cap checks the **uncompressed response body**, not compressed wire bytes. Metric relabeling cannot fix this because it happens after reading the response body.

### Exercise 17 — Does label length count characters or bytes?

A label value contains multi-byte Unicode characters; policy sets `label_value_length_limit: 1024`.

**Answer:** Limits count **UTF-8 bytes**, not 1,024 Unicode code points. An 800-character string can surpass 1,024 bytes; if any post-relabel sample exceeds the byte cap, the scrape fails.

### Exercise 18 — Does `target_limit=50` keep the first 50 targets?

Kubernetes discovery yields 65 unique targets after target relabeling.

**Answer:** There is no "top 50" load-balanced selection. Prometheus marks excess/pool targets failed/unscraped under target-limit overflow semantics; fix discovery selectors or review an approved budget instead of relying on target ordering.

### Exercise 19 — Is `keep_dropped_targets=100` equivalent to `target_limit=100`?

**Answer:** **No.** `keep_dropped_targets` merely bounds how many dropped targets remain in memory for debugging; it never stops 1,000 active post-relabel targets from being scraped. `target_limit` caps accepted targets in the scrape pool.

### Exercise 20 — How do target relabeling and metric relabeling differ?

A team wants to avoid scraping Pods outside the Checkout namespace.

**Answer:** Use **discovery selectors / target relabeling** to exclude targets prior to HTTP scraping. `metric_relabel_configs` only drops samples after fetching and parsing responses, still incurring exporter, network, and parser load.

### Exercise 21 — Why is dropping `instance` dangerous?

Two Pods emit `http_requests_total`, differing only in `instance`.

**Answer:** Dropping `instance` before ingestion collapses both streams onto the exact same metric name + label set, causing duplicate/out-of-order samples or broken metrics. Keep identity intact and aggregate via `sum by(service)(rate(...[5m]))` after computing per-counter rates.

### Exercise 22 — Does `up=0` prove the application crashed?

The exporter serves HTTP 200 yet Prometheus logs `sample limit exceeded`.

**Answer:** No. The scrape failed due to a guardrail, not necessarily an app crash. Check Targets `lastError`, scrape metrics, and logs to tell availability outages apart from policy rejections. Still alert on missing monitoring coverage.

### Exercise 23 — If discovery drops all targets, does `up==0` catch it?

A `ServiceMonitor` selector edit causes all Checkout targets to vanish.

**Answer:** `up` series turn **absent/stale** rather than staying visible as `0`. Use target inventories or `absent(up{job="checkout-api"})` (with its job-wide limitations); never rely on `up==0` alone to catch every target disappearance.

### Exercise 24 — Can a single federation job overload Prometheus?

A destination Prometheus scrapes one `/federate` endpoint whose broad `match[]` pulls 500,000 series.

**Answer:** Yes. Having **1 HTTP target** does not guarantee small payloads. Narrow `match[]`, preaggregate upstream, enforce `sample_limit`/`body_size_limit` at the receiver, and guard the source API. Client `match[]` is never a source ACL.

### Exercise 25 — Why don't scrape limits block OTLP POST floods?

Prometheus runs `--web.enable-otlp-receiver`, receiving 100,000 samples/s while scrape jobs set `sample_limit: 10000`.

**Answer:** The OTLP receiver is **push ingestion**, completely bypassing `scrape_configs.sample_limit`. Enforce auth/TLS/network isolation, push ingestion quotas at the receiver/gateway/backend, and monitor Head/WAL/OOO rather than tweaking scrape limits.

### Exercise 26 — Does Grafana max data points guarantee cheap queries?

A panel requests at most 500 display points, while the expression sums 2 million raw series.

**Answer:** No. Lower step resolution shrinks output point counts, yet aggregation can still scan huge raw series counts. Scope selectors cleanly, add recording rules where appropriate, and keep engine limits active.

### Exercise 27 — Can retention size substitute for Head series / RAM budgets?

Prometheus has a 100Gi PVC and 70GB retention size, yet Head series spike from 200,000 to 2 million in one hour.

**Answer:** No. Retention manages historical TSDB blocks, not sudden active Head series spikes; WAL and compaction also need headroom. Fix upstream cardinality, size query/ingest capacity, and watch RAM/disk rather than just shrinking retention.

### Exercise 28 — Do two HA replicas reduce buggy-series risk?

A broken exporter emits one million series while Prometheus runs `replicas: 2`.

**Answer:** Both replicas usually scrape identical targets, so both face overload simultaneously; HA **doubles aggregate cost** when ingesting broken series. Fix the exporter and enforce guardrails—replicas are not cardinality control.

### Exercise 29 — Dynamic labels vs. route templates

An app emits:

```text
route="/orders/10001"
route="/orders/10002"
route="/orders/10003"
...
```

What should change?

**Answer:** Instrument **route templates** such as `/orders/{orderId}` or meaningful endpoint buckets; keep order IDs in approved traces/logs instead of metric labels. Keep sample/body/cardinality guardrails as backups.

### Exercise 30 — Triage priority when tightened limits drop alerts

After deploying `query-cost` limits, some Grafana panels time out, `prometheus_rule_evaluation_failures_total` climbs, and a Checkout exporter reports `up=0` with `lastError` noting sample limits.

**Answer:** These represent **two distinct failure paths**:

1. **Query/rule path:** inspect `query_max_*`, actual costs, timeouts, rule-group errors, and scopes; optimize or roll back if critical alerts are broken.
2. **Scrape path:** check exporter label/sample growth, post-relabel counts, and target limits; inspect recent instrumentation/selector deploys.
3. **Capacity:** inspect TSDB Head, CPU/RAM, and WAL/PVC for systemic saturation.
4. **Observability:** verify independent alerts for scrape failures and rule evaluation failures still work.
5. **Change control:** separate ownership and rollback steps for each change rather than lifting every limit indefinitely to mask symptoms.

Green charts or HTTP 200 responses **prove nothing about monitoring health** if rules fail or scrapes get dropped.

## 20. Production Checklist, Quick Reference, and Official Documentation

### 20.1. Pre-Change Checklist for Adding or Tuning Limits

| Check | Acceptance Criterion |
| --- | --- |
| Protection goal stated clearly? | Clarifies whether mitigating query overload, scrape spikes, push floods, or disk pressure |
| Clear owners? | Platform owner, service owner, SRE/on-call, and approver |
| Exact versions recorded? | Prometheus binary, Operator/CRD, Grafana, and backend versions noted |
| Baselines captured? | Query p95/p99, scrape samples, Head series, ingest/s, CPU/RAM/PVC |
| Critical rules/alerts inventoried? | List of essential rule groups protected from silent blocking |
| `--query.timeout` has headroom? | Valid queries and rules complete cleanly under normal load |
| `--query.max-concurrency` balanced? | Shields CPU/RAM without endless queueing |
| `--query.max-samples` sized right? | Tested against query memory budgets, understanding per-query failure |
| Scrape vs. query limits distinct? | Query limits known not to shield exporter payload scrapes |
| `query-cost` actually enabled? | If adopted, both feature flag and global caps verified active |
| Experimental flags reviewed? | Version support, canary testing, rule checks, and rollback ready |
| `query_max_series` budgeted? | Measures loaded series, not merely output count |
| `query_max_samples_read` budgeted? | Read volume measured and runtime-enforced |
| `query_max_duration` balanced? | Neither rules nor vital dashboards fail unexpectedly |
| API `limit` understood? | Truncates response series only, not input scan cost |
| API `timeout` understood? | Cannot override effective server ceiling |
| Dashboard range policy enforced? | Panels do not default blindly to 30–90 days |
| `query_range` step policy enforced? | Steps no finer than operational need |
| Query selectors scoped upfront? | `cluster`/`namespace`/`service`/`job` filter early |
| Joins semantically verified? | One-to-one key matching and cardinality checked |
| Recording rules owned & budgeted? | Preaggregation has clear owners, label contracts, and health checks |
| Scrape `sample_limit` sized per job/target? | Measured from target baseline/peak, not confused with whole-job caps |
| `body_size_limit` checked per version? | Headroom budgeted against decompressed sizes |
| Label count/length limits sensible? | Protects parser without dropping valid metadata |
| `target_limit` matches discovery scope? | Prevents runaway target proliferation |
| `keep_dropped_targets` understood? | Tracks dropped diagnostics only, not active scrape caps |
| `scrape_timeout` below `scrape_interval`? | Leaves ample response-handling and network headroom |
| Target relabeling filters early? | Out-of-scope namespaces/Services dropped pre-scrape |
| Metric relabeling not misused on bloat? | Known to execute only after download/parse |
| `labeldrop` preserves identity? | Never collides independent Pods, clusters, or instances |
| High-cardinality labels excluded? | No raw URLs, order IDs, user IDs, or request IDs in metrics |
| Histogram budgets calculated properly? | Finite buckets, `+Inf`, sum/count, and dimensions accounted for |
| ServiceMonitor selectors/RBAC locked down? | No team scrapes arbitrary namespaces without review |
| Operator enforced limits verified active? | Generated configs and Targets API confirmed |
| Operator query flags generated cleanly? | No direct StatefulSet edits or conflicting args |
| API auth/TLS/network isolation live? | Prometheus endpoints shielded from untrusted exposure |
| Per-user/team rate limits in place? | Gateway/query frontend enforces fairness and identity audits |
| Admin/lifecycle/write APIs restricted? | Disabled by default unless explicitly authorized |
| OTLP/Remote Write push paths protected? | Not relying on scrape `sample_limit` for POST ingress |
| Tenancy/quotas verified empirically? | Backed by actual platform support, not assumed from shared Prometheus |
| Pod CPU/RAM requests/limits safe? | Prevents OOMKilled and severe CPU throttling of rules |
| WAL/Head/blocks/PVC monitored? | `retentionSize` not mistaken for whole-disk ceiling |
| TSDB retention matches version syntax? | Operator CR fields or Prometheus config validated |
| HA/sharding overhead budgeted? | Replicas accounted for without duplicate-count bugs |
| Dashboards distinguish missing data? | Never convert missing scrapes into `0` |
| Rule failures alerted independently? | Covers evaluation failures and missed iterations |
| Scrape errors classified accurately? | `lastError` differentiates sample/body/label/timeout/network failures |
| Query rejections tracked? | Reject reasons/logs/stats reviewed by an owner |
| Rollback plan ready? | Versioned config, approver, and rollback trigger documented |
| Labs safe and non-destructive? | Read-only verification, paper scenarios, or isolated sandbox only |
| PASS claims backed by evidence? | HTTP codes, metrics, labels, rules, capacity, and security checked |

### 20.2. Quick Lookup: "Which Limit Solves This?"

| Question | Primary Defense Layer |
| --- | --- |
| One query reads huge samples and spikes RAM? | `--query.max-samples`, `query_max_samples_read` (if enabled), scope query |
| One query runs forever, burning CPU? | `--query.timeout`, `query_max_duration` (if enabled), optimize PromQL |
| Too many simultaneous queries? | `--query.max-concurrency`, gateway rate limits, workload isolation |
| Users scan too far back at tiny steps? | Range/step policies at client/query frontend and engine budgets |
| One exporter emits too many samples? | Fix instrumentation, `sample_limit`, selective metric relabeling |
| One exporter sends massive HTTP bodies? | `body_size_limit`, trim/filter metrics at the exporter |
| One sample carries 100 labels or giant strings? | `label_limit`, label length caps, SDK hygiene |
| Discovery suddenly adds 1,000 Pods? | ServiceMonitor selectors, target relabeling, `target_limit` |
| One label spawns millions of short IDs? | Fix instrumentation/route templates, enforce cardinality budgets |
| Remote Write/OTLP clients flood POST? | Receiver/gateway/tenant ingest quotas, auth/TLS/network |
| TSDB Head grows fast despite cheap queries? | Upstream series policy, scrape scoping, memory sizing |
| Disk/WAL nearing full? | Ingest budgets, TSDB retention/size, and PVC/IOPS headroom |
| Critical alerts break after tightening caps? | Rule error alerts, query scoping, retest/canary/rollback |
| Many users spam HTTP APIs? | Authentication, per-user rate limits, network segmentation |

### 20.3. Summary: Defense-in-Depth Architecture

```text
                      USERS / DASHBOARDS
                              │
                   Auth / TLS / rate-limit
                              │
                    Query engine budgets
               timeout / concurrency / samples
                    query-cost (if enabled)
                              │
                              ▼
                        Prometheus TSDB
                        Head / WAL / blocks
                              ▲
                ┌─────────────┴─────────────┐
                │                           │
           PULL SCRAPE                 PUSH INGEST
                │                           │
       Target/metric relabeling       OTLP/Remote Write
       body/sample/label/target       receiver/gateway quotas
       limits                         auth/TLS
                │                           │
                └─────────────┬─────────────┘
                              ▲
                   SDK / Exporter design
                    stable labels + units
                    no high-cardinality IDs
```

### 20.4. Six Core Principles

1. **Query limits and scrape limits protect different layers.** `--query.max-samples` never caps exporters, and `sample_limit` never stops heavy historical PromQL queries.
2. **Output limits are not compute limits.** API `limit` and `topk()` shrink returned series without preventing scans over huge input datasets.
3. **Exceeding a scrape limit normally *fails the entire scrape*.** Build monitoring around `up`, Targets `lastError`, freshness, and clean No Data handling—never treat missing metrics as zero.
4. **Stop bloat earlier to save more cost.** Good discovery selectors and clean instrumentation beat dropping samples after exporters assemble and ship payloads; metric relabeling remains useful to guard local TSDB ingestion.
5. **Every limit needs an owner, baseline, and headroom.** Too strict silences rules and alerts; too loose fails to stop exhaustion. Experimental `query-cost` requires verifying exact version support and testing rule impact.
6. **Security and operations work together.** Auth/TLS, rate limits, tenant isolation, Kubernetes sizing, and TSDB retention belong alongside query/scrape budgets—no single flag protects every surface.

### 20.5. Conclusion

Resource limits are not an excuse to "ignore broken metrics." Their purpose is **stopping a runaway query, noisy exporter, or heavy consumer from taking down the entire metrics platform**, while keeping enough visibility to pinpoint the root cause and recover cleanly.

A sound production design explicitly answers:

- Which workloads get priority when the query engine comes under pressure?
- How many samples and how much time may a single query consume?
- How many samples, bytes, and labels may each scrape target expose?
- When a limit trips, who gets notified and which error signals guide triage?
- Which metrics risk going stale, and how do vital alerts remain independent?
- What live runtime evidence proves these guardrails are actually active?

Answering those questions with **measured baselines, accurate limit semantics, runbooks, and clear ownership** keeps Prometheus resilient against both accidental heavy queries and cardinality explosions from instrumentation bugs.

### Official References

- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): denial of service, threat boundaries, operational responsibility, and resource risks.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-concurrency`, `--query.max-samples`, web flags, and storage options.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape limits, target/metric relabeling, `global.query_max_*`, and TSDB retention in recent versions.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): experimental `query-cost`, enforcement, metrics, limitations, and opt-in flags.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query`/`query_range`, `timeout`, `limit`, stats, cost endpoints, query error types, and Targets/Status.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector/range selectors, lookback, and query evaluation timestamps.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `topk` (via operators), range functions, and histograms.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, `topk`, matching keys, and high-cardinality joins.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, evaluation, expressions, and accelerating repeated queries.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert evaluation, `for` clauses, and missing data.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): Head, WAL, blocks, compaction, retention, and disk sizing.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): choosing cost-effective metrics, labels, and exporters.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, units, and cardinality management.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `Prometheus.spec.enforced*Limit`, ServiceMonitor limits, CRDs, and `additionalArgs`.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): selectors, rendered configs, and target diagnostics.
- [Kubernetes — Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, OOM behavior, and scheduling.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): controlling ingress/egress for Prometheus and exporters.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query time ranges, steps, resolution, and dashboard usage.
