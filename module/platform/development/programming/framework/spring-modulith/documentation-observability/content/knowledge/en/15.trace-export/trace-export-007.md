# Exporter Timeouts and Limits

> **Chapter:** Export traces  
> **Context:** Spring Modulith enriches observability for interaction points between application modules in a Spring Boot application. To view module spans in a centralized platform, the application must send traces through Micrometer Tracing, a span processor, an exporter, and a Collector/backend. This lesson explains exporter timeouts, queues, batching, and limits, along with how to configure them to reduce dropped spans under heavy load or temporary backend slowdowns.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the path from when a span ends to when data is sent to a trace backend.
2. Distinguish **connect timeout**, **HTTP/request timeout**, and **batch processor export timeout**.
3. Explain the meaning of `schedule-delay`, `max-queue-size`, `max-batch-size`, and why a full queue can drop spans.
4. Configure OpenTelemetry/OTLP properties properly in Spring Boot 3.5 and Spring Boot 4.x.
5. Choose timeouts, batch sizes, and queue capacity based on traffic, expected outage duration, and Collector capacity.
6. Monitor queue pressure, export errors, retries, and graceful shutdown; recognize exporter limits when high delivery reliability is needed.

## 1. Path of a Span to the Trace Backend

In a Spring Modulith application, a module entry observation can create a module span when a call enters a supported API bean or event listener. When the span ends, the data must travel through the tracing pipeline to be visible in Zipkin, Jaeger, Tempo, or an OTLP-compatible platform.

In an OpenTelemetry pipeline using **BatchSpanProcessor**, the typical path is:

```mermaid
flowchart LR
    A["Module entry observation<br/>or custom span"] --> B["Span.end()"]
    B --> C["BatchSpanProcessor<br/>in-memory queue"]
    C --> D["Pull batch by size<br/>or schedule delay"]
    D --> E["OTLP SpanExporter"]
    E --> F["OTel Collector"]
    F --> G["Trace backend<br/>Tempo / Jaeger / ..."]
```

Each component imposes different limits:

| Component | Work Performed | Key Limits |
| --- | --- | --- |
| Instrumentation/Tracer | Creates and ends spans | Sampling, span count, and metadata size |
| BatchSpanProcessor | Buffers spans in queue and batches them | Queue capacity, batch size, schedule delay, export timeout |
| OTLP exporter | Sends batches over HTTP or gRPC | Connect timeout, request timeout, retries, and payload limits |
| Collector | Receives, processes, and forwards telemetry | Receiver capacity, memory, batch processor, retry queue, backend exporter |
| Trace backend | Stores and queries traces | Ingestion rate, quota, retention, trace size, and account limits |

**No single timeout governs the entire pipeline.** A single transmission can be constrained by the span processor's deadline, the exporter's timeout, and network connection timeouts. The Collector/backend also enforce their own policies.

### 1.1. Export typically runs asynchronously

With `BatchSpanProcessor`, `Span.end()` usually pushes the span into an in-memory queue. A separate worker groups spans into batches and invokes the exporter. Thus, business requests do not necessarily wait for the Collector to respond for each span.

This has two consequences:

- A slow exporter may **not slow down the current request proportionally**, yet the queue can steadily grow.
- If the queue fills or the process stops abruptly, unexported spans may be lost.

A `SimpleSpanProcessor` behaves differently: it invokes the exporter for each span right when the span ends. This is handy for simple testing or debugging but can add cost/latency to the execution path. In operations, know which processor your application runs; do not apply `BatchSpanProcessor` queue/batch settings to a `SimpleSpanProcessor`.

## 2. Three Timeouts to Distinguish

### 2.1. Connect timeout

Connect timeout limits the time allowed to establish a connection to the Collector or Zipkin. It covers steps such as opening the socket/TLS handshake depending on the transport and HTTP client.

If DNS, routing, firewalls, TLS, or the target service has issues, the connection may fail to establish before this timeout expires.

### 2.2. Exporter request/call timeout

With OTLP/HTTP, the call timeout bounds an entire export call. Per Spring Boot properties, this duration may encompass:

- DNS resolution.
- Connecting to the server.
- Sending the request body.
- Server processing time.
- Reading the response.
- Redirects/retries and backoff wait times between retries, within the exporter's deadline.

Therefore, `connect-timeout` and `timeout` are not two names for the same setting. Connect timeout bounds the connection-establishment phase; call timeout covers the whole call.

### 2.3. Batch processor export timeout

`BatchSpanProcessor` has its own export timeout: the maximum duration allowed for a batch export operation before the processor cancels it. This timeout bounds how long the processor waits for the exporter to finish.

If the exporter's call timeout is shorter than the processor timeout, the exporter request may abort earlier. If the processor deadline is shorter, the processor may cancel the batch operation before the exporter uses up its own timeout.

With OTLP, retries and backoff intervals must fit inside the remaining export deadline. Consequently, raising just one timeout does not guarantee the batch gets more usable time if another timeout remains shorter.

### 2.4. Comparison table

| Timeout | Scope | Question Answered |
| --- | --- | --- |
| Connect timeout | Establishing connection to destination | How long at most to establish a connection? |
| OTLP call/request timeout | One exporter call to the Collector | How long at most for the entire request/response plus allowed retries? |
| Batch processor export timeout | Entire batch export operation from processor's perspective | How long at most does the processor wait for a batch to export before canceling? |
| Shutdown/termination grace period | Application/container shutdown phase | Does the app have enough time to flush queues and shut down the exporter? |

**Example:** an application has a 2-second connect timeout, an 8-second OTLP call timeout, and a 20-second BatchSpanProcessor export timeout. Connection setup can fail after 2 seconds; a single export call can be aborted after 8 seconds; the processor still has a 20-second deadline but cannot extend a request already timed out by the exporter.

## 3. Queue, Batch, and Schedule Delay

The OpenTelemetry `BatchSpanProcessor` commonly uses four parameters:

| Parameter | Meaning | Typical Default |
| --- | --- | ---: |
| `max-queue-size` | Maximum spans held in queue before new spans are dropped | `2048` |
| `max-batch-size` | Maximum spans in a single export call | `512` |
| `schedule-delay` | Maximum wait between periodic exports when a batch is not yet full | `5s` |
| `timeout` | Maximum duration for one batch export from the processor's perspective | `30s` |

These defaults correspond to the common OpenTelemetry Java SDK `BatchSpanProcessor` configuration and the Spring Boot properties shown below. Check metadata for your exact version if the project uses custom SDK configuration.

### 3.1. `max-queue-size`: in-memory buffer capacity

The queue holds finished spans waiting to be placed into an export batch. If the exporter/Collector falls behind span creation rate, the queue grows.

When the queue hits its limit, `BatchSpanProcessor` can **drop new spans** rather than buffering indefinitely. The queue is an in-RAM buffer, not a durable queue:

- A process restart/crash can lose queued spans.
- Increasing queue size only helps absorb traffic bursts or brief outages.
- An overly large queue increases heap usage and can cause the application to hold lots of stale telemetry while the backend is failing.

### 3.2. `max-batch-size`: spans per transmission

Batch size bounds how many spans are packed into one export request. Large batches reduce request counts and improve efficiency when the Collector ingests rapidly, yet also:

- Produce larger payloads.
- Increase per-batch memory requirements.
- Make each export operation take longer.
- Risk hitting Collector/proxy payload or request-size limits.

`max-batch-size` must be **less than or equal to** `max-queue-size`. Setting batch size larger than queue size violates `BatchSpanProcessor` constraints.

### 3.3. `schedule-delay`: delay before sending a partial batch

A batch exports either when `max-batch-size` is reached or when `schedule-delay` elapses, whichever comes first.

- Short delay: spans reach the backend faster under low traffic, at the cost of sending more small batches.
- Long delay: easier to assemble larger batches, but operators wait longer for traces to appear in the backend and spans stay queued longer.

This delay is neither a request timeout nor trace retention duration in the backend.

### 3.4. `timeout`: batch export limit

The batch processor export timeout caps the duration of a single export operation. If the backend is persistently slow, an excessively large timeout can tie up the worker for long stretches and make it harder for the queue to drain. An overly short timeout can cancel batches that would succeed across slightly slow networks.

Set timeouts based on observed Collector response times, batch size, and latency requirements; then watch queue/export errors to tune further.

## 4. Estimating Queue Size from Traffic

An initial rule of thumb is:

```text
required queue ≈ spans generated per second × outage duration to absorb
```

For example, an application generates an average of 100 spans/second and needs to absorb a 30-second exporter outage:

```text
100 spans/s × 30 s = 3000 spans
```

The default queue of 2048 cannot hold all spans in this scenario; if the rate does not drop and export stops completely, the queue fills in roughly 20.48 seconds.

This is only a **span count estimate**, excluding traffic bursts, attribute sizes, heap, GC, and backend recovery time. When designing for production:

1. Measure spans/second after sampling—do not substitute requests/second.
2. Estimate the outage duration you want to absorb.
3. Check heap capacity and actual span sizes.
4. Measure export throughput when the Collector is healthy.
5. Verify how fast the queue drains once the backend recovers.

A larger queue never fixes a backend whose sustained throughput is lower than span creation rate.

## 5. Configuring OpenTelemetry/OTLP in Spring Boot 3.5

Spring Boot 3.5 uses two distinct property groups for the two timeout layers:

- `management.otlp.tracing.*`: configures the OTLP exporter, endpoint, and call timing to the Collector.
- `management.tracing.opentelemetry.export.*`: configures `BatchSpanProcessor`, including schedule delay, queue, batch, and export timeout.

Example `application.yml` for a test environment:

```yaml
management:
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
      connect-timeout: 2s
      timeout: 8s

  tracing:
    opentelemetry:
      export:
        schedule-delay: 5s
        max-queue-size: 4096
        max-batch-size: 512
        timeout: 20s
```

Explanation:

- `endpoint` is the OTLP/HTTP traces endpoint in this example.
- `connect-timeout: 2s` bounds the connection-establishment phase.
- `management.otlp.tracing.timeout: 8s` bounds the entire OTLP call.
- `management.tracing.opentelemetry.export.timeout: 20s` bounds how long `BatchSpanProcessor` allows for one export.
- `max-queue-size: 4096` increases buffer capacity to 4096 spans.
- `max-batch-size: 512` keeps batch size at 512, smaller than the queue.

This is an illustrative configuration, not a fixed production recommendation. Verify exact property names and defaults against the specific Spring Boot 3.5 minor version you use.

### 5.1. Boot 3.5 properties and defaults

| Property | Default per Boot 3.5 Docs | Purpose |
| --- | ---: | --- |
| `management.otlp.tracing.connect-timeout` | `10s` | Connect timeout to Collector |
| `management.otlp.tracing.timeout` | `10s` | Call timeout of OTLP exporter |
| `management.tracing.opentelemetry.export.schedule-delay` | `5s` | Batch export schedule interval |
| `management.tracing.opentelemetry.export.max-queue-size` | `2048` | Queue capacity |
| `management.tracing.opentelemetry.export.max-batch-size` | `512` | Maximum spans per batch |
| `management.tracing.opentelemetry.export.timeout` | `30s` | Maximum duration for batch export |

Do not confuse `management.otlp.tracing.timeout` with `management.tracing.opentelemetry.export.timeout`: one bounds the exporter call, while the other bounds how long the processor waits on the export operation.

## 6. Configuring OpenTelemetry/OTLP in Spring Boot 4.x

In Spring Boot 4.x, tracing properties are reorganized under `management.opentelemetry.tracing.export`. Example:

```yaml
management:
  opentelemetry:
    tracing:
      export:
        schedule-delay: 5s
        max-queue-size: 4096
        max-batch-size: 512
        timeout: 20s
        otlp:
          endpoint: http://otel-collector:4318/v1/traces
          connect-timeout: 2s
          timeout: 8s
```

The groups:

- `management.opentelemetry.tracing.export.schedule-delay`
- `management.opentelemetry.tracing.export.max-queue-size`
- `management.opentelemetry.tracing.export.max-batch-size`
- `management.opentelemetry.tracing.export.timeout`
- `management.opentelemetry.tracing.export.otlp.connect-timeout`
- `management.opentelemetry.tracing.export.otlp.timeout`

In current Spring Boot 4.x documentation, corresponding defaults remain typically 5 seconds, 2048 spans, 512 spans/batch, 30 seconds for processor export, 10 seconds for connect timeout, and 10 seconds for OTLP call timeout. Always check the application properties appendix for your **exact version** to confirm.

### 6.1. Property comparison table

| Purpose | Spring Boot 3.5 | Spring Boot 4.x |
| --- | --- | --- |
| OTLP endpoint | `management.otlp.tracing.endpoint` | `management.opentelemetry.tracing.export.otlp.endpoint` |
| OTLP connect timeout | `management.otlp.tracing.connect-timeout` | `management.opentelemetry.tracing.export.otlp.connect-timeout` |
| OTLP call timeout | `management.otlp.tracing.timeout` | `management.opentelemetry.tracing.export.otlp.timeout` |
| Batch schedule delay | `management.tracing.opentelemetry.export.schedule-delay` | `management.opentelemetry.tracing.export.schedule-delay` |
| Queue size | `management.tracing.opentelemetry.export.max-queue-size` | `management.opentelemetry.tracing.export.max-queue-size` |
| Batch size | `management.tracing.opentelemetry.export.max-batch-size` | `management.opentelemetry.tracing.export.max-batch-size` |
| Batch processor timeout | `management.tracing.opentelemetry.export.timeout` | `management.opentelemetry.tracing.export.timeout` |

Do not mix both property groups in the same application. When upgrading Boot 3.5 to Boot 4.x, audit `application.yml`, environment variables, Helm values, and deployment manifests to rename keys accordingly.

## 7. If Using Brave and Zipkin

The `BatchSpanProcessor` parameters above configure the OpenTelemetry pipeline. If your application uses the Micrometer Tracing Brave bridge and exports spans via the Zipkin reporter, property names differ and you should not assume the same OTel queue/batch options exist.

### 7.1. Spring Boot 3.5

```yaml
management:
  zipkin:
    tracing:
      endpoint: http://zipkin:9411/api/v2/spans
      connect-timeout: 1s
      read-timeout: 10s
```

### 7.2. Spring Boot 4.x

```yaml
management:
  tracing:
    export:
      zipkin:
        endpoint: http://zipkin:9411/api/v2/spans
        connect-timeout: 1s
        read-timeout: 10s
```

`connect-timeout` bounds connecting to Zipkin; `read-timeout` bounds waiting for the response. The example endpoint targets the Zipkin v2 API.

| Purpose | Spring Boot 3.5 | Spring Boot 4.x |
| --- | --- | --- |
| Zipkin connect timeout | `management.zipkin.tracing.connect-timeout` | `management.tracing.export.zipkin.connect-timeout` |
| Zipkin read timeout | `management.zipkin.tracing.read-timeout` | `management.tracing.export.zipkin.read-timeout` |
| Zipkin endpoint | `management.zipkin.tracing.endpoint` | `management.tracing.export.zipkin.endpoint` |

Zipkin properties are not direct equivalents to `BatchSpanProcessor`'s `max-queue-size`, `max-batch-size`, and `schedule-delay`. When using Brave, consult the documentation for the specific Zipkin reporter/bridge and avoid copying OTel configs over.

## 8. OTLP Retries and Deadlines

The OTLP exporter can encounter transient failures such as network interruptions, server unavailability, or throttling. Per the OTLP exporter specification:

- Transient errors should be handled with a retry strategy.
- Backoff should be exponential with jitter so multiple clients do not retry in lockstep.
- Every attempt and retry wait must fit within the remaining exporter timeout.
- Earlier deadlines from the span processor must be honored.

This means retries cannot run indefinitely. Once the batch export deadline expires, the exporter must stop retrying and report failure.

Do not assume every error is retried. Misconfigured endpoints, authentication failures, invalid payloads, or errors not classified as transient may not be treated as temporary network glitches. Inspect HTTP/gRPC status codes and exporter logs.

**Retries do not provide an exactly-once business delivery mechanism.** Tracing is telemetry for observability, not a durable queue or outbox guaranteeing that a business event is processed exactly once.

## 9. Payload Size and Data Limits

Queue and batch sizes limit only **span count**. A batch of 512 spans can vary wildly in byte size depending on:

- Number of span attributes.
- Length of string values.
- Number of events/links attached to spans.
- Stack traces or exception messages.
- Resource attributes repeated/attached in the payload.

Collectors, reverse proxies, load balancers, and backends may impose their own limits on request body size, message size, attribute count, attribute value length, or quotas.

### 9.1. Spring Boot 4.x attribute limits

Spring Boot 4.x provides properties to cap tracing metadata counts/lengths, for example:

```yaml
management:
  opentelemetry:
    tracing:
      limits:
        max-attributes: 128
        max-attributes-per-event: 128
        max-attributes-per-link: 128
        max-events: 128
        max-links: 128
```

This is an example of **span metadata limits**, not queue/exporter batch limits. Exact property names and defaults must be confirmed in the application properties for your Boot 4.x version.

When payload-too-large errors occur:

1. Identify which spans contain excessive attributes/events/links.
2. Remove request bodies, SQL text, or unnecessary data.
3. Truncate string values and keep only fields needed for investigation.
4. Check request-size limits on proxies/Collectors/backends.
5. Increase limits only after evaluating heap, bandwidth, and storage costs.

Do not rely on batch size alone to cope with oversized attributes; shrinking span size or configuring appropriate metadata limits is the right path.

## 10. Monitoring Exporter Health

When queues or exporters run into trouble, the trace UI may simply show missing spans. Observe **the telemetry pipeline itself** to distinguish sampling from export failures.

The OpenTelemetry Java SDK supports self-monitoring metrics for the exporter and span processor. Metric names depend on the enabled telemetry schema/version:

| New Schema Metric | Meaning |
| --- | --- |
| `otel.sdk.processor.span.queue.size` | Number of spans currently in the queue |
| `otel.sdk.processor.span.queue.capacity` | Queue capacity |
| `otel.sdk.processor.span.processed` | Spans passed by the processor to export or error handling per metric definition |
| `otel.sdk.exporter.span.inflight` | Spans currently awaiting export completion |
| `otel.sdk.exporter.span.exported` | Spans exported successfully/failed |
| `otel.sdk.exporter.operation.duration` | Duration of exporter operations |

In legacy schemas, you may see names such as `queueSize`, `processedSpans`, `otlp.exporter.seen`, and `otlp.exporter.exported`. Do not assume every application enables or exports these internal telemetry metrics by default; configure SDK self-monitoring per your version.

### 10.1. Interpreting the metrics correctly

- `queue.size` steadily climbing toward `queue.capacity`: span creation rate exceeds processing/export rate, or the backend is disrupted.
- `queue_full` appearing in processor errors: spans are being dropped because the queue is full.
- `exporter.span.inflight` rising without dropping: export is slow or requests are hanging.
- `exporter.span.exported` shows errors: check `error.type`, HTTP/gRPC status, timeouts, and endpoints.
- `processor.span.processed` rising **does not mean** the backend successfully stored every span. Per semantic conventions, the processor records spans when handing batches to the exporter; export outcomes are tracked separately.

Beyond metrics, read exporter/Collector logs and backend ingestion dashboards. A low queue size does not prove the backend stored data; spans may have left the queue only for the exporter to fail.

## 11. Graceful Shutdown and Queued Spans

`BatchSpanProcessor` supports flush/shutdown to attempt exporting pending spans when the SDK closes. However, this can only happen if the application shuts down cleanly and has enough time.

In container environments:

1. The orchestrator sends a stop signal (usually `SIGTERM`).
2. The application stops accepting new requests and completes lifecycle shutdown.
3. The SDK/processor performs flush/shutdown as configured.
4. The container is killed only after the termination grace period expires.

If the container receives `SIGKILL`, the host loses power, or the grace period is shorter than the flush/export duration, queued spans may be lost.

### 11.1. Shutdown checklist

- Ensure the application receives and handles shutdown signals.
- Configure a termination grace period sufficient for in-flight work and telemetry flushing.
- Do not allow exporter requests to linger longer than the orchestrator allows.
- Monitor shutdown logs for flush/export failures.
- Do not treat graceful shutdown as durable persistence; the queue still resides in RAM.

If you need guaranteed delivery across crashes/restarts, use a pipeline/agent/Collector with appropriate persistent buffering. Increasing `max-queue-size` in the JVM does not turn the queue into persistent storage.

## 12. Tuning Strategy

Do not raise every parameter at once. Tune based on symptoms:

| Symptom | What to Check First | Tuning to Consider |
| --- | --- | --- |
| Queue grows at peak while backend is healthy | Compare span rate, batch size, and export duration | Increase batch size or adjust schedule delay; re-measure CPU/memory |
| Queue fills during a brief outage | Estimate spans/s and backend disconnect duration | Carefully increase queue if heap allows; review retries and recovery |
| Frequent export timeouts | Check Collector/backend, network, and payload | Fix root slowdown; adjust request/processor timeouts deliberately |
| Connect timeouts | DNS, firewall, routing, TLS, and network | Fix connectivity; raise connect timeout only for legitimate connection latency |
| Collector returns 429/503 | Overload or throttling | Adjust throughput/batching, scale Collector, review retries/backoff |
| Payloads rejected | Oversized batches/payloads or attributes | Shrink batches or metadata; review destination request-size limits |
| Spans lost during rollouts/restarts | Unflushed queue or container killed | Improve shutdown grace period, monitor flushes, consider Collector agent |
| Business requests slowed by tracing | Possibly using SimpleSpanProcessor or synchronous export | Check processor; use batch processor for production paths |

### 12.1. Goal-driven configuration examples

**Learning environment:** prioritize quick trace visibility under low traffic:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

Pair with default exporter settings or modest batches. Do not keep 100% sampling in high-traffic production without evaluating cost.

**Absorbing short bursts:** you can increase the queue, sized to spans/second, outage duration, and heap. For example, a queue of 8192 does not mean the exporter can drain 8192 spans instantly; batch size and Collector throughput still cap drain rate.

**Slow-responding backend:** measure p95/p99 export duration before raising timeouts. If you raise timeouts while the backend still cannot keep up, queues simply accumulate longer and may still fill up.

## 13. Checklist for Checking the Exporter When Module Spans Are Missing

1. **Verify spans are created:** check Spring Modulith instrumentation, sampling, and module entry spans in logs/SDK.
2. **Check the queue:** inspect queue size/capacity if self-monitoring is enabled; look for `queue_full` signals.
3. **Check the endpoint:** host, port, `/v1/traces` path, HTTP/gRPC transport, TLS, and DNS.
4. **Check timeouts:** distinguish connect timeout, OTLP call timeout, and processor export timeout.
5. **Check response errors:** 401/403 usually point to auth; 404 may mean wrong path; 413 may mean oversized payload; 429/503 may mean backend throttling/overload.
6. **Check retries/deadlines:** verify transient errors are retried and total retry time fits inside export timeout.
7. **Check the Collector:** did the receiver accept batches, did processors drop anything, did the backend exporter error?
8. **Check the backend:** quotas, ingestion lag, retention, tenant, and query filters.
9. **Check shutdown:** were batches still pending when the application/container stopped?
10. **Cross-check a trace:** use a trace ID or known test request to confirm data arrived in the intended backend.

Do not conclude Spring Modulith failed to create spans simply because the trace UI is empty. Sampling, queue overflow, exporter timeouts, the Collector, and the backend can all drop traces after instrumentation.

## 14. Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Logs report queue full | `BatchSpanProcessor` cannot push batches as fast as spans are created | Check queue size, batch size, schedule delay, export duration, and Collector throughput |
| Queue size climbs steadily | Exporter/backend slow or prolonged retries | Inspect exporter duration/errors, network, and backend capacity |
| `SocketTimeoutException` or call timeout | Connection/response slower than exporter limit | Distinguish connect timeout from request timeout; inspect Collector before raising values |
| Connect timeout despite correct endpoint | DNS, firewall, routing, TLS, or Collector refusing connections | Inspect network and service discovery |
| HTTP 401/403 | Missing/invalid auth header or permissions | Check header/credential config via secret manager; never log tokens |
| HTTP 404 | Wrong endpoint/path or proxy route | Verify OTLP traces endpoint and transport |
| HTTP 413 | Batch request exceeds proxy/Collector payload limit | Reduce batch size or span size; raise destination limit only if appropriate |
| HTTP 429/503 | Backend/Collector throttling or overload | Scale destination, tune rate, retries/backoff, and queues |
| Exporter reports errors while queue stays low | Batches left the queue but failed to send | Check exporter error metrics/logs and response statuses |
| Trace missing only some spans | Sampling, queue drop, or spans not yet exported | Check sampling, `queue_full`, exporter errors, and batch timing |
| Spans appear a few seconds late | Batch waiting on schedule delay or exporter/backend ingest lag | Review schedule delay, batch fill rate, and backend latency |
| Traces vanish after restart | In-RAM queue unflushed or process killed | Check graceful shutdown and termination grace period |
| Raised queue yet spans still drop | Sustained backend throughput lower than span generation rate | Scale Collector/backend or reduce spans via appropriate sampling/instrumentation |
| Upgraded Boot and timeout config stopped working | Property namespace changed between Boot 3.5 and Boot 4.x | Check application properties for exact version and update YAML/manifests |

## 15. Self-Check Exercises

### Question 1 — Distinguishing timeouts

An application has:

```text
connect-timeout          = 2s
OTLP call timeout        = 8s
Batch processor timeout = 20s
```

If a connection to the Collector cannot be established within 2 seconds, which limit triggers first? If the connection succeeds yet the server never sends a response, which limit can terminate the call?

### Question 2 — Queue sizing

An application creates 150 spans/second. The Collector stops accepting data for 20 seconds. Estimate how many spans must be buffered to retain all spans during that window, excluding bursts.

### Question 3 — Batch size

`max-queue-size=2048`, `max-batch-size=4096`. Is this configuration valid? Why or why not?

### Question 4 — Missing traces

Requests still return HTTP 200, yet the trace UI lacks module spans. Queue size reaches capacity and logs show `queue_full`. What should you investigate first?

### Question 5 — Increasing timeout

The Collector consistently takes 25 seconds to process a batch, while the OTLP call timeout is 10 seconds. If you only raise the `BatchSpanProcessor` timeout to 60 seconds, will exports automatically succeed?

### Question 6 — Event metrics and exporter

The `module.events.published` counter keeps incrementing, yet the trace backend lacks listener spans. Does this prove event metrics are broken?

### Question 7 — Shutdown

A pod has a 10-second termination grace period, while the exporter request timeout is 30 seconds. If the application needs to flush its queue before the pod is killed, what risk does the current configuration carry?

### Suggested Answers

1. The 2-second connect timeout terminates connection setup. Once connected, if the request/response stalls, the 8-second OTLP call timeout can terminate the call before the 20-second processor timeout.
2. `150 spans/s × 20 s = 3000 spans`. At least ~3000 slots are needed, plus headroom for bursts and recovery time; the queue still resides only in RAM.
3. No. Batch size must be less than or equal to queue size.
4. Check queue pressure, export speed, and Collector/backend health; `queue_full` proves the processor is dropping spans before export.
5. No. The 10-second request timeout still cuts off the call; you must address exporter timeout, Collector capacity, and processor deadline together.
6. No. Event metrics measure publication; trace export is a separate pipeline. Metrics can work while the exporter drops/times out or sampling skips spans.
7. Yes. The 10-second grace period is shorter than the 30-second exporter timeout; shutdown may be killed before flushing completes. Align grace period, shutdown behavior, and timeouts.

## 16. Operational Checklist

- [ ] Identified active exporter/processor: OTLP + `BatchSpanProcessor` or Zipkin/Brave.
- [ ] Distinguished connect timeout, request timeout, and processor export timeout.
- [ ] Properties match the exact Spring Boot minor version.
- [ ] `max-batch-size` does not exceed `max-queue-size`.
- [ ] Queue size estimated from spans/second and target outage absorption window.
- [ ] Queue size/capacity and exporter errors monitored if SDK supports internal telemetry.
- [ ] Collector receiver, processor, exporter, and backend limits verified.
- [ ] Sampling, span count, and attribute sizes evaluated.
- [ ] Retries/deadlines verified, with no assumption of exactly-once export.
- [ ] Graceful shutdown and termination grace period sized for realistic flushing.
- [ ] In-JVM queue not treated as a persistent queue or replacement for Event Publication Registry/outbox.

## 17. Key Takeaways

The exporter has multiple limit layers. **Connect timeout** bounds establishing connections; **OTLP call timeout** bounds the full request/response plus retries; **BatchSpanProcessor export timeout** bounds how long the processor waits on a batch. Queue and batch sizes control how many spans wait to be sent and how many ride in each export; when the queue fills, spans can be dropped.

Spring Boot 3.5 and 4.x use different property namespaces. Check your exact version, measure real throughput and export durations, monitor queue/export errors, and give the application sufficient graceful shutdown time. A trace exporter exists for runtime observability; it is neither durable persistence nor a business delivery guarantee.

### References

- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `management.otlp.tracing.*` and `management.tracing.opentelemetry.export.*`.
- [Spring Boot 4.x — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `management.opentelemetry.tracing.export.*`, OTLP timeouts, batch size, and queue.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and tracing integration.
- [OpenTelemetry Java — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/): `BatchSpanProcessor` schedule delay, queue size, batch size, and export timeout.
- [OpenTelemetry Java — Manage Telemetry with SDK](https://opentelemetry.io/docs/languages/java/sdk/): `BatchSpanProcessor`, `SimpleSpanProcessor`, and SDK self-monitoring metrics.
- [OpenTelemetry — Configuration Types: BatchSpanProcessor](https://opentelemetry.io/docs/specs/otel/configuration/types/): queue/batch/timeout limits and defaults.
- [OpenTelemetry — OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): exporter timeout, retries, and exponential backoff.
- [OpenTelemetry — SDK Metrics Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/): queue, processor, and exporter self-monitoring metrics.