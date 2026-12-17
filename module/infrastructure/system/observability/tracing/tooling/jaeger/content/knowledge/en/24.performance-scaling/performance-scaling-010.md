# Designing Load Tests with Representative Data, Error Rates, and Late-Arriving Spans

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module: exploring Jaeger v2 as a distributed tracing backend that ingests traces via OpenTelemetry/OTLP, runs pipeline processing, stores data, and serves queries. Load testing Jaeger must simulate how real applications emit traces, including successful requests, failed requests, multi-branch traces, traffic bursts, and spans arriving after sibling spans. Sending a uniform stream of identical spans may yield high throughput numbers without proving the system behaves properly under production load.

The goal of this lesson is to build a repeatable test that measures both performance and data completeness, catching cases where traces lose spans or receive wrong sampling decisions due to late-arriving spans.

## 1. Defining What Needs to Be Tested

Jaeger v2 is built on the OpenTelemetry Collector framework. A deployment may run all-in-one or split collector and query roles; the collector receives traces, processes pipelines, and writes to storage, while query serves API and UI requests. When evaluating performance, define the test scope:

- **Ingest:** applications or a load generator send OTLP to Jaeger/Collector.
- **Processing:** receivers, processors, sampling, batching, and exporters process spans.
- **Storage:** the backend writes and reads trace data.
- **Query:** Jaeger Query API and UI search traces and filter by service, operation, time, or attributes.
- **End-to-end:** time from when an application emits a span until the complete trace becomes queryable.

Do not rely on a single throughput figure as your conclusion. A system can ingest high spans per second while still losing data at exporters, filling queues, slowing queries, or producing incomplete traces. Tests must measure capacity, latency, and data correctness together.

### 1.1. Distinguishing Requests, Traces, and Spans

A single business request typically produces one trace, yet one trace can hold many spans. For instance, a checkout flow passes through gateway, order service, inventory service, payment service, and database—generating 6–12 spans depending on branches, retries, and sub-calls.

Quantities to distinguish:

| Quantity | Meaning | Typical unit |
|---|---|---|
| Request rate | Business requests issued or completed | requests/second (RPS) |
| Trace rate | New trace IDs created | traces/second |
| Span rate | Spans created or transmitted | spans/second |
| Application error rate | Share of requests ending in business-defined failure | percentage |
| Span delivery loss | Share of expected spans failing to reach storage or remain unqueryable after wait window | percentage |
| Query latency | Time for Jaeger to answer a query | milliseconds, p50/p95/p99 |
| Trace completeness | Share of expected spans present in a trace after wait window | percentage |

For example, 1,000 requests/second averaging 8 spans/request creates about 8,000 spans/second when fully traced. Looking only at 1,000 requests/second underestimates ingest load nearly eightfold.

When sampling is active, explicitly note whether metrics use pre-sampling or post-sampling figures. You cannot compare total generated spans directly against stored spans and conclude data loss if policies intentionally dropped a portion of traces.

## 2. Building a Representative Dataset

The test dataset must closely reflect real-system traffic and trace topology. Use synthetic data, anonymized data, or replays from approved trace captures. Never put tokens, cookies, personal identifiers, or sensitive business payloads into test datasets.

### 2.1. Modeling Service Topology

Create a set of services with distinct roles, for example:

- **api-gateway:** receives requests and calls downstream services.
- **checkout-service:** orchestrates the order flow.
- **inventory-service:** checks stock availability.
- **payment-service:** processes payments, including timeouts and dependency errors.
- **database:** represents read/write operations or a simulated database service.
- **notification-service:** performs asynchronous work after the main request completes.

Maintain accurate parent-child span relationships. With fan-out, one parent span calls multiple child services; with async flows, child or consumer spans can finish after the original request completes. This structure matters because it shapes spans per trace, trace size, and when spans reach the Collector.

Each span needs representative fields:

- Unique Trace ID and Span ID; valid Parent Span ID for parent-child links.
- `service.name`, operation name, and resource attributes.
- Start time, end time, duration, and status code.
- Span attributes, events, and links resembling real applications.
- A mix of small traces, large traces, fan-out traces, and long-running traces.

Never reuse one Trace ID across independent requests. Reusing Trace IDs merges unrelated requests into synthetic monster traces, invalidating completeness and sampling results.

### 2.2. Modeling Distributions Instead of Averages Alone

Production traffic is skewed: most traces are small and short, while a smaller fraction carry many spans, heavy payloads, or long durations. A test dataset should include multiple categories:

| Trace group | Characteristics to simulate | Purpose |
|---|---|---|
| Normal | Few spans, short duration, light attributes | Measure baseline load |
| Fan-out | Multiple child services, many spans | Measure trace size and processing load |
| Slow | One or more spans with long duration | Test latency policies and queries |
| Error | `ERROR` status, exception events, retries | Test error rates and error-trace retention |
| Large payload | Many attributes/events or long values | Measure CPU, memory, network, and storage |
| Asynchronous | Spans arrive in waves, out of event-time order | Test late spans |
| Long-running | Many spans spanning extended durations | Test memory, decision wait, and trace completeness |

Data traits should mirror reality in both volume and distribution. A dataset with one service, one operation, three spans, and zero errors does not represent a multi-service architecture.

### 2.3. Example Data Profile

The table below gives an illustrative starting profile, not a universal standard:

| Property | Illustrative test value |
|---|---|
| Services | 6 services |
| Steady request rate | 1,000 requests/second |
| Average spans per trace | 8 |
| Estimated span rate | 8,000 spans/second |
| Traces with `ERROR` status | 2% |
| Traces with fan-out across 3+ child services | 15% |
| Traces with duration over 2 seconds | 1% |
| Traces with large payloads/attributes | 5% |
| Traces with spans arriving after first span | 0.5% of traces |
| Steady test duration | 30–60 minutes |

When production metrics are available, replace illustrative numbers with actual percentiles like p50/p95/p99 of span count, trace duration, payload size, error rate, and span emit delay. Save the data sampling method so subsequent runs reuse the exact same profile.

## 3. Defining Error Rates and Data Loss Criteria

The word "error" can refer to business errors, telemetry delivery errors, or storage errors. Measure these three groups separately so a healthy tracer handling failing business requests is not confused with a system dropping spans.

### 3.1. Business Request Error Rate

Define upfront which requests count as errors—via HTTP outcome, root span status, or business result. Basic formula:

**Application Error Rate = Failed requests / Total completed requests × 100%**

If the load generator issues 100,000 requests and 2,000 finish with the predefined error condition, the error rate is 2%.

Distinguish intentionally injected scenario errors from overload-induced failures. If the test intentionally injects 2% payment failures, observing 2% is not a Jaeger fault. Conversely, if scenario requests succeed yet the OTLP receiver refuses spans, that is a telemetry delivery failure.

### 3.2. Telemetry Pipeline Error Rate

Track spans accepted by receivers, refused by receivers, sent by exporters, and failed at exporters. Useful metrics in Jaeger v2 include:

- **`otelcol_receiver_accepted_spans`:** total spans accepted by receivers.
- **`otelcol_receiver_refused_spans`:** spans refused by receivers.
- **`otelcol_exporter_sent_spans`:** spans successfully sent by exporters.
- **`otelcol_exporter_send_failed_spans`:** span send failure count.
- **`otelcol_exporter_enqueue_failed_spans`:** spans unable to enter the sending queue.
- **`otelcol_exporter_queue_size`** and **`otelcol_exporter_queue_capacity`:** queue utilization.

Do not simply add `send_failed_spans` to lost span counts: exporters may retry and succeed after an initial failure. Inspect final totals, queue state, logs, and spans actually queryable in storage.

In tests without sampling or filtering, you can calculate:

**Span Loss Rate = (Expected spans − Queryable spans) / Expected spans × 100%**

When sampling/filtering is enabled, the denominator must be expected retained spans under policy. Track Trace IDs and expected span counts per trace for reconciliation rather than comparing aggregate counters alone.

### 3.3. Measuring Trace Completeness

For every Trace ID, the load generator should know the expected span count beforehand. After sending finishes, wait a sufficient settle window for retries, queues, and storage writes to finish, then query the trace.

**Trace Completeness = Observed spans / Expected spans × 100%**

Also compute the complete-trace ratio: traces containing all expected spans divided by total traces expected to be retained. These two metrics differ: a trace missing one span may still score high completeness, whereas the complete-trace ratio flags it as incomplete.

Report completeness per category: success traces, error traces, fan-out traces, long traces, heavy-payload traces, and late-span traces. An overall average lets abundant normal traces mask failures in critical error groups.

## 4. Designing Load Profiles and Test Phases

A good test has multiple phases separating steady behavior, capacity limits, and recovery. Never ramp load continuously without plateaus or observation intervals, or it becomes unclear whether slowness stems from current load or accumulated backlog.

| Phase | How to run | What to observe |
|---|---|---|
| Smoke | Low load for a few minutes | OTLP connectivity, receiver/exporter config, trace visibility |
| Baseline | Steady representative load | Throughput, CPU, memory, queues, and query latency |
| Load | Step up gradually to target level | Point where queues, errors, and latency begin rising |
| Peak | Hold high load for a set duration | Ability to sustain load without losing traces |
| Spike | Sudden surge then return to baseline | Backpressure, queues, and backlog drain time |
| Stress | Controlled load beyond target | Saturation limits and rejection behavior |
| Soak | Hold representative load for hours | Memory growth, GC, disk growth, and queue drift |
| Recovery | Drop load or restore backend | Recovery time and backlog clearance |

Keep the dataset and infrastructure identical when comparing two versions or configurations. Change one variable at a time, such as batch size, Collector replica count, queue capacity, or storage nodes. Record warm-up and measurement windows; ignore the first few seconds before caches and connection pools stabilize.

### 4.1. Varying Load by RPS and Span Rate

You can drive load generators by request rate, but convert to expected span rate. When trace sizes vary, a constant RPS does not guarantee a constant spans/second rate.

Example:

- Start at 100 RPS to verify data flow.
- Step up to 250, 500, 750, and 1,000 RPS, holding each step long enough for queues to reach observable steady state.
- At 1,000 RPS, inject a 2,000 RPS spike for 2 minutes.
- Return to 1,000 RPS and measure time until queues return to baseline.
- Drop back to 100 RPS and verify query latency, error rates, and completeness after stabilization.

These numbers are examples only. Target loads must reflect expected traffic, growth multipliers, real peaks, and infrastructure limits.

### 4.2. Separating Ingest and Query Load

In production, ingest and queries happen concurrently. Benchmarking ingest alone misses cases where trace searches overload storage. Build two client groups:

- An ingest group continuously emitting traces with a fixed request and span profile.
- A query group running mixed patterns: searching by service and time range, opening known Trace IDs, filtering by operation or tag, and querying long traces.

Measure query latency separately under low ingest, normal ingest, and peak ingest. In split collector/query Jaeger deployments, record replica counts and resources per role; in all-in-one deployments, both workloads share one process's resources.

## 5. Designing Late-Span Scenarios

Late-arriving spans are a critical part of testing. In distributed systems, spans can reach the Collector at times far removed from event occurrence due to queues, retries, network delays, async processing, batch flushes, or transient outages.

Distinguish two concepts:

- **Event time:** start/end timestamps recorded inside the span.
- **Arrival time:** the time the receiver actually receives the span.

A span carrying an older timestamp yet arriving late is not necessarily a timestamp bug. Conversely, clock skew can corrupt span timestamps even when sent immediately. The load generator must log both timestamps for analysis.

### 5.1. Generating Out-of-Order Arrival Traces

Example four-span trace:

| Span | Relationship | Relative event time | Relative arrival time |
|---|---|---:|---:|
| `gateway.request` | Root | 0 ms | 0 ms |
| `checkout.validate` | Child of root | 20 ms | 50 ms |
| `payment.authorize` | Child of checkout | 80 ms | 12,000 ms |
| `inventory.reserve` | Child of checkout | 40 ms | 120 ms |

Here, `payment.authorize` occurred 12 seconds before the span arrived. The trace may appear in Jaeger before the payment span arrives, then gain the span later. Querying too early can mistake an in-progress trace for lost data.

Generate distinct arrival-delay buckets such as 0 ms, 100 ms, 1 second, 5 seconds, 10 seconds, 20 seconds, and 60 seconds. Include timeout retries, child spans arriving before roots, spans arriving after parents are stored, and spans whose timestamps sit outside the initial query window.

### 5.2. Late Spans Without Tail Sampling

If the pipeline merely receives OTLP, batches, and writes to storage, spans of the same trace may be written at different times. Querying right after the first span may return an incomplete trace; querying again once the late span writes successfully reveals the remaining spans.

During testing:

1. Send a trace across multiple waves and log the send timestamp of each wave.
2. Query the trace right after the first wave to observe its incomplete state.
3. Send delayed spans on schedule.
4. Wait for exporters, queues, and backend indexing to finish.
5. Re-query the same Trace ID and compare span count, parent-child links, events, and duration.
6. Cross-check logs/metrics to distinguish delayed spans from refused or truly lost spans.

Never declare data loss from a single query before the settle window expires. Equally, never ignore missing spans once expected retries and storage indexing windows have passed.

### 5.3. Late Spans With Tail Sampling

Tail sampling decides based on trace data observed after receiving spans. The processor holds spans in memory for **`decision_wait`**, then evaluates policies. Spans arriving after the sampling decision may miss the initial evaluation.

Parameters to understand:

- **`decision_wait`:** wait duration before making a trace-complete sampling decision.
- **`num_traces`:** number of traces held in processor memory; when full, older traces can be evicted prior to decision.
- **`expected_new_traces_per_sec`:** estimated new traces per second to pre-size internal structures.
- **`decision_cache`:** caches sampled/non-sampled results so late spans can inherit prior decisions after span data is freed.

Without `decision_cache`, once an old trace leaves the buffer, the processor may treat late spans as a brand-new trace and decide differently using only the late fragment. With the cache enabled, late spans inherit the stored decision as long as the entry remains cached.

All spans of a trace must pass through the same tail sampling processor instance for consistent decisions. When scaling multiple Collectors behind a load balancer, route by Trace ID (consistent/hash routing). Random round-robin sends spans of the same trace to different processors.

### 5.4. Tail Sampling Test Configuration

The example below targets an OpenTelemetry Collector distribution containing the **`tail_sampling`** component. It illustrates retaining error or high-latency traces while configuring wait time and caches to test late spans. This is a Collector pipeline placed ahead of Jaeger v2; do not assume every Jaeger binary bundles the tail sampling component.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 10s
    num_traces: 20000
    expected_new_traces_per_sec: 1000
    decision_cache:
      sampled_cache_size: 100000
      non_sampled_cache_size: 100000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 2000

  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
~~~

In this illustrative configuration:

- **`decision_wait: 10s`** means the processor waits on timer before deciding; spans arriving past this mark must be verified separately.
- **`num_traces`** must be large enough for new trace rate and wait duration. Never size from per-minute averages without peak analysis.
- The two caches help late spans inherit recorded sampled or non-sampled decisions.
- **`keep-errors`** retains traces with error spans; **`keep-slow`** retains traces exceeding the duration threshold.
- **`memory_limiter`** and **`batch`** cap memory and group batches, though actual queues and resources still require measurement.

These values are lab starting points. Never use **`tls.insecure: true`** in production. Configure TLS, authentication, queues/retries, and resources for your environment. Whenever changing `decision_wait`, re-test memory footprint, decision latency, and late-span rates.

## 6. Error Rate and Late-Span Test Scenarios

A test matrix should combine error rates and arrival delays to cover easily missed edge cases:

| Scenario | Injected error rate | Late-span ratio | Arrival delay | What to verify |
|---|---:|---:|---|---|
| Normal | 0% | 0% | Near 0 | Baseline throughput and completeness |
| Business errors | 2% | 0% | Near 0 | App error rate and error-trace retention policy |
| Errors with retries | 5% | 1% | 1–5 seconds | Retry spans, exception events, and parent-child structure |
| Slow async | 1% | 10% | 5–20 seconds | Traces appear partially then complete |
| Delay exceeding decision wait | 2% | 5% | 10–60 seconds | Decision cache and post-sampling span behavior |
| Spike + slow backend | 2% | 5% | 1–30 seconds | Queues, backpressure, drops, and recovery |
| Soak | 1–2% | 1% | Mixed distribution | Memory, cache eviction, and long-term backlogs |

Do not vary error rate alone while keeping everything else static. Every scenario needs known Trace IDs, expected span counts, send timestamps, statuses, and late-span tags for reconciliation. With sampling enabled, pre-determine which traces policies must retain to evaluate results accurately.

### 6.1. Verifying Error Trace Retention

Inject a known rate of failing requests, such as 2%. Attach `ERROR` status and exception events to appropriate spans. If tail sampling policies aim to keep error traces, every in-scope error trace must appear in storage once `decision_wait` and the settle window elapse.

Do not inspect only the isolated error span. Inspect the entire trace to confirm the root span and sibling spans were retained, parent-child links remain intact, and traces were not split across Collectors.

### 6.2. Ensuring Sampling Does Not Skew Error Rates

When keeping all error traces alongside a sample of successful traces, the error ratio calculated from stored traces is higher than the application's actual error rate. That is intentional sampling bias, not evidence of rising business errors.

Use completed requests from the load generator or business metrics as the denominator for application error rate. Use span/trace metrics to evaluate telemetry pipelines and trace policies. If using Jaeger Service Performance Monitoring (SPM) to derive RED metrics from spans, explicitly document whether inputs are sampled and whether sampling weights are applied.

## 7. Collecting Metrics and Observing During Runs

Jaeger v2 exposes internal telemetry via the OpenTelemetry Collector framework. At minimum, collect:

| Group | Metric or signal | Meaning |
|---|---|---|
| Receiver | `otelcol_receiver_accepted_spans` | Accepted spans |
| Receiver | `otelcol_receiver_refused_spans` | Refused spans |
| Exporter | `otelcol_exporter_sent_spans` | Successfully exported spans |
| Exporter | `otelcol_exporter_send_failed_spans` | Failed export attempts |
| Exporter queue | `otelcol_exporter_queue_size` / `otelcol_exporter_queue_capacity` | Queue fill level |
| Exporter queue | `otelcol_exporter_enqueue_failed_spans` | Spans failing to enter queue |
| Tail sampling | `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` | Traces dropped before decision |
| Tail sampling | `otelcol_processor_tail_sampling_sampling_decision_timer_latency` | Sampling decision timer latency |
| Tail sampling | `otelcol_processor_tail_sampling_sampling_late_span_age` | Late span age past sampling decision |
| Process | CPU, RSS/heap, GC, goroutines, file descriptors | Resources and overload indicators |
| Storage | Write latency, rejections, disk/heap, compaction, shard health | Write capacity |
| Query | Request rate, error rate, p50/p95/p99 latency | Query performance under load |

Tail sampling metric names can depend on Collector distribution version and feature gates. Inspect the live metrics endpoint and version-accurate component docs before building dashboards.

### 7.1. Monitoring Queues and Backlogs

If queues climb continuously under steady load, exporters or storage cannot keep pace with ingest. Once queues hit capacity, spans fail enqueueing. Some send failures recover via retries, so watch queue size, enqueue failures, retries, and sent spans together.

After a spike, measure how long queues take to return to baseline. If queues never drain, adding Collector replicas may simply push load into a bottlenecked backend. Identify whether the bottleneck is Collector CPU, network, exporter workers, storage writes, or disk/compaction.

### 7.2. Monitoring Tail Sampling

Key metrics to watch:

- Rising **`sampling_trace_dropped_too_early`** signals the buffer cannot hold enough traces until decision time.
- **`sampling_late_span_age`** shows how late spans arrive relative to the sampling decision.
- Rising **`sampling_decision_timer_latency`** indicates actual decisions lag behind schedule.
- Cache hits and evictions show whether prior decisions remain cached when late spans arrive.

Compare late-span latency percentiles against `decision_wait`. If p99 late spans exceed `decision_wait`, evaluate extending the wait or adjusting architecture. Raising `decision_wait` holds traces in memory longer; scale capacity accordingly and watch `num_traces`, memory, and evictions. Never raise wait times without checking memory limits.

### 7.3. Measuring Time to Query Visibility

Record three timestamps:

1. Span creation timestamp (event time).
2. Receiver receipt timestamp (arrival time).
3. Timestamp when Query finds the span in storage.

Compute:

- **Transport/ingest delay:** arrival time minus send or emission time.
- **Storage visibility delay:** query visibility time minus arrival time.
- **End-to-end visibility delay:** query visibility time minus event time.

Query at staggered intervals after the final send—for example 1 second, 5 seconds, 15 seconds, and 60 seconds. Log when traces reach full span count. This distinguishes late-arriving spans from slow backend indexing or query inconsistency.

## 8. Acceptance Criteria

Define clear thresholds before running tests. Never pick thresholds after viewing results, as that undermines objectivity.

Example acceptance criteria for a test environment:

| Criterion | Illustrative threshold |
|---|---|
| Receiver refused spans | 0 during target load phase |
| Span loss after settle window, unsampled | 0% within test scope |
| Trace completeness for retained traces | 100% after defined wait window |
| Error traces required by policy | 100% in defined test set |
| Query API p95 | Under 1 second at target query load |
| Queue utilization | No sustained climb; returns to baseline post-spike |
| Tail sampling dropped-too-early | 0 during target load phase |
| Late-span decision consistency | Late spans follow prior decision while cache entry is valid |
| CPU/memory | Within container limits with no unbounded soak growth |

These thresholds are examples to tailor to your system's SLOs, capacity, and budget. With intentional sampling, 100% of all traces need not be stored; the requirement is that every trace matching retention policies is retained and drops conform to policy.

A passing run must simultaneously prove target throughput, zero unbounded queue buildup, telemetry errors within thresholds, complete retained traces, and query latency within SLO.

## 9. Repeatable Test Execution Procedure

1. **Record baseline:** Jaeger version, Collector distribution/version, configs, storage version, CPU/memory limits, replicas, network, and backend state.
2. **Freeze data profile:** lock load generator config, service mix, span counts, durations, attributes, error rate, and late-span schedule.
3. **Prepare a clean environment:** use a dedicated namespace or test backend, safely clear stale data, and confirm storage headroom.
4. **Run smoke check:** send known Trace IDs including one error trace and one late-span trace; verify queryability.
5. **Run baseline and load:** step up load incrementally, recording metrics over identical intervals.
6. **Run error/late-span matrix:** vary error rates, arrival delays, and late-span shares per scenario.
7. **Run spike and soak:** watch queues, memory, storage, and recovery behavior.
8. **Wait for settle window:** do not stop measurement the instant the generator stops sending; wait for queues and backend indexing to clear.
9. **Reconcile Trace IDs:** check span counts, statuses, timestamps, parent-child links, and sampling decisions.
10. **Archive results:** export dashboards, logs, configs, load generator stats, Trace ID lists, and run timestamps.

When comparing two configurations, keep the data profile, warm-up window, measurement window, storage dataset, and query mix identical. Changing multiple parameters at once hides which change caused improvements or regressions.

## 10. Diagnosing Anomalous Results

| Symptom | Possible cause | Check |
|---|---|---|
| RPS meets target yet span rate is low | Traces emit fewer spans than profile or SDK skips a branch | Compare expected spans per Trace ID against generator output |
| Low receiver accepted or rising refused | Collector overloaded, connection errors, receiver limits | Check CPU/memory, network, receiver logs, and refused metric |
| Accepted climbs while sent falls behind | Exporter queue, slow backend, or connection errors | Check queue size/capacity, send failures, retries, and storage health |
| Traces miss spans after late arrival | Queried too early, exporter retries, decision finalized, or small cache | Compare arrival time, settle window, `decision_wait`, and `decision_cache` |
| Error traces missing | Span status not set to `ERROR`, wrong policy, or trace split across samplers | Check status codes, policy decisions, and Trace-ID routing |
| Rising `dropped_too_early` | `num_traces` insufficient for load and decision wait | Raise capacity carefully, trim wait if viable, monitor memory |
| Query p99 spikes during ingest peak | Storage contention, shards/compaction, or heavy query mix | Isolate read/write, measure backend, check indices/shards |
| Memory climbs steadily during soak | Accumulating queues/caches, oversized traces, or unsuitable limits | Inspect heap, GC, queues, tail-sampling buffer, and cache eviction |
| High Jaeger error rate despite normal app errors | Telemetry pipeline or query/storage errors | Separate app metrics from receiver/exporter/query errors |

Temporary spikes in `otelcol_exporter_send_failed_spans` do not necessarily mean data loss if retries succeed. Conversely, steady `accepted_spans` does not prove data was persisted. Always verify end-to-end by Trace ID and storage queries after the settle window.

## 11. End-to-End Practice Scenario

A platform has six services with expected traffic of 1,000 RPS, averaging eight spans per trace, and a normal application error rate of 1.5%. Some requests fan out, and some payment spans can arrive late due to retries or async callbacks.

Design the test:

- Generate 100,000 traces matching production-like service topology and span-count distribution.
- Tag 1.5% of requests with `ERROR` status per baseline scenario; run an additional 5% batch to stress error-retention policies.
- Give 5% of traces late-arriving spans distributed from 1 to 30 seconds late, with a subset arriving after `decision_wait`.
- Run 1,000 RPS for 30 minutes, inject a 2,000 RPS spike for 2 minutes, then return to baseline load to observe backlog drain.
- If using tail sampling, enable error and latency policies, configure `decision_cache`, and route all spans of a Trace ID to the same processor instance.
- Collect receiver accepted/refused, exporter sent/send_failed, queues, tail sampling late-span metrics, CPU, memory, storage writes, and query p95/p99.
- After sending completes, wait for queues to empty and the settle window to finish, then reconcile all expected retained Trace IDs.

Evaluate results against three questions:

1. **Performance:** Did the system sustain target throughput and query latency within SLO?
2. **Correctness:** Do retained traces have full spans, valid relationships, and accurate statuses?
3. **Resilience:** Under late spans, slow storage, and sudden spikes, did the system recover without exceeding allowable data loss?

A run that achieves throughput without trace completeness fails requirements. A run that retains full traces while queues and memory grow unbounded is likewise not ready for production.

## References

- [Jaeger 2.23 — Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [Jaeger 2.23 — Architecture and Sampling](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — Performance Tuning](https://www.jaegertracing.io/docs/2.23/operations/performance-tuning/)
- [OpenTelemetry Collector — Performance](https://opentelemetry.io/docs/collector/performance/)
- [OpenTelemetry Collector — Scaling](https://opentelemetry.io/docs/collector/scaling/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector — Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [Jaeger 2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
