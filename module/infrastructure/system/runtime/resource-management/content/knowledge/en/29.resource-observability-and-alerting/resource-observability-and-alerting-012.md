# Bounding Cardinality, Sampling, and Telemetry Cost

Telemetry illuminates CPU, heap, off-heap memory, threads, file descriptors, sockets, connection pools, and queues, yet the observability pipeline itself consumes CPU, memory, network, storage, and operational budget. If every request generates metric labels for request IDs, user IDs, or URLs containing dynamic IDs, time series counts can skyrocket. Scraping too aggressively or keeping every single log and trace can blow past ingest and retention budgets before operators ever use the data.

Telemetry design must balance three levers: cardinality of metrics and indexed attributes, sampling/aggregation to pick what is kept, and cost budgets from application to backend. The goal is preserving sufficient signal for SLOs, alerts, and incident investigation while curbing duplicates, unbounded values, and low-value noise. Never apply one blanket sampling rate to every signal: SLO metrics generally need complete aggregation, traces can be sampled by policy, and audit/security events must follow dedicated retention mandates.

## 1. Three Sources of Telemetry Cost

An observability pipeline typically handles three primary data streams:

| Type | Data | Dominant Cost Drivers |
| --- | --- | --- |
| Metrics | Gauges, counters, histograms, summaries | Active time series, samples ingested, label indexes, queries |
| Logs | Timestamped events with fields | Event volume, bytes ingested, parsing, indexing, retention |
| Traces | Traces/spans and attributes | Span volume, buffering, indexing/search, storage, and export |

Beyond the backend, agents/exporters/collectors also consume resources:
- CPU for instrumentation, serialization, batching, compression, and export.
- Heap/native memory to buffer telemetry.
- Network bandwidth to ship data.
- File descriptors and disk buffers when backends are unreachable.
- Threads or workers to process exports.
- Backend CPU/memory to ingest, index, compact, and query.

Treat telemetry as a workload with quotas and backpressure. When an exporter slows down, telemetry queues must never exhaust heap or block request threads.

## 2. What Is Cardinality?

For labeled metrics, a time series is uniquely identified by a metric name plus a specific set of label key/value pairs. Changing any label value can spawn a brand-new series.

Example:
- `resource_pool_active{pool="primary-db", instance="api-1"}`
- `resource_pool_active{pool="primary-db", instance="api-2"}`

These are two distinct time series. Adding a `user_id` label with millions of values causes series counts to scale with unique users observed.

### 2.1. Cardinality of a Metric Family

Cardinality is the number of actual label/value combinations observed for a metric family. Rough estimate:

~~~text
series count
    ≈ product(cardinality of each label dimension)
~~~

If a metric has:
- 20 instances.
- 30 route templates.
- 4 HTTP methods.
- 6 status code groups.

The theoretical maximum combinations are:

~~~text
20 × 30 × 4 × 6 = 14,400 label sets
~~~

If it is a classic histogram with 12 finite buckets, there are also `+Inf`, `sum`, and `count`. One label set creates roughly 15 series:

~~~text
14,400 × 15 = 216,000 time series
~~~

That is for a single histogram family. Multiple metric families multiply the cost further. Actual cardinality is often lower than the theoretical product if not all combinations appear, but never rely on luck when designing schemas.

### 2.2. Cardinality Compounds Across Services and Replicas

When each replica exports its own metrics, series scale with replica count. Autoscaling, rolling deployments, and pod churn generate new series over time, especially if labels embed changing pod UIDs or ephemeral instance IDs.

A metric producing 10,000 series across 5 replicas balloons significantly when scaled to 20 replicas. Backends must also hold stale series across lookback/retention windows even after old instances terminate.

### 2.3. Cardinality Is Not Sample Volume

Two systems with identical active series counts can still generate vastly different sample volumes depending on scrape intervals.

~~~text
samples per second
    ≈ active time series / scrape interval in seconds
~~~

For example, 100,000 series scraped every 15 seconds:

~~~text
100,000 / 15 ≈ 6,667 samples/second
~~~

Scraping every 5 seconds jumps volume to ~20,000 samples/second even with unchanged cardinality.

Manage active series, samples/second, and new series churn per day together.

## 3. Designing Finite-Cardinality Labels

Labels should represent analytical dimensions with small, stable value sets:
- `service`.
- `environment`.
- `region`/`cluster`.
- `resource type`.
- configured `pool`/`executor` names.
- controlled `dependency` names.
- `operation class`.
- `HTTP method`.
- `status code group`.
- finite `result`/`reason` enums.

### 3.1. Labels to Avoid

Never put per-request or per-user high-uniqueness values into metric labels:
- Request ID, trace ID, or span ID.
- User ID, email, account ID, or session ID.
- Raw URLs/paths containing resource IDs.
- SQL query text or parameters.
- Exception messages.
- Arbitrary file paths.
- Socket addresses/ephemeral ports.
- Arbitrary tenant IDs when tenant counts are large and volatile.
- Payload hashes or resource handles.

These explode series counts and can leak sensitive data.

### 3.2. Normalizing Routes

Use route templates rather than concrete URLs:

~~~text
/api/orders/{orderId}
~~~

Never use:

~~~text
/api/orders/8f32a9c1-...
~~~

Route templates produce a bounded value across all requests to an endpoint. If your framework does not expose templates, normalize paths before recording metrics with a fallback like `unknown_route`; never fall back to raw paths.

### 3.3. Normalizing Exceptions and Error Reasons

Never use exception messages as labels because messages can contain IDs, SQL, paths, or variable text. Use bounded classes or enums:

~~~text
error_type="timeout"
error_type="connection_refused"
error_type="rejected"
error_type="validation"
error_type="unknown"
~~~

Exception stack traces and detailed messages belong in access-controlled logs, not metric labels.

### 3.4. Bounding Configured Values

Pool names, executor names, and dependency names can also blow up cardinality if the application allows arbitrary dynamic naming. Use registered configuration names, bound pool/executor counts, and never turn caller-supplied strings into labels.

### 3.5. Useful Labels Do Not Belong on Every Metric

Not every metric needs `route`, `tenant`, `region`, `dependency`, and `result` simultaneously. Include only dimensions needed for operational decisions. A process heap metric does not need `route`; connection acquire latency needs `pool`/`dependency` and maybe `operation class`, not `user ID`.

## 4. Histograms and Bucket Cost

Histograms are essential for latency, queue wait, acquire duration, and payload size because distributions aggregate across instances. However, classic histograms generate many series per label set.

### 4.1. Classic Histograms

A histogram with `N` finite bucket boundaries typically exposes:
- `N` finite bucket series.
- One `+Inf` bucket.
- One `sum` series.
- One `count` series.

Total series per label set is roughly `N + 3`.

With 20 finite boundaries, each label set yields ~23 series. With 50,000 label sets, a single histogram family creates ~1.15 million series.

### 4.2. Aligning Buckets with SLOs

You do not need uniformly dense buckets across the whole range. Place boundaries around meaningful thresholds:
- Pool acquire timeout budgets.
- HTTP latency SLOs.
- Queue wait deadlines.
- GC pause thresholds.
- Cleanup durations.
- Payload size bands.

For a 200 ms latency SLO, denser buckets around 50, 100, 150, 200, and 300 ms matter far more than dozens of buckets spanning irrelevant multi-minute tails.

Keep bucket boundaries consistent across instances so aggregations stay valid. Changing bucket schemas requires reviewing series-count impact and query continuity.

### 4.3. Histogram or Summary?

| Type | Advantages | Limitations |
| --- | --- | --- |
| Histogram | Aggregatable across replicas; backend computes quantiles | Classic buckets multiply series counts |
| Summary | Client computes exact quantiles | Quantiles usually cannot aggregate across replicas |
| Native histogram | Represents distributions with far fewer series than classic histograms | Depends on backend, exporter, and query support |

Choose a type supported by your backend and suitable for SLOs. Do not enable percentile histograms on every `Timer` without a clear query need.

### 4.4. Use Histograms Only Where Distributions Matter

Prioritize:
- Request duration.
- Queue wait.
- Connection acquire.
- Connection lease.
- Dependency latency.
- GC pauses.
- Cleanup duration.

Count gauges or event counters do not need histograms. For payload sizes, use histograms if distributions matter; if you only need total pending bytes, a byte-budget gauge is simpler.

## 5. Establishing a Cardinality Budget

A cardinality budget sets expected limits per service or metric group. Calculate budgets before adding new labels or metric families.

### 5.1. Budget Worksheet

| Component | Question |
| --- | --- |
| Metric families | How many distinct metric names are exported? |
| Label dimensions | Which labels does each metric require? |
| Values per label | What is the upper bound of each dimension's value set? |
| Histogram buckets | How many buckets plus `+Inf`/`sum`/`count`? |
| Replicas/instances | How many concurrent scrape targets exist? |
| Churn | How often do pods/instances rotate per day? |
| Scrape interval | How many samples/second does each series emit? |
| Retention | How long are samples stored? |

### 5.2. Estimating Daily Samples

~~~text
daily samples
    ≈ active series × 86,400 / scrape interval seconds
~~~

With 100,000 series scraped every 15 seconds:

~~~text
100,000 × 86,400 / 15
= 576,000,000 samples/day
~~~

This is raw sample volume before compression, downsampling, or filtering. Backends may bill by active series, ingested samples, bytes, or a blend.

### 5.3. Budgets Are Granular, Not Just Service-Wide

Allocate budgets by:
- Service.
- Environment.
- Metric family.
- Team/owner.
- Criticality.
- Backend/tenant.
- Cost center if applicable.

Services may get larger budgets for SLO metrics and tighter caps for debug metrics. High-cardinality debug metrics should be time-boxed or restricted to canaries.

### 5.4. Checking Budgets in CI and Code Review

When adding a metric:
1. List labels and expected cardinalities.
2. Calculate total series count, including histogram buckets.
3. Specify scrape interval and retention.
4. Audit for dynamic labels or sensitive data.
5. Identify the dashboard, alert, or query consuming the metric.
6. Assign an owner and review/expiry date for debug/temporary metrics.
7. Validate on canary before fleet rollout.

## 6. Scrape Intervals and Target Counts

Scrape intervals directly govern sample volume, resolution, and detection delay.

### 6.1. Scraping Too Frequently

1-second scraping can help for very fast-moving signals, but increases:
- Ingested samples.
- Network traffic.
- Exporter/agent CPU.
- Backend ingestion and compaction load.
- Query load and storage.

Do not shorten scrape intervals across all metrics just to make dashboards look smoother.

### 6.2. Scraping Too Infrequently

5-minute scraping can miss:
- Brief queue bursts.
- Transient pool saturation.
- Periodic CPU throttling.
- OOM precursors.
- Short retry storms.

Pick intervals based on how fast the resource shifts and alert requirements. Some events are better captured with counters/events or push/OTel pipelines than relying solely on gauge scraping.

### 6.3. Separating Scrape Profiles

You can split profiles:
- Critical runtime metrics: shorter intervals.
- General service metrics: moderate intervals.
- Debug/diagnostic metrics: longer intervals or temporarily enabled.
- Host/container metrics: tuned to need and exporter cost.

Do not spawn excessive scrape jobs just to tweak single metrics; prefer clean target groups and explicit metric relabeling.

### 6.4. Target Churn

Autoscaling, rolling deployments, and ephemeral containers constantly mint new targets. If labels carry pod UIDs, container IDs, or dynamic endpoints, retired series linger through lookback and retention windows long after targets vanish.

Keep the labels needed for drill-down while avoiding embedding short-lived identities across every metric. Keep `service`/`cluster`/`namespace` and `instance` where needed, pushing granular IDs to logs and traces.

## 7. Sampling Metrics

Metrics are statistical aggregates. Randomly sampling individual requests when counting requests or errors skews ratios, especially at low traffic or for rare events.

### 7.1. Never Arbitrarily Sample SLO Metrics

Metrics required for:
- Request counts.
- Error counts.
- Latency histograms.
- Saturation/queues.
- Resource exhaustion.
- Billing or quotas.

Must be fully instrumented or aggregated with exact semantics. If sampling is used, you must weight counts properly and account for statistical variance; for rare errors, sampling can erase incidents entirely.

### 7.2. Reducing Metric Cost via Aggregation

Instead of exporting per-request metrics:
- Aggregate counts/rates in-process.
- Use histograms to bucket latencies.
- Enforce bounded label sets.
- Collapse status codes into classes when exact codes aren't needed.
- Use route templates.
- Use recording rules for repeated queries.
- Prune unused debug metrics.

Recording rules speed up repeated queries, though they do not shrink raw ingestion or storage if the backend still persists raw series.

### 7.3. Never Create Metrics per Object

Never create separate gauges per cache key, file path, connection ID, or task ID. Measure:
- Total entry count.
- Total bytes.
- Hit/miss counts.
- Eviction count.
- Oldest age.
- Error counts by cause enum.

Per-object details belong in sampled logs/traces or bounded diagnostic snapshots.

## 8. Sampling Distributed Traces

Traces can emit many spans per logical request, especially across wide service fan-outs. Sampling selects which traces to retain.

### 8.1. Head-Based Sampling

Head sampling decides at the start of a trace, typically via a percentage or upfront rule:
- Sample 1% of all traces.
- Sample 10% of critical routes.
- Parent-based sampling so children follow the parent's decision.

Advantages:
- Fast decision.
- Drops spans upstream before serialization/export, reducing collector traffic.
- Predictable volume.
- Minimal collector buffering.

Limitations:
- Does not know whether the trace will later fail or run slow.
- Rare error traces may be discarded.
- If any service breaks sampling-decision propagation, traces fragment.

### 8.2. Tail-Based Sampling

Tail sampling waits until trace data arrives before deciding to keep or drop:
- Keep error traces.
- Keep traces exceeding latency thresholds.
- Keep a small baseline percentage of normal traces.
- Keep traces touching critical resources or dependencies.

Its strength is prioritizing slow/failing traces that couldn't be spotted upfront. Limitations:
- Collectors must buffer spans in memory over a wait window.
- Requires CPU/memory and trace-ID-aware routing across collectors.
- Late-arriving or dropped spans can skew decisions.
- Adds delay before traces are exported.
- Needs peak capacity sizing and collector overload policies.

### 8.3. Comparing Head and Tail Sampling

| Criterion | Head Sampling | Tail Sampling |
| --- | --- | --- |
| Decision timing | At trace start | After collecting trace spans |
| Knows final outcome | No | Sees errors/latencies |
| Collector cost | Lower | Higher due to buffering and state |
| Captures rare errors | Can miss them | Retains per policy |
| Volume predictability | Easier | Depends on trace mix and policies |
| Best fit | High volume, simple policies | Prioritizing error/slow traces |

They can be combined: head sampling trims raw ingress to collectors, while tail sampling filters what remains. Note that once head sampling drops a trace, tail sampling cannot recover it.

### 8.4. Parent-Based Sampling and Propagation

In distributed systems, sampling decisions must propagate via W3C Trace Context or equivalent protocols. Parent-based samplers keep all services along a trace aligned with the root decision.

If services sample independently, traces end up missing segments or generating erratic volumes. Verify trace flags, baggage, and exporter behavior for your exact SDK/version.

### 8.5. Keeping Error and Slow Traces

A tail-sampling policy can:
- Keep 100% of error-status traces.
- Keep traces exceeding latency SLOs.
- Keep traces with exceptions or high retry counts.
- Sample a small fraction of healthy baseline traces.
- Reserve a quota for critical dependencies.

Avoid retention rules matching high-cardinality attributes; base decision policies on normalized attributes.

## 9. Log Sampling and Controlling Log Volume

Logs are generally heavier per event than metric samples and carry variable text. Costs depend on event rate, bytes/event, indexed fields, and retention.

### 9.1. Structured Logging

Use bounded, structured fields:
- `service`, `environment`, `severity`.
- `event_name`.
- `dependency`.
- `operation class`.
- `error_type` enum.
- `trace_id`/`span_id` in log context when correlation is needed.
- durations and resource values.

Do not index full message strings or payloads when backends bill per indexed field. Never log secrets, credentials, tokens, or unnecessary personal data.

### 9.2. Sampling by Severity and Event Class

A policy might:
- Keep 100% of `ERROR` and mandatory audit/security events.
- Sample a percentage of successful `INFO` logs.
- Sample `DEBUG` logs temporarily during active investigations.
- Rate-limit repetitive logs sharing the same cause.
- Roll duplicate logs into periodic summary counts.

Never sample audit, billing, or security events where compliance or business rules demand completeness. Log sampling policies require owner sign-off.

### 9.3. Rate Limiting and Deduplication

A recurring error happening millions of times can trigger a log storm. Apply:
- Rate limits per error class and component.
- Log first occurrence, then periodic summaries.
- Group by fingerprint and count occurrences.
- Attach sample trace IDs.
- Emit a dedicated counter for suppressed events.

Never drop logs silently without tracking suppressed counts; otherwise operators will not realize the pipeline discarded telemetry.

### 9.4. Log Bodies and Indexed Fields

One log line carrying a stack trace or large payload can consume more storage than dozens of metadata-only records. Distinguish:
- Ingested bytes.
- Indexed bytes.
- Retained bytes.
- Query/index cost.
- Compression ratio.

Index only fields frequently used for filtering and aggregation. High-variance fields can remain in raw events unindexed if supported by your backend.

## 10. Exemplars Instead of a Trace ID Label

Never add `trace_id` as a metric label. Almost every trace ID is unique, exploding cardinality.

Exemplars attach a sample trace reference to a histogram observation without turning trace IDs into series labels. While viewing a latency bucket, operators can jump straight to a representative trace.

Exemplars:
- Can be sampled.
- Do not replace trace storage.
- Depend on backend/SDK support.
- Require the referenced trace to still exist within retention.
- Must not contain sensitive information.

They connect metrics and traces without minting a new series per request.

## 11. Estimating Telemetry Costs

Total cost typically spans:
- Active metric series.
- Samples ingested per second/day.
- Ingested bytes and compression.
- Metric retention and query compute.
- Log GB/day, index ratio, and retention.
- Spans/second, trace bytes, and retention.
- Collector CPU/memory/network.
- Agent/exporter overhead.
- Egress and cross-region transfer.
- Alert evaluation and dashboard queries.

### 11.1. Estimating Log Volume

~~~text
log bytes per day
    ≈ events per second
      × average bytes per event
      × 86,400
~~~

Example: 500 events/second at 1.2 KiB/event average:

~~~text
500 × 1.2 KiB × 86,400
≈ 49.4 GiB/day before compression
~~~

At 30-day retention, raw uncompressed volume before indexing overhead exceeds 1.4 TiB. This estimates payload volume, not backend billing quotes.

### 11.2. Estimating Trace Volume

~~~text
spans per day
    = sampled traces per second
      × average spans per trace
      × 86,400
~~~

Example: 100 retained traces/second averaging 25 spans/trace:

~~~text
100 × 25 × 86,400
= 216,000,000 spans/day
~~~

Factor in attribute/event/link sizes and indexing strategies when estimating bytes.

### 11.3. Comparing Before and After Sampling

At 2,000 traces/second averaging 30 spans/trace:
- Unsampled: 60,000 spans/second.
- 5% head sampling: ~3,000 spans/second.
- Tail policy keeping 100% errors and 2% successes: volume scales with error and slow-trace rates.

Tail sampling can spike above expected volume during incidents when many traces fail or run slow simultaneously. Provision burst headroom and overflow policies.

### 11.4. Think Beyond Storage

Sampling and retention also impact:
- Query latency.
- Index sizes.
- Collector memory.
- Network egress.
- Alert detection fidelity.
- Ability to debug rare incidents.

Cutting storage by discarding error traces can end up costing far more in incident resolution time than the storage savings.

## 12. Retention and Downsampling

Set retention based on data utility:
- Keep high-resolution metrics shorter.
- Keep aggregated/downsampled metrics longer.
- Keep debug logs short.
- Keep audit/security logs per dedicated compliance policy.
- Keep traces shorter than SLO metrics, yet long enough for investigations.

### 12.1. Downsampling Metrics

You can retain:
- Raw samples for recent history.
- 1-minute rollups.
- 5-minute/hourly long-term aggregates.

Rollups should preserve count, sum, min/max, and histogram bucket counts. Keeping only averages hides p95/p99 and bursts.

### 12.2. Recording Rules Do Not Automatically Cut Ingest

Recording rules precompute derived series for fast queries. If raw series are still ingested and stored, recording rules do not cut raw ingest/storage cost. To lower raw costs, adjust instrumentation, scrape/filter policies, or retention.

### 12.3. Do Not Downsample Counters Without Handling Resets Properly

Counters reset on process restarts. Compute `rate`/`increase` before aggregating across series, or use reset-aware query semantics. Aggregating raw counters before computing rates creates errors on resets and replica churn.

## 13. Collectors and Exporters Must Be Bounded

OpenTelemetry Collectors, Prometheus agents, and log shippers buffer telemetry when backends lag.

Configure:
- Batch sizes.
- Queue capacities.
- Retries/backoff.
- Export timeouts.
- Memory limiters.
- Disk queues if durability is required.
- Drop policies when queues fill.
- Max attribute/event sizes.
- Shutdown flush timeouts.

Never use unbounded queues. When backends become unavailable, telemetry pipelines must shed load or drop per policy instead of exhausting application memory.

### 13.1. Memory Limiters and Exporter Queues

Collector memory limiters reject or apply backpressure near memory thresholds. Exporter queues must cap request counts or bytes. Unbounded retries create backlogs and memory pressure.

Monitor:
- Collector process memory.
- Queue size/capacity.
- Export failures.
- Dropped data.
- Retry counts.
- Batch sizes.
- Export latency.
- Receiver accepted/refused counts.

### 13.2. Never Block the Application Hot Path

Telemetry exports must batch and send asynchronously. Never make synchronous backend calls on request paths. When exporter queues fill, apply explicit drop policies and never block event loops.

### 13.3. Bounded Shutdown Flushes

On service shutdown, grant telemetry exporters a finite flush window. Never wait indefinitely or hold application resources long just to ship debug telemetry. Audit events with durability guarantees require a separate pipeline with proper acknowledgements.

## 14. Cardinality Control in Prometheus and OpenTelemetry

### 14.1. Prometheus

Use relabeling to drop or keep targets/series, alongside scrape guardrails such as sample/label limits depending on version. Remember metric relabeling runs after scraping the target; it lowers TSDB ingestion, yet does not necessarily eliminate the cost of building metrics in the app or transferring them across the scrape network.

Set guardrails:
- Max samples per scrape.
- Max label count/value length if supported by version.
- Drop unused debug metrics.
- Protect critical SLO/resource metrics.
- Monitor dropped samples and scrape failures.

Do not rely on relabeling as your sole cardinality defense. Preventing dynamic labels at instrumentation time is far more effective.

### 14.2. OpenTelemetry SDK

Control:
- Attribute allowlists/denylists.
- Attribute counts and value lengths.
- Span event/link counts.
- Metric cardinality limits if supported by the SDK/reader.
- Sampler policies.
- Bounded resource attributes.
- Processors to strip or normalize attributes.

Exact options and semantics vary across SDKs and versions. Verify actual behavior rather than assuming identical limits across SDKs.

### 14.3. Normalizing Before Export

Normalize:
- URLs into route templates.
- Error messages into error types.
- Tenants into small tiers/groups.
- Payload sizes into buckets.
- Database statements into operation names free of literals.
- Resource names into registered catalogs.

When stripping attributes, verify enough context remains for troubleshooting.

## 15. Telemetry Budgets and Governance

Telemetry budgets should be owned just like CPU and memory budgets.

### 15.1. Defining Budgets

For example, a service might set limits on:
- Maximum active metric series.
- Maximum new series/day.
- Samples/second.
- Log GB/day.
- Spans/second.
- Collector memory.
- Export queue capacity.
- Retention by data class.

Numbers must reflect actual backend contracts and pricing; do not force identical numbers onto every service.

### 15.2. Ownership

Every metric family, log stream, and trace policy should document:
- Owner/team.
- Operational purpose.
- Consuming dashboards/alerts.
- Cardinality/volume estimates.
- Retention class.
- Data sensitivity.
- Review or expiry date for debug telemetry.

Before deleting legacy metrics, check dependent dashboards, alerts, SLOs, and runbooks.

### 15.3. Reviewing Instrumentation Changes

In code reviews, ask:
1. Which operational question does this metric/log/span answer?
2. Do any labels/attributes vary per request or per user?
3. What are the estimated maximum cardinality and volume?
4. Does an existing metric already provide this information?
5. Can we aggregate or use an exemplar instead of adding a label?
6. Could it contain sensitive data?
7. Are sampling/retention policies and an owner defined?

### 15.4. Cost Attribution

Tag usage by service, environment, team, and data class to trace cost drivers. You do not need to index user IDs for cost allocation; aggregate by service, tenant tier, or bounded billing class.

## 16. Practical Sampling Policy

Illustrative policy:

| Data | Policy | Rationale |
| --- | --- | --- |
| Request/error counters | Keep 100%, aggregate at source | Required for SLOs and error ratios |
| Resource gauges | Scrape at appropriate intervals | Observe saturation |
| Latency histograms | SLO-aligned buckets, bounded labels | Needed for percentiles |
| Successful traces | Low-rate head sampling | Reduce baseline volume |
| Error/slow traces | Priority tail sampling | Preserve incident evidence |
| `INFO` success logs | Sample or rate-limit | Prevent log storms |
| `ERROR` logs | Keep per policy, deduplicate repeats | Preserve root causes |
| Audit/security events | Do not sample if completeness required | Compliance/business mandates |
| Debug logs/spans | Enable temporarily with expiry | Targeted investigations |

This is a framework, not fixed percentages. Tune ratios to traffic, SLOs, backend capacity, and retention mandates.

### 16.1. Sampling Must Monitor Itself

Track:
- Traces sampled/dropped.
- Logs sampled/suppressed.
- Collector queue overflows.
- Export failures.
- Metric samples dropped.
- Cardinality limits exceeded.
- Tail sampling decision counts.
- Bytes ingested by data class.

If you fail to measure dropped telemetry, the pipeline can look cheap and healthy simply because you went blind.

### 16.2. Sampling Must Not Hide Rare Errors

At low traffic, 1% sampling can miss every trace of a rare error. Use error-aware tail policies, bounded forced sampling for authenticated debug requests, or dedicated structured events.

Never grant callers unbounded power to force sampling priority; otherwise clients can force the system to store every trace.

## 17. Data Protection and Privacy

Telemetry can leak sensitive data through labels, span attributes, baggage, log fields, and exception messages.

Never collect:
- Passwords, access tokens, API keys.
- `Authorization` headers.
- Full payment/card data.
- Unnecessary personal payloads.
- SQL literals containing user data.
- Raw session cookies.
- PII lacking clear purpose and retention basis.

Enforce field allowlists, pre-export redaction, bounded retention, and access controls. Treat caller-supplied trace baggage as untrusted input; validate keys/values and never pass arbitrary baggage directly into metric labels.

Cardinality control and privacy align naturally: cutting variable data and retaining only essential attributes improves both.

## 18. Handling a Cardinality Explosion

1. Identify the metric family or resource attribute generating new series.
2. Inspect label names and top label values/cardinalities.
3. Check URLs, exceptions, users/tenants, pod UIDs, or dynamic identifiers.
4. Estimate the cardinality product across dimensions.
5. Check the histogram bucket multiplier.
6. Trace whether it originates in instrumentation or relabeling/collectors.
7. Normalize labels at source or drop unnecessary dimensions.
8. Protect critical SLO/resource metrics.
9. Canary the change and monitor active series, samples/sec, and dropped samples.
10. Verify dashboards, alerts, and recording rules afterward.

Do not drop an entire metric family over one bad label if you can fix or aggregate that dimension.

## 19. Handling Rising Telemetry Costs

1. Compare active series, samples/sec, and new series/day.
2. Compare log GB/day, event rate, and average bytes/event.
3. Compare spans/sec, spans/trace, and sampling ratios.
4. Check target counts, scrape intervals, and pod churn.
5. Audit histogram bucket counts and label combinations.
6. Check collector queues, retries, and export bytes.
7. Inspect retention, indexing, and query workloads.
8. Pinpoint which service, team, or data class drives the largest growth.
9. Trim dynamic labels, excess buckets, or stale debug telemetry.
10. Tune sampling/retention per data class.
11. Load-test collectors and confirm zero loss of SLO/audit signals.
12. Track cost and observability coverage after changes.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting request IDs in metric labels | Near-unique series per request | Put IDs in traces/logs |
| Using raw URLs | Cardinality grows with resource IDs | Use route templates |
| Putting exception messages in labels | Unbounded values and potential PII leaks | Use error type enums |
| Adding every label to every metric | Huge cardinality product | Include only necessary dimensions |
| Dense histogram buckets on every `Timer` | Series count skyrockets | Choose SLO-aligned buckets |
| Scraping every metric every second | Samples and backend costs surge | Use scrape profiles by criticality |
| Arbitrarily sampling request counters | Skews SLOs and error ratios | Aggregate completely at source |
| Low head sampling without error policies | Drops rare error traces | Tail sampling or bounded forced sampling |
| Unbounded tail-sampling buffers | Collector memory pressure | Bound trace buffers and decision waits |
| Logging every repeated retry/timeout | Log storms | Rate limit/deduplicate with suppressed counter |
| Dropping telemetry without metrics | Silent loss of visibility | Track dropped/suppressed counts |
| Expecting recording rules to shrink ingest | Raw series are still persisted | Adjust source, filters, or retention |
| Putting trace IDs in metric labels | Cardinality explosion | Use exemplars |
| Leaving debug telemetry on forever | Rising storage/index costs | Enforce TTL/expiry and ownership |
| Sampling audit/security events | Loses mandatory evidence | Separate retention policies, do not sample arbitrarily |

## 21. Budgeted Telemetry Design Checklist

- [ ] Every metric family has an owner and clear purpose.
- [ ] Label values are finite and cardinality-estimated.
- [ ] No request/user/trace IDs or raw paths appear in metric labels.
- [ ] Routes and errors are normalized.
- [ ] Histogram bucket counts match SLO needs.
- [ ] Active series, new series/day, and samples/second are calculated.
- [ ] Scrape intervals match criticality and rate of change.
- [ ] SLO/resource-critical metrics are never arbitrarily sampled.
- [ ] Head/tail sampling enforces policies and quotas.
- [ ] Error/slow traces are prioritized within backend capacity.
- [ ] Log volumes enforce rate limits/dedup and suppressed counters.
- [ ] Audit/security data follows dedicated retention policies.
- [ ] Exemplars replace trace ID labels where appropriate.
- [ ] Collectors/exporters enforce bounded queues, memory limiters, and timeouts.
- [ ] Metrics exist for dropped data and export failures.
- [ ] Retention/downsampling fits each data class.
- [ ] No secrets/PII appear in labels, logs, or span attributes.
- [ ] Telemetry budgets exist per service/team/environment.
- [ ] Instrumentation changes undergo review and canarying.
- [ ] Dashboards, alerts, and SLOs still work after volume reductions.

Good telemetry is not collecting everything; it is retaining the right signals at predictable cost. Bound cardinality with finite labels, normalized routes/errors, and SLO-aligned histograms; trim volume through aggregation, tuned scrape intervals, log rate limits, trace sampling, and data-class retention. At the same time, instrument the telemetry pipeline itself, put queue/memory budgets on collectors, and track dropped data. That keeps observability reliable enough to catch resource saturation and debug incidents without becoming an uncontrolled resource consumer itself.
