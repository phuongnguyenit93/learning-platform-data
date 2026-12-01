# Sampling and Controlling Monitoring Overhead Under Heavy System Load

## Learning Objectives

After this lesson, you will be able to:

- Explain why collecting telemetry can consume CPU, memory, I/O, and network resources on both applications and databases.
- Distinguish sampling approaches for metrics, logs, and traces, and know which signals should be retained in full versus sampled.
- Select a sampling strategy aligned with investigation goals, load levels, and observability budgets.
- Bound costs using event budgets, collection intervals, bounded queues, cardinality controls, and retention policies.
- Measure monitoring system overhead and verify that reducing telemetry does not mask performance incidents.

## 1. Why Control Observability Overhead?

Observability is the ability to infer the internal state of a system from the data it emits. For databases, observability data typically includes metrics, logs, traces, query statistics, wait events, lock metadata, and sometimes profiling data.

This data helps answer questions such as: which query consumes the most CPU time, which transaction is waiting on locks, whether buffer cache effectiveness has dropped, which device shows rising I/O, or whether latency originates in the application, connection pool, or database server.

However, collecting and shipping observability data also consumes resources. Each event may require reading clocks, allocating objects, formatting strings, writing to buffers, allocating memory, encrypting, compressing, sending over the network, and storing in the monitoring backend. Querying catalog tables or statistics views too frequently can also add load to the very server being observed.

When the system is idle, this overhead may go unnoticed. When the system nears saturation, heavy telemetry volume can compete with business workloads for CPU, memory, I/O, and connections. If the monitoring system lengthens queues or slows queries down, observability risks altering the very phenomenon you are trying to measure. This is the observer effect.

Therefore, the goal of this lesson in the DATABASE_PERFORMANCE module is to preserve sufficient diagnostic signal for performance troubleshooting while keeping observability overhead within a measurable, controlled budget.

## 2. Where Monitoring Overhead Comes From

Observability costs arise in multiple places, not only on the server storing metrics or logs.

| Component | Potential Overhead | Example in Database Systems |
|---|---|---|
| Application instrumentation | CPU, memory allocation, and inline latency | Creating a span for every SQL call, attaching many attributes per span |
| Database-side collection | CPU, memory, internal locks, and I/O | Polling statistics views continuously, logging every SQL statement, or taking frequent stack traces |
| Buffers and queues | Memory and data copying cost | Holding thousands of events waiting for the exporter to flush |
| Data transport | Encryption/compression CPU, network bandwidth, and retries | Shipping long query logs or multi-span traces |
| Telemetry processing | CPU, memory, and I/O in collectors or backends | Aggregating histograms, running tail sampling, indexing logs |
| Storage and querying | Disk capacity, indexes, and query compute cost | Retaining detailed traces long-term or creating excessive time series |

Costs generally scale with event count, per-event size, attribute count, collection frequency, and retention duration. A system emitting 20,000 spans per second averaging 1 KB each generates roughly 20 MB of data per second before accounting for protocol overhead, indexing, and replication. This illustrative figure shows that both event volume and payload size matter.

Not all instrumentation carries the same cost. Reading an already-aggregated DBMS counter is usually much cheaper than capturing a stack trace per execution. Recording a metric with stable labels is usually much cheaper than spawning a new time series for every SQL literal or user ID.

## 3. Distinguishing Metrics, Logs, and Traces Before Sampling

Sampling policies must reflect the semantics of each signal. Never apply a single flat rate across all telemetry types.

| Telemetry Type | Description | Primary Purpose | Common Cost Controls |
|---|---|---|---|
| Metrics | Measurements aggregated over time, such as query counts, latency, CPU, or lock wait counts | Trend tracking, alerting, and load comparisons | Label bounds, sensible scrape intervals, histograms or sketches |
| Logs | Record-oriented events, typically containing detailed content and context | Explaining a specific error or action | Level filtering, grouped sampling, rate and size limits |
| Traces | Spans linked into the path of a request or transaction across components | Pinpointing slow components and call relationships | Head sampling, tail sampling, priority rules, and rate limits |
| Profiles | Stack samples or resource usage over time | Finding CPU/memory-heavy functions or code paths | Time-based sampling, capped frequency and profiling duration |

Metrics are usually aggregated before export. For example, a query counter can increment for every query, and the exporter ships the aggregated value once per interval. There is no need to emit a separate log entry for each counter increment.

For latency, histograms or sketches can record the distribution inline and export buckets or summary structures. If reliable p95 and p99 values are required, compute them from histograms/sketches updated across all observations or from sources with well-defined measurement rules. Sampling a handful of traces and computing p99 from only the retained traces can miss the slow tail, especially when slow events are rare.

Logs and traces carry richer detail and are good candidates for sampling, provided high-value investigative event groups are retained under clear policies. Aggregated metrics for error counts, timeout rates, and latency distributions must still be maintained even when logs or traces are reduced.

## 4. What Is Sampling and What Are Its Effects?

Sampling means selecting a subset of observability data to store or forward rather than keeping every event. Sampling rates can be fixed, probabilistic, rate-capped, or condition-driven.

Suppose a service produces 50,000 traces per minute. With 2% random sampling, roughly 1,000 traces per minute are expected to be retained. A lower rate cuts transport and storage costs, but also lowers the chance of capturing rare incidents.

Under independent probabilistic sampling with probability `p`, if an event type occurs `k` times, the probability of retaining at least one event of that type is `1 - (1 - p)^k`. If an error occurs only once and `p = 0.02`, the chance of capturing that event is just 2%. Thus, pure random sampling can miss a critical isolated error.

Sampling can also introduce bias. Retaining only fast-completing traces underestimates latency. Sampling only one tenant or one query type makes aggregate numbers unrepresentative of the whole workload. Policies should record sampling rates and selection criteria so readers understand the data's limitations.

## 5. Common Sampling Strategies

### Probabilistic Sampling

Each event is independently selected with probability `p`. This is simple, distributes samples evenly at high volume, and yields predictable average costs.

It works well when you need a broad sample of common traffic. Its main drawback is missing rare events such as deadlocks, isolated connection failures, or a multi-second outlier query.

### Head Sampling

The sampling decision is made at the beginning of the request or trace. For instance, when a request arrives, the SDK decides to keep 5% of traces; that decision propagates downstream to services and database calls.

Head sampling has low overhead because dropped traces never need full recording. However, the decision happens before knowing whether the request will become slow or fail. Once dropped upstream, downstream collectors cannot reconstruct unsent spans.

To maintain consistency, propagate the sampling decision in trace context. If each service decides independently, traces break into fragmented spans that are hard to interpret.

### Tail Sampling

Tail sampling defers the decision until the collector receives the trace's spans or a wait timeout expires. The collector can prioritize retaining traces with errors, long durations, database lock waits, or critical business operations.

This is valuable for capturing anomalies that head sampling would drop. In return, the collector must buffer spans in memory, wait for trace completion, and process more incoming traces before discarding. Under heavy load, the tail-sampling tier itself can become a bottleneck.

Tail sampling can only choose from traces it actually receives. If an upstream SDK already dropped a trace via head sampling, the collector never sees it. A common design keeps a sufficient head rate for the collector to evaluate while sizing the collector budget for the incoming volume.

### Rate Limiting

Instead of a fixed percentage, the system enforces a cap such as at most 200 events per second per group. This bounds output rate during sudden traffic spikes.

Rate limiting causes the effective sampling percentage to vary with load. At low traffic, most or all events are kept; once volume exceeds the cap, excess events are dropped. Record dropped event counts and do not treat rate-limited data as an unbiased random sample.

### Adaptive Sampling

Sampling rates adjust dynamically based on traffic, event type, or resource budgets. For example, a system lowers trace rates for high-volume read paths during surges while preserving budget for error traces and checkout transactions.

Adaptive policies need clear bounds, stabilization windows, and anti-oscillation safeguards. If rates fluctuate continuously with instantaneous load, comparing across time windows becomes difficult. Export both effective sampling rates and dropped event counts.

## 6. Designing Per-Signal Policies

Do not apply a uniform rate across all telemetry. Base policies on the investigative questions and value of each data type.

| Signal | Suggested Policy | Notes |
|---|---|---|
| Request, query, and error counters | Increment fully at source, export aggregates periodically | Never write a log line per counter increment |
| Latency histograms | Update histogram/sketch across all observations if cost permits | Do not compute p95/p99 from a small sampled trace set without stating error margins |
| Host resource metrics | Collect on a steady cadence with bounded labels | Overly frequent scraping of stats views can consume resources |
| Error and timeout logs | Prioritize retention, but rate-limit and deduplicate bursts | Always count full errors via metrics even when logs are rate-limited |
| Slow query logs | Keep above threshold, sample by fingerprint, and apply rate limits | Avoid logging SQL literals or bind values with sensitive data |
| Common successful traces | Head or probabilistic sampling at a documented rate | Propagate trace context end to end |
| Error or slow traces | Prioritize via tail sampling or conditional retention rules | Ensure collectors have adequate memory and bounded wait windows |
| Profiling | Time-based sampling during investigation windows | Time-box detailed profiling and measure overhead |

Error retention policies still need bounds. When an error fires tens of thousands of times per second, storing every identical record can overwhelm the backend and drown out other signals. Keep representative samples, count totals via metrics, group by fingerprint, and retain a handful of contextual examples.

Never suppress all error signals to protect the monitoring system. Maintain a minimal counting path with bounded resources and alert when logs or traces are dropped due to rate limits or exporter backpressure.

## 7. Controlling Metrics Cost and Cardinality

Metrics become expensive when time-series counts grow. Every combination of metric name and label values creates a separate time series. Attaching `user_id`, `order_id`, SQL literals, or search strings as labels causes combinations to explode.

For example, `db_query_duration_seconds` with labels `query_group`, `operation`, and `database` has a bounded number of combinations. Adding a `customer_id` label with millions of values can generate millions of time series even though the number of query types has not changed.

Use low-cardinality, stable labels:

- Normalized query groups or query fingerprints.
- Operation types such as SELECT, INSERT, UPDATE, or DELETE.
- Bounded database, cluster, or service names.
- Success/failure outcomes or error code categories.

Avoid per-request variable values in labels such as user IDs, order IDs, raw SQL strings, bind parameters, URLs with query strings, or raw error messages. When investigating a specific value, use controlled logs or traces with sensitive data masked and bounded retention.

Scrape intervals should also match rate of change and query cost. Scraping every second is not inherently better than every 15 seconds. For certain statistics views, continuous polling adds load and 1-second samples can be noisy. Start with an interval fast enough to detect target incidents, then measure collection cost and alert latency.

## 8. Observing Queries Without Overloading the Database

Query statistics are a vital source for identifying SQL statements consuming excessive time, reading too many pages, or executing too frequently. Prefer aggregated statistics grouped by query pattern over storing every full statement.

For example, in PostgreSQL with the `pg_stat_statements` extension installed and configured, you can inspect query fingerprints consuming the most cumulative execution time:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

This query reads metrics already aggregated by query identity. `total_exec_time` identifies patterns dominating total time; `mean_exec_time` shows average per-call duration; `shared_blks_read` and `shared_blks_hit` add block-access context. It is not a full list of individual runs and does not provide per-call latency distributions.

To capture the slow tail, pair it with histograms or slow query logs using an appropriate threshold. Set the log threshold high enough to capture only queries worth investigating, then sample or rate-limit by query fingerprint. When analyzing a specific execution, use targeted traces or selective logs.

Avoid running `EXPLAIN ANALYZE` across all production queries serving users. Depending on the DBMS and statement, executing for analysis runs the query for real, adds load, and causes side effects for write statements. Use test environments or controlled reproductions; choose execution plan inspection methods appropriate to the DBMS.

## 9. Bounding Queues, Exporters, and Storage

Even when the SDK samples data, the pipeline can still overload during forwarding. If the exporter ships slower than telemetry is generated, queues grow. Unbounded queues can exhaust memory; infinite retries can amplify load when the backend is struggling.

Set explicit bounds:

- Maximum queue size and drop behavior when full.
- Per-export timeouts and retry caps.
- Batch size and flush intervals.
- Maximum export rate per signal type.
- Overload drop policies and dropped-event counters.
- Collector memory and CPU limits.
- Raw data retention and downsampling policies for aging data.

When queues fill up, drop telemetry according to priority rules rather than letting observability export block business request threads indefinitely. Exporters should run asynchronously with timeouts and clean circuit-breaking when backends are unavailable.

For databases, avoid letting applications block waiting on telemetry backends before returning results to users. If local temporary buffering is needed, bound disk space and retention time, and define behavior on process restarts or full disks.

## 10. Controlling Observability During High-Load Incidents

When a system is under heavy load, observability policies should shift toward prioritizing high-diagnostic-value signals. You can design tiered modes:

| Level | When Used | Collection |
|---|---|---|
| Normal | Load within limits and system stable | Aggregated metrics, sampled successful traces, level-filtered logs |
| Elevated | Latency or resource usage starts rising | Increase trace rate for affected groups within budget, keep error logs, gather extra query stats |
| Incident | Timeouts, lock waits, or I/O spike sharply | Prioritize error/slow traces, bounded stats snapshots, shed low-value data, track dropped telemetry |
| Recovery | Load and latency return to steady baseline | Gradually revert to normal rates, preserve incident data window per retention policy |

Increasing sampling during an incident must account for collector and backend capacity. If the system already produces huge trace volumes because every request is slow, raising retention across all traces can crash the monitoring pipeline before useful data is captured.

A safer strategy enforces a fixed per-group budget, prioritizes error or threshold-breaching traces, and cuts sampling on common successful paths. Capture query statistics snapshots on a coarser cadence rather than polling system views continuously.

## 11. Measuring Overhead and Validating Policies

Never assume enabling telemetry incurs negligible cost. Measure it like any performance change.

A validation workflow can follow these steps:

1. **Establish a baseline.** Run a representative workload with minimal instrumentation; record throughput, p50/p95/p99, errors, CPU, memory, I/O, and connections.
2. **Enable core metrics.** Collect required counters, gauges, and histograms; re-run the workload under equivalent conditions.
3. **Enable selective logs.** Add slow query or error logging with thresholds; measure log size, CPU, I/O, and latency.
4. **Enable sampled tracing.** Step up sampling rates and measure spans per second, payload size, SDK CPU, queue memory, and exporter latency.
5. **Test high load and slow backends.** Drive higher telemetry rates or artificially slow the telemetry backend to confirm queues, timeouts, retries, and drops behave properly.
6. **Verify signal quality.** Confirm you can still detect slow query groups, errors, lock waits, and I/O spikes within acceptable alert latency.
7. **Lock in the final budget.** Keep the configuration meeting diagnostic needs within the defined overhead limit; document sampling rates and drop metrics.

For example, if 100% tracing raises application CPU by 8% and request p95 by 12 ms on the target workload, whereas 5% tracing raises CPU by 1% and p95 by 2 ms, the operations team might choose 5% as the steady-state baseline and prioritize anomalies during incidents. These numbers only illustrate how to compare options, not universal thresholds.

Measure each layer separately when possible. Rising CPU in the application may come from instrumentation; rising CPU in the collector from processing and compression; rising I/O in the database from polling stats or synchronous logging. Isolating where cost arises guides the right mitigation.

## 12. Example Observability Policy for a Service

Suppose a retail service has query groups for product search, detail lookup, and order placement. An illustrative policy might look like:

```yaml
observability_policy:
  metrics:
    collect_interval: 15s
    query_latency: histogram_all_requests
    labels:
      - service
      - database
      - query_fingerprint
      - operation
  traces:
    default_head_sample_rate: 0.02
    preserve_errors: true
    preserve_slow_requests: true
    slow_threshold: 500ms
    max_traces_per_second: 150
  logs:
    slow_query_threshold: 300ms
    error_rate_limit_per_second: 50
    deduplicate_repeated_messages: true
  exporter:
    queue_limit: 10000
    send_timeout: 5s
    retry_limit: 3
```

This is a conceptual configuration illustrating policy decisions, not a schema meant for a specific telemetry product. `preserve_errors` and `preserve_slow_requests` require tail sampling or an equivalent mechanism; pure head sampling cannot resurrect a trace dropped upfront. The 150 traces/second cap must also be partitioned so one noisy path cannot starve critical business traces.

In production implementations, explicitly define `slow_threshold` units, where thresholds are evaluated, how sampling decisions propagate, tail-sampling wait windows, and full-queue behavior. Ensure error counters and latency histograms still update even when the corresponding trace is dropped.

## 13. Common Mistakes

- **Sampling all signals at the same rate.** Aggregated metrics, logs, and traces serve different purposes; policies must fit signal semantics.
- **Computing p99 from small trace samples.** The slow tail can be missed; use histograms/sketches or explicitly state statistical error bounds.
- **Expecting head sampling to retain errors.** Decisions made at request start cannot foresee errors or slowness; evaluate after observing the trace if outcome-based retention is desired.
- **Putting IDs or SQL literals in labels.** Exploding cardinality consumes backend memory, indexes, and query compute.
- **Scraping statistics views too frequently.** Monitoring queries can consume resources and perturb the system being measured.
- **Leaving telemetry queues unbounded.** A slow backend can cause processes to run out of memory or suffer retry storms.
- **Failing to count dropped data.** When sampling or rate limits shift, operators lose visibility into how much data is missing.
- **Raising sampling without bounds during incidents.** Collectors or backends can collapse right when you need them most.
- **Skipping overhead measurement.** An observability policy can shift p95, CPU, or I/O unnoticed.
- **Logging full SQL statements and parameters.** Contents can expose sensitive data and bloat payloads; prefer fingerprints, query groups, and sanitized fields.

## 14. Pre-Deployment Checklist

- [ ] Defined the operational question each metric, log, or trace is meant to answer.
- [ ] Core metrics such as throughput, errors, and latency histograms are aggregated at the source.
- [ ] Sampling policies are defined separately for logs, traces, and profiles.
- [ ] Priority rules exist for errors, timeouts, and slow queries alongside rate limits.
- [ ] Sampling decisions propagate consistently across each trace.
- [ ] Metric label cardinality is bounded; no IDs or SQL literals are used as labels.
- [ ] Scrape intervals and statistics queries have been measured for overhead.
- [ ] Queues, batches, timeouts, retries, and drop policies all have explicit bounds.
- [ ] Metrics track retained events, dropped events, and effective sampling rates.
- [ ] Tested behavior when the telemetry backend is slow or unreachable.
- [ ] Compared throughput, latency, CPU, memory, and I/O before and after enabling telemetry.
- [ ] Sensitive data in logs and traces is masked or removed.

## Conclusion

Sampling and monitoring cost control preserve observability when databases and applications are under heavy load. Tailor policies to each signal's purpose: keep aggregated metrics and histograms for core indicators, sample logs and traces according to investigative needs, prioritize errors and slow requests with appropriate mechanisms, and bound cardinality, queues, export rates, and retention. Finally, measure overhead under representative workloads and track dropped telemetry so the monitoring system delivers trustworthy signals without becoming a new source of load.
