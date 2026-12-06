# Dead-Letter Topics and Diagnostic Data to Store

## Objectives

A record can fail processing due to a schema-invalid payload, invalid business data, a temporarily unavailable dependency, or a bug in code. If a consumer retries infinitely, one failing record can block the entire partition. If it skips the record without leaving a trace, operations teams struggle to investigate and cannot replay the data after fixing the fault.

A Dead-Letter Topic (DLT, sometimes called a dead-letter queue/DLQ) is a topic used to store records that have exceeded retry policies or are classified as non-retryable. Kafka does not automatically create DLTs or decide which records belong there; the application or a framework such as Spring Kafka performs the routing and offset management.

This lesson guides DLT design, error classification, diagnostic data retention, Spring Kafka configuration, and building controlled investigation and replay workflows.

After this lesson, you will be able to:

- Distinguish retryable errors, non-retryable errors, and poison pills.
- Design bounded retry flows before routing records to a DLT.
- Choose partitioning, replication, retention, and ACLs for DLTs.
- Capture sufficient source coordinates, payloads, exception metadata, and correlation data for investigation.
- Handle deserialization errors before the listener receives a record.
- Configure `DeadLetterPublishingRecoverer` and `DefaultErrorHandler` in Spring Kafka.
- Monitor DLTs, fix root causes, and replay records without causing loops or duplicate side effects.

## 1. What Problem Does a Dead-Letter Topic Solve?

Kafka consumers read records in partition offset order. When a record cannot be processed, the application must decide whether to retry, halt the partition, or move the failing record elsewhere.

For example, topic `commerce.orders.events.v1` has partition 0:

```text
offset 100  -> processed successfully
offset 101  -> payload violates schema, processing failed
offset 102  -> valid record
offset 103  -> valid record
```

If the consumer blocks and retries offset 101 forever, records 102 and 103 cannot be processed. If the consumer skips offset 101, data can be lost from the business flow. A DLT moves record 101 along with diagnostic metadata to a separate topic so the source partition can continue.

```mermaid
flowchart TD
    A[Consumer poll record] --> B[Business processing]
    B -->|Success| C[Commit offset]
    B -->|Transient error| D[Retry with backoff]
    D -->|Success| C
    D -->|Retry exhausted| E[Publish to DLT]
    B -->|Non-retryable error| E
    E --> F{DLT publish succeeded?}
    F -->|Yes| G[Commit/recover source offset]
    F -->|No| H[Do not silently skip source record]
    G --> I[Monitor and investigate DLT]
    I --> J[Fix cause and controlled replay]
```

A DLT isolates failing records, preserves evidence, and keeps the main stream moving. A DLT does not fix bad data on its own, guarantee reprocessing, or replace downstream idempotency.

## 2. Classify Errors Before Retrying

Do not subject every exception to the same policy. First classify errors by recoverability:

| Error Type | Examples | Appropriate Action |
|---|---|---|
| Transient error | Database timeout, HTTP 503, connection reset, leader transition | Bounded retry with backoff and jitter |
| Permanent data error | Missing required field, invalid enum value, malformed JSON | Route to DLT after recording diagnostic metadata; usually do not retry the same payload |
| Schema/contract error | Incompatible schema version, deserializer unable to parse payload | Check schema/compatibility; save raw payload and schema info, then route to DLT or quarantine |
| Configuration/permission error | Missing ACL permission, missing topic, invalid credentials | Halt/alert and fix configuration; repeated retries rarely help |
| Code/bug error | Null pointer, bad mapping, violated invariant | Retry only with clear reason; if deterministic, route to DLT and open an incident |
| Unknown error | Unclassified exception | Bounded retry, log sanitized exception class/message, then DLT |

### 2.1. Bounded Retries

A retry policy must define:

- Maximum attempt count.
- Wait interval between attempts.
- Fixed vs. exponential backoff.
- Whether jitter prevents multiple consumers from retrying simultaneously.
- Maximum deadline per record.
- Non-retryable exceptions.
- Behavior if publishing to the DLT fails.

Example exponential backoff with jitter:

```text
delay(attempt) = random(0, min(maxDelay, initialDelay * 2^attempt))
```

Cap `maxDelay` and total retry duration so a single record does not consume resources indefinitely. During dependency outages, exponential backoff with jitter dampens retry storms. For deterministic data errors, repeated retries only increase latency and log noise.

### 2.2. Blocking Retry vs. Retry Topic

Two common retry approaches:

| Approach | How It Works | Trade-offs |
|---|---|---|
| Blocking/in-place retry | Consumer holds the stream and retries the same record after backoff | Easy to preserve per-partition order, but the failing record blocks later records while retrying |
| Retry topic | Publishes record to a delayed retry topic; source consumer advances | Increases throughput on the main partition, but later records may process before the failing one; requires managing extra topics and routing |

Retry topics and DLTs play different roles. A retry topic holds records awaiting another attempt; a DLT holds records that exhausted retries or cannot be processed per policy. A pipeline can have multiple retry topics with different delay tiers before reaching the DLT.

With retry topics, key-based business ordering can shift: a newer event for the same entity may process before the failing event sitting in a retry topic. When strict order is required, consider brief blocking retries, pausing partitions, or designing a state machine/idempotent version check.

### 2.3. Poison Pills

A poison pill is a record that consistently fails consumer processing, such as a corrupt payload or a deterministic deserialization exception. If a consumer cannot deserialize a record, the listener may never even execute; thus error handling must cover deserialization, not just business exceptions inside the listener.

Never assume every exception manifests as a `RuntimeException` inside the listener. For deserialization failures, the framework must capture raw bytes and exception metadata so the record can be forwarded to the DLT.

## 3. Designing the DLT Topic

A DLT is a standard Kafka topic. It must be provisioned, permissioned, monitored, and assigned retention like any other topic.

### 3.1. Naming Conventions

Use a consistent convention, such as:

```text
commerce.orders.events.v1
commerce.orders.events.v1.DLT
commerce.orders.events.v1.retry-1m
commerce.orders.events.v1.retry-10m
```

A DLT name should clearly identify the source topic and environment. Avoid generic names like `errors` shared by multiple apps or teams; shared topics complicate ACLs, retention, schemas, and ownership.

### 3.2. Partition Count and Partition Mapping

If the DLT preserves source partitions, it should have at least as many partitions as the source topic. For example, if the source has 12 partitions, the DLT needs at least 12 partitions when the recoverer sends failed records to the matching partition index.

Preserving partition indices aids investigation per source partition and can maintain relative order within each DLT partition based on DLT publish order. However, a DLT is not a mirror of the source log: failed records arrive only after retries, DLT timestamps and offsets differ from the source, and successful records never appear in the DLT.

If the DLT has fewer partitions or uses another distribution strategy, configure an explicit destination resolver/partition mapping. Never attempt to publish partition index 11 into a 3-partition DLT; the broker will reject the invalid partition.

### 3.3. Replication and Durability

A DLT can hold records needed for investigation, auditing, or critical business recovery. Do not default a DLT to RF=1 merely because it is an error topic.

Example production DLT configuration:

```bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic commerce.orders.events.v1.DLT \
  --partitions 12 \
  --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config retention.ms=1209600000
```

This example retains the DLT for 14 days with RF=3 and min ISR=2. Adjust based on capacity, investigation SLAs, and audit needs. If the DLT is the sole copy of a failing record once the source offset commits, its durability must match the source data.

### 3.4. Retention and Cleanup Policy

DLTs typically use `cleanup.policy=delete` to retain failed records for a defined window before expiring. Retention must give operations teams enough time to:

- Receive alerts and investigate.
- Fix bugs or source data.
- Assess impact and obtain replay approval.
- Replay records before the DLT retention expires.

Do not set retention so short that records expire before anyone inspects them. Nor should you retain indefinitely if payloads contain PII, sensitive data, or carry high storage costs. If long-term audit storage is needed, consider controlled archival instead of infinite DLT retention.

### 3.5. ACLs and Ownership

Configure granular permissions:

- Source consumers have read access on the source topic and write access to the DLT via the recoverer.
- DLT processors/operators have read access to the DLT.
- Replay tools have read access to the DLT and write access to approved target topics.
- Unrelated applications should not read or write the DLT.

Define each DLT's owner, handling SLA, retention policy, and deletion procedure. DLTs may contain sensitive payloads and internal stack traces; enforce encryption, ACLs, and audit logging on par with production data.

## 4. Diagnostic Data to Store

A well-designed DLT record must answer: where did this record come from, what failed, how many times was it tried, when did it fail, which code version handled it, and how can it be replayed?

### 4.1. Source Coordinates

Minimum fields:

| Field | Meaning |
|---|---|
| `originalTopic` | Source topic |
| `originalPartition` | Source partition |
| `originalOffset` | Source offset |
| `originalTimestamp` | Original timestamp of the Kafka record |
| `originalTimestampType` | Timestamp type, e.g., CreateTime or LogAppendTime |
| `consumerGroup` | Consumer group that processed the record |
| `consumerClientId` / `memberId` | Failing client/member if identifiable |
| `originalKey` | Original key, preserving raw bytes or encoding |
| `originalHeaders` | Source headers needed for tracing, schema, or routing |

`topic + partition + offset` uniquely locates a record in the source log. Use this triplet as the reference for investigation and reconciliation; never substitute the DLT offset for the source offset.

### 4.2. Error Metadata

Store structured fields:

| Field | Content |
|---|---|
| `errorCode` | Stable application-defined error code, e.g., `ORDER_SCHEMA_INVALID` |
| `exceptionClass` | Fully qualified exception class name |
| `exceptionMessage` | Sanitized and length-bounded message |
| `stackTrace` | Bounded/truncated stack trace when deep investigation is needed |
| `failureStage` | Failure stage: deserialize, validate, database, downstream call, etc. |
| `retryAttempt` | Number of attempts executed |
| `firstFailureAt` | Timestamp of first failure |
| `lastFailureAt` | Timestamp of most recent failure |
| `nextAction` | Intended handling path: fix-data, retry, manual-review, etc. |

Never store `exceptionMessage` alone: messages can change across library versions, expose sensitive data, and aggregate poorly. `errorCode` should remain stable so dashboards and runbooks can categorize failures reliably.

### 4.3. Correlation and Version Metadata

Retain or add:

- Unique `eventId` for deduplication and event reconciliation.
- `correlationId` to connect services across a business flow.
- `traceparent`/trace ID when using distributed tracing.
- `tenantId` or sanitized customer reference.
- `applicationName`, `applicationVersion`, and build/commit ID.
- `schemaId` or schema version when using Schema Registry.
- `environment` and `clusterId` to prevent replaying into the wrong environment.

Do not use hostnames or member IDs as durable failure identifiers; they only provide point-in-time context.

## 5. Preserving Original Payloads and Headers

A DLT needs enough information to reproduce the failure. Two common patterns exist:

### 5.1. Keep the Original Record and Add Headers

Preserve the original key/value and attach diagnostic headers. This fits when DLT processors can deserialize payloads with matching serializers or need raw bytes intact.

Advantages:

- No need to wrap the payload in a new schema.
- Easy to forward the original record during replay.
- Can preserve byte-for-byte payloads when serializers are configured properly.

Drawbacks:

- Metadata is split between headers and record body.
- Headers have size limits and suit large stack traces poorly.
- The DLT producer serializer must support original payload types, including `byte[]` on deserialization errors.

### 5.2. Wrap in a Diagnostic Envelope

When a unified diagnostic schema is desired, wrap the record in an envelope:

```json
{
  "diagnosticVersion": 1,
  "source": {
    "topic": "commerce.orders.events.v1",
    "partition": 3,
    "offset": 84521,
    "timestamp": 1795165200000,
    "timestampType": "CREATE_TIME",
    "consumerGroup": "order-processor"
  },
  "event": {
    "eventId": "evt-8f1c2d",
    "key": "order-1042",
    "contentType": "application/json",
    "schemaVersion": 4,
    "payloadEncoding": "base64",
    "payload": "eyJvcmRlcklkIjoi..."
  },
  "failure": {
    "errorCode": "ORDER_SCHEMA_INVALID",
    "exceptionClass": "com.example.OrderValidationException",
    "message": "field currency is required",
    "stage": "validation",
    "retryAttempt": 3,
    "firstFailureAt": "2026-11-20T10:15:00Z",
    "lastFailureAt": "2026-11-20T10:15:08Z"
  },
  "processor": {
    "application": "order-processor",
    "version": "2.7.1",
    "environment": "production"
  },
  "correlation": {
    "correlationId": "corr-2a8d",
    "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
  }
}
```

The payload above is Base64-encoded to illustrate preserving raw bytes. Base64 is not encryption; for sensitive data, apply ACLs, encryption, and data minimization. For oversized payloads, consider DLT size limits or storing payloads in controlled object storage while placing only a URI/checksum inside the envelope.

Envelopes standardize diagnostic schemas but alter record format. Replay tools must know how to unwrap the envelope and restore the original key, value, and headers.

### 5.3. Do Not Lose Original Headers

Headers such as `eventId`, `correlationId`, `traceparent`, content type, and schema metadata may be vital downstream. When publishing to a DLT, preserve essential original headers alongside diagnostic headers. Avoid accidentally stripping original headers.

If a record passes through multiple retry topics, duplicate header names may accumulate. Set an explicit rule: keep the first value, keep the latest value, or move retry history into the envelope. Never append stack traces or retry metadata unboundedly so headers bloat on every attempt.

## 6. Sensitive Data and Size Limits

DLTs often carry broader operational read permissions, so payloads and diagnostics pose data-exposure risks.

Guidelines:

- Never write passwords, access tokens, API keys, private keys, or credentials into headers, exception messages, or stack traces.
- Redact PII per data policy; retain only fields needed for investigation/replay.
- Bound `exceptionMessage` and `stackTrace` lengths; store full traces in secured logging systems if needed.
- Do not store raw payloads if sensitive fields are unnecessary for replay; store masked copies or references to protected storage.
- Base64 is encoding, not encryption.
- Enforce retention, ACLs, encryption at rest, and access auditing on DLTs.
- Avoid dumping full payloads into application logs; logging source coordinates and event IDs is usually enough to locate the DLT record.

DLT record sizes must stay within producer, broker, and topic limits (`max.request.size`, `message.max.bytes`/`max.message.bytes` depending on version). Long stack traces plus large payloads can cause DLT publishing to fail. Bound diagnostic metadata and test realistic message sizes.

## 7. Publishing to DLT and Committing Source Offsets

This is the most critical boundary in DLT design.

Safe sequence under at-least-once semantics:

1. Consumer receives the source record.
2. Business processing fails and retries are exhausted, or the error is classified non-retryable.
3. Consumer/recoverer publishes the record to the DLT.
4. Wait for confirmation that the DLT publish succeeded under the chosen durability policy.
5. Only then acknowledge/commit the source offset so the consumer does not re-read the source record.

If the source offset is committed before the DLT publish succeeds, a process crash can erase the record from the pipeline with no DLT copy. If the DLT publish succeeds yet the source offset is not committed, a restart may publish the record to the DLT again. Hence DLT pipelines are typically at-least-once, and DLT consumers/replays must deduplicate by source coordinates or `eventId`.

### 7.1. When DLT Publishing Fails

Never silently skip the source record. When the DLT producer encounters a timeout, authorization failure, missing topic, or invalid partition mapping:

- Do not mark the source record as successfully recovered.
- Keep/retry the source record per error handler policy.
- Alert separately on DLT publish failures; avoid unbounded tight retry loops.
- Inspect DLT topic existence, ACLs, broker health, serializers, and partition count.
- If the DLT remains unwritable for an extended period, consider pausing/stopping the consumer to prevent data loss.

A timeout while publishing to the DLT has an ambiguous outcome: the broker may have appended the record while the acknowledgment was lost. Retrying can produce a DLT duplicate. Record `originalTopic`, `originalPartition`, `originalOffset`, and `eventId` to identify duplicates.

### 7.2. Synchronous Consumer Handling

For a consumer managing offsets manually, a simplified example processing one partition sequentially:

```java
try {
    process(record);
    consumer.commitSync(Map.of(
            topicPartition,
            new OffsetAndMetadata(record.offset() + 1)
    ));
} catch (PermanentProcessingException ex) {
    ProducerRecord<byte[], byte[]> dltRecord = buildDltRecord(record, ex);

    // Wait for DLT broker acknowledgment before committing source offset.
    dltProducer.send(dltRecord).get();

    consumer.commitSync(Map.of(
            topicPartition,
            new OffsetAndMetadata(record.offset() + 1)
    ));
}
```

This skeleton illustrates the publish-then-commit sequence. Production applications must handle retries, exceptions from `send().get()`, rebalances, transactions, and contiguous completed offsets. Never use `record.offset() + 1` as a commit watermark if earlier records in the same partition are still processing asynchronously.

## 8. Spring Kafka: `DefaultErrorHandler` and `DeadLetterPublishingRecoverer`

Spring Kafka provides `DefaultErrorHandler` to manage retries and `DeadLetterPublishingRecoverer` to route recovered records to a DLT.

Listener container configuration example:

```java
@Bean
DefaultErrorHandler kafkaErrorHandler(
        KafkaTemplate<Object, Object> kafkaTemplate) {

    DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(
                    kafkaTemplate,
                    (record, exception) -> new TopicPartition(
                            record.topic() + ".DLT",
                            record.partition()));

    // 2 retries after initial attempt, 1 second apart.
    DefaultErrorHandler handler = new DefaultErrorHandler(
            recoverer,
            new FixedBackOff(1_000L, 2L));

    // Deterministic data errors: do not retry the same payload.
    handler.addNotRetryableExceptions(
            IllegalArgumentException.class,
            InvalidOrderException.class);

    return handler;
}
```

This example keeps the source topic's partition index. Therefore, the DLT must have at least as many partitions as the source topic. If you wish to route all failures to a single partition, route by error code, or use per-service DLTs, adjust the destination resolver and verify ordering and throughput accordingly.

`FixedBackOff(1_000L, 2L)` allows up to two retries after the initial attempt; the listener can be invoked up to three times total in this case. Tune backoff according to SLAs and dependency characteristics.

### 8.1. Configuring `ErrorHandlingDeserializer`

Deserialization errors can occur before the listener receives the record. Spring Kafka offers `ErrorHandlingDeserializer` to catch exceptions from a delegate deserializer and place exception details and raw bytes into headers for the error handler.

Consumer properties example:

```yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.key.delegate.class: org.apache.kafka.common.serialization.StringDeserializer
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
```

With `JsonDeserializer`, configure type mapping, trusted packages, or type headers according to your schema policy. On deserialization failure, the DLT producer may need to serialize raw `byte[]`; configure `KafkaTemplate`/serializers to handle both deserialized payload types and `byte[]` to avoid failures when recovering poison pills.

### 8.2. DLT Headers in Spring Kafka

`DeadLetterPublishingRecoverer` can attach source and exception metadata to headers. Commonly used header constants include:

- `KafkaHeaders.DLT_ORIGINAL_TOPIC`
- `KafkaHeaders.DLT_ORIGINAL_PARTITION`
- `KafkaHeaders.DLT_ORIGINAL_OFFSET`
- `KafkaHeaders.DLT_ORIGINAL_TIMESTAMP`
- `KafkaHeaders.DLT_ORIGINAL_TIMESTAMP_TYPE`
- `KafkaHeaders.DLT_ORIGINAL_CONSUMER_GROUP`
- `KafkaHeaders.DLT_EXCEPTION_FQCN`
- `KafkaHeaders.DLT_EXCEPTION_MESSAGE`
- `KafkaHeaders.DLT_EXCEPTION_STACKTRACE`

Wire header names and handling can vary by Spring Kafka version. Use the constants from your exact dependency instead of typing string literals; verify actual headers in integration tests. Add `eventId`, correlation/trace IDs, schema version, and application version if required by your workflows.

### 8.3. When the Recoverer Fails to Send to the DLT

Configure the recoverer so DLT publish failures are not treated as successful recovery. Check `DeadLetterPublishingRecoverer` behavior for your Spring Kafka version, particularly send-result waiting options, timeouts, and `failIfSendResultIsError`. Allow the container to commit the recovered offset only after the DLT send succeeds.

Commit timing varies across `AckMode` values and transactional setups. Test successful DLT publishes, publish failures, ambiguous timeouts, and process crashes between publish and commit.

## 9. Monitoring DLTs and Alerting

A DLT must never become an unowned, indefinite error bin. Build dashboards and alerts for:

| Metric | Meaning |
|---|---|
| `dlt.records.published` | Count of records routed to DLT |
| `dlt.publish.failures` | Count of failed DLT publishes |
| `dlt.consumer.lag` | Backlog of the DLT inspection/processing group |
| `dlt.oldest-record-age` | Age of the oldest unprocessed record |
| `retry.attempts` | Number of retries before recovery |
| `processing.error.count` by `errorCode` | Error categories spiking abnormally |
| `dlt.bytes.in` and `dlt.bytes.retained` | DLT ingress volume and retained storage |

Do not use `exceptionMessage` or event IDs as metric labels, as cardinality can explode and leak sensitive data. Use bounded dimensions such as error code, topic, application, and environment.

Trigger alerts when:

- New DLT records appear in a service expected to be error-free.
- DLT publishing fails or the DLT topic loses its leader.
- Record counts for a specific `errorCode` spike abruptly.
- DLT backlog or `oldest-record-age` exceeds handling SLAs.
- DLT storage nears capacity or retention is about to purge uninvestigated records.

## 10. Investigating and Replaying DLTs

Workflow for handling a DLT record:

1. Extract source coordinates and `eventId`.
2. Inspect `errorCode`, exception class/message, failure stage, and retry history.
3. Look up logs/traces via correlation ID and timestamp.
4. Determine whether the fault lies in data, schema, code, dependency, or configuration.
5. Fix the root cause; if payload repair is needed, retain both original and corrected copies under an audit trail.
6. Verify downstream idempotency and confirm the event remains business-valid.
7. Replay via a dedicated tool with rate limiting, recording operator identity and reason.
8. Verify processing results and close the incident.

### 10.1. Replaying to the Source Topic

A replay tool can read the DLT, restore the original key/value/headers, and publish back to the source topic. The replayed record receives a new offset; old offsets in the source log cannot be restored. Preserve old source coordinates in replay headers for auditing:

```text
replay-from-topic: commerce.orders.events.v1
replay-from-partition: 3
replay-from-offset: 84521
replay-id: replay-20261120-001
replay-at: 2026-11-20T11:00:00Z
replay-by: operator-or-service-id
```

Do not let the same DLT consumer group write back into the same DLT, creating an infinite loop. Replaying to the source topic requires idempotency/deduplication because the event may have been partially processed earlier.

### 10.2. Replaying Through an Intermediate Topic

For critical systems, publish approved records to a dedicated replay topic, then process them using a controlled consumer group and configuration. This isolates replay traffic from live traffic, simplifying rate limiting and auditing.

Never bulk-replay directly into production without checking:

- Payload schema and version.
- Key/partition ordering.
- Consumer idempotency.
- Downstream capacity and rate limits.
- Target topic retention.
- Replay tool ACLs and permissions.

### 10.3. Avoiding DLT Loops

If a DLT processor also fails, never send the record back into the same DLT indefinitely. Options include:

- Using a separate quarantine topic for DLT processor failures.
- Stopping the DLT consumer and alerting for investigation.
- Capping replay tool retry counts.
- Recording `replay-id` and replay counts to detect loops.

## 11. Common Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| Failing record never appears in DLT | Recoverer unconfigured or failure happens before deserialization/listener | Check error handler, `ErrorHandlingDeserializer`, and broker logs |
| DLT publish fails with `UNKNOWN_TOPIC_OR_PARTITION` | DLT not created or misnamed | Provision exact topic name, check metadata and ACLs |
| DLT publish fails with partition out of range | DLT has fewer partitions than source while resolver preserves partition index | Increase DLT partition count or adjust partition mapping |
| DLT record cannot be deserialized | DLT serializer lacks raw `byte[]` support or schema/type metadata lost | Configure type-aware serializer or use a diagnostic envelope |
| Record appears multiple times in DLT | DLT publish succeeded yet source offset failed to commit, timeout, or restart | Deduplicate by source coordinates/event ID; respect at-least-once semantics |
| Source partition blocked for a long time | Overly long blocking retry or infinite retry | Bound retries/backoff and move to DLT or use retry topics |
| DLT contains sensitive information | Stack traces/messages/payloads unredacted | Mask data, restrict ACLs/retention, and audit access |
| DLT backlog grows with no handling | Missing owner, dashboard, or incident process | Assign owners, SLAs, alerts, and regular DLT reviews |
| Replay creates duplicate orders/transactions | Downstream not idempotent or event partially processed earlier | Use event IDs, unique constraints, and replay audits |

## 12. Hands-On Labs and Self-Check

### Lab A — Routing a Poison Pill to DLT

1. Create topic `error-lab` with three partitions and topic `error-lab.DLT` also with three partitions.
2. Send one valid record, one record missing a required field, and one record with malformed JSON.
3. Build a consumer with bounded retries and a DLT recoverer.
4. Process the valid record successfully; verify both failing records move to the DLT per policy.
5. Inspect DLT key, payload, source topic/partition/offset, and exception metadata.
6. Confirm the source committed offset advances only after successful processing or confirmed DLT publish.

### Lab B — Testing DLT Publish Failure

1. Stop the DLT broker/topic or revoke write permissions in a lab environment.
2. Send a record triggering a business/data error to the source topic.
3. Observe the recoverer failing to publish to the DLT.
4. Verify the source record is not silently committed/skipped.
5. Restore DLT access and observe retry/recovery.
6. Check for possible DLT duplicates if a prior publish outcome was ambiguous.

### Lab C — Investigation and Replay

1. Read a DLT record and extract source coordinates, event ID, and error code.
2. Fix the root cause or construct a valid schema-compliant payload.
3. Use a replay tool to send the record to a replay or source topic.
4. Attach `replay-id`, `replay-at`, and source coordinates in headers.
5. Verify the consumer processes it cleanly and downstream creates no duplicate side effects.

### Self-Check Questions

1. Does Kafka automatically create a DLT when a consumer fails?
2. What is the difference between a retry topic and a dead-letter topic?
3. Why can a deserialization poison pill bypass the listener?
4. Why must a DLT have at least as many partitions as the source topic when preserving partition mapping?
5. Which source coordinates must be saved to trace a record back?
6. Why is storing only the exception message insufficient?
7. Why must the DLT publish succeed before committing the source offset?
8. What can happen if the DLT publish succeeds yet the source offset commit fails?
9. Why does Base64 fail to protect sensitive data?
10. Does replaying a record to the source topic preserve its old offset?
11. How do you prevent a DLT processor from creating an infinite loop?
12. Why is downstream idempotency required during replays?

## Conclusion

A DLT stores records that exhausted retries or cannot be processed, along with sufficient diagnostic data for investigation and replay. Good design classifies errors, bounds retries, retains source coordinates and required payloads/headers, captures structured error metadata, protects sensitive data, and enforces clear retention and ACLs. Commit source offsets only after DLT publishing is confirmed; accept at-least-once duplicate possibilities and handle them with event IDs and idempotency. Finally, pair every DLT with dashboards, ownership, SLAs, and controlled replay workflows so it never becomes a forgotten error dump.

## References

- [Apache Kafka 4.1 — Design: Message delivery semantics](https://kafka.apache.org/41/design/design/#message-delivery-semantics)
- [Apache Kafka 4.1 — Consumer configuration](https://kafka.apache.org/41/configuration/consumer-configs/)
- [Spring for Apache Kafka — Handling Exceptions](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html)
- [Spring for Apache Kafka — Serialization, Deserialization and Message Conversion](https://docs.spring.io/spring-kafka/reference/kafka/serdes.html)
- [Spring for Apache Kafka — Dead-letter Publishing](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html#dead-letters)
