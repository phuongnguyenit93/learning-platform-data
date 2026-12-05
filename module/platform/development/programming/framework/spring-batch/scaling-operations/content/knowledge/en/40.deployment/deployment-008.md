# Versioning Message Schemas in Distributed Spring Batch Deployments

## 1. Why version messages?

A Spring Batch system processes tens of millions of orders via **remote chunking**: the manager reads input, dispatches `ChunkRequest`s over JMS, multiple workers consume and write results, and then return `ChunkResponse`s. The team adds a `currency` field to the item DTO and deploys the new worker first. The new worker reads old messages cleanly, but once the new manager starts emitting messages containing the new field, a few old workers still running fail to parse the payload. Requests get rejected/redelivered, queues grow, and the manager times out. Some requests already **committed to the database** while their replies failed to decode; restarting resends them, raising duplicate-write risk.

A small deployment mistake in a **message schema** can escalate into a **retry, checkpoint, and data correctness** incident. That is why versioning is more than adding a `schemaVersion` field: you must design a **compatibility contract, consumer/producer rollout order, handling of older in-broker messages, error classification, and rollback safety**.

This lesson belongs to the **Deployment** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch for large data workloads with **multi-threaded steps, parallel steps, partitioning, and distributed processing models**, measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating within real resource limits. In distributed architectures, managers and workers deploy independently, making **protocol versioning** essential to scaling and rolling out without losing work.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **wire format**, **message envelope**, **payload schema**, **business semantics**, and **Spring Batch restart metadata**.
2. Explain how `ChunkRequest`/`ChunkResponse` in remote chunking differ from `StepExecutionRequest` in remote partitioning.
3. Choose **schema versions** and backward/forward/full compatibility policies suited to mixed-version windows.
4. Design a message envelope with type, version, correlation, logical request identity, and auditability.
5. Write a Java 17/Jackson codec decoding v1/v2 into one internal model, validating errors, and preserving idempotency.
6. Build **golden contract tests**, old/new manager–worker matrices, and redelivery/restart tests.
7. Plan rolling deployments/rollbacks, DLQ handling, broker retention, schema registries, and version-aware observability.
8. Distinguish message schema evolution from **database schema migrations** and `ExecutionContext`/`JobRepository` migrations.

> **Reference versions:** Spring Batch **5.2.x**, Spring Integration compatible with Spring Framework 6.x, Spring Boot 3.x, Java 17+, Jackson 2.x, and JMS examples. Spring Batch 6 and Boot 4 may alter APIs or serialization behavior; verify against your runtime versions. The DTOs/envelopes below are **custom application protocols**, not fields automatically injected by Spring Batch.

## 2. Where do messages actually appear?

### 2.1. Remote chunking: both request and reply have contracts

```mermaid
sequenceDiagram
    participant M as Manager v2
    participant B as Broker request/reply
    participant W1 as Worker v1
    participant W2 as Worker v2
    participant DB as Business DB
    M->>B: ChunkRequest payload schema v2
    B->>W1: Request v2
    Note over W1: May not understand v2
    W1-->>B: Reject / redelivery / DLQ per policy
    B->>W2: Request v2
    W2->>DB: Process + commit
    W2-->>B: ChunkResponse (reply contract)
    B-->>M: Reply
    Note over M,B: Manager must correlate/interpret reply
```

Remote chunking in Spring Batch Integration uses types like `ChunkRequest<T>` and `ChunkResponse`, alongside manager/worker builders and application-wired middleware channels. `ChunkRequest` carries the chunk to process; `ChunkResponse` summarizes outcomes as a contribution. The manager relies on replies to track dispatched chunks.

**Easy-to-miss pitfall:** changing the **request** schema without governing the **reply** schema can let worker v2 commit successfully while manager v1 fails to parse the reply. The manager may then view the job as failing even though business side effects already occurred.

### 2.2. Remote partitioning: dispatching metadata so workers read directly

```mermaid
flowchart LR
    P["Partitioner / manifest"] --> M["Manager StepExecution"]
    M --> MQ[("Request destination")]
    MQ --> W["Worker receives StepExecutionRequest"]
    W --> JR[("Shared JobRepository")]
    W --> D[("Business DataSource / files")]
    W --> RQ[("Reply destination or repository polling")]
    RQ --> M
```

Remote partitioning uses `StepExecutionRequest` and `StepExecutionRequestHandler` in Spring Batch Integration. Workers look up the corresponding `StepExecution`/`ExecutionContext` from the repository per configuration, then read and process their assigned slice directly. The manager gathers outcomes via **reply aggregation or `JobRepository` polling**, depending on topology.

This creates at least two distinct compatibility surfaces:

- **Dispatch message:** version of the payload dispatching the step/partition.
- **Persisted checkpoint:** keys, types, and values of `ExecutionContext` written by an older version and read back on restart.

Changing the dispatch schema does not migrate `ExecutionContext`. Conversely, a new worker reading a request cleanly does not guarantee it can deserialize persisted contexts/DTOs from prior attempts.

### 2.3. Do multi-threaded steps and parallel steps need message schemas?

A multi-threaded step or parallel flow running within **the same process** does not inherently pass messages over middleware. Message schemas only arise if the application deliberately uses Kafka/JMS/AMQP, pushes tasks onto external queues, or exchanges serialized payloads. Do not introduce a schema registry merely because you use multiple threads.

### 2.4. Defining "message schema" in this lesson

```text
Application business data
  └─ Item DTO / partition command / result
       └─ Message payload schema (JSON/Avro/Protobuf...)
            └─ Protocol envelope + transport headers
                 └─ Transport representation (JMS TextMessage/BytesMessage,
                    AMQP message, Kafka record, ...)
                      └─ Broker persistence / redelivery
```

**Never confuse message schemas with DB table schemas.** Adding a column in PostgreSQL via Flyway/Liquibase does not teach consumers JSON v2. Nor does migrating to JSON v2 ensure a new SQL writer stays compatible with an older DB during a rolling deploy.

## 3. Five contracts to manage independently

| Contract | Example | Risk when changed without a plan |
| --- | --- | --- |
| **Wire/codec** | UTF-8 JSON, Avro binary, Protobuf wire | Worker cannot decode bytes or Content-Type |
| **Envelope/protocol** | `type`, `schemaVersion`, `requestId`, `correlationId` | Lost replies, unmatched requests, or duplicates |
| **Payload shape** | `orderId`, `amountMinor`, `currency` | Missing required fields, type mismatches, renames |
| **Business semantics** | `amountMinor` in cents, rounding, sequencing | Decodes cleanly yet deducts the wrong amount |
| **Restart/persistence** | `ExecutionContext`, `JobParameters`, business ledger | Restart shifts plan, loses checkpoints, or doubles effects |

Assign independent versions as needed:

- `protocolVersion` for **envelope/correlation/routing rules**, bumped only when the transport protocol contract changes.
- `schemaVersion` or schema ID for **a message type's payload**.
- `businessContractVersion` when semantic meaning shifts (e.g., schema keeps `long` yet changes currency units).
- `deploymentVersion` to trace binaries/commits/feature flags—**never as a substitute for schema ID**.

Not every message needs four separate version numbers. Smaller designs can pair `type + schemaVersion` with one shared major protocol version; **what matters is that each version carries concrete, tested semantics** rather than bumping blindly with every Git release.

### 3.1. Why seemingly harmless field renames are dangerous

Suppose the old producer sends:

```json
{"orderId":"O-1001","amountMinor":1999}
```

The new producer switches to:

```json
{"orderId":"O-1001","amount":19.99}
```

An older worker may ignore `amount` and default `amountMinor=0`. The message **decodes without error** yet produces corrupt business outcomes. This is a **breaking semantic change** (both name and unit), not merely whether the serializer tolerates unknown fields.

Options include keeping `amountMinor` during a transition window, creating a `v2` contract with an explicit migration adapter, or introducing a new message type when meaning shifts fundamentally.

### 3.2. Required fields must not vanish silently

`@JsonIgnoreProperties(ignoreUnknown=true)` allows old/new workers to skip unrecognized fields. That can assist **forward tolerance** for additive fields, yet **never replaces**:

- Validating `orderId`/`operationId` are present and non-blank.
- Validating numeric types, ranges, precision, and units.
- Validating `currency`, timezones, ordering, and identity.
- Validating newly added fields that carry business meaning.

A consumer that "can parse JSON" does not mean it "enforces the business contract."

## 4. Backward, forward, and full compatibility: specify direction

Given v1/v2 producers and consumers, let `R_v(x)` denote consumer version `v` successfully decoding and handling a message emitted by producer version `x`.

| Mode | What must hold | Deployment implication |
| --- | --- | --- |
| **Backward** | `R_v2(v1)` | New consumer reads **old data**; typically upgrade consumers first |
| **Forward** | `R_v1(v2)` | Old consumer reads **new data**; useful when producers upgrade first |
| **Full** | Both `R_v2(v1)` and `R_v1(v2)` | Allows mixed versions in both directions when semantic contracts align |
| **Transitive** | Holds against **all** supported prior versions, not just the latest | Crucial for long retention, DLQs, and historical replay |
| **None** | No compatibility guarantee | Requires controlled cutovers or new channels/types |

In Confluent Schema Registry, modes named `BACKWARD`, `FORWARD`, `FULL`, and their `_TRANSITIVE` variants follow these semantics; **the default is typically `BACKWARD`, not `BACKWARD_TRANSITIVE`**. Exact rules vary by **Avro/Protobuf/JSON Schema** and subject definitions.

**Warning:** schema registry checks only verify **structural readability under schema rules**—they do not verify business invariants, misconfigured converters, actual rollout order, or DB side effects. Executable contract tests are still mandatory.

### 4.1. Producer/consumer matrix in a rolling deployment

| Producer | Consumer | Must prove |
| --- | --- | --- |
| Manager v1 | Worker v1 | Current baseline |
| Manager v1 | Worker v2 | Backward: v2 reads v1 requests |
| Manager v2 | Worker v1 | Forward: v1 reads v2 requests |
| Manager v2 | Worker v2 | Target steady state |
| Worker v1 | Manager v2 (reply) | Manager v2 reads v1 responses |
| Worker v2 | Manager v1 (reply) | Manager v1 reads v2 responses |

Compatibility is **asymmetric**. Even if manager v2 can dispatch requests to worker v1, responses emitted by worker v1 must also be understood by manager v2. In remote partitioning without a reply channel (manager polling the repository), replace the reply rows with **tests proving v1/v2 workers write metadata manager v2/v1 can read**.

### 4.2. "Adding an optional field is safe" depends on format

With JSON, an old worker might:

- Ignore unknown fields (forward tolerance).
- Reject unknown fields via `FAIL_ON_UNKNOWN_PROPERTIES`.
- Decode silently yet fail business validation because the new field alters an invariant.

In Avro, **reader/writer schema resolution** follows explicit rules for defaults, aliases, and numeric promotion. In Protobuf, field numbers/types/`oneof` obey wire rules completely unlike JSON's name-based matching.

Therefore, there is no universal rule that "adding a field is always backward/forward compatible." **Freeze exact encoding, deserializers, and schema policies** in CI.

### 4.3. Backward-compatible does not mean rollback-compatible

A **worker-first** rollout is valid if worker v2 reads v1. Yet once manager v2 starts emitting v2 messages, rolling workers back to v1 requires **v1 reading v2**—which backward compatibility **does not guarantee**.

To preserve fast rollback by redeploying v1, choose one of:

1. Keep producers emitting v1 throughout the worker v2 rollout and rollback window.
2. Prove and test true two-way (**full**) compatibility.
3. Use **dual-read**, separate destinations/versions, or **quiesce/drain** all in-flight v2 messages before rolling back consumers.

Never declare rollback safe solely because a schema registry reports `BACKWARD_COMPATIBLE`.

## 5. Designing a versioned envelope: type, identity, and correlation

An application message should pair a **slow-changing envelope** with a **schema-versioned payload**. The example below shows a **custom envelope**, not Spring Batch's built-in `ChunkRequest` format:

```json
{
  "messageType": "order.normalize.request",
  "protocolVersion": 1,
  "schemaVersion": 2,
  "requestId": "job-901-step-301-chunk-42",
  "jobExecutionId": 901,
  "stepExecutionId": 301,
  "chunkSequence": 42,
  "payload": {
    "operations": [
      {
        "operationId": "order-event-10001",
        "orderId": "O-1001",
        "amountMinor": 1999,
        "currency": "USD"
      }
    ]
  }
}
```

### 5.1. Field breakdown

| Field | Role | Requirement |
| --- | --- | --- |
| `messageType` | Route/validate requests, replies, events | Never reuse a name for a completely different meaning |
| `protocolVersion` | Envelope, correlation, ACK/reply rules | Validate before payload |
| `schemaVersion` | Payload version scoped to `messageType` | Must fall within supported range or registry ID |
| `requestId` | Identifies logical request across retries/redeliveries | Must stay identical across retries of **the same logical request** |
| `jobExecutionId` | Manager's `JobExecution` attempt | May change when `JobInstance` restarts |
| `stepExecutionId` | `StepExecution` attempt context | Not a business operation key |
| `chunkSequence` | Manager-assigned chunk sequence | Correlates request/reply; not a business ordering guarantee |
| `payload.operations` | List of domain operations | Validate schema + semantics + size |

Fields `jobExecutionId`, `stepExecutionId`, and `chunkSequence` here are **example contract values**. When integrating with real Spring Batch, use the exact data and semantics provided by `ChunkRequest`/`StepContribution`—**never invent custom sequences to override the framework's internal protocol**.

### 5.2. Correlation IDs and idempotency keys serve two different jobs

- `requestId`: pairs one logical request with its reply; keep stable across retransmissions for duplicate correlation.
- `businessOperationId`: identifies **one business effect** (e.g., `order-event-10001`), enduring across `JobExecution`s/chunks if replayed.
- `JMSMessageID`: provider-assigned **delivery/message instance ID**, which changes on redelivery and **never replaces** business IDs.
- `traceId`: traces logs/spans; never use as a DB deduplication key.

One chunk can hold multiple operations; **never use a single `requestId` as per-item idempotency** if chunk splits/rebalances can alter chunk membership. Duplicate protection usually relies on **`businessOperationId`** backed by a unique ledger within the business transaction.

### 5.3. Which headers belong in middleware?

In JMS, use `JMSCorrelationID`, `JMSReplyTo`, and primitive/string properties to carry protocol/schema versions; the JSON `payload` may mirror envelope metadata. Kafka uses message headers; AMQP uses properties/headers.

Rules:

1. Designate **one authoritative version source** or verify body/header agreement.
2. Never trust headers from untrusted producers without validation.
3. If routing reads version **before body deserialization**, place normalized version/content-type in simple headers.
4. Header IDs and body IDs must **match**; never parse one while committing business logic from the other.
5. Verify broker adapters/converters **preserve** custom headers across request/reply hops.

**Do not build a JSON envelope solely to carry a version if your middleware already embeds schema registry IDs in binary payloads**; in that case, schema ID/content type suffices alongside protocol/correlation checks.

### 5.4. Blocking dangerous payloads before deserialization

At the transport boundary, validate:

- `contentType` is in an allowlist (`application/json`, agreed Avro/Protobuf).
- `messageType` belongs to the expected request/reply destination.
- `protocolVersion` falls within the supported range.
- Payload byte size, item count per chunk, nesting depth, and string lengths are bounded.
- Schema registry ID exists and belongs to an authorized subject/type.
- Producer identity/tenant scope is authenticated if required.

On unsupported versions, classify as **non-retryable protocol mismatch** and quarantine/DLQ per policy **instead of repeatedly deserializing and redelivering forever**. Never auto-ACK a malformed request without logging/auditing it into a recovery mechanism.

## 6. Evolving messages v1 → v2: adding currency without changing units

Suppose v1 supports **USD transactions only**, and `amountMinor` is already in **cents**, not dollars. v2 adds `currency` for future expansion.

### 6.1. Payload v1

```json
{
  "messageType": "order.normalize.request",
  "protocolVersion": 1,
  "schemaVersion": 1,
  "requestId": "job-901-step-301-chunk-42",
  "jobExecutionId": 901,
  "stepExecutionId": 301,
  "chunkSequence": 42,
  "payload": {
    "operations": [
      {
        "operationId": "order-event-10001",
        "orderId": "O-1001",
        "amountMinor": 1999
      }
    ]
  }
}
```

### 6.2. Payload v2

```json
{
  "messageType": "order.normalize.request",
  "protocolVersion": 1,
  "schemaVersion": 2,
  "requestId": "job-901-step-301-chunk-42",
  "jobExecutionId": 901,
  "stepExecutionId": 301,
  "chunkSequence": 42,
  "payload": {
    "operations": [
      {
        "operationId": "order-event-10001",
        "orderId": "O-1001",
        "amountMinor": 1999,
        "currency": "USD"
      }
    ]
  }
}
```

**Critical:** never default v1 currency to USD if legacy sources could contain multiple currencies. Only upcast v1→canonical v2 with `"USD"` when the v1 contract is verified **100% USD**. If v1 currency is ambiguous, **look it up from the source of truth** or quarantine—never guess.

### 6.3. Deploying business behavior rules

A v2 worker reading v1 can map `currency=USD` per contract, making **backward handling** safe for verified v1 data. Yet a v1 worker encountering v2 `currency=JPY`:

- If it ignores `currency`, it may treat ¥1999 as $19.99: **business corruption**.
- Thus adding an optional field **does not** make forward rollout safe.
- While v1 workers remain active, producers must emit only the subset v1 workers are **proven** to handle accurately, or route v2-only features to upgraded destinations/groups.

**Enabling multi-currency processing** is a distinct feature flag/contract with its own rollout gate; never turn it on the instant the new field ships if mixed consumers remain.

## 7. Java 17: decoding multiple schema versions into one internal model

The pattern below deliberately separates **wire DTOs** from the **canonical business DTO**. Consumers never pass raw v1/v2 JSON into `ItemWriter`; they decode, validate, and normalize into one internal type.

### 7.1. DTOs and envelope

```java
// WireContracts.java — application example, Jackson 2.x / Java 17
package example.batch.deploy.contract;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;

public final class WireContracts {
    private WireContracts() {}

    public record Envelope(
            String messageType,
            int protocolVersion,
            int schemaVersion,
            String requestId,
            long jobExecutionId,
            long stepExecutionId,
            long chunkSequence,
            JsonNode payload) {}

    public record BatchV1(List<OrderV1> operations) {}
    public record BatchV2(List<OrderV2> operations) {}

    public record OrderV1(
            String operationId, String orderId, long amountMinor) {}

    public record OrderV2(
            String operationId, String orderId,
            long amountMinor, String currency) {}

    public record CanonicalOrder(
            String operationId, String orderId,
            long amountMinor, String currency) {}

    public record DecodedRequest(
            String requestId, long jobExecutionId,
            long stepExecutionId, long chunkSequence,
            List<CanonicalOrder> operations) {}
}
```

These records use Jackson 2.x from Spring Boot 3.x, though you **must verify Jackson modules/versions** in your project, especially with Java time types or immutable collections. `Envelope` holds a `JsonNode` to select the DTO **explicitly by `schemaVersion`** rather than casting into `Map<String,Object>` and guessing runtime types.

### 7.2. Explicit v1/v2 decoder and semantic validation

```java
// VersionedOrderDecoder.java
package example.batch.deploy.contract;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;
import static example.batch.deploy.contract.WireContracts.*;

public final class VersionedOrderDecoder {
    private static final String TYPE = "order.normalize.request";
    private static final Pattern OPERATION_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._:-]{0,119}");
    private final ObjectMapper mapper;

    public VersionedOrderDecoder(ObjectMapper sharedMapper) {
        // Copy so transport strictness does not alter behavior
        // of the mapper used by other APIs in the application.
        this.mapper = sharedMapper.copy()
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    }

    public DecodedRequest decode(byte[] bytes) {
        if (bytes == null || bytes.length == 0 ||
                bytes.length > 2_000_000) {
            throw new UnsupportedPayloadException(
                    "Invalid transport payload size");
        }
        final Envelope env;
        try {
            env = mapper.readValue(bytes, Envelope.class);
        } catch (JsonProcessingException e) {
            throw new UnsupportedPayloadException(
                    "Malformed envelope", e);
        }

        if (!TYPE.equals(env.messageType()) ||
                env.protocolVersion() != 1 ||
                env.schemaVersion() < 1 ||
                env.schemaVersion() > 2 ||
                env.payload() == null || env.payload().isNull()) {
            throw new UnsupportedPayloadException(
                    "Unsupported message type/protocol/schema");
        }
        requireId(env.requestId(), "requestId");
        if (env.jobExecutionId() <= 0 ||
                env.stepExecutionId() <= 0 ||
                env.chunkSequence() < 0) {
            throw new UnsupportedPayloadException(
                    "Invalid Batch execution identity");
        }

        final List<CanonicalOrder> normalized = new ArrayList<>();
        try {
            switch (env.schemaVersion()) {
                case 1 -> {
                    BatchV1 old =
                            mapper.treeToValue(env.payload(), BatchV1.class);
                    if (old == null || old.operations() == null) {
                        throw new UnsupportedPayloadException(
                                "Missing operations");
                    }
                    for (OrderV1 item : old.operations()) {
                        if (item == null) {
                            throw new UnsupportedPayloadException(
                                    "Null operation");
                        }
                        // The v1 contract is verified USD-only.
                        normalized.add(new CanonicalOrder(
                                item.operationId(), item.orderId(),
                                item.amountMinor(), "USD"));
                    }
                }
                case 2 -> {
                    BatchV2 current =
                            mapper.treeToValue(env.payload(), BatchV2.class);
                    if (current == null || current.operations() == null) {
                        throw new UnsupportedPayloadException(
                                "Missing operations");
                    }
                    for (OrderV2 item : current.operations()) {
                        if (item == null) {
                            throw new UnsupportedPayloadException(
                                    "Null operation");
                        }
                        normalized.add(new CanonicalOrder(
                                item.operationId(), item.orderId(),
                                item.amountMinor(), item.currency()));
                    }
                }
                default -> throw new UnsupportedPayloadException(
                        "Unknown schema version");
            }
        } catch (JsonProcessingException ex) {
            throw new UnsupportedPayloadException(
                    "Invalid payload schema", ex);
        }
        if (normalized.isEmpty() || normalized.size() > 1_000) {
            throw new UnsupportedPayloadException(
                    "Invalid chunk operation count");
        }

        Set<String> seen = new HashSet<>();
        for (CanonicalOrder item : normalized) {
            requireId(item.operationId(), "operationId");
            requireId(item.orderId(), "orderId");
            if (item.amountMinor() < 0 ||
                    item.currency() == null ||
                    !Set.of("USD", "EUR").contains(item.currency())) {
                throw new UnsupportedPayloadException(
                        "Invalid amount/currency");
            }
            if (!seen.add(item.operationId())) {
                throw new UnsupportedPayloadException(
                        "Repeated operationId in one chunk");
            }
        }
        return new DecodedRequest(
                env.requestId(), env.jobExecutionId(),
                env.stepExecutionId(), env.chunkSequence(),
                List.copyOf(normalized));
    }

    private static void requireId(String value, String name) {
        if (value == null || !OPERATION_ID.matcher(value).matches()) {
            throw new UnsupportedPayloadException("Invalid " + name);
        }
    }
}
```

Contract error classification exception:

```java
// UnsupportedPayloadException.java
package example.batch.deploy.contract;

public final class UnsupportedPayloadException
        extends RuntimeException {
    public UnsupportedPayloadException(String message) {
        super(message);
    }
    public UnsupportedPayloadException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

**Example scope:** this is a business envelope codec for **one application message type**, **not an automatic drop-in replacement** for Spring Batch Integration's `ChunkRequest`/`ChunkResponse` serializer. To use it in real remote chunking, adapters must translate **bidirectionally** between transport payloads and framework message types while preserving `stepExecutionId`, sequence/contribution, and correlation. Do not simply stick `VersionedOrderDecoder` in front of `RemoteChunkingWorkerBuilder` and expect it to accept `DecodedRequest`.

### 7.3. Design boundaries in this snippet

- `amountMinor >= 0` assumes operations represent **positive order charges**; refunds/adjustments need a dedicated contract type or different invariants.
- `USD/EUR` is an illustrative allowlist; v1 defaults to USD only when the source is strictly USD-only.
- JSON numbers exceeding Java `long` range or wrong types must be rejected; minor-unit currency contracts must be versioned if expanding to JPY or crypto.
- `jobExecutionId`/`stepExecutionId`/`chunkSequence` come from the validated contract and must be checked against `JobRepository`/manager context, never trusted blindly from external inputs.
- Pre-parse byte-length limits do not replace production parser depth/CPU/heap safeguards.
- `FAIL_ON_UNKNOWN_PROPERTIES` on the decoder enforces **strict validation of known versions**; it does **not** grant forward compatibility to old workers when producers add fields. If v1 workers must read v2, explicitly design/test v1 or route safely.
- When `null` or missing values hit primitive `long` fields, Jackson may default to `0` depending on configuration. In production, enable `FAIL_ON_NULL_FOR_PRIMITIVES` and `FAIL_ON_MISSING_CREATOR_PROPERTIES` where appropriate, or use wrapper types to distinguish missing fields from zero.

### 7.4. Producer side: encode per approved version

```java
// Fragment using ObjectMapper and the records above
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import static example.batch.deploy.contract.WireContracts.*;

byte[] encodeV1(ObjectMapper mapper, String requestId,
                long jobExecutionId, long stepExecutionId,
                long chunkSequence, List<OrderV1> items)
        throws Exception {
    Envelope envelope = new Envelope(
            "order.normalize.request", 1, 1, requestId,
            jobExecutionId, stepExecutionId, chunkSequence,
            mapper.valueToTree(new BatchV1(items)));
    return mapper.writeValueAsBytes(envelope);
}
```

A producer **must never re-label a v1 payload as v2 simply by changing the header to 2**. The version is a **promise of shape and semantics** matching the encoded bytes. If new code still emits v1 during rollout, gate v2-only features (EUR, new required fields) until all matching consumers are ready.

## 8. Integrating with Spring Integration/JMS: convert cleanly at the transport boundary

**There are two distinct implementation paths**—choose explicitly:

1. **Preserve Spring Batch Integration's native protocol**, versioning only the **item DTOs** carried inside `ChunkRequest<T>` by its serializer and ensuring the serializer reads all supported versions.
2. **Build a custom versioned envelope/bridge** wrapping the integration flow, translating transport messages ↔ framework `ChunkRequest`/`ChunkResponse`/`StepExecutionRequest` accurately across all fields. This offers flexibility at higher testing cost and risk of breaking correlation/restart semantics.

**Never assume `RemoteChunkingWorkerBuilder` accepts `Envelope` or `DecodedRequest` directly.** The builder expects Spring Batch message types at the adapter boundary; returning the wrong DTO from a converter triggers cast/handler errors before the business writer ever runs.

### 8.1. JMS `MappingJackson2MessageConverter` with stable type aliases

Spring Framework provides `MappingJackson2MessageConverter` to map JSON ↔ Java objects in JMS. Sample configuration **for a destination carrying custom envelopes**:

```java
// CustomEnvelopeJmsConfig.java
package example.batch.deploy.transport;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageType;
import example.batch.deploy.contract.WireContracts.Envelope;

@Configuration
public class CustomEnvelopeJmsConfig {

    @Bean("customEnvelopeMessageConverter")
    MappingJackson2MessageConverter customEnvelopeMessageConverter(
            ObjectMapper mapper) {
        MappingJackson2MessageConverter converter =
                new MappingJackson2MessageConverter();
        converter.setObjectMapper(mapper);
        converter.setTargetType(MessageType.TEXT);
        converter.setTypeIdPropertyName("_type");
        converter.setTypeIdMappings(Map.of(
                "order-normalize-envelope", Envelope.class));
        return converter;
    }
}
```

**Apply this converter only to JMS adapters/templates/handlers actually handling custom envelopes.** Wire the converter on **both producer and consumer** for that destination—declaring the `@Bean` alone does not make Spring Integration/Batch auto-select it. Inspect which `MessageConverter` each adapter uses (Spring JMS and Spring Integration have separate conversion layers).

`_type="order-normalize-envelope"` is a **stable type alias**, not `schemaVersion`. Payload version lives inside the envelope; refactoring Java package/class names must not alter wire type IDs.

**Security guardrail:** `MappingJackson2MessageConverter` can fall back to raw Java class names if unmapped. For untrusted sources, **allowlist type IDs/message types prior to deserialization** and block arbitrary class resolution from headers. Never enable unsafe Jackson default typing or deserialize arbitrary Java objects from an untrusted broker.

### 8.2. Integrating cleanly with `ChunkRequest`/`ChunkResponse`

For remote chunking using Spring Batch 5.2 builders:

```text
Manager ItemReader → RemoteChunkingManagerStep
  → Spring Batch ChunkRequest<T>
  → outbound Spring Integration flow
  → [Transport codec encode with compatibility contract]
  → Broker
  → [Transport codec decode & validate]
  → Spring Batch ChunkRequest<T>
  → RemoteChunkingWorkerBuilder / ChunkProcessor
  → Spring Batch ChunkResponse
  → [Versioned reply codec if chosen]
  → Broker reply
  → [Decode to ChunkResponse]
  → Manager input channel
```

The bridge must preserve **request sequences, step contributions, failure statuses, execution identifiers, and reply correlation** per framework types/semantics. A safer alternative is avoiding custom wrappers around `ChunkRequest` and instead using **a version-aware serializer/converter for business items** inside `ChunkRequest<T>` while keeping framework message types intact. Either way, verify request/reply round-trips via integration tests on real middleware.

### 8.3. JMS transport headers

An application might attach properties:

```text
JMSCorrelationID = job-901-step-301-chunk-42
_type            = order-normalize-envelope
protocolVersion  = 1
payloadSchema    = 2
JMSReplyTo       = configured reply destination
```

Set JMS headers/properties via the corresponding APIs/adapters. The snippet above **illustrates data**, not a Spring config block you can paste into a properties file.

If the JSON body states `schemaVersion=1` while JMS property `payloadSchema=2`, **reject/audit the mismatch** rather than arbitrarily trusting one side. With Spring Integration header mappers, verify custom headers propagate across JMS—especially when changing adapters, broker vendors, or message converters.

### 8.4. Never use Java native serialization as a schema strategy

`ObjectMessage` carrying Java-serialized objects or default Java serialization couples manager/worker to **Java class names, `serialVersionUID`, classpaths, and object graphs**. A deployment changing packages, records/fields, or dependencies triggers `ClassNotFoundException`/`InvalidClassException`—or worse, untrusted deserialization vulnerabilities.

For messages crossing heterogeneous systems or long-lived queues, prefer explicit schema serialization (JSON/Avro/Protobuf) with **type allowlists**, never treating `serialVersionUID` as a compatibility policy. If an internal system strictly requires Java serialization, enforce trusted packages, broker ACLs, tight classpath/version windows, and strict mixed-version tests.

## 9. Schema Registry: Avro, Protobuf, and JSON Schema

A **Schema Registry** tracks schema IDs/versions and enforces compatibility per subject/rules. It is not automatically enabled just because Spring Batch uses remote chunking or producers emit JSON.

### 9.1. Subject/schema identity

Example naming:

```text
batch.order.normalize.request-value
batch.order.normalize.reply-value
batch.partition.dispatch-value
```

Kafka offers subject naming strategies (TopicName, RecordName, TopicRecordName). JMS/AMQP can integrate a custom registry and stamp `schemaId`/fingerprints in headers or bodies. Crucially, **requests and replies must never accidentally share an incompatible schema subject**.

Never dump every payload under a generic `batch-message` subject where registering a new message kind breaks compatibility for the whole subject.

### 9.2. Avro — adding fields with contract-backed defaults

Version v1:

```json
{
  "type": "record",
  "name": "OrderOperation",
  "namespace": "example.batch.wire",
  "fields": [
    {"name": "operationId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"}
  ]
}
```

Version v2:

```json
{
  "type": "record",
  "name": "OrderOperation",
  "namespace": "example.batch.wire",
  "fields": [
    {"name": "operationId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string", "default": "USD"}
  ]
}
```

If v1 data **is genuinely always USD**, an Avro v2 reader can apply default `USD` when reading old Avro records **missing the field**. A v1 reader can skip the field added by v2 writer under schema resolution rules, yet **a v1 business worker must never process EUR** if its logic assumes USD.

**Important distinction:** Avro field defaults apply when **the reader schema defines a field missing from the writer schema**; Avro is not loose JSON where arbitrary fields can be omitted and remain valid. Reader/writer schema resolution and schema IDs must be supported by the converter. Renames require `aliases`, whose support varies by implementation—never assume renames are safe untested.

### 9.3. Protobuf — field numbers are the wire contract

```proto
syntax = "proto3";
package example.batch.wire;

message OrderOperation {
  string operation_id = 1;
  string order_id = 2;
  int64 amount_minor = 3;
  string currency = 4;
}
```

Protobuf identifies fields on the wire primarily by **field number**, so never repurpose tag `3` from `amount_minor` to `amount_micros` pretending the meaning stayed the same. When retiring fields, **reserve both the number and name** to prevent accidental reuse.

`proto3` scalar fields take default values when absent, blurring "amount omitted" vs. "amount=0" unless using `optional`/wrappers and presence APIs per version. Validate required business fields explicitly—especially monetary amounts, currencies, and sequences.

### 9.4. JSON Schema — unknown fields and null semantics

Sample JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["operationId", "orderId", "amountMinor"],
  "properties": {
    "operationId": {"type": "string", "minLength": 1},
    "orderId": {"type": "string", "minLength": 1},
    "amountMinor": {"type": "integer", "minimum": 0},
    "currency": {"type": "string", "enum": ["USD", "EUR"]}
  },
  "additionalProperties": false
}
```

With `additionalProperties=false`, a v2 producer adding an unknown field gets rejected by v1 validators: forward compatibility is absent. Conversely, `additionalProperties=true` admits semantically meaningful fields that v1 workers **ignore incorrectly**. JSON Schema validation and business validation must work together.

Schema Registry compatibility rules for JSON Schema differ from Avro/Protobuf depending on vendor/compatibilityPolicy—never apply an Avro compatibility chart blindly to every registry.

### 9.5. Transitive compatibility and retention

If a DLQ retains v1 messages for 90 days while code advances v1→v2→v3 over that month, **checking v3 against v2 alone** does not guarantee v3 reads v1. You need:

- `BACKWARD_TRANSITIVE` or `FULL_TRANSITIVE` where supported by format/policy.
- Golden fixtures for v1/v2/v3 with executed replay tests.
- Inventory of actual versions **still present in brokers/DLQs/archives** before deleting decoders.
- An explicit **retirement window** for legacy schemas; never delete registry schemas/IDs still referenced by retained data.

Never flip a registry mode to `FULL_TRANSITIVE` and call it done: currency semantics, DB schemas, and reply contracts still require end-to-end tests.

## 10. Versioning replies and error messages

Even if a worker decodes request v2, it can emit a reply manager v1 cannot parse:

```text
Request:  order.normalize.request v2
Reply:    order.normalize.reply v1/v2
Error:    order.normalize.error v1/v2
Status:   standard Spring Batch ChunkResponse fields/context
```

Maintain **explicit contracts for success replies, failure replies, and control messages**. Never omit error responses from compatibility tests simply because happy-path responses decode.

### 10.1. Illustrative reply envelope

```json
{
  "messageType": "order.normalize.reply",
  "protocolVersion": 1,
  "schemaVersion": 1,
  "requestId": "job-901-step-301-chunk-42",
  "status": "SUCCEEDED",
  "processedOperationCount": 1,
  "errorCode": null
}
```

`status` here is **application-defined**, not a replacement for framework `BatchStatus`, `ExitStatus`, or `ChunkResponse`. On errors, responses should carry a **meaningful/retry-classified `errorCode`** rather than serializing raw Java `Throwable`s/stack traces across the broker.

### 10.2. Invariants that must never change during schema upgrades

- Replies must correlate to the exact **logical request/chunk sequence**.
- Never report success when the DB has not committed or business effects failed without explicit policy.
- Duplicate replies must be detected; never double-count `StepContribution`.
- Request timeouts **do not prove the worker failed to commit**.
- Manager must never finalize a chunk/job from another `JobExecution`/`StepExecution`'s response.
- Preserve accurate skip/retry/filter/rollback counter semantics when using Spring Batch responses.

### 10.3. Error code compatibility

Adding `errorCode="CURRENCY_NOT_SUPPORTED"` in v2 can crash manager v1 if it deserializes into a strict enum. Version **enums and unknown-value handling**:

- Map unknown error codes to a **terminal non-retryable safe failure** while retaining raw codes for audit.
- Never default unknown errors to **infinite retries**.
- Never map unknown errors to success/no-op.
- Test success plus every error class (validation, transient DB, permanent schema mismatch, timeout).

## 11. Safe rolling deployment workflow for mixed manager/worker versions

You cannot upgrade the manager and dozens of worker JVMs **atomically in one instant**. Kubernetes rolling updates, blue/green swaps, and autoscaling create windows with **old and new replicas**. Any producer publishing to a shared destination must account for **every consumer able to receive** its messages.

### 11.1. Rollout state machine

```mermaid
flowchart TD
    A["S0: Manager v1 / Worker v1, wire v1"] --> B["S1: Deploy Worker v2 dual-read v1/v2, emit reply v1"]
    B --> C{"All v2 consumers ready; backlog and DLQ checked?"}
    C -->|"No"| B
    C -->|"Yes"| D["S2: Deploy Manager v2 dual-read replies, still emit request v1"]
    D --> E["S3: Enable v2 requests via feature flag/canary"]
    E --> F{"Correctness, version metrics, retries, replies healthy?"}
    F -->|"No"| R["Disable v2 emission; keep v2-capable readers, reconcile"]
    F -->|"Yes"| G["S4: Enable v2-only business features"]
    G --> H["S5: Retire v1 reader after retention + DLQ + restart window"]
```

This illustrates **one rollout path for a backward-compatible v1→v2 contract**, not the only sequence for every compatibility mode. Every state must have a **tested compatibility matrix** verifiable via metrics, logs, and broker inventory.

### 11.2. Phase-by-phase breakdown

| Phase | Worker accepts | Manager emits | Reply | Advancement condition |
| --- | --- | --- | --- | --- |
| **S0** | v1 | v1 | v1 | Stable baseline |
| **S1** | v1 **and v2** in new binary; old workers remain during rollout | v1 | **Reply v1** so old manager reads it | Zero v1 workers consuming queue + smoke/contract tests PASS |
| **S2** | v1/v2 | **v1** while deploying manager v2 | v1, manager v2 reads v1/v2 | Manager v2 stable; no v1 manager receiving new replies |
| **S3** | v1/v2 | Canary v2 then expand | Per locked contract (possibly v1) | Zero schema mismatches, no DLQ/timeout spikes |
| **S4** | v1/v2 (if still supported) | v2, enable v2-only features like EUR | New reply schema once all managers decode it | Past straight rollback to worker/manager v1 |
| **S5** | Eligible to drop v1 per retirement policy | v2 | v2 | Zero v1 remaining in queues, DLQ, archives, restart windows |

S1 has **both v1 and v2 workers coexisting**, while the manager **keeps emitting v1** so old workers never see v2. S3 enables only after **every consumer connected to the destination** runs v2-capable binaries—not merely because one `Deployment` rollout succeeded while a stray pod/consumer still subscribes.

### 11.3. Rollback must account for already-published messages

After S3, v2 data may still sit in:

```text
request queue:  undispatched v2 messages
worker buffer:  prefetched v2 requests
reply queue:    unconsumed v2 responses
DLQ:            quarantined v2 requests
manager state:  pending v2 request correlations
```

Rolling workers back from v2 to v1 while v2 requests remain causes v1 crashes/deserialization failures. **Rolling back a binary cannot erase bytes already published.**

Safe options:

1. **Disable v2 emission** while keeping **dual-read v2 workers** until in-flight v2 messages drain and reconcile.
2. Route v2-only messages to a **v2 destination** with a dedicated consumer group so v1 destinations never see v2.
3. If binary revert is forced, **quiesce producers, drain/park all v2 messages**, verify DB effects and manager correlation, then roll back with a valid replay plan.

Never "flip Spring Batch status to `FAILED` and resend everything" to escape a rollback; v2 requests may have already committed to the business DB before replies were lost.

### 11.4. Feature flags must be version-controlled

Suggested application config (not built-in Spring Batch properties):

```yaml
app:
  batch:
    message-contract:
      supported-protocol-versions: [1]
      accepted-request-schema-versions: [1, 2]
      emit-request-schema-version: 1
      accepted-reply-schema-versions: [1, 2]
      emit-reply-schema-version: 1
      enable-non-usd-orders: false
```

Workers and managers can enable different subsets. **Log the effective runtime config** at startup/`JobExecution` so you never assume Helm values match when container env vars override them.

Changing flags mid-`JobExecution` can cause one run to emit both v1 and v2. That is **safe only by explicit design**—where logical request versions never mutate across retries, correlation holds, and all workers decode both. Usually **pin emission version per `JobExecution`/manifest or rollout barrier** instead of flipping mid-chunk.

### 11.5. Breaking changes: new destinations

When changing meaning/shape incompatibly (e.g., `amountMinor` from cents to micros or overhauling reply models), use **versioned message types or destinations**:

```text
batch.order.normalize.v1.requests  → WorkerV1
batch.order.normalize.v2.requests  → WorkerV2

batch.order.normalize.v1.replies   → ManagerV1
batch.order.normalize.v2.replies   → ManagerV2
```

Manager/scheduler routes by **the run's plan version**, never letting v1 and v2 messages for the same operation race on state without idempotency/ownership. Run both versions in parallel until v1 drains and retires.

If a rollback leaves v2 jobs that already applied new semantics, you cannot simply replay v2 onto v1 queues; apply **explicit migration/compensation** or keep a v2 runtime alive to finish them.

## 12. In-flight messages, broker retention, and DLQs during schema upgrades

Defining "the queue is empty" is the hardest part of a cutover.

### 12.1. Ready = 0 does not mean zero v1 messages remain

| Where messages can live | Counted in ready queue? | Implication |
| --- | --- | --- |
| Broker **ready** | Usually yes | Waiting for delivery to a consumer |
| Broker **dispatched/unacked** | Usually no | Worker holds it, possibly uncommitted |
| Consumer prefetch buffer | Usually no | Buffered in client before handler entry |
| Delayed/scheduled delivery | Broker-dependent | May return to ready after TTL/delay |
| Retry queue/topic | Separate destination | Messages sitting in backoff |
| DLQ/quarantine | Separate destination | Old messages awaiting manual replay |
| Reply queue/channel | Separate from request queue | Manager may not yet have confirmed request |
| Durable archive/object store | No | May be replayed weeks later |
| Pending correlation state | Not a broker message | Manager waiting on an active/prior response |

**Before retiring v1 decoding**, audit **every replay source** within your support window. If even one v1 record sits in a DLQ, deleting the v1 decoder turns reprocessing into a poison-message storm.

### 12.2. Coordinating quiesce and drain

A cutover with clear boundaries:

1. Pause **new admissions** from the manager for the target run/destination; never kill committing business transactions.
2. Record watermarks/manifests of accepted requests.
3. Wait for broker **ready + unacked + prefetch/in-flight** to reach a reconciled state.
4. Wait for manager reply processing, or classify unknown outcomes for reconciliation.
5. Reconcile input logical operation IDs against the business ledger and skip/compensation policies.
6. Park/quarantine undecodable messages in versioned, ACL-protected storage.
7. Only then switch routing, retire workers, or drop schema support.

A single broker scrape showing 0 **is insufficient** to prove drain completion. Require a stabilization window reconciled against producer offsets/outstanding manager work and worker states.

### 12.3. TTL, visibility timeouts, and poison messages

When v1 workers reject v2 messages, middleware may redeliver repeatedly:

```text
v2 request → worker v1 → deserialize fail
          → rollback/NACK → broker redeliver
          → worker v1 → deserialize fail ...
```

Separate three categories:

- **Permanent incompatibility:** unsupported version/type, invalid required fields; route to audited quarantine/DLQ per policy.
- **Transient failure:** DB/network timeout; retry with **bounded attempts and backoff/jitter**.
- **Unknown commit outcome:** network drops after DB commit; handle via **idempotent replay/reconciliation**.

**Never ACK an unprocessed failed message and discard it** just to shrink queue depth. For non-retryable errors, route to DLQ/quarantine using durable broker ACK/transaction semantics, recording operation IDs and reasons for repair.

### 12.4. Legacy replay does not mean launching a new `JobInstance`

A stray v1 request from an old `JobExecution` may arrive after the manager restarted the `JobInstance` under a new `JobExecution`. Before processing:

- Verify the request's attempt/scope is still authorized.
- Never overwrite another attempt's `ExecutionContext`.
- If business operations already committed, idempotently no-op and report per contract.
- Never mint a new identifying `runTimestamp` just to retry a message.
- Guard against stale responses/correlations so an old attempt's contribution never adds to a new attempt.

## 13. Schema evolution does not replace transactions/idempotency

Successful deserialization **never proves a business transaction committed**. Remote chunking spans independent boundaries: broker delivery/ACK, worker DB transaction, reply publish, and manager checkpoint. No single ACID transaction spans all of them without deliberate XA/JTA design and resource support.

### 13.1. Crash window matrix

| Event | Business DB effect | Broker/reply | Required behavior |
| --- | --- | --- | --- |
| Unsupported schema pre-processing | None | Message remains or quarantined | No fake commit, no infinite retry |
| Crash before DB commit | Rolled back if same TX | May redeliver | Replay with same operation ID |
| DB commit then crash before request ACK | **Committed** | Broker may redeliver | Writer detects duplicate, no-op |
| DB commit then lost reply | **Committed** | Manager times out/misses count | Reconcile before replay; idempotency |
| Manager checkpoints first; business DB loses WAL on async failover | Business effect **may be lost** | Manager believes complete | Manifest-to-ledger reconciliation and repair |
| v1 request retried under v2 envelope with different grouping | Unknown until checked | Request correlation may shift | Keep **business operation IDs** stable; prevent double effects |

Schema changes **must never alter logical operation identity**. If v2 hashes `(tenantId,orderId,currency)` while v1 used `(tenantId,orderId)`, replaying the same event produces **two distinct ledger keys**. That breaks idempotency even though JSON decodes cleanly.

### 13.2. PostgreSQL ledger sharing the business write transaction

Illustrative schema:

```sql
CREATE TABLE applied_order_operation (
    tenant_id BIGINT NOT NULL,
    operation_id VARCHAR(120) NOT NULL,
    canonical_payload_hash VARCHAR(128) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, operation_id)
);

CREATE TABLE normalized_order (
    tenant_id BIGINT NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    last_operation_id VARCHAR(120) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
```

Pseudo-transaction per logical operation inside a **chunk transaction**:

```text
BEGIN DB transaction (same DataSource/transaction manager)

For each canonical operation:
    INSERT applied_order_operation(tenantId, operationId, canonicalHash)
      ON CONFLICT DO NOTHING

    If inserted:
        apply normalized_order business write using same transaction
    Else:
        load existing canonicalHash
        if hash differs: FAIL/AUDIT payload mismatch
        else: NO-OP duplicate

COMMIT once per configured chunk
```

`canonicalHash` must hash **normalized business semantics** (currency/amount/IDs), not raw JSON bytes: v1 omitting `currency` and v2 carrying `"USD"` represent the same logical operation. Define a **stable versioned canonical encoding and hash algorithm**, tested cross-language—never Java `Object.hashCode()`.

If `normalized_order` applies relative updates like `balance=balance+delta`, the unique marker **must be checked before the side effect**, and both marker and business update must commit/roll back in the same transaction. If business writes hit an external API, a local PostgreSQL marker **does not enlist the API into the DB transaction**; use downstream idempotency keys/outboxes/compensation.

### 13.3. Payload version does not dictate transaction boundaries

`chunkSize=100` governs items per chunk transaction in workers/steps per architecture; `schemaVersion=2` governs payload shape. Never bump `schemaVersion=2` and silently alter `ChunkRequest` splitting/commit protocols without bumping `protocolVersion` and testing restarts.

If a new version adds an external side effect inside the processor, that is a **transaction-semantics change** that can make post-crash replay non-idempotent even if the payload remains schema v1. Version reviews must inspect **behavior changes**, not just DTO diffs.

## 14. `ExecutionContext`/`JobRepository` and message schemas: two separate migrations

Spring Batch `ExecutionContext` stores checkpoints and partitioner/reader state. `JobRepository` persists it via the configured `ExecutionContextSerializer`; changing serializers, Java classes, key names, or value types can break restarts.

### 14.1. Breaking checkpoint change example

Worker v1 persisted:

```text
ExecutionContext:
  input.snapshot = orders-v5
  partition.minId = 1
  partition.maxId = 10000
  reader.current.count = 5000
```

Worker v2 unilaterally changed to:

```text
ExecutionContext:
  inputManifestVersion = orders-v6
  range = {"from":1,"to":10000}
  cursor = "offset-5000"
```

Meanwhile the manager restarts a **`JobInstance` originally run on v1**. Even though dispatch message v2 decodes fine, worker v2 either fails to read v1 checkpoints or switches input snapshots/sort orders, duplicating or skipping records.

Context-specific safeguards:

1. Inventory incomplete `JobInstance`s and persisted context keys/serializer versions.
2. Keep readers **backward-compatible with legacy contexts** or run a verified one-time migration.
3. Keep `Partitioner` names, scope ranges, snapshots, and identifying params stable across restarts.
4. Test restarts **against real v1 DB metadata**, not just fresh `JobInstance`s created by v2 binaries.
5. Never ad-hoc edit `BATCH_STEP_EXECUTION_CONTEXT` with SQL to "upgrade schemas."

**The keys above are custom examples**, not universal naming enforced by every `ItemReader`. Spring Batch ships `DefaultExecutionContextSerializer` and alternatives; know your active serializer config before rolling deploys.

### 14.2. Business DB schema changes are another migration

Worker v2 may require a `currency` column in the business DB. If added while worker v1 still runs:

- Follow **expand–migrate–contract** for DB migrations.
- **Expand:** add columns/constraints so worker v1 writes continue working.
- **Migrate:** backfill/validate data and upgrade workers/manager per protocol plan.
- **Contract:** drop old columns/constraints only after old binaries and rollback windows close.

If v2 adds `NOT NULL currency` without defaults/backfill for old rows, worker v1 inserts fail even when v1 messages decode fine. **Message compatibility is just one cell in the deployment matrix.**

### 14.3. Message schema and `JobParameters` identity

Adding `schemaVersion` as an **identifying** `JobParameter` mints a new `JobInstance` on upgrade, turning a restart into a full rerun from scratch. Change `JobInstance` identity only when business intentionally creates **a new logical run** with its own manifest/input/output.

For an existing run being restarted, log or record active schema versions in read models or **non-identifying metadata** while preserving decode/replay consistency. Never randomize identifying parameters just to work around restart errors.

## 15. Golden fixtures and Java JUnit 5 contract tests

**Schema Registry checks** and **JSON decoder unit tests** serve distinct purposes. A registry catches certain structural breaks; contract tests prove **actual consumer code** decodes old/new bytes into identical **business meaning**.

### 15.1. Golden fixtures must never be regenerated from new code

Keep a set of **provenance-locked, versioned byte fixtures**:

```text
request_v1_usd.json          → canonical amountMinor=1999,currency=USD
request_v2_usd.json          → canonical amountMinor=1999,currency=USD
request_v2_eur.json          → canonical amountMinor=1999,currency=EUR
request_v3_unsupported.json  → non-retryable schema mismatch
request_v2_missing_id.json   → contract validation failure
request_v2_wrong_type.json   → malformed payload
reply_v1_success.json        → old/new manager correlation
reply_v2_error.json          → error code compatibility
request_v1_from_dlq.json     → can replay under approved v2 runtime
```

These names describe **a recommended fixture suite**, not files to create in this task. In real projects, store them under versioned test resources and **never overwrite v1 fixtures using v2 serializer output**. Updating fixtures and implementation together masks breaking changes against real bytes still sitting in brokers.

### 15.2. JUnit test for the v1/v2 decoder

```java
// VersionedOrderDecoderTest.java
package example.batch.deploy.contract;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class VersionedOrderDecoderTest {
    private final VersionedOrderDecoder decoder =
            new VersionedOrderDecoder(new ObjectMapper());

    @Test
    void readsV1UsingTheDocumentedUsdOnlyContract() {
        String oldWire = """
            {
              "messageType": "order.normalize.request",
              "protocolVersion": 1,
              "schemaVersion": 1,
              "requestId": "job-901-step-301-chunk-42",
              "jobExecutionId": 901,
              "stepExecutionId": 301,
              "chunkSequence": 42,
              "payload": {
                "operations": [
                  {
                    "operationId": "order-event-10001",
                    "orderId": "O-1001",
                    "amountMinor": 1999
                  }
                ]
              }
            }
            """;

        var decoded = decoder.decode(
                oldWire.getBytes(StandardCharsets.UTF_8));
        assertEquals("job-901-step-301-chunk-42",
                decoded.requestId());
        assertEquals(42, decoded.chunkSequence());
        assertEquals(1, decoded.operations().size());
        assertEquals("USD", decoded.operations().get(0).currency());
        assertEquals(1999L,
                decoded.operations().get(0).amountMinor());
    }

    @Test
    void readsV2CurrencyWithoutChangingMinorUnits() {
        String newWire = """
            {
              "messageType": "order.normalize.request",
              "protocolVersion": 1,
              "schemaVersion": 2,
              "requestId": "job-901-step-301-chunk-43",
              "jobExecutionId": 901,
              "stepExecutionId": 301,
              "chunkSequence": 43,
              "payload": {
                "operations": [
                  {
                    "operationId": "order-event-10002",
                    "orderId": "O-1002",
                    "amountMinor": 1999,
                    "currency": "EUR"
                  }
                ]
              }
            }
            """;

        var decoded = decoder.decode(
                newWire.getBytes(StandardCharsets.UTF_8));
        assertEquals("EUR", decoded.operations().get(0).currency());
        assertEquals(1999L,
                decoded.operations().get(0).amountMinor());
    }

    @Test
    void rejectsUnknownSchemaInsteadOfDefaultingToV1() {
        String unknown = """
            {
              "messageType": "order.normalize.request",
              "protocolVersion": 1,
              "schemaVersion": 3,
              "requestId": "job-901-step-301-chunk-44",
              "jobExecutionId": 901,
              "stepExecutionId": 301,
              "chunkSequence": 44,
              "payload": {"operations":[]}
            }
            """;

        assertThrows(UnsupportedPayloadException.class,
                () -> decoder.decode(
                        unknown.getBytes(StandardCharsets.UTF_8)));
    }

    @Test
    void rejectsV2WithoutAValidCurrency() {
        String invalid = """
            {
              "messageType": "order.normalize.request",
              "protocolVersion": 1,
              "schemaVersion": 2,
              "requestId": "job-901-step-301-chunk-45",
              "jobExecutionId": 901,
              "stepExecutionId": 301,
              "chunkSequence": 45,
              "payload": {
                "operations": [
                  {
                    "operationId": "order-event-10003",
                    "orderId": "O-1003",
                    "amountMinor": 500,
                    "currency": null
                  }
                ]
              }
            }
            """;

        assertThrows(UnsupportedPayloadException.class,
                () -> decoder.decode(
                        invalid.getBytes(StandardCharsets.UTF_8)));
    }
}
```

In section 7's decoder, currency is checked for `null` before calling `Set.of(...).contains(...)`, avoiding `NullPointerException` and ensuring the failure surfaces as `UnsupportedPayloadException`.

**These are unit contract tests** for business DTOs. They do **not** prove `RemoteChunkingWorkerBuilder` accepts the `ChunkRequest`; integration tests must verify converters/adapters, reply correlation, and real transactions.

### 15.3. Testing strictness and malformed inputs

Additional cases:

| Input | Expectation |
| --- | --- |
| Empty/oversized JSON bytes | Rejected before/during parse without OOM |
| `schemaVersion` = 0, -1, 999 | Unsupported version rejected |
| Unsupported `protocolVersion` | Rejected or routed to matching protocol |
| `amountMinor` passed as string/float | Rejected per policy, never silently coerced |
| Missing or `null` `amountMinor` | Rejected (requires strict Jackson presence checks) |
| Duplicate JSON property names | Rejected when strict duplicate detection is enabled |
| Empty `requestId`/`operationId` | Rejected |
| Two entries with same `operationId` in one chunk | Rejected or deduplicated per audited policy; zero double effects |
| v2 missing `currency` | Rejected when v2 requires it |
| v1 containing unexpected `currency=EUR` | Rejected, never silently treated as USD |
| Legacy v1 fixture from DLQ | v2 decoder still parses within retention window |
| Reply message mistakenly sent to request queue | Rejected/routing error |

Exact Jackson versions govern default coercion and feature behavior. Run tests with the **exact `ObjectMapper` config and library versions** shipped in your deployment artifact, not a default mapper in an isolated test.

## 16. Integration test matrix for rollouts and restarts

### 16.1. Consumers/producers across two real binary versions

A unit test calling **the same v2 code** to serialize and deserialize v1 does not test worker v1. CI needs **immutable v1 artifacts/containers**:

| Test ID | Producer binary | Consumer binary | Payload/reply | Expectation |
| --- | --- | --- | --- | --- |
| M1 | manager v1 | worker v1 | request v1, reply v1 | Baseline PASS |
| M2 | manager v1 | worker v2 | request v1, reply v1 | Backward PASS |
| M3 | manager v2 emit v1 | worker v1 | request v1, reply v1 | Fallback capable |
| M4 | manager v2 emit v2 | worker v2 | request v2, configured v1/v2 reply | Target PASS |
| M5 | manager v2 emit v2 | worker v1 | request v2 | **Rejected/never routed to worker v1** |
| M6 | manager v1 | worker v2 emit reply v2 | reply v2 | PASS only if manager v1 is truly forward-compatible |
| M7 | manager v2 | worker v1 reply v1 | reply v1 | Reply backward PASS |
| M8 | manager v2 | worker v2 | unknown schema v3 | Quarantined, no poison retry loop |
| M9 | manager v2 | worker v2 | stale v1 from DLQ | Decoded + business idempotency |
| M10 | manager v2 restart | worker v2 | v1 request from prior attempt | No double effects, no miscounted replies |

**PASS** covers **wire decoding, correlation, business effects, transactions, and `JobRepository` semantics**. If M5 succeeds cleanly because worker v1 was built forward-compatible, update expectations accordingly; never force failure if legacy code intentionally handles unknown fields. In the EUR currency example, however, v1 **must not process it** even if its parser ignores unknown fields.

### 16.2. Testing against a real broker

With JMS (or matching AMQP/Kafka adapters):

1. Use staging/Testcontainers brokers matching production version, protocol, and persistence modes.
2. Send **golden bytes** from v1 binaries to v2 binaries, inspecting type ID headers and correlation.
3. Disconnect a consumer after dispatching a request before ACK; verify redelivery.
4. Send success/error replies across both versions and verify manager handling.
5. Upgrade converters/codecs between runs without purging broker queues to test retained messages.
6. Inject worker crashes **before** and **after** business commits; verify unique ledgers.
7. Boot v2 against a `JobRepository` holding v1 context/checkpoints and restart the same `JobInstance`.
8. Attempt binary rollback to v1 **while v2 requests remain in the broker**, verifying rollout gates reject it or drain safely.
9. Test DLQ replay across the committed retention window.

**Never rely solely on H2/in-memory brokers** to claim quorum failover, persistent redelivery, or production distributed transaction semantics.

### 16.3. Sample contract CI pipeline

```mermaid
flowchart TD
    A["PR modifies DTO/schema"] --> B["Schema lint + subject naming checks"]
    B --> C["Registry compatibility check"]
    C --> D["Golden v1/v2 fixtures decode/encode + semantic tests"]
    D --> E["Build old manager/worker images + new images"]
    E --> F["Mixed-version matrix on real broker"]
    F --> G["DB/ExecutionContext migration restart tests"]
    G --> H["Failure injection + duplicate/dropped reply tests"]
    H --> I{"All contracts, correctness & SLOs PASS?"}
    I -->|"Yes"| J["Publish artifact, release gate"]
    I -->|"No"| K["Reject rollout"]
```

**Never run schema registry compatibility alone and deploy.** Bugs in `JMS MessageConverter`, body/header mismatches, wrong currency defaults, stale DLQs, `ExecutionContextSerializer`, or reply handlers slip right past pure schema checks.

### 16.4. Invariants to reconcile post-test

Given an input snapshot with expected operation IDs `E`:

\[
\mathrm{Missing} = E - \mathrm{Committed}
\]

\[
\mathrm{Unexpected} = \mathrm{Committed} - E
\]

For non-skippable jobs, both sets must be **empty** after drain/recovery. Moreover, there must be zero **repeated side effects** per operation ID, even when broker deliveries or `StepExecution` attempts exceed one.

If approved skips exist, subtract `ApprovedSkipped` from `E` before reconciling. Never treat "dead-lettered due to unsupported schema" as a valid skip if business requirements demand processing that operation.

## 17. Observability for schema rollouts

A mixed-version deployment must reveal **which schemas are actually emitted and consumed**, not merely container tags.

### 17.1. Recommended metrics

| Metric (application-defined) | Type | What it flags |
| --- | --- | --- |
| `batch.message.decode.total` | Counter by `type, schemaVersion, outcome` | Decode failures spiking per version |
| `batch.message.encode.total` | Counter by emitted version | Whether producers emit v1/v2 as planned |
| `batch.message.schema.unsupported.total` | Counter | Workers receiving out-of-window schema versions |
| `batch.message.protocol.mismatch.total` | Counter | Header/body version/type mismatches |
| `batch.message.business.validation.failure.total` | Counter by reason code | Decoded structurally yet failed business rules |
| `batch.message.redelivered.total` | Counter | Poison loops or climbing retries |
| `batch.message.quarantine.total` | Counter | Unsupported v2/bad payloads routed to DLQ |
| `batch.message.reply.unmatched.total` | Counter | Correlation failures/stale replies |
| `batch.message.duplicate.suppressed.total` | Counter | Post-commit replays suppressed accurately |
| `batch.message.payload.bytes` | Distribution summary/histogram | New versions inflating chunk sizes unexpectedly |
| `batch.message.decode.duration` | Timer | Slow codecs/schema registry lookups/GC |
| `batch.message.consumer.lag.age` | Gauge/Timer per broker semantics | Aging unconsumed backlog |
| `batch.reconciliation.missing.operations` | Gauge | Metadata succeeded while ledger lacks effects |

These are **application-added metrics**, not built-in `spring.batch.*` metrics. Keep tag cardinality low: `messageType` (allowlisted), `schemaVersion` (known versions), `outcome`, `consumerGroup`. Never tag every time series with `requestId`, `operationId`, `JMSMessageID`, or `JobExecutionId`.

### 17.2. Micrometer counter example at decoder boundary

```java
// Fragment inside transport adapter, once allowed labels are resolved:
registry.counter(
        "batch.message.decode",
        "type", "order.normalize.request",
        "schema_version", "2",
        "outcome", "success")
    .increment();

registry.counter(
        "batch.message.schema.unsupported",
        "type", "order.normalize.request")
    .increment();
```

**Never pass raw unvalidated `schemaVersion` into metric labels**: attackers or poison messages can send millions of arbitrary values and explode cardinality. Bucket unknowns under a fixed `"unsupported"` label, logging actual versions in bounded, PII-free logs.

### 17.3. Rollout dashboard

Place these panels side by side:

```text
Manager emitted schema v1/v2 (% over time)
Worker accepted/decoded schema v1/v2 (% per consumer)
Decode failures by reason and version band
Request ready + in-flight + DLQ age by destination
Unmatched replies / correlation timeouts
Business committed unique IDs/s
Duplicates suppressed and retries
Worker image versions actively connected to broker
Oldest v1 message / last observation
```

A dashboard showing `worker v1 count=0` is not enough to retire the v1 decoder if v1 messages still sit in DLQs/archives or v1 `JobInstance`s can restart. Track **data lifecycle state**, not just running pods.

### 17.4. Canary alerts

Example policies:

- **Critical:** unsupported schema received by a production worker on an allegedly compatible route; pause v2 emission and inspect the consumer pool.
- **Critical:** business reconciliation reports missing/duplicate effects or operation-identity mismatch.
- **Warning:** abnormal DLQ/retry spike or rising reply correlation timeouts post-rollout.
- **Warning:** 1% of queued messages remain v1 past planned retirement; audit retention/replays.
- **Warning:** codec p99/heap/GC jumps on larger v2 payloads; review chunk/message caps.

Anchor thresholds to real baselines and SLOs; avoid auto-rolling back on a single stale broker metric sample.

## 18. Security and resource bounds for versioned messages

Schema versioning aids compatibility; **it does not turn messages into trusted input**.

### 18.1. Risks to block

| Risk | Example | Mitigation |
| --- | --- | --- |
| Untrusted type resolution | JMS property naming an arbitrary Java class | Allowlist type aliases; ban dynamic class loading |
| Gadget deserialization | `ObjectMessage` Java serialization | Avoid untrusted native serialization; restrict trusted inputs |
| Oversized/deep payloads | Deeply nested JSON or chunks with millions of items | Enforce byte/depth/item limits before and during parsing |
| Zip/decompression bombs | Tiny compressed payload expanding massively | Cap **decompressed** bytes and CPU |
| Schema Registry outage | Worker cannot fetch schema ID | Bounded local cache, timeouts; never silently fall back to v1 |
| Registry spoofing/tampering | Schema ID mismatched to subject | TLS/authz, subject allowlists, schema fingerprint checks |
| Poison retry storms | Unsupported version NACKed infinitely | Permanent-vs-transient classification, DLQ |
| PII in DLQ | Payloads holding account/order details | Encryption/ACL/retention/redaction |
| Type/contract downgrades | Producer forced onto old schema missing safety fields | Version policies, tenant feature guards, deploy approvals |
| Nonce/ID spoofing | `requestId` reused for different payload | Payload hash/equality check and idempotency ledger |

### 18.2. Validating identity and ownership

For `StepExecutionRequest`/`ChunkRequest`:

- Only consumer groups/workers in the authorized namespace/tenant may subscribe to a destination.
- Verify `jobExecutionId`/`stepExecutionId` belong to an active executable job/step via `JobRepository` or coordination authority.
- Validate partition bounds/file URIs/tenant scopes before reading or writing.
- Never treat a self-reported `workerId` in the payload as sole proof of ownership.
- During failovers where two workers share scope, enforce **fencing/lease epochs or transactional operation keys** at the resource rather than trusting header timestamps.

### 18.3. Performance impact of schema evolution

A v2 payload adding large fields or nested lists increases:

\[
\mathrm{SerializedBytes} \approx
\sum_i \mathrm{EncodedItemBytes}_i +
\mathrm{HeadersAndFraming}
\]

This raises serialization CPU, network bandwidth, broker storage, consumer heap, request–reply latency, and crash-replay chunk size. During canaries, measure **p95/p99 payload bytes**, request latency, worker memory/GC, and broker max message size. A compatible schema can still be **un-deployable** due to resource exhaustion.

## 19. Operating Kubernetes/rolling deployments with message schemas

Kubernetes `Deployment` manages **Pods/replicas/readiness** without understanding broker payloads or `JobRepository`. A Kubernetes-healthy rollout can still be **message-incompatible**.

### 19.1. Pre-deploy checks

Before rolling a new image:

1. Inventory **manager/worker image versions**, active subscribed consumers, feature flags, and allowed schema versions.
2. Confirm **Schema Registry checks and mixed-version contract matrix** passed using the exact library/codec versions.
3. Confirm DB migrations stay compatible with both old and new writers.
4. Confirm incomplete `JobInstance`s hold `ExecutionContext`/reader states readable by the new binary.
5. Inspect broker ready/unacked/prefetch/retry/DLQ counts and retention—not just latest messages.
6. Prepare a quick switch to pause manager admission if canary reveals schema mismatches.
7. Record image digests, release manifests, schema fingerprints, and effective production config versions.

### 19.2. Readiness is more than HTTP health 200

A worker pod can report `/actuator/health=UP` while:

- Not yet connected to the broker or subscribed to its destination.
- Unable to reach the schema registry or missing required cached schemas.
- Running binary v1 while production producers already emit v2.
- Missing new columns in the business DB, causing every v2 write to fail.
- Lacking listener capacity while HTTP readiness stays green.

Rollout readiness should reflect **minimum contract-compliant serving capability** and essential dependencies. Still, never flip readiness DOWN automatically on high broker backlog, which would disconnect all consumers in a crash loop. Readiness logic must stay clear and never drop in-flight work.

### 19.3. Graceful shutdown with in-flight messages

During a rolling worker update:

```text
Pod receives SIGTERM
  → Stop admitting new messages/listener receives (per framework/broker config)
  → Let current chunk complete or rollback in its transaction
  → Persist checkpoint / commit business DB
  → Complete reply/ACK according to transport policy
  → Release consumer connections
  → Exit within terminationGracePeriodSeconds
```

This is a **shutdown design target**, not a guarantee that every JMS container follows this exact sequence out of the box. Spring listener lifecycles, producer connection draining, transaction durations, and broker redelivery policies must all be configured and tested.

If a chunk takes 2 minutes while `terminationGracePeriodSeconds=30`, Kubernetes may kill workers mid-transaction, forcing replays. That is acceptable only if writers are idempotent, deliveries are durable, and RTO/retry budgets cover it.

Never use `preStop sleep 120` as proof of draining; messages may remain prefetched/unacked with replies/timeouts still pending.

### 19.4. Rolling updates and replica skew

Example with 8 workers:

```text
S1 rollout target worker-v2
time T1: 6 × v1, 2 × v2
time T2: 2 × v1, 6 × v2
time T3: 0 × v1, 8 × v2

Manager emission remains schema v1 until T3 + probe checks.
```

`maxSurge` and `maxUnavailable` shape capacity/backlog, yet **never swap pod versions atomically**. While v1 workers still subscribe to the shared queue when the manager emits v2, the broker can hand v2 messages to v1 at any moment.

A canary on a dedicated destination or consistent routing tests v2 **without poisoning the v1 queue**. Widen emission only once every consumer on the destination is confirmed v2-capable.

### 19.5. Manager leadership and `JobRepository` ownership

When the manager also rolling-deploys, **two manager pods** may temporarily try to launch the same `JobInstance`. `JobRepository` locks and status checks prevent some concurrent launches, yet explicit orchestration/fencing remains necessary:

- Never mint a new `JobInstance` using an identifying timestamp on pod startup.
- Never let v1 and v2 managers concurrently emit chunk requests for the same logical job without coordination.
- Keep request IDs and `JobExecutionId` tied to the right run; stale replies must never mutate new manager state.
- Rolling back a manager must not break reply contracts while v2 workers are still returning v2 responses.

**Code rolling deployment and Spring Batch job restarts are two distinct lifecycles.** Plan for both.

## 20. Six production schema migration case studies

### 20.1. Case A — Manager v2 emits early; worker v1 turns into a poison consumer

```text
8 workers: 4 v1 + 4 v2
Manager: schemaVersion=2, payload contains currency=EUR
Broker: competing consumers for one request queue
```

Symptoms:

- Some chunks finish because they land on worker v2.
- Other chunks fail and requeue repeatedly on worker v1.
- `request queue ready` and `redeliveredCount` oscillate; manager replies time out.
- `JobRepository` shows `STARTED`/`FAILED`; business DB committed partial chunks.

**Fix:** disable v2 emission, keep v2 workers dual-reading, drain/isolate v2 requests, and reconcile the business ledger—never purge queues. Re-enable v2 only once every consumer supports it or route v2 to a dedicated destination.

### 20.2. Case B — Registry says compatible, yet monetary amounts go wrong

v1 carries `amountMinor=1000` (USD cents). v2 adds `currency=JPY`; old workers ignore the unknown field and treat `1000` as USD cents. The registry approves the additive field as compatible, yet **business semantics break**.

**Fix:** business policy requires currency-, unit-, and rounding-aware adapters; worker v1 **must never receive** JPY messages. Tie the v2 feature flag to consumer-group readiness/routing or versioned destinations, and add USD/EUR/JPY golden tests asserting normalized outputs.

### 20.3. Case C — Worker v2 succeeds; manager v1 fails to decode reply

Worker v2 reads and writes a v1 request cleanly, then emits a reply changing `status` from a string to a nested object; manager v1 fails deserialization. The broker request is ACKed, yet the manager **sees no valid contribution** and times out.

**Fix:** keep emitting v1 replies until manager v1 is retired, or prove manager v1 forward-compatible beforehand. Reconcile applied operations and pending replies—never rerun non-idempotently.

### 20.4. Case D — A v1 request in the DLQ outlives its decoder

Three releases later, the team deletes v1 parsing code because production dashboards show only schema v3. An operator replays a 60-day-old v1 message from the DLQ. Worker v3 throws `UnsupportedPayloadException`, sparking a redelivery loop and backlog.

**Fix:** tie decoder retirement policy to **data age across all queues/DLQs/archives**, not just active producers. If retiring v1 early, retain a tested **offline migration/replay adapter** longer than retention.

### 20.5. Case E — Message v2 decodes, yet `ExecutionContext` v1 does not

Remote partitioning rolls out: dispatch message v2 lands on worker v2 fine, yet an older `JobInstance` holds v1 reader checkpoint keys. Worker v2 misses the new key, resets its cursor to 0, and rewrites 5 million items.

**Fix:** maintain reader restart compatibility for v1 keys, or run a reviewed/tested migration against a real repository DB; rely on the business ledger to block double effects. Never mint a new `JobInstance` to bypass old contexts unless an actual new logical run is approved.

### 20.6. Case F — Binary rollback while v2 messages remain in the broker

The new manager emits 10,000 v2 requests; workers are rolled back to v1 due to slow performance. The broker still holds 2,000 ready v2 requests, 400 unacked, and 10 in DLQ. Rolled-back v1 workers choke and poison the queue.

**Fix:** roll back **the emission flag** first, keeping **dual-read v2 workers** alive or parking v2 messages into a migration destination to drain. If v2 already wrote new DB columns or side effects, a roll-forward bugfix may be required instead of rolling back binaries/DBs.

### 20.7. Lessons from these cases

| Situation | Is schema compatibility enough? | Missing proof |
| --- | --- | --- |
| Manager v2 ↔ worker v1 | No | Mixed-binary routing + business validation |
| Worker v2 ↔ manager v1 replies | No | Reply contract + correlation |
| Archived v1 messages across releases | No | Transitive/retention/replay tests |
| Worker v2 on old `JobInstance` | No | `ExecutionContext`/`JobRepository` restart test |
| Worker rollback after v2 emission | No | Drain + business ledger + legacy binary capability |
| DB schema expand/contract | No | Old/new SQL writer migration tests |

A release labeled merely "schema registry compatible" is not production-ready for distributed workloads with retries and restarts.

## 21. Runbook when schema mismatch hits mid-deployment

A schema failure in a message-driven system can occur **after partial data has committed**. The runbook must separate **protocol recovery** from **business recovery**.

### Phase A — Freeze the fault source without destroying evidence

1. Scope the incident: `jobName`, `JobInstanceId`, `JobExecutionId`, destination, `messageType`, `protocolVersion`, `schemaVersion`.
2. Inspect **actually running** manager and worker image digests/config versions—not just Git release tags.
3. If the manager emits a schema unsupported by all consumers, **pause v2 emission/throttle new admissions** via feature flag; avoid immediately killing workers mid-commit.
4. Disable automated purges on queues/DLQs during investigation.
5. Collect **redacted** sample headers/bodies, correlation IDs, worker logs, and registry subjects/schema IDs.
6. Inspect broker ready, unacked, prefetched, delayed, retry, and reply queues plus pending manager correlations.

### Phase B — Classify the failure

| Symptom | Classification | Priority action |
| --- | --- | --- |
| Unknown `schemaVersion` on worker v1 | Permanent protocol mismatch | Dual-read worker or route v2 separately; stop retry loops |
| JSON parse/type error | Invalid wire schema/codec | Compare headers/body, codec/registry, and raw bytes |
| Decodes cleanly yet wrong currency/amount | **Semantic mismatch** | Halt business effects, reconcile/compensate |
| Missing DB column post-rollout | Database migration mismatch | Expand DB schema compatibly for old/new |
| Worker v2 fails loading `ExecutionContext` | Restart schema mismatch | Reader/context migration preserving `JobInstance` identity |
| Worker commits then manager times out reply | Correlation/reply mismatch | Ledger/reply audit before replay |
| Registry timeout with cached schema available | Transient dependency error | Bounded retries/cache policy; never silently default v1 |
| DLQ holds legacy message lacking decoder | Retention/retirement error | Restore legacy decoder or offline migrator |

When DB commit state is uncertain, mark **outcome `UNKNOWN`** and reconcile by operation ID; never assume `JobExecution=FAILED` implies all business effects rolled back.

### Phase C — Protect data and execution ownership

1. Check for lingering old owners/workers, leases/epochs, and resource-level fencing before reassigning any partition scope.
2. Verify the business ledger, source manifest, skip/compensation policies, and external side effects.
3. Move protocol-invalid messages to quarantine/DLQ with **durable acknowledgement** and full provenance; halt infinite NACK loops.
4. If payloads failed due to wrong currency, **never hand-edit field values** just to push them through old workers; require an audited business/migration decision.
5. Once business effects have committed, all replays must flow through idempotency guards—never delete ledger markers to "force a full rerun."

### Phase D — Pick one recovery path

| Option | When appropriate | Must verify |
| --- | --- | --- |
| **Roll forward adapter/worker** | v2 messages already exist that old runtimes cannot read | Consumers read v1/v2, compatible replies, DB migration ready |
| **Roll back emission flag** | New producer misbehaves with little/no v2 emitted | Keep dual-read for emitted v2; drain/reconcile |
| **Versioned destination cutover** | Breaking semantics requiring isolated consumer pools | Routing, zero duplicate ownership, replies |
| **Quiesce + drain + binary rollback** | v2 remains in queues yet reverting to v1 is desired | Zero unacked/prefetched/v2 replay sources and consistent ledger |
| **Offline re-encode/migrate DLQ** | Aged legacy messages whose decoder retired | Content signatures, invariant preservation, idempotency |
| **Compensation/repair** | Buggy worker committed bad data | Business-approved corrections, audit trail, no blind replay |

There is no universal "always safe to roll back." When v2 changed business semantics and committed valid v2 data, rolling back to v1 may **no longer be valid**—you must **roll forward with a fixed adapter** or run controlled compensation.

### Phase E — Resume and verify recovery

1. Run v1/v2 contract smoke tests through **the exact live ingress/egress paths**.
2. Re-enable bounded admissions while monitoring decode errors, retries, DLQ, pending replies, worker CPU/DB, and queue age.
3. Verify the manager accounts `ChunkResponse`s to the right `JobExecution`/`StepExecution` and request sequences.
4. Reconcile `expected operation IDs` against ledger/business outputs; zero unapproved gaps or duplicates.
5. Verify failed `JobInstance`s restart cleanly from supported **legacy** checkpoints/plans.
6. Write a postmortem covering schema versions, registry compatibility mode, missed CI checks, rollout order, time-to-detect, and which compatibility layer broke.

### 21.1. Signs of true recovery

```text
No unsupported schema hitting wrong consumer groups
No unbounded redelivery / unexpected DLQ increase
All accepted logical requests have an accounted outcome
No stale old-worker owner can commit into new run scope
Business operations reconciled against immutable manifest
Current JobInstances finish or have documented approved skips
Old schema retirement policy updated with real DLQ retention
```

**`QueueDepth=0`** is never standalone proof of completion: unacked/prefetched items, pending replies, and unreconciled outcomes may still remain.

## 22. Anti-patterns when versioning message schemas

| Anti-pattern | Why it is dangerous | Better practice |
| --- | --- | --- |
| **Skipping schema versions because "JSON is flexible"** | Producers change fields; consumers silently default | Stable envelope/type + contract tests |
| **Using Java package/class names as wire type IDs** | Package refactors break reading older messages | Synthetic stable type aliases/schema IDs |
| **Using `serialVersionUID` as a version policy** | No semantic/codec guarantees; deserialization risk | Explicit schemas + allowlisted codecs |
| **Versioning requests while forgetting replies/errors** | Workers commit while manager fails decoding responses | Test request + reply + failure paths |
| **Running unit tests only on new code** | Fails to prove old consumer binaries read new data | Golden fixtures + mixed-version binary matrix |
| **Equating backward with forward compatibility** | Rolling back workers after v2 emission fails | Test both directions or keep dual-read/drain |
| **Checking only the immediate prior schema** | DLQ holds v1 while v3 tests only v2 | Transitive checks + retention inventory |
| **Auto-defaulting missing amount/currency to 0/USD** | Decodes cleanly while corrupting business math | Enforce invariants; documented defaults only |
| **Changing cents→dollars in the same field/type** | Writers miscalculate money despite passing schema | Breaking semantic contract/migration |
| **Changing operation-ID derivation in v2** | Replays generate distinct ledger keys → double writes | Stable `businessOperationId`/hashing contract |
| **Ignoring unknown message types and ACKing success** | Silent data loss without audit trail | Quarantine/DLQ and reconcile |
| **Retrying unsupported versions forever** | Poison queue starvation and resource exhaustion | Non-retryable mismatch + bounded DLQ |
| **Purging DLQs during schema upgrades** | Data loss; hides regressions | Durable retention + approved replay |
| **Deleting v1 decoder as soon as ready queue hits 0** | Unacked/prefetched/archived v1 still exists | Full lifecycle/retirement audit |
| **Rolling back worker v1 after v2 messages shipped** | In-flight v2 becomes poison requests | Keep dual-read/park v2/drain |
| **Adding required DB columns alongside schema rollouts** | Old workers fail writes | Expand–migrate–contract |
| **Renaming `ExecutionContext` keys across restarts** | Readers lose checkpoints → replays/gaps | Backward context readers/migration tests |
| **Changing identifying `JobParameters` to bypass restart errors** | Creates new `JobInstance`, risking duplicate writes | Preserve run identity; recover metadata properly |
| **Letting worker v1 ignore unknown currencies** | v1 misprocesses JPY/EUR | Semantic feature gates or isolated routing |
| **Trusting `@JsonIgnoreProperties(ignoreUnknown=true)` for safety** | Unknown fields can alter business meaning | Validate domain invariants and legacy binary behavior |
| **Leaving Java default typing enabled on untrusted brokers** | Class-resolution/deserialization exploits | Type allowlists and bounded formats |
| **Treating Schema Registry as business source of truth** | Registry only checks structural rules | Contract tests + ledger reconciliation |
| **Tagging Prometheus with `messageId`/`requestId`** | Cardinality explosion | Low-cardinality labels + traces/logs |
| **Changing reader code, DB schema, and protocol together** | Impossible to isolate which layer regressed | Phased rollouts behind versioned gates |
| **Changing emit version mid-retry for one request** | Breaks correlation/identity and payload semantics | Stable logical requests and operation IDs |
| **Ignoring payload size growth after adding fields** | Broker rejections, GC/OOM, latency spikes | Byte/limit/p99 benchmarks |
| **Trusting `COMPLETED` without reconciliation** | Missing/duplicate business operations can still exist | Compare manifest→ledger and external side effects |

## 23. Production checklist before deploying a new message schema

- [ ] Confirmed Spring Batch mode: remote chunking, remote partitioning, or custom broker pipeline.
- [ ] Complete map of **request, reply, error, and control messages** with destinations.
- [ ] Separated wire type, envelope/protocol version, payload schema, and business contract version.
- [ ] `messageType` and schema IDs/aliases are stable and independent of Java package names.
- [ ] Separate namespaces/subjects exist for requests, replies, and partition dispatch.
- [ ] Explicit supported versions and emission version configured per producer/consumer.
- [ ] Golden v1/v2 byte fixtures and contract tests run against **old/new binaries**, never regenerated from new serializers.
- [ ] Schema Registry compatibility mode aligns with **backward/forward/full/transitive** semantics.
- [ ] For long retention/DLQs, transitive tests or offline migration paths exist for older versions.
- [ ] Readers/decoders validate missing/null/unknown fields, numeric precision, currency/units, enums, and identities.
- [ ] No generic Java native deserialization on untrusted data; type allowlists and ACLs enforced.
- [ ] Validated max serialized/decompressed bytes, item counts, nesting depth, and payload shapes.
- [ ] Semantic tests cover default currencies/units, sequencing, rounding, and operation identity.
- [ ] Request IDs/correlation remain stable per logical request; `businessOperationId` endures across retries/rechunking.
- [ ] Both v1/v2 replies and success/error/control paths are tested—not just request happy paths.
- [ ] `ChunkRequest`/`ChunkResponse` and `StepExecutionRequest` convert to **exact framework types** at builder boundaries.
- [ ] Every Spring Integration/JMS adapter is wired with the right message converter and header mapper.
- [ ] Broker delivery/ACK/durability semantics verified under schema mismatch and crashes.
- [ ] Unsupported versions quarantine/DLQ with audit; transient DB errors retry boundedly; unknown commits reconcile.
- [ ] Writers enforce idempotency ledgers/unique operation keys inside the business write transaction where possible.
- [ ] Manifest-to-ledger reconciliation and external side-effect checks exist outside DB-local TXs.
- [ ] `JobRepository` schema and `ExecutionContextSerializer`/reader checkpoints support restarts from v1.
- [ ] `Partitioner` names, input snapshots, and identifying `JobParameters` stay unchanged for restarting `JobInstance`s.
- [ ] DB migrations follow expand–migrate–contract so old/new workers coexist during rollout.
- [ ] Rollout order (**consumer-first** for backward compatibility) and request/reply matrix verified.
- [ ] Producers keep emitting v1 until zero v1 consumers remain on shared destinations.
- [ ] v2-only features are gated separately with a safe way to revert emission without losing in-flight v2.
- [ ] For breaking changes, versioned destinations/types and migration paths exist for outstanding requests.
- [ ] Prior to binary rollback, audited **ready, unacked, prefetch, scheduled, retry, DLQ, pending replies, and archives**.
- [ ] Shutdown/drain hooks and termination grace periods accommodate chunk transaction duration.
- [ ] Worker readiness checks essential dependencies/contracts without turning backlog spikes into crash loops.
- [ ] Manager rolling deploys cannot spawn concurrent uncontrolled `JobExecution`s/owners over the same scope.
- [ ] Metrics track `schemaVersion`, decode failures, DLQ, redeliveries, unmatched replies, queue age, and p99 payload size.
- [ ] Metric tags stay low-cardinality; trace/operation IDs live in retention/RBAC-governed logs/traces.
- [ ] Canary alerts and rollback/roll-forward plans rehearsed with in-flight v2 messages.
- [ ] Tested failure injection pre/post DB commit, lost replies, broker failover, and stale worker owners.
- [ ] Tested restarting legacy `JobInstance`s from genuine v1 `ExecutionContext` records.
- [ ] Decoder retirement policy anchored to **data retention lifespan**, not merely deployment tags.
- [ ] Post-test/rollout reconciliation covers all logical operations with zero unapproved gaps or duplicates.

## 24. Summary

**Versioning message schemas** is a core part of distributed Spring Batch deployment architecture—not just adding a field to JSON. Whenever managers and workers can run mixed versions, manage **wire format, envelope, payload schema, business semantics, request/reply correlation, and persisted restart context** as independent contracts.

The standard safe rollout path is **consumer dual-read first, producers emitting the older version until every consumer is ready, then canarying the new emission**, while rollbacks always account for **already-emitted messages** in brokers/DLQs and committed DB effects. For breaking changes, adopt **new destinations/types or coordinated migrations** instead of forcing legacy consumers to handle payloads they were never built for.

Above all, **schema compatibility does not guarantee transaction or restart compatibility**. A v2 payload that decodes cleanly can still miscalculate currencies, double-write on retry, drop checkpoints across `ExecutionContext` changes, or break v1 manager replies. Declare a rollout successful only after **mixed-version tests, failure injection, `JobRepository` restart tests, and business manifest-to-ledger reconciliation** all pass.

### Official references

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — remote chunking, partitioning, worker execution, and restarts.
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html) — manager/worker builders, Spring Integration channels, and replies.
- [Spring Batch 5.2 — `ChunkRequest`/`ChunkResponse` APIs](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/package-summary.html) — framework chunk message types.
- [Spring Batch 5.2 — `StepExecutionRequest` API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/package-summary.html) — partition requests and handlers.
- [Spring Batch 5.2 — `ExecutionContextSerializer`](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/repository/ExecutionContextSerializer.html) — persisted checkpoint serialization.
- [Spring Batch 5.2 — Metadata Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — `JobRepository` and context/execution tables.
- [Spring Framework 6.2 — JMS `MappingJackson2MessageConverter` API](https://docs.spring.io/spring-framework/docs/6.2.15/javadoc-api/org/springframework/jms/support/converter/MappingJackson2MessageConverter.html) — type ID mappings and text/bytes JSON conversion.
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — inbound/outbound adapters and headers.
- [Jakarta Messaging 3.1 — Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — `JMSCorrelationID`, delivery/ACK, and redelivery.
- [Confluent Schema Registry — Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html) — backward/forward/full and transitive modes across Avro/Protobuf/JSON Schema.
- [Apache Avro — Specification](https://avro.apache.org/docs/1.12.0/specification/) — reader/writer schema resolution, field defaults, and aliases.
- [Protocol Buffers — Updating a Message Type](https://protobuf.dev/programming-guides/proto3/#updating) — field numbers, wire compatibility, and reserved fields.
- [JSON Schema — Object / Additional Properties](https://json-schema.org/understanding-json-schema/reference/object#additionalproperties) — strict/lenient JSON schema evolution.
- [Micrometer — Counters and Timers](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — metrics for decode failures, retries, and saturation.
- [Spring Boot 3.4 — Metrics and Observability](https://docs.spring.io/spring-boot/3.4/reference/actuator/metrics.html) — Actuator/Micrometer telemetry in deployments.
