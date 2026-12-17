# Dead-Letter Pipelines for Retaining Rejected Spans in Supported Configurations

In an OpenTelemetry pipeline, some spans may be rejected because the data is invalid, fails validation rules, or cannot be forwarded to the backend. If a processing component discards spans without keeping a copy, operators are often left only with error logs or dropped-item counters. A **dead-letter pipeline (DLQ)** is a separate processing path that retains rejected data alongside failure metadata for investigation and replay after remediation.

With Jaeger v2, understand the limits of this concept clearly: Jaeger builds on the OpenTelemetry Collector architecture, yet has no universal DLQ that automatically captures every rejected span across all receivers, processors, and exporters. The ability to route bad data to a DLQ depends on the component, version, and where errors can be classified. When Jaeger or the Collector lacks a component supporting error routing, you can place an OpenTelemetry Collector Contrib gateway in front to validate, split traffic, and ship quarantined data to a dedicated backend.

A DLQ does not replace a retry queue. Retry queues hold data to reattempt sending when errors may be transient; dead-letter pipelines retain data classified as unprocessable along the main path or past its retry policy. Both mechanisms serve distinct purposes and can be used together.

## What Types of Errors Can Enter a Dead-Letter Pipeline?

Before designing a DLQ, classify errors by the stage where they occur. Not every error can become a DLQ span.

| Scenario | Examples | Feasibility of routing to DLQ |
| --- | --- | --- |
| Span decoded but fails validation | Missing required resource attribute, malformed attribute value, span outside accepted schema | Routable if the validation component emits a classification and retains the span |
| Span rejected by policy | Unauthorized tenant, un-onboarded service, span size exceeding business limits | Routable prior to a filter/drop step if supported by the component |
| Processor intentionally filters | Dropping health-checks or unneeded spans | Route to DLQ only if policy mandates keeping copies; standard filters drop without creating DLQ records |
| Exporter hits transient error | Backend timeout, network reset, 429, or 503 | Prefer retries and queues; route to DLQ only after retry exhaustion if supported by the exporter |
| Exporter hits permanent error | Mapping conflict, write permission denied, incompatible payload | May require quarantine, provided a component catches the error and can route the item |
| Receiver cannot parse request | Corrupted protobuf, malformed HTTP body, gRPC decode failure | Usually cannot be routed as a span because no span object was created; requires logging/request capture or transport-layer DLQ if supported |
| Process crash or node loss | Collector OOM, node power loss | Not a routable rejection; requires persistent queues, source replay, or other recovery mechanisms |

Crucially, **a span with status ERROR does not mean the span was rejected**. A span recording a business error or HTTP 500 is still valid telemetry and usually belongs in Jaeger. Never route all ERROR spans to a DLQ.

## How Does a DLQ Differ from Retry Queues and Filters?

| Mechanism | Purpose | Where is data held? | Next action |
| --- | --- | --- | --- |
| Retry | Reattempt when errors may recover | Exporter memory or queue | Resend to the same backend |
| Persistent sending queue | Retain items across certain restarts | Disk/volume storage | Resume sending when backend recovers |
| Filter/drop | Intentionally discard telemetry per policy | Usually no copy retained | Record metrics/logs of dropped counts |
| Dead-letter | Isolate items unable to proceed down the main path | Dedicated topic, queue, or storage | Investigate, fix data, or perform controlled replay |

An item in a retry queue is still considered pending. An item in a DLQ has been classified to leave the main path. If retries expire and the exporter has no mechanism to forward failed items elsewhere, data may be dropped after logging/recording metrics; never assume the Collector automatically builds a DLQ.

## Where to Place a Dead-Letter Path in a Jaeger v2 Pipeline

A DLQ is most effective at a boundary where data has already been decoded into spans and carries enough context for classification. For example, a gateway receiving OTLP from applications can:

1. Receive and decode OTLP.
2. Validate resources, span attributes, and tenant rules.
3. Attach rejection reasons to span metadata or an envelope.
4. Route valid spans to Jaeger.
5. Route rejected spans to a separate quarantine backend.

~~~mermaid
flowchart TD
    A["Application / OTLP"] --> B["Collector gateway: receiver"]
    B --> C["Validation / classification"]
    C --> D{"Span valid?"}
    D -->|"Yes"| E["Main path"]
    E --> F["Jaeger v2 storage pipeline"]
    F --> G[("Trace storage")]
    D -->|"No, decoded"| H["Dead-letter route"]
    H --> I[("Kafka topic / quarantine storage")]
    I --> J["Investigate and fix root cause"]
    J --> K["Controlled replay pipeline"]
    K --> E
    B -. "Request unparseable" .-> L["Transport error log / source replay"]
~~~

Jaeger v2 continues serving as the trace backend and Query service. The gateway performs classification before data enters Jaeger, while the DLQ stores spans disallowed from the main path. This also keeps the DLQ independent of whether Jaeger Query can read rejected spans.

### Components Must Support Routing Data

To route a span to a DLQ, the pipeline needs one of the following capabilities:

- A processor or connector capable of classifying spans and forwarding them to another pipeline.
- A custom processor able to emit error outcomes while preserving the payload needing quarantine.
- A specific exporter/receiver with a documented dead-letter mechanism.
- A gateway able to fork data before a filter or potentially rejecting step.

Not every OpenTelemetry Collector component provides callbacks or separate outputs for failed data. A processor returning an error can halt the pipeline or return an error upstream; it does not automatically emit a DLQ copy.

Furthermore, Jaeger v2 includes only the receivers, processors, connectors, and exporters compiled into your distribution. Just because a component exists in OpenTelemetry Collector Contrib does not mean it is bundled in the Jaeger image. Inspect the component catalog of your exact binary. If a routing connector or Kafka exporter is absent, deploy an OpenTelemetry Collector Contrib gateway containing those components and forward valid traces to Jaeger over OTLP.

## Routing Classified Spans to a Kafka DLQ

A common pattern attaches a **dlq.reason** attribute to decoded spans that fail validation, then uses a routing connector to split spans across two pipelines. The example below illustrates wiring pipelines in a Collector distribution that includes the routing connector and Kafka exporter:

~~~yaml
connectors:
  routing/dlq:
    table:
      - statement: route() where attributes["dlq.reason"] != nil
        pipelines: [traces/quarantine]
    default_pipelines: [traces/jaeger]

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

  kafka/dlq:
    brokers: ["kafka:9092"]
    topic: otel-traces-dlq
    encoding: otlp_proto

service:
  pipelines:
    traces/intake:
      receivers: [otlp]
      exporters: [routing/dlq]

    traces/jaeger:
      receivers: [routing/dlq]
      exporters: [otlp/jaeger]

    traces/quarantine:
      receivers: [routing/dlq]
      exporters: [kafka/dlq]
~~~

This is an architectural example for Collector Contrib with the routing connector and Kafka exporter. It assumes an upstream validation stage before routing has already tagged spans needing quarantine with **dlq.reason**; that validation stage may be a custom processor or a component suited to your rules. No universal validation processor automatically attaches this attribute for every failure.

In the example, the routing connector sends only tagged spans to **traces/quarantine**; remaining spans proceed to **traces/jaeger**. Verify OTTL syntax, pipeline names, exporter encoding, and capabilities of your exact deployed Collector version before use. If the Jaeger image lacks these components, place routing in a separate gateway.

### Why Tag with Rejection Reasons?

Do not use **status.code == ERROR** as a DLQ condition. Status ERROR describes the outcome of the instrumented operation; it does not describe a pipeline failure.

Use a dedicated attribute or envelope, for example:

| Field | Example | Purpose |
| --- | --- | --- |
| **dlq.reason** | **missing_service_name** | Why the span was rejected |
| **dlq.stage** | **resource_validation** | Component that detected the failure |
| **dlq.timestamp** | Quarantine timestamp | Measure dwell time in the DLQ |
| **dlq.policy_version** | **trace-policy-v4** | Identify which policy version applied |
| **service.name** | **checkout-api** | Span origin service |
| **trace_id / span_id** | Span identifiers | Log correlation and replay |

If the DLQ backend supports a separate envelope, store operational metadata in the envelope rather than mutating original span contents. If you must attach attributes to the span itself, clearly document them as gateway-added metadata and strip them before replaying into Jaeger if you do not want DLQ attributes appearing in main traces.

## Preserving Data When Writing to a DLQ

A dead-letter record needs enough information for operators to understand why the span was quarantined and decide whether to fix or discard it.

Retain:

- OTLP payload or decoded span representation preserving trace ID, span ID, parent span ID, timestamps, events, links, resource, and scope attributes.
- Rejection reason and the component name that produced it.
- Receipt time, quarantine time, and pipeline/configuration version.
- Origin or tenant identifier where permitted for storage.
- Replay attempt count and DLQ processing state.
- Correlation IDs or request IDs needed for log correlation, if allowed by data policy.

Never store tokens, passwords, authentication headers, or sensitive business payloads merely for debugging convenience. Traces can inherently contain personal or customer data; the DLQ also requires encryption, access controls, auditing, and retention.

### Store Raw Payloads or Decoded Spans?

Both approaches serve different purposes:

- **Decoded spans** are convenient for routing, filtering, searching, and replaying into OTLP. This applies only when the receiver successfully parsed the request.
- **Raw request bytes** are useful when the receiver could not parse the payload, though they cannot be processed as spans until encoding/schema errors are fixed and decoding succeeds. Storing raw bytes requires capture at a proxy or specialized receiver; standard Collector pipelines do not automatically emit every failed request as a DLQ record.

When using a Kafka topic for decoded spans, **otlp_proto** keeps a compatible OTLP representation so consumers can re-read it cleanly. If using a custom envelope, version the schema and specify how payloads and error metadata are stored together.

## Handling Exporter Errors: Retry First, Dead-Letter When Classifiable

When the Jaeger storage exporter cannot write to the backend, the cause may be transient or permanent:

| Error group | Examples | Handling approach |
| --- | --- | --- |
| Transient | Timeouts, network resets, 429, 503 | Retry with backoff and bounded queues |
| Prolonged infrastructure | Backend disconnected, cluster overloaded | Persistent queue if supported by exporter; alert on queue and disk |
| Configuration | Wrong endpoint, TLS or credential errors | Fix configuration and continue retrying if data is still retained |
| Permanently invalid data | Mapping conflicts, incompatible documents | Quarantine item if a component can identify and route failing items |
| Queue full | Backend slower than buffer capacity | Backpressure, shed ingest, or scale capacity; avoid silent drops |

A retry queue is not automatically a DLQ. With an exporter supporting **retry_on_failure** and **sending_queue**, items can be held in the queue for a period of time. Once retries expire, exact behavior depends on exporter and version; some configurations return errors or drop items after emitting telemetry. Call it a DLQ only when a dedicated destination exists where payloads are saved and can be read/replayed.

Example retry/persistent queue configuration for an OTLP exporter supporting exporter-helper:

~~~yaml
extensions:
  file_storage/trace_queue:
    directory: /var/lib/otelcol/trace-queue

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    sending_queue:
      enabled: true
      storage: file_storage/trace_queue
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/trace_queue]
~~~

This is an example of a durable queue for retries, not a DLQ. Declare the extension under `service`, mount the directory on a durable volume, and verify the actual exporter supports sending queues. Items already written to a persistent queue can recover across restarts; spans still sitting in batch processors or upstream buffers can still be lost.

## Retaining Filtered Spans Without Losing Evidence

Filter processors are often used to drop unwanted spans, such as health checks or out-of-scope telemetry. If you want to retain dropped spans for policy auditing:

1. Define filter conditions before deployment.
2. Route or fork spans to quarantine prior to the filter/drop step.
3. Record the reason and policy version.
4. Send only valid copies to Jaeger trace storage.
5. Periodically review the DLQ to tune policies or confirm those spans can be deleted.

Once a filter drops spans without emitting a separate output, a downstream DLQ cannot recover them. Place the fork point before the drop step. Do not route all health checks or ERROR-status spans into a DLQ if they represent valid telemetry operations teams still want to observe.

## Redrive: Replaying Spans After Fixing the Root Cause

A DLQ is useful only when paired with an operational and replay workflow. Redrive is the process of reading records from the DLQ, rechecking conditions, fixing metadata if required, and resending them into the main pipeline.

A safe workflow:

1. Sample the DLQ and group by **dlq.reason**, service, pipeline version, and timestamp.
2. Identify the root cause: instrumentation, schema, policy, backend, or configuration.
3. Fix the root cause and test with a few records in staging.
4. Confirm payloads still preserve original trace IDs/span IDs and timestamps.
5. Replay in small batches with rate limiting and monitor outcomes.
6. Track replay state, attempt counts, and success/failure results.
7. Records that continue failing must return to quarantine or stay in an investigable failed state; never create infinite replay loops.

### Avoiding Duplicates During Replay

A span may have written successfully to Jaeger while the acknowledgement was lost before reaching the gateway. The gateway may treat the attempt as failed and replay it. Systems must therefore tolerate at-least-once delivery and handle duplicates per backend or pipeline semantics.

Do not assume every storage exporter guarantees exactly-once. During replay, preserve original trace IDs/span IDs and timestamps to aid identification; avoid generating fresh span IDs for the same operation. Verify backend duplicate-write behavior and consider replay state/idempotency keys at the DLQ orchestration layer.

### Replays Must Not Bypass Sampling or Validation

Before returning spans to Jaeger:

- Re-run validation under current policy rules.
- Confirm resource and semantic attributes have been fixed.
- Check sampling and filters to see whether the spans would be dropped again.
- Avoid accidentally leaking quarantine metadata into main traces.
- Retain indicators showing the span came from replay to distinguish it during investigations.

If the failure came from a receiver unable to parse raw OTLP, fix encoding/schema or the client first before decoding and replaying. Never replay raw bytes into a traces pipeline as though they were already valid spans.

## Managing DLQ Capacity and Lifecycle

A DLQ cannot hold data indefinitely. Enforce capacity limits, retention, alerts, and workflows for aging records.

| Property | Design question |
| --- | --- |
| Capacity | How many records or GB can be retained? |
| Retention | How long are DLQ records kept before deletion or archiving? |
| Throughput | What are peak DLQ write and replay rates? |
| Partition/key | Is ordering needed by tenant, service, or trace ID? |
| Consumer | Who or which app owns triaging and replaying? |
| Back-pressure | When the DLQ fills, does the gateway block, reject, or drop? |
| Monitoring | Who receives alerts when the DLQ grows or stalls? |
| Access control | Who is permitted to read payloads and replay data? |

Kafka topics can use time/size retention and replication factors. Object storage may suit archiving large payloads. A queue with proper acknowledgements and consumer offsets can support record-processing workflows. Choose the backend based on throughput, replayability, ordering, security, and recovery goals.

Continuous DLQ growth usually signals an unresolved root cause. Simply raising retention or capacity postpones the problem and increases cost.

## Monitoring the Dead-Letter Pipeline

Monitor at least:

- Spans routed into the DLQ grouped by **dlq.reason**.
- DLQ ratio relative to total received spans.
- Pending record count, oldest record age, and growth rate.
- Replay attempts, replay successes, and failures.
- Kafka/quarantine storage write errors, retries, and full-queue events.
- Topic/volume utilization and remaining time before capacity is exhausted.
- Spans dropped at filters or exporters without being routed.

Specific metrics depend on connectors, exporters, and backends. If components do not expose DLQ metrics, add telemetry at the gateway/consumer or monitor queues/topics directly. Do not rely solely on error log counts, as log sampling or rate limits can hide actual scale.

## Diagnosing When Spans Are Rejected Without Appearing in the DLQ

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Spans filtered yet DLQ stays empty | Route placed after filter/drop | Move quarantine branch ahead of drop step |
| Span validation fails without DLQ records | Validation component only returns error without emitting DLQ output | Check whether component supports error routing or needs custom processor/gateway |
| Malformed OTLP requests leave no spans in DLQ | Receiver failed to decode request | Check transport logs, source replay, or dedicated raw request capture |
| DLQ has spans without reasons | Metadata not attached before routing | Add **dlq.reason**, **dlq.stage**, and policy version |
| ERROR spans sent to DLQ by mistake | Used status ERROR as rejection criteria | Separate business errors from pipeline/validation errors |
| Exporter times out yet DLQ does not grow | Retry queue holding items or exporter lacks dead-letter support | Inspect retries, queues, and retry-exhaustion semantics |
| DLQ grows yet cannot be replayed | Incompatible payload/schema or consumer | Check encoding, versions, and decode workflow |
| Replay produces multiple copies | At-least-once delivery without duplicate control | Preserve trace/span IDs, track replay state and idempotency |
| DLQ fills up | Consumer stopped or error rate exceeds processing speed | Alert on capacity, fix root cause, and tune backpressure |

## Verification Exercise in a Test Environment

You can test a DLQ pipeline with a routing connector and Kafka exporter in Collector Contrib:

1. Generate a valid span without **dlq.reason**; confirm it reaches Jaeger.
2. Generate a test span tagged by the validation stage with **dlq.reason=missing_service_name**; confirm it routes to the quarantine topic.
3. Verify the DLQ record preserves original trace ID, span ID, timestamps, and attributes.
4. Generate a span with status ERROR and no **dlq.reason**; confirm it still goes to Jaeger.
5. Temporarily stop Kafka; observe exporter retries/queues and pipeline response.
6. Restart the gateway while items sit in the persistent queue; verify queued items recover per configuration.
7. Fix the validation rule, replay one DLQ record, and confirm the trace appears in Jaeger.
8. Replay the same record again to observe duplicate handling.
9. Send an unparseable OTLP request; confirm it does not automatically appear as a DLQ span without dedicated transport capture.

Test outcomes must cleanly distinguish data routed to the DLQ, data held in retry queues, and data rejected by the receiver prior to decoding.

## Best Practices

- Clearly define which errors require quarantine and which only need retries or filtering.
- Never treat span status ERROR as a rejected span.
- Design DLQs only with components and versions that genuinely support routing/capturing failed data.
- Place validation and routing ahead of filter/drop steps if copies must be preserved.
- Use a separate Collector Contrib gateway if your Jaeger v2 distribution lacks required routing connectors or exporters.
- Distinguish receiver request-parse failures from post-decode span errors.
- Save payloads alongside reason, stage, timestamp, and policy version.
- Never assume a retry queue is a DLQ or that OTLP success means storage commit.
- Protect the DLQ with authentication, encryption, RBAC, auditing, and retention.
- Bound capacity, replay rates, and retry counts to avoid loops or overloading Jaeger.
- Preserve original trace IDs/span IDs on replay and tolerate potential duplicates.
- Monitor DLQ rates, oldest record age, replay successes/failures, and capacity.
- Test valid spans, validation rejections, exporter outages, receiver parse failures, and restarts.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector Contrib – Routing Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/routingconnector)
- [OpenTelemetry Collector Contrib – Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Protocol – OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
