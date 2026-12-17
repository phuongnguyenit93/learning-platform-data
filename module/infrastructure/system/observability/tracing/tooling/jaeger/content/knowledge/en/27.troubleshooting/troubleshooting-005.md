# Missing Traces Due to Sampling, Filtering, or Retry Budget Exhaustion

When a Trace ID does not appear in Jaeger, the cause does not necessarily lie in storage. Spans may have been dropped inside the SDK by sampling, filtered out in the Collector, failed to export because a queue filled up, or been discarded after retries exceeded their allowed duration. Traces may also already be stored yet unfindable by Query due to refresh timing, time ranges, or wrong backend references. Pinpointing the real cause requires tracing each pipeline boundary and correlating by Trace ID and Span ID.

Sampling, filtering, and retries serve distinct purposes. Sampling intentionally reduces the proportion of retained traces; filtering drops data matching specific conditions; retries attempt to forward data when a downstream component fails temporarily. Once a retry budget is exhausted, data may be dropped despite having been accepted earlier. Looking only at total trace counts in the UI or receiver accepted metrics easily blurs these cases together.

This lesson builds an investigative workflow from the application to Jaeger storage, explains head sampling and tail sampling, identifies filter processors, analyzes retry budgets and queue overflow, and walks through controlled testing. The goal is to classify traces accurately as intentionally sampled out, dropped by config filters, queued for retry, lost after retry failure, or stored yet not yet searchable.

## Learning Objectives

After this lesson, you can:

- Distinguish traces not generated, sampled out traces, filtered spans, and traces lost on the export path.
- Read W3C Trace Context and understand the effect of the sampled flag.
- Differentiate head sampling, parent-based sampling, tail sampling, and remote sampling strategies.
- Identify filter processors and span/trace drop conditions in the Collector.
- Understand why processor ordering impacts sampling decisions and trace structure.
- Analyze retry budgets, backoff, sending queues, and queue overflows.
- Distinguish retries at the SDK, Collector exporter, Kafka receiver, and storage writer.
- Identify metrics and logs to correlate at each layer.
- Use Trace ID and Span ID to verify whether a trace is complete or partial.
- Experiment with sampling, filtering, and storage outages in a lab.
- Propose configuration changes backed by evidence rather than blindly increasing retries or sampling rates.

## 1. Which Boundaries Does a Trace Cross?

A trace is built from spans inside the application, sampled by the SDK, and exported to a Collector or Jaeger. The Collector may run processors to filter, sample, batch, and forward data to storage or Kafka. Jaeger Query only reads data already written to the backend trace storage.

General flow:

~~~mermaid
flowchart LR
    A["Application instrumentation"] --> B["SDK sampler"]
    B -->|sampled in| C["OTLP exporter"]
    B -->|sampled out| X["Do not export span"]
    C --> D["Collector receiver"]
    D --> E["Processors: filter / sampling / batch"]
    E --> F["Exporter queue + retry"]
    F --> G["Kafka or Jaeger storage"]
    G --> H["Trace storage"]
    H --> I["Jaeger Query"]
~~~

In architectures with Kafka, an extra boundary sits between the exporter and storage:

~~~mermaid
flowchart LR
    A["Collector"] --> B["Kafka topic"]
    B --> C["Jaeger Ingester"]
    C --> D["Storage exporter"]
    D --> E["Trace storage"]
    E --> F["Jaeger Query"]
~~~

At each boundary, the question to answer differs:

| Boundary | Question | Evidence |
|---|---|---|
| Instrumentation → SDK | Were spans created? | Application instrumentation/logs |
| SDK sampler | Were spans selected for export? | Sampler config, sampled flag, SDK metrics |
| SDK → Collector | Did the export request succeed? | OTLP response and exporter metrics |
| Receiver → processors | Did the Collector receive spans? | Accepted/refused spans |
| Processors | Were spans/traces dropped? | Filter/sampling config, dropped metrics |
| Exporter queue/retry | Was the batch sent successfully? | Queue size, send failures, retry logs |
| Kafka | Did the broker accept records and consumers process them? | Producer results, offsets, consumer lag |
| Storage | Did the backend confirm writes? | Storage responses, item-level errors |
| Query | Is the trace searchable? | Lookup by Trace ID |

A metric at the front of the pipeline does not prove downstream steps finished. For example, rising receiver accepted counts only show the Collector received spans; it does not confirm filters kept them, exporters sent them, or the backend saved them.

## 2. Distinguishing Not Created, Sampled Out, and Lost Traces

Before investigating storage, determine whether the trace was actually created.

- **Not created:** code does not create spans, instrumentation does not cover the code path, or context is not propagated.
- **Sampled out:** the sampler decided not to export the span/trace.
- **Filtered out:** spans reached a processor and were dropped based on a condition.
- **Export failure:** spans were selected but could not be sent to the Collector or downstream.
- **Retry exhausted:** a component retried but exceeded its time/attempt budget, or the queue ran out of capacity.
- **Storage rejection:** backend rejected documents/spans, such as mapping conflicts or auth errors.
- **Not yet searchable:** data was written yet Query cannot see it due to refresh, index/alias, or wrong query.
- **Partial trace:** some spans were retained while others were sampled/filtered/dropped or failed propagation.

Initial classification table:

| Symptom | Possible cause | Check first |
|---|---|---|
| No Trace ID at any layer | Spans not created or SDK sampled out | Instrumentation and SDK sampler |
| SDK does not export spans | Head sampler dropped or exporter error | SDK sampler result and export response |
| Collector receives fewer spans than app creates | SDK sampling, network loss, or receiver rejections | SDK metrics, OTLP responses |
| High receiver accepted but low exporter sent | Processor drops, queue, or exporter failures | Processor config/metrics and exporter queue |
| Trace has only root or missing children | Lost parent context, inconsistent sampling, or span filter | Trace context and Span IDs |
| Collector sends cleanly but Ingester lags | Kafka consumer or storage bottleneck | Consumer group lag and Ingester logs |
| Retry errors spike then queue drops oddly | Retry budget exhausted or queue overflow | Retry logs, enqueue failures, dropped spans |
| Storage write succeeds yet Query sees nothing | Refresh, index alias, time range, or Query target | Backend documents and Query storage config |

Do not label every case “trace loss.” Sampling can be intentional per policy; filtering can be a designed rule; retry exhaustion is usually a reliability failure; and Query visibility delay may simply be normal latency.

## 3. Head Sampling in the SDK

Head sampling makes an early decision when a span/trace starts, usually inside the application SDK. Because the decision happens before the full request outcome is known, a head sampler cannot prioritize a trace just because a later child span errors or total latency spikes.

Common samplers in OpenTelemetry SDKs:

- `AlwaysOn`: selects every trace.
- `AlwaysOff`: selects no traces.
- `TraceIdRatioBased`: selects a proportion based on Trace ID.
- `ParentBased`: decides based on parent sampling state, combining samplers for roots and different parent types.

Exact names and configuration mechanisms depend on the SDK and language. Do not assume environment variables or options match across every implementation.

### Sampled Flag in Trace Context

W3C Trace Context carries sampling state in the flags field of `traceparent`. Example:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

The trailing `-01` indicates the sampled flag is on. `-00` indicates the sampled flag is off. This informs downstream components so they coordinate tracing decisions; do not interpret it as proof the span was saved in Jaeger.

If a service receives context with the sampled flag off and uses a `ParentBased` sampler, the SDK typically inherits the not-sampled decision from the parent. This preserves consistency across services, but also means a request dropped at the start of the chain is hard to recover in downstream services.

### Example `ParentBased` Sampler

Conceptual SDK configuration pattern:

~~~text
Sampler: ParentBased(TraceIdRatioBased(0.10))
Root spans: sample 10%
Remote sampled parent: inherit sampled
Remote unsampled parent: inherit not sampled
Local sampled parent: inherit sampled
Local unsampled parent: inherit not sampled
~~~

Check exact options in your language's SDK. The goal is choosing a root trace rate while ensuring child spans follow the same decision.

### Signs of Sampling in the SDK

- Trace ID never appears at the Collector receiver.
- SDK sampler is configured with a low ratio or `AlwaysOff`.
- Spans exported by SDK are fewer than spans created by instrumentation.
- `ParentBased` sampler inherits unsampled state from upstream.
- No exporter errors correspond to the missing trace.

If the SDK sampled out the trace, the Collector and Jaeger cannot save those spans because they never received them. Increasing storage capacity or retry budgets will not recover data dropped before export.

## 4. How Head Sampling and Tail Sampling Differ

Head sampling decides early; tail sampling waits within a time window for trace details before deciding whether to keep or drop. Tail sampling can select traces based on errors, latency, attributes, or combined policies.

| Criterion | Head sampling | Tail sampling |
|---|---|---|
| Decision timing | When trace/span starts | After receiving trace spans within the decision window |
| Available information | Final outcome unknown | Knows status, latency, and attributes of arrived spans |
| Selecting error traces | Cannot base on errors happening later | Can keep traces containing `ERROR` spans |
| Memory | Usually lower | Must buffer traces/spans awaiting decision |
| Routing requirement | Parent-based keeps context consistent | Spans with the same Trace ID must reach the same tail sampler |
| Risk | Misses rare errors dropped early | Loses traces if spans arrive incomplete, decision window is too short, or buffer fills |

Tail sampling cannot resurrect spans already dropped by head sampling in the SDK. If the SDK does not export the trace, the tail sampler has no data to evaluate.

### Conditions for Tail Sampling to Work Properly

- The SDK must export all required spans to the Collector.
- All spans sharing a Trace ID must route to the same tail-sampling instance.
- The decision window must be long enough for delayed spans.
- Memory must suffice for traces awaiting decisions.
- Policies must be validated against exact processor semantics.
- Downstream exporters must retain data once the tail sampler keeps it.

If spans of the same trace distribute randomly across multiple Collector replicas, each tail sampler sees only a fragment of the trace. Use Trace ID load balancing or routing guaranteeing trace affinity ahead of tail samplers.

### Example `tail_sampling` Processor

The following example uses OpenTelemetry Collector Contrib. Use it only if your running distribution includes `tail_sampling`; Jaeger v2 images do not automatically bundle every Contrib processor.

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

Numbers are illustrative for a lab. Size according to trace rate, spans per trace, attribute sizes, decision window, and memory limits. `num_traces` is not the total traces stored in storage; it governs how many traces awaiting decisions the processor can hold.

If the tail sampler runs out of memory or cannot retain traces across the decision window, some traces may be dropped or decided unexpectedly. Watch processor metrics and logs for your exact version to confirm real behavior.

## 5. Remote Sampling Strategies and Policy Changes

Some deployments use remote sampling so SDKs fetch sampling strategies from Jaeger or a control plane. This allows changing per-service rates without redeploying applications.

When traces are missing, check:

- Can the SDK reach the remote sampling endpoint?
- Does the returned strategy match the exact service name?
- Does the endpoint return a default policy when a service is undeclared?
- Is the SDK's strategy cache holding an older value?
- Did the sampling policy change near the time of the incident?
- Do services share consistent policies or parent-based propagation?

Remote sampling only governs the corresponding SDK's sampler decision. It is not proof the Collector received spans, nor does it replace checking filters, exporters, or storage.

Record versioned sampling policies, effective timestamps, and per-service rates. If a policy drops from 100% to 5%, searchable trace counts will fall sharply, yet that is not a storage outage.

## 6. Filtering in the OpenTelemetry Collector

The filter processor drops telemetry matching conditions. It can drop spans by attributes, resource attributes, span names, status, or supported OTTL expressions. An overly broad rule or type mismatch can accidentally drop more spans than intended.

Example dropping health-check spans:

~~~yaml
processors:
  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [filter/drop-health, batch]
      exporters: [jaeger_storage_exporter]
~~~

This is an illustrative example. OTTL syntax and field names must be verified against your exact filter processor version. When an attribute is missing, has a different type, or fails evaluation, behavior depends on `error_mode` and component version.

### Span Filtering vs. Trace Filtering

A trace can hold many spans. Dropping only `GET /health` spans allows remaining spans to persist; Jaeger shows an incomplete trace. If a policy drops every span in a trace or a sampling processor drops the entire trace, the Trace ID can vanish completely.

Distinguish:

- **Span filtering:** drops only spans matching a condition.
- **Trace sampling:** decides to keep or drop the trace's span set.
- **Resource filtering:** can drop all spans belonging to a resource/service.
- **Routing:** sends telemetry to another exporter/backend; the trace may reside elsewhere.
- **Transform:** renames or deletes attributes; querying by old tags fails even though the trace still exists.

### Processor Ordering Matters Greatly

For instance, if a filter removes error spans before the tail sampler, the tail sampler no longer sees `ERROR` status and may drop a trace that should have been kept. If a filter drops child spans before writing, the trace lacks relationships even though the root remains.

Guidelines:

1. Place `memory_limiter` early to protect the process.
2. Ensure the tail sampler sees spans needed for its policies.
3. Filter spans only after tail sampling decisions if policies rely on those spans.
4. Batch at an appropriate stage after processors needing full trace visibility.
5. Verify actual pipelines and metrics after each change.

Do not copy a processor order from another example without defining your policy goals.

## 7. Checking Whether Filters Accidentally Drop Data

For every filter rule, document:

| Property | Question |
|---|---|
| Owner | Who created and approved the rule? |
| Scope | Does the rule apply to one service, a namespace, or all traces? |
| Condition | What is the exact OTTL condition? |
| Missing attribute | If the attribute is absent, is the span kept or dropped? |
| Error mode | Does an expression error drop or pass through? |
| Expected volume | What is the estimated dropped span count? |
| Validation | Are there fixtures covering both match and non-match cases? |
| Rollback | How do you disable the rule if drop rates spike unexpectedly? |

A filter rule needs tests for both matching and non-matching cases. For example, if targeting health checks, test one span with route `/health` and one span with route `/orders`; confirm only the first is dropped.

Do not treat a drop in total span count as proof a rule works properly. Cross-check Trace ID/Span ID and processor dropped metrics.

## 8. What Is a Retry Budget?

A retry budget is the limit on time, attempt count, or resources a component spends resending data after transient errors. It prevents requests or queues from waiting forever, yet once the budget runs out, data may be dropped or errors returned upstream.

Retries occur across multiple layers:

| Layer | What is retried | What to inspect |
|---|---|---|
| Application SDK exporter | OTLP export batch | SDK retry/backoff, timeout, and exporter queue |
| Collector exporter | Batches sent to Jaeger storage, Kafka, or OTLP backend | `retry_on_failure`, `max_elapsed_time`, queue |
| Kafka producer | Record publish to broker | Producer retries, delivery timeout, acknowledgements |
| Kafka consumer/Ingester | Record processing and storage write | Offset commit, message marking, retries |
| Jaeger storage writer | Bulk/CQL/insert operations | Sync/async mode and backend responses |
| API caller | Business request or query | Application retry policy, idempotency |

Do not lump these budgets into one number. The SDK may have retried cleanly to the Collector while the Collector exporter runs out of budget writing to storage. Or the Kafka producer published cleanly while the Ingester retries storage for too long and consumer lag climbs.

### Exponential Backoff

Retries commonly use capped exponential backoff:

~~~text
delay(n) = min(initial_interval × multiplier^n, max_interval)
~~~

Jitter can be added so multiple Collectors do not retry simultaneously when a backend recovers. Exact parameters depend on the exporter/component.

### `max_elapsed_time`

The OpenTelemetry Collector exporter helper can configure `retry_on_failure.max_elapsed_time`. This caps total retry time per the component version's semantics; some versions use `0` to mean unlimited retry time. Verify docs for your exact release before relying on this in production.

Do not allow unbounded retries if the queue lives only in RAM without proper backpressure/durability. Data can still be lost if the process restarts or the queue fills up.

## 9. Retry Budget Exhaustion and Queue Overflow

Retries do not create extra system capacity. If the backend stays slower than incoming data rates, the queue grows until full. When full, the exporter may reject new batches, block callers, or error depending on config.

Scenarios:

- **Retry budget exhausted:** exporter stops retrying a batch after exceeding limits.
- **Queue full:** no room left for new batches.
- **Enqueue failure:** batch cannot enter the queue.
- **Process restart:** in-memory queues are lost unless persistent.
- **Backend rejects item:** retries are futile when mapping/auth/schema errors are terminal.
- **Network timeout:** backend may have written data while the response was lost; retries can cause replay/duplicates.

Example retry and sending queue configuration:

~~~yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m
    sending_queue:
      enabled: true
      num_consumers: 4
      queue_size: 5000
~~~

Fields and defaults must be checked against your exporter and version. `queue_size` may count requests or sizer units depending on implementation. Do not treat `5000` as 5,000 traces; a single queue item may hold a batch of many spans.

### RAM Queues vs. Persistent Queues

In-memory queues absorb brief outages but do not survive process restarts. Some exporters support persistent queues via a storage extension; verify component support and config before use. Persistent queues also need disk capacity, permissions, backup/cleanup, and monitoring.

If using Kafka as a buffer, Kafka retains records per topic retention, yet the Collector must still handle producer errors and the Ingester must commit offsets only after storage writes finish if appropriate delivery guarantees are needed.

## 10. How Sync vs. Async Storage Writers Affect Retries

For Elasticsearch/OpenSearch, Jaeger storage writers can run in `sync` or `async` write mode:

- **Async:** places spans into a client-side buffer and returns success before bulk flushing finishes. Subsequent flush failures may not propagate back to the pipeline.
- **Sync:** waits for the Bulk API and returns errors when the backend rejects writes, allowing exporters to retry or propagate errors back to receivers.

When the goal is detecting storage write failures, `sync` mode provides clearer acknowledgement. However, pipeline and exporter queues must be coordinated so no upstream stage acks prematurely. With a Kafka Ingester, inspect message marking and `wait_for_result` so offsets do not commit before storage returns results.

Sync mode does not fix sampling or filtering. Nor does it guarantee zero data loss if retry budgets, queues, or backend durability are misconfigured.

### Bulk HTTP Success Is Not Enough

The Elasticsearch/OpenSearch Bulk API can return HTTP 200 even when individual items inside are rejected. Check per-item results, mapping errors, and poison-pill handling. Retrying a document with a mapping conflict rarely succeeds; fix mappings/data, drop per policy, or route to a dead-letter flow.

## 11. Kafka Offsets and Ingester Retries

In Collector → Kafka → Ingester → storage architectures, Kafka retains records during storage outages. That helps only if the Ingester does not commit offsets prematurely.

To preserve at-least-once semantics, verify:

- Kafka receiver message marking runs only after pipeline processing succeeds.
- Processing errors are not skipped.
- No batch processor acks prior to storage writes.
- Exporter queue uses `wait_for_result: true` when waiting on storage results is required.
- Queue overflow is handled with appropriate backpressure.
- Retries do not silently discard records.
- Elasticsearch/OpenSearch uses the sync writer if storage errors must propagate back to the pipeline.
- Kafka retention is long enough for outages and catch-up.

Illustrative key config fragments:

~~~yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092]
    traces:
      topics: [jaeger-spans]
      encoding: otlp_proto
    message_marking:
      after: true
      on_error: false

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
~~~

This is an illustrative excerpt; a complete setup requires Jaeger storage extensions, backends, service pipelines, authentication, and queue sizing. At-least-once delivery can replay records if the Ingester writes successfully yet stops before committing offsets. Never call this exactly-once.

## 12. Sampling and Filtering Can Create Partial Traces

A trace can be partially saved if sampling/filtering is inconsistent across services or a processor drops only certain spans.

Example:

- Service A samples in the root span.
- Service B receives context yet uses a sampler that does not inherit parent state properly.
- Child spans in B are sampled out.
- Jaeger saves the root span in A without child spans from B.

Or a filter drops spans with `http.route` equal to `/checkout` while keeping child spans in the payment service. The Trace ID still appears, yet the timeline lacks part of the hierarchy.

### How to Inspect Partial Traces

1. Retrieve the Trace ID from logs or application responses.
2. Query the trace directly by ID.
3. Record all present Span IDs.
4. Compare against a manifest or instrumentation expectations.
5. Identify missing parent Span IDs.
6. Check service names on remaining spans.
7. Compare sampler and filter configs across each service/Collector.
8. Check exporter errors around the time spans were created.

Do not check solely whether a trace appears. For critical traces, verify span completeness and parent-child edges.

## 13. Analyzing Metrics and Logs Across the Pipeline

Metric names vary by OpenTelemetry Collector version and distribution build. Common names in modern versions start with `otelcol_`; inspect the live metrics endpoint to confirm.

| Metric/group | Meaning | Signal to look for |
|---|---|---|
| `otelcol_receiver_accepted_spans` | Spans accepted by receiver | Does it rise with test traffic? |
| `otelcol_receiver_refused_spans` | Spans refused by receiver | Does it spike due to overload/protocol? |
| `otelcol_processor_dropped_spans` | Spans dropped by processors | Does it spike when traces vanish? |
| `otelcol_exporter_sent_spans` | Spans exported successfully | Is it lower than accepted after accounting for filters? |
| `otelcol_exporter_send_failed_spans` | Spans failing export | Does it rise when backend is unavailable? |
| `otelcol_exporter_enqueue_failed_spans` | Spans failing to enqueue | Is queue overflow occurring? |
| Exporter queue size/capacity | Queue utilization | Is queue growing to its limit? |
| Retry counters/logs | Retry attempts and errors | Is budget exhausted or errors repeating? |
| Kafka consumer lag | Unprocessed records in Ingester | Is lag climbing or a partition stuck? |

Exact metric names must be verified on your running version; some builds do not emit all listed metrics. Do not create alerts on metrics that do not exist or were renamed.

### Logs to Retain

Keep structured logs containing:

- UTC timestamp.
- Service name and deployment environment.
- Trace ID/Span ID if logged by the component.
- Component, pipeline, and exporter name.
- Error type, status code, and retry attempt.
- Queue size/capacity.
- Kafka topic, partition, and offset.
- Storage backend/index and item-level rejections.

Avoid logging full span attributes or payloads carrying sensitive data. In production, use controlled sampling/log levels while keeping enough correlation fields for investigation.

## 14. Step-by-Step Workflow for Missing Traces

Follow these steps in order rather than jumping straight to storage.

### Step 1 — Confirm the Trace ID

Fetch the Trace ID from application logs, test manifests, or response headers. Verify the 32-hex-char format and avoid confusing it with a Span ID. Confirm timestamp/time range and service name.

### Step 2 — Confirm Spans Were Created

Check instrumentation and the SDK. If the application fails to create spans or starts a fresh context outside the current trace, Jaeger cannot display those spans.

### Step 3 — Check SDK Sampling

Inspect sampler configs, parent-based behavior, remote sampling policies, and sampled flags. If sampled out in the SDK, the Collector never receives the spans.

### Step 4 — Check OTLP Export

Verify endpoints, TLS/auth, exporter responses, timeouts, and retries. If the client sees errors, determine whether the SDK retries or the batch exhausted its budget.

### Step 5 — Check the Collector Receiver

Look for accepted/refused spans and receiver errors. If the receiver gets no spans, check network, protocol, authentication, payloads, and resource limits.

### Step 6 — Check Processors

Read pipeline order and every filter/sampling rule. Cross-check dropped metrics, OTTL expressions, and resource attributes. Determine whether individual spans or whole traces were dropped.

### Step 7 — Check Exporter Queue and Retries

Compare send failures, enqueue failures, queue saturation, retry budgets, and process restarts. Determine whether batches are still queued for retry or already discarded.

### Step 8 — If Using Kafka, Check Offsets

Confirm records exist in the topic, where the consumer group sits, per-partition lag, and offset commits. If offsets advanced while storage lacks writes, inspect message marking and `wait_for_result`.

### Step 9 — Check Storage Acknowledgements

Check sync/async storage writers, backend responses, bulk item failures, mapping conflicts, authentication, and cluster health.

### Step 10 — Check Query/Search Visibility

Look up directly by Trace ID. Inspect Query storage references, indexes/aliases, time range, refresh delays, and retention. If documents exist in the backend yet Query sees nothing, investigate the read layer.

### Quick Decision Table

| Last observed evidence | Nearest conclusion | Action |
|---|---|---|
| No spans at Collector, sampled flag off | SDK sampling | Inspect sampler/parent context |
| Receiver accepted, processor dropped rises | Collector filtering/sampling | Inspect rules and processor ordering |
| Exporter failed, queue climbs | Slow/unavailable backend | Check retry budgets and capacity |
| Enqueue failed, queue full | Queue overflow | Re-size queues carefully or apply backpressure |
| Kafka record exists, lag climbs | Ingester behind | Check storage and consumers |
| Offset committed, storage lacks spans | Premature ack/commit or dropped record | Inspect message marking and pipeline |
| Backend has docs, Query returns empty | Search/query issue | Check refresh, aliases, and Query target |
| Trace has root but missing children | Partial trace | Check sampling/filters/context propagation |

## 15. Controlled Testing of Sampling and Filtering

Create a lab with a dedicated service name and a known set of traces. Never test drop policies against production data.

### Test Trace Suite

Generate groups:

- 100 normal traces.
- 20 traces with at least one span having status `ERROR`.
- 20 traces exceeding the latency threshold.
- 20 traces containing the filtered attribute.
- 20 traces without that attribute.
- 20 multi-service traces with parent-child spans.

Each trace needs a unique Trace ID and expected Span ID manifest. Use a shared run ID to filter test data.

### Testing Head Sampling

1. Run a 100% sampler to confirm instrumentation generates all traces.
2. Record baseline Trace IDs and Span IDs.
3. Switch the sampler to a lower rate, such as 10%.
4. Send a larger batch to reduce random variance.
5. Compare exported trace ratios.
6. Confirm sampled-out traces do not appear at the Collector.
7. Restore the baseline policy.

Do not expect exact counts like 10 out of every 100 traces because sampling is probabilistic; evaluate observed ratios over sufficiently large sets.

### Testing Tail Sampling

1. Ensure the SDK exports traces to the Collector.
2. Route spans sharing a Trace ID to the same tail sampler.
3. Configure policies keeping `ERROR` traces and slow traces.
4. Generate error traces, slow traces, and normal traces.
5. Wait past the decision window.
6. Verify which traces were retained.
7. Monitor memory, decision cache, and dropped spans.
8. Increase load to evaluate capacity.

If the Jaeger binary lacks `tail_sampling`, use a Collector distribution that includes it or a separate Collector tier. Verify against the component list before deploying.

### Testing Filters

1. Generate spans with attributes matching the rule.
2. Generate non-matching spans.
3. Inspect the filter dropped metric.
4. Query Trace IDs and compare Span IDs.
5. Test missing attributes or mismatched types.
6. Check `error_mode` and logs.
7. Disable the rule to verify full traces return.

## 16. Testing Retry Budgets and Queue Exhaustion

Perform only in a lab environment. Use a test backend where network blocks or controlled errors can be injected.

### Baseline

- Send 100 traces with a manifest.
- Confirm all traces become searchable.
- Record exporter queue size, send latency, and error counters.
- Record actual retry settings.
- Record time from export to search visibility.

### Simulating a Short Outage

1. Make the backend unavailable for shorter than the retry budget.
2. Keep sending traces with new Trace IDs.
3. Observe retry/backoff and queues.
4. Restore the backend before the budget runs out.
5. Confirm queues drain and traces appear.
6. Reconcile against the manifest.

Expected outcome: if queue capacity suffices and retries remain active, batches are delivered after recovery.

### Simulating a Long Outage

1. Make the backend unavailable for longer than the retry budget.
2. Send traces with a distinct run ID.
3. Observe exporter send failures and queues.
4. Note when retries stop or the queue fills.
5. Restore the backend.
6. Check which batches were retained vs. dropped or errored.
7. Reconcile Trace IDs and Span IDs.

Do not assume all exporters drop identically when budgets expire. Some return errors to the pipeline/client; some maintain independent queues; some keep retrying indefinitely if configured without limits. Read your component's exact semantics and verify via logs/metrics.

### Queue Saturation

Increase test rates carefully until the queue nears capacity. Observe:

- Queue size/capacity.
- Enqueue failures.
- Caller latency/backpressure.
- Memory usage.
- Exporter failures.
- Retry counts.
- Count of Trace IDs eventually searchable.

Do not expand queues indefinitely. Large queues only delay exhaustion while consuming RAM/disk; they do not fix backend bottlenecks.

## 17. Distinguishing Telemetry Retries from Business Request Retries

An application may retry HTTP requests when downstream fails. Each retry attempt can:

- Continue the same trace context and add a new attempt span.
- Start a new trace if context is lost or reinitialized.
- Produce multiple Trace IDs for one business action.
- Trigger duplicate business operations if the API is not idempotent.

Telemetry exporter retries serve a different goal: resending batches of already created spans. Consequently, one business action can span multiple traces, and one trace can contain multiple attempt spans.

When reconciling missing traces, note:

- Trace ID of each attempt.
- Parent-child relationships.
- Protected business request/correlation ID.
- Export retries vs. application retries.
- Idempotency keys if used by the business flow.

Do not treat business retry counts as exporter retry counts. Nor should you merge multiple Trace IDs into one trace simply because they share a request ID.

## 18. Choosing Policies to Keep Valuable Traces

Not every trace needs the same retention rate. You can combine:

- Low-rate head sampling for normal traffic.
- Parent-based propagation to keep services consistent.
- Tail sampling keeping error or high-latency traces.
- Filters dropping identified health checks or noise.
- Attribute/resource policies preserving critical workloads.
- Tiered retention by environment or data type if supported by storage.

However, low head sampling drops traces before the tail sampler ever sees them. If tail sampling must decide based on errors/latency, ensure upstream does not drop those traces beforehand. You can retain 100% within a selected scope/route or align head policies with tail policies.

### Prioritizing Policies by Risk

| Trace category | Suggested policy | Notes |
|---|---|---|
| Critical errors | Tail keep on status `ERROR` | Effective only if full traces arrive |
| Slow requests | Tail keep on latency | Decision window and capacity must suffice |
| Normal traffic | Ratio-based head sampling | Evaluate ratios across large volumes |
| Health checks | Filter on specific route/resource | Avoid overly broad conditions |
| Security/audit-sensitive flows | Controlled retention by service/attribute | Verify access controls and retention |
| Synthetic monitoring | Keep high rate or 100% in test scope | Use a dedicated service name |

Never place sensitive data into attributes solely to drive sampling rules. Use low-sensitivity resources/attributes and bound cardinality.

## 19. Root-Cause and Remediation Table

| Cause | Symptom | Fix |
|---|---|---|
| SDK head sampler drops traces | Absent at Collector, sampled flag off | Adjust sampler policy or raise ratio for critical services |
| `ParentBased` inherits unsampled | Child services export no spans | Check upstream propagation and sampler |
| Wrong remote sampling policy | Sudden drop in traces for one service | Check policy version/cache/service name |
| Tail sampler misses full traces | Partial traces or wrong decisions | Route by Trace ID and increase decision window/capacity |
| Overly broad OTTL filter | Processor dropped spans rise | Narrow conditions and add match/non-match tests |
| Filter placed before tail sampler | Error traces not retained | Reorder so tail sampler sees needed spans |
| Retry budget too short | Send failures then retries cease | Increase budget carefully or fix backend capacity |
| Queue too small | Enqueue failures/queue full | Re-size queue and enable proper backpressure |
| Process restart while RAM queue holds data | Pending batches lost | Use persistent queue if supported or Kafka buffer |
| ES/OS async writer | Client success despite bulk flush errors | Use sync when error propagation is needed |
| Early Kafka offset commit | Offsets advance yet storage misses traces | `message_marking.after`, `wait_for_result`, and retries |
| Poison pill / mapping rejection | One batch errors repeatedly | Fix mapping, drop per policy, or dead-letter |
| Search refresh delay | Backend has doc yet Query misses it | Wait for refresh and verify index/alias |
| Query reads wrong backend | Writer stores data, UI sees empty | Align storage references and endpoints |
| Retention expired | Old traces disappear | Inspect TTL/ILM and Kafka retention |

## 20. Investigation Report Template

Every incident should preserve evidence keyed by Trace ID and UTC timestamps:

~~~text
Incident ID:
Environment:
Jaeger version:
Collector distribution/version:
SDK language/version:
Storage backend/version:
Kafka enabled: yes/no

Trace ID:
Expected Span IDs:
Observed Span IDs:
Service names:
Time range UTC:

SDK sampler:
Parent sampled flag:
Remote sampling policy:
Collector filter rules:
Tail sampling policies:
Processor order:

Receiver accepted/refused:
Processor dropped:
Exporter sent/failed:
Exporter queue size/capacity:
Retry budget:
Retry attempts:
Kafka topic/partition/offset:
Consumer lag:
Storage write result:
Query result:

Classification:
- Not generated
- Sampled out
- Filtered
- Retry pending
- Retry exhausted
- Queue overflow
- Storage rejected
- Stored but not searchable
- Partial trace
- Unknown

Evidence links/log references:
Root cause:
Corrective action:
Validation after fix:
~~~

Do not fill in a root cause from a single metric alone. Every conclusion should cite at least one piece of direct evidence such as sampler decisions, filter conditions, exporter errors, queue overflow, storage item responses, or backend queries.

## 21. Operational Checklist

### Sampling and Filtering

- [ ] Identified the active sampler in every SDK.
- [ ] Checked sampled flags and parent-based propagation.
- [ ] Distinguished head sampling from tail sampling.
- [ ] Tail sampler receives complete spans per Trace ID.
- [ ] Checked decision windows, memory, and capacity.
- [ ] Filter rules have owners, scopes, and match/non-match tests.
- [ ] Filter/tail-sampling/batch ordering matches policy.
- [ ] Metrics exist for processor dropped spans.
- [ ] Rollback/disable mechanism exists when drops spike abnormally.

### Retries and Queues

- [ ] Recorded retry budgets at SDK and each Collector exporter.
- [ ] Understood `max_elapsed_time` for the running version.
- [ ] Queue sizes calculated against batch sizes and outage windows.
- [ ] Alerts configured for queue saturation and enqueue failures.
- [ ] Evaluated RAM/disk and persistent queues.
- [ ] Storage writer surfaces errors properly when backend writes fail.
- [ ] Kafka offsets commit only after successful processing if at-least-once is required.
- [ ] Poison pills have clear fail/drop/dead-letter policies.
- [ ] Tested short and long outages in lab.

### Trace Verification

- [ ] Trace ID/Span ID manifest prepared for tests.
- [ ] Cross-checked receiver accepted/refused.
- [ ] Cross-checked processor dropped.
- [ ] Cross-checked exporter sent/failed and queues.
- [ ] Checked Kafka topics/offsets/lag if applicable.
- [ ] Checked storage acknowledgements and item-level failures.
- [ ] Searched by Trace ID, not only service/time search.
- [ ] Checked span counts and parent-child relationships.
- [ ] Distinguished stored from searchable and retained.
- [ ] Root cause backed by evidence and validated after fixing.

## Conclusion

Missing traces can stem from sampling in the SDK, filtering in the Collector, or retries/queues on the export path. Sampling intentionally drops traces before export; filtering drops spans per rule; retry exhaustion and queue overflow can discard batches even after intake. Follow the Trace ID across every boundary, inspecting sampler decisions, processor dropped metrics, exporter queues/retries, Kafka offsets, and storage acknowledgements. Only after confirming the backend holds the data and Query reads the right target should you conclude traces were lost in storage. An identifier-driven workflow separates intended sampling behavior from pipeline failures and targets fixes at the exact failing layer.

## References

- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Trace API — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector Contrib — Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor)
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector — Exporter Helper](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/exporterhelper)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
