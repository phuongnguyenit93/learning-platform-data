# Chunk Payload Serialization in Spring Batch Remote Chunking

In remote chunking, the Spring Batch manager reads data and builds chunks, then sends each chunk over a message broker to workers in other JVMs or machines for processing. **Payloads must be serialized (encoded into bytes) on the sending side and deserialized (reconstructed) on the receiving side.** If both sides do not agree on structure, data types, versions, and message headers, workers may fail to read chunks, the manager may fail to recognize replies, or jobs may get stuck during retries/restarts.

This lesson belongs to the **Remote Chunking Middleware** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its goal is to understand exactly what must travel over the request/reply path, distinguish Java serialization from JSON/Avro/Protobuf, configure safe converters, control chunk sizes, support version upgrades, measure bottlenecks, and handle duplicate/failed messages in a distributed architecture. Illustrated APIs are based on **Spring Batch Integration 5.2.x** and Spring AMQP 3.x; verify compatibility when using other versions.

## 1. Where Does Serialization Sit in Remote Chunking?

Summary flow:

```mermaid
flowchart LR
    R["Manager ItemReader"] --> C["Create ChunkRequest<Invoice>"]
    C --> S["Serialize / message converter"]
    S --> Q[("Broker request queue")]
    Q --> D["Deserialize / validate schema"]
    D --> W["Worker ItemProcessor + ItemWriter"]
    W --> X["Create ChunkResponse"]
    X --> S2["Serialize reply"]
    S2 --> Q2[("Broker reply queue")]
    Q2 --> D2["Deserialize reply"]
    D2 --> A["Manager correlates chunk and updates step"]
```

Distinguish two things:

1. **Spring Messaging `Message<?>`**: carries `payload` and `headers` inside the application; `MessageChannel` passes messages between Spring Integration endpoints.
2. **Broker message**: has a `byte[]` body plus broker-protocol metadata (content type, message ID, correlation ID, delivery mode, headers, etc.). Adapters/gateways and `MessageConverter` convert application payloads to broker bodies and back.

Switching a `MessageChannel` from `DirectChannel` to `QueueChannel` does not introduce cross-machine serialization. Both channels can operate purely inside the same JVM. **The serialization boundary normally sits at the adapter/gateway communicating with the broker**, or at a transformer explicitly configured before/after the adapter.

## 2. What Do ChunkRequest/ChunkResponse Actually Contain?

Spring Batch Integration provides message types with built-in semantics:

| Type | Key fields in 5.2.x | Role |
| --- | --- | --- |
| `ChunkRequest<T>` | `sequence`, `items: Chunk<? extends T>`, `jobId`, `stepContribution` | Sends the slice of data the manager wants a worker to process |
| `ChunkResponse` | `sequence`, `jobId`, `stepContribution`, `status`/`successful`, `message`, `redelivered` | Reports chunk processing outcome back to the manager |
| `StepContribution` | Counters and step contribution metadata for the chunk | Merges processing results with manager metadata |
| `MessageHeaders` | Correlation, content type, type ID, trace ID, etc., when used | Message routing, decoding, and observability |

`ChunkRequest` and `ChunkResponse` in Spring Batch 5.2 implement `java.io.Serializable`; `Chunk` and `StepContribution` also belong to a Java-serializable object graph. However, **implementing `Serializable` is not a guarantee that Java serialization's byte layout is stable across library versions or safe to accept from external inputs**.

Conceptual illustration of a request and reply (not the default RabbitMQ/JMS wire body):

```json
{
  "type": "chunk.request",
  "schemaVersion": 1,
  "jobId": 7821,
  "sequence": 17,
  "items": [
    {"invoiceId": 101, "amount": "125000.50"},
    {"invoiceId": 102, "amount": "42000.00"}
  ],
  "stepContribution": "<framework metadata encoded per contract>"
}
```

```json
{
  "type": "chunk.reply",
  "schemaVersion": 1,
  "jobId": 7821,
  "sequence": 17,
  "successful": true,
  "stepContribution": "<framework chunk result>"
}
```

**Note:** `jobId` and `sequence` are not decorative fields. The manager needs them to match replies to requests, maintain statistics, and know which chunks have responded. Never send only the item list while dropping protocol metadata. The field `jobId` shown here comes from `ChunkRequest` in 5.2; do not assume it always equals every application-defined business `runId`.

## 3. Which Serialization Strategy Should You Choose?

| Encoding | Pros | Cons / risks | Best suited for |
| --- | --- | --- | --- |
| **Java native serialization** | Can serialize the `ChunkRequest`/`ChunkResponse` graph directly when all items support it | Coupling to Java classes/versions, larger payloads, deserialization risks, hard to debug/interop | Homogeneous and **tightly controlled** Java environments, demos, or vetted systems |
| **JSON + versioned DTO** | Easy to inspect, cross-language, stable API contracts | Must define DTOs, convert `ChunkRequest/Response` both ways, manage types/schemas | Services needing independent upgrades and clear auditing |
| **Avro + schema registry** | Disciplined schema evolution, typically more compact than JSON | Adds schema pipeline and adapters; still must map to Spring Batch APIs | Many consumers, high volume, centralized governance |
| **Protobuf** | Compact size, stable field tags, controlled compatibility | Requires `.proto`, codegen, null/precision handling, bridging to `ChunkRequest/Response` | Constrained networks/brokers, strict format contracts |
| **Custom binary** | Tunable for specific business payloads | Easy to omit metadata, hard to maintain and secure | Only when benchmarks prove value and compatibility tests exist |

**Key decision point:** choosing JSON/Avro/Protobuf for **application DTOs** does not mean dropping in `Jackson2JsonMessageConverter` will automatically deserialize every Spring Batch object properly. `ChunkRequest` holds `Chunk` and `StepContribution`, which carry framework types and lifecycles. To use custom wire DTOs, you need a **bidirectional bridge** that preserves the exact fields expected by the manager and worker builders; otherwise you are building a custom protocol that is no longer natively compatible with `RemoteChunkingManagerStepBuilder` / `RemoteChunkingWorkerBuilder`.

## 4. Java Serialization: Understand Its Limits Before Using It

Spring AMQP's `SimpleMessageConverter` can handle `Serializable`, encoding objects as `application/x-java-serialized-object`. For this to work, **every item in the chunk and every referenced object must be serializable**. Any non-serializable field can throw `NotSerializableException` right on outbound send.

An illustrative Java DTO:

```java
import java.io.Serial;
import java.io.Serializable;
import java.math.BigDecimal;

public record InvoiceItem(long invoiceId, BigDecimal amount)
        implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;
}
```

Never put a `DataSource`, `Connection`, `EntityManager`, Spring bean, capturing lambda, transaction context, or lazy JPA proxy graph inside `InvoiceItem`. Ship **the data workers need to process**, not the manager's runtime resources.

`serialVersionUID` only supports Java serialization version checking; it **does not** guarantee that field/class/package changes across deployments are safe. Nor does it mitigate gadget-based deserialization vulnerabilities: **never deserialize native Java objects from queues where untrusted parties can publish**. Enforce publish/consume permissions, class filtering/input restrictions, and prefer a safer data format whenever possible.

### Local Probe to Catch Non-Serializable Fields

The snippet below only illustrates serializing a DTO from a trusted in-JVM source (not decoding untrusted broker messages):

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;
import java.io.Serializable;

public final class LocalSerializationProbe {

    public static byte[] encodeTrustedObject(Serializable value)
            throws IOException {
        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
             ObjectOutputStream output = new ObjectOutputStream(buffer)) {
            output.writeObject(value);
            output.flush();
            return buffer.toByteArray();
        }
    }
}
```

This probe catches serialization issues early before deploying workers, but **it does not replace broker integration tests** and must never justify unrestricted deserialization.

## 5. Designing a Versioned JSON Envelope

An operationally clean approach is defining a fixed **wire DTO**, decoupled from JPA entities and framework internals. For example, suppose the manager sends two invoices:

```json
{
  "schemaVersion": 1,
  "messageType": "INVOICE_CHUNK_REQUEST",
  "jobRunId": "billing-2026-11-26-A",
  "sequence": 17,
  "items": [
    {"invoiceId": 101, "amount": "125000.50"},
    {"invoiceId": 102, "amount": "42000.00"}
  ]
}
```

And the worker replies:

```json
{
  "schemaVersion": 1,
  "messageType": "INVOICE_CHUNK_REPLY",
  "jobRunId": "billing-2026-11-26-A",
  "sequence": 17,
  "successful": true,
  "writtenCount": 2,
  "errorCode": null
}
```

This is an **illustrative application-defined protocol**, not a payload directly compatible with Spring Batch Integration out of the box. The two DTOs above **omit full `StepContribution` and framework `jobId` metadata**. When using standard builders, you must build a bridge preserving those values (or use a converter that safely encodes/decodes the full framework objects), rather than swapping converters and dropping fields.

### 5.1. Explicitly Typed DTOs, Avoiding External Class-Name Deserialization

```java
package com.example.batch.wire;

import java.math.BigDecimal;
import java.util.List;

public record InvoiceWireItem(long invoiceId, BigDecimal amount) {}

public record InvoiceChunkRequestV1(
        int schemaVersion,
        String messageType,
        String jobRunId,
        int sequence,
        List<InvoiceWireItem> items) {}

public record InvoiceChunkReplyV1(
        int schemaVersion,
        String messageType,
        String jobRunId,
        int sequence,
        boolean successful,
        long writtenCount,
        String errorCode) {}
```

For these `public` types to compile in Java, place each record in its **own `.java` file**; they are combined in one block above for readability. `BigDecimal` preserves monetary precision instead of converting through `double` and introducing rounding errors.

### 5.2. JSON Codec with ObjectMapper and Validation

```java
import com.example.batch.wire.InvoiceChunkRequestV1;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class InvoiceChunkJsonCodec {

    private static final int MAX_CHUNK_ITEMS = 500;
    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024; // 1 MiB demo

    private final ObjectMapper mapper = new ObjectMapper();

    public byte[] encode(InvoiceChunkRequestV1 request)
            throws JsonProcessingException {
        validate(request);
        byte[] bytes = mapper.writeValueAsBytes(request);
        if (bytes.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Chunk payload too large");
        }
        return bytes;
    }

    public InvoiceChunkRequestV1 decode(byte[] bytes)
            throws JsonProcessingException {
        if (bytes == null || bytes.length == 0
                || bytes.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Invalid payload size");
        }
        InvoiceChunkRequestV1 value =
                mapper.readValue(bytes, InvoiceChunkRequestV1.class);
        validate(value);
        return value;
    }

    private static void validate(InvoiceChunkRequestV1 value) {
        if (value == null
                || value.schemaVersion() != 1
                || !"INVOICE_CHUNK_REQUEST".equals(value.messageType())
                || value.jobRunId() == null
                || value.jobRunId().isBlank()
                || value.sequence() < 0
                || value.items() == null
                || value.items().isEmpty()
                || value.items().size() > MAX_CHUNK_ITEMS
                || value.items().stream().anyMatch(item ->
                        item == null || item.invoiceId() <= 0
                                || item.amount() == null)) {
            throw new IllegalArgumentException("Invalid chunk envelope");
        }
    }
}
```

This example operates on an **application-defined DTO**, not a converter for standard `ChunkRequest`. In production, expand validation for monetary bounds, string lengths, required fields, message-type checks, and nesting depth limits; configure Jackson for the record/version style in use. If the codec is shared across threads, keep the configured `ObjectMapper` immutable during execution.

The 1 MiB and 500-item caps are **illustrative thresholds**, not Spring Batch or RabbitMQ defaults. Actual thresholds depend on item size, broker limits, network latency, and worker resources. Check body size **before** allocating large buffers where possible, and align broker/reverse-proxy limits accordingly.

## 6. Bridging Wire DTOs and ChunkRequest/ChunkResponse

To use `RemoteChunkingManagerStepBuilder` and `RemoteChunkingWorkerBuilder` directly, both ends must see **properly typed framework objects** inside each process boundary. Bridge design:

```mermaid
flowchart TD
    A["Spring Batch manager builds ChunkRequest"] --> B["Map request: Framework → Wire DTO"]
    B --> C["Serializer: JSON bytes + schemaVersion"]
    C --> D[("Message broker")]
    D --> E["Deserializer JSON → Wire DTO"]
    E --> F["Map request: Wire DTO → ChunkRequest"]
    F --> G["Spring Batch worker ChunkHandler"]
    G --> H["Map reply: ChunkResponse → Wire DTO"]
    H --> I["Serialize reply → broker"]
    I --> J["Deserialize and map → ChunkResponse"]
    J --> K["Manager merges reply into step"]
```

**Fields that must be preserved when mapping:**

1. **Job/step identity per Spring Batch protocol**, mapped back to the waiting job.
2. **Chunk sequence**: never assign a fresh random sequence on retry.
3. **Item list and data types**: no dropped records, altered numeric precision, enum mismatches, or timezone shifts.
4. **`StepContribution`** including counters, `ExitStatus`, and fields the manager uses to update state; never replace it arbitrarily with a single `writtenCount`.
5. **Result and error details**: success/failure flag, status, message, and redelivery metadata if logic depends on it.
6. **Transport control headers**: content type, message type identifier, correlation/tracing, reply routing; these may live in broker properties.

The `InvoiceChunkRequestV1` DTO in Section 5 carries only business fields, so it needs either additional protocol fields for metadata or a reliable encoding of `StepContribution`. If you cannot accurately map those internal classes, **do not treat Section 5's JSON design as a drop-in replacement**. In that case, either keep the standard Spring Batch protocol with compatible converters across a homogeneous Java version, or build custom remote processing around explicit DTOs outside the builders.

## 7. Message Converters in Spring AMQP and Spring Integration

In a RabbitMQ flow, there are typically at least two conversion layers:

- **Spring Messaging ↔ AMQP message**: Spring Integration's inbound/outbound adapters.
- **Java object ↔ `byte[]`**: `org.springframework.amqp.support.converter.MessageConverter` used by the adapter/template/container.

Spring AMQP 3.2 provides `SimpleMessageConverter` supporting strings, bytes, and Java serialization, and `Jackson2JsonMessageConverter` supporting JSON with type mapping. When using JSON, keep converter configuration consistent across **manager outbound, worker inbound, worker outbound reply, and manager inbound reply**. One direction decoding properly does not prove the reverse direction is configured correctly.

Example restricted type-alias configuration for a **custom envelope DTO** in Spring AMQP 3.x:

```java
import java.util.Map;

import com.example.batch.wire.InvoiceChunkReplyV1;
import com.example.batch.wire.InvoiceChunkRequestV1;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceMessageConverterConfig {

    @Bean
    Jackson2JsonMessageConverter invoiceEnvelopeConverter() {
        DefaultClassMapper mapper = new DefaultClassMapper();
        mapper.setIdClassMapping(Map.of(
                "invoice-request-v1", InvoiceChunkRequestV1.class,
                "invoice-reply-v1", InvoiceChunkReplyV1.class));
        mapper.setTrustedPackages(
                "com.example.batch.wire", "java.util", "java.lang");

        Jackson2JsonMessageConverter converter =
                new Jackson2JsonMessageConverter();
        converter.setClassMapper(mapper);
        return converter;
    }
}
```

In production, **type mapping is only one layer of defense**; also restrict who can publish to queues, enforce TLS, cap payload sizes, validate schemas, and disable overly broad polymorphic deserialization. Never use `trustedPackages("*")` or unrestricted default typing on untrusted inputs.

**Important point:** the converter bean above only configures how **application DTOs** are converted. To use it with remote chunking builders, wire the bidirectional transformer/bridge from Section 6 and configure the converter on both outbound `RabbitTemplate` and inbound containers/adapters. Defining a converter bean without injecting it into the endpoints does not guarantee it is used.

## 8. Headers, Content-Type, and Conversion Errors

Suppose a worker receives a valid JSON body whose `contentType` header says `application/x-java-serialized-object`. The adapter may try the wrong decoder, pass `byte[]` instead of `ChunkRequest`, or throw `MessageConversionException` before `ItemProcessor` ever runs.

Metadata to govern:

| Attribute | Example | Role |
| --- | --- | --- |
| `contentType` | `application/json` or `application/x-java-serialized-object` | Selects the decoder |
| `type ID` / alias | `invoice-request-v1` | Selects an allowlisted DTO |
| `schemaVersion` | `1` | Decouples schema versioning from Java class names |
| `correlationId` | `jobRunId + sequence` or protocol-stable value | Matches replies to requests |
| `messageId` | Per-publish UUID | Useful for tracing; does not replace a business idempotency key |
| `delivery mode` | Persistent (broker-dependent) | Supports broker durability; does not guarantee business commit |
| `traceId` | Cross-process trace ID | Observes latency, decoder failures, and redeliveries |

**Do not reinvent Spring Batch's internal headers without knowing the exact contract.** With a custom bridge, decide explicitly whether to rely on dedicated correlation headers or `jobId/sequence` inside the payload, then test out-of-order requests and replies.

When using Spring Integration AMQP, the default header mapper may not propagate every custom header. Verify manager outbound → broker → worker inbound and worker outbound → broker → manager inbound with integration tests rather than assuming from config files.

## 9. Treating Deserialization Errors as a Distinct Operational Failure Class

Message conversion errors typically occur **before chunk business code executes**. If the broker infinitely requeues the same malformed payload by default, one message can trap the system in a failure loop.

| Failure | Example | Handling |
| --- | --- | --- |
| `NotSerializableException` | DTO holds an `EntityManager` or proxy field | Send flat data only; test serialization before outbound send |
| Wrong content type | JSON labeled as Java serialized object | Standardize converters and properties on both sides |
| Unknown type ID | Alias unrecognized by worker | Maintain versioned type mappings and compatibility policies |
| Unknown schema version | Producer sends v2 while consumer supports v1 | Fail cleanly, route to DLQ/quarantine, deploy compatibly |
| Payload exceeds limit | Chunk too large | Reduce chunk size, enforce body caps, monitor memory |
| Invalid field | Missing ID or bad amount format | Validate, reject, log sanitized diagnostics |
| Malicious polymorphic payload | Type metadata requests an unexpected class | Block disallowed types, lock down publish permissions |
| Reply mismatches request | Lost sequence/jobId or wrong response type | Enforce correlation and bidirectional bridge logic |

A **poison message** is a message that fails repeatedly because its content is invalid. It differs from transient network/DB errors. Classify failures accordingly:

- **Non-retryable:** unsupported `schemaVersion`, malformed payload, allowlist violation, or expired message. Reject/quarantine/DLQ—never requeue infinitely.
- **Retryable:** transient broker disconnect, DB timeout, rate limiting. Use bounded retries with backoff and monitoring.

In AMQP, error handling in `inboundAdapter`/listener containers depends on `AcknowledgeMode`, `errorChannel`, and error handlers. Never assume every exception automatically lands in a DLQ: configure dead-letter exchanges/queues, retry policies, attempt limits, and ACK/NACK behavior explicitly.

## 10. How Does Serialization Affect Performance?

Serialization can consume significant CPU and heap at high chunks/sec. Very small chunks incur heavy per-request/reply overhead; overly large chunks raise latency, retry blast radius, and GC pressure.

Illustrative sizing:

```text
Workload:           1,200,000 invoices
chunkSize=100       => ~12,000 request chunks
chunkSize=500       => ~2,400 request chunks
chunkSize=1,000     => ~1,200 request chunks
```

Reducing request count does not increase throughput indefinitely: each message grows larger, workers hold longer transactions, redeliveries reprocess more work, and brokers enforce frame/message size limits.

**Metrics to measure in both request and reply directions:**

1. Encode and decode time p50/p95/p99 (ms/message).
2. Serialized body size median/p95/max (bytes).
3. CPU, allocation rate, GC pauses, and heap usage on manager and workers.
4. Queue depth, message age, publish latency, unacked counts, and DLQ counts.
5. Successfully committed items/sec; deserialization error, retry/redelivery, and timeout rates.
6. End-to-end duration from manager request send to matching reply receipt.

**Fair benchmarking:** hold dataset, business logic, worker count, and broker topology constant; vary only the serializer or `chunkSize` per run, and verify data correctness afterward. Measure both cold start and warm runs if startup/classloading skews results.

### Should You Compress Messages?

JSON/GZIP compression reduces network bytes at the cost of extra CPU, memory, and decompression time. Enable it only when measurements show network or broker payload size is the bottleneck. If enabled, send appropriate `contentEncoding` metadata, enforce agreement on both sides, and set a **decompressed size limit** to guard against decompression bombs. Do not compress small payloads by default just because you can.

## 11. Schema Evolution and Rolling Deployments

Manager and workers are rarely upgraded at the exact same instant. During a rolling deployment, a queue may hold messages from the old version while a new worker consumes them (or vice versa).

Design principles:

| Wire schema change | Typical compatibility | Control |
| --- | --- | --- |
| Add optional field with default | Can be backward-compatible if decoders ignore unknown fields and the new field is optional | Test producer v2 → consumer v1 |
| Rename `invoiceId` to `id` | Can break old consumers looking up the key | Use versioned aliases/transforms |
| Change amount from decimal string to float | Loses precision and breaks semantics | Keep decimal strings or exact decimal schema |
| Drop `sequence` field | Breaks correlation | Never drop if the bridge relies on it |
| Add new enum value | Older consumers may reject it | Define unknown-enum handling policy |
| Change Java class/package with native serialization | Frequently throws `ClassNotFoundException`/`InvalidClassException` | Keep versions aligned or move to stable wire DTOs |

**Rolling upgrade checklist:**

1. Define v1/v2 compatibility and test the matrix: old manager ↔ new worker and new manager ↔ old worker.
2. Include an explicit `schemaVersion` in the body or metadata; reject unknown versions cleanly.
3. Never mutate the meaning of existing fields; for breaking changes, introduce a new message type or separate queue/consumer.
4. Establish maximum message retention in queues and a drain/replay policy.
5. When changing schemas, deploy consumers capable of reading both versions before producers emit the new version.
6. Remove legacy version compatibility only after confirming old queues/retention have drained.

## 12. Retry/Restart: Serialization Must Preserve Chunk Determinism

Suppose a worker commits chunk 17 and crashes before sending its reply. The broker redelivers the request, possibly to another worker. If the converter/deserializer produces a slightly different item representation than the original payload (due to schema mapping, rounding, or timezones), **idempotency keys may fail to match**, causing duplicates or altered outputs.

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Database
    M->>B: Publish chunk #17 (schema v1)
    B->>W: Deliver payload
    W->>W: Decode + validate
    W->>D: Commit business data
    Note over W: Crash before reply/ACK
    B-->>W: Redeliver same payload
    W->>W: Decode + deduplicate
    W-->>B: Consistent reply / safe duplicate handling
```

Therefore:

- Keep **the same schema and semantics** on redelivered messages; never mutate monetary values/datetimes or generate fresh IDs inside a decoder.
- Derive idempotency keys from **durable business identifiers**, optionally combined with `runId` and item/chunk keys under clear rules. A broker `messageId` can change on republish and is not a reliable uniqueness key.
- Workers must return replies carrying matching sequence/job IDs and contributions; never fake an "OK" response when merely rejecting a message.
- If stale replies arrive after a manager restart, validate the current job/execution context before accepting them.
- With custom wire formats, never let a new release decode an old message differently without an explicit migration policy.
- Log diagnostics on deserialization failure, but **never log full payloads containing PII, tokens, or financial data**.

**Serialization does not provide exactly-once.** Brokers can provide at-least-once delivery; end-to-end correctness still relies on transaction boundaries, idempotent writers, consumer ACKs, and manager checkpoints.

## 13. Security Considerations in Serialization

Batch serialization handles high volumes of business records, often including personal data. Protect payloads both in transit and at rest in queues:

- **Minimize transmitted data:** send only fields workers need; avoid full entities with lazy graphs or unused sensitive fields.
- **Broker permissions:** enforce per-queue producer/consumer ACLs by environment; block unrelated services from publishing arbitrary chunks.
- **Encryption in transit:** use TLS between applications and brokers; evaluate encryption at rest per infrastructure policy.
- **Deserializer hardening:** explicit DTO classes, allowlisted type IDs, no unrestricted default typing, and limits on payload size and object depth.
- **Integrity checks:** leverage transport authentication; if tampering across untrusted hops is a threat, consider HMAC/signatures with proper key management and canonical encoding.
- **Avoid leaking payloads in logs/DLQs:** mask/truncate error excerpts, enforce retention on failed messages, and restrict DLQ access.
- **Dependency hygiene:** keep Spring AMQP/Jackson patched and alert on deserialization or parse anomalies.

## 14. Pre-Production Serialization Testing Workflow

**Codec unit tests:** verify round-trip fidelity and validation with your exact DTOs. JUnit 5 example using `InvoiceWireItem`/`InvoiceChunkRequestV1` and the codec from Section 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;

class InvoiceChunkJsonCodecTest {

    private final InvoiceChunkJsonCodec codec = new InvoiceChunkJsonCodec();

    @Test
    void roundTripPreservesIdsAndDecimal() throws Exception {
        var original = new InvoiceChunkRequestV1(
                1, "INVOICE_CHUNK_REQUEST", "billing-run-001", 17,
                List.of(
                        new InvoiceWireItem(101, new BigDecimal("125000.50")),
                        new InvoiceWireItem(102, new BigDecimal("42000.00"))));

        var decoded = codec.decode(codec.encode(original));

        assertEquals(original, decoded);
        assertEquals(new BigDecimal("125000.50"),
                decoded.items().get(0).amount());
    }

    @Test
    void rejectsUnsupportedSchema() {
        var invalid = new InvoiceChunkRequestV1(
                99, "INVOICE_CHUNK_REQUEST", "billing-run-001", 17,
                List.of(new InvoiceWireItem(101, BigDecimal.TEN)));
        assertThrows(IllegalArgumentException.class,
                () -> codec.encode(invalid));
    }
}
```

Package `import` statements for the DTOs and codec are omitted to match your project structure; place the classes in appropriate packages to run. Unit tests alone **are not enough** to prove end-to-end remote chunking works; integration tests are also required.

**Integration tests with a real broker or equivalent environment:**

1. Run real manager and worker instances with the same adapters/converters; send a `ChunkRequest` containing properly typed items and `StepContribution` (or a complete bridge).
2. Verify workers receive exact item counts, IDs, amounts, and datetimes, and that the manager receives matching `ChunkResponse`s.
3. Inject payloads with wrong `contentType`, unknown type ID, future `schemaVersion`, and empty bodies; verify rejection/DLQ rather than infinite retries.
4. Send messages right below and above the size threshold; observe memory, GC, and broker limits.
5. Test manager v1/worker v2 and the reverse combination during rolling deployment simulations.
6. Kill a worker after commit before reply; confirm duplicates create zero duplicate side effects.
7. Kill the manager after dispatching chunks before receiving replies; verify restart, correlation, and stale-message cleanup.
8. Measure `serializedBytes`, encode/decode latency, chunk throughput, and full job runtime on representative data.

## 15. Serialization Troubleshooting Checklist

| Symptom | Quick check | Possible fix |
| --- | --- | --- |
| `NotSerializableException` on send | DTO class and referenced fields | Send flat DTOs; probe serialization before outbound |
| `ClassCastException` on worker | Converter returns `byte[]`/`Map` instead of `ChunkRequest` | Configure matching converter or strongly typed bridge |
| `InvalidClassException` after upgrade | `serialVersionUID` and framework/DTO versions | Maintain binary compatibility or adopt versioned wire DTOs |
| Replies arrive but manager ignores them | `jobId`, `sequence`, headers/correlation, response type | Preserve metadata across every adapter |
| JSON lacks chunk contribution info | Mapper only sends items, dropping `StepContribution` | Complete the bidirectional bridge or use standard protocol |
| Queue stalled by poison messages | Error handler, requeue flag, retry count | Reject non-retryable errors, configure DLQ, classify failures |
| CPU/heap spikes when raising `chunkSize` | Body bytes, allocations, compression | Benchmark and size chunks within budget |
| Decimals/dates corrupted after decode | `double`, timezone, format | Use `BigDecimal`/ISO 8601 and explicit contracts |
| Manager and worker diverge on restart | Schema drift between send and replay | Preserve compatibility, version snapshots, and idempotency |
| Worker deserializes unexpected class | Overly permissive type mapper/deserializer | Enforce allowlists, broker ACLs, class limits, and patch dependencies |

## 16. Self-Check Exercises

**Question 1.** `InvoiceItem` implements `Serializable`, yet holds a `Connection` or JPA proxy field. Can `ChunkRequest<InvoiceItem>` be serialized reliably?

**Answer:** No. Every object reachable in the object graph must satisfy the serializer. Send only plain DTOs containing the required data fields.

**Question 2.** If you wire `Jackson2JsonMessageConverter` with `InvoiceWireItem` directly into `RemoteChunkingWorkerBuilder` without a bridge, will the worker automatically interpret it as `ChunkRequest`?

**Answer:** You cannot assume that. The worker builder expects the `ChunkRequest`/`ChunkResponse` contract; custom DTOs must be translated completely, including framework metadata and counters.

**Question 3.** The broker redelivers the same chunk after a worker already committed. Does JSON serialization prevent duplicate processing?

**Answer:** No. JSON only decodes data. You must design idempotency, transaction/ACK boundaries, and correlation properly.

**Question 4.** Should you use `trustedPackages("*")` as a quick fix for missing class errors when deserializing JSON from a queue with multiple producers?

**Answer:** No. That widens the set of classes instantiable from input; use explicit type allowlists, broker permissions, schema validation, and explicit mappings.

**Question 5.** Raising chunk size from 100 to 1,000 cuts the request count by 10x. Does total job runtime necessarily drop by 10x?

**Answer:** No. Larger payloads, heavier encode/decode work, longer transactions, and costlier retries offset gains. Measure end-to-end throughput, body size, and latency.

## 17. References

- [Spring Batch 5.2 — ChunkRequest API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkRequest.html): `Serializable`, `sequence`, `items`, `jobId`, and `StepContribution`.
- [Spring Batch 5.2 — ChunkResponse API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkResponse.html): `isSuccessful`, `isRedelivered`, `message`, and correlation fields.
- [Spring Batch 5.2 — Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html#remote-chunking): manager/worker model and durable middleware requirements.
- [Spring Batch 5.2 — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): manager writer and request/reply channels.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): Java serialization, JSON, type mapping, and trusted packages.
- [Spring Integration — AMQP Inbound Conversion](https://docs.spring.io/spring-integration/reference/amqp/conversion-inbound.html): converters, errors, and inbound ACK/NACK behavior.

**Key takeaway:** Chunk payload serialization is not merely turning objects into bytes. In remote chunking you must preserve **items + Spring Batch metadata + correlation + reply results**, manage schemas and conversion errors, cap message sizes, and keep data accurate across redeliveries/restarts. **A stable wire format, bounded decoding, and an idempotent writer** matter far more than picking the fastest serializer on a micro-benchmark.
