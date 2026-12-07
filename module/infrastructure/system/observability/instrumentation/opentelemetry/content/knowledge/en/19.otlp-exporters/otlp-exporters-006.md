# Payload Compression, Message Size, and Receiver Limits

OTLP exporters transfer traces, metrics, and logs from the OpenTelemetry SDK to the Collector or backend. As traffic grows, payload size and receiver message limits become critical operational factors. A batch containing many spans or log records—each with numerous attributes and events—can produce a message exceeding the limits of a gRPC server, HTTP ingress, or gateway. The result can be failed exports, retries, full queues, and lost telemetry.

Compressing payloads with gzip reduces bytes transmitted over the network, at the cost of additional CPU for compression and decompression. Reducing batch size makes each message smaller, but increases the number of export calls and protocol overhead. Increasing receiver limits allows larger batches to be handled, but increases the memory the receiver may have to allocate per request. Compression, batch sizing, queues, timeouts, and Collector/proxy limits therefore need to be designed together.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, OTLP and exporters chapter. It focuses on payload compression, message size, and receiver limits in Java/Spring Boot; distinguishing OTLP gRPC from OTLP/HTTP, configuring exporters, tuning batches, handling size-limit errors, and verifying end-to-end.

## 1. Path of an OTLP payload

In the SDK, a span processor, metric reader, or log processor collects data before calling the exporter. The exporter serializes data into OTLP and sends it over gRPC or HTTP to the receiver. The Collector may perform further processing before exporting to the backend.

~~~mermaid
flowchart LR
    A["Instrumentation"] --> B["SDK processor / reader"]
    B --> C["Batch"]
    C --> D["OTLP serialization"]
    D --> E["Compression"]
    E --> F["Network"]
    F --> G["Collector receiver"]
    G --> H["Decode / decompress"]
    H --> I["Collector processors"]
    I --> J["Backend exporter"]
~~~

Each stage introduces different limits:

| Stage | Factors to control | Symptoms when capacity is exceeded |
|---|---|---|
| Instrumentation | Span count, events, attributes, log body | Excessive data volume or oversized records |
| SDK batching | Queue size, batch size, collection interval | Full queue, long wait before export |
| Serialization | Record count and encoded payload size | Oversized messages |
| Compression | Algorithm and compression ratio | Higher CPU or minimal byte reduction |
| Transport | gRPC/HTTP, TLS, network | Timeouts, resets, retries |
| Receiver | Message/body limits and resources | `RESOURCE_EXHAUSTED`, HTTP 413 |
| Collector pipeline | Batching, memory limiter, processors | Drops, backpressure, queue pressure |
| Backend exporter | Ingest limits and throughput | Retries, rejections, data loss |

When a batch fails, identify which stage rejected it. Not every export failure is caused by batch size; DNS, TLS, authentication, timeouts, or backend throttling have different remedies.

## 2. OTLP gRPC and OTLP/HTTP

OTLP supports multiple transports. The two common choices are gRPC and HTTP with Protobuf.

| Criterion | OTLP gRPC | OTLP/HTTP Protobuf |
|---|---|---|
| Transport | HTTP/2 and gRPC | HTTP |
| Content | OTLP protobuf over gRPC | OTLP protobuf over HTTP |
| Common Collector default port | 4317 | 4318 |
| Path | Per RPC service/method | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Compression | gRPC message compression, e.g., gzip | HTTP content encoding, e.g., gzip |
| Receiver limit | gRPC max receive message size | HTTP body limit at receiver/proxy/gateway |
| Common error codes | `RESOURCE_EXHAUSTED`, `UNAVAILABLE`, `DEADLINE_EXCEEDED` | 413, 429, 5xx, timeout |
| Best suited for | Service-to-service communication, gRPC infrastructure | HTTP-first environments, HTTP proxies or gateways |

Ports 4317 and 4318 are typical defaults for OTLP receivers; actual deployment configurations can vary. Client and receiver must align on protocol, endpoint, TLS, and compression.

### 2.1 Choosing a consistent protocol

Example using OTLP gRPC:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Example using OTLP/HTTP Protobuf:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

With OTLP/HTTP, the shared endpoint is usually a base endpoint and the exporter appends the signal path. If configuring dedicated per-signal endpoints, provide the exact path for that signal. Check documentation for your deployed exporter version to avoid appending paths twice or sending traces to the metrics endpoint.

Do not pass an HTTP URL to a gRPC exporter merely because both speak OTLP. A protocol mismatch typically manifests as handshake errors, unexpected HTTP statuses, or gRPC `UNAVAILABLE`.

## 3. Compressing payloads with gzip

Compression reduces bytes transmitted by compressing the payload after serialization. OTLP supports gzip across compatible implementations. Both client and receiver must support the chosen algorithm.

Shared configuration example:

~~~bash
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
~~~

You can configure compression per signal when traces, metrics, and logs have different payload profiles:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_METRICS_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_LOGS_COMPRESSION=gzip
~~~

When configuring per signal, verify variable names and precedence for your SDK/exporter version. Signal-specific settings typically override the shared setting.

### 3.1 Compression reduces bytes, not record counts

Suppose a batch has 500 spans. Gzip can make the payload smaller over the wire, but it does not change the number of spans in the batch or reduce the number of attributes created by the SDK. The receiver still has to decompress and process the logical data accordingly.

Compression does not replace controlling:

- Record count per batch.
- Body or attribute value size.
- Number of events per span.
- Number of attributes per record.
- Queue size and export rate.
- Receiver message/body limits.

### 3.2 CPU vs. network trade-offs

| Scenario | Potential benefit of gzip | Costs to weigh |
|---|---|---|
| Large payloads, many repeated strings | Significant reduction in transmitted bytes | Compression/decompression CPU |
| Small payloads, frequent exports | Minor byte savings | Per-request CPU overhead |
| Constrained network bandwidth | Reduced bandwidth usage | Potential increase in processing latency |
| Collector CPU-constrained | May add decompression CPU on receiver | Must measure overall throughput |
| Payloads with high randomness or pre-compressed data | Low compression ratio | CPU cost with little benefit |

There is no fixed compression ratio for all telemetry. Repeated resource attributes, scope metadata, span names, and semantic attributes tend to compress well; payloads with many unique values or already-compressed data compress poorly.

### 3.3 Compression is not encryption

Gzip only compresses data. It does not protect contents from being read in transit. When sending telemetry across untrusted networks, use TLS and appropriate authentication. Never place passwords, access tokens, session cookies, or sensitive payloads in span/log attributes assuming compression protects the data.

### 3.4 Measuring compression effectiveness

Measure both uncompressed and compressed sizes, CPU, and export latency. For example:

| Metric | Question |
|---|---|
| Uncompressed payload bytes | How large is the initial batch? |
| Compressed bytes | How many bytes are sent over the wire? |
| Compression ratio | What percentage reduction was achieved? |
| Export CPU | Does compression consume noticeable CPU? |
| Export duration | Did send/receive duration change? |
| Receiver CPU | Does decompression become a bottleneck? |
| Failed exports | Is compression compatible with the receiver/proxy? |

If the compression ratio is low while CPU increases, consider disabling gzip for small signals/payloads or improving telemetry structure first.

## 4. Configuring gzip in Java exporters

Compression can be set directly on the exporter builder. Example OTLP gRPC trace exporter:

~~~java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setCompression("gzip")
        .setTimeout(Duration.ofSeconds(10))
        .build();
~~~

Example OTLP/HTTP trace exporter:

~~~java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpHttpSpanExporter;

OtlpHttpSpanExporter exporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .setCompression("gzip")
        .setTimeout(Duration.ofSeconds(10))
        .build();
~~~

Package names and builder methods must align with your OpenTelemetry Java exporter version. Use the OpenTelemetry BOM to keep API, SDK, and exporters synchronized. When using the Java agent, configure via agent environment variables or system properties instead of manually constructing exporters in application code.

### 4.1 Configuring headers

The Collector or gateway may require headers for authentication or routing:

~~~bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<token>
~~~

Never hard-code real tokens into images, source code, or logs. Use the deployment platform's secret store and ensure headers are encoded in the format required by the exporter. Some endpoints may require separate headers per signal.

### 4.2 TLS and compression

In production, use HTTPS or gRPC TLS endpoints whenever telemetry crosses a trust boundary. Verify certificate chains, hostnames, CA trust, and client authentication if applicable. Do not disable certificate verification as a temporary workaround for TLS errors; fix the certificate configuration properly.

Compression and TLS solve two separate problems: compression reduces size, while TLS protects the transport channel. Both can be enabled together.

## 5. Message size is not batch size

Batch size is typically configured by span or record count, whereas receiver limits are measured in bytes of the serialized message or received body. These two quantities are not equivalent.

Consider two batches of 200 spans each:

- Batch A: each span has only a name, timestamps, and a few short attributes.
- Batch B: each span contains multiple events, stack traces, exception messages, and long attributes.

Batch B can be many times larger than Batch A despite having the exact same span count.

Payload size depends on:

- Number of spans/log records/metric data points.
- Length of names, bodies, and attribute values.
- Number of attributes and events.
- Resource and instrumentation scope metadata.
- Histogram structure and bucket counts.
- Protobuf encoding overhead.
- Compression ratio.

Therefore, you cannot deduce that a batch of 512 spans is always under a specific byte limit. Measure actual payloads or inspect exporter/Collector metrics where available.

## 6. Tuning BatchSpanProcessor

For traces, `BatchSpanProcessor` queues ended spans and exports them in batches or on a schedule. Key parameters usually include:

- Max queue size: maximum spans waiting to be exported.
- Max export batch size: maximum spans per export call.
- Schedule delay: maximum wait interval before exporting a batch.
- Export timeout: maximum time allowed for one export call.

Example:

~~~java
import java.util.concurrent.TimeUnit;

import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(256)
        .setScheduleDelay(5000, TimeUnit.MILLISECONDS)
        .setExporterTimeout(10000, TimeUnit.MILLISECONDS)
        .build();
~~~

Method names and time units should be verified against your SDK version. This example sets a maximum batch of 256 spans, a queue of 2048 spans, and an export interval around 5 seconds.

### 6.1 Choosing a batch size

Smaller batches generally reduce individual request size and lower the risk of hitting message limits, but they generate more export calls. Larger batches reduce request overhead but can increase peak memory, latency, and the likelihood of exceeding receiver limits.

| Symptom | Initial tuning direction |
|---|---|
| Receiver rejects oversized messages | Reduce max export batch size and individual span size |
| Many small export requests, high overhead | Increase batch carefully if receiver has headroom |
| Queue frequently fills up | Increase export throughput or reduce telemetry rate; raising queue is only a temporary buffer |
| High export latency | Check network, Collector, and backend before raising timeout |
| Process memory grows | Review queue size, batch size, and payloads/attributes |
| Shutdown takes too long | Check pending queue, timeout, and flush speed |

Do not set a large max export batch size solely to reduce request counts. Batches must stay within receiver limits and realistic memory budgets.

### 6.2 Queues are not infinite export capacity

A larger queue can absorb short bursts, but it cannot fix a backend/Collector that is persistently slower than the telemetry generation rate. When the queue fills, the SDK may drop new spans. Monitor queue utilization, dropped spans, and export failures.

If the Collector is congested, increasing the application-side queue only delays data loss and increases memory pressure.

### 6.3 Trace, log, and metric batching are not one shared setting

`OTEL_BSP_*` variables tune `BatchSpanProcessor` for traces. Logs have their own `LogRecordProcessor`; when using `BatchLogRecordProcessor`, its queue and batch settings must be configured independently. Metrics are typically collected by a `MetricReader` periodically; export size depends on the number of metric data points and attribute sets recorded during the collection interval.

Do not assume lowering `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` shrinks log or metric payloads. A metric export can be large due to high cardinality even with few instruments; a log batch can be large due to long bodies and attributes. Evaluate each signal using its own queue, collection/export interval, batch policy, and actual payload profile.

## 7. Receiver size limits on the OpenTelemetry Collector

The Collector OTLP receiver enforces receive size limits. For gRPC, the receiver configuration can set `max_recv_msg_size_mib` to adjust the maximum message size the server accepts.

Illustrative configuration example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

The value `16` MiB is only an example, not a universal recommendation. Check the schema and defaults of your Collector version. Raising receive limits must be accompanied by evaluating memory, concurrent requests, and pipeline processing capacity.

### 7.1 HTTP and proxy limits

With OTLP/HTTP, request bodies can be capped by the receiver, reverse proxy, ingress controller, API gateway, or load balancer. HTTP 413 usually indicates a component along the path rejected the body as too large.

Do not assume raising the gRPC limit changes HTTP limits. Inspect every hop:

1. SDK exporter.
2. Sidecar or local gateway.
3. Ingress/reverse proxy.
4. Collector HTTP receiver.
5. Backend gateway if the Collector exports further.

Body limit setting names vary by proxy and receiver version. Raise limits only on the component actually rejecting requests, while keeping limits within your memory budget.

### 7.2 Raising limits does not replace shrinking payloads

If a span carries hundreds of kilobytes of stack traces or a log body embeds entire request payloads, raising the max message size can force the receiver to allocate far more memory. It is better to keep telemetry fit for purpose: concise attributes, selective events, no large business payloads, and no unnecessary repeated metadata.

## 8. Memory limiter and batch processor in the Collector

The Collector can use `memory_limiter` to refuse or delay accepting additional data when memory pressure crosses a threshold. The `batch` processor groups data before downstream export.

Processor ordering should follow Collector recommendations for your version. A pipeline typically places `memory_limiter` before `batch` to protect the Collector before buffering more data in memory.

The two processors serve distinct purposes:

| Processor | Purpose | Does not solve |
|---|---|---|
| `memory_limiter` | Protects Collector memory under rising load | Does not make incoming payloads smaller |
| `batch` | Groups data for efficient export | Does not guarantee every batch stays under all byte limits |
| `tail_sampling` | Selects traces by condition after receiving spans | Does not recover data already dropped upstream |
| `attributes`/`filter` | Removes or modifies data per policy | Does not replace batch/receiver controls |

The Collector's `batch` processor also has record-count limits and timeouts. If the backend caps request bytes, tune downstream batching for actual payload sizes; configuring batching by record count alone may not suffice.

## 9. Handling oversized message errors

### 9.1 gRPC RESOURCE_EXHAUSTED

When a gRPC server rejects a message for exceeding its receive limit, the client may receive status `RESOURCE_EXHAUSTED`. Check Collector logs to see which limit was hit.

Remediation steps:

1. Identify the protocol and receiver actually handling the request.
2. Check message size limits on the Collector.
3. Measure the record count and payload size of batches.
4. Reduce max export batch size or shrink attributes/events.
5. If payloads are valid and large batches are justified, increase the receiver limit within the memory budget.
6. Re-test with the largest expected batch under realistic load.

Do not merely increase retries. Retrying the same oversized message will keep failing because the payload has not changed.

### 9.2 HTTP 413 Payload Too Large

HTTP 413 typically means the HTTP receiver or a proxy/gateway rejected the request body. Identify which component returned the status via response headers, logs, and access logs. Reduce batch size or adjust the body limit on that specific component.

### 9.3 HTTP 429 and gRPC RESOURCE_EXHAUSTED from throttling

`RESOURCE_EXHAUSTED` can also reflect quotas or throttling rather than message size. HTTP 429 typically indicates the server is rate-limiting requests. Inspect error messages, server logs, and response metadata to distinguish size limits from rate limits.

When throttled, reduce export rate, check queues/backpressure, and scale receiver/backend capacity if needed. Raising message size limits does not solve quota exhaustion.

### 9.4 DEADLINE_EXCEEDED, UNAVAILABLE, and timeouts

- `DEADLINE_EXCEEDED`: request did not complete before its deadline.
- `UNAVAILABLE`: endpoint or transport temporarily unavailable.
- Timeout: can stem from network, TLS handshake, receiver overload, or slow backend.

Only retry potentially transient errors according to exporter policy. Configuration errors, authentication errors, or invalid payloads must be fixed instead of retried indefinitely.

## 10. Retries, timeouts, and backpressure

Exporters must handle transient errors without making business requests wait indefinitely. Retries can use exponential backoff and cap total elapsed time per SDK/exporter configuration.

Principles:

- Set export timeouts matching telemetry latency and SLA.
- Do not set timeouts so short that batches fail regularly under moderate Collector load.
- Do not set timeouts so long that queues remain held and memory grows.
- Retry transient errors such as `UNAVAILABLE` or throttling per protocol guidance.
- Do not retry payloads permanently exceeding message limits without changing batching.
- Monitor queue drops, retry counts, and export duration.
- Avoid multiple independent retry layers amplifying load during backend incidents.

Backpressure is a signal that the receiving system cannot keep up with the send rate. When it occurs, you can adjust sampling/volume, relieve batch queue pressure, add capacity, or improve the pipeline. Never treat increasing queue size as the sole solution.

## 11. Shrinking payloads before compression

Compression addresses wire size, whereas payload reduction addresses unnecessary data volume. The two complement each other.

Practices:

- Record only span attributes useful for diagnostics.
- Avoid attaching large request/response bodies to spans or logs.
- Never put tokens, cookies, or sensitive data into telemetry.
- Limit attribute value lengths and attribute/event counts where supported by the SDK.
- Use route templates instead of URLs containing dynamic IDs.
- Use metrics for counts rather than creating spans for every trivial sub-operation.
- Sample appropriately for investigation goals and telemetry budgets.
- Avoid redundant nested spans or repetitive events.

Shrinking payloads reduces SDK memory, serialization CPU, network bytes, and receiver memory. It is usually a more sustainable optimization than merely raising message limits.

## 12. Example configuration for Java/Spring Boot

Example using the Java agent with OTLP gRPC, gzip, and batch processor:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_TIMEOUT=10000

OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=256
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
~~~

`OTEL_BSP_*` variables tune `BatchSpanProcessor`. They do not directly set a byte limit on OTLP messages. Compression reduces bytes after serialization; batch size caps the number of spans per export call.

`OTEL_BSP_*` variables apply only to traces. If configuring logs with `BatchLogRecordProcessor` or metrics with `PeriodicMetricReader`, tune those processors/readers separately; do not treat trace batch size as a shared cap across all three signals.

Example OTLP/HTTP:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

If the exporter uses a dedicated endpoint for traces, verify the URL contains `/v1/traces`. Metrics and logs have separate paths. Do not reuse a single signal-specific endpoint across all signal types.

### 12.1 When configuring exporters via the Java SDK

Batching and exporters can be configured explicitly:

~~~java
OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setCompression("gzip")
        .setTimeout(Duration.ofSeconds(10))
        .build();

BatchSpanProcessor processor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(256)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

Method overloads and timeout configuration depend on SDK version. When using the agent, you do not need to construct this exporter manually unless following a deliberate custom architecture. Avoid running both the agent exporter and a manually registered exporter for the same signal, as that can send duplicate data.

### 12.2 Aligning client and receiver

During deployment:

- Client selects gRPC or HTTP/Protobuf.
- Client and receiver agree on compression.
- Receiver sets message/body limits accommodating the largest expected batch.
- Proxies/gateways do not enforce body caps lower than the Collector's limit.
- Timeouts and retries align with pipeline latency.
- Collector has a memory limiter and sufficient exporter capacity for the load.
- Observe queues, drops, export duration, and receiver errors.

## 13. Testing payload size and compression

Testing should cover small payloads, average payloads, and the largest cases likely to arise in production.

A test matrix:

| Scenario | Compression | Batch | Goal |
|---|---|---|---|
| Small payload | Off | Small | Measure baseline overhead |
| Small payload | Gzip | Small | Compare CPU cost vs. bytes saved |
| Large payload, repeated attributes | Gzip | Medium | Measure compression ratio |
| Large payload, many unique values | Gzip | Medium | Check poor-compression case |
| Batch near receiver limit | On | Large | Determine safe threshold |
| Slow Collector | On | Medium | Verify queue/backpressure behavior |
| Receiver returns 413/`RESOURCE_EXHAUSTED` | On | Large | Verify error handling and batch reduction |

In staging, you can gradually raise batch size until approaching configured limits, then leave headroom to absorb payload variance. Never benchmark solely with tiny payloads and conclude production batches will always fit within limits.

### 13.1 Signals to observe

- Export request count and duration.
- Failed export count by status/error.
- Queue size, queue utilization, and dropped records/spans.
- Payload bytes before/after compression if instrumented.
- Collector receiver accepted/refused data.
- Collector process memory and CPU.
- Collector exporter queue and send failures.
- HTTP 413/429 and gRPC `RESOURCE_EXHAUSTED`/`UNAVAILABLE`.
- Backend ingest latency and rejections.

Internal metric names can change across exporter/Collector versions. Rely on internal telemetry exposed by your actual deployment rather than depending on an unverified metric name.

## 14. Operational checklist

### Client / Java SDK

- Select the matching OTLP protocol.
- Use the correct endpoint and signal paths.
- Enable gzip when bandwidth savings outweigh CPU cost.
- Size batches based on record counts and actual payload size.
- Size queues to absorb brief bursts, not as unbounded buffers.
- Configure appropriate timeouts and retries.
- Control attributes, events, and log bodies.
- Use TLS and secret management for credentials.

### Collector / Receiver

- Confirm the receiver is listening on the right port/protocol.
- Set appropriate gRPC max receive message size.
- Verify HTTP body limits on both the receiver and proxies.
- Use `memory_limiter` and `batch` processors sized to resources.
- Monitor accepted/refused data and memory pressure.
- Check exporter queues and backend limits.
- Never raise limits without accounting for peak memory and concurrency.

### Diagnostics

- Distinguish size rejections from rate limits.
- Use response statuses and receiver logs to pinpoint the rejecting hop.
- Reduce batch size when payloads exceed limits.
- Trim unnecessary telemetry when individual records are oversized.
- Increase receiver limits only with sufficient headroom and valid justification.
- Confirm retries do not loop futilely on permanent errors.
- Verify final telemetry in the backend after making changes.

## 15. Procedure for handling a failed batch export

When Java/Spring Boot reports an export error:

1. Note which signal failed: traces, metrics, or logs.
2. Identify whether OTLP gRPC or HTTP/Protobuf is in use.
3. Collect the status code, error message, and timestamp.
4. Check exporter endpoint, TLS, authentication, and protocol.
5. Determine whether the error is due to message size, rate limit, timeout, or an unavailable receiver.
6. Inspect batch size, queue state, and payload composition.
7. If the message is too large, reduce batch size and cap attributes/events first.
8. If the receiver has headroom and the limit is too low for valid payloads, raise the limit on the specific receiver/proxy.
9. Evaluate gzip in terms of bytes saved, CPU, and export latency.
10. Monitor queue drops, retries, and Collector memory after changes.
11. Confirm traces/metrics/logs arrive completely at the backend.
12. Document limits and policies so services follow consistent conventions.

Compression, batch size, and receiver limits must be engineered together. Gzip reduces wire bytes without reducing record count or logical processing cost; smaller batches shrink individual messages while increasing export frequency; raising receiver limits reduces size errors while increasing memory risk. By measuring real payloads, configuring the matching OTLP protocol, sizing batches and receivers with headroom, and trimming redundant data, Java/Spring Boot applications can ship telemetry steadily through the Collector while keeping CPU, network, and memory under control.
