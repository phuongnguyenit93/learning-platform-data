# Batch Limits, Timeouts, and Error Behavior Per Registry

Micrometer provides a common API for recording metrics, yet each registry has a different way of transferring data to a backend. Prometheus typically reads data from an application endpoint via the pull model; push registries such as OTLP or monitoring services may aggregate data periodically and send it over HTTP or a custom protocol. Therefore, batch limits, timeouts, retries, buffers, and error handling must be understood according to the specific registry and transport in use.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, export configuration directly affects data latency, application memory, network load, and the risk of losing samples when the backend encounters issues. This article distinguishes common limit types, explains how to read configuration per registry, provides Prometheus and OTLP examples, and shows how to test timeouts and export errors in an integration environment.

## 1. There Is No Single Set of Export Limits Shared Across All MeterRegistries

MeterRegistry standardizes creating Counter, Gauge, Timer, and DistributionSummary meters. The concrete registry determines how those meters are exported.

| Registry type | Who initiates the data transfer? | Where are intervals/batches managed? | Where do timeouts apply? |
|---|---|---|---|
| Prometheus pull | Prometheus server calls the application endpoint | Scrape interval, scrape timeout, and scrape limits configured by Prometheus | Primarily on the Prometheus scrape side; the application must also serve HTTP requests |
| Push/step registry | Application sends data to the backend | Step and payload packaging defined by the registry or exporter | HTTP client, transport, or registry-specific configuration |
| OTLP metrics export | Application sends metrics to an OTLP receiver | Step, batch size, and export settings per registry/Spring Boot version | Connect/read timeouts and error handling of the OTLP exporter |
| StatsD or agent-based registry | Application sends packets or an agent reads data | Packet size, buffers, and flushing depend on protocol/agent | Sockets, packet delivery, or agent; may lack acknowledgment |

Consequently, you should not look for a single generic batch-size or timeout property on MeterRegistry and apply it to every backend. Identify the actual registry, Micrometer/Spring Boot version, and the configuration documentation of that specific registry.

The same concept can carry different meanings. Step is usually the aggregation interval before exporting; batch-size usually caps the number of meters or data points in one transmission; scrape_timeout is how long Prometheus waits for the application to respond. They are not interchangeable.

## 2. Distinguishing Step, Batch Size, Payload Limit, and Buffer

Export limits are often confused because all of them can affect how much data is sent at once.

| Concept | Meaning | What it does NOT mean |
|---|---|---|
| Step | Interval during which the registry aggregates or rolls over measurements before export | Not necessarily the maximum number of meters in a single request |
| Batch size | Maximum number of meters/data points grouped into one batch, if supported by the registry | Not the number of business requests processed |
| Payload/body limit | Maximum data size accepted by the transport or backend | Not necessarily equal to a fixed batch size |
| Buffer/queue capacity | Number of items or payloads that can wait to be sent | Does not guarantee durable persistence if the process stops |
| Scrape interval | Frequency at which Prometheus reads the endpoint | Not an application push interval |
| Timeout | Wait limit for one stage of a network or export operation | Does not necessarily cancel work on the backend side |

For example, a registry has a 30-second step and a batch size of 1,000. Every 30 seconds, the exporter collects the interval's measurements and may split them into batches not exceeding the configured limit. If payloads include histograms with many buckets and tags, the number of exported series can be far larger than the number of logical meters in the application.

Batch size also does not equal the final number of time series. A Timer or DistributionSummary with histograms can produce multiple series such as buckets, count, and sum; the registry may package those parts according to its own rules. Check exporter documentation to see whether batch size counts meters, data points, metric families, or request payloads.

## 3. Large Batches vs. Small Batches Have Different Trade-offs

Large batches reduce network round-trips and fixed per-request processing overhead. However, larger payloads require more memory to construct and serialize, take longer to transmit, risk exceeding backend body limits, and can hit timeouts before transmission finishes.

Small batches reduce per-request size and make incremental processing easier for the backend. In return, network call counts rise, adding TLS/HTTP, header, scheduling, and logging overhead. If the backend slows down, many small batches can still build up a large queue.

You can use the following table as a guide:

| Scenario | Direction to consider |
|---|---|
| Few meters, small payloads | Default registry batching is usually sufficient |
| Many histograms and many tags | Monitor payload size; reduce cardinality before increasing batch size |
| Backend limits request body size | Split batches according to limits published in backend documentation |
| Backend processes slowly | Check timeouts, queues, and backpressure before increasing batch size |
| Many small requests cause overhead | May increase batch size if memory and latency permit |
| Export creates heap pressure | Reduce batch size, reduce histograms/buckets, or reduce exported meters |

Do not increase batch size merely to hide excessive cardinality. If thousands of time series originate from tags with unique IDs, fix the tag design first; larger batches just pack unnecessary data into larger payloads.

## 4. Timeouts Can Apply at Multiple Stages

An HTTP export operation can involve several stages:

1. Waiting to acquire a connection or create a socket.
2. Connecting to the host and completing the TLS handshake.
3. Sending the request body.
4. Waiting for the backend to respond.
5. Reading and processing the response.

Libraries may offer connect timeouts, read/response timeouts, or request timeouts. Not every registry exposes all of these parameters; property names and defaults depend on the version.

Timeouts that are too short can cause exports to fail under high backend load or network latency. Timeouts that are too long can hold export threads longer, grow buffers, and delay or overlap subsequent exports. Choose timeouts based on payload size, backend latency, step, and acceptable latency budgets.

Crucially, a client timing out does not prove the backend failed to receive the data. The backend may have received and processed the request while the response was delayed or lost. If the exporter retries, data may be sent again. Duplicate behavior or deduplication capability depends on protocol, temporality, and backend.

## 5. Prometheus Pull: Timeouts and Limits Live on the Scrape Side

With the Prometheus registry, the application exposes a metrics endpoint; Prometheus actively calls the endpoint on the scrape interval. The application does not push a batch per step to the Prometheus server.

Example prometheus.yml:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-service
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    scrape_timeout: 8s
    sample_limit: 50000
    static_configs:
      - targets:
          - checkout-service:8080
~~~

In this example:

- scrape_interval is the time between scrapes.
- scrape_timeout is how long Prometheus waits for a scrape to finish; it must not exceed scrape interval.
- sample_limit caps the number of samples in a single scrape according to Prometheus capabilities and version.
- metrics_path specifies the application endpoint to read.

If the endpoint takes 12 seconds to build a response while scrape timeout is 8 seconds, Prometheus marks the scrape as failed. You can check up{job="checkout-service"} and the Targets page to see the error. up=0 indicates the latest scrape failed; it does not prove the application failed to create meters.

Applications should also keep the scrape endpoint fast. Expensive operations like database queries should not re-run on every scrape if a scheduled snapshot can be taken and its updated value exposed instead. Controlling meter counts, histogram buckets, and tag cardinality reduces response generation time.

With the pull model, a scrape failure usually results in missing samples for that cycle. Prometheus records scrape status and reports up=0; the application does not necessarily receive an error notification from Prometheus. Do not add application-side push retries for a scrape that the application does not initiate.

## 6. OTLP Push: Step, Batch Size, and Timeouts Per Exporter Configuration

With the OTLP metrics registry, the application sends data to an OTLP receiver, typically an OpenTelemetry Collector or compatible backend. Spring Boot may provide export properties under the management.otlp.metrics.export namespace.

Illustrative configuration example:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        batch-size: 1000
        connect-timeout: 2s
        read-timeout: 10s
~~~

The properties batch-size, connect-timeout, and read-timeout depend on the Spring Boot and OTLP registry versions in use. Before applying, verify against your exact project version's configuration metadata; if your version does not support a property, do not assume it takes effect. The values above are examples solely to illustrate types of limits.

- url points to the OTLP metrics ingestion endpoint; HTTP/gRPC protocol and path must match the receiver.
- step defines the export interval or aggregation window according to registry semantics.
- batch-size limits the number of items in a batch if the exporter supports that property.
- connect-timeout limits connection establishment time.
- read-timeout limits time spent waiting for response/reading data from the endpoint per transport.

Do not place real tokens in committed configuration files. Use environment variables or a secret manager to supply headers, credentials, and TLS certificates. With HTTPS, verify the trust chain and hostname.

If the backend is a Collector, verify the OTLP receiver enables the matching protocol and port, the metrics pipeline has an exporter to the target backend, and the Collector does not reject payloads due to size or resource limits. The application successfully sending to the Collector only confirms the first hop; continue monitoring Collector export to the final backend.

## 7. Push Registries and Step: What Happens When Export Fails?

Push registries typically run an export task per step. During the current step, measurements accumulate; when the interval arrives, the registry prepares data and sends it to the backend.

When export fails, the outcome depends on how the registry manages data:

- Some registries merely log the error and move on to the next cycle.
- Some registries retain or retry payloads via their own mechanisms.
- Some exporters use a queue/buffer and can fill the queue when the backend is slow.
- Some protocols only send datagrams or packets without server acknowledgment, so the application does not know whether the backend received them.

Do not deduce that every PushMeterRegistry retries, retains payloads, or guarantees at-least-once delivery. Check the registry and transport documentation. If a registry polls step data and export fails without buffering/replay, that interval's data may not be re-sent. If an exporter retries after a timeout, the backend may receive duplicate data when a response was lost after processing.

Specifically, distinguish:

- Failure before sending: DNS, connection refused, or TLS handshake failure; the request likely did not reach the backend.
- Failure during sending: socket closed or write timeout; the backend may have received part of the payload.
- Timeout waiting for response: the backend may have finished processing while the client never received the reply.
- HTTP 4xx: usually invalid configuration, schema, authentication, or payload; retrying the exact request will not fix the cause.
- HTTP 429/5xx: may be caused by throttling or temporary backend failure; follow the exporter's retry/backoff policy.

## 8. Retries, Backoff, and Duplicate Delivery Risks

Retries help recover from transient failures, but also alter delivery semantics. When a client times out after the backend already received the payload, a retry can send the same data again.

Questions to verify for your registry:

1. Does the registry retry automatically?
2. Does it retry on all errors or only transient ones such as timeouts, 429, and 5xx?
3. Are exponential backoff and jitter applied?
4. Is there a cap on retry count or total retry duration?
5. Are payloads held in an in-memory queue, a persistent queue, or regenerated from meters?
6. When the queue is full, does the exporter block threads, drop payloads, or reject recording?
7. Does the protocol/backend have mechanisms to detect or deduplicate duplicates?

Do not add your own retry loop around Counter or Timer recording if the exporter already retries. Retrying at the instrumentation layer can record the same event twice. Payload transmission retries must be managed at the exporter/transport layer with a clear understanding of protocol idempotency.

For metrics, many backends use timestamps, temporality, and ingest rules to handle duplicate or out-of-order data. Do not assume every backend deduplicates identically.

## 9. Buffers, Backpressure, and Memory Growth Risks

If the rate of generating metrics exceeds the rate at which the exporter sends them, the export queue can grow. Effects include:

- Heap growth due to pending payloads or batches.
- More frequent garbage collection when serializing many objects.
- Higher export latency, causing data to arrive late on dashboards.
- Full queues forcing the exporter to block or drop according to its implementation policy.
- A slow backend impacting application threads or resources if exports are synchronous.

Not every registry has a configurable queue. Some registries only maintain accumulators for the current step and export on schedule; some exporters maintain their own buffers. Check specifics before tuning queue capacity.

If backpressure occurs, address it in order:

1. Determine whether the backend is slow or the application is generating too many metrics.
2. Check batch size, payload size, and serialization duration.
3. Reduce cardinality, dynamic tags, and unnecessary histogram buckets.
4. Check step and export throughput.
5. Check queue capacity, drop policy, and retries if supported by the exporter.
6. Only increase buffers once you understand maximum memory usage and how long the backend might be disrupted.

Increasing buffer size only delays when the queue fills if sending remains slower than data generation. Larger buffers also increase how much data can be lost on an abrupt process termination if the buffer lives solely in memory.

## 10. Payload Limits and Backend Responses

Backends or proxies may cap HTTP request size, data point count, metrics per batch, or processing time. When a payload exceeds thresholds, the server may return 413 Payload Too Large, 400 Bad Request, 429 Too Many Requests, or 5xx depending on the cause.

Resolution steps:

- Inspect HTTP status and response body in exporter logs.
- Check body limits of the Collector, reverse proxy, and final backend.
- Verify whether batch-size counts metrics, data points, or requests.
- Check whether histogram buckets and tags are inflating payloads.
- Reduce batch size or split batches if supported by the exporter.
- Do not drop important metrics just to shrink requests; eliminate debug meters and high-cardinality tags first.

If the Collector accepts the payload but the final backend rejects it, check the Collector's logs and metrics. Success at the first HTTP hop does not guarantee data is persisted in the final querying system.

## 11. Application Shutdown and Final Data Flush

When the application shuts down, push registries may need to stop schedulers and send remaining data. Closing behavior, final flushing, or waiting for export completion depends on implementation and version.

Do not assume every close() guarantees successfully sending all final data. Check:

- Does the registry perform a final flush or publish on close?
- Is the application's shutdown timeout long enough for that operation?
- Are in-flight exports interrupted when the JVM exits?
- Are buffers persistent or solely in-heap?
- Is the backend reachable during the shutdown phase?

If final metrics are critical, design shutdown hooks/lifecycles using APIs supported by the registry and set appropriate stop timeouts. Metrics generally serve operational observability and should not be used as a transactional data store requiring zero record loss.

## 12. Monitoring the Export Path Itself

You cannot operate an exporter reliably by watching business metrics alone. Monitor the metrics pipeline itself:

- Duration of each export and export latency percentiles if available.
- Successful vs. failed export counts.
- Timeouts, connection errors, HTTP 4xx/5xx, and 429 responses.
- Payload size or data points per batch if provided by the exporter.
- Queue depth, dropped payloads, and retry counts if applicable.
- Timestamp of the latest successful export.
- Prometheus target status for pull registries.
- Logs from the Collector and final backend.

Internal metric names for monitoring exporters vary by registry and version; do not assume a universal name. If the registry does not expose self-monitoring measurements, use logs, HTTP client instrumentation, Collector telemetry, or backend health checks.

## 13. Testing Batches, Timeouts, and Failures Per Registry

SimpleMeterRegistry is suitable for verifying in-memory meter recording logic, but it does not test export, batching, timeout, or retry behavior. Those tests require a real registry/exporter or protocol-accurate test doubles.

### Testing a Push/HTTP Registry

Use a mock HTTP server or a test endpoint to:

1. Receive export requests and record headers, body, and data point count.
2. Verify payloads are split according to batch-size if the registry supports it.
3. Return success responses and confirm the exporter continues in the next cycle.
4. Return 401/400 to test configuration/payload errors.
5. Return 429 or 503 to observe actual retry/backoff behavior.
6. Hold responses longer than read timeout to test timeouts.
7. Drop connections mid-send to observe logging and buffer behavior.
8. Count duplicate requests to detect retries that may resend data.

Do not use arbitrary Thread.sleep() calls to wait for steps in unit tests. Prefer fake clocks, controllable schedulers, or short step settings in integration tests.

### Testing Prometheus Pull

For Prometheus, test from the scrape side:

1. Confirm the metrics endpoint returns a valid response.
2. Simulate a response slower than scrape timeout to confirm the target goes DOWN.
3. Confirm up and scrape errors accurately reflect the failure.
4. Create many meters/histograms to test sample_limit or configured scrape limits.
5. Restore the endpoint and confirm scrapes succeed again.

### Testing Recovery

Beyond isolated failures, test a full sequence: the backend stops for a period, the application keeps generating metrics, the backend comes back up, and the exporter resumes sending. Observe whether data generated during the outage is retained, lost, backfilled, or duplicated. This is the most important behavior to determine whether the registry meets operational expectations.

## 14. Safe Configuration Selection Workflow

When rolling out a new registry, proceed step by step:

1. Identify pull vs. push and which component initiates requests.
2. Identify step, batch-size, payload limits, and whether a queue exists.
3. Identify connect/read/request timeouts and version defaults.
4. Identify which errors are retried, retry limits, and backoff behavior.
5. Identify whether data is retained, dropped, or replayed when export fails.
6. Measure real payloads with production-like histograms and cardinality.
7. Test timeouts, 4xx, 429, 5xx, disconnects, and backend recovery.
8. Monitor export latency, failures, queues, and dropped data post-deployment.

Do not copy timeout or batch size configurations verbatim from one registry to another. The same value can carry different semantics, and different backends have different payload limits and retry policies.

## 15. Operational Checklist

Before moving metrics export to production, verify:

- Exact registry and version are known.
- Step and batch-size are clearly distinguished.
- Payload limits and where they are enforced are known.
- Connect timeout, read timeout, and request timeout (if applicable) are defined.
- Retries, backoff, queues, and queue-full behavior have been checked.
- Whether step data is lost, retained, or replayed on export failure is understood.
- Duplicate delivery risk after timeouts has been checked.
- Prometheus scrape timeout matches endpoint performance if using pull.
- Impact of histograms and cardinality on payload size has been evaluated.
- Failure and recovery scenarios have been tested with the real registry/exporter.
- Exporter, Collector, and receiving backend are monitored.

Batch limits, timeouts, and error behavior are properties of the specific export path. Micrometer provides a unified meter model, while the registry and transport decide how to aggregate, send, retry, and handle failures. Once you properly identify every limit, test failure modes, and monitor the export path itself, the application can export metrics reliably while keeping latency, memory, and the risk of data loss or duplication under control.
