# Reducing Data at the Application, Filtering Targets, or Filtering Samples at the Right Stage

## 1. Operational Scenario: TSDB Bloating Despite Simple Charts

Suppose the SRE team manages Prometheus for an e-commerce platform. Each Java/Spring Boot service exposes metrics at `/actuator/prometheus`. After a new deployment, the Grafana dashboard still only needs three charts: requests/s, HTTP 5xx ratio, and p95 latency. Yet series count in Prometheus jumped from 100,000 to over one million, disk and WAL usage climbed, scrape CPU increased, and PromQL queries slowed down.

The team puts forward four proposals:

1. Fix the application so it stops emitting the `order_id` label and unused metrics.
2. Stop scraping Pods outside the production environment.
3. Keep scraping every Pod, yet use `metric_relabel_configs` to drop numerous metric families.
4. Leave everything untouched in Prometheus, and only restrict metrics when sending to remote storage or filter in Grafana.

All four can make sense **for a specific goal**, yet they eliminate cost at **different stages**. Picking the wrong stage might save remote-write bandwidth without shrinking local TSDB disk usage, or accidentally drop `up` for targets that must remain monitored.

This lesson belongs to the **Performance** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Its scope connects time-series metric collection, scraping, discovery/relabeling, label design, PromQL queries, recording/alerting rules, TSDB storage, and Grafana integration. The focus is **reducing data volume at the right stage** while preserving valuable operational signals.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish costs across **instrumentation/export**, **service discovery**, **network scrape**, **parse/relabel**, **local ingest**, **WAL/TSDB**, **remote write**, and **query**.
- Prioritize fixing labels, metric families, and histograms **at the application/exporter** whenever possible.
- Use `relabel_configs` to filter targets **before scraping**, avoiding HTTP requests to unneeded targets altogether.
- Use `metric_relabel_configs` to filter samples **after scraping yet before local TSDB ingestion**.
- Use `write_relabel_configs` to cut data sent to remote endpoints while understanding it **does not reduce locally ingested data**.
- Distinguish filtering from scrape frequency, sample/label/body limits, recording rules, and Grafana panel filters.
- Verify effectiveness via `up`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `scrape_series_added`, and TSDB metrics.
- Plan rollouts, rollbacks, and runbooks without blinding system observability.

## 2. Diagram of Metric Processing Stages

~~~mermaid
flowchart TD
    A["Application / SDK / Exporter<br/>Emits metrics + labels"] --> B["Service Discovery<br/>Candidate targets"]
    B --> C["relabel_configs<br/>Keep/drop target"]
    C -->|"Kept targets"| D["HTTP scrape /metrics<br/>Download and parse payload"]
    C -->|"Dropped target"| X["Target not scraped"]
    D --> E["Attach target labels<br/>metric_relabel_configs"]
    E -->|"Kept samples"| F["Local TSDB<br/>Head, WAL, blocks"]
    E -->|"Dropped samples"| Y["Those samples not ingested"]
    F --> Q["PromQL / Recording rules<br/>Grafana dashboards"]
    F --> W["write_relabel_configs<br/>Filter per remote_write endpoint"]
    W --> R["Remote receiver / long-term storage"]
~~~

This diagram is a logical model for selecting a strategy, not an exhaustive list of internal layers such as caches, buffering, or remote-write WAL reading. Key principle: **the earlier data is eliminated, the more downstream stages are spared**, provided required signals are not lost.

### 2.1. Cost Impact Comparison Table

| Data reduction method | Where does it happen? | Avoids scrape payload transfer? | Avoids local TSDB ingest? | Reduces remote write? |
| --- | --- | --- | --- | --- |
| Stop emitting metric/label at source | Instrumentation/exporter | Yes, for unemitted data | Yes | Yes |
| Exclude target in discovery | Target discovery step | Yes if target never reaches scrape | Yes for that target | Yes |
| Drop target via `relabel_configs` | Before HTTP scrape | Yes | Yes for that target | Yes |
| Drop samples via `metric_relabel_configs` | After downloading/parsing response | **No** | Yes for dropped samples | Yes because not ingested |
| Drop via `write_relabel_configs` | Before sending remote write | **No** | **No** | Yes, per endpoint |
| Filter only in PromQL/Grafana | Query/visualization stage | **No** | **No** | Not directly |
| Recording rule replacing complex query | Prometheus rule engine | No | No; often adds new series | Can shift shipping strategy if configured |
| Increase `scrape_interval` | Scrape scheduling | Cuts scrape count over time | Usually cuts ingested samples over time | Usually reduces |
| `sample_limit`/`body_size_limit` | Scrape safety guardrails | Not a per-sample filter | Can cause **whole scrape to fail** | No samples from failed scrapes |

The first question when picking an intervention is not "which regex looks cleanest?", but **which cost do we want to reduce, while keeping which signals?**

### 2.2. Difference Between a Target and a Series

- **Target:** one scraped endpoint, e.g., `checkout-a:8080/actuator/prometheus`.
- **Metric family:** metric name and related series set, e.g., `http_server_requests_seconds_*`.
- **Time series:** a metric name plus **one unique set of label name/value pairs**.
- **Sample:** one measured value (float/native histogram) at a timestamp for a series.
- **Cardinality:** number of distinct series formed by metric names and label combinations.

One target can expose tens of thousands of series. Dropping **a target** eliminates all data from it; dropping **a metric family** drops only matching samples. Hence the two cannot be swapped interchangeably without reviewing monitoring requirements.

## 3. Calculating Cardinality and Ingest Rate Upfront

### 3.1. Label Combinations Create Series

Suppose an HTTP request metric has dimensions:

~~~text
service:   1 value for the service in scope
instance: 20 values
route:    30 values
method:    4 values
status:    5 values
~~~

*Potential* combinations:

~~~text
20 × 30 × 4 × 5 = 12,000 series
~~~

Not every combination appears in reality; multiplication gives an **upper-bound estimate** when all combinations can occur.

Adding an `order_id` label with 100 values per combination pushes potential series up to:

~~~text
12,000 × 100 = 1,200,000 series
~~~

100 order IDs is purely illustrative; real IDs can grow unbounded with traffic. That is why Prometheus advises against putting user IDs, emails, or high-cardinality fields into metric labels.

### 3.2. Sample Generation Rate Depends on Series Count and Scrape Interval

With roughly 100,000 series each emitting one float sample every 15 seconds:

~~~text
100,000 / 15 ≈ 6,667 samples/second
~~~

At 1,200,000 series:

~~~text
1,200,000 / 15 = 80,000 samples/second
~~~

This assumes an ideal model of one sample/series/scrape. Absent series, multi-series histograms, staleness markers, and scrape failures alter real numbers. Even so, the math gauges growth across **ingest rate, WAL, Head, and disk**.

### 3.3. High Sample Count Does Not Equal High Series Count

An app with few series scraped every second generates **many samples**; an app with dynamic labels generates huge numbers of **short-lived series** even at a similar sample count.

Track all of:

- **Active/head series:** count of series objects.
- **Samples per scrape:** samples returned per target.
- **New series/churn:** new series created over time.
- **Scrape duration/body size:** collection heaviness.
- **Disk/WAL/compaction:** storage and recovery costs.
- **Query samples/latency:** data consumption costs.

Never just trim Grafana points and declare cardinality solved.

## 4. Prioritize Reducing Data Right at the Application/Exporter

This is usually the **first** optimization point, because data never generated or exported never traverses the network, gets parsed, relabeled, written to WAL, stored in Head, compacted, or shipped via remote write.

### 4.1. Eliminate Unbounded Label Values

**Avoid:**

~~~text
checkout_requests_total{
  method="GET",
  route="/orders/873928",
  user_id="user-100023",
  trace_id="0f17c9..."
}
~~~

**Prefer:**

~~~text
checkout_requests_total{
  method="GET",
  route="/orders/{orderId}",
  outcome="success"
}
~~~

Use only stable, bounded dimensions genuinely useful for SLO grouping/filtering.

Fields like `request_id`, `trace_id`, and `order_id` belong in **logs/traces or appropriate exemplars**, not per-request time-series labels. With exemplars, still respect system capabilities, cost, and data policies.

### 4.2. Enable Only Needed Metric Families

Suppose an application exposes hundreds of unused debug metrics. Consider:

- Disabling unneeded collectors/exporters.
- Avoiding per-temporary-resource metrics without an operational need.
- Avoiding exposing state per business object with constantly changing IDs.
- Preferring counters aggregated by bounded dimensions.
- Using histograms for distributions/SLOs without enabling excessive buckets or label combinations.

**Do not disable** JVM/GC, HTTP error, saturation, or queue metrics haphazardly if alerts and incident response rely on them. Inventory dashboard/rule dependencies before removing any metric.

### 4.3. Spring Boot / Micrometer: Proper Label Design

When using Micrometer, avoid code like:

~~~java
// Wrong: creates a new meter per orderId.
Counter.builder("checkout_orders_processed")
    .tag("order_id", orderId)
    .register(meterRegistry)
    .increment();
~~~

A stable alternative:

~~~java
// Better: outcome belongs to a bounded set of values.
String outcome = success ? "success" : "failure";
Counter.builder("checkout_orders_processed")
    .tag("outcome", outcome)
    .register(meterRegistry)
    .increment();
~~~

Names here **illustrate a custom metric**. In a real app, meter registration should be managed cleanly to avoid unnecessary lookups/objects on hot paths. If `outcome` accepts arbitrary exception strings, it can itself become high-cardinality; normalize to a bounded enum/list.

### 4.4. Normalize URIs Before Metrics Are Created

When recording HTTP server metrics, record a route template:

~~~text
uri="/api/orders/{id}"
~~~

instead of the raw path:

~~~text
uri="/api/orders/172783918"
~~~

Frameworks may support route templating depending on version/instrumentation, yet **never assume it works automatically**. Inspect `/actuator/prometheus` and check distinct `uri` counts in real environments.

### 4.5. Cap Label Values with `MeterFilter` Where Appropriate

Micrometer provides `MeterFilter` to deny, rename, or cap tags on a meter. Conceptual Java example:

~~~java
@Bean
MeterFilter limitHttpUris() {
    return MeterFilter.maximumAllowableTags(
        "http.server.requests", "uri", 100, MeterFilter.deny()
    );
}
~~~

Verify exact meter names against your Spring Boot/Micrometer version and binder. Tag caps are an **explosion guardrail**, not a replacement for route normalization; once exceeded, new series can be **dropped**, blinding part of your traffic. Full design needs telemetry for drops and pre-production testing.

### 4.6. Histogram Buckets and Cardinality

Classic histograms emit series such as:

~~~text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.3",...}
http_request_duration_seconds_bucket{le="1",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
~~~

A 10-bucket histogram multiplies series for every label combination across `instance`, `route`, `method`, and `status`. Choose buckets matching required SLO thresholds/precision and enable histograms only on key metrics. Native histograms have a different representation requiring exporter/Prometheus/remote backend compatibility; never switch formats to save series without verifying compatibility.

**Balance:** dropping all `_bucket` series breaks `histogram_quantile()`, turning p95 latency alerts into No data. Lower cost is worthless if you lose your primary SLO signal.

### 4.7. When You Do Not Own the Source Code

For third-party exporters, you can:

- Disable collectors via exporter-supported flags/configs.
- Restrict enumerated resources if the exporter supports filtering.
- Use intermediate recording/aggregation only if the tier genuinely reduces data before Prometheus scrapes it.
- Use target/metric relabeling next when source changes are impossible.

Never rewrite text exposition with an untested custom proxy; that risks format errors, metric name collisions, or broken timestamp/histogram semantics.

## 5. Filtering Whole Targets: `relabel_configs` Before Scrape

`relabel_configs` lives inside `scrape_config` and processes target label sets **before Prometheus makes the HTTP scrape**.

### 5.1. `static_configs` Example for Prod and Test Environments

~~~yaml
scrape_configs:
  - job_name: checkout-mixed
    scrape_interval: 15s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080
          - checkout-b:8080
        labels:
          env: prod
          team: payments
      - targets:
          - checkout-test:8080
        labels:
          env: test
          team: payments

    relabel_configs:
      - source_labels: [env]
        regex: prod
        action: keep
~~~

Expected outcome:

| Target | `env` | Result |
| --- | --- | --- |
| `checkout-a:8080` | prod | Kept and scraped |
| `checkout-b:8080` | prod | Kept and scraped |
| `checkout-test:8080` | test | Dropped, **not scraped** |

With 20,000 samples per scrape on the test target, dropping the target avoids **network payload, parsing, ingestion, and remote write** for that target.

**Consequence:** Prometheus stops generating `up` for dropped targets as active targets. If test/staging still need observability, route them to an appropriate job or Prometheus rather than silently dropping them and reading missing `up` as healthy.

### 5.2. Using Service Discovery Metadata

Kubernetes Pod discovery provides internal labels such as:

~~~text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_label_team
__meta_kubernetes_pod_annotation_prometheus_io_scrape
~~~

Illustrative configuration:

~~~yaml
scrape_configs:
  - job_name: monitored-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        regex: production
        action: keep

      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: "true"
        action: keep

      - source_labels: [__meta_kubernetes_pod_label_team]
        regex: "payments|checkout"
        action: keep

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
        action: replace

      - source_labels: [__meta_kubernetes_pod_label_team]
        target_label: team
        action: replace
~~~

**Note:** this covers only the **target filtering and labeling policy**. Actually scraping Pods requires configuring `__address__`, ports, schemes, metrics paths, target candidates, and cluster annotation/ServiceMonitor conventions. Do not treat this snippet as a complete production scrape job for every cluster. Multiple Pods/containers/ports can produce different candidates; inspect the Service Discovery UI.

### 5.3. Why `__meta_*` Labels Only Work in Target Relabeling

Prometheus populates discovery metadata in internal labels before target relabeling. `__meta_*` and related internal labels are **stripped after the target relabeling stage** unless copied to regular labels like `namespace` or `team`.

Never write `metric_relabel_configs` expecting `__meta_kubernetes_pod_label_team` to still exist. By metric relabeling time, that metadata is normally gone.

### 5.4. Target Labels, `__address__`, and `instance`

Internal labels controlling scrape routing:

- `__address__`: `host:port` that Prometheus scrapes.
- `__scheme__`: HTTP or HTTPS.
- `__metrics_path__`: path to the metrics endpoint.
- `__param_<name>`: HTTP query parameters.
- `__tmp*`: temporary labels for multi-step relabeling.

Once target relabeling finishes, labels starting with `__` are generally removed after internal routing semantics are applied. `instance` is usually derived from `__address__` if unset.

If you rewrite `__address__` to point at a centralized proxy/exporter and forget `instance`, multiple targets can collide into a single identity. Relabeling design must separate **source identity** from **scrape destination**.

### 5.5. `keep`, `drop`, and Regex Matching

Example:

~~~yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
~~~

With `keep`, a target stays only when the concatenated `source_labels` string matches the regex. With `drop`, a target is discarded when the regex matches:

~~~yaml
relabel_configs:
  - source_labels: [env]
    regex: test|dev
    action: drop
~~~

Prometheus relabeling uses RE2 regexes and is **anchored/full-match by default**. To match a substring, wrap it appropriately, such as `.*test.*`. Broad patterns like `.*` easily drop unintended targets; prefer well-defined values.

### 5.6. Rules Execute Strictly in Order

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace

  - source_labels: [namespace]
    regex: production
    action: keep
~~~

The second rule sees `namespace` because the first rule created it. Reversing the order causes `keep` to miss and drop all candidates.

With multiple `source_labels`, values are joined by `separator` (default `;`). For example, `[namespace, team]` produces `production;payments`; the regex must match that joined form.

### 5.7. Saved Cost vs. Lost Visibility

Target filtering avoids the entire scrape of dropped targets, yet also sacrifices:

- `up` and `scrape_duration_seconds` for that target.
- Operational metrics only that target provides.
- Data consumed by alerts, service-level recording rules, or capacity dashboards.
- Visibility into whether a target is actually down vs. excluded by discovery policy.

Before rollout, verify target inventory, scrape job owners, and expected-target alarms. To see if a target was dropped, inspect the Service Discovery/Targets UI against expected inventory.

## 6. Filtering Samples: `metric_relabel_configs` Post-Scrape, Pre-Ingest

When you must keep scraping a target for monitoring yet do not want to ingest every metric it exposes, use `metric_relabel_configs`.

### 6.1. Example: Dropping Unneeded Metric Families

~~~yaml
scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-a:8080

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_request_payload_bytes|temporary_cache_object_count"
        action: drop
~~~

Prometheus still:

1. Sends an HTTP request to `checkout-a:8080/actuator/prometheus`.
2. Downloads the response and parses metrics.
3. Attaches target labels and runs `metric_relabel_configs`.
4. **Skips ingesting** samples matching the regex into the local TSDB.
5. Ingests all other valid samples.

Because drops occur **after network scraping**, never say "metric relabeling cuts scrape bandwidth"—the full payload was still transferred. It does reduce samples entering Head/WAL/TSDB and remote write.

### 6.2. Filtering by `__name__` Requires Understanding Metric Families

A classic histogram:

~~~text
http_request_duration_seconds_bucket
http_request_duration_seconds_sum
http_request_duration_seconds_count
~~~

If you drop only `_bucket` while keeping `_sum`/`_count`, you can still compute mean latency from sum/count, yet **you lose the bucket series needed for classic histogram p95**.

Never deploy a blanket `.*bucket.*` drop regex if latency alerts use `histogram_quantile()`. Build allowlists/denylists around truly unused metric families paired with a consumer dependency map.

### 6.3. Whitelisting Metric Names — Comes with Risk

Example *only when an explicit inventory exists*:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "http_requests_total|process_resident_memory_bytes|jvm_memory_used_bytes"
    action: keep
~~~

This policy drops every other metric scraped from the target. Pro: major ingestion reduction. Con: useful new metrics introduced by app/exporter upgrades **silently never enter the TSDB**.

Where metric names evolve often, strict allowlists can cause missing data on every deploy. Monitor `scrape_samples_post_metric_relabeling`, confirm `up`, and get owner approval on the kept list.

### 6.4. Does Not Apply to `up` and Self-Generated Scrape Series

Prometheus documentation states that `metric_relabel_configs` **does not apply to automatically generated time series such as `up`**.

Therefore:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: up
    action: drop
~~~

**cannot** be used to remove `up` as you might expect. Scrape-health series are synthesized by Prometheus itself, not read from exporter response lines during metric relabeling.

To stop scraping a target altogether, use target filtering. Never confuse `up=0` with `up` missing because the target was dropped.

### 6.5. Filtering by Sample Labels

Suppose an exporter exposes:

~~~text
application_task_events_total{service="checkout",stage="debug"} 150
application_task_events_total{service="checkout",stage="business"} 870
~~~

You can drop only the debug series:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__, stage]
    separator: ";"
    regex: "application_task_events_total;debug"
    action: drop
~~~

`source_labels` order and `separator` must match actual values. If `stage` is missing, the joined string differs; never apply a rule by assumption without testing.

### 6.6. `labeldrop` and `labelkeep` Are Not Dropping Samples

Example:

~~~yaml
metric_relabel_configs:
  - regex: "request_id"
    action: labeldrop
~~~

This **strips the label** from samples rather than dropping the samples themselves. Risk: two series originally distinct **only by `request_id`** collapse into one label set post-relabel. When multiple samples at the same timestamp produce the same label set, duplicate/out-of-order errors or data conflicts occur.

**Never solve dynamic cardinality labels by blindly dropping labels post-scrape.** Fixing instrumentation before series creation avoids wasted CPU and collisions. If using `labeldrop`/`labelkeep`, prove resulting label sets stay unique and preserve dimension meaning.

### 6.7. Metric Relabeling Does Not Reduce Exporter CPU

The exporter still computes, formats, and returns every metric before Prometheus discards some. If the problem is the exporter taking 10 seconds to render responses or huge payloads, **filtering at the source/collector or dropping targets** has far greater impact.

Metric relabeling fits when a scraped target stays essential and certain metrics cannot be turned off at the source; then the primary goal is **cutting local ingestion/storage**, not reducing upstream data generation.

## 7. `write_relabel_configs`: Filtering Before Remote Write

Prometheus can store data locally and forward samples to a long-term remote backend such as a remote-write compatible system. `write_relabel_configs` operates **after local ingestion**, right before sending to each remote endpoint.

### 7.1. Example: Shipping Only Application Metrics

~~~yaml
remote_write:
  - url: https://remote-metrics.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_.*|http_requests_total"
        action: keep
~~~

The URL is an **illustrative placeholder**, not a live endpoint. Configure proper TLS, auth, tenant headers, and secret management before real use.

Effects:

- Local Prometheus **still scrapes and ingests** metric families outside the allowlist.
- Series excluded from remote write **still exist in the local TSDB**.
- The remote endpoint receives only matching samples (barring version-specific metadata/remote-write behavior that should be checked).
- Egress and remote storage costs may fall; local CPU/memory/disk **are not saved at earlier stages** merely by adding this rule.

### 7.2. Each Remote Endpoint Can Have Its Own Policy

~~~yaml
remote_write:
  - url: https://short-term.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [team]
        regex: payments
        action: keep

  - url: https://archive.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "business_.*"
        action: keep
~~~

Filtering can be tailored per remote receiver. However, labels like `team` must be present consistently on samples and align with policies; if a label is absent, `keep` can drop everything unintentionally.

Never embed real bearer tokens in YAML examples; remote write carries its own security and network cost considerations.

### 7.3. Remote Write and External Labels

Prometheus supports `external_labels` to identify cluster/replica when shipping externally. Current documentation notes that write relabeling runs **after external labels** are applied.

Thus `write_relabel_configs` can inspect configured external label dimensions, yet must not rely on labels that do not yet exist when the rule runs.

### 7.4. `alert_relabel_configs` Does Not Filter Metric Samples

Alongside `relabel_configs`, `metric_relabel_configs`, and `write_relabel_configs`, Prometheus offers `alert_relabel_configs` before sending alerts to Alertmanager.

That is **a different pipeline**: it modifies alert label sets without cutting scraped samples or TSDB storage. Never confuse ingestion optimization with `alert_relabel_configs`.

## 8. Picking the Right Stage: Decision Matrix

| Symptom / optimization goal | Primary intervention | Why? |
| --- | --- | --- |
| `user_id` label spawning millions of series | Fix instrumentation / source labels | Stops series creation at the origin |
| Exporter has many unused collectors | Disable collectors in exporter | Saves rendering, network, parsing, ingestion |
| Prometheus accidentally scrapes dev/staging | Target discovery filter / `relabel_configs` | Never scrapes out-of-scope endpoints |
| Target must keep `up`, yet has extra debug metrics | `metric_relabel_configs` | Keeps target health, cuts local ingest of extras |
| Local TSDB is small, remote storage is expensive | `write_relabel_configs` | Cuts remote shipping/storage per needs |
| Scrape CPU/network very high, metric relabel already drops 90% | Fix exporter/source or target selection | Metric relabel still downloads/parses full payload |
| Only a chart returns too many series | Optimize PromQL/recording rules and labels | Cuts query output; check ingest too if needed |
| Target returns huge payload and scrapes time out | Trim metrics at source, adjust collectors | Cuts cost before network/parsing |
| High series churn on rollouts | Stabilize labels, instrumentation, discovery | Avoids unnecessary new identities |
| Remote write lags while local stays healthy | Inspect remote filters/queue/network/backend | Separates remote bottleneck from TSDB |
| Need fewer samples/s while keeping all families | Consider `scrape_interval` per SLO | Fewer scrapes, lower resolution |
| Need protection from runaway exporter | Appropriate `sample_limit`/`label_limit` | Scrape-failing guardrail, not routine tuning |

### 8.1. Every Decision Needs Evidence of Metric Dependencies

Before dropping any metric, check:

- Which dashboards use it?
- Which alerting/recording rules depend on it?
- Do runbooks rely on it during incidents?
- Do other teams or remote consumers depend on it?
- Is there an equivalent replacement with the same meaning and unit?
- If the metric disappears, will `absent()` alerts or coverage checks catch it?

A metric absent from daily overview dashboards can still be critical during rare incident investigations.

## 9. Limits: `sample_limit`, `label_limit`, and `body_size_limit`

Limits in `scrape_config` are **safety guardrails** when a target suddenly emits excessive data. They are not "drop extra samples and save the rest."

### 9.1. Limit Configuration Example

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: [checkout-a:8080]

    sample_limit: 50000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 512
    body_size_limit: 20MB
~~~

Thresholds above are illustrative and must match exporter output and actual needs. A Java exporter with many histogram buckets needs a different limit from `node-exporter`; setting limits too low causes continuous scrape failures.

### 9.2. Exceeding `sample_limit` Fails **the Entire Scrape**

Prometheus documentation states `sample_limit` applies to samples **after metric relabeling**. If exceeded, **the whole scrape is treated as failed**, rather than ingesting the first 50,000 samples and ignoring the rest.

When a scrape fails, `up` for that target becomes `0` and no application metrics are ingested for that cycle. Misconfigured limits can break monitoring instead of safely saving space.

### 9.3. Label Limits

- `label_limit`: max labels **per sample** after metric relabeling.
- `label_name_length_limit`: max length per label name, measured in **bytes**.
- `label_value_length_limit`: max length per label value, also in **bytes**.

If any sample exceeds a limit after metric relabeling, the whole scrape can be marked failed. UTF-8 characters can take multiple bytes; do not confuse "512 bytes" with 512 Unicode characters.

### 9.4. `body_size_limit` Runs Earlier and May Be Experimental

The body limit checks the **uncompressed response body size**. If exceeded, the scrape fails—Prometheus does not parse just the first 20 MB.

Prometheus docs describe `body_size_limit` as **experimental** in certain versions. Verify version and feature status before relying on it in production.

### 9.5. `target_limit` Guards Target Count, Not Per-Target Size

A job can cap the number of unique targets after relabeling. When exceeded, Prometheus can mark excess targets as failed without scraping them, subject to version-specific semantics; documentation flags this option as experimental.

This is no substitute for writing accurate discovery selectors. If a controller generates 50,000 unwanted targets, fix Service Discovery / target filtering rather than using a limit to clamp the symptom.

### 9.6. Scrape Timeout and Interval Are Not Label Filters

Example:

~~~yaml
scrape_interval: 30s
scrape_timeout: 10s
~~~

These control collection cadence and maximum scrape duration. On timeout, the entire scrape fails. Lowering frequency cuts samples/second at the cost of resolution and slower change detection.

Never lengthen the interval solely to hide an overly slow exporter without investigating root cause and SLOs. For counter rates, windows like `rate(...[5m])` must still contain enough samples after any interval change.


## 10. Measuring Impact with Scrape and TSDB Metrics

### 10.1. Per-Target Metrics

Prometheus automatically generates scrape observation metrics, typically including:

| Metric | Meaning |
| --- | --- |
| `up` | 1 when scrape succeeded; 0 when scrape failed |
| `scrape_duration_seconds` | Scrape duration |
| `scrape_samples_scraped` | Samples returned by target in the scrape |
| `scrape_samples_post_metric_relabeling` | Samples remaining after metric relabeling |
| `scrape_series_added` | New series added in the scrape per metric semantics |

These describe a single scrape; they do not equal samples/second or total active series. Check documentation and live data for your running version.

### 10.2. Measuring Before and After Metric Relabeling

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Example target:

~~~text
Samples exposed:         20,000
Samples after relabel:    8,000
Samples dropped:         12,000
Drop percentage = 12,000 / 20,000 = 60%
~~~

Difference query:

~~~promql
clamp_min(
  scrape_samples_scraped{job="checkout"}
  - scrape_samples_post_metric_relabeling{job="checkout"},
  0
)
~~~

For standard scrape-generated metrics of the same target, `job/instance` labels typically match. With custom aggregation/relabeling, verify vector matching before trusting the output.

Retention ratio with zero-division guard:

~~~promql
(
  100 *
  scrape_samples_post_metric_relabeling{job="checkout"}
  /
  scrape_samples_scraped{job="checkout"}
)
and on(job,instance)
(
  scrape_samples_scraped{job="checkout"} > 0
)
~~~

Unit is **percentage of samples kept**. When a target vanishes from discovery, both metrics disappear; an empty vector does not mean "100% cleanly filtered."

### 10.3. Aggregating by Job

~~~promql
sum by(job) (
  scrape_samples_scraped{job=~"checkout|payment"}
)
~~~

~~~promql
sum by(job) (
  scrape_samples_post_metric_relabeling{job=~"checkout|payment"}
)
~~~

This is the sum of **observed per-scrape samples** across targets with present series, not samples/s. If the entire job scrapes steadily every 15 seconds, you can estimate:

~~~text
samples/s ≈ total samples per scrape / 15
~~~

When targets use mixed intervals or fail scrapes, dividing by one constant is inaccurate.

### 10.4. Scrape Duration

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

If metric relabeling drops 80% of samples while scrape duration barely changes, that is expected because the exporter still generates the payload and Prometheus still downloads/parses it.

Turning off collectors at the source **can** cut scrape duration and payload too. Actual savings still depend on exporter CPU, serialization, HTTP compression, network latency, and caching.

### 10.5. Head Series and Ingestion

~~~promql
prometheus_tsdb_head_series
~~~

This tracks Head series of the **Prometheus instance**, not a single job. Previously ingested series linger for a period, so Head count does not necessarily drop immediately after filtering.

Using the counter when present in your version:

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Returns **samples/second** appended to the Head. Never write `rate(scrape_samples_scraped[5m])` and call it ingest rate: `scrape_samples_scraped` is a gauge.

Also monitor:

~~~promql
sum by(job) (scrape_series_added)
~~~

This reveals new series/churn per scrape, not a cumulative counter.

### 10.6. Verifying Target Coverage

~~~promql
count by(job) (up)
~~~

counts targets with an `up` sample present, whereas:

~~~promql
sum by(job) (up)
~~~

counts series where `up=1`. When a target is filtered out before scraping, it **does not become `up=0`**; its series may simply vanish. Monitor expected target inventory independently so missing critical targets are caught.

### 10.7. Expected Post-Change Trends

| Intervention | Samples scraped | Post-metric-relabel | Local ingest | Reading the result |
| --- | --- | --- | --- | --- |
| Turn off metric at source | Drops | Drops | Drops | Can cut network and exporter CPU too |
| Drop target | Scrape metric series vanish for target | Series vanish | Target not ingested | Coverage changes |
| Metric relabel drop | Nearly unchanged | Drops | Drops | Network still transfers full payload |
| Write relabel drop | Unchanged | Unchanged | Unchanged | Remote egress drops |
| Grafana-only output filter | Unchanged | Unchanged | Unchanged | Only query/panel output changes |
| Raise scrape interval | Per-scrape samples nearly unchanged | Per-scrape samples nearly unchanged | Samples/s usually drops | Lower resolution |

These are directional trends; measure reality rather than using the table to guarantee exact percentage savings.

## 11. End-to-End Configuration Example and Result Tracing

Suppose a hypothetical Prometheus needs to scrape two checkout production targets, drop the test target, exclude debug metrics, and ship remotely only samples labeled `service="checkout"`.

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus

    static_configs:
      - targets: [checkout-a:8080, checkout-b:8080]
        labels:
          env: prod
          service: checkout
      - targets: [checkout-test:8080]
        labels:
          env: test
          service: checkout

    # Pre-scrape: drop non-production targets.
    relabel_configs:
      - source_labels: [env]
        regex: prod
        action: keep

    # Post-scrape: drop two debug metric families pre-ingest.
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_debug_payload_bytes|checkout_temp_object_count"
        action: drop

    # Safety guardrail; exceeding fails entire scrape.
    sample_limit: 50000
    scrape_timeout: 10s

remote_write:
  - url: https://remote-metrics.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [service]
        regex: checkout
        action: keep
~~~

This is an educational example; the remote URL is a placeholder lacking auth/TLS/tenant config, and metric families and limits must be verified. Never apply directly in production without a proper deployment/rollback pipeline.

### 11.1. Tracing the Targets

| Target | `env` label | Target relabel | Debug metrics | Remote write |
| --- | --- | --- | --- | --- |
| `checkout-a` | prod | Kept and scraped | Dropped pre-local-ingest | `service=checkout` samples shipped |
| `checkout-b` | prod | Kept and scraped | Dropped pre-local-ingest | `service=checkout` samples shipped |
| `checkout-test` | test | Dropped pre-scrape | Payload never downloaded | No samples shipped |

Keeping remotely by `service` assumes samples actually carry that label after ingestion/external labels. If missing, `keep` can drop all intended data.

### 11.2. Verifying in Prometheus

~~~promql
up{job="checkout",env="prod"}
~~~

~~~promql
sum by(job) (scrape_samples_scraped)
~~~

~~~promql
sum by(job) (scrape_samples_post_metric_relabeling)
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Verify a concrete application metric:

~~~promql
http_server_requests_seconds_count{service="checkout"}
~~~

Verify exact metric names in your environment; if the framework does not expose it yet, an empty query does not prove the filter failed.

### 11.3. Actual Scope of Savings

- Test-target filter: eliminates network and ingest from the test target.
- Debug-metric filter: eliminates local ingest yet does not shrink HTTP payloads from prod targets.
- Remote-write filter: trims data shipped to the long-term endpoint without cutting local ingestion.

If you remove metric relabeling and keep only write relabeling, debug metrics **remain stored locally**.

## 12. Policy Selection Scenarios

### 12.1. Vendor Exporter Whose Source Code Cannot Be Modified

The exporter returns 80,000 samples/scrape; only 10,000 are useful.

1. Look for exporter flags that disable unused collectors.
2. If the target is wholly unnecessary, drop the target in discovery.
3. If the target must stay, use metric relabeling with a verified metric family list.
4. Watch high `scrape_samples_scraped` and scrape duration.
5. If exporter CPU/network is the primary bottleneck, reduce emission at the source rather than filtering solely post-scrape.

### 12.2. Overly Broad Kubernetes Discovery

A `role: pod` job without namespace/team filtering accidentally scrapes many temporary Pods.

1. Inspect discovery metadata and the Service Discovery UI.
2. Apply selectors at the discovery source where supported.
3. Use target `relabel_configs` with `keep` on namespace/annotation/team.
4. Verify exact ports, paths, schemes, and retained targets.
5. Monitor expected target coverage rather than just counting `up=0`.

If a Pod should not be scraped at all, **do not use metric relabeling to drop 100% of its samples**, because HTTP requests and parsing still run.

### 12.3. Long-Term Storage Needs Only Aggregated SLIs

Local Prometheus keeps full metrics for 15 days of incident debugging; remote storage only needs request rate, error ratio, and selected latency aggregates.

Verified recording rules combined with `write_relabel_configs` can cut remote egress. Still monitor rule outputs and backend schemas; remote policies do not remove raw local series.

### 12.4. Histogram with Too Many Buckets

Review SLO thresholds and dashboards before trimming buckets. If classic histogram p95 is a critical signal, never drop `_bucket` blindly.

If migrating to native histograms, confirm exporters, Prometheus, and remote backends support the same sample type/schema. Never claim native histograms are always cheaper in every workload.

### 12.5. Lengthening `scrape_interval` from 15s to 60s

Samples/s drops by roughly four times when other conditions remain constant. However:

- Scrape failures are detected later.
- `rate(...[1m])` may lack samples or become noisy.
- SLOs/alerting rules must be re-evaluated for reaction time.
- Brief events can miss metrics entirely.
- Distinct label sets generally **do not** shrink fourfold.

This is a resolution trade-off, not a cardinality fix.


## 13. Safe Rollout: Thorough Checks Before Cutting Data

### 13.1. Lock Down Required Metrics and Targets

Before writing drop rules, build an owner-backed inventory:

~~~text
Targets to keep:
  checkout production instances
  critical database/node exporters

Metrics to keep:
  up
  HTTP request count, error rate
  histogram buckets for p95 latency
  JVM / CPU / memory / GC needed for runbooks
  queue depth and consumer saturation

Consumers:
  Grafana dashboards
  recording/alerting rules
  remote write/long-term storage
  on-call runbooks
~~~

This list is illustrative. Each organization has different critical metrics; never copy one universal allowlist across all projects.

If alerts use `histogram_quantile()`, confirm histogram metrics stay complete post-filter. If alerts use `absent(metric)`, dropping data can trigger permanent firing. Agree on schema updates before rollout.

### 13.2. Measure Baselines over Matching Scope

Record at least:

- Discovered vs. actively scraped target counts.
- `up` and `scrape_duration_seconds`.
- `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling`.
- New series/churn per target and Prometheus Head series.
- TSDB sample append rate and disk/WAL usage.
- Remote write queue/egress if remote shipping is involved.
- Query latency, dashboard samples, and critical SLOs/alerts.

Compare across stable `job/instance/cluster` labels. If the rollout changes labels too, reconcile against inventory so losing one series and spawning another isn't misread as performance savings.

### 13.3. Change One Layer at a Time

Preferred sequence:

~~~text
1. Instrumentation/exporter: cut unneeded emission at the source
2. Discovery/target relabel: drop out-of-scope endpoints
3. Metric relabel: drop unneeded samples from kept targets
4. Remote write relabel: filter per remote endpoint
5. Query tuning: optimize consumption of retained data
~~~

Not every system needs all five steps. Each change should have a clear goal, owner, and rollback so impacts can be isolated.

### 13.4. Test YAML and Semantics

Check syntax:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

**Passing syntax check does not mean regexes match business intent.** Test against real or staging target/label sets:

- Is the target list **before and after** `keep/drop` accurate?
- Are `__meta_*` labels still present during the target phase?
- Are any SLO metric families accidentally filtered out?
- Does `labeldrop` cause colliding series identities?
- Post-`metric_relabel_configs`, does any target exceed `sample_limit`?
- Does the remote write policy match external labels and tenant requirements?

Rule tests via `promtool test rules` validate PromQL alert/recording rules over synthetic inputs, **not the full target/metric relabeling pipeline**; inspect actual scrapes and targets separately.

### 13.5. Canary and Reload

Start in an authorized environment/cluster/instance:

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

And execute critical queries from Grafana and alerting rules.

Prometheus reloads configuration on `SIGHUP`; HTTP `/-/reload` works only when enabled and permitted by policy. Never assume public HTTP reload is enabled by default; follow approved deployment pipelines and check Prometheus logs for reload success.

### 13.6. Abort / Rollback Criteria

Roll back immediately if:

- Critical targets vanish from `up` or scrape health breaks.
- An SLO dashboard or recording/alerting rule loses data.
- New sample/label/body limits cause widespread scrape failures.
- `labeldrop` triggers duplicate label-set ingestion errors.
- Remote backends stop receiving essential series.
- Scrape CPU/network fails to drop despite the stated goal while observability impact is large.

Rollback only restores **data for subsequent scrapes**. Samples dropped pre-ingest or pre-remote-write **are not automatically backfilled**. That makes pre-production canarying and validation far safer than reacting after data loss.

### 13.7. After Successful Rollout

Keep monitoring long enough to observe both ingestion and compaction:

- Post-metric-relabel samples/scrape drop as projected.
- Head series/churn stabilize and new blocks have expected sizes.
- Scrape duration/network drop when source or target selection changed.
- Remote egress drops when remote filtering changed.
- Alerting, dashboards, and runbooks still read required metrics.
- No new remote-write backlogs, TSDB corruption, or scrape failures appear.

**Historical block** sizes can stay high until retention/compaction ages them out; that alone does not mean filtering failed.

## 14. Troubleshooting When Data Reduction Breaks Monitoring

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| A job loses all targets | Target `keep` matcher did not match | Check Service Discovery and regex |
| `up=1` yet app metrics empty | Metric relabel allowlist/drop too broad | Compare raw exporter vs. post-relabel count |
| `scrape_samples_scraped` high, post-relabel low | Metric relabeling filtering many samples | Verify only permitted metric families are dropped |
| Both sample counts nearly equal | Filter missing or unmatched | Check `__name__`/labels and rule order |
| Post-relabel count equals 0 | Allowlist dropped every exporter metric | Check business impact; never call it success |
| `up=0` right after setting `sample_limit` | Post-relabel samples exceeded cap | Check target scrape error and limit |
| `up=0` after setting `body_size_limit` | Uncompressed payload exceeded cap | Trim at source; metric relabel hasn't run yet |
| p95 latency No data | `_bucket` series were dropped | Restore histogram family or redesign properly |
| `up==0` fails to detect down Pod | Pod dropped pre-scrape | Monitor expected targets/inventory separately |
| Head series doesn't drop immediately | Old series persist or new ones keep spawning | Watch over time and inspect source |
| Local disk stays high despite lower remote egress | Used only write relabeling | Local savings require source/target/metric filtering |
| Exporter CPU stays high | Metric relabeling doesn't cut exporter rendering | Disable collectors/metrics at source |
| Source trimmed metrics yet alerts fail | Dependent metrics disabled | Review dependency map and roll back |
| Grafana shows fewer series, TSDB still bloats | Filtered only in query/panel | Fix upstream ingestion |
| Series collisions or duplicate errors | `labeldrop` stripped identifying label | Fix metric dimensions at source |
| `metric_relabel_configs` doesn't drop `up` | `up` is synthesized by Prometheus | Understand pipeline; filter targets if not scraping |
| Remote write stops receiving data | `write_relabel_configs keep` wrong label/regex | Check external labels, tenant, backend |
| `promtool check config` PASS yet targets missing | Valid YAML, wrong policy logic | Canary and inspect discovered/dropped targets |
| Rate queries empty after raising interval | Range window too short | Widen rate window for enough samples; review latency SLO |
| Disk fills during compaction | Insufficient headroom while old/new blocks coexist | Fix sizing/retention/ingest; never delete files manually |

### 14.1. When a Target Vanishes, `up==0` May Stop Alerting

~~~promql
up{job="checkout"} == 0
~~~

detects only targets known to Prometheus whose scrape failed. If a target is **filtered pre-scrape**, it no longer has an active `up` sample, so the query returns empty.

To detect **the entire job** missing:

~~~promql
absent(up{job="checkout"})
~~~

However, `absent` cannot detect one missing replica while other replicas stay present. Accurate coverage requires expected replica counts from inventory/deployment state.

### 14.2. `labeldrop` Does Not Perform Aggregation

Two series:

~~~text
api_latency_seconds{uri="/orders/1",method="GET"} 0.2
api_latency_seconds{uri="/orders/2",method="GET"} 0.3
~~~

If you drop `uri`, both become:

~~~text
api_latency_seconds{method="GET"}
~~~

This **does not** compute an average of 0.25 or sum of 0.5. It collides two samples onto the same label set, causing duplicate/out-of-order errors or semantic corruption. Aggregation requires proper semantics at the source or in PromQL/recording rules.

### 14.3. Histogram Missing Buckets Due to Filtering

Query:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

cannot compute classic histogram p95 if all `_bucket` series were dropped. Never patch No data to 0; keep required series or switch to a verified metric design after checking SLOs.

### 14.4. `sample_limit` Can Pass If Metric Relabeling Cuts Early Enough

Suppose:

~~~text
Samples exported: 70,000
sample_limit: 50,000
Metric relabel drops: 30,000
Remaining: 40,000
~~~

Because `sample_limit` applies **after metric relabeling**, the scrape stays under 50,000. Even so, the exporter still generated and sent all 70,000 samples.

Conversely, if `body_size_limit` is exceeded during download, metric relabeling **cannot save** that scrape.

### 14.5. Why Doesn't Disk Usage Drop Immediately?

The TSDB already persisted historical series in blocks. Trimming instrumentation or metric relabeling only prevents **future samples** from being written; older data stays until retention/compaction removes it. Never manually delete `wal/`, `index`, or ULID block directories to pretty up numbers.

## 15. Three Ways to Cut Samples by 80% Have Very Different Effects

An exporter outputs 100,000 samples every 15 seconds. The team wants only 20,000 samples retained.

### A — Reduce at the Source

~~~text
Exporter output: 20,000 samples
Scrape network/parse: drops with output
Local ingest: 20,000
Remote write: generally drops with local
Exporter CPU: can drop by skipping unused metrics
~~~

This offers the broadest multi-layer savings while still requiring protection of critical metrics.

### B — Filter via Metric Relabeling

~~~text
Exporter output: 100,000 samples
Scrape network/parse: still processes 100,000
Metric relabel: drops 80,000
Local ingest: 20,000
Remote write: receives samples remaining post-local-ingest
~~~

Useful when the exporter cannot be edited, yet exporter CPU and scrape network traffic remain high.

### C — Filter Only via Write Relabeling

~~~text
Exporter output: 100,000 samples
Scrape network/parse: still 100,000
Local ingest: still 100,000
Remote write: ships only 20,000 samples
~~~

Appropriate only when saving remote egress/storage; does not relieve local TSDB/WAL overload.


## 16. Practice Exercises and Answers

### Exercise 1 — Filtering Non-Production Namespaces

Prometheus uses broad Kubernetes Pod discovery, and the goal is to **avoid sending HTTP scrapes** to Pods in namespace `dev`. Pick `relabel_configs`, `metric_relabel_configs`, or `write_relabel_configs`?

**Answer:** Use a discovery filter or `relabel_configs` before scraping. Metric relabeling still downloads/parses the response, while write relabeling only filters remote shipping after local ingestion.

### Exercise 2 — Important Target with Extra Debug Metric

An exporter must keep HTTP request metrics, `up`, and JVM memory for incidents, while `debug_payload_bytes` should not be ingested. What should you do?

**Answer:** If you control the app/exporter, disable the debug metric at the source. Otherwise use `metric_relabel_configs` with an exact `__name__` matcher without dropping the whole target.

### Exercise 3 — Cutting Remote Cost While Keeping Full Local Data

Local Prometheus must retain full metrics for 15 days. Long-term remote storage only needs aggregated SLIs. Where should you filter?

**Answer:** `write_relabel_configs` on the remote endpoint, potentially paired with recording rules producing semantically valid SLIs. Local ingestion does not shrink automatically.

### Exercise 4 — Calculating Cardinality

An HTTP metric has 20 instances, 30 routes, 4 methods, and 5 status codes. Maximum possible series if every combination appears?

**Answer:** `20 × 30 × 4 × 5 = 12,000` series. Adding a label with 100 values per combination can create `1,200,000` series.

### Exercise 5 — Estimating Sample Rate

100,000 series emit one sample every 15 seconds. What is the ideal rate?

**Answer:** Roughly `100,000/15 ≈ 6,667 samples/s`. Adjust for failed scrapes, absent series, mixed scrape intervals, and data types.

### Exercise 6 — How Much Did Metric Relabeling Drop?

A target reports `scrape_samples_scraped=20,000` and `scrape_samples_post_metric_relabeling=8,000`.

**Answer:** Dropped 12,000 samples, a **60%** drop rate. Do not claim HTTP scrape bandwidth fell 60% because the exporter still sent 20,000 samples.

### Exercise 7 — Why Didn't `up` Get Dropped?

You added a metric relabel regex matching `up`, yet `up` series still appear.

**Answer:** `up` is synthesized by Prometheus itself and bypasses metric relabeling applied to exporter samples. To stop monitoring the target, filter at the target stage while tracking coverage.

### Exercise 8 — Does `labeldrop` Compute an Average?

Two series differing only by `uri` have values 0.2 and 0.3 at the same timestamp. Dropping `uri` produces average=0.25?

**Answer:** No. Dropping the label collapses both onto the same label set, causing duplicate/out-of-order conflicts. Computing an average requires proper aggregation at the source or via PromQL/recording rules.

### Exercise 9 — `sample_limit`

`sample_limit=50,000`, and 52,000 samples remain after metric relabeling. Does Prometheus ingest the first 50,000?

**Answer:** No. By Prometheus configuration, **the whole scrape is considered failed** if post-metric-relabel samples exceed `sample_limit`.

### Exercise 10 — `body_size_limit`

Uncompressed scrape body is 30 MB, `body_size_limit=20MB`, even though metric relabeling plans to drop 90% of samples. What happens?

**Answer:** The scrape is rejected at the body limit; metric relabeling cannot save it because it runs after downloading the body.

### Exercise 11 — Anchored Regex

Target has `env="prod-east"`, and a rule sets `regex: prod` with `action: keep`. Is the target kept?

**Answer:** No. Relabel regexes match the full string by default. To match values starting with `prod`, use an appropriate pattern like `prod.*`, avoiding accidental over-matching.

### Exercise 12 — Missing Metadata

A rule inside `metric_relabel_configs` references `__meta_kubernetes_namespace` and never matches. Why?

**Answer:** Internal discovery labels are processed and stripped after target relabeling. Copy needed values to regular labels like `namespace` inside `relabel_configs`.

### Exercise 13 — Missing One Replica

Target `prod-b` was dropped by target relabeling. Will `up{job="checkout"}==0` alert that `prod-b` is down?

**Answer:** No, because a dropped target has no active `up` series. Monitor expected replica inventory and discovery coverage separately.

### Exercise 14 — Lengthening Scrape Interval

Does raising `scrape_interval` from 15s to 60s shrink label-set cardinality fourfold?

**Answer:** No. It mainly cuts sample density over time without removing label sets. Rate queries and alerts can also lose resolution.

### Exercise 15 — Why Doesn't Disk Shrink Immediately?

After metric relabeling, post-relabel samples drop sharply, yet TSDB disk stays large. Is the rule broken?

**Answer:** Not necessarily. Historical blocks remain until retention/compaction, and old Head series follow their lifecycle. Measure newly ingested samples and new blocks before concluding.

### Exercise 16 — Do Recording Rules Cut Raw Ingestion?

You add recording rule `service:http_requests:rate5m` and switch dashboards to it. Does raw `http_requests_total` automatically vanish from the TSDB?

**Answer:** No. Raw samples are still scraped and ingested unless separately filtered; recording rules add new series for computed outputs.

### Exercise 17 — Syntactically Valid Debug Drop Policy

Write `metric_relabel_configs` dropping all metrics starting with `checkout_debug_`.

**Answer:**

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "checkout_debug_.*"
    action: drop
~~~

Prometheus relabel regexes are full-match by default; apply only after confirming no needed metrics share that prefix.

### Exercise 18 — `sample_limit` Guardrail After Metric Relabeling

Exporter returns 70,000 samples, `sample_limit=50,000`, metric relabel drops 30,000. Does the scrape exceed `sample_limit`?

**Answer:** No, if exactly 40,000 valid samples remain post-relabel; however, HTTP still downloads and parses the full payload and remains subject to body/time limits.

### Exercise 19 — Relabeling Order

Two rules: one copies `__meta_kubernetes_namespace` to `namespace`, and the other keeps when `namespace="production"`. Reversing their order causes what?

**Answer:** The `keep` rule will not see `namespace` and may drop every candidate. Relabeling executes sequentially top-to-bottom.

### Exercise 20 — Histograms and SLOs

You drop all `http_server_requests_seconds_bucket` series to cut 40% of samples; a p95 query using `histogram_quantile()` turns into No data. Should you keep this optimization?

**Answer:** No, when p95 is a required SLO/alert. Restore the buckets or adopt a verified histogram design validated for accuracy and compatibility.

### Exercise 21 — Source Reduction vs. Metric Relabeling

Two options both cut local ingestion by 80%. Which is likely to cut **exporter CPU** and scrape payload?

**Answer:** Cutting at the source/collector. Metric relabeling runs only after the exporter has generated and sent the payload.

### Exercise 22 — Multiple Remote Endpoints

Prometheus has two `remote_write` endpoints. Can they use different filtering policies?

**Answer:** Yes. Each endpoint has its own `write_relabel_configs`. Verify external labels, auth/tenant config, and expected data on each receiver.

## 17. Pre- and Post-Reduction Operational Checklist

- [ ] Defined specific goal: exporter CPU, scrape network, local TSDB, remote write, or query latency.
- [ ] Mapped pipeline: source → discovery → target relabel → scrape → metric relabel → TSDB → write relabel → remote.
- [ ] Distinguished target, metric family, time series, and sample.
- [ ] Computed cardinality across multiplicative dimensions.
- [ ] Measured active Head series, samples/scrape, samples/s, and series churn.
- [ ] Excluded user/order/request/trace IDs from metric labels.
- [ ] Normalized dynamic URIs to route templates in instrumentation.
- [ ] Kept only metric families providing monitoring/SLO/runbook value.
- [ ] Disabled unused exporter collectors where supported at the source.
- [ ] Checked histogram buckets/labels before reducing series count.
- [ ] Prioritized reduction at the source when instrumentation is under your control.
- [ ] Used discovery filters or `relabel_configs` when a target needs no scraping.
- [ ] Checked `__meta_*` usage and target relabeling order.
- [ ] Ensured `job/instance/cluster/namespace` labels still uniquely identify targets.
- [ ] Understood `keep/drop`, full-match regexes, and `source_labels` separator.
- [ ] Checked Service Discovery/Targets UI to confirm no unintended target drops.
- [ ] Used `metric_relabel_configs` to drop unneeded samples before local ingestion.
- [ ] Avoided expecting metric relabeling to reduce network payloads or exporter CPU.
- [ ] Avoided trying to drop Prometheus-generated `up` via metric relabeling.
- [ ] Kept `_bucket` series whenever classic histogram p95 serves SLOs.
- [ ] Avoided `labeldrop` without verifying against identity collisions.
- [ ] Used `write_relabel_configs` only when cutting remote egress/storage.
- [ ] Avoided treating write relabeling, Grafana queries, or recording rules as raw ingest cuts.
- [ ] Avoided confusing `alert_relabel_configs` with metric sample filters.
- [ ] Understood `sample_limit`/`label_limit`/`body_size_limit` can fail entire scrapes.
- [ ] Evaluated `scrape_interval` trade-offs against incident detection.
- [ ] Measured `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling`.
- [ ] Tracked `up`, `scrape_duration_seconds`, and `scrape_series_added`.
- [ ] Tracked `prometheus_tsdb_head_series` and sample append rate.
- [ ] Reconciled expected target inventory whenever targets are dropped.
- [ ] Checked metric dependencies across dashboards, recording/alerting rules, and runbooks.
- [ ] Ran `promtool check config` before deploying/reloading.
- [ ] Tested regex/label rules against real sample labels in staging or canary.
- [ ] Rolled out incrementally to separate gains from breakage.
- [ ] Prepared owner, rollback plan, and abort criteria.
- [ ] Refused to declare success if any critical SLO metric was lost.
- [ ] Recognized rollback does not backfill previously dropped data.
- [ ] Avoided manually deleting WAL/TSDB blocks to cure runaway cardinality.
- [ ] Documented keep/drop policy and before/after comparison evidence.

**Core takeaway:** Prometheus data reduction works only when applied at **the right stage**. The **application/exporter** controls what gets created; **target relabeling** controls whether a target is scraped; **metric relabeling** trims samples only **after download/parse** and before local TSDB; **write relabeling** trims only data sent to remote endpoints; and **PromQL/Grafana filtering** changes query consumption rather than ingestion. Evaluate every optimization by actual savings while preserving availability, latency, error rate, and saturation signals for on-call operators.

## References

- [Prometheus — Configuration: scrape_config, relabel_configs, metric_relabel_configs, write_relabel_configs, and sample limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Jobs and instances: up, scrape_samples_scraped, and scrape_samples_post_metric_relabeling](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — Instrumentation practices: label cardinality](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Metric and label naming: avoiding unbounded label values](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Storage: Head, WAL, TSDB blocks, retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Query operators and aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — promtool check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/)
- [Grafana — Prometheus data source and query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
