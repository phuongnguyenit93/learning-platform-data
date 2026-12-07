# The `batch` Processor and the Trade-Off Between Batch Size and Latency

OpenTelemetry Collector typically receives telemetry from many Java/Spring Boot applications and forwards it to one or more backends. Sending every span, metric data point, or log record immediately upon receipt can force the system to handle a very large number of small requests. The `batch` processor groups items into batches before forwarding, reducing request overhead and making better use of both the network and exporters.

Batching always involves trade-offs. Larger batches generally reduce the number of sends and improve throughput, but can force data to wait longer, increase memory usage, and create large payloads. Smaller batches generally reduce wait times, but increase export frequency and overhead. `timeout`, `send_batch_size`, and `send_batch_max_size` are the three main parameters for tuning that balance.

## 1. What Does the Batch Processor Do?

The `batch` processor receives telemetry from a receiver or preceding processor, temporarily holds items in memory, and sends them as a batch to the next processor or exporter. A batch can be sent when it reaches a count threshold or when the wait timer expires.

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Memory limiter]
    B --> C[Transform / filter]
    C --> D[Batch processor]
    D --> E[Exporter]
    E --> F[Backend]
```

The Collector supports batching for all three signals:

- **Traces:** groups received spans.
- **Metrics:** groups received metric data points.
- **Logs:** groups received log records.

The batch processor does not create additional spans, recompute metric aggregations, or deduplicate items. It packages received data into batches for forwarding. For metrics, aggregations such as Sum or Histogram have usually already been performed in the SDK before the Collector receives the data; the batch processor simply groups the metric data points for transport.

## 2. Three Key Parameters

### `send_batch_size`: Send Trigger Threshold

`send_batch_size` specifies the number of items in a batch that triggers sending. Once the batch reaches the threshold, the processor can flush the current batch.

This is a trigger threshold, not a hard limit. A batch can exceed this value if data arrives in a burst or sending conditions prevent splitting by another limit.

### `send_batch_max_size`: Hard Batch Limit

`send_batch_max_size` limits the maximum number of items in a sent batch. When configured, the processor splits batches so they do not exceed this limit. The value must be greater than or equal to `send_batch_size`.

If you only set `send_batch_size`, do not assume a batch can never exceed that number. When a backend or gateway has payload limits, configure `send_batch_max_size` and inspect actual payload sizes.

### `timeout`: Wait Time Before Flushing

`timeout` is how long the processor waits before sending a batch that has not yet reached the threshold. This parameter is especially important for low or uneven traffic. If only a few spans arrive over a long interval, timeout prevents them from waiting indefinitely to reach `send_batch_size`.

| Parameter | Role | Primary impact |
|---|---|---|
| `send_batch_size` | Item count threshold to trigger sending | Affects batch fullness and number of exports |
| `send_batch_max_size` | Maximum items per batch | Caps batch size by item count |
| `timeout` | Wait time before sending an under-threshold batch | Bounds wait latency introduced by batching |

These values count telemetry items, not bytes. Payload size in bytes also depends on the number of attributes, events, links, log body sizes, Resource, and OTLP encoding.

## 3. Basic Configuration

A simple configuration can share a `batch` processor across all three signals:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This is an illustrative configuration, not an optimal set of values for every system. `insecure: true` is only appropriate in controlled test environments; production requires TLS and authentication as required by the backend. A batch processor referenced in multiple pipelines can be used for multiple signals, though each signal has its own load and latency requirements. When different tuning is needed, declare separately named instances.

## 4. How Does Batch Size Affect Throughput?

Each export incurs fixed overhead: creating the request, serializing data, handling the network protocol, authenticating, and processing on the receiver side. Sending items individually repeats this overhead many times. Grouping many items into one request amortizes that overhead across many spans, metric points, or log records.

For example, if an application produces 5,000 spans per second:

- An average batch of 50 spans requires roughly 100 sends per second.
- An average batch of 500 spans requires roughly 10 sends per second.

This is only an illustrative calculation assuming full batches and a steady stream. In practice, timeout, multiple exporters, multiple pipelines, item size, and concurrency affect the number of sends.

Large batches can increase throughput when the exporter/backend handles large requests efficiently. However, if batches become too large, payloads can exceed gRPC/HTTP, gateway, or backend limits; serialization and single-request processing time also increase. Therefore, increasing batch size does not always increase throughput.

## 5. How Does Batch Size Affect Latency?

Each item may have to wait for other items so the batch reaches the threshold. Under high traffic, batches usually fill quickly. Under low traffic, a batch may have to wait until timeout.

Suppose `send_batch_size` is 500:

- At 1,000 items/second, a batch can reach the threshold in about half a second if traffic is steady.
- At 50 items/second, a batch takes about 10 seconds to accumulate 500 items; a shorter timeout sends a partially filled batch.

A simple estimate of batch fill time is:

\[
T_{fill} \approx \frac{N}{\lambda}
\]

Where `N` is the item count threshold and `λ` is the arrival rate per second. This is only an average estimate; bursts, multiple partitions, multiple instances, and timeout change the actual time.

Batch latency is not the entire end-to-end latency. Total time from application to backend also includes the batch processor in the application SDK, network, exporter queue/retry, Collector processors, Collector exporter, and backend ingestion. Distinguish SDK batching from the Collector's batch processor when measuring latency.

## 6. Role of `timeout`

`timeout` sets a limit on how long an unfilled batch is held before flushing. A smaller timeout reduces how long telemetry waits, especially at low traffic. A larger timeout gives batches a better chance to fill, reducing export frequency but increasing observation latency.

| Workload type | Timeout tuning direction | Reason |
|---|---|---|
| Interactive requests requiring fast trace visibility | Lower | Reduces how long spans wait after a request finishes |
| High, steady-traffic services | Can be raised moderately | Batches usually fill fast; timeout is rarely the deciding factor |
| Batch-style workers or low traffic | Keep short enough | Avoids holding data for long when batch size is not reached |
| Log pipelines needing low alert latency | Lower | New logs reach the backend sooner |
| Metrics with their own collection interval | Align with collection interval | Avoids adding unnecessary wait after collection |

Do not set timeout to 0 or an extremely small value just to be "real-time" without measuring the cost. Batches with almost no chance to group data can sharply increase export count. If very low latency is needed, evaluate both application SDK batching and backend configuration rather than changing the Collector alone.

## 7. `send_batch_size` Is Not a Hard Limit

A common misconception is thinking `send_batch_size: 500` guarantees every export request contains at most 500 spans. That parameter is only a send trigger threshold. To impose a hard cap by item count, configure `send_batch_max_size`.

For example:

```yaml
processors:
  batch:
    send_batch_size: 500
    send_batch_max_size: 800
    timeout: 1s
```

In this configuration, batching is triggered upon reaching 500 items; each batch is capped at 800 items. When pending data exceeds the limit, the processor splits it into batches not exceeding the maximum threshold.

`send_batch_max_size` is still not a byte limit. If a span carries hundreds of attributes, events, and links, its payload can be much larger than many ordinary spans. Combine item-size limits, attribute cardinality, transport payload limits, and backend limits.

## 8. Choosing Batch Size by Signal

Traces, metrics, and logs often have different profiles. A single shared value may not be optimal for all three.

| Signal | Data characteristics | Concerns when sizing batches |
|---|---|---|
| Traces | Spans with attributes, events, links; size varies per request | Trace latency, large payloads, and span rate |
| Metrics | Data points with Resource/attributes, pre-aggregated by SDK | Data point count, collection interval, and temporality |
| Logs | Body and attributes vary widely in size | Log rate, alert latency, payload, and sensitive data |

You can declare separate processors:

```yaml
processors:
  batch/traces:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s
  batch/metrics:
    send_batch_size: 256
    send_batch_max_size: 512
    timeout: 5s
  batch/logs:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 500ms

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch/traces]
      exporters: [otlp/traces_backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch/metrics]
      exporters: [otlp/metrics_backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch/logs]
      exporters: [otlp/logs_backend]
```

This example only shows how to split the configuration; receivers, `memory_limiter`, and exporters must be fully declared at the top level in a deployable configuration. Values must be tuned under actual load rather than copied verbatim to production.

## 9. Batching and Collector Memory

The batch processor holds unsent data in memory. Larger batch sizes, more pipelines, and more metadata groups can increase the amount of data held concurrently. When a backend is slow, the exporter may not consume batches as fast as receivers ingest data; memory pressure continues to rise.

A common operational rule is placing `memory_limiter` early in the pipeline, before processors that can hold or transform substantial data:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Memory limits in the example must match the container memory limit and the capacity remaining for runtime, queues, exporters, and other components. `memory_limiter` can refuse data when thresholds are exceeded to protect the Collector; it does not automatically persist refused data.

The batch processor is not a persistent queue. If the Collector process stops abruptly, data remaining in unexported batches can be lost. If durability across restarts is required, evaluate the exporter's durable sending queue or an appropriate buffering architecture, while also assessing duplicate/retry semantics.

## 10. Relationship with Exporter Sending Queue and Retry

The batch processor and the exporter's sending queue solve two different tasks:

- The batch processor groups telemetry items into batches before forwarding.
- The sending queue holds requests/batches waiting for the exporter to send to the backend and can support retries or durable storage depending on configuration.

```mermaid
flowchart LR
    A[Receiver] --> B[Batch processor]
    B --> C[Exporter helper / sending queue]
    C --> D[Backend]
    D -->|Success| E[Queue acknowledges]
    D -->|Temporary error| C
```

If the batch processor creates batches too large for the exporter's sending capacity, the queue may hold large requests and consume memory. If batches are too small, the queue holds more requests and increases overhead. Tune batch size together with queue capacity, retries, timeouts, and backend throughput.

Retries are not always safe in an "at-most-once" sense. When a connection drops after the backend has received data but before the client receives the response, retries can create duplicates depending on backend semantics. The batch processor does not solve idempotency or deduplication.

## 11. Batch Processor and Ordering with Other Processors

Processor order in a pipeline matters. `memory_limiter` usually goes first to protect the Collector. Processors that filter, normalize, or enrich data should run before batch if they need to process unbatched data. Batch is typically placed near the end before the exporter.

For traces, if `tail_sampling` is used, that processor needs to receive trace data to group spans by trace ID and make decisions; `batch` should sit after tail sampling to avoid altering how tail sampling observes data. For attributes/redaction/filter, place them according to policy goals and ensure sensitive data is removed before leaving the Collector.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 512
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
```

This is an illustrative ordering example; in a real configuration, declare all components fully and verify each processor supports the signal. Do not place batch before a processor that needs to decide across related spans if batching alters the context that processor needs.

## 12. Batching by Metadata

The batch processor can split data into batches by client metadata when `metadata_keys` is configured. This is useful when keeping data from different tenants or client groups separate in each batch, for instance so an exporter/gateway can apply appropriate routing or headers.

Example:

```yaml
processors:
  batch/by_tenant:
    metadata_keys:
      - tenant-id
    metadata_cardinality_limit: 100
    send_batch_size: 256
    send_batch_max_size: 512
    timeout: 1s
```

Metadata used for grouping must be passed through a client metadata mechanism supported by the receiver; it is not automatically pulled from arbitrary Resource attributes or span attributes with the same name. Verify that applications/gateways send metadata properly and the receiver forwards metadata to the processor.

Each metadata combination can create a separate batching group. If the number of tenants or metadata values is unbounded, the number of groups and batch memory can grow sharply. `metadata_cardinality_limit` bounds the number of metadata combinations handled by the processor; behavior upon exceeding the limit depends on configuration/version and must be verified. Do not use metadata with random values or request IDs for batch grouping.

Metadata-based batching does not replace authorization. Do not trust client-declared tenant values unless authenticated at the gateway or ingestion layer.

## 13. Low Volume, High Volume, and Bursts

### Low Volume

When few items arrive, batches rarely reach `send_batch_size`. `timeout` determines how long data is held before flushing. If timeout is too long, traces or logs may appear late even after the application has finished the request.

### High Volume

When many items arrive continuously, batches reach the threshold quickly. Increasing `send_batch_size` can reduce export requests, but monitor payload, serialization time, transport limits, and ingestion capacity.

### Burst Traffic

When data arrives in waves, the Collector can receive many items in a short window followed by almost no data. Batch size and timeout need to balance absorbing bursts with post-burst wait time. Exporter queues, the memory limiter, and backend capacity determine whether the system keeps up.

| Profile | Primary risk | Initial tuning direction |
|---|---|---|
| Low volume | Batches do not fill, data waits | Lower timeout; no need to increase size |
| Steady high volume | Too many small export requests | Increase thresholds carefully and measure payloads |
| Burst | Sudden memory/queue growth | Keep max size, monitor memory and queue, check backend capacity |
| High log volume | Large payloads and sensitive data | Inspect body/attributes, redact before export, and cap batch size |
| Traces with many events/links | Individual spans are large | Control instrumentation payload; item count does not limit bytes |

## 14. Observing Batching Effectiveness

Do not tune based on a single batch size number alone. Observe:

- Received item rate per signal.
- Average and percentile item counts of sent batches.
- Time from receiver receipt to exporter send.
- Export request rate and payload size.
- Export latency, timeouts, retries, and backend errors.
- Exporter queue occupancy/capacity if available.
- Heap/RSS memory and how often the memory limiter refuses data.
- Number of items dropped in processors, queues, or exporters.
- Trace/log visibility delay relative to business operation completion.

Internal metric names and representations vary by Collector version and distribution. Inspect the internal telemetry your Collector actually exposes rather than relying on fixed metric names from online examples.

A useful experiment is running the same workload with three configurations: small batch/short timeout, medium batch/moderate timeout, and large batch/long timeout. Compare throughput, export request rate, p95 wait time, payload size, memory, and dropped data. Choose the configuration that meets both latency objectives and resource limits.

## 15. Parameter Estimation and Selection Example

Suppose a Collector receives an average of 2,000 spans/second from Java applications. The goal is to reduce export requests while still surfacing traces shortly after spans end.

A test configuration could start as follows:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  batch/traces:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 500ms

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch/traces]
      exporters: [otlp/traces_backend]
```

At an average rate of 2,000 spans/second, the 512 threshold can be reached in roughly 256 ms if data is steady and handled in one batch group. A 500 ms timeout flushes partially filled batches when traffic drops. However, multiple receiver connections, pipeline concurrency, payload sizes, and exporter throughput make real results differ from estimates. This configuration is only a starting point for load testing.

If the backend limits payloads by bytes, measure actual OTLP sizes and adjust `send_batch_max_size`, limit attributes/events, and configure transport message limits. If batches reach thresholds quickly yet export latency remains high, the bottleneck may be the network/backend rather than the batch processor.

## 16. Common Errors

| Symptom | Possible cause | Remediation |
|---|---|---|
| Traces/logs appear slowly during low traffic | Long timeout or hard-to-reach batch size | Lower timeout and measure end-to-end latency |
| Too many export requests | Low batch size or overly short timeout | Raise thresholds carefully and measure overhead |
| Payload exceeds limit | Overly large batches or large individual items | Set max size, limit payloads, and check byte size |
| Collector uses excessive memory | Large batches, many metadata groups, or slow exporter | Reduce batch/metadata cardinality, monitor queues, and set memory limiter |
| `send_batch_size` does not cap batches as expected | Confusing trigger threshold with hard cap | Configure `send_batch_max_size` |
| Metrics are batched yet dashboards update slowly | SDK reader, backend ingestion, or query interval adds delay | Measure each stage; do not just lower Collector timeout |
| Data lost on Collector restart | Batches held in memory or non-durable exporter queue | Evaluate persistent sending queue and shutdown grace period |
| Tenants mixed in batches | Metadata not propagated or wrong key configured | Check receiver metadata and `metadata_keys` |
| Batch/group count spikes | High metadata cardinality | Cap cardinality and only use normalized metadata |
| Backend remains slow despite large batches | Bottleneck in network, exporter, or ingestion | Check export latency, retries, and backend capacity |

## 17. Goal-Driven Tuning Process

Rather than picking a single batch size from an example, follow a controlled process:

1. Measure baseline: telemetry rate, payload, export latency, memory, and dropped data.
2. Define goals: prioritize latency, throughput, or payload limits.
3. Choose an initial `send_batch_size` based on item rate and request cost.
4. Set `send_batch_max_size` if a hard cap by item count is needed.
5. Choose `timeout` to bound wait time when batches are not full.
6. Add `memory_limiter` and evaluate exporter sending queue/backpressure.
7. Tune traces, metrics, and logs separately if workloads differ.
8. Run low load, steady load, and bursts; compare p50/p95 latency and throughput.
9. Check batch payload in bytes, not just item count.
10. Test retries, Collector restarts, and data loss behavior.
11. Roll out via canary and monitor dropped telemetry before expanding.

Do not change batch size, timeout, queue capacity, and exporter timeout simultaneously in one test if you need to isolate causes. Changing one group of parameters at a time shows which factor drove an improvement or regression.

## 18. Production Checklist

- [ ] Latency and throughput targets are defined per signal.
- [ ] `send_batch_size` is understood as a trigger threshold, not a hard cap.
- [ ] `send_batch_max_size` is set when a hard item-count limit is required.
- [ ] `timeout` fits low traffic and latency requirements.
- [ ] Byte-level payloads are measured and verified against receiver/backend limits.
- [ ] Batch processor is placed after processors that must inspect/modify data prior to batching.
- [ ] `memory_limiter` is placed early and sized to Collector memory limits.
- [ ] Exporter queue/retry is distinguished from the batch processor.
- [ ] Metadata batching has bounded cardinality and authenticated metadata.
- [ ] Traces, metrics, and logs are tuned to their own workloads when needed.
- [ ] Export latency, queue pressure, memory, and dropped data are monitored.
- [ ] Restart/shutdown behavior and buffered data handling have been tested.
- [ ] Load tests cover low volume, steady load, and bursts.
- [ ] Canary rollout and configuration rollback are in place.

## 19. Design Principles

The batch processor reduces overhead by grouping multiple spans, metric data points, or log records into one export call. `send_batch_size` is the send trigger threshold; `send_batch_max_size` is the hard item-count limit; `timeout` bounds how long an unfilled batch is held before flushing. Larger batches generally improve transport efficiency at the cost of higher latency, memory, and payload size; smaller batches reduce wait times at the cost of more export requests.

Choose parameters based on telemetry rate, item size, latency requirements, backend limits, and memory budget. Place batch after required filtering/transformation steps, pair `memory_limiter` and exporter queues in their proper roles, separate configurations by signal when workloads differ, and verify through load tests under low, high, and burst traffic. Measurement-driven tuning enables the Collector to forward telemetry from Java/Spring Boot applications efficiently without holding data too long or creating unnecessary export load.
