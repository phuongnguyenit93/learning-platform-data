# Versioning Message Contracts in Distributed Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Define a **message contract** among manager, broker, and workers in remote partitioning or remote chunking, separating schema, semantics, delivery, and transactions.
- Explain **backward compatibility**, **forward compatibility**, **full compatibility**, and the risks when manager/workers run multiple versions concurrently.
- Design a message envelope containing `messageType`, `schemaVersion`, business identity, correlation, payload, and well-defined optional fields.
- Classify **compatible** vs. **breaking** changes: adding fields, changing types, renaming, new enums, shifting unit meanings, or changing checkpoint interpretation.
- Write an illustrative JSON codec in Java 17/Jackson so a worker reads two contract versions, rejects unknown versions, and validates data.
- Plan rolling deployments, rollbacks, legacy backlog handling, retries/DLQ, schema migrations, and cross-version contract testing.
- Protect idempotency, restarts, and business outcomes when messages redeliver, replies get lost, or two workers run different versions.
- Measure useful throughput, deserialization errors, per-schema backlogs, and resource status to choose the right scaling strategy.

## 1. Why Does Message Contract Versioning Matter?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, a large data job can raise throughput via parallel steps, partitioning, or workers running across multiple JVMs. When work crosses a broker, **manager and worker no longer invoke a regular in-process Java method**: data must be encoded into a message, sent over the network, decoded, and reinterpreted.

Suppose a remote chunking job runs continuously for three hours:

1. Manager version **v1** emits requests containing 200 orders per chunk.
2. RabbitMQ or Kafka holds a backlog of thousands of v1 requests.
3. The team deploys worker **v2** to add a data classification code.
4. Worker v2 fails to read a renamed field, or treats a monetary unit using the new scale instead of the old one.
5. Old requests bounce through retries/DLQs while the manager keeps publishing new work, breaking SLAs and complicating restarts.

Sometimes a message deserializes cleanly yet is **misinterpreted**: that is even more dangerous than a parse failure, because workers can commit wrong results while the job reports success.

**Message contract versioning** is the discipline of defining, publishing, evolving, and testing **both format and semantics** of messages so multiple producer/consumer versions can coexist safely.

~~~mermaid
flowchart LR
    M1["Manager v1"] --> Q["Broker: old and new requests"]
    M2["Manager v2"] --> Q
    Q --> W1["Worker v1"]
    Q --> W2["Worker v2"]
    W1 --> D["Shared Business DB / API"]
    W2 --> D
    W1 --> R["Reply channel"]
    W2 --> R
    R --> M2
    R --> M1
~~~

Never ask only "can the JSON still parse?". Ask as well: "does the worker understand the exact same business operation?", "will the old manager understand the reply?", and "will replaying the message create extra side effects?".

## 2. Identify Contract Boundaries Before Choosing Tools

A distributed Spring Batch pipeline spans multiple contracts, not just one JSON document.

| Contract | Producer / Consumer | Content | Compatibility Mechanism |
| --- | --- | --- | --- |
| **Request message** | Manager → worker | Step/partition assignment or chunk items | Message serializer, schema, routing |
| **Reply message** | Worker → manager | Outcome, correlation, status, and error details | Manager's reply decoder |
| **`ExecutionContext` metadata** | Spring Batch ↔ `JobRepository` | Assignments, checkpoints, job/step state | `ExecutionContextSerializer`, JDBC metadata |
| **Business data contract** | Worker → DB/API/file | Business keys, versions, and final side effects | DB schema, API contracts, idempotency |
| **Observability contract** | Manager/worker → monitoring | Error codes, trace/correlation, version tags | Log/metric naming and compatibility |

In **remote partitioning**, the manager typically dispatches **a `StepExecution` identifier** or metadata sufficient for the worker to load the step and context. The worker usually reads its own partition data.

In **remote chunking**, the manager reads input, builds chunks, and sends **item contents** to workers for processing/writing. Versioning item payloads is often even more critical because the broker carries real business data.

~~~mermaid
flowchart TD
    A["Manager creates work"] --> B["Message converter / wire schema"]
    B --> C["RabbitMQ / Kafka / Middleware"]
    C --> D["Worker message converter"]
    D --> E["Business operation"]
    E --> F["DB commit / idempotency"]
    E --> G["Reply converter / reply schema"]
    G --> H["Manager correlation"]
    A --> J["Spring Batch JobRepository"]
    E -. "Worker StepExecution state when used" .-> J
    J --> K["ExecutionContextSerializer: separate metadata format"]
~~~

**Critical distinction:** changing `ExecutionContextSerializer` in `JobRepository` **does not change** the broker's message converter. Conversely, switching JSON/Avro/Protobuf on the request channel **does not migrate** already-persisted checkpoints.

When this lesson says "versioning a message contract," by default it refers to **the request/reply wire contract**. Impacts on `JobRepository` and `ExecutionContext` must be analyzed separately because one worker may need to read both kinds of state.

## 3. What Does a Message Contract Include?

A solid contract defines far more than field names:

| Element | Examples | Question to Lock Down Before Deploy |
| --- | --- | --- |
| **Message type** | `order-chunk-request`, `order-chunk-result` | How does the consumer choose the right handler? |
| **Schema version** | `schemaVersion=1` or `2` | Which versions are accepted? |
| **Business/work identity** | `snapshotId`, `operationKey` | Does replaying the same work keep the key stable? |
| **Correlation** | `requestId`, `chunkKey` | Which request/step does this reply tie to? |
| **Payload** | Item list or `stepExecutionId` | Types, required fields, units, and size bounds? |
| **Headers** | Content type, trace, tenant, attempt | Which headers actually survive broker transit? |
| **Status/result** | `SUCCESS`, `RETRYABLE_ERROR` | How does an older manager handle a new status? |
| **Validation** | Valid ranges, non-empty keys | Should bad data be rejected or defaulted? |
| **Delivery semantics** | Ack, redelivery, retry, DLQ | Can a message be processed more than once? |
| **Security** | Auth, allowed types, payload size | Does it block unsafe deserialization and unauthorized replays? |

Some fields represent **schema**, while others belong to **protocol/lifecycle**. For instance, adding `traceId` is an observability change; changing `operationKey`'s meaning from "one logical chunk" to "per attempt" is a **breaking semantic change** even though both remain Strings.

### Three Identifiers to Keep Separate

- **`messageId`**: identifies a published message, which may change on new attempts; useful for transport tracing.
- **`operationKey`**: identifies a logical unit of work protected against duplicate execution; must remain stable across retries/redeliveries of **the same work**.
- **Business key**: e.g. `(snapshotId, orderId, sourceVersion)` to write the right business outcome even if partitions/chunks are re-sliced.

Never rely solely on `JobExecutionId` or `StepExecutionId` to guard against duplicate side effects **across distinct reprocess runs/instances**: technical IDs can change while the underlying business order remains the same order.

## 4. Backward, Forward, and Full Compatibility

Both compatibility directions must be stated in terms of **producer** and **consumer**.

- **Backward compatibility**: **new consumers** can read/interpret messages created by **old producers**.
- **Forward compatibility**: **old consumers** can read/interpret messages created by **new producers**.
- **Full compatibility**: both directions hold across the announced scope of change.
- **Breaking change**: at least one direction breaks, causing outages or corrupted data if deployed out of order.

| Producer Emits | Consumer Reads | Compatibility Question |
| --- | --- | --- |
| v1 | v1 | Existing baseline |
| v1 | v2 | **Backward**: can new workers drain old backlogs? |
| v2 | v1 | **Forward**: can old workers read new requests? |
| v2 | v2 | Does the new version operate cleanly standalone? |

Simply adding an optional field does not automatically guarantee forward compatibility. If v1's decoder **rejects unknown fields**, v2 adding `traceId` still breaks v1 workers. If worker v1 enforces `schemaVersion == 1`, it also rejects v2 messages even though every old field remains intact.

### Example of a Seemingly Small Change

V1:

~~~json
{
  "messageType": "order-chunk-request",
  "schemaVersion": 1,
  "snapshotId": "orders-2026-11-25",
  "operationKey": "orders-2026-11-25:chunk-0042",
  "items": [
    { "orderId": 421, "amountMinor": 125000 }
  ]
}
~~~

V2 adds `traceId`:

~~~json
{
  "messageType": "order-chunk-request",
  "schemaVersion": 2,
  "snapshotId": "orders-2026-11-25",
  "operationKey": "orders-2026-11-25:chunk-0042",
  "items": [
    { "orderId": 421, "amountMinor": 125000 }
  ],
  "traceId": "trace-bf35"
}
~~~

Worker v2 can be written to understand **both schema 1 and 2**; that is backward compatibility. Worker v1 knowing only schema 1 may reject schema 2; in that case there is **no forward compatibility**. The safe rollout order is **upgrading all relevant consumers to understand v2 before any producer begins emitting v2**.

If an additive change truly needs to be readable by worker v1, design unknown-field rules and versioning policies upfront (such as keeping the compatible contract's major version, or ensuring v1 already tolerates extensions). Never arbitrarily bump version numbers expecting decoders to adapt automatically.

## 5. Classifying Schema Changes vs. Semantic Changes

| Change | Compatibility | Specific Conditions |
| --- | --- | --- |
| Add **optional** field with clear default | Often compatible | Old consumers ignore unknown fields; new consumers handle missing field |
| Add **required** field with no default | Usually breaking against old data | New consumers cannot understand old messages lacking the field |
| Rename `snapshotId` to `sourceId` | Usually breaking | Requires aliasing/migration without changing meaning |
| Change `orderId` from `long` to String | Potentially breaking | Decoder, precision, canonicalization, and equality must be tested |
| Add enum `PARTIALLY_APPLIED` | Potentially breaking | Old consumers do not know new status; must never default to success |
| Change `amountMinor` from cents to whole currency units | **Semantically breaking** | JSON stays numeric yet monetary results become wrong |
| Change duration from seconds to milliseconds | **Semantically breaking** | Needs a new field or explicit unit marker |
| Change `operationKey` semantics to per-attempt | **Idempotency breaking** | Replays can create duplicate effects |
| Remove field previously required by consumers | Breaking | Remove only after every consumer handles absence |
| Reorder fields in a JSON object | Usually non-breaking with name-based parsers | Avoid positional string parsing |
| Add elements to item array | Schema-valid yet changes **work content** | Keys/dedup, counts, and chunk semantics require separate checks |
| Change compression/content-type encoding | Breaking if receiver lacks support | Requires codec negotiation, headers, and staged rollout |
| Change reply path/routing | Protocol breaking | Old messages may target destinations with no remaining consumers |

**Principle:** schema-level compatibility is only a necessary condition. Any change causing the same business key to compute a different outcome, or breaking retry idempotency, is still a breaking change for distributed batch systems.

### Never "Swallow Errors" When Essential Fields Are Missing

- Missing `traceId`: may be nullable if used purely for tracing.
- Missing `snapshotId` or `operationKey`: must reject/fail explicitly since data scope or deduplication cannot be determined.
- `orderId=0` produced by a parser defaulting a missing required field: treat as invalid if the domain requires positive IDs.
- Unknown enum: never default to `SUCCESS` or `COMPLETED`.

Provide defaults only when valid in business terms across **all historical data still supported**.

## 6. Version Numbering Strategy and Contract Envelope

No single version numbering scheme is mandatory across all brokers. What matters is agreeing on **how messages are emitted and decoded**.

A contract might look like:

~~~json
{
  "messageType": "order-chunk-request",
  "schemaVersion": 2,
  "messageId": "pub-001f",
  "operationKey": "orders-2026-11-25:chunk-0042",
  "snapshotId": "orders-2026-11-25",
  "traceId": "trace-bf35",
  "items": [
    { "orderId": 421, "amountMinor": 125000 }
  ]
}
~~~

Suggested conventions:

1. `messageType` identifies the **request/reply kind**, independent of JVM class names.
2. `schemaVersion` describes **the payload contract of that message type**, not the application release or `JobRepository` version.
3. `messageId` serves transport/tracing and can differ on every publish attempt.
4. `operationKey` and business keys enable safe reprocessing.
5. `snapshotId` must point to versioned/manifest-pinned input.
6. `traceId` is optional; v1 messages lacking it must still decode cleanly on newer decoders.
7. `amountMinor` bakes the unit directly into its name; avoid an ambiguous `amount` field lacking currency/scale.
8. Sensitive data, access tokens, or secrets must not appear in the envelope.

If using `major.minor`, you can reserve **major** for breaking changes and **minor** for additive compatible changes. However, this only works if serializers/decoders and registries actively enforce accepted versions. The Java example in the next section uses an **integer** `schemaVersion`, handling v1 and v2 explicitly; do not blindly apply library Semantic Versioning to wire formats.

### Version in Payload or Header?

| Location | Advantage | Risk |
| --- | --- | --- |
| Payload `schemaVersion` | Travels alongside raw bytes when persisted/replayed | Consumer must parse the envelope to pick a codec |
| Broker header | Can select converter/handler before parsing payload | Headers may be stripped across bridges/retries/DLQs |
| Schema Registry ID | Centralized Avro/Protobuf/JSON Schema governance | Requires registry infrastructure, rollout flow, and caching/availability |
| Per-version topic/queue | Isolates incompatible consumers | Increases routing, migration, and backlog tracking complexity |

You can combine both (e.g., `contentType` header and `schemaVersion` in payload), provided you define **the source of truth** if they ever conflict. If schema metadata lives solely in headers, verify every adapter/middleware preserves headers across redeliveries, topic bridges, and DLQs.

## 7. Java 17 Example: Decoder Handling V1 and V2 Safely

This is an **application-defined contract example** for a remote chunking request; it is **not the built-in JSON** of `ChunkRequest` or `StepExecutionRequest` inside Spring Batch Integration.

We use Jackson Databind supporting Java records. The v2 decoder accepts both v1 and v2 messages; any other version is explicitly rejected. Only v2 carries `traceId`.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class OrderChunkCodec {

    private static final int MAX_BYTES = 1024 * 1024; // Example only.
    private static final ObjectMapper MAPPER = new ObjectMapper()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);

    public record Item(long orderId, long amountMinor) {}

    public record RequestV1(
            String messageType,
            int schemaVersion,
            String snapshotId,
            String operationKey,
            List<Item> items) {}

    public record RequestV2(
            String messageType,
            int schemaVersion,
            String snapshotId,
            String operationKey,
            List<Item> items,
            String traceId) {}

    // Stable internal worker shape after decoding either version.
    public record CanonicalRequest(
            String snapshotId,
            String operationKey,
            List<Item> items,
            String traceId) {}

    public static CanonicalRequest decode(byte[] bytes)
            throws JsonProcessingException {

        if (bytes == null || bytes.length == 0
                || bytes.length > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid message size");
        }

        JsonNode root = MAPPER.readTree(bytes);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        if (!"order-chunk-request".equals(
                root.path("messageType").asText(null))) {
            throw new IllegalArgumentException("Unsupported messageType");
        }

        int version = root.path("schemaVersion").asInt(-1);

        CanonicalRequest request = switch (version) {
            case 1 -> {
                RequestV1 v1 = MAPPER.treeToValue(
                        root, RequestV1.class);
                yield new CanonicalRequest(
                        v1.snapshotId(), v1.operationKey(),
                        v1.items(), null);
            }
            case 2 -> {
                RequestV2 v2 = MAPPER.treeToValue(
                        root, RequestV2.class);
                yield new CanonicalRequest(
                        v2.snapshotId(), v2.operationKey(),
                        v2.items(), v2.traceId());
            }
            default -> throw new IllegalArgumentException(
                    "Unsupported schemaVersion: " + version);
        };

        validate(request);
        return request;
    }

    private static void validate(CanonicalRequest request) {
        if (request.snapshotId() == null
                || request.snapshotId().isBlank()
                || request.operationKey() == null
                || request.operationKey().isBlank()
                || request.items() == null
                || request.items().isEmpty()) {
            throw new IllegalArgumentException(
                    "Required message fields missing");
        }

        Set<Long> seenOrderIds = new HashSet<>();
        for (Item item : request.items()) {
            if (item == null || item.orderId() <= 0
                    || item.amountMinor() < 0
                    || !seenOrderIds.add(item.orderId())) {
                throw new IllegalArgumentException("Invalid order item");
            }
        }
    }
}
~~~

### Examining the Example Carefully

- `decode` acts as the **boundary** between semi-trusted transport bytes and business logic. Only after decoding/validation do items reach worker logic.
- V1 lacking `traceId` normalizes to null. Never treat other required fields as optional.
- Every accepted version is explicitly listed. An unknown v3 is deliberately rejected.
- `FAIL_ON_UNKNOWN_PROPERTIES=false` is a **compatibility choice for additive fields** within supported versions; required fields and payload bounds are still enforced. It must never be used to silently accept arbitrary versions or bad data.
- The code caps messages at 1 MiB for illustration. Real caps depend on the broker, p95/p99 payload sizes, memory, and SLAs.
- The example assumes positive `orderId` and non-negative `amountMinor`; real domains may need refunds/signed amounts, currency codes, and extra checks.
- The record DTOs represent **versioned wire schemas**, and should not directly replace business entities/JPA entities.

**Never embed Spring Batch beans inside this codec.** In a real system, a Spring Integration adapter or consumer invokes the codec, converts to `CanonicalRequest`, and then delegates to service/worker logic.

### Why Might V1 Still Fail to Read V2?

Worker v1 may accept only `schemaVersion=1`. Worker v2 as shown accepts both 1 and 2. Hence, before emitting `schemaVersion=2`, upgrade consumers first. Setting `FAIL_ON_UNKNOWN_PROPERTIES=false` on worker v2 **has no effect** on whether worker v1 accepts V2.

To stay on the v1 wire format until rollout finishes, producer v2 can **temporarily emit V1** behind a feature flag. Never `dual-publish` two copies of the same operation onto two queues without explicit identity/dedup/ownership: two workers could write the same business effect simultaneously.

## 8. Reply Contracts Must Be Versioned Independently

Many teams version requests and forget that the manager is also a **reply consumer**.

Illustrative logical reply:

~~~json
{
  "messageType": "order-chunk-result",
  "schemaVersion": 1,
  "operationKey": "orders-2026-11-25:chunk-0042",
  "status": "SUCCESS",
  "processedCount": 1,
  "workerId": "worker-pod-07"
}
~~~

A newer version might add `resultChecksum`, `retryAfterMs`, or status `PARTIAL`. In that case:

- An older manager may not recognize `PARTIAL`. Never default unknown statuses to `SUCCESS`.
- `processedCount` must clarify whether it counts items read, items written, or distinct committed business effects.
- `operationKey` in the reply must match the logical request, never a publish attempt ID.
- Late replies may arrive **after** timeout or while the manager already reprocessed K. Correlation and dedup must tolerate duplicate/out-of-order replies per contract.
- Reply `schemaVersion` can evolve on a different cadence from requests. Use **type + version** to select the decoder.

~~~mermaid
sequenceDiagram
    participant M as Manager v2
    participant Q as Middleware
    participant W as Worker v2
    participant DB as Business DB
    M->>Q: Request v1 (operationKey K)
    Q->>W: Deliver K
    W->>DB: Commit effect K
    W->>Q: Reply v1 / K / SUCCESS
    Note over Q,M: Reply delayed or lost
    Q-->>M: Reply K (possibly duplicate)
    M->>M: Dedup / correlate by K and step status
~~~

This diagram illustrates **custom-defined contracts**, not claiming Spring Batch uses those exact JSON fields. When using framework adapters with built-in protocols, preserve the release-appropriate protocol and message converters.

## 9. Interaction with Remote Partitioning, Remote Chunking, and `JobRepository`

### 9.1. Remote Partitioning

A remote worker is typically assigned a `StepExecution` holding partition metadata. In common Spring Batch Integration setups, the manager sends a request carrying an identifier such as `stepExecutionId` and the worker queries `JobRepository` for metadata.

When versioning this architecture:

- Never alter `StepExecutionRequest` schemas without ensuring both manager and worker adapters understand them.
- Check framework versions, transport serializers/converters, headers/correlation, and worker access to the repository.
- Ensure application keys in `StepExecutionContext` (`inputKey`, `startId`, `endExclusive`) do not change types/semantics across restarts.
- Test **metadata `ExecutionContextSerializer`** independently from the message converter.
- If an old manager still has pending requests queued in the broker, new workers must understand **old requests** or let old queues drain before switching protocols.

### 9.2. Remote Chunking

The manager usually reads and builds chunks while workers process and write. Because messages carry items, changing `OrderV1 → OrderV2` directly impacts:

- Chunk deserialization in the broker.
- Business validation and mapping.
- Monetary units, timezones, nullability, ordering, and source versions.
- Batch writers and target DB constraints.
- Reply protocols and manager checkpoints.

**The manager finishing reading does not mean chunks committed.** Requests can redeliver when a worker commits DB yet loses the ACK/reply. Thus, new contracts must preserve business keys and idempotency semantics, not just JSON types.

### 9.3. Never Conflate Versions Across State Layers

| Version | Where Managed | Always the Same Version? |
| --- | --- | --- |
| Message wire schema | Request/reply adapters, registry, or payload | **No** |
| `ExecutionContext` application state | `JobRepository`, worker metadata | **No** |
| Business snapshot version | Manifest/`JobParameters`/source DB | **No** |
| Service/app release | Artifact/container image | **No** |
| DB schema migration | Flyway/Liquibase or DBA ops | **No** |

An application release 2.3 may need to decode v1/v2 message contracts, v1 metadata checkpoints, and v7 snapshots. Collapsing everything into a single "version 2" makes rolling deployments and rollbacks much harder.

## 10. Choosing JSON Schema, Avro, Protobuf, or Managed DTOs?

Every option brings trade-offs; no single format fits every job:

| Choice | Pros | Risks / Conditions |
| --- | --- | --- |
| JSON + explicit DTO decoder | Human-readable/loggable, easy fixture testing | Must manually enforce required fields, enums, units, and compatibility |
| JSON Schema | App-independent contract validation | Must standardize versioning/validators and run real consumer tests |
| Avro + Schema Registry | Tooling-enforced schema evolution and compatibility checks | Needs registry/ops workflow; producers/consumers must align subjects and policies |
| Protobuf | Compact payloads, numbered schema fields, codegen | Never reuse field numbers; manage unknown/default semantics |
| Java native serialization | Convenient for Java objects in one system | Classpath coupling, security/compatibility risks, poor fit for untrusted messages |
| Spring Batch Integration protocol DTOs | Native Batch flow integration | Do not alter internal fields/codecs arbitrarily; bound to framework version |

A Schema Registry can block certain compatibility-breaking structural changes per configured rules, yet **cannot detect** that you changed `amountMinor` from cents to whole units or altered `operationKey` semantics. Contract tests and business reviews remain essential.

With Protobuf, preserve **field numbers** and reserve removed field numbers/names to prevent accidental semantic reuse. With Avro, understand reader/writer schemas, defaults, and evolution order. With JSON, specify rules for unknown/null/missing fields and large numeric types.

Never declare distributed transaction/retry safety solely because a "schema check PASSED."

## 11. Safe Rolling Deployment Plan

A long-running batch job can have messages in flight **before, during, and after** a deployment. Stage rollouts into verified phases.

**Phase 0 — Inventory:** record running producers/consumers, topics/queues, message types/versions sitting in backlogs and reply channels, and which `JobInstance`s may still need restarting against old metadata.

**Phase 1 — Expand-read:** deploy new workers capable of **reading both v1 and v2**, while the manager **continues emitting only v1**. Verify new workers drain v1 backlogs, handle errors/retries, and write accurate data.

**Phase 2 — Readiness check:** once every consumer understands the new contract (including autoscaled workers, standbys, and rollback targets), emit controlled v2 canaries. Verify the manager also understands replies emitted by new workers.

**Phase 3 — Switch-write:** flip producers to emit v2. Monitor decode errors, version ratios, backlogs, DLQs, useful throughput, and reconciliation. Maintain a real feature flag and rollback plan.

**Phase 4 — Contract-read:** drop v1 support only when **zero v1 messages remain pending, in-flight, retrying, in DLQs awaiting replay, or in `JobInstance`s needing old-contract restarts**. Retention policies and business windows dictate this timeline.

~~~mermaid
flowchart TD
    A["Measure v1 backlog and inventory"] --> B["Deploy consumers reading v1 + v2"]
    B --> C["Keep producers emitting v1, test rollback"]
    C --> D["Canary emit v2"]
    D --> E{"Consumers/replies/DB healthy?"}
    E -->|"Yes"| F["Switch-write v2, monitor"]
    E -->|"No"| G["Revert producer to v1, handle already-emitted v2"]
    F --> H["Drain remaining v1 + retries/DLQ/restarts"]
    H --> I["Once zero dependencies remain, drop v1 support"]
~~~

### Rollback Traps

Once the manager has published many v2 messages, **rolling all workers back to v1** can leave a v2 backlog with no consumers able to read it. A safe rollback plan typically keeps at least a pool of v2-capable workers to drain/reconcile, or includes tested migrations/replays. "Reverting the Docker image to the previous tag" is not a complete rollback.

Likewise, **dual-publishing** one operation to both v1 and v2 topics is no free upgrade: it risks parallel double processing. If shadow runs are genuinely needed for comparison, isolate a non-mutating shadow path or enforce strict idempotency/correlation/ownership.

## 12. Retry, Redelivery, and Cross-Version Idempotency

Messaging commonly delivers **at-least-once**: the same request may execute multiple times. Contracts must keep the key identifying identical effects stable across retries, worker versions, and wire format transitions.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker v1
    participant B as Worker v2
    participant D as Business DB
    M->>Q: Request v1, operation K
    Q->>A: Deliver K
    A->>D: Commit order 421
    Note over A,M: ACK/reply lost
    Q->>B: Redeliver v1 / K
    B->>D: Attempt write order 421
    D-->>B: PK/UPSERT/ledger blocks duplicate side effect
    B-->>M: Reply completed K
~~~

To stay safe:

- **Business keys** must stay durable and identically defined across worker v1 and v2.
- `operationKey` must never mint a fresh UUID merely because a request retried.
- Databases should enforce unique constraints/ledgers/idempotency guards matching business rules.
- Matching `schemaVersion` does not create a shared transaction across broker and DB.
- Never alter accumulation rules, versions, monetary units, or outbox events while claiming "just a schema update."
- Late old replies must still be recognized by the manager via correlation and current state.
- When business effects committed yet metadata/ACKs lagged, a new worker may reprocess; **reconcile outputs** rather than trusting offsets or queue depth alone.

PostgreSQL example protecting records by business key and source version:

~~~sql
CREATE TABLE imported_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    amount_minor BIGINT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

~~~sql
INSERT INTO imported_order(
    snapshot_id, order_id, source_version, amount_minor
)
VALUES (:snapshotId, :orderId, :sourceVersion, :amountMinor)
ON CONFLICT (snapshot_id, order_id) DO UPDATE
SET source_version = EXCLUDED.source_version,
    amount_minor = EXCLUDED.amount_minor
WHERE imported_order.source_version < EXCLUDED.source_version;
~~~

That condition stops an older-version replay from overwriting a newer version. It **does not automatically guard** payment API calls, audit triggers, emails, or outbox events if each invocation triggers external side effects. Those require dedicated downstream idempotency keys, transactional outbox/inbox, or compensation per contract.

**Note:** when one chunk contains multiple items, a chunk-level `operationKey` helps request correlation/dedup, yet writers should still deduplicate **per business item**, because chunk boundaries can shift during deliberate reprocessing.

## 13. Backlogs, Retry Topics, DLQs, and Stale Messages

Not all old messages sit neatly in the ready queue:

| Where Messages Sit | Situation During Version Upgrade | Action |
| --- | --- | --- |
| Request ready queue | Producer v1 built an undelivered backlog | New workers must decode v1 |
| Unacked / in-flight | Old workers processing, may redeliver | Do not terminate old workers without understanding ownership/ACKs |
| Retry/delayed queue | V1 messages waiting hours in backoff | Retain old decoder until drained |
| DLQ | Old poison messages replayed days later | Keep fixtures/codecs and tested replay policies |
| Reply channel | V1 reply arrives after manager upgraded | Manager must decode older replies |
| Kafka retained log | V1 records remain in partitions within retention | New consumers must understand records at their offsets |
| `JobRepository` | Old checkpoints remain after queues empty | Metadata codecs and state migrations are separate concerns |

If consumer v2 accepts only schema v2, a v1 message can look like poison and loop indefinitely. Conversely, a consumer might **decode v1 yet mis-map fields**, silently committing wrong data. Both failure modes must be caught with fixtures.

### Classify Errors Right at the Boundary

1. **Transport transient**: broker/network timeout; bounded retries with backoff.
2. **Dependency transient**: DB deadlock, API 429; bounded retries with backoff, keeping the business key intact.
3. **Schema unknown**: `schemaVersion=3` when worker only knows 1/2; fail explicitly and route to compatibility/DLQ workflows—no hot retry loop.
4. **Message malformed**: missing `snapshotId`, wrong type, oversized payload; reject/quarantine per policy.
5. **Business permanent**: source record violates domain rules; route to data exception handling rather than treating as transient serialization errors.
6. **Reply/correlation mismatch**: worker may have committed while manager could not correlate the reply; reconcile before resending.

**A DLQ does not mean the job succeeded.** If DLQ messages represent mandatory business items, steps/jobs must report failure or block final publishing steps from completing. When replaying from a DLQ, never assign a new `operationKey` that bypasses deduplication guards.

RabbitMQ has ready/unacked counts and dead-letter semantics per queue/exchange; Kafka has consumer group offsets, partition lag, and application/framework retry topics. **Never rely on a single generic backlog metric** ignoring middleware differences.

## 14. Security and Schema Validation

When deserializing messages, workers process data crossing a network/broker trust boundary. Even when producers are internal services, payloads can break due to misconfigurations, bugs, stale retries, or compromised channels.

Key principles:

- Accept only `messageType` and `schemaVersion` values on an explicitly deployed **allowlist**.
- Bound byte sizes, items per chunk, JSON nesting depth, String lengths, and object graph size.
- Never run Java native serialization on untrusted data without strict controls; guard against deserialization gadgets and code execution risks.
- Never enable unrestricted Jackson default typing accepting arbitrary class names from payloads.
- For Avro/Protobuf, validate schema IDs/subjects, message types, compatibility policies, and size caps.
- Enforce TLS, broker auth, topic/queue ACLs, and least privilege to prevent spoofed worker results.
- Never embed access tokens, passwords, private keys, `DataSource`s, or Spring runtime beans in the contract.
- Never let `inputKey`/URLs from messages make workers read arbitrary files or hit internal endpoints (SSRF/path traversal).
- Error logs may include `schemaVersion`, `messageType`, hashes/correlations, and error codes; never dump full customer payloads.
- Restrict secrets and access controls on DLQs; failed messages still contain sensitive data.

**Never substitute unknown-field tolerance for validation.** Section 7's codec ignores additive fields within *supported versions* while still enforcing `snapshotId`, `operationKey`, and valid items.

## 15. Monitoring: Watch Contracts, Not Just CPU

A message contract change can tank business throughput even while worker pods look healthy, because consumers divert into retries/DLQs or the manager cannot process replies.

| Logical Metric | Purpose |
| --- | --- |
| `messages_consumed_total{type,version}` | Shows which versions are actively received |
| `messages_published_total{type,version}` | Verifies whether producers switched to writing the new version |
| `decode_failure_total{type,version,reason}` | Detects schema/field/size errors |
| `unknown_schema_version_total` | Detects producers emitting versions workers cannot decode |
| `retry_attempts_total` / `dlq_count` | Spots poison messages or botched rollouts |
| `request_ready` / `inflight` / `reply_backlog` | Pinpoints where work is stalled |
| `message_oldest_age_seconds` | Shows whether old backlogs are draining |
| `chunk_end_to_end_seconds` p95/p99 | End-to-end time from publish to manager confirmation |
| `business_items_committed_unique_per_second` | **Useful** throughput, avoiding inflating numbers with retries |
| `step_execution_failed_by_contract_version` | Links schema errors to batch state |
| `reconciliation_missing_or_duplicate` | Detects lost or duplicated business keys |

Metric names are **illustrative suggestions**, not built-in defaults across all Spring Batch, RabbitMQ, Kafka, or Micrometer setups. Keep labels **low-cardinality and bounded** (`type`, `major version`, `reason`); avoid `messageId`/`orderId` labels that explode time-series cardinality.

### Suggested SLOs/Alerts

- Block v2 publishing until consumer readiness thresholds and canary checks pass.
- Alert immediately if `unknown_schema_version_total` increases.
- Alert if v1 message counts **fail to decline** during the drain window.
- Alert if reply backlog grows while request backlog shrinks.
- Measure distinct business items committed post-upsert/dedup rather than equating delivery attempts/s with throughput.
- Forecast retry-queue/DLQ drain time against job deadlines; a single stuck critical message can keep the business window incomplete.

## 16. Contract and Compatibility Test Suite

Test **wire format**, **semantics**, and **resilience**:

| Test Group | Scenario | Expectation |
| --- | --- | --- |
| V1 → v2 consumer | Production-like golden v1 JSON fixture | Decodes to exact canonical request |
| V2 → v2 consumer | Valid v2 JSON with optional trace | Decodes preserving all required fields |
| V2 → v1 consumer | Old worker during rolling deploy | Explicitly supported or blocked by deployment rules |
| Unknown v3 | Worker v2 supports only 1/2 | Rejects with error code; no infinite retries |
| Unknown fields | Request adds extra trace/metadata | Handled per policy without bypassing required validation |
| Missing `snapshotId` | Malformed message | Fails without scanning all shards |
| New enum status | Old manager | Never treats unknown as success |
| Unit change | `amountMinor` changes meaning | Contract test catches semantic drift |
| Oversized payload | Exceeds max bytes/items | Rejects before exhausting memory |
| Duplicate items | Same `orderId` inside one chunk | Detected or handled per domain contract |
| Commit then lost reply | Worker v1/v2 receives same business item again | Zero duplicate side effects |
| Old broker backlog | V1 messages in retry/DLQ | New worker decodes or migration runs cleanly |
| Old metadata | `JobInstance` needs restart | `ExecutionContext` decodes independently of wire codec |
| Rolling deploy | Two-version manager/worker matrix | Compatibility matrix passes in rollout order |
| Rollback | V2 messages already published | Enough v2-capable workers remain to drain v2 or run recovery |
| End-to-end reconciliation | Multiple versions process same snapshot | Complete business keys, accurate payloads/versions |

### Java: Sample JUnit 5 Contract Tests

Assuming `OrderChunkCodec` from Section 7 is on the test classpath:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class OrderChunkCodecTest {

    private static byte[] utf8(String json) {
        return json.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void newConsumerReadsOldV1Message() throws Exception {
        String json = """
            {
              "messageType":"order-chunk-request",
              "schemaVersion":1,
              "snapshotId":"orders-2026-11-25",
              "operationKey":"run:chunk-42",
              "items":[{"orderId":421,"amountMinor":125000}]
            }
            """;

        var request = OrderChunkCodec.decode(utf8(json));

        assertEquals("orders-2026-11-25", request.snapshotId());
        assertEquals("run:chunk-42", request.operationKey());
        assertEquals(421L, request.items().get(0).orderId());
        assertNull(request.traceId());
    }

    @Test
    void readsV2WithOptionalTrace() throws Exception {
        String json = """
            {
              "messageType":"order-chunk-request",
              "schemaVersion":2,
              "snapshotId":"orders-2026-11-25",
              "operationKey":"run:chunk-42",
              "items":[{"orderId":421,"amountMinor":125000}],
              "traceId":"trace-abc"
            }
            """;

        assertEquals("trace-abc",
                OrderChunkCodec.decode(utf8(json)).traceId());
    }

    @Test
    void rejectsUnknownVersion() {
        String json = """
            {
              "messageType":"order-chunk-request",
              "schemaVersion":3,
              "snapshotId":"orders-2026-11-25",
              "operationKey":"run:chunk-42",
              "items":[{"orderId":421,"amountMinor":125000}]
            }
            """;

        assertThrows(IllegalArgumentException.class,
                () -> OrderChunkCodec.decode(utf8(json)));
    }

    @Test
    void rejectsMissingOperationKey() {
        String json = """
            {
              "messageType":"order-chunk-request",
              "schemaVersion":1,
              "snapshotId":"orders-2026-11-25",
              "items":[{"orderId":421,"amountMinor":125000}]
            }
            """;

        assertThrows(IllegalArgumentException.class,
                () -> OrderChunkCodec.decode(utf8(json)));
    }
}
~~~

These tests exercise **an illustrative application codec**. In real environments, save **golden fixtures** from live producers (both requests and replies), test actual version pairs, and verify adapters/brokers preserve headers and correlation. JSON unit tests alone do not prove Spring Batch transactions or restarts work.

### Mandatory Integration Scenarios

1. Create a `JobInstance` from a fixed snapshot; let one partition finish `COMPLETED` and one finish `FAILED`, then restart.
2. Worker v1 commits business DB, loses ACK/reply; worker v2 receives redelivery and writer remains idempotent.
3. Manager v2 reads lingering v1 replies; test both duplicate replies and late replies.
4. Hold v1 messages in retry/DLQ, deploy v2, then replay preserving business keys.
5. Switch `ExecutionContext` codec on a copied `JobRepository` to verify metadata migration is an independent concern.
6. Run representative load with 1, 2, 4, and 8 workers; measure broker lag, DB locks, pool waits, p95 latency, and useful throughput.
7. Kill a worker mid-flight; verify ownership/leasing/fencing or takeover per protocol.
8. Reconcile source–target by business key/version and external side effects before declaring the job successful.

## 17. Release Checklist for a New Contract

Before flipping producers to emit a new schema, the deployment team should confirm:

- [ ] Message types, request/reply versions, required fields, semantics, and units are documented in a versioned contract.
- [ ] A **compatibility matrix** covers old/new managers and old/new workers.
- [ ] New consumers decode **old golden fixtures**, including messages sitting in retry/DLQ queues.
- [ ] Producers switch to the new version only after all relevant consumers deploy matching decoders.
- [ ] Unknown schemas/statuses fail explicitly rather than defaulting to success.
- [ ] Correlation, `operationKey`, and business keys preserve stable semantics across retries and versions.
- [ ] `JobRepository`/`ExecutionContextSerializer` is verified **separately** from broker codecs.
- [ ] A rollback plan exists **post-v2 publishing**, not just reverting container images.
- [ ] Tested commit-then-lost-reply, redelivery, worker crashes, and restarts of the same `JobInstance`.
- [ ] DLQs/replays have clear owners, metrics, retention, and legacy-payload handling plans.
- [ ] Message byte limits, chunk sizes, DB connections, broker backlogs, and SLAs are measured.
- [ ] Business output reconciliation and per-version schema error monitoring are active.
- [ ] Sensitive fields are kept out of logs/DLQs per policy; deserialization restricts types and sizes.

If any mandatory condition remains unverified, keep producers on the older contract while expanding consumer/test coverage. **Rollout speed must never come at the cost of breaking restartability.**

## 18. Scenario Exercise

A Spring Batch remote chunking system imports **5 million orders in 90 minutes** over RabbitMQ. Manager v1 emits JSON:

~~~json
{
  "messageType": "order-chunk-request",
  "schemaVersion": 1,
  "snapshotId": "orders-2026-11-25",
  "operationKey": "orders-2026-11-25:chunk-0200",
  "items": [
    {"orderId": 20001, "amountMinor": 129900}
  ]
}
~~~

The team prepares worker v2 with these changes:

- Add optional `traceId`.
- Rename `amountMinor` to `amount` and start interpreting the number as **major currency units** instead of **minor units**.
- Add reply status `PARTIAL`.
- Plan to regenerate `operationKey` as a fresh UUID on every retry.
- At deploy time, 10,000 v1 requests remain in the request queue, some v1 requests are retrying, and manager v1 is still consuming v1 replies.
- `JobRepository` still holds metadata for unfinished partitions/steps.

**Questions:**

1. Which change can be additive-compatible if decoders are prepared properly? Which changes are semantically breaking?
2. If only worker v2 is deployed without upgrading the manager, what risk does reply status `PARTIAL` pose?
3. Why must v1 request handling remain intact across ready, in-flight, retry, and DLQ queues?
4. What impact does minting a new UUID for `operationKey` on every retry have on idempotency?
5. If worker v2 committed order 20001 yet the reply was lost, what is the right behavior when the v1 message redelivers?
6. Should you alter the `ExecutionContext` serializer just because the JSON request schema changed?
7. If the producer already emitted v2 requests, what must be checked before rolling workers back to v1?
8. Propose the safest, lowest-risk deployment sequence.

### Suggested Answers

- **(1)** Optional `traceId` can be compatible when old consumers ignore unknown fields and new consumers allow absent fields. Renaming `amountMinor` and **changing its unit** is breaking; introduce a clearly defined new field or a thoroughly tested conversion adapter.
- **(2)** Manager v1 may not recognize `PARTIAL` and misclassify status; upgrade the reply/manager decoder first or keep emitting legacy reply statuses until compatible.
- **(3)** Backlogs do not live only in ready queues; stale messages can resurface after timeouts or days later from DLQs.
- **(4)** New UUIDs break logical dedup keys; the same side effect can execute multiple times.
- **(5)** Use the same business key to upsert/dedup or check the ledger, confirm the result, then reply/correlate; never treat a lost reply as uncommitted work.
- **(6)** No. Wire codecs and metadata `ExecutionContextSerializer` are two independent layers.
- **(7)** Can worker v1 read v2 and its related replies? If not, retain a pool of v2-capable workers to drain or run a safe migration/replay.
- **(8)** Keep producer on v1, deploy consumers reading v1/v2, update manager reply decoders, run a canary, switch producer to v2, monitor/reconcile, wait until v1 drains from every channel, and only then drop v1 support.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote partitioning, remote chunking, and model boundaries.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): message channels, manager/worker adapters, and request/reply.
- [Spring Batch Reference – ExecutionContext / JobRepository](https://docs.spring.io/spring-batch/reference/domain.html): state, `JobInstance`, `StepExecution`, and checkpoints.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): configuring message conversion, routing, and retries.
- [RabbitMQ Documentation – Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): ACKs/confirms and redelivery scenarios.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/): consumer offsets, partitions, record formats, and delivery semantics.
- [Apache Avro Specification](https://avro.apache.org/docs/current/specification/): schema resolution, default values, and schema evolution.
- [Protocol Buffers – Updating a Message Type](https://protobuf.dev/programming-guides/proto3/#updating): rules for adding/removing fields, field numbers, and compatibility.
- [Jackson Databind Documentation](https://github.com/FasterXML/jackson-databind): mapping JSON to Java DTOs and controlling decoder behavior.

## Key Takeaway

**Versioning message contracts ensures old/new producers and old/new consumers exchange both valid syntax and valid semantics across the entire distributed batch lifecycle.** Version both requests and replies; govern required/optional fields, enums, units, correlation, and business keys; and separate wire schemas from `ExecutionContext` metadata. During rollouts, deploy multi-version consumers **first**, switch producers **second**, and remove old decoders only after backlogs, retries, DLQs, and legacy restart paths have drained. Ultimately, compatible schemas never replace transactions, idempotency, backpressure, or reconciliation: **a message may be reprocessed, yet its business effect must remain right**.
