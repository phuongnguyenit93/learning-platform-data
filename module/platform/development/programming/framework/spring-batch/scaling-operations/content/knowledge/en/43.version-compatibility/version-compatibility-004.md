# Message Schemas Across Versions in Distributed Spring Batch

## 1. Why Is Message Schema a Version Compatibility Problem?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, Spring Batch is scaled for large workloads using multi-threaded steps, parallel steps, partitioning, remote chunking, and distributed models. When multiple instances collaborate to process a job, an upgrade usually does not replace all managers and workers simultaneously: an older worker may still receive new messages, or a new manager may receive responses produced by an older worker.

A **message schema** is the contract describing the structure and semantics of messages passed between components, including field names, data types, requiredness, default values, business identifiers, version, and processing rules. **Schema evolution** is how contracts change across releases so the system continues reading and processing messages produced by another version correctly.

For example: worker v1 only knows `itemIds`, while manager v2 starts sending an extra `priority` field. If worker v1 rejects any unknown field, adding a seemingly harmless field causes every chunk to fail. Conversely, if worker v2 requires `priority` yet messages from manager v1 lack it, the new worker cannot process older messages still sitting in the queue.

Common risks:

- **Rolling deployment:** manager and workers run mismatched versions during transition.
- **In-flight backlog:** the broker holds messages from the older release; newly started workers must read them.
- **Retry/redelivery:** the same message is redelivered after a timeout, crash, or broker reconnect.
- **Job restart:** `JobExecution`/`StepExecution` or `ExecutionContext` already existed prior to the upgrade.
- **Rollback:** deploying the new version fails and old workers/managers must be restored while the queue already holds messages in the new schema.
- **Semantic drift:** even if the parser succeeds, values may be misinterpreted, such as changing `amount` from cents to dollars.

The desired outcome is **three-layer compatibility**: messages can be decoded, business semantics are interpreted identically, and distributed processing correctness is preserved (no duplicates, no omissions, restartable).

## 2. Where Is the Messaging Contract in Each Spring Batch Scaling Pattern?

Clearly identify the **communication boundary** before designing schemas. Spring Batch provides distributed mechanisms, yet serializers, transports, versioning policies, and message governance rules still need to be confirmed against actual configuration.

| Pattern | Information Crossing the Messaging Boundary | What Must Be Preserved When Changing Schemas |
|---|---|---|
| Multi-threaded step | Mostly shared objects within one JVM; usually no broker messages | Thread safety, shared object types, reader/writer state; broker schema is not the primary concern |
| Parallel steps in one process | Execution threads and internal `JobRepository` | Metadata compatibility, `ExecutionContext`, intermediate data |
| Remote partitioning | Manager sends partition/step reference to workers; workers read metadata/`ExecutionContext` from shared `JobRepository` | `jobExecutionId`, `stepExecutionId`, step name, partition identity, status, and worker ability to read persisted data |
| Remote chunking | Manager reads items, sends requests carrying chunks or item references; workers return responses/aggregate results | Item types, chunk order/identity, correlation, attempt counts, responses, and duplicate handling |
| Remote step execution (supported Spring Batch versions) | Request from manager to execute a step on a worker via messaging | Remote step name, execution identity, request/response mapping, and framework compatibility |

In **remote partitioning**, the framework's request may be a `StepExecutionRequest` containing references, while partition boundaries such as `fromId`/`toId` typically live in the `ExecutionContext` saved in `JobRepository`. Do not assume all partition parameters are embedded in the broker payload.

In **remote chunking**, the framework has `ChunkRequest<T>` and `ChunkResponse`, where element `T` must be serialized/deserialized properly. If the application designs its own envelope carrying `itemIds` and lets workers fetch records from a data source, that is a custom architectural choice, not the default structure of every `ChunkRequest<T>`.

**Boundaries to keep distinct:**

1. **Wire contract:** message contents on the broker between manager and workers.
2. **Business data contract:** item structure, status codes, units of measure, and field meanings.
3. **Persisted state contract:** data in `JobRepository`, `ExecutionContext`, checkpoints, and state used for restart.

Upgrading message schemas does not automatically guarantee database metadata compatibility or `ExecutionContext` serializer compatibility. When upgrading Spring Batch, Spring Framework, Spring Integration, or serialization libraries, verify all three boundaries.

## 3. Distinguishing Backward, Forward, and Full Compatibility

Convention: `W1`/`W2` are writers (message producers) at schema v1/v2; `R1`/`R2` are readers (message consumers).

| Mode | Read Pairs That Must Succeed | Example Requirement |
|---|---|---|
| **Backward compatibility** | `R2 ← W1` | New worker can read old messages remaining in the queue |
| **Forward compatibility** | `R1 ← W2` | Old worker can read new messages during rolling deployment |
| **Full compatibility** | Both `R2 ← W1` and `R1 ← W2` | Mixing old and new manager/workers within the same deployment phase |
| **Transitive compatibility** | Against **all** still-supported historical schemas, rather than just the immediately preceding one | New worker must read messages from v1, v2, and v3 if queues/replays can hold all three |

These define **contract readability**; specific schema registry policies may use their own names/settings. **Successful parsing is not enough**: workers must interpret values with the right meaning, uphold idempotency checks, and produce valid responses.

JSON message example:

**Schema v1 — sent by manager:**

~~~json
{
  "messageType": "BATCH_CHUNK_REQUEST",
  "schemaMajor": 1,
  "schemaMinor": 0,
  "messageId": "req-521",
  "jobExecutionId": 314,
  "stepExecutionId": 728,
  "chunkSequence": 12,
  "payload": {
    "itemIds": ["order-11", "order-12"]
  }
}
~~~

**Schema v1.1 — adding only one optional field:**

~~~json
{
  "messageType": "BATCH_CHUNK_REQUEST",
  "schemaMajor": 1,
  "schemaMinor": 1,
  "messageId": "req-522",
  "jobExecutionId": 314,
  "stepExecutionId": 728,
  "chunkSequence": 13,
  "payload": {
    "itemIds": ["order-13", "order-14"],
    "priority": "NORMAL"
  }
}
~~~

For v1.1 to be bidirectionally compatible, two conditions must be **tested**, not merely documented:

- The old worker **tolerates unknown fields** such as `priority` and still processes v1 fields properly; if the parser rejects unknown fields, forward compatibility fails.
- The new worker **supplies a default value** `priority = NORMAL` when reading v1 messages; if a required field is added without a default, backward compatibility fails.

If v1.1 renames `itemIds` to `items` or changes the meaning of `chunkSequence`, that can be a breaking contract change even though the data remains valid JSON.

## 4. Defining a Stable Message Envelope

When managing your own wire contract, separate the **envelope** used for routing/tracing from the business **payload**. The template below is solely an **application-defined contract**, not the fixed structure of Spring Batch internal message classes.

~~~json
{
  "messageType": "BATCH_CHUNK_REQUEST",
  "schemaMajor": 1,
  "schemaMinor": 2,
  "schemaId": "batch.chunk.request/1.2",
  "messageId": "f8b15644-3e7d-41fb-9b15-8da3ee4c6b18",
  "correlationId": "job-314-step-728",
  "producedAt": "2026-11-26T03:20:00Z",
  "producerRelease": "manager-2026.11.1",
  "tenantId": "tenant-a",
  "jobExecutionId": 314,
  "stepExecutionId": 728,
  "chunkSequence": 12,
  "attempt": 1,
  "payload": {
    "itemIds": ["order-11", "order-12"],
    "priority": "NORMAL"
  }
}
~~~

| Field | Purpose | Convention |
|---|---|---|
| `messageType` | Distinguishes request/response, partition, control events | Enum/documented value; do not infer solely from topic name |
| `schemaMajor` / `schemaMinor` | Identifies **contract** version, independent of application version | Major bumps on compatibility break; minor bumps on compatible extensions |
| `schemaId` | Looks up exact schema in registry or distributed schema set | Do not blindly trust unvalidated schemaIds sent by clients |
| `messageId` | Identifies message instance for logging and policy-based deduplication | Stable across **redelivery of the same message** |
| `correlationId` | Matches requests with responses and traces | Kept consistent across manager, workers, and consumers |
| `jobExecutionId` / `stepExecutionId` | Links message to execution in `JobRepository` | Validate scope; do not trust arbitrary external IDs |
| `chunkSequence` / partition key | Identifies work unit within an execution | Must be distinct and stable across retries |
| `attempt` | Indicates send/receipt attempt per application convention | Never use `attempt` alone as an idempotency key |
| `producedAt` | Time message was emitted | ISO-8601 UTC; do not rely on as sole ordering mechanism |
| `tenantId` | Separates data in multi-tenant setups | Re-verify against trusted server context |
| `payload` | Execution data | Versioned per messageType; bounded in size and data types |

Even if the transport provides headers like message ID, trace, content-type, or schema ID, identify which headers **are preserved across every broker, dead-letter queue, and replay tool**. Some bridges or message export/import workflows may drop headers; the contract should explicitly specify where the minimum decoding metadata lives.

**Do not confuse** `schemaMajor` with the Spring Batch major version or deployment build number. A v4 application can continue emitting schema v1 as long as the v1 contract satisfies business requirements.

### 4.1. Separating Requests and Responses

One pipeline typically has **two independent contracts**:

~~~text
Manager -- BATCH_CHUNK_REQUEST/v1 --> Worker
Manager <-- BATCH_CHUNK_RESPONSE/v1 -- Worker

     messageId(request) ---+
     correlationId --------+--> response.correlationId
     job/step/chunk identity +--> confirms exact work unit
~~~

Requests can add an optional field without affecting responses; however, a rolling deploy still fails if a new manager only reads v2 responses while an old worker only sends v1 responses. Version each `messageType` individually and test both directions.

For responses, explicitly specify `result` (e.g., `SUCCEEDED`, `RETRYABLE_FAILURE`, `PERMANENT_FAILURE`) and the count of items actually committed; do not equate broker ack with step success. New result codes need a policy for older readers: if an older reader does not recognize an enum value, it should fail safely and alert rather than defaulting to “success”.

## 5. Schema Change Rules: Which Changes Are Safe?

| Change | Compatibility Impact | Conditions and Risks |
|---|---|---|
| Add optional field with default | Usually backward compatible | New reader must handle missing values; old reader must ignore unknown fields if forward compatibility is needed |
| Add required field without default | Usually breaks backward compatibility | Old messages lack a value for the new reader to process |
| Remove field needed by old reader | Breaks forward compatibility | Old reader lacks a required field |
| Rename field | Can break both directions | Requires alias/upcaster or keeping old name during transition |
| Change type `string → integer` | Usually a breaking change | Even if values look numeric |
| Change currency unit, timezone, or status meaning | **Breaking semantic change** | Parser succeeds yet data can be processed incorrectly |
| Add enum value | Depends on how reader handles unknown values | Never silently map unknown enums to `SUCCESS` or a fake safe outcome |
| Change ID format or chunk ordering rule | Can break compatibility/idempotency | Affects correlation, dedup, and restart |
| Change codec/serializer/encoding | Can break entire wire contract | Requires content-type, negotiated version, or dual reader |
| Change default meaning of `null`/missing to another value | Can break semantics | Must distinguish “absent”, “unknown”, and “0” |

**Schema syntax cannot detect every dangerous change.** A registry might approve a string-typed change, yet switching `currency = "USD"` from a currency symbol to an internal conversion unit still corrupts data meaning.

A strategy to support v1 and v2 during breaking changes:

1. **Expand:** new readers accept both old and new names, normalizing to the internal model; producers still emit the old schema.
2. **Migrate:** deploy enough workers understanding the new schema, then producers begin sending the new schema under monitoring.
3. **Contract:** only remove old readers/schemas once old queues are drained, replay windows close, restartable jobs are evaluated, and rollback windows end.

Do not cut the final phase short merely because queue depth metrics read 0; systems may still hold messages in dead-letter queues, event stores, or replay snapshots.

## 6. Choosing a Format: JSON Schema, Avro, Protobuf

No format automatically guarantees compatibility. Operational rules, parser/registry policies, and schema evolution practices determine the outcome.

| Format | Strengths | Key Constraints |
|---|---|---|
| JSON + JSON Schema | Human-readable in logs, easy to debug directly, ubiquitous integration | Needs validation; parsers may reject unknown properties; larger payloads |
| Apache Avro | Compact binary; writer/reader schema resolution; convenient registry integration | Must know writer schema; adding fields for new readers reading old data needs proper defaults |
| Protocol Buffers | Compact binary; stable field numbers; multi-language codegen | Never change/reuse field numbers; must reserve deleted ones; watch field presence, unknown enums, and JSON mapping |
| Java native object serialization | Convenient inside same runtime | Tightly coupled to class/`serialVersionUID`/classpath, hard to upgrade independently, security risks; avoid as a long-term network contract |

### 6.1. Avro Example: Adding a Field with a Default

Schema v1:

~~~json
{
  "type": "record",
  "name": "ChunkTask",
  "namespace": "example.batch.contract",
  "fields": [
    {"name": "messageId", "type": "string"},
    {"name": "itemIds", "type": {"type": "array", "items": "string"}}
  ]
}
~~~

Schema v2:

~~~json
{
  "type": "record",
  "name": "ChunkTask",
  "namespace": "example.batch.contract",
  "fields": [
    {"name": "messageId", "type": "string"},
    {"name": "itemIds", "type": {"type": "array", "items": "string"}},
    {"name": "priority", "type": "string", "default": "NORMAL"}
  ]
}
~~~

When **reader v2** reads a record produced by **writer v1**, the default for `priority` is used because the writer lacked this field. When **reader v1** reads writer v2, resolution skips the field missing from the reader schema. The requirement is that the reader has the exact writer schema to decode and the rest of the contract remains compatible. **Defaults in Avro primarily apply when a reader reads a field absent from the writer; they do not automatically make a field optional when a producer constructs data.**

### 6.2. Protobuf Example: Preserving Field Numbers

~~~protobuf
syntax = "proto3";

message ChunkTask {
  string message_id = 1;
  repeated string item_ids = 2;
  // v2 adds a business-optional field.
  string priority = 3;

  // A field deleted in a historical schema:
  reserved 4;
  reserved "legacy_note";
}
~~~

If an older schema used tag 4 for `legacy_note`, never reuse that number for another field. In `proto3`, scalars do not have explicit presence in some declarations; when you must distinguish “omitted” from an empty string, design explicit presence (e.g., `optional` or wrappers). Also verify how the system converts protobuf to JSON, since behavior with unknown fields is not necessarily identical to binary protobuf.

Official references: [Apache Avro Specification](https://avro.apache.org/docs/1.12.0/specification/), [Protocol Buffers Language Guide](https://protobuf.dev/programming-guides/editions/).

## 7. Upcasters/Adapters to Normalize Multiple Schemas

When business logic must support legacy data, convert historical payloads into a single **current internal model** before calling `ItemProcessor`/`ItemWriter`. Avoid scattering “if v1, if v2” branches throughout processing steps.

~~~mermaid
flowchart LR
    A[Manager v1 or v2] --> B[Broker: envelope + payload]
    B --> C[Validate envelope, schema ID, and scope]
    C --> D{Supported version?}
    D -- v1 --> E[Decoder v1 + upcast]
    D -- v2 --> F[Decoder v2]
    D -- No --> G[Quarantine / DLQ]
    E --> H[Canonical ChunkTask]
    F --> H
    H --> I[Idempotency check]
    I --> J[ItemProcessor / ItemWriter]
    J --> K[Response contract]
~~~

Pure Java example illustrating **converting model v1 to v2**; this is a post-deserialization adapter layer independent of any specific JSON/Avro library:

~~~java
import java.util.List;
import java.util.Objects;

record ChunkTaskV1(
        String messageId,
        long jobExecutionId,
        long stepExecutionId,
        long chunkSequence,
        List<String> itemIds
) {}

record ChunkTaskV2(
        String messageId,
        long jobExecutionId,
        long stepExecutionId,
        long chunkSequence,
        List<String> itemIds,
        String priority
) {}

final class ChunkContractUpcaster {
    private ChunkContractUpcaster() {}

    static ChunkTaskV2 fromV1(ChunkTaskV1 old) {
        Objects.requireNonNull(old, "old");
        return new ChunkTaskV2(
                old.messageId(),
                old.jobExecutionId(),
                old.stepExecutionId(),
                old.chunkSequence(),
                List.copyOf(old.itemIds()),
                "NORMAL" // v2 value equivalent to the default behavior in v1.
        );
    }
}
~~~

Decoding must select the right decoder **before** instantiating `ChunkTaskV1` or `ChunkTaskV2`, enforce payload size/string length limits, validate enums and required fields, and return categorized error codes. If `schemaMajor` is missing, only fall back to a **well-defined** legacy format—never guess based on a few matching field names.

**Support limits:** every legacy version needs an end-of-life date, test fixtures, and tracking of remaining backlog messages. Supporting old versions indefinitely makes workers increasingly complex, especially when semantics shift.

## 8. Cross-Version Contracts with the Spring Batch Runtime

### 8.1. Remote Partitioning

In mechanisms using `StepExecutionRequest`/`StepExecutionRequestHandler`, the worker must understand the request, identify the step by name, look up the execution in the `JobRepository` shared by manager/workers, and run with a valid `ExecutionContext`.

If you rename a step, change value types inside `ExecutionContext`, or swap serializers between releases, a new worker may receive a valid request yet fail to resume or execute the right partition. These changes require dedicated review:

- Renaming `stepName` prevents old or new workers from locating the corresponding step.
- Changing `ExecutionContext["rangeStart"]` from `Long` to String or switching from inclusive to exclusive.
- Changing domain DTO classes stored in execution context when serializers still depend on the old class.
- Changing `JobRepository` metadata tables/structures so two app versions cannot access the database validly at the same time.

A stable practice is storing simple values with clear schemas/semantics in `ExecutionContext` (strings, numbers, offsets, cursors…), versioning keys by convention, and avoiding placing arbitrary Java objects into restart state.

### 8.2. Remote Chunking

Requests typically carry items or references to process; responses carry chunk execution results. During upgrades, both requests and responses must stay compatible. If items are large or domain changes are complex, consider sending **IDs/mementos** and having workers fetch records from a source of truth, reducing coupling to object serialization and broker message size; this trades off query cost and requires source consistency.

Choose processing identities, for example:

~~~text
workUnitKey = (jobExecutionId, stepExecutionId, chunkSequence)
messageId   = physical identifier of the request redelivered by the broker
businessKey = business key used to guard side effects across retry/restart
~~~

`workUnitKey` helps prevent re-executing the same chunk within one execution, but when a **restart** creates a new execution, `jobExecutionId`/`stepExecutionId` may change. If the same business data is re-sent, deduplicating by `workUnitKey` alone is insufficient. `businessKey` and transaction boundaries must be designed around the system's exact processing requirements.

Responses from older workers must be interpreted accurately by a newer manager even when optional metrics/fields are absent. Never assume broker ack proves data was committed; verify how workers commit, emit responses, and perform retries.

### 8.3. Remote Step Execution

APIs such as `RemoteStep` were added in the Spring Batch 6 line; availability, messaging setup, and contracts depend on the deployed version. Do not assume a Spring Batch 5 system has this API, and do not treat runtime class compatibility as a wire-format compatibility guarantee. When using Spring Integration, verify serializers/converters on adapters between channels and the specific transport.

### 8.4. Avoid Directly Serializing Internal Objects Over the Broker

Never design a long-lived protocol simply by pushing `StepExecution`, `ExecutionContext`, or arbitrary Java DTOs over Java native serialization. Internal objects can change shape, class names, or serialization strategies across library upgrades; deserializing untrusted data also carries security risks.

If a framework mechanism transmits internal classes, **verify the Spring Batch/Spring Integration version matrix and converters** for that configuration, deploy components together if no compatibility guarantee exists, or build an application-owned wire contract adapter. Do not swap message framework serializers arbitrarily without proving converted requests/responses still match the corresponding handlers.

## 9. Rolling Deployment and Rollback Strategies

To roll out an additive change v1 → v1.1, a typical safe sequence is:

1. **Prepare contract:** register schema v1.1; test backward/forward compatibility and stored v1 message fixtures in the test suite.
2. **Expand readers:** release workers able to read v1 and v1.1 while the manager **still writes v1**. Also prepare the manager to read v1 and v1.1 responses.
3. **Confirm all consumers:** verify worker fleet, schedulers, and replay consumers support v1.1; specifically account for autoscaled workers launching from old images.
4. **Switch writer:** manager begins sending v1.1 in a controlled manner (config/feature flag), monitoring decode error rates, failed messages, retries, and job throughput.
5. **Monitor rollback window:** preserve ability to read new messages if workers roll back; if impossible, stop emitting the new schema, drain/quarantine messages, or use a compatibility adapter.
6. **Contract support:** once all old messages, DLQ/replays, and restartable executions are cleared, schedule v1 retirement under change control.

For a **breaking v2** change, switch routing or establish separate reader/writer pairs. One strategy is a new topic `batch.chunk.request.v2`, with v2 workers subscribing separately and dual-readers/translators where needed. Never let v1 and v2 workers share a consumer group receiving v2 messages if v1 workers do not understand that contract.

~~~mermaid
flowchart TD
    A[Manager writes schema v1 only] --> B[Deploy dual-read v1/v2 workers]
    B --> C[Verify fleet and reply reader]
    C --> D[Manager partially starts writing v2]
    D --> E{Decode error / business mismatch?}
    E -- Yes --> F[Halt v2 emission and reconcile sent messages]
    E -- No --> G[Stabilize, drain queues/DLQ, and verify restarts]
    F --> C
    G --> H[Retire v1 support when conditions are met]
~~~

**Note:** the diagram above applies when dual-read resolves differences between v1 and v2. If v2 breaks semantics or cannot be upcasted, use dedicated adapters/routes or a coordinated upgrade instead of assuming a shared queue works.

A version matrix as a release benchmark:

| Manager | Worker | Request | Response | Outcome |
|---|---|---|---|---|
| M1 | W1 | v1 | v1 | Baseline |
| M1 | W2 | v1 | v1 or v1.1 | Pass if W2 reads v1 and M1 reads the actual response |
| M2 | W1 | v1.1 | v1 | Pass **only if** W1 tolerates v1.1 requests |
| M2 | W2 | v1.1 | v1.1 | Pass if schemas and business semantics are compatible |

The matrix is a verification target, **not an automatic PASS** for every system. If M1 cannot read v1.1 responses, worker W2 must continue writing v1 responses or dual-read M1 must be deployed first.

## 10. Retries, Idempotency, and Unsupported Schema Messages

Distributed environments can redeliver messages multiple times. A worker capable of reading schema v2 that fails to guard side effects can still write duplicate data during broker retries.

Message intake should clearly separate:

1. **Authenticate source and validate envelope:** verify producer permissions, `messageType`, `schemaId`, `schemaMajor`, payload limits, and execution identity.
2. **Check version and deserialize:** reject unsupported versions; classify malformed payloads vs. schema mismatches.
3. **Normalize payload:** upcast older schemas into the internal model and validate business constraints.
4. **Deduplicate:** use an inbox/ledger or unique constraint tied to the work unit; detect retries of the same unit of work.
5. **Execute and commit:** bind side effects, transactions, and processing markers under a consistent model.
6. **Send response/ack:** base on the actual commit outcome; use an outbox or reconciliation when broker and database do not share a transaction.

Minimal ledger example (PostgreSQL) for message deduplication; application schemas should add status, transaction, and TTL columns as needed:

~~~sql
CREATE TABLE batch_message_inbox (
    consumer_name   VARCHAR(100) NOT NULL,
    message_id      VARCHAR(128) NOT NULL,
    job_execution_id BIGINT NOT NULL,
    step_execution_id BIGINT NOT NULL,
    schema_major    INTEGER NOT NULL,
    received_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at    TIMESTAMPTZ,
    processing_status VARCHAR(32) NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

The key above only prevents reprocessing the **same messageId**; it does not protect when a producer generates a new messageId for the same chunk or when a restart replays the same data. Add a unique key on the work unit and business-level idempotency if side effects must be duplicate-free.

| Failure Scenario | Handling | What to Avoid |
|---|---|---|
| Unreadable schema major | Quarantine/DLQ, safely log metadata, alert, and allow replay once decoder exists | Infinite retry on a worker that lacks support |
| Valid schema but missing required field | Flag contract violation, send to DLQ, return appropriate error | Guessing default values and corrupting data |
| Transient DB/broker disconnect | Bounded retry + backoff, check idempotency | Uncontrolled replay of side effects |
| Late response from old execution | Use correlation and execution state to safely apply or discard | Merging response into a different active execution |
| Parser accepts yet business semantics changed | Reject/quarantine by business rule, investigate contract | Marking chunk `COMPLETED` when data may be wrong |
| Code rolled back while queue still holds v2 | Keep v2 decoder or isolate topic/translator | Deleting DLQ just to silence alerts |

A `DLQ` is a controlled holding area, not a permanent trash bin. Store `messageId`, version, reasonCode, timestamp, correlation, and payload references compliant with security policy; when replaying, preserve identity/dedup semantics and avoid regenerating messages in a way that causes double processing. Establish retry limits and clear triage procedures for poison messages.

## 11. Automated Compatibility Testing and Runtime Observability

### 11.1. Contract Tests to Run in CI

Test at minimum every `messageType` sent/received in the system:

- **Golden messages:** store a suite of real v1, v1.1, and v2 messages (scrubbed of sensitive data); new readers must decode all supported versions.
- **Writer-reader matrix:** test `R1(W1)`, `R2(W1)`, `R1(W2)`, and `R2(W2)` according to the chosen compatibility commitment. For request-response, test both directions.
- **Negative tests:** missing fields, wrong field types, unknown enums, out-of-range values, invalid JSON/protobuf/Avro, unsupported major, oversized messages.
- **Business semantic tests:** v1 missing `priority` still implies `NORMAL`; `amount` unit changes perform accurate conversion; step names/partition keys do not alter work scope.
- **Integration tests:** old/new workers connected to the same queue; backlog messages, post-crash retries, DLQ/replay, late responses, network partitions, rolling deploy, and rollback.
- **Restart tests:** jobs created under the old schema can restart after upgrade and still read `ExecutionContext`/metadata per documented procedure.

Pseudo-test illustrating compatibility verification:

~~~java
// Illustrating test logic; deserializeV1/V2 are application adapters.
ChunkTaskV2 fromOld = deserializeV1(goldenV1Bytes()).upcast();
assert fromOld.priority().equals("NORMAL");

ChunkTaskV2 fromNew = deserializeV2(goldenV2Bytes());
assert fromNew.itemIds().equals(List.of("order-13", "order-14"));

// Also check whether the v1 parser can read new messages,
// if the release contract commits to forward compatibility.
~~~

Do not stop at schema registry checks. A schema may pass registry compatibility while workers still misprocess data if enums, defaults, conversions, or business constraints change.

### 11.2. Metrics and Logs to Detect Version Drift

| Observation | Operational Meaning |
|---|---|
| `message_decode_failure_total{message_type,schema_major,reason}` | Messages cannot be read or are rejected due to mismatch |
| `batch_message_dlq_total{message_type,reason}` | Number of quarantined messages |
| `batch_message_retry_total{message_type,reason}` | Abnormal retries following an upgrade |
| `batch_contract_supported_versions` or version inventory | Which fleet is reading/writing which schemas |
| Queue latency, outstanding chunks, response timeout rate | Whether version mismatch is stalling jobs |
| `FAILED`/`STOPPED` jobs and reconciliation backlog | Whether results are corrupted or processing chains broken |

Never put high-cardinality identifiers like `messageId`, `jobExecutionId`, or `tenantId` into metric labels. Use structured logs and distributed tracing to trace individual messages. Safe logs include `schemaId`, `messageType`, `producerRelease`, `consumerRelease`, correlation, and reasonCode; never log tokens, passwords, or full item payloads.

Alerts should distinguish **message decode failures** from **post-decode business failures**; both can spike during rollout, but they require different remediation.

## 12. Real-World Scenario: Manager Upgrades While Workers Still Run an Older Version

**Context:** `invoiceAggregationJob` processes millions of invoices. The manager reads in chunks and sends `BATCH_CHUNK_REQUEST` over a message broker to ten workers. The team needs to add `priority` to distribute load during peak hours.

1. **Before upgrade:** M1/W1 use v1, processing itemIds FIFO. 200 v1 chunks remain in the queue.
2. **Preparation:** the development team defines v1.1 with `priority` defaulting to `NORMAL`; tests reader v2 against the 200 v1 samples and checks whether worker W1 ignores unknown fields.
3. **Upgrade workers:** if W1 uses a strict parser, deploy dual-read W2 across the entire fleet first; manager still emits v1. Upon receiving v1, W2 treats `priority = NORMAL`.
4. **Upgrade manager:** M2 emits v1.1; responses from old/new workers are within the versions understood by the manager. Monitor decode failures, queue lag, retries, and throughput.
5. **Simulate crash:** a worker processes a chunk and dies before ack. The broker redelivers; deduplication on work unit/side effects ensures invoices are not summed twice.
6. **Handle rollback:** if M2 hits a bug, revert the writer to v1; W2 still supports v1. If rolling workers back to W1, ensure W1 can read already-sent v1.1 messages or quarantine/convert them.
7. **Finish:** once old executions finish/restart safely and queues and DLQ are reconciled, consider retiring v1 support.

A subtle detail: if `priority = HIGH` changes the **order** in which chunks run when business rules require sequential processing, adding the field is no longer a pure schema change. You must prove that scheduling changes do not alter final correctness.

## 13. Checklist for Designing and Upgrading Message Schemas

- [ ] Maintain an inventory of `messageType`, producers, consumers, topics/queues, and request–response directions.
- [ ] Clearly separate wire contracts, business semantics, and persisted data in `JobRepository`/`ExecutionContext`.
- [ ] Every contract has a version, schema ID, owner, default/unknown-field rules, and sunset policy.
- [ ] Agree on backward/forward/full/transitive definitions and test **every deployed version pair**.
- [ ] Never rename/remove required fields or change types/semantics without adapters/migrations.
- [ ] Workers/managers support queued backlogs, replays, retries, and rollback windows before switching writers.
- [ ] Requests and responses both carry correlation, execution identity, idempotency, and verified outcomes.
- [ ] Parsers validate schemas, data, size limits, and tenant/scope; wrong-version messages go to quarantine instead of infinite retries.
- [ ] Maintain golden message tests, mixed-version integration tests, and cross-release restart tests.
- [ ] Track decode error, DLQ, retry, throughput, and queue lag metrics alongside a job reconciliation runbook.
- [ ] Review compatibility of Spring Batch, Spring Integration, serializers, Java runtime, and metadata schema across the upgrade roadmap.

**Key takeaway:** Message schema compatibility is a commitment between **the producer, the consumer, and the processing semantics of the message**. To scale Spring Batch safely, manage mixed-version manager/worker runs deliberately, retain legacy-read paths long enough for retry/restart/replay, and verify correct business outcomes rather than stopping at successful deserialization.

### References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote chunking, remote partitioning, and remote step execution by documentation version.
- [Spring Batch API — ChunkRequestHandler](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/ChunkRequestHandler.html): request/response role in remote chunking.
- [Spring Batch API — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): handling step execution requests and accessing `JobRepository`.
- [Apache Avro Specification](https://avro.apache.org/docs/1.12.0/specification/): writer/reader schema resolution, aliases, and defaults.
- [Protocol Buffers — Language Guide](https://protobuf.dev/programming-guides/editions/): field numbers, reserved fields, and evolution rules.
