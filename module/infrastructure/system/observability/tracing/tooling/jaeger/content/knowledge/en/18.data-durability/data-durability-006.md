# Batching at the Exporter Queue When Waiting for Write Results

## Objectives and Context

Jaeger v2 receives spans over OTLP, processes them in the Collector pipeline, and writes them to storage via `jaeger_storage_exporter`. Under high traffic, each export request may contain only a handful of spans. If the exporter executes a storage write for every small request, the backend must process numerous tiny bulk/write requests, increasing overhead and reducing write efficiency.

Multiple concurrent requests can be coalesced into a single larger write directly inside the exporter queue. However, when the sender must be acknowledged only after storage returns an outcome, batching must preserve the mapping between each incoming request and the final write result. Jaeger v2 supports this with `queue.batch` combined with `queue.wait_for_result: true` on `jaeger_storage_exporter`.

This topic belongs to the **Data Durability** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. It focuses on understanding why a standard batch processor can mask write errors, how the exporter queue coalesces multiple requests into one storage write while returning results to each caller, how to choose batch sizes and timeouts, and what backend conditions are required so acknowledgements genuinely reflect storage outcomes.

## Two Batching Approaches with Different Acknowledgement Behavior

In Jaeger v2, distinguish between two ways of batching:

| Mechanism | Where batching happens | When does upstream get success? | Consequence when storage write fails |
|---|---|---|---|
| OpenTelemetry `batch` processor | Between receiver and exporter | Processor can return success right after handing the batch to a background goroutine | Downstream export errors do not return to the receiver; batches may log errors and be lost. |
| `jaeger_storage_exporter.queue.batch` with `wait_for_result: true` | Inside the exporter queue | Callers wait until the batch is written and receive the export outcome | Storage errors propagate back to every request participating in the batch. |

The standard batch processor is designed for asynchronous throughput optimization. It accepts data, batches it, and forwards it in the background. When a pipeline must accurately report storage write results, having the processor return success before the exporter finishes breaks the acknowledgement chain.

The exporter queue batcher solves a different requirement: multiple callers send requests concurrently to the exporter; the queue coalesces those requests, performs one storage write, and delivers the same success/error outcome back to each caller. You still achieve batching without the receiver acknowledging merely because data was queued.

## Processing Flow and Acknowledgement

```mermaid
flowchart TD
    A[OTLP receiver: request A] --> Q[Exporter queue]
    B[OTLP receiver: request B] --> Q
    C[OTLP receiver: request C] --> Q
    Q -->|Coalesce by min_size or flush_timeout| BA[Combined batch]
    BA --> W[jaeger_storage_exporter]
    W --> S[(Synchronous storage backend write)]
    S -->|Write outcome| W
    W -->|Same success/error| A
    W -->|Same success/error| B
    W -->|Same success/error| C
```

Suppose three requests A, B, and C arrive close together:

1. The exporter receives each request and places it into the queue.
2. `queue.batch` accumulates data until reaching `min_size` or `flush_timeout` expires.
3. The exporter dispatches the merged batch as a single storage write.
4. Storage returns success or error.
5. With `wait_for_result: true`, each caller contributing to the batch wakes up and receives the same write outcome.

Crucially, results are returned after the storage operation, not immediately upon enqueue. If the batch fails, all participating callers receive errors, allowing the receiver to apply its retry/backpressure behavior.

## Configuring an Exporter Queue That Waits for Results

Example Jaeger v2 configuration with Elasticsearch, using a byte-sized queue and coalescing requests into roughly 1–4 MiB batches:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: some_storage
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304

extensions:
  jaeger_storage:
    backends:
      some_storage:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

Values in this example:

- `wait_for_result: true`: callers wait for export/storage results.
- `sizer: bytes`: measures queue capacity by data size rather than request count.
- `queue_size: 104857600`: caps pending queued data at roughly 100 MiB according to the queue sizer.
- `num_consumers: 4`: allows up to four consumers to process batches from the queue concurrently.
- `batch.sizer: bytes`: measures batch size in bytes.
- `min_size: 1048576`: targets at least 1 MiB before dispatching when sufficient data arrives.
- `max_size: 4194304`: caps batches at 4 MiB; larger batches are split per the batcher's mechanism.
- `flush_timeout: 200ms`: under low traffic where min size is not reached, batches still flush after at most roughly this duration.
- `write_mode: sync`: backend returns results only after synchronous writes complete per storage semantics.

This is an illustrative configuration. Cross-check schemas for your exact Jaeger v2 release and storage backend. Never copy size values straight into production without measuring span sizes, ingestion rate, and backend bulk limits.

## Why Must the `batch` Processor Be Removed in Result-Waiting Pipelines?

The following configuration fails the goal of waiting for write outcomes:

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 8192

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

The batch processor hands batches off to a background goroutine and returns success upstream. If the exporter or storage fails later, errors can no longer propagate back to the original request's receiver. Even when `jaeger_storage_exporter.queue.wait_for_result` is enabled, a batch processor upstream of the exporter still acknowledges data prematurely.

Therefore, when a synchronous acknowledgement chain from receiver to storage is required:

- Do not place the `batch` processor in the traces pipeline.
- Configure batching inside `jaeger_storage_exporter.queue.batch`.
- Enable `queue.wait_for_result: true`.
- Ensure the storage backend returns errors on write failures instead of reporting early success.

If throughput is the sole goal and asynchronous handling is acceptable, the batch processor may fit. Do not simultaneously claim a pipeline waits on storage just because the exporter queue sets `wait_for_result`.

## Meaning of Batch and Queue Parameters

### `min_size`

`min_size` sets the minimum size the batcher aims for before sending. It must be positive if you actually want to coalesce multiple requests. Setting it to 0 can cause the batcher to flush each request immediately on arrival, losing coalescing benefits.

When choosing min size:

- Too low: tiny batches, frequent storage writes, little overhead reduction.
- Too high: data waits longer to fill batches, increasing latency and memory pressure.
- Low traffic: flushes typically occur via timeout before reaching min size.
- High traffic: batches reach min size faster.

### `max_size`

`max_size` limits maximum batch size. It prevents overly large storage requests from spiking memory, exceeding HTTP limits, or stalling backend processing. Choose max size based on actual payload sizes and storage writer limits.

With Elasticsearch/OpenSearch, `queue.batch.max_size` measures OTLP/protobuf data size, whereas `bulk_processing.max_bytes` applies to the encoded `_bulk` payload. The `_bulk` body is typically larger than the raw OTLP data. Keep `queue.batch.max_size` noticeably lower than `bulk_processing.max_bytes`; do not set both equal and assume every batch fits into a single bulk request.

Also ensure the final bulk size remains below Elasticsearch/OpenSearch `http.max_content_length`. If a batch is too large, the storage writer must split it into multiple bulk requests or the backend will reject the request.

### `flush_timeout`

`flush_timeout` bounds how long the batcher waits for additional data before sending the current batch. It is especially important under low traffic.

- Short timeout: lowers batching latency, though batches are often smaller.
- Long timeout: can build larger batches, but increases wait time before storage receives data.
- Timeout must be positive; do not set excessively long timeouts trying to force large batches when traffic is insufficient.

For instance, `200ms` caps the batching-induced wait at roughly 200 ms when batches do not hit min size. Total end-to-end duration still includes queue wait, storage write, retries, and network time.

### `sizer`

Queues and batches can be measured by requests, items, or bytes depending on version support. For traces, `items` usually corresponds to span count; `bytes` is well-suited when span sizes vary widely.

| Sizer | Advantages | Limitations |
|---|---|---|
| `requests` | Low measurement overhead, easy to cap pending request count | Tiny and huge requests count equally. |
| `items` | Caps by span count, intuitive for traces | Does not accurately reflect payload size when spans carry heavy attributes/events. |
| `bytes` | Tracks memory and payload limits more closely | Requires measuring serialized size, adding computation cost. |

When using `bytes`, use the same unit for both queue and batch to simplify capacity math. If the two sizers differ, calculate `queue_size`, `min_size`, and `max_size` separately according to each setting's unit.

### `queue_size` and `num_consumers`

`queue_size` caps how much data can wait in the queue. A full queue causes requests to be rejected or wait depending on `block_on_overflow` and receiver semantics. Increasing queue size only absorbs bursts longer; it does not make the backend process faster.

`num_consumers` sets how many workers pull batches for concurrent writes. Raising it can boost throughput when the backend has headroom, yet also increases concurrent writes, in-flight memory, and storage load. If the backend already has write rejections or high CPU/heap, adding consumers can worsen the incident.

## `wait_for_result` Does Not Mean an Unbounded Queue

`wait_for_result: true` governs acknowledgement, not capacity limits. The queue can still fill up. When full, `block_on_overflow` determines behavior:

- For direct OTLP ingestion, leaving overflow unblocked (default false) is generally appropriate: the receiver can return a retryable error to the client so the client backs off and retries.
- For a Kafka ingester, records were already read from a durable broker buffer; `block_on_overflow: true` can be appropriate to wait for queue space rather than immediately rejecting records and pausing partitions.

Do not enable `block_on_overflow` mechanically for every topology. Waiting for queue space extends request duration and creates upstream backpressure. Design according to the data source's retry/offset mechanism.

Nor should this queue be mistaken for an independent durable log. It is an in-exporter queuing/batching mechanism. Surviving Jaeger process restarts or prolonged outages requires evaluating source buffering/retries (SDK, agent, or Kafka), the storage backend, and supported persistence mechanisms in your exact topology. Never infer restart durability solely from `wait_for_result: true`.

## The Backend Must Return Honest Write Results

A pipeline can propagate errors back to the receiver only if the storage exporter receives errors from the backend. If the backend reports success before data is genuinely written, `wait_for_result` merely waits on a hollow acknowledgement.

### Elasticsearch and OpenSearch

For Elasticsearch/OpenSearch, Jaeger supports asynchronous and synchronous write modes. `async` mode buffers spans in a client-side bulk writer and returns success before the bulk flush runs; flush errors occurring later cannot reach the already-acknowledged caller. When waiting on write outcomes, set `write_mode: sync`.

For Elasticsearch acknowledgements to reflect per-request durability, indices must retain `index.translog.durability: request` per appropriate configuration. Changing durability to `async` lets the backend acknowledge before translog fsync per request semantics, weakening guarantees on node failures/crashes.

### Cassandra and ClickHouse

Under supported Jaeger storage models, Cassandra and ClickHouse perform synchronous writes and return errors when writes fail. Still verify cluster configuration, replication, consistency/durability, and how the backend acknowledges writes; never treat an API success as immunity against all infrastructure failures.

## Direct OTLP Ingestion Configuration

When applications send directly to Jaeger via OTLP, on storage write failure the OTLP receiver can return gRPC `Unavailable` or HTTP `503` so clients recognize and retry. Reference configuration:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]

exporters:
  jaeger_storage_exporter:
    trace_storage: some_storage
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
```

In direct ingestion, client SDKs/agents hold buffers and retry rejected requests. Consequently, exporter-side `retry_on_failure` should generally not be enabled arbitrarily: prolonged retries inside Jaeger hold client requests open longer while the client already runs its own retry logic. Align timeouts and retry budgets across client, proxy, and Jaeger.

Returning storage errors to the client prevents false successes. Yet client retry budgets remain finite; if an outage outlasts the SDK's buffer/retry window, data can still be lost on the client side. This is why end-to-end validation matters, not just exporter queue settings.

## Configuration When the Source Is a Kafka Ingester

Kafka provides a durable log as an intermediate buffer. To prevent committing offsets before storage finishes writing, coordinate receiver and exporter:

```yaml
receivers:
  kafka:
    brokers: [kafka:9092]
    topic: jaeger-spans
    group_id: jaeger-ingester
    message_marking:
      after: true
      on_error: false

service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]

exporters:
  jaeger_storage_exporter:
    trace_storage: some_storage
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
```

Meaning of the Kafka-specific parts:

- `message_marking.after: true`: receiver marks offsets only after the pipeline finishes processing records.
- `on_error: false`: on processing failure, records are not skipped; receiver holds progress so they can be reprocessed per its mechanism.
- `retry_on_failure.max_elapsed_time: 0`: exporter keeps retrying retryable errors indefinitely; monitor carefully so a permanent error does not stall batches too long.
- `block_on_overflow: true`: when the queue is full, the receiver waits for space instead of getting an immediate enqueue error.
- `wait_for_result: true`: the Kafka receiver receives success only after storage returns an outcome.

Without `message_marking.after: true`, Kafka can commit offsets before storage writes finish even while the exporter queue waits. Without exporter retries or proper error handling, partitions can pause/stall during storage failures. Consult Jaeger's Kafka ingester documentation to design properly for replicas, partitions, retries, and poison messages.

## Handling Poison Spans and Permanent Errors

Not all write errors are transient. Mapping conflicts or invalid documents, for instance, can be rejected on every retry. If the pipeline infinitely retries a poison span, other valid requests in the same batch can be held up.

With Elasticsearch/OpenSearch sync mode, decide how to handle backend-rejected spans:

- `poison_pill_handling: drop`: discard unwritable spans, emit logs/metrics for investigation, and let the batch complete.
- Dead-letter pipeline: route rejected spans to a separate sink for repair or evidence preservation.
- `fail`: return errors to callers; appropriate when zero span drops are permitted, though it can stall offsets or batches until intervention.

For direct OTLP, Jaeger recommends pairing sync writes with `drop` or a dead-letter pipeline so clients do not infinitely retry permanently rejected spans. For Kafka ingesters, use a dead-letter pipeline or an approved drop policy; if choosing fail, prepare a runbook for partitions stuck on poison records.

## How to Choose Batch Sizes

There is no universal optimal configuration. Start from measurements:

1. Measure spans/second and actual OTLP request sizes.
2. Measure average and P95/P99 serialized span/batch sizes.
3. Determine Elasticsearch/OpenSearch bulk limits or request limits of other storage backends.
4. Set `min_size` large enough to cut write overhead without inflating latency excessively.
5. Set `max_size` below backend limits with headroom for encoding overhead.
6. Set `flush_timeout` per your low-traffic latency budget.
7. Set `queue_size` according to bursts to absorb and available RAM.
8. Increase `num_consumers` incrementally while measuring write throughput, rejections, CPU, heap, and latency.

The 1–4 MiB example is only a starting point. If spans carry stack traces or heavy attributes, the same span count can weigh far more in bytes. Under low traffic, a high min size is rarely reached and batches will frequently flush on timeout.

### Estimating Queue Capacity

With a byte-sized queue, a rough buffer duration estimate is:

\[
BufferTimeSeconds \approx \frac{QueueCapacityBytes}{IncomingBytesPerSecond}
\]

For example, a 100 MiB queue at 10 MiB/s incoming provides roughly 10 seconds of ideal burst absorption assuming no draining. In practice, exporter consumers concurrently drain the queue to storage; actual outage survival depends on retries, batching, concurrency, and arrival rate.

Larger queues require more memory and can delay backpressure visibility. Do not size queues merely to mask a chronically slow backend; resolve storage bottlenecks and design proper upstream retries.

## Observing Queues and Write Outcomes

Monitor these signal groups depending on the metrics exposed by your exporter/Jaeger version:

| Signal | What to observe |
|---|---|
| Queue size and capacity | Is the queue steadily growing or frequently near full? |
| Enqueue failures | Are requests failing to enter the queue due to capacity or queue storage errors? |
| Exporter send failures | Are storage writes failing or retries climbing? |
| Export duration/latency | How long does a bulk write take and does it scale with batch size? |
| Batch size | Do batches usually flush on min size or timeout? |
| Storage rejections | Is the backend returning 429, mapping errors, timeouts, or disk errors? |
| Receiver errors | Is OTLP returning 503/Unavailable or are Kafka records retrying/pausing partitions? |

In OpenTelemetry Collector, common queue metrics include `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity`, and enqueue/send failure metrics. Exact names and stability depend on the Collector and exporter helper version bundled in Jaeger v2; verify the live internal telemetry endpoint before creating alerts.

Key indicators:

- Queue size grows while send rate stays flat: storage or exporter consumers cannot drain fast enough.
- Queue hits capacity and enqueue failures rise: address backpressure/capacity; requests may be refused before exporter retry logic runs.
- Send failures rise alongside backend 429s: write thread pools or indexing pressure are overloaded.
- Small batches continuously flushing on timeout: min size may be too high for traffic or multiple queues/consumers are fragmenting the stream.
- Storage write successes climb yet queries miss traces: check query backend, indices/retention, and backend mappings instead of just the queue.

## Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `batch` processor alongside `wait_for_result` on exporter | Processor acks early; storage errors never reach receiver | Remove batch processor and use `queue.batch`. |
| Having `queue` without `wait_for_result: true` | Exporter acks immediately on enqueue | Enable `wait_for_result` if waiting on storage results is required. |
| Using Elasticsearch/OpenSearch `write_mode: async` | Backend can report success before bulk flush | Use `write_mode: sync` when honest write results are needed. |
| `batch.min_size: 0` | Batches can flush per request without effective coalescing | Set a positive min size. |
| `batch.max_size` exceeds backend bulk limit | Storage must split or backend rejects requests | Measure encoded bulk size and leave headroom under max size. |
| `flush_timeout` too long | Inflates latency under low traffic | Set timeout per latency budget. |
| `queue_size` too small | Queue fills and enqueues fail frequently | Tune capacity after measuring memory and throughput. |
| `queue_size` too large | Raises memory usage and hides backpressure | Cap to fit bursts and available resources. |
| Raising `num_consumers` too aggressively | Spikes concurrent writes, heap, and backend pressure | Scale up gradually while monitoring rejections/latency. |
| Kafka `message_marking.after` left false | Offsets can commit before storage writes | Commit only after pipeline returns success. |
| Kafka queue overflow unblocked when waiting is required | Records refused before entering exporter queue | Consider `block_on_overflow: true` per Kafka ingester design. |
| Infinite retries on poison spans | Batches/partitions can stall indefinitely | Choose drop or dead-letter per data requirements. |

## End-to-End Verification Procedure

1. Send a test trace with a known trace ID over OTLP or from a Kafka source.
2. Confirm the receiver ingested the request/record.
3. Verify the traces pipeline has no asynchronous batch processor when verifying durability.
4. Verify the exporter queue enables `wait_for_result` with expected batch size/timeout.
5. Temporarily simulate a storage write error in a test environment using an approved fault-injection method.
6. With direct OTLP, confirm the client receives 503/Unavailable or a retryable error when storage fails.
7. With Kafka, confirm offsets do not advance on write failure and records reprocess per receiver/retry configuration.
8. Restore storage and confirm batches write successfully.
9. Query the trace by trace ID to verify data appears in the backend.
10. Inspect logs/metrics to confirm no unhandled enqueue or send failures remain.
11. Test a payload permanently rejected by storage to confirm poison policy (drop/dead-letter/fail) works as designed.

A successful OTLP send proves only that the receiver/pipeline returned success under configured semantics. Confirming storage requires querying the data back or inspecting corresponding write/flush evidence. When testing at-least-once via Kafka, verify both receiver offset marking and storage acknowledgement; one side alone is insufficient.

## Deployment Checklist

- [ ] Defined the goal: throughput, waiting on write outcomes, or at-least-once via Kafka.
- [ ] Traces pipeline contains no asynchronous `batch` processor when storage results are required.
- [ ] `jaeger_storage_exporter.queue.wait_for_result` is enabled.
- [ ] `queue.batch` has a positive `min_size` and appropriate `flush_timeout`.
- [ ] `max_size` sits below storage bulk/request limits with headroom.
- [ ] Queue sizer and batch sizer match actual request sizing.
- [ ] `queue_size` and `num_consumers` match bursts, RAM, and backend capacity.
- [ ] Elasticsearch/OpenSearch uses `write_mode: sync` when post-write acknowledgement is needed.
- [ ] Direct OTLP has client retry budgets and clear backpressure behavior.
- [ ] Kafka ingester marks offsets only after pipeline success and error handling does not skip records.
- [ ] Queue overflow behavior fits the receiver topology.
- [ ] Poison spans have an explicit drop/dead-letter/fail policy.
- [ ] Queues, enqueue failures, send failures, and storage latency are monitored.
- [ ] Tested storage errors, full queues, and post-write trace queries.

## Takeaways

When you need batching while still waiting for write outcomes, use `jaeger_storage_exporter.queue.batch` with `queue.wait_for_result: true`. The exporter coalesces concurrent requests into one storage write and returns the shared outcome to each caller. `batch.min_size` must be positive; `flush_timeout` bounds wait time during low traffic; `max_size` and `queue_size` must be sized according to sizer units and backend limits.

Never use a fire-and-forget `batch` processor in a pipeline that must propagate storage errors back to the receiver. Enabling `wait_for_result` alone is also insufficient if Elasticsearch/OpenSearch remains in `write_mode: async`, or if the source commits/acks before the pipeline completes. Durability is an end-to-end property: storage must report honest write outcomes, the exporter must wait for them, the receiver must acknowledge only after success, and sources need proper retries/buffers. Monitor queues, write failures, backpressure, and query traces back to verify.

## References

- [Jaeger v2 – Delivery Guarantees](https://www.jaegertracing.io/docs/2.22/deployment/delivery-guarantees/): roles of synchronous storage writes, exporter queue `wait_for_result`, batching, and receiver acknowledgement.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): at-least-once configuration for Kafka ingesters, `message_marking.after`, exporter queue batching, and sizing.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): Collector pipeline structure and `jaeger_storage_exporter` configuration.
- [OpenTelemetry Collector – Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor): size/timeout batching and processor pipeline placement.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, persistent buffering, and exporter monitoring metrics.
- [Jaeger – Synchronous Elasticsearch Writes RFC](https://github.com/jaegertracing/jaeger/blob/main/docs/rfc/0007-synchronous-elasticsearch-writes.md): rationale for sync writes and blocking coalescing batcher to preserve acknowledgements.
