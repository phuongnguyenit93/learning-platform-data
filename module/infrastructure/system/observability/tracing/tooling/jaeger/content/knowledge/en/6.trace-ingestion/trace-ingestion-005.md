# Configuring Timeouts, Compression, Batch Sizes, and Request Limits

## Objectives

Jaeger v2 receives traces through the OpenTelemetry Collector's OTLP receiver, processes spans in the traces pipeline, and writes them to the storage backend. As traffic grows, requests can become large, exporters can time out, receivers can reject oversized payloads, and queues can fill faster than storage can write. Configuring timeouts, compression, batching, and request limits brings these failure modes under control.

These parameters span multiple layers:

- **OpenTelemetry SDK:** queues spans, groups spans into batches, and caps total export duration.
- **Jaeger OTLP receiver:** caps message/request sizes and manages gRPC or HTTP connections.
- **Collector processors:** enforce memory limits and perform batching if the pipeline includes a batch processor.
- **Jaeger storage exporter:** can use queuing and byte-based batching before writing to storage.
- **Storage backend:** enforces its own bulk request size limits, write timeouts, and throughput capacity.

No single `timeout` or `batch_size` parameter governs the entire path. Identify which layer imposes the constraint before altering configuration.

After this lesson, you will be able to:

- Distinguish SDK exporter timeouts, BatchSpanProcessor timeouts, gRPC keepalive settings, and batch flush delays.
- Enable gzip and understand how compression affects bandwidth, CPU, and payload limits.
- Configure OTLP/gRPC message limits and OTLP/HTTP request body limits.
- Choose queue and batch sizes suited to traffic volume and storage capabilities.
- Understand backpressure, retries, and the difference between enqueue acknowledgment and durable write acknowledgment.
- Troubleshoot oversized requests, timeouts, full queues, and dropped spans.

## Path of a Trace Batch

```mermaid
flowchart LR
    A[Application creates spans] --> B[SDK queue]
    B --> C[SDK BatchSpanProcessor]
    C -->|OTLP gRPC or HTTP| D[Jaeger OTLP receiver]
    D --> E[Memory limiter / processors]
    E --> F[Jaeger storage exporter queue]
    F --> G[Storage backend]
```

A span is typically placed into an SDK queue before export. The BatchSpanProcessor groups multiple spans into a single export request. The request travels over OTLP to the receiver. After decoding, data flows through processors to the storage exporter. If the exporter uses a queue, it may acknowledge requests before storage finishes writing. Therefore, distinguish between:

- **SDK batch:** the number of spans sent in a single OTLP export request.
- **Collector batch processor:** regroups received spans into new batches inside the Collector.
- **Jaeger storage exporter batch:** merges requests by byte size before writing to storage.
- **Queue:** the item count or total byte volume allowed to wait for processing at a stage.

Batches across these layers can be tuned independently. A large SDK batch might be split into smaller units inside the Collector; many small requests might be coalesced in the storage exporter. Monitor actual sizes at each layer rather than comparing span counts alone.

## Timeouts: Understanding Each Type

### OTLP Exporter Timeout

The application-side OTLP exporter bounds the duration of a single batch export. Per the OpenTelemetry specification, `OTEL_EXPORTER_OTLP_TIMEOUT` defaults to 10 seconds; this covers the total time allotted to a batch export, including request attempts and retry backoff waits. You can override this specifically for traces with `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT`.

Example:

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_TIMEOUT=10000
```

Values in this environment variable are in milliseconds. If your SDK configures options programmatically in code, check how the SDK prioritizes code settings versus environment variables.

### BatchSpanProcessor Timeout

The BatchSpanProcessor maintains its own export deadline and delay before flushing the next batch. Per standard OpenTelemetry environment variables:

| Variable | Spec Default | Meaning |
|---|---:|---|
| `OTEL_BSP_SCHEDULE_DELAY` | 5,000 ms | Delay before emitting the next scheduled batch |
| `OTEL_BSP_EXPORT_TIMEOUT` | 30,000 ms | Maximum time allowed for a processor export operation |
| `OTEL_BSP_MAX_QUEUE_SIZE` | 2,048 spans | Maximum spans buffered in the processor queue |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | 512 spans | Maximum spans included in one export batch |

These are specification defaults; individual SDKs may vary or expose extra options. `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` must be less than or equal to `OTEL_BSP_MAX_QUEUE_SIZE`. When the queue fills, the SDK typically drops new spans rather than blocking indefinitely; monitor dropped spans and exporter logs.

Example raising the queue while keeping batch sizes moderate:

```bash
export OTEL_BSP_SCHEDULE_DELAY=2000
export OTEL_BSP_EXPORT_TIMEOUT=30000
export OTEL_BSP_MAX_QUEUE_SIZE=4096
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
```

Increasing queue size absorbs brief traffic spikes, but does not cure persistently slow storage. Larger queues also increase the memory holding unsent spans.

### gRPC Keepalive Is Not a Request Processing Timeout

The OTLP/gRPC receiver accepts keepalive server parameters such as `time`, `timeout`, `max_connection_idle`, `max_connection_age`, and `max_connection_age_grace`. These govern connection lifecycle and client liveness checks. They do not set a deadline for writing a trace batch to storage.

Example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        keepalive:
          server_parameters:
            max_connection_idle: 5m
            max_connection_age: 30m
            max_connection_age_grace: 5s
            time: 2h
            timeout: 20s
```

Adjust keepalive only when required by load balancers, proxies, or connection policies. Mismatched settings between client and server can cause frequent connection drops or ping rejections ("too many pings"). Before raising timeouts, check client deadlines, network idle timeouts, and gRPC logs.

### Batch Flush Timeout

`timeout` in the Collector batch processor and `flush_timeout` in the Jaeger storage exporter batch mean something else: they specify how long to wait for more data before flushing a batch. This controls batch accumulation latency, not the maximum allowed storage write time.

If `flush_timeout` is too long, low-volume traffic waits unnecessarily before being persisted. If too short, small batches fire frequently and raise overhead. Pick a value that balances acceptable latency with actual batch sizes.

## OTLP Compression

Compression reduces bytes transmitted over the wire, especially when traces contain repetitive attributes or large payloads. However, compression consumes CPU on both the client and receiver, so it does not always reduce total export duration.

The OTLP exporter specification standardizes `gzip` as the supported compression method. Enable gzip in the SDK via:

```bash
export OTEL_EXPORTER_OTLP_COMPRESSION=gzip
```

Or enable it solely for traces:

```bash
export OTEL_EXPORTER_OTLP_TRACES_COMPRESSION=gzip
```

Over OTLP/HTTP, the exporter sets `Content-Encoding: gzip`; the receiver decompresses the payload before passing data into the pipeline. Over OTLP/gRPC, compression is negotiated via gRPC mechanisms. Ensure both SDK and receiver support the selected method; gzip offers the widest compatibility.

Compression does not bypass request size limits. An HTTP receiver can enforce limits on both received wire bytes and the decompressed payload size. This prevents a tiny compressed payload from expanding into an oversized in-memory structure. Never raise body size limits solely because gzip is enabled without measuring the uncompressed payload size.

To evaluate the trade-off, test the same trace workload with gzip enabled versus disabled. Record wire bytes, application CPU, receiver CPU, export latency, and error rates. If network bandwidth is the bottleneck, gzip usually helps; if CPU is already saturated and network capacity is plentiful, compression can lower throughput.

## Request Size Limits on the OTLP Receiver

### OTLP/gRPC

OTLP/gRPC transmits an Export request inside a single gRPC message. The receiver can cap maximum message size using `max_recv_msg_size_mib`. Example setting a 16 MiB limit:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
```

This limit applies to each message accepted by the gRPC server. If an SDK batch exceeds this limit, the receiver rejects the request; clients typically observe `RESOURCE_EXHAUSTED` errors or message-too-large errors. Raising this limit must be paired with memory limits and concurrency estimates.

### OTLP/HTTP

The OTLP/HTTP receiver can cap the request body size using `max_request_body_size` in bytes. Example setting 20 MiB:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
        max_request_body_size: 20971520
```

In current OpenTelemetry Collector versions, the default for this field is 20 MiB. The receiver applies the limit to both received bytes and the decompressed body for compressed requests. When exceeded, clients typically receive HTTP `413 Payload Too Large`.

Exact fields and defaults depend on the OTLP receiver version bundled in the Jaeger binary. Consult the schema and documentation for the specific Jaeger version in use before applying newer fields.

### Aligning Client Batch Sizes with Receiver Limits

A batch of 512 spans can be tiny or massive depending on the count and length of attributes, events, and links. Consequently, you cannot infer request byte size from span count alone. When an SDK sends a batch exceeding the receiver limit, raising `max_recv_msg_size_mib` or `max_request_body_size` can resolve the error, though shrinking the client batch size is often preferable if payloads are unnecessarily large.

Do not set receiver limits excessively high just to accept every possible request. Multiple concurrent clients sending large requests can spike memory footprint dramatically. Estimate memory needs using concurrent request counts, uncompressed sizes, processor copies, and exporter queues.

## Collector Batching and Queues

### Standard Batch Processor

The OpenTelemetry Collector's batch processor groups incoming spans into batches before passing them to the exporter. Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024
```

`send_batch_size` is the threshold that triggers emitting a batch; it is not a hard cap. `send_batch_max_size` enforces the upper bound on spans per batch. `timeout` forces a flush when volume is too low to hit the size threshold. Place the memory limiter ahead of the batch processor to enforce memory bounds early in the pipeline.

The batch processor is useful for combining spans across multiple requests prior to writing. However, it affects write acknowledgment semantics. In direct OTLP ingestion setups requiring storage write errors to propagate back to the client upon failure, do not combine the batch processor with `queue.wait_for_result: true` on the Jaeger storage exporter. When waiting on write results with the Jaeger exporter, rely on the exporter queue's built-in batching as described below.

### Jaeger Storage Exporter Queue and Batching

`jaeger_storage_exporter` can use a queue to smooth traffic bursts and batch requests before writing to storage. The queue supports sizing by item count or by bytes. For trace payloads, byte-based sizing keeps limits closely aligned with actual memory and I/O volume.

Example configuration with write-result waiting and byte-based batching:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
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

In this example:

- `wait_for_result: true` holds the request until the storage write finishes instead of acknowledging immediately upon enqueue.
- `sizer: bytes` sizes the queue by bytes.
- `num_consumers` sets the number of worker goroutines pulling batches from the queue to write.
- `queue_size` sets queue capacity in bytes when using the byte sizer.
- `batch.min_size` is the target minimum batch size before flushing.
- `batch.max_size` caps the maximum assembled batch size.
- `batch.flush_timeout` bounds how long to wait for additional data during low traffic.

These example values are illustrative. Tune `max_size` to fit the backend's bulk request limits, actual span sizes, and available queue memory. Larger batches improve write efficiency, but increase memory usage, latency, and the risk of a batch failing for exceeding backend size limits.

Jaeger v2 warns that queues without `wait_for_result: true` may acknowledge spans as soon as they are enqueued, before storage finishes writing them. If storage fails or the process terminates, data acknowledged at the queue may not yet be durable. For direct ingestion requiring write error feedback to the SDK, design queues, retries, and pipelines according to Jaeger's durability guidelines; do not simply enable queuing expecting zero-loss guarantees.

## Retries and Backpressure

When the receiver or storage falls behind, the system must propagate backpressure to the sender. OTLP exporters can retry transient failures using exponential backoff with jitter, bounded by the overall export timeout. Once that timeout expires, the exporter returns an error and the SDK may retain batches in its queue until the queue fills or the retry budget runs out.

For direct OTLP ingestion, Jaeger can propagate storage write errors back to the receiver so the client knows the batch was not persisted. In this mode, client retries own retry responsibility; avoid adding long retries on the Jaeger storage exporter if doing so keeps client requests hanging excessively long. Specific settings must follow Jaeger's Data Durability guidance and the storage backend type.

When a queue fills, enqueuing is either rejected or blocked depending on configuration. Larger queues only absorb brief spikes. When average ingestion rate continuously exceeds storage write throughput, any queue will eventually fill regardless of size. At that point, reduce telemetry volume, scale storage capacity, adjust worker concurrency, or introduce a durable message broker into the pipeline.

## End-to-End Configuration and Client Example

The example below focuses on receiver limits and storage exporter queuing. It assumes a trace backend named `primary` is declared in the `jaeger_storage` extension. Because the configuration uses an exporter queue that waits for write results, the traces pipeline omits the standalone batch processor.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
        keepalive:
          server_parameters:
            max_connection_idle: 5m
            max_connection_age: 30m
            max_connection_age_grace: 5s
            time: 2h
            timeout: 20s
      http:
        endpoint: 0.0.0.0:4318
        max_request_body_size: 20971520

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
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

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [jaeger_storage_exporter]
```

Configuring the application to send OTLP/HTTP with gzip and a 10-second deadline:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_COMPRESSION=gzip
export OTEL_EXPORTER_OTLP_TIMEOUT=10000
export OTEL_BSP_SCHEDULE_DELAY=2000
export OTEL_BSP_EXPORT_TIMEOUT=30000
export OTEL_BSP_MAX_QUEUE_SIZE=2048
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
```

This example illustrates how layers coordinate, not a universal production template for all workloads. Limits like 16 MiB gRPC, 20 MiB HTTP, and a 100 MiB queue must be adjusted to actual payload sizes, concurrent requests, memory limits, and backend capacity. When the application runs outside the Docker network, replace the `jaeger` hostname with an endpoint resolvable from that environment.

## Controlled Tuning Workflow

1. **Measure baseline:** record spans/sec, p50/p95/p99 request sizes, CPU, memory, export latency, queue utilization, and storage write latency.
2. **Start with moderate SDK batches:** use SDK/spec defaults and observe dropped spans and actual request sizes.
3. **Enable gzip if beneficial:** compare network bytes and CPU before and after.
4. **Set receiver limits with headroom:** sufficient for the largest expected uncompressed request, yet within the memory budget.
5. **Tune batching at the right layer:** increase SDK batching if per-request overhead is high; use exporter queue batching to coalesce writes before storage; use the Collector batch processor only when pipeline acknowledgment semantics permit.
6. **Tune timeouts:** ensure SDK processor and exporter deadlines cover network, receiver, and write responses; avoid overly long timeouts that stall requests and build up queues.
7. **Scale queues after measuring:** size queues in bytes and target outage absorption duration; queues do not replace durable storage or brokers.
8. **Run controlled fault tests:** inject large payloads, slow storage, and brief disconnects while observing retries, backpressure, and dropped spans.
9. **Change one parameter group at a time:** save configurations, measurements, and roll back if latency, memory, or loss rates degrade.

## Troubleshooting Common Issues

| Symptom | Possible Cause | Remediation |
|---|---|---|
| gRPC `RESOURCE_EXHAUSTED` or message too large | OTLP Export request exceeds `max_recv_msg_size_mib` | Shrink SDK batches or raise the receiver limit carefully |
| HTTP `413 Payload Too Large` | Body exceeds `max_request_body_size` | Inspect decompressed size, reduce batch size, or raise the limit |
| Export timeout | Short SDK deadline, slow network, overloaded receiver/storage, or prolonged retries | Measure per-hop latency; inspect SDK queue and Jaeger exporter/storage latency |
| SDK queue full | Export slower than span creation rate or backend unavailable | Inspect exporter errors, scale capacity, or adjust sampling/queue |
| Storage exporter queue full | Sustainably slow storage writes or mis-sized queue | Inspect write latency, consumer count, queue usage, and backend limits |
| Sharp CPU increase after enabling gzip | Compression/decompression cost outweighs bandwidth savings | Compare CPU vs. network usage; disable compression or optimize batching |
| Many small requests and inefficient storage writes | Batch size too small or flushing too quickly | Increase `flush_timeout`/`min_size` if latency allows |
| Requests rejected after increasing batch size | Batches exceed receiver or backend limits | Align client, receiver, and backend max request/bulk sizes |
| Traces lost after queue accepted them | Queue acknowledged enqueue prior to storage completion or process stopped | Verify `wait_for_result`, retries, and delivery guarantees |

When investigating, compare spans generated by the SDK, spans accepted by the receiver, spans sent by the exporter, and spans queryable from storage. The first discrepancy identifies the stage to focus on. Specific metric names depend on the version and components; check the telemetry endpoint and documentation for your running Jaeger build.

## Hands-on Exercises

### Exercise 1: Request Size Limits

1. Run Jaeger v2 with an OTLP receiver and a test storage backend.
2. Send a small batch to confirm normal flow.
3. Increase span counts or attributes to build larger requests.
4. Intentionally set `max_recv_msg_size_mib` or `max_request_body_size` low locally.
5. Resend and record both client errors and receiver logs.
6. Adjust client batch size or receiver limits, then verify traces are persisted.

### Exercise 2: Comparing Compression

1. Send a fixed workload with compression set to `none`.
2. Repeat with `gzip`.
3. Compare wire bytes, client/receiver CPU, and export latency.
4. Choose the configuration suited to your environment's bottleneck.

### Exercise 3: Observing Batching and Backpressure

1. Capture a baseline with small batches and a moderate queue.
2. Increase `flush_timeout` and `min_size` in the exporter queue.
3. Observe storage write size, latency, and queue utilization.
4. Slow down storage in a test environment and watch queue depth climb.
5. Restore storage, confirm the queue drains, and verify new traces continue writing.
6. Check the queue acknowledgment mode to verify alignment with desired delivery guarantees.

## Pre-Deployment Checklist

- [ ] Distinguished SDK exporter timeout, BatchSpanProcessor timeout, and gRPC keepalive.
- [ ] Enabled client compression using a method supported by the receiver.
- [ ] Set gRPC and HTTP limits adequate for expected uncompressed payloads.
- [ ] Verified SDK batches stay within receiver limits and memory budgets.
- [ ] Distinguished `send_batch_size` from `send_batch_max_size` if using the batch processor.
- [ ] Sized the exporter queue in bytes where storage payload control is needed.
- [ ] Aligned `wait_for_result` and batch processor usage with delivery guarantees.
- [ ] Bounded timeouts and retries to avoid hanging requests or retry storms.
- [ ] Measured CPU, memory, queue depth, export latency, storage latency, and dropped spans.
- [ ] Tested oversized payloads, slow storage, and connectivity drops in a recoverable environment.

## Key Principles to Remember

SDK timeouts govern how long clients wait on exports; keepalive manages gRPC connections; flush timeouts control batch accumulation windows. Compression cuts wire bytes at the expense of CPU. Request limits shield receivers from oversized payloads; batches and queues regulate flow to storage. Measure at each layer and align configurations to avoid rejected payloads, full queues, or spans acknowledged before durable persistence.

## References

- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — pipeline and queue configuration for `jaeger_storage_exporter`.
- [Jaeger Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — `wait_for_result`, batching, retries, and data durability guarantees.
- [OpenTelemetry OTLP Receiver](https://github.com/open-telemetry/opentelemetry-collector/tree/main/receiver/otlpreceiver) — gRPC message size, HTTP request body size, and receiver options.
- [OpenTelemetry SDK Environment Variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) — BatchSpanProcessor queue, batch, and timeout options.
- [OpenTelemetry OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — endpoint, compression, timeout, and retry behavior.
