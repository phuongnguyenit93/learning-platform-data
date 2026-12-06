# Bounding Costs, Time-Series Counts, and Query Load

A monitoring system can itself become a source of instability if it collects too many time series, retains data for too long, or executes expensive queries on every alert evaluation. A single label carrying request IDs can spawn millions of series; a histogram with many buckets multiplies across every label combination; a dashboard with many panels querying wide time ranges can overload the query engine. When that happens, the observability system itself slows down, drops data, or fails to evaluate alerts on time.

In DEVOPS_ALERTING_STRATEGY, alert pipeline reliability includes operating the metrics system with predictable cost and load. Cardinality, ingest rate, retention, query complexity, and concurrency must be managed as budgeted resources.

## 1. Three Distinct Cost Drivers

| Layer | Load Drivers | Question to Answer |
|---|---|---|
| Ingest | Active series count, samples/second, scrape frequency, label churn, remote write | How many new samples must be processed every minute? |
| Storage | Sample count, index/metadata, replication, retention, compaction, downsampling | How long must data be kept and how much storage does it consume? |
| Query/evaluation | Series read, time window, query step, aggregation, concurrency, rule evaluation | How much data must each query read and compute? |

These three layers interact yet do not substitute for one another. Shortening retention cuts long-term storage yet does not shrink active ingested series. Lengthening scrape intervals lowers samples/second yet does not reduce cardinality. Recording rules cut redundant work when dashboards read precomputed results, yet source metrics still ingest as before.

When costs rise, first identify which layer is climbing: active series, daily new series, ingested samples, stored bytes, query CPU/memory, or rule evaluations.

## 2. Time Series and Cardinality

A time series is uniquely identified by a metric name plus its full set of label names and values. For example:

~~~text
http_requests_total{service="checkout",environment="production",region="ap-southeast-1"}
~~~

Every distinct label combination forms a separate series. A metric with 5 services, 3 environments, 4 regions, 4 methods, and 5 status classes has a theoretical maximum cardinality of 1,200 series. Adding a label with 100,000 distinct request IDs can multiply series roughly in proportion to those IDs.

Cardinality is more than total series count. Track active series, new series, series churn, samples per second, and cardinality by metric, job, service, and label. A metric with 10,000 stable series can be easier to operate than one with only 2,000 active series that creates and expires tens of thousands of new series every minute.

## 3. Estimating Cardinality Before Releasing a Metric

Before adding a label, estimate its possible values and multiply across existing dimensions. For example, a metric has 12 services, 3 environments, 4 regions, 5 methods, 5 status classes, and 20 endpoint groups. Theoretical maximum cardinality is 12 × 3 × 4 × 5 × 5 × 20 = 360,000 series if every combination appears.

This is a planning upper bound, not an exact forecast. Adding `user_id` with 200,000 values jumps the theoretical bound to 72 billion combinations. Even if only a tiny fraction materializes in practice, it can blow past budgets.

Metric reviews should require metric name and type, label list, meaning per label, max values per label, expected cardinality, consuming dashboards/alerts, owner, and a removal plan if cardinality breaches limits.

## 4. Designing Low-Cardinality Labels

Labels should represent bounded, stable dimensions useful for analysis or routing:

| Recommended | Avoid | Rationale |
|---|---|---|
| `service=checkout` | Unique per-request `request_id` | Request IDs are nearly unique per request |
| `method=GET` or `POST` | `full_url` with query strings | URLs embed IDs, tokens, or arbitrary parameters |
| `status_class=2xx`, `4xx`, `5xx` | Verbatim `error_message` | Messages vary from request to request |
| `region=ap-southeast-1` | `client_ip` | IPs can take millions of values |
| `endpoint_group=orders_read` | Raw route with embedded path IDs | Embedded IDs grow unboundedly |
| `result=success`, `timeout`, `error` | Exception stack traces | Stack traces have massive cardinality |

Per-request identifiers like trace ID, order ID, or user ID belong in access-controlled logs or traces. Use exemplars to link a metric sample to a trace when supported rather than turning trace IDs into time-series labels.

## 5. Histograms and Cardinality Multiplication

Classic histograms emit multiple series per label combination because each bucket is its own time series, typically alongside `_sum` and `_count`. A metric with 100 label combinations and 12 buckets produces roughly:

100 × (12 + 2) = 1,400 series

When designing histograms:

- Choose buckets around latency objectives and SLOs instead of adding dense buckets everywhere unnecessarily.
- Keep meaningful buckets near SLO thresholds and common distribution bands.
- Share identical bucket layouts across instances that must be aggregated so quantile math stays valid.
- Restrict labels on histograms; never attach request IDs, user IDs, or dynamic URLs.
- Evaluate native histograms if your backend and clients support them, verifying compatibility and cost before migrating.

Client-side quantile summaries cannot generally be aggregated accurately across instances like histogram buckets. Pick metric types based on aggregation needs, precision, and metrics-system support.

## 6. Series Churn and Unstable Labels

High cardinality consumes memory/storage, while high churn drives index, head-block, compaction, and metadata overhead. Workloads spinning up fresh series nonstop force the TSDB to allocate and garbage-collect many objects even when average active series looks modest.

Common culprits include continuously changing pod names or container IDs, raw URLs or request IDs, timestamps, ephemeral jobs, free-form exceptions, flapping service discovery, or exporters changing labels on every restart.

Not every pod/instance label is wrong—pod-level splits help during debugging—but evaluate workload lifespan, peak replicas, and replacement rate. If alerts only operate at service level, aggregate by service/cluster and leave instance details in logs or drill-down dashboards.

## 7. Scrape Intervals and Ingest Volume

For steady series, sample ingest rate can be estimated as:

~~~text
samples_per_second ≈ active_series / scrape_interval_seconds
samples_per_day ≈ active_series × 86,400 / scrape_interval_seconds
~~~

Example with 500,000 active series at a 30-second scrape interval:

- Samples/second ≈ 500,000 / 30 = 16,667.
- Samples/day ≈ 500,000 × 86,400 / 30 = 1.44 billion samples.

This is a rough estimate; real volume depends on target availability, scrape failures, series churn, metric relabeling, remote write, and samples per scrape.

Cutting scrape interval from 30s to 15s nearly doubles sample counts for unchanged series while lowering detection latency on brief spikes. Do not give every metric the shortest interval; base intervals on detection objectives, incident speed, and cost. Scrape timeouts should generally stay shorter than scrape intervals to prevent overlapping scrapes.

## 8. Choosing Scrape Frequencies by Criticality

| Signal Type | Illustrative Frequency | Rationale |
|---|---|---|
| Critical SLIs and fast saturation | 10–15 seconds | Catch user-impacting incidents quickly |
| Standard service metrics | 30 seconds | Balance resolution and ingest |
| Slow-moving quotas/capacity | 1–5 minutes | Underlying data changes gradually |
| Inventory/config drift | 5–15 minutes or event-driven | State mutates infrequently |
| Batch/job completion | Event-driven or per job cadence | Matches job lifecycle |

These intervals are illustrative. Factor in scrape lag, alert evaluation, notification delivery, and response targets. A fast SLO burn alert cannot rely on a metric scraped once every 10 minutes.

Do not lengthen scrape intervals for critical metrics solely to hit budget without measuring detection-delay impact. Trim low-value metrics, drop unnecessary labels, or retire unused metrics first.

## 9. Estimating Storage and Retention

Storage consumption depends on sample counts, encoding/compression, indexes, label metadata, replication, compaction, and backend design. No single bytes/sample constant fits all systems.

~~~text
daily_samples = active_series × 86,400 / scrape_interval_seconds
retained_samples = daily_samples × retention_days
estimated_storage = retained_samples × effective_bytes_per_sample
~~~

For example, 500,000 series scraped every 30s over 30 days yields roughly 1.44 billion samples/day and 43.2 billion samples across 30 days.

To convert sample counts into bytes, measure `effective_bytes_per_sample` on your actual backend with representative data. Factors vary by cardinality, label length, compression, indexing, and replication. Rely on live measurements from staging/production rather than treating a generic constant as a guarantee.

Tier retention deliberately: raw/high-resolution data for recent incident triage; aggregated/downsampled data for long-term trends; audit/config/change events under separate policies; logs/traces under separate retention and sampling. Downsampling smooths short spikes and distribution tails—never substitute averages for tail latency when investigating p99.

## 10. Cost Budgets per Team and Service

Metrics budgets keep one noisy service from degrading the whole platform. Monitor active series, daily new series, samples/second, ingest bytes/day, retention bytes, top metrics by cardinality, query CPU/time, samples scanned, concurrency, remote-write backlog, and dropped samples.

Illustrative internal budget tiers:

| Tier | Active Series/Service | Over-Budget Signals |
|---|---:|---|
| Small | Under 5,000 | Warn on rapid growth or forecast breach |
| Medium | 5,000–25,000 | Review when new metrics add >20% |
| Large | 25,000–100,000 | Require owner, dashboard, and cardinality plan |
| Exceptional | Over 100,000 | Require capacity/retention approval and breakdown justification |

These are not universal Prometheus or vendor caps. Small clusters need tighter budgets; massive platforms handle millions of series. Base thresholds on actual capacity, observability platform SLOs, and unit costs.

Review budgets as services scale, expand regions, or add metrics. Never treat budgets as blind hard caps; critical signals may earn approved exceptions while low-value metrics get pruned.

## 11. Controlling Cardinality at Source and Ingest

Preventing bad labels in instrumentation is best, backed by scrape/ingest guardrails:

1. Review label schemas in code and instrumentation libraries.
2. Normalize routes, error classes, and operation names.
3. Drop unneeded labels via metric relabeling or collector processors.
4. Use metric/label allowlists on high-risk jobs.
5. Enforce per-scrape and per-tenant sample/series limits where supported.
6. Monitor dropped metrics and drop reasons.
7. Maintain a rollback process whenever a release spikes cardinality.

Dropping metrics at ingest cuts stored volume yet can silently strip signals needed by alerts. Track which metrics were dropped, from which job, and which rules/dashboards depend on them. Per-scrape sample limits act as safety guardrails, not design fixes—exceeding a scrape limit can fail the entire scrape depending on system configuration.

## 12. Optimizing PromQL Queries and the Query Engine

Query cost depends on selected series, samples inside the window, range length, query step, operators, and concurrency. One overly broad query can scan millions of series on every dashboard refresh.

Optimization principles:

- Filter labels early using exact selectors—especially `environment`, `service`, and `region`.
- Avoid wide regexes when exact matches or allowlists suffice.
- Aggregate before returning data to dashboards if per-instance detail is unnecessary.
- Keep time ranges only as wide as the analysis requires.
- Avoid nested subqueries and multi-dimensional joins without clear justification.
- Do not repeat identical expensive expressions across many panels or rules.
- Offload common repeated math to recording rules.
- Limit dashboard auto-refresh rates and concurrent panel queries.

Example overly broad query:

~~~promql
sum(rate(http_requests_total[1h]))
~~~

Across many environments and services, this reads every matching series. A properly scoped query:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production",
    service=~"checkout|identity|orders"
  }[5m])
)
~~~

Even scoped queries can be costly if underlying label sets are huge. Measure selected series and execution time in the query engine rather than judging PromQL length visually.

## 13. Using Recording Rules Purposefully

Recording rules precompute expressions and persist results as new time series reused by dashboards, alerts, or queries:

~~~yaml
groups:
  - name: service-recording-rules
    interval: 30s
    rules:
      - record: service_region:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total{
              environment="production"
            }[5m])
          )
~~~

Dashboards read pre-aggregated series rather than each panel re-scanning hundreds of thousands of instance-level series. Recording rules shine when expressions run frequently and aggregations fit operational questions.

However, recording rules emit additional output series requiring ingest and storage. Preserving too many dimensions yields little cardinality reduction, and recording rules neither delete source data nor cut scrape/remote-write costs for input metrics.

Name rules consistently, documenting calculation window, retained labels, and owner. Do not over-aggregate early if downstream analysis still needs region, operation, or status-class breakdowns.

## 14. Optimizing Alert Rule Evaluation

Alert rules execute continuously on schedule. An expensive query running every 15 seconds across large series sets creates constant load even when nobody views dashboards.

- Share common calculations across alerts via recording rules.
- Set evaluation intervals from detection objectives and data resolution.
- Scope selectors and aggregations to `service`/`environment`.
- Avoid spawning one alert instance per resource when remediation occurs at service level.
- Keep dynamic values out of alert labels; place request-specific details in annotations or logs.
- Measure query duration and returned series count when adding rules.
- Stagger rule groups so heavy queries do not collide simultaneously.

Never lengthen evaluation intervals to hide costly queries if detection delay breaches objectives. Optimize expressions, trim cardinality, and organize rule groups first.

## 15. Query Concurrency, Limits, and Platform Protection

Query engines need guardrails so a single dashboard or user cannot starve shared resources. Depending on platform, limits cover query timeouts, max samples/series per query, max time range, per-tenant/user concurrency, API rate limits, dashboard refresh caps, CPU/memory quotas, and queue lengths.

When limits trigger, clearly surface which query failed, which tenant/service drove load, and how users can narrow scope. Do not simply raise limits indefinitely—doing so invites query-engine OOMs and cross-tenant outages.

Dashboards should use moderate default time ranges, service/environment template filters, and restrained refresh rates. Overview dashboards should read recording rules or coarse aggregations; detailed drill-downs should fire only when responders select a specific service/region.

## 16. Controlling Remote Write and Ingest Backlogs

In Prometheus remote-write or agent-forwarding architectures, monitor enqueued/sent samples, queue depth, pending samples, retries, backoffs, HTTP 429/5xx, dropped samples, remote-write latency, new/active series per tenant, and WAL growth or sender disk pressure.

When backends slow down, queues grow and data arrives stale. When queues fill or senders run out of disk, samples drop. Alert pipelines must alert on this ingest path via independent channels or local signals—relying solely on remote-written metrics blinds you during write outages.

Never retry infinitely against backend 429s or 5xxs. Enforce backoff, bounded queues, WAL/disk monitoring, and verify catch-up capacity after backend recovery.

## 17. Monitoring Metrics System Health

| Category | Metrics/Signals | Meaning |
|---|---|---|
| Cardinality | Active series, new series, series churn | Detects series growth or continuous churn |
| Ingest | Samples/sec, bytes/sec, rejected/dropped samples | Measures intake rate and errors |
| Scrape | Scrape duration, scrape samples, target up, scrape failures | Catches slow exporters or failed scrapes |
| Storage | Disk usage, WAL size, compaction duration, retention backlog | Catches capacity exhaustion or slow compaction |
| Query | Query duration, samples scanned, timeouts, concurrency, queue wait | Catches query engine overload |
| Rules | Rule evaluation duration, missed evaluations, pending alerts | Ensures alerts compute on time |
| Remote write | Pending samples, retries, dropped samples, delivery lag | Ensures data reaches backend |

Alert on both absolute thresholds and rates of change. For example, warn at 80% active-series budget while alerting early if new-series rate jumps multiples above baseline within minutes—before total active series climbs high.

## 18. Example Alerts for Cardinality and Query Load

Actual metric names vary by Prometheus version, exporter, and vendor. The snippet below illustrates an internal schema:

~~~yaml
groups:
  - name: metrics-platform-capacity
    rules:
      - alert: MetricsActiveSeriesNearBudget
        expr: |
          metrics_active_series
          / metrics_active_series_budget > 0.80
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Active series approaching budget"
          description: "Inspect high-cardinality metrics and new-series creation rate."

      - alert: MetricsSeriesChurnHigh
        expr: |
          rate(metrics_new_series_total[5m]) > metrics_new_series_budget_per_second
        for: 5m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Abnormal spike in new series creation rate"

      - alert: MetricsQueryLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, tenant) (
              rate(metrics_query_duration_seconds_bucket[5m])
            )
          ) > 5
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Metrics backend p95 query latency is high"

      - alert: MetricsSamplesDropped
        expr: |
          increase(metrics_samples_dropped_total[5m]) > 0
        for: 1m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Metrics platform is dropping samples"
~~~

These metrics reflect platform- or internal-exporter conventions rather than universal names across all backends. Ensure budgets are positive and aligned in scope with usage. Query latency histograms require appropriate buckets and tenant labels (omit tenant if unsegmented). Tune thresholds to your observability platform SLOs.

Do not alert solely on active-series budget breaches. When new-series creation spikes, detect it early to isolate offending labels before series accumulate. Rising query latency can also stem from concurrency or storage I/O even with flat cardinality.

## 19. Investigation Workflow When Cost or Load Spikes

1. Identify whether ingest, storage, or query exceeded budget.
2. Inspect active series, new-series rate, churn, and top metrics by cardinality.
3. Hunt for newly introduced labels or abnormal label-value distributions.
4. Correlate start time with recent releases or instrumentation edits.
5. Measure scrape intervals, samples per scrape, and remote-write volume.
6. Check whether retention, replication, WAL, or storage compaction changed.
7. Inspect top-N queries by duration, samples scanned, concurrency, and dashboard refresh rates.
8. Inspect alert rule evaluation durations and recording rule backlogs.
9. Fix by trimming labels, normalizing routes, removing unused metrics, adjusting intervals appropriately, or tuning queries.
10. Verify zero loss of SLI/SLO signals or critical alert coverage.

During sudden cardinality explosions, locate the offending metric and label first instead of slashing retention. When query load climbs while ingest stays flat, inspect dashboards, subqueries, wide ranges, and concurrency. When storage fills, check retention, replication, compression, and obsolete datasets.

## 20. Integrated Example: Request ID Explodes Series Count

A release adds a `request_id` label to `http_requests_total`. Before the release, the metric held ~80,000 active series. One hour later, active series jumped to 1.8 million alongside surging new-series rates, samples/second, TSDB memory, and remote-write queues.

The observability team:

1. Correlates the spike with the release and identifies the new `request_id` label.
2. Confirms the label is nearly unique per request and unnecessary for aggregate alerts.
3. Checks whether any dashboards or alerts query that label.
4. Fixes instrumentation to drop `request_id` from metric labels while keeping correlation IDs in traces/logs.
5. Where needed, applies tested metric relabeling temporarily to block the label/metric at ingest.
6. Tracks active series, new-series rate, ingested samples, and remote-write backlog post-fix.
7. Confirms dashboards, SLIs, and alerts continue operating on the normalized metric.
8. Records cardinality budgets and adds label review gates to instrumentation release workflows.

Cutting retention cannot stop a label from minting fresh series. Recording rules cannot eliminate source series either. You must fix instrumentation or ingest policies to halt ongoing cardinality growth.

## 21. Key Principles to Remember

- Budget ingest, storage, and query as separate resource classes.
- Cardinality comes from metric names plus every label combination; near-unique label values explode series counts.
- Track active series, new-series rate, and churn—not just total series.
- Use bounded, stable labels; keep request IDs, user IDs, trace IDs, and free text in logs/traces.
- Account for histogram impact across buckets plus `_sum` and `_count`.
- Choose scrape intervals around criticality and detection-delay targets.
- Estimate retention using measured backend bytes/sample rather than fixed assumptions.
- Use recording rules to curb repeated queries while recognizing they do not reduce source ingest cardinality.
- Optimize selectors, aggregations, query ranges, steps, concurrency, and dashboard refreshes.
- Monitor remote-write backlogs, dropped samples, and rule evaluation lag to protect the alert pipeline.
- When cutting costs, verify SLIs/SLOs and critical alerts retain complete input data.
