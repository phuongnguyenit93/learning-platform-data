# Controlling Label Combination Counts and Metric Collection Costs

Metrics tell operations teams how many requests a service receives, whether processing is fast or slow, how error rates shift, and whether resources have enough headroom. However, a single metric can spawn huge numbers of time series when attached to multiple labels. If a label takes nearly unique values per request, user, or transaction, series counts can explode even though the number of declared metrics stays constant. The consequence is rising ingest and storage costs, memory pressure on the monitoring system, slower queries, and unreliable alerts.

Controlling cardinality means designing label combinations to be bounded and purposeful. Controlling collection costs also includes scrape intervals, target counts, retention length, sample size, histogram buckets, aggregation rules, sampling, and the scope of data sent to central platforms. The goal is preserving enough signal to evaluate SLIs/SLOs, capacity, and incidents while avoiding low-value or unbounded data collection.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, this capability must be evaluated before moving a service to production. Teams must know which metric answers which operational question, which labels have finite value sets, forecast series and sample volumes, know who owns the observability budget, and know how to detect abnormal cardinality growth. A dashboard working in staging with a few test requests does not prove the metric design can withstand production load.

## 1. Understand Metric Cardinality and Time Series

### 1.1. Metrics and Time Series

A metric name represents a measured quantity, such as `http_requests_total`, `http_request_duration_seconds`, or `process_resident_memory_bytes`. When a metric has labels, each unique combination of metric name and label values forms a distinct time series.

Example:

```text
http_requests_total{service="order-api",method="GET",route="/orders",status="200"}
http_requests_total{service="order-api",method="POST",route="/orders",status="201"}
http_requests_total{service="order-api",method="GET",route="/orders/{id}",status="404"}
```

The three label combinations above are three separate time series. Whenever a label value changes, the system may create additional series. For counters, gauges, and summaries, each label combination usually maintains its own sample stream. Histograms create multiple additional series per bucket and associated summary series.

### 1.2. What Is Cardinality?

The cardinality of a label is the number of distinct values that label can take. The cardinality of a metric is the actual number of label combinations generated for that metric over a period of time.

For instance, `method` only has `GET`, `POST`, `PUT`, `DELETE`, so its cardinality is typically low. `status_class` has only `2xx`, `3xx`, `4xx`, `5xx`. Conversely, `request_id`, `order_id`, `email`, or full URLs can generate nearly unique values per event, leading to very high cardinality.

High cardinality is not automatically wrong in every system, but it requires clear purpose, limits, and budget. For metrics used in general dashboards and alerts, labels with unbounded value sets usually indicate poor design.

### 1.3. Label Combinations Grow Multiplicatively

A conservative upper-bound estimate for maximum combinations is the product of possible values for each label:

\[
N_{series,max} \approx \prod_{i=1}^{n} C_i
\]

Where \(C_i\) is the expected cardinality of the \(i\)-th label. Actual counts may be lower since not every combination occurs, yet this product helps spot designs at risk of explosive growth.

For example, a metric with:

- `method`: 5 values.
- `route`: 30 route templates.
- `status_class`: 5 values.
- `region`: 3 values.
- `tenant`: 2,000 values.

The estimate above is \(5 \times 30 \times 5 \times 3 \times 2,000 = 4,500,000\) combinations for a single metric. Removing `tenant` from the general metric drops the estimate to 2,250 series. This example illustrates how a single high-cardinality label can dominate the entire design.

### 1.4. Cardinality Differs from Sample Volume

Cardinality measures series count; sample volume measures the number of samples recorded over time. A metric with 10,000 series scraped every 15 seconds generates more samples than the same metric scraped every 60 seconds.

Simple estimate:

```text
Samples per day ≈ active time series × (86,400 / scrape interval in seconds)
```

With 10,000 series and a 15-second scrape interval, samples total roughly 57.6 million per day, before accounting for histogram expansion, metadata, churn, replication, and backend overhead. Both cardinality and collection frequency must therefore be managed.

## 2. Why High Cardinality Increases Cost

### 2.1. Ingest and Storage Cost

Every series requires metadata, index structures, and time-ordered sample data. As series grow, the platform must handle more new series, store more samples, and maintain indexes. Exact costs depend on the backend, compression, label encoding, retention, replication, and vendor pricing model.

Do not rely on a fixed per-series price without knowing the actual billing model. Govern using internal units such as active series, samples ingested, bytes/day, storage retained, remote-write volume, and query compute.

### 2.2. Memory and Query Complexity

Many TSDBs keep metadata and recent data in memory. High cardinality puts pressure on head blocks, indexes, caches, and compaction. Queries scanning many series or grouping by many labels consume significant CPU/RAM, increase latency, and degrade other dashboards.

A `sum by (route)` query over a few thousand series is far more manageable than scanning millions of series containing `request_id`. Adding a single label to a metric can slow down existing dashboards even when panel counts do not change.

### 2.3. Churn — Series Continuously Created and Disappearing

Labels whose values change frequently continuously create new series. For example, `pod_uid`, `container_id`, `request_id`, or `deployment_revision` can induce churn on pod restarts or per request.

Churn increases metadata and index initialization overhead, fragmenting data over time. Even if concurrent active series are moderate, total new series created per day can be huge. Monitor both active series and series creation/churn.

### 2.4. Operational Reliability Impact

When the metrics system overloads, scrapes can time out, ingestion gets throttled, alerts are delayed, or queries fail to complete. This creates a compounding risk: production services suffer an incident right when the observability platform lacks capacity to deliver signals.

High cardinality also heightens data exposure risk if labels contain emails, account IDs, URLs, or sensitive information. Controlling cardinality simultaneously controls cost, performance, and telemetry data hygiene.

## 3. Design Bounded Labels

### 3.1. Prefer Labels with Finite Value Sets

Labels are usually appropriate when they have small, stable, operationally meaningful value sets:

| Label | Example Values | Notes |
|---|---|---|
| `service` | `order-api`, `catalog-api` | Platform-managed service catalog |
| `environment` | `dev`, `staging`, `production` | Fixed environment set |
| `method` | `GET`, `POST`, `PUT`, `DELETE` | Normalize unusual methods to `OTHER` if needed |
| `route` | `/orders`, `/orders/{id}` | Use route template, never actual path |
| `status_class` | `2xx`, `3xx`, `4xx`, `5xx` | Often sufficient for overview; add exact codes only when justified |
| `region` | `ap-southeast-1`, `eu-west-1` | Bounded deployment region list |
| `operation` | `create_order`, `cancel_order` | Standardized operation names |
| `error_type` | `timeout`, `validation`, `dependency` | Map exceptions to a finite enum |

Even seemingly finite labels require value-source control. For instance, `route` taken from raw URLs can become nearly infinite; `error_type` taken directly from exception messages can generate countless values.

### 3.2. Avoid Unique Identifiers and Dynamic Data

Do not use the following as labels on general metrics:

- Unbounded `user_id`, `customer_id`, `tenant_id`.
- `request_id`, `trace_id`, `span_id`, `session_id`.
- `order_id`, `payment_id`, `transaction_id`.
- Email, phone number, user IP address, or personal identifiers.
- Full URLs, query strings, raw paths containing resource IDs.
- Verbatim exception messages, SQL statements, payloads, or free-form text.
- Exact timestamps, random values, or per-request hashes.

These values belong in logs or traces with access controls, retention, and redaction. Metrics are for trend aggregation, not storing every individual event.

### 3.3. Route Templates Instead of Raw URLs

Unsafe route example:

```text
GET /customers/982731/orders/ORD-772901?include=payment
```

Better route template:

```text
GET /customers/{customerId}/orders/{orderId}
```

Route templates retain endpoint-type information without spawning separate series per customer or order. Obtain templates from the router/framework after route matching, rather than regex-replacing partial URL segments in ways that might miss IDs.

### 3.4. Standardize Status and Error Types

Detailed HTTP status codes may have relatively low cardinality yet occasionally include custom or unusual codes. Use `status_class` for overview dashboards; keep detailed status codes only if a concrete operational question requires them and values are bounded.

Do not use raw exception names or verbatim messages as labels. Map errors into stable categories such as `timeout`, `unavailable`, `validation`, `rate_limited`, `internal`, or `unknown`. Stack traces and detailed messages belong in controlled logs linked by trace/request IDs excluded from metric labels.

### 3.5. Do Not Add Labels Just Because They Exist in Request Context

Frameworks may expose user, tenant, device, locale, host, and other metadata. Availability of a value does not mean it belongs on every metric.

Every label needs an owner and a question to answer. If you cannot identify which dashboard, alert, or analysis requires that label, do not add it. If only a small group needs per-tenant breakdown, consider dedicated reports, authorized queries, or logs/traces rather than multiplying cardinality across all metrics.

## 4. Cardinality Budgets and Review Process

### 4.1. Set Budgets by Service and Metric Family

A cardinality budget is an agreed limit on active series, series creation rate, or sample volume for a service, metric family, or environment. Budgets must be grounded in baselines, backend capacity, monitoring platform SLOs, and cost models.

No single number fits all organizations. A histogram latency metric naturally produces more series than a simple counter; a service with many routes requires a different budget than a small service. What matters is that limits have owners, are measured, and trigger actions when exceeded.

Illustrative internal budget table:

| Scope | Budget Metric | Illustrative Threshold | Action When Exceeded |
|---|---|---:|---|
| Service | Active series | 20,000 | Review labels and metric families |
| Metric family | Active series | 3,000 | Inspect new labels, histograms, and routes |
| Service | New series per hour | 2,000 | Check churn and dynamic label values |
| Service | Samples/second | 10,000 | Review scrape intervals and unnecessary metrics |
| Environment | Remote-write bytes/day | Per platform quota | Adjust collection and retention |

Numbers only illustrate how to present budgets, not default recommendations. Set actual thresholds after measuring baselines and confirming platform limits.

### 4.2. Estimate Before Adding Labels

During review, list expected cardinality for each label, calculate the upper-bound product, and identify labels that could grow with user data or resource lifecycles. For histograms, multiply by bucket counts and auxiliary series.

For example, a histogram with 12 finite buckets plus `+Inf`, `_sum`, and `_count` typically creates roughly 15 series per label combination, depending on client library and histogram format. With 2,000 label combinations, that metric family can generate around 30,000 series. Native histograms have a different storage model, so base estimates on the actual implementation.

### 4.3. Review Labels Like APIs

Metric schemas and labels form part of the contract between applications and the observability platform. When adding labels or altering value sets, review:

- Label name and meaning.
- Valid value set and value origin.
- Expected and worst-case cardinality.
- Impact on histograms, queries, dashboards, and alerts.
- Potential exposure of personal data or secrets.
- Impact on ingest, storage, and query costs.
- Rollback or drop plan if cardinality spikes unexpectedly.

Do not let individual teams add labels to shared metrics without a schema owner. A small change in an instrumentation library can impact dozens of services.

### 4.4. Track Budgets and Exceptions

Exceptions require clear purpose, scope, expiration, owner, and measurement. For instance, a per-tenant metric might be approved for an internal service with a fixed tenant count, provided there is a cap and a plan for tenant growth.

Periodically compare actuals against budgets and forecast growth and costs. When budgets are exceeded, prioritize removing low-value labels, churn, and duplicate metrics before merely raising quotas or backend capacity.

## 5. Control Histograms and Distribution Metrics

### 5.1. Histograms Multiply Series

Histograms typically create one series per bucket, plus `_sum` and `_count`, for each label combination. More buckets mean more series and higher sample volumes.

If a histogram has 10 finite buckets plus `+Inf`, sum, and count, each label combination can generate 13 series. With 5,000 label combinations, that metric family produces roughly 65,000 series. Exact numbers depend on the client library and histogram type used.

### 5.2. Choose Buckets Around SLOs and Operational Questions

Buckets should cluster around critical latency thresholds, such as p95 targets or SLO boundaries. Finely slicing every range is unnecessary without specific questions. Exponential buckets or deliberate threshold sets can cover both fast and slow requests.

For example, an API with a 300 ms p95 target may need denser buckets around 100–500 ms. If you only need the percentage of requests under an SLO threshold, place a bucket boundary directly at that threshold. Changing buckets later can break compatibility with existing queries and dashboards, requiring versioned review and rollout.

### 5.3. Summaries, Histograms, and Native Histograms

Summaries generally compute quantiles client-side and cannot be accurately aggregated across multiple instances. Histograms store bucket counts so backends can compute approximate percentiles or threshold-breach ratios across instances. Native histograms can reduce some series overhead compared to classic histograms, depending on client, server, and query engine support.

Choose the metric type based on aggregation requirements, accuracy, cost, and platform support. Do not switch metric types solely to cut series without validating dashboards and alerts.

### 5.4. Avoid Dynamic Labels on Histograms

Histograms already multiply series by bucket count. Combining histograms with `user_id`, raw `route`, or high-cardinality `tenant` can multiply series exponentially. Set dedicated budgets for histogram metric families and keep their label sets minimal.

## 6. Control Scrape Frequency and Scope

### 6.1. Scrape Interval Affects Sample Volume

Short scrape intervals catch rapid changes faster, but increase samples, network traffic, ingest, and storage. Long intervals lower cost, yet can miss short spikes or delay alerts.

Choose intervals based on need:

- Critical infrastructure or fast-moving incident metrics may need shorter intervals.
- Stable business metrics or long batches can use longer intervals.
- Slowly changing metrics can be scraped less frequently or collected via event-driven methods if supported.
- Do not apply the same short interval to every exporter merely because of default settings.

### 6.2. Distinguish Scrape Interval and Evaluation Interval

Scrape interval is how often samples are collected; evaluation interval is how often rules are evaluated. Both must align. Scraping every 60 seconds while evaluating alerts every 5 seconds produces no new data and can mislead operators regarding resolution.

For window-based alerts, ensure enough samples fall in the window for meaningful calculations. Configure `for` durations and windows according to collection cycles, signal characteristics, and detection goals.

### 6.3. Select Scrape Targets Intentionally

Do not scrape every endpoint or container simply because it exposes metrics. Define service discovery, target labels, and required exporters. Avoid duplicate scrapes of the same endpoint across multiple jobs without justification.

Inspect target counts, scrape failures, response sizes, sample counts, and scrape durations. An exporter can return hundreds of thousands of samples due to default instrumentation or overly broad collector configuration.

### 6.4. Drop Unnecessary Metrics Before Ingestion

Unused or debug metrics can be dropped before reaching the backend. Verify whether a metric serves any alert, SLO, capacity check, or investigation before dropping it. Never drop a metric solely because its name sounds unimportant.

In Prometheus, `metric_relabel_configs` can filter samples after scraping but before local TSDB storage. Remote-write relabeling can stop certain series from reaching a remote backend, though data is still scraped and ingested into local Prometheus. Place filtering where the cost occurs.

## 7. Prometheus Examples for Controlling Metrics and Labels

### 7.1. Use Route Templates and Bounded Labels in Applications

Instrumentation example:

```text
http_requests_total{
  service="order-api",
  method="POST",
  route="/orders/{id}",
  status_class="2xx"
}
```

Do not emit metrics like:

```text
http_requests_total{
  user_id="u-982731",
  order_id="ord-772901",
  path="/orders/ord-772901?email=...",
  exception_message="connection timeout to ..."
}
```

Request identifiers and detailed error info belong in logs/traces linked by correlation IDs, not metric labels.

### 7.2. Filter Unnecessary Metric Families

Illustrative configuration example:

```yaml
scrape_configs:
  - job_name: order-api
    scrape_interval: 30s
    static_configs:
      - targets: ["order-api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "go_memstats_.*|process_open_fds"
        action: drop
```

The example above only illustrates the filtering mechanism; do not copy drop lists into production without verifying those metrics do not support alerts, capacity planning, or investigations. Regexes must match exact metric names and be tested with real data.

### 7.3. Exercise Caution When Dropping Labels

Using `labeldrop` to strip labels requires careful review:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "debug_context"
```

If dropping a label collapses distinct series into the same label set, collisions or loss of meaning can occur. Never use `labeldrop` to turn a per-user metric into an aggregate metric without proper aggregation. To aggregate, compute sums/percentiles by group in instrumentation, recording rules, or pipelines with explicit semantics.

### 7.4. Scrape Limits as Guardrails

Prometheus provides limits such as `sample_limit` or `target_limit` depending on version and configuration. These are guardrails to catch abnormal scrapes, not primary cardinality design tools. If `sample_limit` is exceeded, scrapes fail and create observability gaps. Alert on and fix root causes rather than setting low limits to mask problems.

## 8. Aggregation and Recording Rules

### 8.1. Aggregate at the Source When Possible

If only request counts by route and status class are needed, applications can export those labels directly. There is no reason to emit one series per request hoping the backend will aggregate later.

For per-identifier analysis, logs or traces fit better. In metrics, keep aggregated quantities such as counts, rates, duration distributions, and error categories.

### 8.2. Recording Rules

Recording rules precompute frequently used expressions and store results as new series, speeding up dashboard queries. Example:

```yaml
groups:
  - name: order-api-aggregates
    interval: 1m
    rules:
      - record: service_route:http_requests:rate5m
        expr: sum by (service, route, status_class) (
          rate(http_requests_total[5m])
        )
```

The rule above aggregates by service, route, and status class. Recording rules add stored series; they do not automatically cut raw series costs if raw series are still ingested and retained. To reduce ingest/storage, redesign source metrics, drop unneeded data, or adjust retention per policy.

### 8.3. Intentional Dimensionality Reduction

Group status codes into classes, exceptions into error categories, latencies into histogram buckets, and regions into a standard list. Every dimensionality reduction must verify it can still answer operational questions.

Do not merge groups with distinct behaviors if doing so hides failures. For example, collapsing all dependencies into one label loses visibility into whether the payment provider specifically is failing. Keep dimensions that drive decisions while keeping counts finite.

## 9. Choose the Right Signal Across Metrics, Logs, and Traces

### 9.1. Metrics for Trends and Alerting

Metrics fit aggregate questions: is error rate rising, is p95 breaching SLO, is queue lag growing rapidly, are CPU or connection pools sufficient. They require bounded labels for fast, reliable queries.

### 9.2. Logs for Detailed Events

Logs fit individual events, error codes, redacted messages, and specific context. They can carry request IDs or entity references when policy allows and access/retention controls exist. Do not turn those fields into metric labels just for query convenience.

### 9.3. Traces for Request Paths

Traces fit analyzing latency across spans and dependencies. Trace IDs link with logs, yet should never be metric labels since nearly every trace is unique. Exemplars can link a metric sample to a specific trace without creating a time series per trace, if supported by the backend.

### 9.4. Correlation Without High Cardinality

A useful pattern keeps `service`, `route`, and `status_class` in metrics; controlled `request_id` in logs; and trace/span IDs in traces. Dashboards can use exemplars or query links to open related traces. This preserves investigation capability without putting every identifier into labels.

## 10. Estimate Collection and Storage Costs

### 10.1. Variables Affecting Cost

Observability costs typically depend on:

- Active series count and new series creation rate.
- Samples/second and bytes ingested.
- Scrape interval, target count, and response size.
- Histogram buckets and label combinations.
- Retention, replication, compression, and storage tiers.
- Remote-write, cross-region transfer, and egress.
- Query concurrency, dashboard refresh rates, and recording rules.
- Alert evaluation, indexing, and metadata overhead.

Each backend bills differently. Some charge by samples, others by active series, ingest bytes, retention, or combinations. Obtain the actual pricing model and limits of your platform.

### 10.2. Forecasting Sample Volume

Start with:

```text
Daily samples ≈ active series × samples per second per series × 86,400
```

If 50,000 series are scraped every 30 seconds, the average rate is roughly 1,667 samples/second and around 144 million samples/day. This is only a linear estimate; scrape failures, staleness, histograms, bursts, target churn, and backend replication will change actual figures.

### 10.3. Forecasting Storage

Storage calculations should use actual bytes/sample after compression, index overhead, metadata, replication, and retention. Do not apply a universal bytes/sample factor across backends. Measure using test workloads with production-like cardinality and label distributions.

Initial estimate:

```text
Retained storage ≈ daily ingested bytes × retention days
```

Adjust afterward for compression, compaction, replication, indexing, and retention tiers. Document assumptions and buffer margins.

### 10.4. Cost Attribution

Attach owners and service identities to metrics/resources to allocate costs across teams. Track cost per service, environment, or metric family if supported by the platform. Alert when a service exceeds budget or shows abnormal cost growth rates.

Never allocate costs using high-cardinality labels. Cost attribution should rely on stable governance metadata such as team, service, environment, and cost center.

## 11. Monitor Cardinality and Detect Anomalies

### 11.1. Metrics to Monitor

Track at minimum:

- Current active series and changes over time.
- New series created per minute/hour/day.
- Series churn and stale series count.
- Samples ingested per second and bytes ingested.
- Scrape duration, scrape failures, and sample counts per target.
- New label names and unexpected new label values.
- Query latency, memory usage, head series, and compaction backlog.
- Remote-write queue, retries, dropped samples, and throttling.

Internal TSDB metric names vary by version. Select the metrics exposed by your platform and document their interpretation, owners, and dashboards.

### 11.2. Detecting Abnormal Labels

A new label spawning thousands of values within minutes often signals that a request ID, raw URL, or exception message entered instrumentation. Track top metric families by series count and top labels by distinct value count.

When a spike occurs, identify the latest deployment/config change, spiking metric family, offending label, and service owner. Temporarily dropping a harmful metric family per runbook may protect the platform, but assess impacts on alerts/SLOs before acting.

### 11.3. Budget-Based Alerting

Set early warning and breach alerts. For example, notify the owner when a service reaches 70% of its budget or when series creation rate projects a breach within hours. Alerts should link to the cardinality dashboard and remediation runbook.

Avoid alerting only once the backend is already overloaded. Detect upward trends early enough to fix instrumentation before disrupting observability.

### 11.4. Churn and Cardinality Differ

A service with 10,000 stable active series can be easier to operate than a service with only 3,000 active series that creates hundreds of thousands of new series per hour. Maintain separate panels for active series and churn, as a single metric cannot fully capture metadata overhead.

## 12. Process for Handling a Cardinality Spike

1. **Determine scope:** inspect active series, churn, ingest rate, and anomalous targets.
2. **Locate the metric family:** identify which metric jumped, which label gained new values, and which service emits it.
3. **Correlate changes:** check recent deployments, instrumentation updates, exporters, scrape configs, and label mappings.
4. **Assess impact:** determine which dashboards/alerts/SLOs depend on the metric; check if the backend risks throttling or query timeouts.
5. **Mitigate emission:** fix instrumentation, move raw values to logs/traces, normalize labels, or drop unneeded metrics per procedure.
6. **Verify data post-change:** confirm new series stopped growing, scrapes remain healthy, and critical alerts still have data.
7. **Track storage/retention:** older series remain until retention expires; do not assume code fixes erase historical series immediately.
8. **Document and prevent recurrence:** update budgets, schema reviews, tests, and runbooks.

Do not delete indexes or abruptly shorten retention to fix cardinality without evaluating retention requirements and recoverability. If an emergency drop is required, record who decided, scope, and investigative impact.

## 13. Example: Controlling Metrics for Order API

Suppose Order API has 40 route templates, 5 HTTP methods, 5 status classes, 3 regions, and 2 active environments. If every combination occurs, the request counter has at most roughly:

\[
40 \times 5 \times 5 \times 3 \times 2 = 6,000\ series
\]

This number may be acceptable depending on budgets and other metrics. If the team adds `customer_id` with 500,000 values, the upper bound jumps to 3 billion combinations. One label caused the design to spiral out of control.

**Redesign:** remove customer ID from metrics; keep route template, method, status class, region, and environment. To investigate a specific customer, use logs/traces with appropriate access controls and correlation IDs.

**Latency histogram:** the team chooses buckets clustered around the 300 ms p95 SLO, such as `0.05`, `0.1`, `0.2`, `0.3`, `0.5`, `1`, `2.5`, `5` seconds plus `+Inf`. Bucket counts are reviewed alongside label combinations to forecast total series.

**Scrape:** critical API metrics are scraped every 30 seconds; slowly changing infrastructure exporters use longer intervals as needed. The team verifies sample counts per target and eliminates duplicate scrapes.

**Budget:** the team sets an active series budget for the service after measuring baselines and adding forecasted growth. Alerts fire ahead of thresholds with owners and top-series dashboards. Official budget figures live in the internal governance process.

**Verification:** load test with representative routes, traffic, and targets; check active series, churn, sample volume, query latency, and estimated cost. Ensure SLO dashboards and alerts still work after dropping unneeded labels.

## 14. Evidence for the Operational Readiness Review

| Item | Evidence to Prepare | How to Verify |
|---|---|---|
| Metric inventory | List of metric families, purpose, owner, and label schema | Review label sources and valid value sets |
| Cardinality estimate | Label combination estimates, histogram expansion, and active series | Compute upper bounds, verify via staging/load tests |
| Budget | Budgets per service/metric family, baseline, and alert thresholds | Compare actuals to budgets and confirm owners |
| Scrape design | Target list, scrape intervals, exporters, and sample counts | Check duplicate targets, scrape durations, and failures |
| Cost model | Samples/day, ingest bytes, retention, replication, and query cost | Compare with actual backend pricing model |
| Label governance | Allowlist rules, route templates, and ban on dynamic labels | Inspect code/instrumentation and test canary data |
| Histograms | Bucket boundaries, label sets, and SLO targets | Calculate series expansion and test p95/SLO queries |
| Aggregation | Recording rules, source aggregation, and retention | Confirm aggregation preserves critical signals |
| Monitoring | Dashboards for active series, churn, ingest, scrapes, and queries | Generate test load and verify budget alerts |
| Incident response | Cardinality spike runbook and owner escalation | Tabletop or drill with test metrics increasing cardinality |

### 14.1. Readiness Criteria

Metric design can be considered ready when:

- Metric families have clear operational purposes, owners, and schemas.
- Labels have finite value sets or approved exceptions.
- No request/user/transaction identifiers or free-form data appear in general labels.
- Cardinality and histogram expansion have been estimated.
- Scrape intervals, target counts, and sample volumes match requirements.
- Budgets, dashboards, and pre-threshold alerts are in place.
- A cost model aligned with actual platform billing exists.
- Load tests or staging tests confirm cardinality, churn, and query performance.
- A runbook exists to handle spikes without losing critical SLIs/SLOs.

If it is unknown which label generates most series, or no owner exists for the metrics budget, that is an operational gap to resolve before production.

## 15. Cardinality and Cost Control Checklist

### Metric and Label Design

- [ ] Every metric has a specific operational question and owner.
- [ ] Labels use enums, route templates, or bounded categories.
- [ ] No user ID, request ID, trace ID, order ID, or raw URL is used as a label.
- [ ] Error types and statuses are standardized.
- [ ] New labels are reviewed for cardinality, privacy, and cost.
- [ ] Histogram buckets align with SLOs and account for series expansion.

### Collection and Storage

- [ ] Scrape intervals fit required resolution.
- [ ] Target lists contain no unnecessary duplicate scrapes.
- [ ] Unused metrics are evaluated for dropping before ingestion.
- [ ] Local ingest is distinguished from remote-write filtering.
- [ ] Sample volume, retention, replication, and storage are forecasted.
- [ ] Recording rules are not mistaken for automatically reducing raw series.

### Budgets and Monitoring

- [ ] Cardinality budgets exist per service/metric family.
- [ ] Dashboards track active series, churn, samples/sec, and scrape failures.
- [ ] Alerts fire when approaching or breaching budgets.
- [ ] Costs can be attributed to service/team owners.
- [ ] Exception review processes and expirations exist.

### Response and Evidence

- [ ] Runbooks exist for handling cardinality spikes.
- [ ] Representative load tests and verification results exist.
- [ ] SLO dashboards/alerts continue working after optimization.
- [ ] Open findings have owners and remediation due dates.
- [ ] ORR evidence matches exact instrumentation versions and scrape configs.

## 16. Common Mistakes

**Adding `user_id` or `request_id` for convenient dashboard filtering.** Every value can spawn a new series. Use logs/traces for per-request investigation.

**Using raw URLs as labels.** Path IDs and query strings grow cardinality continuously. Use route templates from the router.

**Counting only metric names.** A single metric with many label combinations and histogram buckets can generate tens of thousands of series. Count label combinations and expansion.

**Watching only active series.** High churn can impose heavy metadata costs even when active series barely rise. Track series creation and churn.

**Scraping everything at short intervals.** High frequency increases samples and costs without always improving operational decisions. Choose intervals by need.

**Adding recording rules and assuming raw costs dropped.** Rules create aggregate series while raw series remain ingested unless changed elsewhere. Control at the source or ingest pipeline.

**Dropping labels to force-merge series.** Distinct series can collide or lose meaning. Aggregation must be intentional.

**Dropping metrics without checking alerts.** Can silently break SLO or capacity signals. Identify metric consumers before dropping.

**Raising quotas instead of fixing design.** Higher quotas postpone but do not fix unbounded labels. Fix cardinality sources first.

**Lacking owners and budgets.** When costs rise, nobody knows which metric is responsible. Assign owners and review processes per service.

## 17. Maintain Metric Governance Over the Service Lifecycle

Cardinality shifts whenever routes, tenants, exporters, instrumentation, labels, or histogram buckets are added. Every change can alter series counts and costs even when business logic stays unchanged. Metric schemas must therefore be governed like interfaces: with owners, reviews, versioning, and pre-rollout testing.

Periodically inspect top metric families by active series, series churn, and samples ingested. Compare actuals to budgets and forecast growth and cost. When a deployment increases cardinality, correlate changes to specific metric families and new labels to resolve at the source. After optimizing, re-verify dashboards, alerts, SLIs/SLOs, and investigative queries to ensure critical signals remain intact.

Service owners are accountable for measurement goals and service budgets; engineering teams manage instrumentation and label schemas; platform/observability owners manage scrapes, ingest, retention, and backends; FinOps or cost owners assist with cost analysis. Handoff recipients must know current budgets, cardinality dashboards, how to request exceptions, and who handles threshold breaches.

Controlling label combination counts and metric collection costs is a measurable design decision. When labels are bounded, histograms match SLOs, scrapes fit needs, costs are forecasted, and cardinality is monitored, the observability system scales alongside the service while delivering fast, reliable signals for production.
