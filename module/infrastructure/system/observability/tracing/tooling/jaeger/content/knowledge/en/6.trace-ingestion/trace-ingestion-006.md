# Receiver Error Responses, Retry Mechanisms, and Sender Buffer Budgets

## Objectives and Context

An application is instrumented with OpenTelemetry, yet Jaeger does not show all expected traces. The cause can lie at several stages: the SDK did not create spans, the sampler dropped spans, the sender queue filled up, the exporter failed to connect, the Jaeger receiver rejected the request, the Jaeger pipeline failed to forward data, or storage encountered an error. To investigate accurately, you need to understand what receiver responses mean, when an exporter should retry, and how long the sender buffer can retain data.

Jaeger v2 ingests traces via OTLP and processes data through an OpenTelemetry Collector-based pipeline. On the application side, there is typically an OpenTelemetry SDK, a `BatchSpanProcessor`, and an OTLP exporter. The batch processor holds completed spans in a bounded queue; the exporter groups spans into OTLP requests and sends them to Jaeger. Upon errors, the exporter can retry according to OTLP policy. When the queue fills or the application terminates abruptly, unsent spans may be lost.

This lesson addresses four operational questions:

1. What types of responses does the receiver return, and what do they say about ingestion state?
2. Which errors are retryable, and which require configuration or data fixes?
3. How many spans can the sender queue hold, and how long an outage can it absorb?
4. How do you coordinate retries, batching, timeouts, and shutdown to minimize trace loss without causing excessive duplicate load?

## Trace Export Flow and Acknowledgment Boundaries

A typical flow:

```mermaid
flowchart LR
    APP[Application / instrumentation] --> SDK[OpenTelemetry SDK]
    SDK --> BSP[BatchSpanProcessor queue]
    BSP --> EXP[OTLP exporter]
    EXP -->|gRPC or HTTP| REC[Jaeger v2 OTLP receiver]
    REC --> PROC[Jaeger Collector pipeline]
    PROC --> STOREEXP[Jaeger storage exporter]
    STOREEXP --> DB[(Trace storage)]
```

Each boundary has its own state:

- **Span created:** instrumentation created and ended the span. If the sampler drops the span, it never enters the export queue.
- **Span enqueued:** `BatchSpanProcessor` placed the span into the SDK-side queue. This is an in-memory buffer within the application process.
- **Request sent:** the exporter transmitted an OTLP request over the network. The request may fail before reaching the receiver.
- **Receiver responds with success:** the receiver accepted the request according to the running pipeline's semantics. This does not automatically prove storage persisted the data durably.
- **Storage write succeeds:** the backend saved the trace and data is queryable within the backend's retention settings.

Do not collapse these states into a single notion of "sent". For example, the SDK might drop spans due to a full queue even while Jaeger is healthy; or the Jaeger receiver might accept a request while an asynchronous downstream stage has not yet finished writing to storage.

## Types of Responses from the OTLP Receiver

OTLP supports gRPC and HTTP. Over gRPC, the exporter receives a status code and response message. Over HTTP, the exporter receives an HTTP status code and an OTLP response body. Inspect the protocol, status, and response payload rather than only checking TCP connectivity.

### Full Success

When the receiver accepts every span in the request, it returns a protocol-level success response. This signals that the exporter can complete that request and remove the corresponding batch from its sending queue. However, post-response data guarantees depend on the Jaeger pipeline and exporter: if the pipeline uses queuing or background processing, the response may confirm ingestion into the pipeline rather than durable storage persistence.

### Partial Success

OTLP provides a `partial_success` response when the receiver accepts part of the payload and rejects the remainder. The response may include `rejected_spans` along with an `error_message` describing the reason. This distinction matters because some spans in the request were already accepted.

An OTLP exporter must not retry the entire request solely upon receiving `partial_success`: resending spans that were already accepted can create duplicates. Record the rejected span count, inspect the error message, and resolve the root cause in the data or configuration. Partial success is not equivalent to a transient error where the whole request was rejected.

### Transient Errors

Transient errors indicate that the request cannot be processed right now, but may succeed if retried later. Common examples include a temporarily overloaded receiver, rolling restarts, brief network interruptions, HTTP 503 from a gateway, or gRPC `UNAVAILABLE`. Depending on the exporter and transport, HTTP 429/502/503/504 or equivalent transport failures may be treated as retryable.

On transient errors, the exporter can retain the current request and retry with backoff. If the retry window expires or the sender queue fills before recovery, data can still be lost. Retries do not create infinite memory capacity.

### Permanent or Configuration Errors

Some errors cannot be fixed by resending the exact same request. Examples:

- Wrong endpoint, bad DNS, or port without an active receiver.
- Protocol mismatch, such as sending HTTP to a gRPC port.
- Invalid TLS certificate, CA, hostname, or authentication credentials.
- Malformed, invalid, or incompatible OTLP payload.
- Account lacking write permissions or endpoint blocked by policy.
- Component or signal unsupported by the receiver.

These errors require fixing the endpoint, protocol, certificates, permissions, or instrumentation. Continuous retries only waste CPU, network, and time while accelerating queue exhaustion.

### Quick Triage Table

| Response or Symptom | Interpretation | Appropriate Action |
|---|---|---|
| gRPC `OK` / HTTP 2xx without partial success | Request accepted | Verify further via metrics/exporter/storage and query the trace. |
| OTLP `partial_success` | Subset of spans rejected | Do not retry the whole batch; log `rejected_spans`, fix root cause, and inspect data. |
| gRPC `UNAVAILABLE` or HTTP 503 | Usually transient error | Retry with bounded backoff and jitter; monitor queues. |
| HTTP 429 | Rate-limited | Honor `Retry-After` if present; reduce send rate or increase ingestion capacity. |
| HTTP 400/415 or decode error | Invalid request or format | Fix payload, Content-Type, or protocol; do not blindly retry. |
| HTTP 401/403 | Authentication or authorization failure | Fix credentials, tokens, or policies. |
| Connection refused / DNS failure | Receiver unreachable | Check endpoint, DNS, port, Service, and listener; retries help only if truly transient. |
| Timeout where processing outcome is unknown | Indeterminate result | Retries may cause duplicates; cross-check trace ID/span ID and receiver logs/metrics. |

This is an operational triage guide, not a rigid lookup table for every exporter. Inspect your OTLP exporter implementation, exact status codes, and response bodies. A status like `RESOURCE_EXHAUSTED` might reflect temporary overload or a hard limit that cannot pass without configuration changes.

## Retries in the OTLP Exporter

Retries help bridge short disruptions like rolling restarts, brief network drops, or transient receiver overload. An OTLP-compliant exporter classifies errors to decide whether to retry. Transient errors may be retried; permanent errors and partial success responses must not be handled as unaccepted requests.

### Exponential Backoff and Jitter

If all failing clients retry immediately, they can hit a recovering receiver simultaneously and trigger another overload. Exponential backoff increases the wait interval after each failure; jitter adds randomness to spread out retry attempts.

Illustrative backoff progression with jitter:

```text
Initial send:       t = 0 s
Retry 1:            after ~1 s
Retry 2:            after ~2 s
Retry 3:            after ~4 s
Retry 4:            after ~8 s
...                 up to the retry/time budget limit
```

These numbers merely illustrate exponential growth; actual values depend on the exporter and its configuration. When an HTTP response includes `Retry-After`, the exporter can honor the server-supplied delay per protocol rules.

### Retry Time Bounds

Retries must be bounded. A request may be retried up to a maximum elapsed duration; once expired, the exporter returns an error to the caller or drops the request per implementation policy. This cap prevents a single batch from holding resources indefinitely.

Export timeouts and retry budgets are related but distinct:

- **Export timeout** caps the duration of an export attempt or export operation per the SDK API.
- **Retry budget / max elapsed time** caps total time spent retrying a single request.
- **Schedule delay** determines how long the batch processor waits to accumulate spans before exporting.
- **Queue capacity** caps the number of spans waiting in SDK memory.

Exact retry option names differ across languages and implementations. Do not assume all SDKs expose every retry parameter through identical environment variables. Check the exporter documentation for your application's language.

### Avoiding Duplicate-Inducing Retries and Load Amplification

If the receiver processed a request but the response was lost in transit, the exporter cannot tell whether the request was stored. Retrying may resend the same spans. OTLP does not provide universal exactly-once delivery across all ingestion paths and backends. Stable `trace_id`/`span_id` values help investigate and spot duplicates, though you should not assume every storage backend deduplicates identically.

When the receiver returns partial success, do not resend the entire batch because some spans were already accepted. When the receiver returns a clear transient error, retry with backoff. When the outcome is ambiguous due to a timeout or connection reset, weigh duplicate risks and check receiver metrics/logs to verify server-side state.

## Sender Queue in BatchSpanProcessor

`BatchSpanProcessor` (BSP) is the SDK component that accumulates finished spans before invoking the exporter. BSP typically includes a bounded queue, batch size, schedule delay, and export timeout. Spans enter the application's in-memory queue; a background worker dequeues them in batches and sends them out.

Standard OpenTelemetry environment variables commonly used include:

| Variable | Purpose | Common BSP Spec Default |
|---|---|---:|
| `OTEL_BSP_MAX_QUEUE_SIZE` | Maximum spans waiting in the queue | `2048` |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | Maximum spans per export batch | `512` |
| `OTEL_BSP_SCHEDULE_DELAY` | Maximum wait before exporting a scheduled batch | `5000` ms |
| `OTEL_BSP_EXPORT_TIMEOUT` | Timeout for exporting a batch | `30000` ms |

Individual SDKs may differ in support and configuration methods; check your language implementation. `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT` or `OTEL_EXPORTER_OTLP_TIMEOUT` controls the OTLP exporter timeout per the exporter spec and does not replace BSP's queue size or schedule delay.

### What Happens When the Queue Fills?

The queue is bounded so the application does not leak memory indefinitely when the receiver slows down or disconnects. If span creation exceeds export rate for long enough, the queue grows. Once the queue reaches capacity, BSP cannot accept more spans; new spans are typically dropped, and the SDK may emit warnings or metrics/logs depending on implementation.

This makes queue size an outage absorption budget. Increasing queue size absorbs larger bursts or longer outages, but consumes more RAM and does not fix a receiver that is permanently slower than the sender. If average export throughput stays below input span rate, any queue will eventually fill no matter how large.

### Batch Size Is Not Queue Size

`MAX_EXPORT_BATCH_SIZE` limits how many spans are dequeued into a single export call. `MAX_QUEUE_SIZE` limits total spans buffered inside BSP. For instance, a queue can hold 2048 spans while each export request carries at most 512 spans. Setting batch size equal to queue size can produce oversized requests, spike temporary memory, and increase processing latency when the receiver or network degrades.

Batch size should align with request size limits, average span size, throughput, and receiver capacity. Larger batches lower per-span overhead, but make requests heavier, increase latency, and widen the blast radius of a single failed export.

## Calculating the Sender Buffer Budget

Do not rely blindly on default queue sizes. Estimate peak span rate, target outage duration, residual export rate during degradation, and span size.

### Estimating Required Span Capacity

Let:

- \(\lambda\): rate of spans created and enqueued, in spans/second.
- \(\mu\): rate of spans the exporter can successfully send, in spans/second.
- \(Q\): number of span slots in the queue.
- \(T\): outage duration to absorb, in seconds.

If the receiver accepts zero data for duration \(T\), the queue needs at least:

\[
Q \geq \lambda T
\]

If the exporter still sends data, but slower than the incoming rate, the backlog grows at approximately:

\[
\Delta = \max(\lambda - \mu, 0)
\]

Approximate time until the queue fills:

\[
T_{full} \approx \frac{Q_{free}}{\lambda - \mu}
\quad \text{when } \lambda > \mu
\]

Where \(Q_{free}\) is the free slot count when the incident starts. This formula estimates average traffic; production sizing requires peak rates, burst factors, span size distributions, and safety margins.

### Queue Sizing Example

A service generates an average of 300 spans/second. To survive a 20-second OTLP outage assuming zero spans can be sent during that window:

\[
Q \geq 300 \times 20 = 6000\;\text{spans}
\]

The default 2048-span queue absorbs only about:

\[
T \approx \frac{2048}{300} \approx 6.8\;\text{seconds}
\]

This is a theoretical ceiling assuming an initially empty queue and no in-flight export batch. In practice, account for active batches, bursts, GC pauses, memory overhead, and other application queues.

### Memory Estimation

If the average in-memory size of a span inside the SDK is \(S\) bytes, raw span data in the queue requires approximately:

\[
M_{queue} \approx Q \times S
\]

For example, 6000 spans averaging 2 KiB each consume roughly 11.7 MiB of raw span data before accounting for object headers, attribute maps, allocator overhead, in-flight batches, and auxiliary structures. Actual RAM usage will exceed this naive product. Profile inside the real application and use high-percentile span sizes rather than low averages.

### Recovery Rate and Backlog Drain Time

Once Jaeger recovers, the exporter must send faster than span creation to shrink the queue. If export throughput is \(\mu\) and creation rate is \(\lambda\) with \(\mu > \lambda\), approximate time to drain backlog \(B\) is:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

For example, if the queue holds 6000 spans, the app continues creating 300 spans/second, and the exporter recovers to 900 spans/second:

\[
T_{drain} \approx \frac{6000}{900 - 300} = 10\;\text{seconds}
\]

If \(\mu \leq \lambda\), the backlog never drains. You must increase receiver/exporter capacity, shed span load cleanly, adjust sampling, or scale the backend. Enlarging the queue only postpones drops.

## Coordinating Queue, Retry, and Timeout

Queues, retries, and timeouts solve different problems. Queues absorb rate mismatches in memory; retries recover single-request transient errors; timeouts bound wait durations; batching reduces overhead. Tuning only one parameter while ignoring the others can still cause span loss.

| Parameter | Increasing It Helps | Trade-offs to Consider |
|---|---|---|
| Queue size | Retain more spans when the receiver slows down | Consumes more RAM; delays queue exhaustion without fixing sustained overload. |
| Batch size | Reduce request count and protocol overhead | Larger requests, higher peak memory, potential latency increase, and larger failure blast radius. |
| Schedule delay | Coalesce more spans before exporting | Increases latency before traces leave the application. |
| Export timeout | Allow longer export operations | Workers stay busy longer, backlogs grow, and shutdown takes longer. |
| Retry budget | Survive longer transient disruptions | Holds requests/resources longer; increases duplicate risk and drain time. |

A balanced operational configuration typically includes:

- A queue sized for the calculated target outage with explicit RAM bounds.
- A batch size smaller than queue size and within receiver request limits.
- A schedule delay aligned with tracing latency requirements.
- A timeout exceeding high-percentile normal export times, yet still bounded.
- Retries with backoff, jitter, and a time cap; never retrying permanent errors or partial success.
- Metrics and alerts for dropped spans, queue utilization, export failures, and receiver-refused spans.

## Application Flushing and Shutdown

When an application stops, BSP may still hold spans in its queue. SDKs expose `ForceFlush` and `Shutdown` operations (naming varies by language) to flush pending spans and close the provider. Invoke bounded shutdown on the graceful shutdown path before the process exits.

Illustrative Go example:

```go
ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()

if err := tracerProvider.Shutdown(ctx); err != nil {
    logger.Error("shutdown tracing provider", "error", err)
}
```

Integrate this snippet into your application's actual lifecycle. Shutdown can only attempt to flush queued spans within its allotted deadline. If the receiver is unreachable or the exporter exhausts its retry budget, unsent spans may still be lost. Never wait indefinitely during shutdown, as it blocks timely process termination.

In Kubernetes, `terminationGracePeriodSeconds` must allow the application to receive the stop signal, stop accepting new requests, flush telemetry, and exit. If the grace period is shorter than the export timeout or flush duration, the Pod may be killed before draining its queue. Coordinate shutdown deadlines, exporter timeouts, and orchestration grace periods together.

## Troubleshooting Span Loss from Sender to Jaeger

Investigate sequentially from source to receiver and storage:

1. **Are spans being created?** Confirm instrumentation runs, spans end, and the sampler keeps them.
2. **Does the queue accept spans?** Check BSP settings, dropped-span logs/metrics, and queue utilization if exposed by the SDK.
3. **Is the exporter sending?** Inspect endpoint, protocol, TLS, headers, timeouts, and retry errors.
4. **What does the receiver return?** Distinguish full success, partial success, transient errors, and permanent errors; record status/messages.
5. **Does the Jaeger pipeline process them?** Check processor filters/sampling, memory limiter, exporter queues, and storage write errors.
6. **Is the query reading correctly?** Verify service name, trace ID, time range, retention, and the backend queried.

Collector metrics that commonly help isolate issues:

| Metric | Question to Answer |
|---|---|
| `otelcol_receiver_accepted_spans` | How many spans did the receiver accept? |
| `otelcol_receiver_refused_spans` | How many spans did the receiver refuse? |
| `otelcol_exporter_sent_spans` | How many spans did the Jaeger exporter send/write successfully per component semantics? |
| `otelcol_exporter_send_failed_spans` | How many spans failed to export? |

Metric names and labels vary across bundled Collector framework versions. Inspect `/metrics` on your running image and correlate with component logs. On the application side, queue/drop metric names depend on the SDK and language; do not assume all SDKs emit identical metrics.

### Symptom and Remediation Matrix

| Symptom | Where to Check First | Action |
|---|---|---|
| Zero traces from a service | SDK, sampler, endpoint | Verify span creation, sampler retention, and exporter pointing to the Jaeger OTLP receiver. |
| Queue grows continuously | BSP queue, export rate, receiver latency | Check retry errors, receiver capacity, and batching; scale or shed load safely. |
| SDK reports queue full / dropped spans | BSP max queue size and process RAM | Recalculate queue budget; increase only if RAM and target outage justify it. |
| Frequent `UNAVAILABLE` / HTTP 503 errors | Receiver, network, overload | Apply backoff; check restarts, CPU/memory, connection limits, and storage backpressure. |
| Partial success with rejected spans | Receiver response and payload | Do not retry the whole batch; identify rejection cause and fix spans/attributes or limits. |
| HTTP 401/403 or TLS errors | Auth/TLS config | Fix credentials, CA, hostname, tokens, or policies. |
| Export timeout followed by possible duplicate traces | Return path and storage | Compare trace IDs/span IDs; evaluate retries after indeterminate outcomes. |
| Receiver accepted increases but UI lacks traces | Pipeline, storage exporter, query | Check processors, queue/export errors, storage aliases, retention, and time range. |
| Spans lost during restarts or deploys | SDK shutdown and orchestration grace period | Flush/shutdown with timeout; align grace period and monitor flush failures. |

## Example Application-Side BSP Queue Configuration

The following variables illustrate standard OpenTelemetry Batch Span Processor environment settings. Check which variables and units your language SDK supports.

```bash
export OTEL_BSP_MAX_QUEUE_SIZE=8192
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
export OTEL_BSP_SCHEDULE_DELAY=2000
export OTEL_BSP_EXPORT_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_TRACES_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

This example increases the queue to 8192 spans, caps export batches at 512 spans, and lowers schedule delay to 2 seconds. Values are illustrative for a hypothetical load; before applying, calculate RAM, peak span rate, target outage duration, and Jaeger's ingestion capacity. A 10-second timeout also does not force the exporter to hold requests indefinitely; implementation retry budgets remain separate bounds.

In Docker Compose, pass these variables to the application container generating spans, not only to the Jaeger container. BSP runs inside the sending process. The Jaeger receiver cannot enlarge an SDK's queue from the server side.

## Common Pitfalls

- **Retrying all errors:** configuration, authentication, or malformed payload errors will not resolve by resending.
- **Retrying partial success:** can duplicate spans already accepted by the receiver.
- **Treating receiver success as durable storage:** pipelines with queues or async batching may acknowledge before the backend finishes writing.
- **Growing queues without budgeting RAM:** each process holds thousands of spans; multiple replicas multiply total memory demand significantly.
- **Setting batch size equal to queue size:** oversized requests raise temporary memory usage and blast radius on failure.
- **Ignoring recovery drain rate:** if post-outage export throughput does not exceed span creation rate, backlogs never clear.
- **Skipping shutdown flushes:** in-RAM queues are wiped when a process is killed.
- **Confusing SDK queues with Collector queues:** the two buffers live in different processes with separate limits and backpressure behavior.
- **Assuming exactly-once delivery:** timeouts after server-side processing can still cause retries and duplicates.

## Operational Checklist

- [ ] Identified the exact SDK, BSP, and OTLP exporter used by the sender.
- [ ] Captured receiver response statuses and partial success details.
- [ ] Restricted retries to transient errors with backoff/jitter and time bounds.
- [ ] Prevented full-request retries on partial success responses.
- [ ] Sized the queue based on peak span rate and target outage duration.
- [ ] Estimated queue RAM using real span sizes plus overhead.
- [ ] Verified post-recovery export rate exceeds incoming span rate.
- [ ] Tuned batch size, schedule delay, and export timeout to SLOs and receiver capacity.
- [ ] Invoked ForceFlush/Shutdown with an explicit deadline during graceful shutdown.
- [ ] Monitored dropped/refused spans, exporter failures, queue depth, and storage health.
- [ ] Verified test traces by trace ID in the Jaeger UI.

## Takeaways

Receiver responses reveal OTLP request status, distinguishing full success, partial success, transient errors, and permanent errors. Only transient errors warrant retries, using backoff, jitter, and time caps. Partial success must not trigger full-batch retries because part of the batch was already accepted.

On the sender side, BatchSpanProcessor buffers spans in a bounded in-RAM queue. Queue size determines outage absorption, batch size controls spans per export, and timeouts/retry budgets cap wait duration. Size queues around peak span rate, outage targets, span size, and post-recovery drain capacity. Finally, flush cleanly on shutdown and monitor metrics across both sender and Jaeger to pinpoint the exact layer dropping data.

## References

- [OpenTelemetry Protocol – OTLP Specification](https://opentelemetry.io/docs/specs/otlp/): response semantics, partial success, and protocol export behavior.
- [OpenTelemetry Protocol – Exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): retries, timeouts, backoff, and OTLP exporter settings.
- [OpenTelemetry SDK – Batch Span Processor](https://opentelemetry.io/docs/specs/otel/trace/sdk/): queue, batch size, schedule delay, export timeout, and shutdown.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, backpressure, and Collector protection limits.
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): ingestion acknowledgments, storage exporter queues, and durability limits.
- [Jaeger v2 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): receiver/exporter metrics and ingestion error tracking.
