# Deserialization Errors and Unprocessable Records

Kafka stores and transmits records as byte arrays. Producers serialize keys and values into bytes before sending; consumers deserialize bytes back into application-level types. If a payload is malformed, a schema is incompatible, or the target type cannot be constructed, the consumer can fail right inside `poll()`.

A record that cannot be deserialized is commonly called a **poison pill**: the same failing payload can cause the consumer to stall repeatedly at the exact same offset, preventing the group from advancing. In Spring Kafka, `ErrorHandlingDeserializer` turns deserialization failures into record-attached metadata so the container error handler can retry per policy or route the record to a Dead Letter Topic (DLT). Good design preserves the original payload, identifies the root cause, and ensures source offsets advance only after the record is processed or recovered under the chosen policy.

## 1. Where Does Deserialization Happen in the Kafka Flow?

Producers transmit keys and values as bytes. When a consumer calls `poll()`, the Kafka client fetches record batches and invokes key/value deserializers before returning `ConsumerRecords` to the application.

```mermaid
flowchart LR
    A[Producer object] --> B[Serializer]
    B --> C[Kafka record bytes]
    C --> D[Broker topic]
    D --> E[Consumer poll]
    E --> F[Deserializer]
    F --> G[Typed record]
    G --> H[Listener / business handler]
```

If a deserializer throws an exception, the record may never reach the listener. Consequently, `try/catch` blocks inside `@KafkaListener` cannot catch parsing errors that occur before the listener is invoked.

### Common Root Causes

| Root Cause | Example | Symptom |
|---|---|---|
| Malformed payload | Truncated JSON, mismatched braces or commas | JSON parser throws an exception |
| Invalid encoding | Non-UTF-8 bytes read as UTF-8 | Decoding failure or corrupted characters |
| Incompatible schema | Producer adds a required field or changes field type | Avro/Protobuf/JSON Schema deserializer fails to read |
| Type mismatch | Producer sends a string while consumer expects an object | Jackson or converter cannot instantiate target type |
| Missing class/type mapping | Header references a class absent on the consumer | Class loading or type resolution failure |
| Unsupported enum/value | Producer sends a new enum; older consumer lacks it | Schema/JSON mapping rejects the value |
| Key deserialization error | Key bytes do not match expected key serializer | Consumer fails to construct key |
| Schema Registry or schema infrastructure failure | Registry timeout, authentication failure | Potentially transient error, not necessarily corrupt payload |

Distinguishing data errors from infrastructure errors is essential. Syntactically invalid JSON will fail identically on the next retry; a temporarily unreachable Schema Registry may recover after backoff. Never apply the same retry policy to both.

## 2. How Does a Poison Pill Stall a Consumer Group?

Suppose partition 0 holds records at offsets 10, 11, and 12, and offset 11 contains a corrupt payload. The consumer reads offset 10 cleanly, then fails deserializing offset 11 on the next poll. Without error handling, the consumer cannot advance past the bad record normally.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant K as Kafka partition 0
    C->>K: poll from offset 10
    K-->>C: record 10
    C->>C: Deserialize and process offset 10
    C->>K: poll from offset 11
    K-->>C: Offset 11 payload is corrupt
    Note over C: Deserializer throws exception before listener
    C->>K: poll again / restart
    K-->>C: Still hits offset 11
    Note over C,K: Group makes no progress without a recovery policy
```

Depending on client, version, and configuration, errors may surface directly from `poll()` or be converted by Spring Kafka into record-level failures. If the consumer restarts repeatedly without altering the payload or read position, the poison pill stays in the log and keeps blocking the partition.

Typical consequences:

- Consumer lag climbs steadily on the stuck partition.
- Valid records behind the poison pill go unprocessed.
- The consumer repeatedly logs the same stack trace.
- Rebalances may occur if the error crashes the consumer, drops heartbeats, or exceeds poll time limits.
- Other partitions in the group may keep running, while the affected partition stalls.

## 3. Handling at the Byte Layer vs. Typed Objects

Two common design options exist:

| Approach | Advantages | Trade-offs |
|---|---|---|
| Deserialize inside Kafka client | Listener receives strongly typed objects; concise business code | Failures happen before listener if deserializer throws |
| Consume `byte[]` and parse in application | Always retains raw payload for logging, classification, and DLT routing | Application manages parsing, validation, and mapping itself |

### Using `ByteArrayDeserializer` for Full Payload Control

```java
Properties props = new Properties();
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          ByteArrayDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          ByteArrayDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
```

After receiving raw bytes, the application parses them explicitly:

```java
for (ConsumerRecord<byte[], byte[]> record : records) {
    try {
        OrderCreated event = objectMapper.readValue(
            record.value(), OrderCreated.class);
        orderService.handle(event);
    }
    catch (JsonProcessingException ex) {
        deadLetterPublisher.publish(record, ex);
    }
}
```

`deadLetterPublisher` is implemented by the application. If the DLT publish succeeds before the source offset commits, DLT duplicates remain possible if the process crashes between those two steps; preserve event IDs and make DLT consumers idempotent. Byte-level consumption works well when you need raw payload control or handle multiple schemas on one topic.

## 4. `ErrorHandlingDeserializer` in Spring Kafka

Spring Kafka provides `ErrorHandlingDeserializer` to wrap a delegate deserializer. When the delegate succeeds, the record returns normally. When the delegate throws an exception, the wrapper captures the error info and raw bytes in record headers and returns `null` for the failing key/value. The container can then detect the error header and route the record to the error handler.

Key points to remember:

- The delegate still performs actual parsing, such as `StringDeserializer`, `JsonDeserializer`, or an Avro deserializer.
- `ErrorHandlingDeserializer` keeps failures inside Spring Kafka's processing pipeline rather than failing `poll()` without record attachment.
- Error headers hold exception metadata and raw bytes for investigation or recovery.
- `null` can be a valid record value (tombstone); inspect the deserialization exception header to distinguish a legitimate null from a failed deserialization.
- Keys and values can fail independently; check both header types.

### Spring Boot Configuration with JSON

Example consumer reading `OrderCreated` via Jackson:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-service
      enable-auto-commit: false
      key-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.key.delegate.class: org.apache.kafka.common.serialization.StringDeserializer
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.value.default.type: com.example.events.OrderCreated
        spring.json.trusted.packages: com.example.events
```

In this setup, keys use strings and values use JSON objects. List only trusted packages your application genuinely uses; avoid setting `spring.json.trusted.packages: '*'` in production unless necessary. For Schema Registry or Avro/Protobuf, swap in the appropriate delegate deserializer and configure registry and authentication settings per environment.

### Configuration via Java Properties

```java
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          ErrorHandlingDeserializer.class);
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          ErrorHandlingDeserializer.class);

props.put(ErrorHandlingDeserializer.KEY_DESERIALIZER_CLASS,
          StringDeserializer.class);
props.put(ErrorHandlingDeserializer.VALUE_DESERIALIZER_CLASS,
          JsonDeserializer.class);
props.put(JsonDeserializer.VALUE_DEFAULT_TYPE,
          OrderCreated.class.getName());
props.put(JsonDeserializer.TRUSTED_PACKAGES,
          "com.example.events");
```

Constant names may differ across Spring Kafka versions; verify against your exact dependency API. You can also configure delegates directly via constructors when building a consumer factory manually, but avoid mixing multiple configuration styles without knowing precedence rules.

### Handling Fallback Objects

`ErrorHandlingDeserializer` supports `failedDeserializationFunction` to return a fallback object on failure. A fallback can help when the application prefers a wrapper type holding error details. However, never convert a broken payload into a fake domain object and process it like a valid event. Keep `deserializationFailed` status, raw bytes, and exception details explicit to prevent side effects from untrusted data.

## 5. Distinguishing Deserialization Errors from Business Processing Errors

Not every consumer failure is a deserialization error. Accurate classification avoids retrying permanent faults endlessly or sending transient infrastructure faults to a DLT prematurely.

| Error Category | Examples | Typically Suitable Policy |
|---|---|---|
| Corrupt payload, unparseable | Malformed JSON, invalid byte format | Do not retry repeatedly; route to DLT with raw payload |
| Schema incompatibility | Field type changed, unsupported new enum | DLT or quarantine; fix contract/consumer then replay under control |
| Temporary Schema Registry failure | Timeout, 503, transient DNS failure | Bounded retry with backoff |
| Failed business validation | Negative amount, missing required order ID | Usually no retry on immutable data; DLT/quarantine or manual review |
| Temporary downstream failure | DB timeout, HTTP 503 | Retry with backoff, idempotency, and total timeout |
| Code defect | Null pointer, class cast bug | Stop/alert or very limited retry; fix code before replaying |

Corrupt-payload failures are typically deterministic: identical bytes and schema produce the same failure. Retries cannot repair broken bytes. By contrast, Schema Registry connectivity glitches may recover within seconds; apply bounded retries before declaring the record unprocessable.

## 6. `DefaultErrorHandler`: Retries and Recovery for Record Listeners

In modern Spring Kafka, `DefaultErrorHandler` is the standard error handler for record listeners. It retries failing records per a `BackOff` policy and invokes a recoverer such as `DeadLetterPublishingRecoverer` once retries are exhausted to route records to a DLT.

Configuration example:

```java
@Bean
DefaultErrorHandler kafkaErrorHandler(
        DeadLetterPublishingRecoverer recoverer) {

    FixedBackOff backOff = new FixedBackOff(1_000L, 2L);
    DefaultErrorHandler handler =
        new DefaultErrorHandler(recoverer, backOff);

    handler.addNotRetryableExceptions(
        IllegalArgumentException.class,
        UnsupportedOperationException.class);

    return handler;
}
```

With `FixedBackOff(1000L, 2L)`, the handler waits one second between attempts and executes at most two retries after the initial try. If it still fails, the recoverer runs. `DefaultErrorHandler` treats certain exceptions such as `DeserializationException` as fatal/non-retryable by default, avoiding futile retries on unparseable payloads. Check the default non-retryable exception list for your Spring Kafka version.

You can choose `ExponentialBackOffWithMaxRetries` or a custom `BackOff` to scale wait intervals exponentially and cap total duration. Backoff sizing should consider:

- Expected downstream recovery time.
- `max.poll.interval.ms` and whether the consumer continues polling on time.
- Backlog size and count of affected partitions.
- Whether retries could repeat side effects.
- Total time before a record moves to the DLT.

Do not set large retry counts for immutable data errors. Doing so only keeps partitions blocked longer and drives lag higher.

## 7. Routing Failing Records to a Dead Letter Topic

A DLT stores unprocessable records alongside metadata for investigation and replay once the root cause is fixed. In Spring Kafka, `DeadLetterPublishingRecoverer` publishes failed records to the target topic.

Example routing to the source topic name plus `.DLT`, preserving the source partition:

```java
@Bean
DeadLetterPublishingRecoverer deadLetterRecoverer(
        KafkaTemplate<Object, Object> template) {

    return new DeadLetterPublishingRecoverer(
        template,
        (record, exception) -> new TopicPartition(
            record.topic() + ".DLT",
            record.partition())
    );
}
```

If preserving the source partition, the DLT topic needs at least as many partitions as the source topic. Otherwise, use a destination resolver that picks a valid partition or provision the DLT with a matching partition count. Grant write permissions to the DLT producer and appropriate read/write permissions to operational consumers.

### Preserving Raw Bytes on Deserialization Failure

When `ErrorHandlingDeserializer` fails, the value passed to the listener may be `null`, while the original bytes are stored in exception headers. The DLT producer must be able to serialize both successfully deserialized objects and raw `byte[]` from failed records. In Spring Kafka, `DelegatingByTypeSerializer` can be configured for `byte[]` alongside the normal object serializer.

Never assume `JsonSerializer` can serialize every `byte[]` value back into the exact original payload. If the DLT loses raw bytes, operations teams may be unable to reproduce the failure. Test DLT routing with both valid records and malformed payloads before production rollout.

### Metadata to Retain in the DLT

| Metadata | Purpose |
|---|---|
| Original topic, partition, offset | Identify exact record origin |
| Original key and raw value | Investigate and replay original data |
| Exception class and message | Categorize root cause |
| Failure/recovery timestamp | Track failure timing and age |
| Consumer group/application | Identify which consumer failed |
| Retry count / delivery attempt | Understand how many attempts occurred |
| Event ID/correlation ID if readable | Link with business flow and traces |

Spring Kafka can attach headers such as original topic/partition/offset, exception class/message, and stack trace depending on version and settings. Manage header sizes, avoid repeatedly stacking huge traces across multiple DLT hops, and omit secrets or unnecessary personal data from logs and metadata.

## 8. When Is the Source Offset Committed?

A record should only be considered recovered when:

1. The listener processes it successfully; or
2. The error handler has successfully forwarded the record to the DLT per configured policy.

If DLT publishing fails, never mark the source record as handled and move on. Otherwise, the payload disappears from the pipeline without a recovery copy. In Spring Kafka, post-recovery commit behavior depends on `AckMode`, `ackAfterHandle`, `commitRecovered`, transaction managers, and container version. Verify your actual configuration; do not assume DLT publishing and offset commit are automatically an atomic transaction in every setup.

For Kafka-to-Kafka flows, Kafka transactions can bundle DLT publishing and source offset commits into one transaction. If the transaction commits, both the DLT record and offset are recorded together; if it aborts, the source offset does not advance past that record. This does not automatically extend to external DLTs or database side effects.

## 9. Record Listeners vs. Batch Listeners

Error handling differs between single-record listeners and batch listeners:

| Listener Type | How Failures Are Identified | Notes |
|---|---|---|
| Record listener | Single record raises exception | Error handler retries the failing record and manages offsets per container policy |
| Batch listener | One element in `ConsumerRecords` fails | Application must pinpoint the failing index/record to avoid retrying or skipping the wrong slice |
| Batch listener throws without identifying record | Unclear which record failed | Container may have to retry the whole batch; reprocessing successful records can duplicate side effects |

For batch listeners, Spring Kafka supports `BatchListenerFailedException` to specify the failing record or index. The error handler can commit records prior to the failure and retry the failing record and subsequent ones per policy.

Example:

```java
@KafkaListener(topics = "orders.events", groupId = "order-service")
public void listen(List<ConsumerRecord<String, OrderCreated>> records) {
    for (int i = 0; i < records.size(); i++) {
        ConsumerRecord<String, OrderCreated> record = records.get(i);
        try {
            orderService.handle(record.value());
        }
        catch (Exception ex) {
            throw new BatchListenerFailedException(
                "Cannot process order event", ex, i);
        }
    }
}
```

This snippet highlights reporting the exact failing index. When a batch spans multiple partitions, understand per-partition ordering and offsets; never equate a batch list index with a single contiguous offset range.

## 10. Schema Evolution to Prevent Failures Upstream

Many poison records stem from incompatible producer and consumer deployments. Schema management catches breaking changes before older consumers crash.

Recommended practices:

- Use a Schema Registry or versioned schema contracts.
- Select a compatibility mode matching producer/consumer deployment order (backward, forward, or full compatibility).
- Add new fields as optional or with defaults when older consumers must still read them.
- Avoid changing field types or reusing field names with different semantics.
- Test new producers against old consumers and vice versa per compatibility rules.
- Deploy consumers supporting the new schema before producers emit new fields when backward compatibility is required.
- Retain schema IDs/versions and producer metadata on records for investigation.

For JSON without a Schema Registry, enforce contract tests in CI and include explicit versions in envelopes. Valid JSON syntax does not mean valid business content; always run separate validation after deserialization.

## 11. Observing and Alerting on Deserialization Errors

Track parse errors, schema errors, business errors, and downstream errors separately. Useful signals:

| Metric/Log | Meaning | Alert When |
|---|---|---|
| Deserialization failure count | Count of unparseable records | Spikes suddenly or occurs on critical topics |
| DLT publish success/failure | Whether recovery preserves failing records | DLT publish fails or retries climb |
| DLT record rate / oldest age | Volume of records needing investigation | DLT accumulates unhandled records |
| Per-partition consumer lag | Whether partitions make progress | Lag climbs steadily on a partition with a poison pill |
| Retry attempts and recovery count | Whether transient failures recover | Retries loop on the same exception/payload |
| Schema Registry error rate | Stability of schema infrastructure | Widespread timeouts or authentication errors |
| Exception class and topic | Error breakdown by source | A specific producer/version generates bulk failures |

Logs should capture topic, partition, offset, group ID, exception class, schema ID/version, and event ID if readable. Never log unbounded raw payloads: payloads can be huge or contain tokens, personal details, and sensitive data. Store payloads in a properly ACL-protected DLT and log references/metadata instead.

## 12. Production Runbook for Poison Records

When a partition stalls due to deserialization failures:

1. Identify the affected topic, partition, offset, and consumer group.
2. Determine whether the failure is in the key or value; check exception class, schema ID, and producer version.
3. Verify whether the payload is corrupt or schema registry/infrastructure is failing.
4. If infrastructure failure is transient, apply bounded retries with backoff.
5. If the payload is definitively invalid, route to the DLT and confirm raw bytes and metadata are preserved.
6. Confirm source offsets advance only after successful processing or confirmed DLT publish.
7. Fix the producer, schema, consumer contract, or source data.
8. Replay the DLT via a dedicated tool/consumer after confirming compatibility and idempotency.
9. Monitor lag, DLT age, duplicates, and recurring errors.

Never delete failing records or arbitrarily reset offsets forward just to make the consumer "move along." Doing so loses visibility into unprocessed data or creates duplicate side effects on replay.

## 13. Replaying from DLT After Fixes

Treat a DLT as a managed recovery queue, not permanent storage. A replay workflow needs:

- Confirmation that the root cause is fixed and current consumers can parse the payload.
- Preservation of the original event ID; never mint a new ID just for replay.
- Selection between replaying to the source topic or a dedicated recovery topic.
- Rate throttling to avoid overwhelming downstreams.
- Idempotent consumers, since records may have been partially processed before failing.
- Audit records capturing who replayed, when, record count, and outcome.
- Ability to re-quarantine records that remain invalid.

Replaying to the source topic assigns new offsets, placing replayed records behind newer events. When business logic requires ordering, verify aggregate version/sequence before applying. If ordering outweighs throughput, use a controlled recovery stream or pause processing for affected aggregates.

## 14. Lab: Creating and Handling a Poison Pill

Create test topic `orders.events` and a Spring Kafka consumer parsing JSON into `OrderCreated`.

1. Send valid JSON and verify the listener receives the typed object.
2. Send malformed JSON, such as a missing closing brace, and observe the error without `ErrorHandlingDeserializer`.
3. Configure `ErrorHandlingDeserializer` delegating to `JsonDeserializer` and re-send the broken payload.
4. Configure `DefaultErrorHandler` with a short backoff, keeping deserialization failures non-retryable per version defaults.
5. Configure `DeadLetterPublishingRecoverer` routing to `orders.events.DLT` and verify the DLT record preserves original topic/partition/offset and raw bytes.
6. Send a valid payload with an incompatible schema version to test compatibility failures.
7. Temporarily make Schema Registry unreachable in the lab to distinguish retryable infrastructure faults from non-retryable corrupt payloads.
8. Fix the payload/schema or consumer, replay one record from the DLT, and confirm the event ID is retained and side effects are not applied twice.
9. Inspect consumer lag and source offsets to confirm the partition advances after recovery.

Only inject faults in a lab environment. Never publish intentionally broken payloads to production topics or stop a production Schema Registry for testing.

## 15. Implementation Checklist

- Choose deserializers matching producer serializers and schemas.
- Use `ErrorHandlingDeserializer` when Spring container error handlers must handle deserialization failures.
- Check both key and value deserialization exception headers.
- Distinguish corrupt payloads from recoverable Registry/network glitches.
- Bound retries/backoff; never retry deterministic parse errors endlessly.
- Provision DLT topics with matching partition counts, ACLs, and serializers supporting both objects and raw `byte[]`.
- Verify raw payloads remain intact when routed to the DLT.
- Confirm source offsets advance only after successful processing or confirmed recovery.
- For batch listeners, report the exact failing record/index.
- Enforce schema evolution and compatibility checks before releasing new producers.
- Retain event IDs, source offsets, and exception metadata for investigation/replay.
- Limit payload logging and protect sensitive data.
- Design idempotent consumers and controlled DLT replay procedures.

## 16. Common Misconceptions

- **Assuming `try/catch` inside `@KafkaListener` catches deserializer errors:** errors can occur inside `poll()` before the listener is called.
- **Retrying every error identically:** malformed JSON does not heal on retry; Registry timeouts can recover.
- **Assuming `ErrorHandlingDeserializer` repairs payloads:** it captures errors and raw bytes for the error handler; it does not turn invalid payloads into valid data.
- **Treating every `null` value as deserialization failure:** `null` can be a valid tombstone value; inspect exception headers.
- **Configuring only the value deserializer:** keys can also fail and require handling.
- **Writing to the DLT with a JSON serializer regardless of payload type:** raw bytes need a suitable serializer so original payloads are not lost.
- **Committing source offsets before DLT publish succeeds:** risks dropping records from recovery flows.
- **Assuming DLT publish and source offset commit are always atomic:** configure Kafka transactions explicitly if atomicity within Kafka is required.
- **Retrying poison pills forever:** partitions stall and consumer lag climbs.
- **Replaying DLTs without deduplication:** events can repeat side effects.
- **Assuming valid JSON syntax means a valid event:** schema validation and business validation are still required.

Deserialization failures must be caught before business logic executes. `ErrorHandlingDeserializer` feeds failures and raw payloads into Spring Kafka error handling; `DefaultErrorHandler` classifies retries; `DeadLetterPublishingRecoverer` persists unprocessable records in a DLT. Combining schema compatibility, safe offset recovery, raw-byte preservation, observability, and idempotent replay ensures a single poison record never stalls a partition or turns data faults into lost business state.
