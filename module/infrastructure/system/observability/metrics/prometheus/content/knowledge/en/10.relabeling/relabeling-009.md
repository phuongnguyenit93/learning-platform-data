# Differences Between Pre-Scrape Target Filtering and Post-Scrape Sample Dropping in Prometheus

## 1. Why do two ways of "dropping" have completely different consequences?

Suppose a Prometheus instance is configured to discover 500 metrics endpoints: 200 in production and 300 in staging. Each endpoint exposes roughly 1,000 metric samples per scrape.

You want to:

- Collect no data whatsoever from the 300 staging endpoints.
- Still monitor the health of the 200 production endpoints, while omitting a few low-value Go runtime metrics.
- Reduce HTTP load, CPU, memory, and TSDB storage without losing the `up` signal.
- Know definitively whether **the dropped entity is a target or merely a time series/sample of an active target**.

Prometheus has two easily confused mechanisms:

1. **Target relabeling** in `relabel_configs`: decides whether to keep/drop a **scrape target** before sending an HTTP scrape request.
2. **Metric relabeling** in `metric_relabel_configs`: decides whether to keep/drop **received metric samples** after scraping, before TSDB ingestion.

Both use `action: keep` or `action: drop` syntax, yet they run at different times, inspect different data, and save costs at different layers.

This lesson belongs to the **Relabeling** chapter in the Prometheus operations module. It connects service discovery, label design, cardinality, scraping, TSDB, PromQL, recording/alerting rules, and Grafana. **The goal of this lesson is choosing the right filtering stage**, not just writing valid YAML.

### Target outcomes

After this lesson, you will be able to:

1. Diagram the pipeline from discovery to TSDB and locate each relabeling stage.
2. Explain why a dropped target **does not generate `up=0`**, whereas a scraped target with all regular metrics dropped still has `up`.
3. Distinguish impacts on HTTP requests, scrape bandwidth, exporter CPU, ingestion rate, and TSDB series count.
4. Properly use `__meta_*`, `__address__`, `job`, `instance`, and `__name__`.
5. Write `keep`/`drop` rules to filter environments/services before scraping and drop metrics by name after scraping.
6. Verify using `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling`.
7. Avoid mistakes such as losing histogram buckets, colliding labelsets on `labeldrop`, or silencing alerts when targets disappear.
8. Run a lab comparing three jobs: baseline scrape, target drop, and metric drop.

## 2. Actual pipeline: two filtering points in one data path

```mermaid
flowchart TD
    A["scrape_configs + Service Discovery"] --> B["Discovered targets<br/>__address__, __meta_*, labels"]
    B --> C["relabel_configs<br/>Target relabeling"]
    C --> D{"Keep target?"}
    D -->|"No"| X["Dropped target<br/>No HTTP scrape"]
    D -->|"Yes"| E["Active target<br/>job, instance, endpoint"]
    E --> F["HTTP GET /metrics<br/>Exporter builds payload"]
    F --> G["Parse samples<br/>Merge target & metric labels"]
    G --> H["metric_relabel_configs<br/>Metric relabeling"]
    H --> I{"Keep sample?"}
    I -->|"No"| Y["Do not ingest that sample"]
    I -->|"Yes"| J["TSDB: WAL, head, blocks"]
    E --> K["Prometheus generates scrape metrics<br/>e.g., up, scrape_duration_seconds"]
    K --> J
    J --> L["PromQL, Grafana, rules, remote write"]
```

This diagram simplifies internal steps to clarify the meaning of the two filtering points. With `metric_relabel_configs`, auto-generated scrape metrics (such as `up`) **do not pass through normal metric filtering**. In a real system, error handling, limits, and ingestion timing involve additional details; do not read the arrows as guaranteeing every sample is always written successfully.

### 2.1. Quick comparison table

| Criterion | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Common name | Target relabeling | Metric relabeling |
| Timing | **Before** HTTP scrape | **After** HTTP scrape, before ingestion |
| Decision unit | Target/endpoint | Sample or time series emitted by target |
| Data inspected | Target labels, address, and SD metadata like `__meta_*` | Metric name, scraped sample labelset (e.g., `__name__`, `route`, `method`) |
| When `drop` matches | Target is not scraped | That sample is not ingested |
| Generates `up` for dropped entity? | **No** `up` for dropped target | Target still has auto-generated `up` if scrape ran |
| Saves HTTP/scrape network traffic? | **Yes**, because target is not called | **No**, response is still downloaded |
| Saves exporter CPU building payload? | **Yes** for dropped targets | **No** for executed scrape requests |
| Saves ingest/WAL/TSDB? | Yes, since no samples are ingested from target | Yes, for dropped samples |
| Can filter by `__meta_kubernetes_*`? | Yes, at discovery stage | Not directly: those internal labels are stripped after target relabeling |
| Can filter by metric name `__name__`? | No: metric samples have not been received yet | Yes |
| Observable result | Active/dropped targets, target count, presence of `up` | Difference between scraped/post-metric-relabeling counts, remaining TSDB metrics |

**Quick selection rule:** if you want "do not call this endpoint", use **target relabeling**. If you want "still call this endpoint, but do not store metric X", use **metric relabeling**.

## 3. Target relabeling: filtering destinations before sending HTTP

Each `scrape_config` defines a job and target sources via `static_configs`, `file_sd_configs`, `kubernetes_sd_configs`, or another discovery system.

After discovery, Prometheus applies rules:

```yaml
relabel_configs:
  - source_labels: [environment]
    action: keep
    regex: production
```

For each target:

1. Prometheus reads the `environment` label of the **target**.
2. Matches the value against regex `production`.
3. If it matches, the target proceeds to remaining rules and can be scraped.
4. If it does not match, the target is dropped **before sending any HTTP request**.
5. Dropped targets generate no active `up` series for themselves.

### 3.1. Example: filtering environment using static_configs labels

```yaml
scrape_configs:
  - job_name: business-api
    scrape_interval: 30s
    static_configs:
      - targets:
          - "checkout-prod-01.internal:8080"
          - "checkout-prod-02.internal:8080"
        labels:
          environment: production
          service: checkout

      - targets:
          - "checkout-staging.internal:8080"
        labels:
          environment: staging
          service: checkout

      - targets:
          - "billing-prod.internal:8080"
        labels:
          environment: production
          service: billing

    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

      - source_labels: [service]
        action: keep
        regex: checkout
```

Result:

| Target | environment | service | Outcome |
| --- | --- | --- | --- |
| `checkout-prod-01.internal:8080` | production | checkout | Kept, scraped |
| `checkout-prod-02.internal:8080` | production | checkout | Kept, scraped |
| `checkout-staging.internal:8080` | staging | checkout | Dropped before scrape |
| `billing-prod.internal:8080` | production | billing | Dropped before scrape |

Two `keep` rules perform **AND**: targets must match every keep rule. No scrape is sent to checkout staging or billing production from **this job** after they are dropped. If the same endpoint is configured in another job, that other job can still scrape it; target relabeling rules apply only within the job containing them.

### 3.2. Avoid incomplete drop rules

If the goal is selecting only production, the following rule is generally safer:

```yaml
- source_labels: [environment]
  action: keep
  regex: production
```

compared to:

```yaml
- source_labels: [environment]
  action: drop
  regex: staging
```

With `drop staging`, targets with empty, missing, or `development` `environment` labels will **not** match the regex and will pass through. `keep production` acts as an allowlist: only exact `production` survives.

### 3.3. Kubernetes metadata exists only before scraping

Pod discovery example:

```yaml
scrape_configs:
  - job_name: pod-metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["commerce", "payments"]

    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        action: keep
        regex: commerce

      - source_labels: [__meta_kubernetes_pod_label_environment]
        action: keep
        regex: production

      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service
```

In this example, only targets satisfying all four conditions are kept for scraping. Metadata labels `__meta_kubernetes_namespace` and `__meta_kubernetes_pod_label_environment` are **discovery** labels, not metric labels emitted by the exporter. Labels starting with `__` are treated by Prometheus as internal labels and are normally stripped from the final labelset after target relabeling.

To use `namespace` or `service` in metric relabeling and PromQL, copy them to regular labels before target relabeling ends, as shown in the two `target_label` rules in the example.

### 3.4. Target relabeling also controls address and path

Not every `relabel_configs` rule filters targets. It can also rewrite special labels:

- `__address__`: connection address to the target.
- `__scheme__`: `http` or `https`.
- `__metrics_path__`: metrics path, usually `/metrics` by default.
- `__param_<name>`: query parameter on the scrape URL, when configured.
- `job`/`instance`: identifying labels per policy.

After target relabeling, if `instance` has not been set, Prometheus typically uses the final `__address__` as the default value. Internal `__meta_*` labels are not stored in the TSDB.

**Do not use metric relabeling to fix the HTTP scrape target**: at the metric relabeling stage, the HTTP request has already been sent and processed.

## 4. Metric relabeling: dropping samples after scraping

Configuration:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_.*"
```

Meaning:

1. Prometheus still sends the HTTP request to the active target.
2. The exporter still builds the response containing Go runtime metrics.
3. Prometheus still downloads and parses the response.
4. Prometheus inspects metric samples; if the metric name matches `go_.*`, that sample is dropped before ingestion.
5. Non-matching samples proceed into the TSDB if other ingestion conditions pass.

In this rule, `__name__` is the special label representing **the sample's metric name**. It exists during metric processing, unlike `__meta_*` which is usable only during target discovery/relabeling.

### 4.1. Example: dropping only one metric group

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    static_configs:
      - targets: ["checkout.internal:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "(go_.*|process_.*)"
```

Expected outcome:

- HTTP `GET http://checkout.internal:8080/metrics` **still occurs**.
- `go_*` or `process_*` samples are excluded from ingestion in that job.
- Business metrics such as `http_requests_total` or `http_request_duration_seconds_bucket`, if present, are still ingested.
- `up{job="checkout-api"}` and auto-generated scrape metrics like `scrape_duration_seconds` still monitor the scrape.
- The exporter still has to generate and send all `go_*`/`process_*` in its response. This is not a way to save exporter CPU when generating metrics.

**Note:** if an application runs on Go or relies on Prometheus self-metrics, dropping `go_*`/`process_*` can remove crucial signals on runtime, GC, CPU, and memory. This is purely a technical example, not a default production recommendation.

### 4.2. Keeping a specific metric set with action: keep

To ingest only a defined set of metrics:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: keep
    regex: "(http_requests_total|http_request_duration_seconds_.*)"
```

This rule drops **regular exporter samples** whose names do not match. For classic histograms, remember `_bucket`, `_sum`, and `_count`; regex `http_request_duration_seconds_.*` preserves classic histogram components for that metric name.

However, this allowlist approach can accidentally drop useful metrics added in a new release. In operations, maintain a metric catalog, review instrumentation changes, and check dashboards/alerting rules before tightening filters.

### 4.3. Filtering by metric label

Suppose an exporter emits:

```text
http_requests_total{method="GET",route="/orders/{id}",status_class="2xx"} 1830
http_requests_total{method="GET",route="/orders/{id}",status_class="5xx"} 24
http_requests_total{method="GET",route="/health",status_class="2xx"} 10000
```

To drop HTTP request metrics specifically for the `/health` route:

```yaml
metric_relabel_configs:
  - source_labels: [__name__, route]
    separator: ";"
    action: drop
    regex: "http_requests_total;/health"
```

With two labels in `source_labels`, Prometheus joins them with `;` by default. The rule matches both metric name and `route` value, so it does not affect every metric carrying `route="/health"`.

**Consequence:** dashboards summarizing "total HTTP requests" for the job will no longer include `/health` requests. That may be the exact intent if only business traffic is wanted, yet it must be agreed upon in metric and alert definitions.

### 4.4. Metric relabeling does not apply to up

Prometheus automatically creates several series describing each scrape, including:

```text
up{job="checkout-api",instance="checkout.internal:8080"} 1
scrape_duration_seconds{job="checkout-api",instance="checkout.internal:8080"} ...
scrape_samples_scraped{job="checkout-api",instance="checkout.internal:8080"} ...
scrape_samples_post_metric_relabeling{job="checkout-api",instance="checkout.internal:8080"} ...
```

By Prometheus mechanics, `metric_relabel_configs` **does not apply to these auto-generated time series**, notably `up`. Therefore, a rule attempting to filter `up` in `metric_relabel_configs` is not a way to remove the `up` signal.

To prevent `up` from existing for an entity, drop the entity before it becomes an active target (or stop discovering it). This is an essential distinction when writing alerting rules.

## 5. Comparison table: a dropped target vs a dropped metric

Suppose job `checkout` discovers two endpoints:

- `api-01.internal:8080`: production.
- `api-02.internal:8080`: staging.

Both return `http_requests_total`, `go_goroutines`, and other metrics.

### 5.1. Scenario A — Drop staging target

```yaml
relabel_configs:
  - source_labels: [environment]
    action: keep
    regex: production
```

For `api-02`:

- It may appear as a **dropped target** in Service Discovery/Targets, depending on version/config visibility.
- Prometheus **sends no HTTP GET** to that endpoint from this job.
- No `http_requests_total` or `go_goroutines` samples are written from it.
- No active `up{instance="api-02.internal:8080"}` is generated by this job for the dropped target.
- No per-target scrape metrics are created for it.

### 5.2. Scenario B — Keep target, drop Go metrics

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_.*"
```

For `api-02` while the target remains active:

- Prometheus **still sends HTTP GET** to it.
- The exporter **still returns** `go_goroutines` and other metrics.
- `go_goroutines` is dropped before ingestion.
- `http_requests_total` is still stored.
- `up{instance="api-02.internal:8080"}` still takes `1` or `0` depending on scrape outcome.

### 5.3. Scenario C — Keep target, drop all exporter samples

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: ".*"
```

This is an **anti-pattern** shown for comparison, not a recommended configuration. Prometheus still scrapes the endpoint and generates `up`/scrape metrics, yet nearly every regular exporter sample is excluded from ingestion.

This can create the illusion of "no application metrics" while the target remains `UP`. If the goal is not monitoring the endpoint, drop the target pre-scrape or remove it from config/discovery rather than paying scrape cost for zero data.

## 6. Why does the same regex yield different results?

Both relabeling types share the same structure:

```yaml
- source_labels: [some_label]
  separator: ";"
  regex: "some-pattern"
  action: keep
```

Yet **the input labelset contents at the two stages differ**:

| Label to read | In target relabeling | In metric relabeling |
| --- | --- | --- |
| `environment` on static target | Present if declared in `static_configs.labels` | Present if kept in target labels and merged onto metrics |
| `__meta_kubernetes_namespace` | Present with suitable Kubernetes SD role | Not directly |
| `__address__` | Present, represents endpoint | Not a target metadata field to rely on post-scrape |
| `job` | Present as target label from `job_name` | Present on samples after target merge, barring configured conflicts/edits |
| `instance` | May not be set yet initially | Usually present after target relabeling |
| `__name__` | No exporter metric name before HTTP scrape | Present on metric samples |
| `route` from exporter | Absent, unless provided as target label by discovery | Present on metrics labeled with `route` by exporter |
| `status_class` from exporter | Absent | Present if exposed by exporter |

Example **wrong target**:

```yaml
relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_.*"
```

In target relabeling, `go_*` samples do not exist yet, so `__name__` cannot select individual metrics. To drop `go_*`, place the rule in `metric_relabel_configs`.

Example **wrong stage**:

```yaml
metric_relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: production
```

When metric relabeling runs, `__meta_kubernetes_namespace` is no longer present on each sample. This rule can drop all exporter samples due to empty input values, rather than filtering targets by namespace.

To select namespaces, use `relabel_configs` with `__meta_kubernetes_namespace`. If you also want the `namespace` label on post-scrape samples, copy metadata to a `namespace` label during target relabeling.

## 7. Keep, drop, rule ordering, and RE2 limits

For both relabeling types:

- `action: keep`: **keeps** objects matching the regex; non-matching objects are dropped.
- `action: drop`: **drops** objects matching the regex; non-matching objects continue.
- Rules run **in declared order**.
- Multiple `keep` rules typically form an **AND** condition.
- Regexes use RE2 syntax and are **full-string anchored** by default.
- When `source_labels` lists multiple labels, values are joined by `separator`, defaulting to semicolon (`;`).
- Missing labels are normally read as empty strings.

### 7.1. Key regex examples

| Regex | Matches | Does not match |
| --- | --- | --- |
| `production` | `production` | `preproduction`, `production-blue` |
| `(production|staging)` | `production` or `staging` | `development` |
| `go_.*` | `go_goroutines`, `go_memstats_alloc_bytes` | `process_cpu_seconds_total` |
| `(go_.*|process_.*)` | Metrics starting with `go_` or `process_` | `http_requests_total` |
| `http_requests_total;/health` | Metric name and route joined by `;` | Other metric or other route |
| `.+` | Non-empty string | Empty string |

### 7.2. Do not use drop staging when you want to allowlist production

```yaml
- source_labels: [environment]
  action: drop
  regex: staging
```

Targets missing the `environment` label will not be dropped. This is appropriate only when the true intent is dropping `staging` and accepting every other environment. If policy is keeping only `production`, use `keep production`.

### 7.3. Avoid overly broad regexes when targeting just a few metrics

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "http_.*"
```

This rule removes every metric starting with `http_`, including counters and histograms vital for SLOs if they share that prefix. Before deploying, list metric names in `/metrics` and identify the exact subset to keep/drop.

## 8. Saving resources: dropping targets vs dropping samples

Suppose 500 targets, each returning **1,000 samples/scrape**, on a 15-second interval. Ignore scrape failures, auto-generated samples, overhead, sample size variance, and real-world nuances.

### 8.1. No filtering

```text
Average scrapes per second:
500 / 15 ≈ 33.33

Average samples read per second:
500 × 1,000 / 15 ≈ 33,333
```

### 8.2. Drop 80% of targets before scraping

Keep only 100 of 500 targets:

```text
Average scrapes per second:
100 / 15 ≈ 6.67

Average samples read per second:
100 × 1,000 / 15 ≈ 6,667
```

Impact: can reduce HTTP scrape work, parsed samples, and ingestion from dropped targets by roughly 80%, assuming uniform targets. Service discovery and target relabeling costs still exist, especially when discovery scope remains wide.

### 8.3. Keep 500 targets, drop 80% of samples after scraping

If every target still returns 1,000 samples, while metric relabeling discards 800:

```text
Average scrapes per second:
500 / 15 ≈ 33.33

Average samples read per second:
500 × 1,000 / 15 ≈ 33,333

Exporter samples remaining after metric relabeling per second:
500 × 200 / 15 ≈ 6,667
```

**Ingested sample counts may look similar to target filtering**, yet HTTP load, exporter payload generation, and parsing 33,333 samples/second before metric relabeling are still paid.

### 8.4. Cost comparison table

| Cost | No filtering | Keep 20% targets | Keep 20% samples post-scrape |
| --- | ---: | ---: | ---: |
| Active targets | 500 | 100 | 500 |
| Theoretical HTTP scrapes/sec | ~33.33 | ~6.67 | ~33.33 |
| Exporter samples fetched/parsed per sec | ~33,333 | ~6,667 | ~33,333 |
| Exporter samples remaining pre-ingest per sec | ~33,333 | ~6,667 | ~6,667 |
| Targets tracked via `up` | 500 | 100 | 500 |
| TSDB ingestion volume from exporter metrics | Highest | Reduced | Reduced |
| Exporter CPU/network on dropped targets | Unchanged | Potentially reduced | Unchanged |

Numbers are quantitative illustrations to understand **mechanics**, not exact forecasts of RAM/CPU or disk usage. Samples vary in size; series churn, metadata, compression, scrape failures, and auto-generated metrics change actual costs.

### 8.5. Interaction with cardinality

Metric relabeling can reduce **stored series** if it drops entire labelsets. However, it does not reduce memory/CPU spent by the exporter to construct those series.

For instance, an exporter generates metrics with a distinct `request_id` per request. Even if metric relabeling ultimately drops most series, the exporter client may have already accumulated huge numbers of child metrics in memory. Fix instrumentation to prevent creating high-cardinality series rather than relying solely on pre-ingest filters.

## 9. Target health: why up and absence are two different signals

This is the most important operational consequence.

### 9.1. Target active yet scrape failed

```promql
up{job="checkout-api",instance="checkout-01.internal:8080"}
```

If a target is active and the latest scrape failed, `up` can be `0`. This is the right signal to alert on "target is configured yet endpoint cannot be scraped".

### 9.2. Target dropped before scrape

If a target was excluded by `relabel_configs`, Prometheus does not scrape it. Consequently, **there is no active `up=0` series for the dropped target** from that job. A PromQL instant query may return an empty vector matching that target.

Therefore:

```promql
up == 0
```

**does not detect all missing expected targets**. It finds only active targets currently having `up=0`.

### 9.3. Target still scraped yet all regular metrics dropped

If `metric_relabel_configs` drops all exporter samples, `up` can still equal `1` because the HTTP scrape succeeded. When a dashboard queries `http_requests_total`, it sees no data even though the target appears UP.

Do not conclude "application has zero traffic" merely because business series vanished; inspect metric relabeling and post-relabeling sample counts as well.

### 9.4. Using absent when an entire target group is missing

```promql
absent(up{job="checkout-api"})
```

This expression returns a series when **no** `up` series matches the job. It helps detect loss of an entire job, yet cannot detect a job expecting 10 replicas having only 8 left. For replica counts, use an expected-count source or independent inventory metric and compare against discovered/active target counts.

**Note:** if you intentionally drop all targets of a job, an `absent(up{job="checkout-api"})` alert can fire—because the job no longer has `up`. Distinguish planned changes from service outages.

## 10. Verifying with scrape metrics

Prometheus automatically generates metrics for verifying filtering effectiveness:

| Metric | Meaning |
| --- | --- |
| `up` | Whether latest scrape of an active target succeeded (`1`) or failed (`0`) |
| `scrape_duration_seconds` | Duration of the scrape |
| `scrape_samples_scraped` | Samples read from endpoint in the scrape, before metric relabeling |
| `scrape_samples_post_metric_relabeling` | Samples remaining after metric relabeling |
| `scrape_series_added` | Approximate new series added in the scrape, useful for churn tracking |

### 10.1. Comparing sample counts before/after

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

If metric relabeling drops many samples, the **post** value is lower than **scraped**. Retained ratio (when denominator > 0):

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
/
scrape_samples_scraped{job="checkout-api"}
```

This is the ratio of samples **remaining after filtering**, not business request success rate and not HTTP scrape bandwidth saved.

### 10.2. Reading sample counts accurately

If a target was dropped pre-scrape, it has **no** active scrape metric series for itself. Absence of `scrape_samples_scraped` does not mean scraped samples equal `0`; Prometheus simply never scraped the target.

If a target is active and returns a valid empty endpoint, sample count can be very low while `up=1`. Check both Targets and the HTTP endpoint to understand.

### 10.3. Alerting on overly aggressive metric filters

For example, a job expected to emit many metrics is left with almost zero samples:

```promql
(
  scrape_samples_post_metric_relabeling{job="checkout-api"}
  /
  scrape_samples_scraped{job="checkout-api"}
) < 0.05
```

This is an **illustrative** condition, not a universal threshold for every job. A job designed to keep only a few metrics can legitimately have a low ratio. In production, set thresholds from measured baselines and add checks for critical targets/metrics.

## 11. sample_limit, body_size_limit, and scrape failure conditions

Some assume that having `metric_relabel_configs` makes any huge scrape cheap or guaranteed to succeed. In reality, limits are checked at different points.

### 11.1. sample_limit applies after metric relabeling

```yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 5000
    static_configs:
      - targets: ["checkout.internal:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "debug_.*"
```

`sample_limit` checks the number of samples **remaining after metric relabeling**. If the limit is still exceeded, **the entire scrape fails** per Prometheus configuration behavior. `up` can become `0` even though the exporter returned HTTP 200, because the scrape violated ingestion constraints.

Suppose:

- The exporter returns 6,000 samples.
- A drop rule removes 1,500 samples.
- 4,500 samples remain after metric relabeling.
- Assuming no other errors, `sample_limit: 5000` is not exceeded based on remaining samples.

Yet the exporter still generated and sent, and Prometheus still received, the **6,000-sample** payload before that filtering step.

### 11.2. body_size_limit checks response size

If `body_size_limit` is exceeded while receiving the HTTP response, the scrape can fail **before metric relabeling gets a chance to drop samples**. The same applies to network errors, timeouts, or parsing failures.

Thus, metric relabeling **cannot fix** an exporter returning oversized responses, slow to build responses, or unreachable.

### 11.3. target_limit and sample_limit are not the same

| Limit | Target of limit | Effect |
| --- | --- | --- |
| `target_limit` | Accepted targets after target relabeling in the job | Prevents a job from discovering too many targets |
| `sample_limit` | Samples after metric relabeling in a single scrape | Prevents a single scrape from ingesting too many samples |
| `body_size_limit` | Uncompressed scrape response size | Blocks oversized payloads |
| `label_limit` | Number of labels per sample after metric relabeling | Blocks labelsets with too many labels |

Exact support and behavior when limits trigger should be verified against your Prometheus version. Limits are **guardrails**, not substitutes for proper instrumentation, discovery, and label design.

## 12. Consequences for histograms and metric families

A classic histogram normally emits multiple series sharing a base name:

```text
http_request_duration_seconds_bucket{le="0.1"} ...
http_request_duration_seconds_bucket{le="0.3"} ...
http_request_duration_seconds_bucket{le="+Inf"} ...
http_request_duration_seconds_sum ...
http_request_duration_seconds_count ...
```

A rule such as:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: ".*_bucket"
```

removes bucket series, while potentially keeping `_sum` and `_count`. That leaves p95 queries on classic histograms without sufficient bucket inputs:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

If `_bucket` metrics are dropped, the query lacks distribution data to compute quantiles from classic histograms. Meanwhile, the mean `_sum / _count` remains computable if both of those series survive.

### 12.1. Do not delete some buckets and expect the same p99 accuracy

Keeping only `le="+Inf"` or overly sparse buckets degrades quantile estimation sharply. To reduce histogram series, redesign buckets in **instrumentation** around SLO thresholds and required resolution, or consider native histograms where supported across the pipeline.

### 12.2. Do not use labeldrop to merge distributions

For example:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: instance
```

Applied carelessly, multiple series from different instances collapse into **the same metric name and labelset** within overlapping scrapes. This **is not counter or histogram addition**; it can create duplicate samples and corrupt series identity.

The right aggregation normally lives in PromQL:

```promql
sum by (job, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

The `sum` runs after each source series is stored with its distinct identity. Never use metric relabeling for arithmetic aggregation it was not designed to perform.

## 13. Sensitive data and high-cardinality labels

Suppose an exporter emits:

```text
http_request_debug_total{
  request_id="req-9f1a",
  user_id="user-4201",
  url="/orders/429?token=example"
} 1
```

Using metric relabeling to drop this entire metric can reduce the risk of **storing the data in Prometheus/remote storage**, yet:

- The exporter **already created** those metrics and may hold the labelsets in memory.
- HTTP `/metrics` **still exposes** the sensitive data.
- The data may already traverse network links and endpoint inspectors before Prometheus filters it.
- Exporter cardinality remains unresolved.
- Historical records ingested before the change do not disappear automatically from TSDB.

The sustainable fix is **not emitting `request_id`/`user_id`/raw URL labels in instrumentation**. Use bounded route templates; keep request-level details in logs/traces with appropriate access controls and retention policies.

To mitigate risk temporarily, you can drop the entire debug metric by name in metric relabeling while prioritizing a fix at the source. Never treat metric relabeling as a secret-redaction mechanism for an endpoint already exposed over the network.

### 13.1. Do not drop targets just to hide one metric

If a production endpoint still supplies critical SLO metrics, dropping the entire target loses **all data** from that target, including `up`. When only one debug metric is problematic, metric relabeling can trim stored data in the short term while keeping essential metrics.

Conversely, when an entire environment or namespace falls outside a Prometheus instance's scope, target relabeling is the right choice to avoid scraping those endpoints.

## 14. Controlled hands-on lab: three jobs on one local Prometheus

This lab uses **Prometheus's own metrics endpoint** at `127.0.0.1:9090/metrics` to observe both mechanisms. No external exporter is required.

Design:

- **Job `self-baseline`:** scrapes self-metrics normally.
- **Job `self-target-dropped`:** discovers target yet drops it in target relabeling.
- **Job `self-sample-filtered`:** scrapes self-metrics yet drops `go_*` and `process_*` before ingestion.

The three jobs have separate names so `job` series do not collide. The first and third jobs actually scrape the same endpoint; this is solely for experimentation, not a recommendation to duplicate scrapes in production.

### 14.1. Complete prometheus.yml configuration

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  # A. Baseline: keep target and keep metrics.
  - job_name: self-baseline
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          environment: production

  # B. Discovery finds target, yet relabel drops it before HTTP.
  - job_name: self-target-dropped
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          environment: staging
    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

  # C. Still scrapes, yet does not ingest go_*/process_*.
  - job_name: self-sample-filtered
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          environment: production
    metric_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "(go_.*|process_.*)"
```

In job B, the target has `environment="staging"`, which does not match `keep production` and is dropped before scraping. Job C has no target relabeling, so it still scrapes and drops samples by metric name.

**Note:** if Prometheus is running in production or already uses another config file, do not overwrite it directly. Use this config only in a lab you control, then restore the managed configuration afterward.

### 14.2. Checking and starting

On a machine with `prometheus` and `promtool` in `PATH`:

```bash
promtool check config ./prometheus.yml
```

If running from an extracted binary folder:

```bash
./promtool check config ./prometheus.yml
```

Illustrative local launch:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
```

If a lab Prometheus is already running, use the appropriate reload or restart mechanism; validate the config beforehand and check logs for successful loading. Never run two processes writing to the same TSDB directory.

Wait a few 15-second scrape intervals before evaluating. Under containers/VMs, `127.0.0.1` is loopback within the Prometheus process's network namespace, so verify the right address for your environment.

### 14.3. Inspecting Targets and dropped targets

In the Prometheus UI, open **Status → Targets** and **Service Discovery** (menu labels may vary by version).

Expected:

| Job | Target status | HTTP scrape? | Has `up`? |
| --- | --- | --- | --- |
| `self-baseline` | Active, likely UP | Yes | Yes |
| `self-target-dropped` | Discovered then dropped | **No** | **No** |
| `self-sample-filtered` | Active, likely UP | Yes | Yes |

If dropped targets do not show details in the UI, check dropped-target retention limits and the API; do not conclude the filter failed just because the UI does not persist dropped objects long-term.

### 14.4. Querying up across the three jobs

```promql
up{job=~"self-baseline|self-target-dropped|self-sample-filtered"}
```

If self-scraping succeeds, expect series for `self-baseline` and `self-sample-filtered` equal to `1`, and **no series for `self-target-dropped`**.

A query using `absent` to verify job B has no active `up`:

```promql
absent(up{job="self-target-dropped"})
```

This confirms the lab design, though in real systems you must know ahead of time which jobs **are expected to exist** before treating absence as an incident.

### 14.5. Comparing runtime metric presence

Suppose your Prometheus version exposes Go runtime metrics like `go_goroutines`. Query:

```promql
go_goroutines{job="self-baseline"}
```

```promql
go_goroutines{job="self-sample-filtered"}
```

Expected:

- Baseline: `go_goroutines` is present if the self-endpoint exposes it.
- Sample-filtered: absent because `regex: "(go_.*|process_.*)"` dropped it.
- Both jobs still have `up` because both still scrape.

If runtime metric names vary in your version, check `/metrics` to pick a name actually present in the payload matching the regex; do not conclude a failure from a metric name that is not exposed at all.

### 14.6. Comparing dropped sample counts

```promql
scrape_samples_scraped{
  job=~"self-baseline|self-sample-filtered"
}
```

```promql
scrape_samples_post_metric_relabeling{
  job=~"self-baseline|self-sample-filtered"
}
```

For `self-sample-filtered`, **post** sample count is lower than `scraped` because metrics prefixed with `go_` and `process_` were excluded. For `self-baseline`, both numbers are normally equal when no filters exist and the scrape succeeds.

Sample counts can fluctuate between scrapes due to version or runtime metrics. The lab's goal is comparing **before/after mechanics** on the same job, not expecting identical absolute numbers across jobs.

### 14.7. Additional controlled experiments

In the lab, try sequentially:

1. Change `environment` on `self-target-dropped` from `staging` to `production` and reload. Target B becomes active and gets `up` after scraping.
2. Revert `environment` to `staging` and reload. Target B is dropped again; verify `up` ceases to be active after staleness handling.
3. Temporarily remove `metric_relabel_configs` from job C and reload. `go_*` metrics begin ingesting for job C on subsequent scrapes.
4. Restore the drop rule and verify `scrape_samples_post_metric_relabeling` drops accordingly.
5. Clean up the lab or restore managed config; do not leave duplicate self-scrape jobs running long-term.

Previously stored historical data is not automatically erased when rules change. Once a metric stops ingesting, old series can still appear in range queries and historical data per retention, even though they no longer appear in current instant queries.

## 15. Verification tools: from Service Discovery to TSDB

### 15.1. promtool check config

```bash
promtool check config /etc/prometheus/prometheus.yml
```

`promtool` checks syntax and configuration validity; it **does not guarantee** discovery sources actually contain metadata matching regexes or that endpoints scrape cleanly. After reloading, always verify runtime state.

### 15.2. Targets HTTP API

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
```

The API can provide `activeTargets`, `droppedTargets`, `discoveredLabels`, `labels`, `scrapeUrl`, and `lastError` depending on object and Prometheus version. Use it to determine:

- Which filter logically dropped a target.
- Whether active targets have the right scrape URLs and labels.
- Whether an active target is failing scrapes at the HTTP layer.

### 15.3. PromQL for storage goals

```promql
count by (job) (up)
```

```promql
count by (job) (scrape_samples_scraped)
```

```promql
sum by (job) (scrape_samples_post_metric_relabeling)
```

```promql
prometheus_tsdb_head_series
```

`count by(job)(up)` shows how many target `up` series are currently present, including `up=0` targets. It **does not** know how many targets were dropped pre-scrape or how many replicas are expected to exist.

`prometheus_tsdb_head_series` helps monitor total head series in the TSDB, yet its changes are influenced by many jobs/metrics. To attribute changes to a filter, cross-check change logs, Targets, and post-metric-relabeling sample counts together.

## 16. Common anti-patterns and issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Wanted to drop staging yet staging targets still show active | Used `metric_relabel_configs` to filter env; targets stay active | Use `relabel_configs` pre-scrape |
| No `up` for a target | Target dropped by discovery/relabeling or vanished | Check active/dropped targets; do not assume `up=0` |
| `up=1` yet business metric missing | Overly broad metric relabeling or exporter stopped emitting metric | Check `metric_relabel_configs`, `/metrics`, post scrape samples |
| Many `up` series yet TSDB remains huge | Metrics have high-cardinality labels or many samples per target | Fix instrumentation, filter unneeded metrics, inspect cardinality |
| Metric relabeling does not reduce HTTP traffic | It runs post-scrape | Drop targets pre-scrape if endpoints are unneeded |
| `keep` on `__name__` in target relabeling fails | Metric names do not exist pre-scrape | Move to metric relabeling |
| `keep` on `__meta_kubernetes_namespace` in metric relabeling loses data | Discovery metadata was already stripped | Filter at target stage or copy to regular label |
| Classic histogram cannot calculate p95 | `_bucket` dropped or too many buckets filtered | Keep required histogram series or adjust buckets at source |
| Duplicate or corrupted data after `labeldrop` | Distinct series forced onto same labelset | Avoid deleting identifying labels; aggregate with PromQL `sum by` |
| `sample_limit` exceeded despite dropping some metrics | Too many samples remain post-filter | Measure post samples, tighten filter, or fix exporter |
| `/metrics` endpoint still huge | Metric relabeling does not shrink exporter output | Reduce metrics/labelsets at source; drop targets if unneeded |
| `up==0` alert misses entire service outage | Targets vanished from discovery, leaving no `up` | Monitor presence and expected target counts |
| Grafana still shows old points after filter change | TSDB history persists within retention | Distinguish instant vs range queries, check change timestamp |
| YAML valid yet filtering wrong | Regex, source label, or rule order mismatches real metadata | Compare `discoveredLabels`, metric names, and live outputs |

### 16.1. Layered diagnostic workflow

1. **Discovery:** did Prometheus find the target object?
2. **Target relabeling:** is the target active or dropped? Are `__meta_*` and regexes right?
3. **HTTP scrape:** does the active target have `up=1` or `up=0`? Are URL/path/auth/TLS right?
4. **Metric parsing:** which metrics does the exporter return? What is `scrape_samples_scraped`?
5. **Metric relabeling:** what is `scrape_samples_post_metric_relabeling`? Are `__name__`/label rules too broad?
6. **Ingestion/limits:** was the scrape rejected by `sample_limit`, body size, or invalid sample errors?
7. **PromQL/TSDB:** do needed series exist with exact names and labelsets in instant/range queries?
8. **Dashboards/rules:** did recording/alerting rules rely on dropped series? Did monitoring coverage shift?

If a target was dropped at step 2, do not chase "metric not ingested" errors at step 5: there was never an HTTP scrape in the first place.

## 17. Decision matrix for real-world scenarios

| Requirement | Choose mechanism | Why |
| --- | --- | --- |
| Never scrape any Pod outside production | `relabel_configs` or narrow discovery at source | Saves HTTP and ingest; avoids generating `up` for out-of-scope targets |
| Keep only commerce and payments namespaces | Restrict SD namespaces, then target relabel if needed | Avoids out-of-scope discovery/scraping |
| Drop only `debug_request_details_total` while keeping remaining metrics | `metric_relabel_configs` | Keeps monitoring the target and required metrics |
| Exclude health-check routes from HTTP stats | `metric_relabel_configs` or fix instrumentation | Keeps target, drops only unneeded route samples |
| Exclude endpoints with different access policies | **Restrict discovery and access permissions**, not just relabel | Relabeling is not an auth/authorization mechanism |
| Endpoint is slow due to emitting millions of series | Fix instrumentation; consider dropping target if unneeded | Metric relabeling does not reduce payload generation CPU or scrape cost |
| Keep `up` while skipping many runtime metrics | Intentional metric relabeling allowlist/drop | Auto-generated scrape signal survives |
| Reduce series by dropping `instance` | Do not use `labeldrop` to merge | Risks series collisions; aggregate via PromQL |
| Alert when replicas vanish from discovery | Inventory/expected targets + presence alert | `up==0` reports only active targets failing scrapes |
| Reduce long-term remote storage cost | Consider both depending on targets vs samples needed | Target filtering cuts whole scrapes; metric filtering cuts selective ingestion |

A real system can use **both**:

- Target relabeling to keep only objects needing monitoring.
- Metric relabeling to drop unneeded metrics from retained targets.
- Instrumentation design to prevent high-cardinality labels at the source.
- Recording rules and PromQL to aggregate accurately when needed, rather than stripping identifying labels via `labeldrop`.

## 18. Self-check questions

**Question 1.** You want to exclude the entire `staging` namespace from your current Prometheus instance's scope. Choose target or metric relabeling?

*Answer:* Target relabeling, or restrict scope directly in service discovery. Skipping target scrapes saves HTTP and ingestion CPU better than scraping and discarding samples afterward.

**Question 2.** A target is HTTP-scraped successfully and metric relabeling drops all `http_.*` samples. Does `up` remain?

*Answer:* Yes; `up` is an auto-generated scrape metric unaffected by `metric_relabel_configs` on exporter samples. However, no `http_*` data from that job remains if all were dropped.

**Question 3.** A target is dropped by `relabel_configs`. Is `up{instance="target"}` equal to `0` or is there no series?

*Answer:* There is no active `up` series generated by that job for the dropped target. `0` indicates an active target that failed to scrape, not a dropped target.

**Question 4.** You write a rule in `relabel_configs`:

```yaml
- source_labels: [__name__]
  action: drop
  regex: "go_.*"
```

Why does it fail to drop Go runtime metrics?

*Answer:* Before HTTP scrape, no samples exist yet to carry `__name__`. Move the rule to `metric_relabel_configs`.

**Question 5.** An endpoint returns 10,000 samples, yet only 2,000 remain after metric relabeling. With `sample_limit: 5000`, is the limit exceeded? How many samples did the endpoint have to send?

*Answer:* Evaluated post-metric-relabeling, 2,000 does not exceed 5,000; the exporter still had to build and transmit a 10,000-sample payload.

**Question 6.** Why is dropping `instance` with `labeldrop` not equivalent to `sum without(instance)` in PromQL?

*Answer:* `labeldrop` alters series identity and can cause sample collisions; `sum` performs arithmetic aggregation over distinct stored series with well-defined semantics.

**Question 7.** The goal is a p95 dashboard from classic histograms. Should you drop all `*_bucket` series to shrink the TSDB?

*Answer:* No, not if you still want p95 via `histogram_quantile` from classic histograms. You must keep needed buckets or redesign buckets in instrumentation.

**Question 8.** If you want to reduce scrape network traffic while still discovering many targets, does metric relabeling alone help?

*Answer:* No, because it runs after HTTP scrapes. You need target relabeling, narrower SD, or endpoint optimization.

## 19. Summary

- **Target relabeling (`relabel_configs`) runs before scraping:** filters **targets**, saving connections and scrape payload ingestion for dropped targets. Dropped targets do not automatically get `up=0`.
- **Metric relabeling (`metric_relabel_configs`) runs after scraping, before ingestion:** filters **samples**, reducing stored data without reducing initial HTTP payload generation, transfer, or parsing load.
- Both use the same actions like `keep` and `drop`, yet **read labelsets at two different stages**. `__meta_*` metadata is available only pre-scrape; metric `__name__` exists only once samples arrive.
- `up` and auto-generated scrape metrics **are not processed like ordinary exporter samples** by metric relabeling.
- Use `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` to measure sample counts pre/post metric filtering; use Targets/Service Discovery to verify kept vs dropped targets.
- `sample_limit` is checked **after metric relabeling**; `body_size_limit`, timeouts, and parse errors can occur before sample filtering helps.
- Do not fix exporter cardinality merely by dropping samples post-scrape. Fix instrumentation to avoid dynamic `user_id`, `request_id`, and raw URL labels.
- Do not use `labeldrop` as aggregation. To combine counters/histograms across replicas, use PromQL or recording rules with explicit calculation semantics.
- Decide based on need: **do not need endpoint → target filter; need endpoint but exclude some metrics → metric filter**.

### Official references

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): configuring `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `sample_limit`, and `target_limit`.
- [Prometheus — Relabel config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `keep`, `drop`, `replace`, `labeldrop` actions and regex behavior.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance` labels and scrape metrics such as `up`, `scrape_samples_scraped`.
- [Prometheus — HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): active targets, dropped targets, and discovered labels.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric design and avoiding high-cardinality labels.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): bucket/sum/count data and distribution queries.
