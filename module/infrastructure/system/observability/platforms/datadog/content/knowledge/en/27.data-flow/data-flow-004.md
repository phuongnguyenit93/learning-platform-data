# Propagating Context Through Message Headers

When a producer pushes a message into a broker, the active context in the producer's memory does not automatically appear inside the consumer. Without propagating metadata alongside the message, Datadog may show both services operating independently without connecting the causal relationship between them. The consumer's logs may also fall under a new trace, making root-cause analysis and data-path tracking much harder.

This lesson in the **Data Flow** chapter guides you on propagating context through message headers to support APM and Data Streams Monitoring (DSM), while keeping business IDs distinct. The primary example uses a producer–broker–consumer model and Kafka concepts; transports such as RabbitMQ, SQS, or Pub/Sub require their corresponding carriers and integrations. Queue names, messages, and IDs in this lesson are illustrative data, not outputs from a real system.

## 1. Understand Which Boundaries Context Must Cross

```mermaid
flowchart LR
    A[Source request or job] --> B[Producer creates message]
    B -->|Inject context into carrier| C[Broker stores and delivers message]
    C -->|Message with metadata| D[Consumer extracts context]
    D --> E[Process, log, and call downstream]
    E -->|Inject context for next step| F[Subsequent message if any]
```

The critical boundary is **in-process context** being serialized into **metadata traveling with the message**, and then restored into a processing-scoped context at the consumer. Trace context is not propagated by sharing a thread, using the same service name, or placing two applications in the same cluster.

A message may wait a long time, the consumer may be in a different language, the broker may redeliver, or multiple consumers may receive the same event. The propagation contract must withstand all of those, rather than working only in an immediate send-and-receive demo.

An edge on a topology map or a log sharing the same event ID is only partial evidence. You need to verify that the carrier survives transport, extraction works properly, and the consumer creates new spans/checkpoints correctly.

## 2. Separate Three Context Layers

| Layer | Purpose | Management |
| --- | --- | --- |
| Trace context | Links relationships between spans/traces and carries related tracing metadata | Compatible propagator/instrumentation |
| DSM pathway context | Tracks the data path and checkpoints for DSM | Datadog SDK/DSM instrumentation |
| Business IDs | Identifies events, workflows, causation, and safe duplicate handling | Application event contract |

A Trace ID does not replace an event ID. One event can be delivered multiple times, each with its own processing span. A workflow may also span multiple traces by design while still needing a stable business correlation ID.

Pathway context is not another name for `traceparent`. Injecting W3C Trace Context alone does not automatically generate full DSM checkpoints. Conversely, seeing DSM topology does not prove every log and APM trace has been linked across the request.

Baggage is a separate mechanism for propagating application properties, not a dumping ground for all event metadata. Select each property based on need, compatibility, and data boundaries.

## 3. Prefer Supported Instrumentation

Before writing manual inject/extract code, verify the combination of engine, client library, language, tracer, and Agent version. A supported broker does not mean every wrapper, alternative SDK, or callback style is instrumented identically.

With Datadog, trace propagation is typically handled by the SDK when automatic instrumentation supports the call path. Kafka DSM uses message headers to carry context; support depends on the library and version. [Datadog: Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/), [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Record a matrix before implementation:

```text
Producer: language / tracer / client library / version
Transport: broker and message format
Consumer: language / tracer / client library / version
Trace propagation format injected/extracted:
DSM: automatic checkpoints or manual instrumentation required
Intermediate bridges, connectors, or relays:
```

A library that sends messages through a different API than the one the integration hooks into may go uncovered. Verify using a real message in a lab, not merely by checking whether the process loaded the tracer.

Do not add manual producer/consumer spans and checkpoints alongside automatic instrumentation without knowing what is already present. Duplicate instrumentation can clutter timelines, inflate telemetry volume, and miscount work.

## 4. A Carrier Holds Metadata, Not a Universal Format Across Brokers

A carrier can be Kafka headers, AMQP properties/headers, SQS message attributes, or Pub/Sub attributes. They differ in value types, field names, duplicate-key support, and size limits.

| Transport | Items to verify |
| --- | --- |
| Kafka | Header values are byte arrays; multiple headers can share the same key |
| RabbitMQ/AMQP | Value types in headers/properties and the client's read path |
| SQS | Message attributes differ from system attributes; count limits apply |
| Pub/Sub | How the SDK and consumer map attributes |
| Bridge/connector | Which metadata is preserved, renamed, or stripped |

The Kafka Header API supports adding, retrieving all, retrieving the last header, and removing by key; a carrier is not always a simple single-value dictionary. [Apache Kafka: Headers API](https://kafka.apache.org/40/javadoc/org/apache/kafka/common/header/Headers.html).

SQS separates message attributes from the body and system attributes. Integrations may pack context in a transport-specific way, so do not copy a Kafka mapping directly onto SQS. [AWS: SQS message metadata](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-message-metadata.html).

The word "headers" in this lesson refers to the carrier role. In practice, use an official adapter or write getters/setters matching the types required by your chosen SDK.

## 5. Trace Context Requires Matching Formats on Both Sides

If one side injects a format the other side cannot extract, the message is still processed, but tracing breaks. Choose the format at producer/consumer level and verify intermediate hops. Do not rely on defaults remembered from an older version.

W3C Trace Context uses fields like `traceparent` and `tracestate` for standardized tracing metadata. Hypothetical value to recognize its shape:

```text
traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
```

Never hardcode this value across messages. The propagator must generate/update it from an active span context per valid rules. `tracestate` has its own syntax and vendor entries; do not modify it with arbitrary string concatenation. [W3C: Trace Context](https://www.w3.org/TR/trace-context/).

Datadog also supports other propagation formats. Do not convert a hex trace ID into a decimal number and drop bits or related metadata for "compatibility." Use the SDK/propagator and language-supported configuration.

If injecting multiple formats during a migration period, ensure they represent a consistent context. Two header sets carrying two different contexts can lead to unexpected parent/link selection; document precedence and verify per version.

## 6. Producer: Inject After Having Context for the Send

Conceptual flow for one message:

```text
producer_scope = start create/send step per chosen instrumentation
try:
    message = build body and business IDs
    headers = create dedicated carrier, preserving allowed app headers
    propagator.inject(send_step_context, headers, appropriate_setter)
    if manually instrumenting DSM:
        record produce checkpoint using supported DSM API
        let API place pathway context into carrier
    send message with client
    record send status per client/broker outcome
finally:
    close scope per instrumentation lifecycle rules
```

This is pseudocode, not runnable API code. With asynchronous send clients, producer span completion may tie to a callback/ack per the integration rather than when the call returns. Do not hold a send span open until the consumer finishes just to simulate a relationship.

Each carrier must belong to its corresponding message; avoid using a global mutable map reused across concurrent sends. Metadata from a previous message can accidentally link independent workflows.

Preserve application headers and tracing headers under an explicit contract. Never wipe all headers just to inject a new field, and do not append stale trace headers repeatedly on retries without understanding integration setter behavior.

## 7. Consumer: Extract Before Processing and Close Scope Afterward

Pseudocode for handling a message:

```text
remote_context = valid_extract_from_message_or_empty_context
processing_scope = start consumer step with chosen parent/link relationship
try:
    activate context of this processing step
    if manually instrumenting DSM:
        record consume checkpoint using this message's carrier
    run business logic
    write logs within active context
    if emitting next message:
        inject from new emit step, do not reuse stale context manually
    settle/ack per business processing contract
finally:
    close processing scope and restore previous context
```

Do not default to using whatever context happens to be on the worker thread as the parent when a message lacks headers. A thread pool may retain leftover context from earlier work if scopes were not cleaned up properly. Base context and ambient context must be handled intentionally per instrumentation rules.

Missing or invalid headers should normally break telemetry linkage per designed policy rather than causing the business handler to drop valid messages. Distinguish propagation parse errors from message schema or auth errors; they do not share the same handling.

The scope must close on success, exception, and cancellation paths alike. Context leaking into the next message is worse than a split trace because it fabricates false relationships that look valid.

## 8. Async Context Is the Second Boundary After the Carrier

Extracting headers properly is not enough if the consumer hands work off to an executor, future, coroutine, or reactive pipeline and context fails to follow. Then the receive span may link to the producer while processing logs and downstream calls fall into a separate trace.

Separate two concerns:

1. **Carrier propagation:** the message carries context from one process to another.
2. **In-process propagation:** the message's context stays attached across all related processing tasks.

Use supported async capture/restore mechanisms or async instrumentation. Never copy a trace ID manually into a global variable or shared logger to patch lost context. At every task boundary, know which context is active and when it must be restored.

If one worker processes multiple messages concurrently, each message needs an independent scope. Calling `activate` once outside a poll loop can accidentally attach every message to one parent, especially when a batch contains multiple sources.

Verify with interleaved messages from independent sources, not just sequential single messages. Confirm that logs and downstream calls for A never inherit B's context when A stalls or throws an exception.

## 9. Trace Context and Business IDs Need Separate Contracts

A hypothetical set of application metadata:

```text
event_id: evt-lab-0007
correlation_id: workflow-lab-0003
causation_id: evt-lab-0006
schema_version: 2
```

These are application-defined conventions, not mandatory Datadog headers. They can live in the envelope/body or carrier per the event contract. If a field must exist durably for business checks, never depend on whether tracing is enabled.

An event ID identifies a logical event. A broker delivery ID, Kafka offset, or receipt handle has its own scope and lifecycle; they do not automatically substitute for an event ID across transports. A correlation ID links a workflow; a causation ID can point to the direct event that triggered the new event.

Idempotency must rely on business contracts and appropriate storage/state. A Trace ID is not a reliable deduplication key across deliveries or redrives. Turning off sampling or changing tracing must never alter the correctness of message processing.

Do not create a metric series for every event/correlation ID. Use logs, traces, or business stores for detailed ID lookups, and keep metric tags within controlled cardinality.

## 10. DSM Requires Pathway Context and Checkpoints

Data Streams Monitoring tracks flows across queues and services. On the manual instrumentation path, the produce checkpoint API injects context into the carrier; the consume checkpoint reads message context to link the path and prepare for subsequent produces. [Datadog: Manual DSM instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

Do not invent a header named "pathway" and expect DSM to recognize it. Pathway context is data managed by the SDK/API; treat it as opaque and use the right carrier adapter. Never decode and guess-edit timestamps or hashes.

With auto-instrumented libraries, verify DSM enablement settings and supported versions rather than adding redundant checkpoints. With unsupported libraries or transports, implement the language's manual API, record produce/consume at the right boundaries, and verify both topology and metrics.

Broker metrics such as lag or throughput can still appear even if cross-message context is broken. They are useful, yet they do not replace proof that DSM linked the producer→consumer path. Linked APM also does not automatically validate DSM; verify each objective separately.

## 11. Bridges and Connectors Easily Drop Metadata

Messages may pass through HTTP→queue relays, connectors, stream processors, or forwarding services. Each component needs an explicit contract: preserve allowed carriers when forwarding the original message unchanged, or extract and create context for a new processing step and output message.

Do not check only the initial producer and final consumer. Safely inspect header names and types at each boundary in a lab to pinpoint where loss occurs. Sensitive values or full baggage do not need to be printed to logs just to verify whether a header exists.

Common mistakes include serializers copying only body/key, wrappers constructing a new record without copying headers, gateway allowlists stripping fields, String/Binary mapping mismatches, and consumers failing to request needed message attributes.

When a service genuinely processes and emits a new event, use send-step instrumentation from the current processing context. Copying old trace headers verbatim can hide the intermediate step or assign incorrect relationships. For true passthroughs, preserve the carrier per agreed integration and trust boundaries.

## 12. Encoding, Case Sensitivity, and Duplicate Headers Must Be Specified

A text carrier and a byte-array carrier require proper encoding conversions for text fields. Never call `toString()` on a byte array and emit the object representation instead of its contents. For SDK-generated opaque data, use the getter/setter required by the API.

HTTP header rules do not carry over automatically to every broker. A transport may be case-sensitive or permit multiple values per key; adapters must follow the integration. Do not lowercase all header names and values if values must remain intact.

When keys repeat, know which value the extractor uses or whether it treats duplicates as invalid. Setters must behave intentionally on re-injection. Do not keep calling `add` unboundedly on a record reused across retries.

If an allowlist keeps `traceparent` while dropping `tracestate`, baggage, or the required DSM carrier, only partial features may connect. Keep/drop lists must be based on the propagator and data policy, not on whichever headers happened to appear in a single test run.

## 13. Retries, Redeliveries, and Re-Publishing Have Different Lifecycles

| Scenario | How to think about context | What to keep separate |
| --- | --- | --- |
| Broker redelivers the same message | Message still carries its stored creation context | Each processing run is a new attempt/span |
| Client retries sending after failure | Follows client/instrumentation semantics | Avoid reusing mutable carriers improperly |
| Consumer publishes to a retry queue | New produce step under current processing context | Event ID/attempt and idempotency policy |
| DLQ redrive/replay much later | May need a new trace and link per support | Do not rewrite history as if it never failed |

Do not reuse an old processing span ID across deliveries. Trace relationships and sampling still follow library rules, yet attempts must remain distinguishable in logs/telemetry.

Retries are not automatically safe just because context survived. Business side effects may already have completed before a timeout or lost ack. Event IDs, idempotency, and outcome state must be checked independently of whether traces link.

Replays after long periods may fall outside original trace retention. Maintain durable business correlation IDs, and choose continuation versus link/new trace based on goals and integration behavior. Do not promise that every multi-day workflow will always render as a single tree in the UI.

## 14. Fan-Out: One Source, Multiple Branches

One message may be processed by multiple independent subscriptions or consumer groups. Branches sharing a creation context does not mean they run sequentially or that the first consumer is the parent of the next consumer.

```mermaid
flowchart LR
    P[Event producer] --> B[Topic or exchange]
    B --> C1[Billing consumer]
    B --> C2[Analytics consumer]
    B --> C3[Notification consumer]
```

Each branch must extract from the message it receives, create its own processing scope, and carry the right service identity. Multiple consumers reading the message is no reason to overwrite a shared header with the last branch's context.

Track each branch's outcomes and corresponding business goals. A producer ack succeeding does not prove all consumers finished; one branch failing also does not mean the other branches failed.

When reading throughput or DSM end-to-end latency, identify which path/branch you are viewing. Fan-out can make total branch processing executions exceed emitted events, so do not sum them and label the total as unique events.

## 15. Batching and Fan-In Require Multi-Source Relationships

A batch receive can contain messages from multiple traces. Never pick the first message's context as the parent for all remaining messages just to get one contiguous trace. If messages are processed independently, keep carriers and scopes per message.

A processing step that genuinely aggregates multiple messages cannot have multiple parents in a single-parent span model. Span links can represent associations with multiple creation contexts; parent/link choices depend on instrumentation, ambient context, and processing design. [OpenTelemetry: messaging span conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/).

Batch sends also require knowing which context represents each message and which span represents the shared send operation. Do not share one business ID across an entire batch if the contract requires independent events.

Bound link counts and metadata according to library, batch size, and cost constraints. If every fine-grained link cannot be kept, document the coverage level. Do not stuff an array of thousands of trace IDs into baggage or metric tags to bypass model limits.

## 16. Baggage Is Workflow Metadata, Not a Data Store

Baggage is independent of Trace Context and carries application properties. It can traverse many hops, so each key needs a clear purpose, size limit, and retention/stripping policy. [W3C: Baggage](https://www.w3.org/TR/baggage/).

For example, a bounded-cardinality property such as workload tier can be useful within an approved internal boundary. Never put passwords, tokens, emails, order contents, or real customer IDs into baggage just for convenient searching.

Baggage does not automatically become a span tag or log field in every SDK, and being propagated does not mean it should become a metric dimension. Add only needed observation fields through controlled mappings.

At untrusted boundaries or leaving the organization, baggage/context may need stripping per policy. Validate sizes, key counts, and invalid values. Tracing data is not proof of identity or business authorization; never use an unauthenticated tenant or baggage header to make authorization decisions.

## 17. Transport Limits and Envelope Contracts

Headers have count, size, and type limits. Added context still consumes transmission and storage resources; a small body does not guarantee the message stays within limits if metadata grows too large.

Do not hardcode one transport's full header layout onto another transport. For example, an SQS integration may pack Datadog data into a dedicated carrier attribute, unlike Kafka storing individual headers. Consumers must read the right structure and request the matching attributes per SDK. [Datadog: propagation across message queues](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/#additional-use-cases).

If a transport lacks headers or a bridge cannot preserve metadata, you need a versioned envelope with matching instrumentation support. Changing the body alters the event contract: legacy consumers, signatures, schemas, and downstream systems can all be affected. Never cram context into production payloads to patch tracing without checking compatibility.

Fallback behavior when context is missing must preserve message correctness. Telemetry should reveal which source lost propagation; it must never become a reason to silently drop business data.

## 18. Do Not Confuse Sampling and Retention with Propagation

Sampling context can travel with a trace so components share relevant hints; it does not guarantee every span will be ingested, retained, or displayed. Collector/export behavior and retention also affect whether a trace can be found.

A consumer log showing the right trace ID while the producer trace can no longer be found may stem from retention or sampling, not only lost headers. A trace splitting right at consume points toward extraction, format, or scope—yet you should still inspect the actual carrier.

DSM has separate goals and data pipelines. Do not infer from a dropped trace that pathway metrics must be absent, or from DSM topology that every APM span must exist. Verify each telemetry signal against its own criteria.

Do not estimate processing success rates by counting visible traces without knowing coverage baselines. Use proper business/broker metrics and document counts, sampling, and redeliveries.

## 19. Verify Carriers Boundary by Boundary

A verification checklist can include:

| Checkpoint | Evidence to collect | What to avoid |
| --- | --- | --- |
| Before send | Carrier populated from real send-step context | Hardcoding a fixed `traceparent` |
| After serialize/bridge | Required field names, types, and entries remain intact | Checking only body/key |
| On consumer receive | Extractor sees the exact carrier on that message | Pulling from stale thread context |
| Inside handler | Logs and downstream calls share the right scope | Using a global context |
| Subsequent message | New produce step links the right relationship | Blindly copying all old headers |
| After error handling | Context is closed/restored cleanly | Leaking into the next message |

In a lab, you can log header presence, types, or lengths along with approved correlation IDs. Avoid dumping full header contents in production. A payload dump can expose baggage and internal metadata.

Record tracer/client versions alongside inject/extract settings. Behavior verified on one version pair must be re-verified when changing libraries, wrappers, connectors, or message formats.

## 20. Scenario: Consumer Receives Data, Yet Topology Is Disconnected

Suppose both producer and consumer show metrics, and each service's APM shows requests/spans, yet no cross-topic link appears. An intermediate bridge constructs a new record from key and body only, dropping headers.

How to isolate: confirm the producer injected context, inspect the carrier before and after the bridge, then verify the consumer extracts from the actual received record. If headers disappear at the bridge, update mapping within approved bounds and re-verify. Do not increase sampling to fix metadata that never reached the consumer.

If APM links yet DSM stays broken, inspect DSM enablement, checkpoints, and the pathway carrier separately. If DSM links yet logs land in a different trace, inspect log injection and async scopes in the consumer. Separate symptoms by layer instead of saying "context doesn't work."

After fixing, test messages with headers, messages without headers, retries, and two interleaved workflows. One happy-path message succeeding does not prove the bridge will not leak context or drop metadata in another batch.

## 21. Scenario: Every Message Suddenly Belongs to the Same Trace

A producer creates a header map outside a loop, injects once, and reuses it across every event. Or a consumer activates the first message's context outside its batch loop. Data renders as one giant trace with false relationships.

Inspect carrier and scope lifecycles. Each independent message needs context from its own create/send step; each processing attempt needs the scope defined by instrumentation. Never reuse the same span ID to tag every execution.

Test two independent source events A and B concurrently, letting A stall and B finish first. Then have A throw an error and process C on the same worker. Logs and downstream calls for B and C must retain their own relationships without inheriting A's context from thread or map reuse.

Fixing this requires restoring context ownership, not renaming spans. If a carrier is modified after the client already serialized or made headers read-only, injection may silently fail; place hooks at the supported send boundary.

## 22. Hands-On Practice in a Lab Pipeline

Prepare an instrumentable producer, test topic/queue, and consumer. Use synthetic data and a bounded message count, and never reset offsets, redrive DLQs, or purge real queues to collect samples.

### Step 1: Write the Contract

Record transport/client/version, tracing format, DSM checkpoint source, app IDs, headers preserved across bridges, and size limits. Choose auto or manual for each layer, avoiding double instrumentation.

### Step 2: Send a Single Event

Use real tracer context. Observe the carrier at approved boundaries, receive at the consumer, and confirm span/log/downstream linkage. Check DSM topology/pathway separately if that is a lab goal.

### Step 3: Test Missing and Malformed Context

A lab message missing headers or holding invalid values must follow expected telemetry policy without linking to a prior message. Confirm business payloads still follow independent validation and authorization.

### Step 4: Test Concurrency and Async

Send two independent workflows and dispatch processing across workers as in the real app. Trigger a controlled exception on test data, then process the next message. Confirm context restores cleanly across all branches.

### Step 5: Test Retry, Fan-Out, or Batching

Pick one pattern used in your real system. Separate logical event from delivery attempt; verify parent/link semantics per instrumentation, ensure headers do not bloat over retries, and confirm checkpoints are not duplicated.

### Step 6: Conclude and Document Limitations

Stop the test producer, confirm no stray tasks remain, turn off extra debug settings, and clean up unnecessary lab configs. Record trace, DSM, and business results separately. Unsupported segments must be documented explicitly rather than hand-drawn into diagrams.

## 23. Propagation Contract Handoff Template

```text
Pipeline:
  Producer -> broker/bridge -> consumer:
  Transport/client/tracer/Agent versions:

Context:
  Trace formats injected/extracted and precedence:
  DSM auto/manual, produce/consume checkpoints:
  Business contract event/correlation/causation IDs:

Carrier:
  Metadata storage location, types/encoding, duplicate key policy:
  Bridge preserve/transform rules, size limits:
  Baggage allowlist and trust boundaries:

Scope:
  Producer/consumer span lifecycle:
  Async capture/restore, batch/fan-out/link semantics:
  Retry/redelivery/replay and idempotency:

Evidence:
  Single message, missing/invalid header, two interleaved workflows:
  APM/logs, DSM, and business outcomes:
  Sampling/retention, unverified segments:

Operations:
  Owner, post-upgrade verification steps, and rollback/cleanup plan:
```

Context propagation succeeds when the right metadata travels with the right message, the consumer establishes an appropriate processing scope, and context never leaks into other work. Trace context, DSM pathways, and business IDs each serve distinct roles; verifying each layer connects observability data while keeping pipeline behavior accurate.