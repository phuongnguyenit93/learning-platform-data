# Deserialization errors, incompatible schemas, and poison pills

Kafka stores keys, values, and headers as raw bytes. Brokers do not validate whether those bytes are valid JSON, Avro matching a schema, or a Java object expected by a consumer. Consequently, a producer can write successfully while a consumer fails when converting bytes back into objects. If the failing record is continuously re-read, a partition can stall at the same offset and subsequent events go unprocessed.

This lesson belongs to the **Troubleshooting** chapter of the **KAFKA** module. It covers distinguishing producer serialization errors from consumer deserialization errors, inspecting schemas and Schema Registry, handling poison pills with Spring Kafka, routing failed records to a dead-letter topic (DLT), and replaying safely after fixing the root cause.

After this lesson, learners can:

- Recognize serializer, deserializer, schema, and invalid input data errors.
- Identify the topic, partition, offset, and record halting consumer progress.
- Explain schema compatibility modes and the impact of deploying producers/consumers across versions.
- Configure `ErrorHandlingDeserializer` and Spring Kafka error handlers.
- Preserve original bytes, metadata, and error details when routing records to a DLT.
- Distinguish transient failures from poison pills that cannot be resolved via retries.
- Build a workflow for inspecting payloads, replaying, and preventing duplicate side effects.

## 1. Kafka transports bytes; applications handle decoding

Producers invoke serializers to convert keys and values into bytes before sending. Brokers store and forward bytes per partition. Consumers invoke deserializers to convert received bytes back into the data types used by the application.

The flow can be illustrated as:

    Producer object
        |
        v
    Serializer -> byte[]
        |
        v
    Kafka broker: topic / partition / offset
        |
        v
    Consumer poll()
        |
        v
    Deserializer -> object
        |
        v
    Listener / business logic

Errors at each boundary exhibit different symptoms:

| Location | Example | Typical consequence |
|---|---|---|
| Producer serializer | Cannot convert object to JSON or Avro | Send fails before the broker receives the record |
| Producer schema registry | Cannot register schema, rejected by compatibility, or registry unreachable | Send future fails; record may not be sent |
| Consumer deserializer | Invalid bytes, wrong format, or missing schema id | `poll()` or listener container errors before business logic executes |
| Consumer schema registry | Cannot fetch schema or lacks read permissions | Consumer cannot decode even though bytes remain in Kafka |
| Business validation | JSON decodes yet lacks required fields or has out-of-range values | Listener receives object yet rejects processing |

Do not conclude the broker corrupted data simply because the consumer failed deserialization. Inspect the actual bytes, producer serializer, consumer deserializer, and schemas used on both ends.

### Common error patterns

- **Format mismatch:** producer sends JSON while consumer uses an Avro deserializer, or both sides use mismatched serializers.
- **Corrupted payload:** truncated bytes, wrong character encoding, malformed JSON, or invalid wire format.
- **Incompatible schema:** new consumer cannot read records written under an old schema, or producer publishes a schema violating compatibility policy.
- **Invalid schema id:** payload references a schema id that does not exist, belongs to another registry, or is inaccessible to the consumer.
- **Data type mismatch:** JSON has a string in a numeric field, an old consumer lacks a new enum value, or nested structures changed unexpectedly.
- **Malicious or abnormal records:** oversized payloads, deeply nested structures, resource-exhausting field values, or inputs crafted to exploit parser/deserializer bugs.

## 2. Distinguishing deserialization errors from schema errors

### Serializer/deserializer errors

Serializers and deserializers must agree on wire format. For instance, `StringSerializer` emits UTF-8 bytes of a string; `StringDeserializer` reads that format. If the producer uses a JSON serializer while the consumer uses `StringDeserializer`, the consumer receives raw JSON strings and parses them manually. If the consumer uses an Avro deserializer to read raw JSON bytes, decoding fails.

Record the effective serializer/deserializer configuration of both producer and consumer. In Spring Boot, inspect `spring.kafka.producer.key-serializer`, `spring.kafka.producer.value-serializer`, `spring.kafka.consumer.key-deserializer`, and `spring.kafka.consumer.value-deserializer`, including overrides in profiles or runtime config.

### Schema Registry errors

With Avro, Protobuf, or JSON Schema backed by Schema Registry, bytes on Kafka typically embed metadata so the deserializer can locate the matching schema. When a schema id is missing, the registry is unreachable, auth fails, or the schema cannot materialize the object, the consumer fails to decode the record.

Check:

1. Do producer and consumer point to the same Schema Registry environment?
2. Does the schema id in the payload exist in the registry the consumer queries?
3. Does the subject used for schema registration follow the same naming strategy?
4. Does the consumer account have read permission and is the registry healthy?
5. Are serializer/deserializer versions compatible with the published format and schema?

Registry connectivity or permission errors can be transient infrastructure failures. Non-existent schema ids or malformed wire formats usually point to data or deployment mismatches. Proper classification avoids dumping valid records into a DLT solely due to a temporary registry outage.

## 3. Schema evolution and compatibility

Schemas evolve over time as business needs add fields, change types, remove fields, or expand enums. A newly registered schema is not automatically compatible with all running producers and consumers.

### Common compatibility modes

| Mode | General meaning | Deployment order |
|---|---|---|
| `BACKWARD` | Consumers with the new schema can read data written under the previous schema | Deploy new consumers first, then new producers |
| `FORWARD` | Consumers with the old schema can read data written under the new schema | Deploy new producers while old consumers still run |
| `FULL` | Supports both backward and forward compatibility | Producers and consumers can upgrade more flexibly |
| `BACKWARD_TRANSITIVE` | Checks backward compatibility across prior versions in subject history | Needed when reading data spanning multiple schema generations |
| `FORWARD_TRANSITIVE` | Checks forward compatibility across prior versions in subject history | Ensures old consumers can read new schemas across multiple upgrades |
| `FULL_TRANSITIVE` | Checks both directions across prior versions in subject history | Needed for long-term compatibility across many generations |

Exact validation details depend on the schema format and Schema Registry version. Never assume a change is compatible from the mode name alone; verify the rules for Avro, Protobuf, or JSON Schema in use.

### Example of a safe schema change

Suppose an `OrderCreated` event initially has `orderId` and `amount`, and a later version adds `currency`:

    {
      "type": "record",
      "name": "OrderCreated",
      "fields": [
        { "name": "orderId", "type": "string" },
        { "name": "amount", "type": "double" },
        { "name": "currency", "type": "string", "default": "VND" }
      ]
    }

In Avro, a default on the new field lets a newer reader schema decode older records lacking `currency`. However, deleting fields, changing types, or altering unions/enums must be analyzed under Avro's schema resolution rules. A default does not automatically make every schema edit compatible.

For JSON Schema, inspect `required`, data types, and constraints such as `additionalProperties`. For Protobuf, preserve field numbers, never reuse deleted field numbers, and mark removed field numbers or names `reserved`. A seemingly minor code edit can break wire compatibility if format rules are violated.

### Schema rollout sequence

A common rollout order when producers and consumers run mixed versions:

1. Design the new schema adhering to the subject's compatibility policy.
2. Validate the schema against the registry or CI tooling before release.
3. Deploy consumers capable of reading both old and new data.
4. Once new consumers are stable, deploy producers emitting the new schema.
5. Monitor deserialization errors, DLT rates, and schema id distributions.
6. Remove support for reading old schemas only after retention and replay windows for old data have elapsed.

Never deploy new producers before old consumers unless the change is forward-compatible. For long-retention Kafka topics, account for replaying from old offsets: new consumers must decode every schema published within the retention window, not just the latest schema.

## 4. Poison pills and why a partition can stall

A poison pill is a record that causes the consumer to fail repeatedly during processing. For instance, a record at offset 120 has malformed JSON. The consumer reads offset 120, the deserializer throws an exception, and if the error handler retries indefinitely without recovery, the consumer loops on that exact record. Records from offset 121 onward in that partition never get processed.

Typical signs:

- Logs repeat the same topic, partition, and offset.
- Consumer lag grows even when topic ingress is low.
- Listener is never invoked or execution stops before reaching business handlers.
- Consumer group committed offset fails to advance past the failing record.
- Other partitions process normally while one partition logs continuous errors.

Distinguish transient failures from undecodable data:

| Error category | Examples | Handling approach |
|---|---|---|
| Transient | Schema Registry timeout, DNS glitch, registry restarting | Bounded retries with backoff; resume when service recovers |
| Fixable config | Consumer pointed at wrong registry, missing permission, wrong subject | Fix config/permissions and re-read record |
| Permanently invalid data | Malformed JSON, missing schema id, invalid wire format | Save original bytes to DLT or quarantine, then move past per policy |
| Business rejection | Out-of-range value, missing mandatory identifier | Handle as validation failure via DLT or business rejection flow |

Never endlessly retry a data error that cannot self-heal. Retrying only floods logs, wastes compute, and delays all subsequent messages.

## 5. Handling deserialization in Spring Kafka

Crucially, deserialization usually happens inside `KafkaConsumer.poll()` before the listener receives a `ConsumerRecord`. If a deserializer throws directly, listener-level error handlers may lack a decoded record to handle like a normal business error.

### Using ErrorHandlingDeserializer

`ErrorHandlingDeserializer` wraps the real deserializer. When the delegate fails to deserialize, the wrapper stores exception details and raw bytes in record headers so Spring Kafka can forward the error to the container error handler.

Example consumer configuration using JSON:

    spring:
      kafka:
        consumer:
          key-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
          value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
          properties:
            spring.deserializer.key.delegate.class: org.apache.kafka.common.serialization.StringDeserializer
            spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
            spring.json.value.default.type: com.example.events.OrderEvent
            spring.json.trusted.packages: com.example.events
            spring.json.use.type.headers: false

Trust only controlled event packages. Avoid overly broad trusted-package settings or letting untrusted payloads dictate arbitrary Java classes to instantiate. For Avro or Protobuf, swap the delegate for the corresponding deserializer and configure Schema Registry per the library in use.

`ErrorHandlingDeserializer` does not fix bad payloads. It preserves error context and forwards the record to error handling instead of letting deserialization exceptions escape without a recoverable record.

### Routing failed records to a dead-letter topic

Spring Kafka can pair `DefaultErrorHandler` with `DeadLetterPublishingRecoverer` to route unprocessable records to a DLT. Illustrative config skeleton:

    @Bean
    DeadLetterPublishingRecoverer deadLetterRecoverer(
            KafkaTemplate<Object, Object> template) {
        return new DeadLetterPublishingRecoverer(
                template,
                (record, exception) -> new TopicPartition(
                        record.topic() + ".DLT",
                        record.partition()));
    }

    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            DeadLetterPublishingRecoverer recoverer) {
        return new DefaultErrorHandler(
                recoverer,
                new FixedBackOff(0L, 0L));
    }

This configuration is illustrative; wire beans according to your Spring Kafka version and container factory. Provision the DLT beforehand with enough partitions to mirror source partitions if the recoverer preserves partition numbers. Configure the DLT producer to serialize both decoded objects and raw `byte[]` recovered from `ErrorHandlingDeserializer` headers—for instance using `DelegatingByTypeSerializer` or a dedicated `KafkaTemplate` suited for DLT types.

For deterministic deserialization errors, multiple retries usually accomplish nothing; route straight to the DLT after one attempt. For Schema Registry connectivity or transient network failures, classify exceptions to allow bounded retries before recovering. Never apply the exact same retry policy to every exception.

### Offset and commit considerations

When the recoverer successfully publishes a record to the DLT, the error handler marks the source record as handled according to the container's acknowledgement/commit rules. If publishing to the DLT fails, never commit the source record as if it were quarantined safely. Check `ackAfterHandle`, `commitRecovered`, ack mode, and transactions if used.

With batch listeners, error handling and offset commits are subtler because one poll returns multiple records. Configure batch error handling carefully and verify exactly which records are retried, which are recovered, and which offsets are committed. Never assume a single error in a batch affects only one record.

## 6. Handling with raw Kafka consumers or manual decoding

For total control over raw data, the consumer can read `byte[]` via `ByteArrayDeserializer` and invoke a decoder in application code:

    Properties props = new Properties();
    props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
    props.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-reader");
    props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName());
    props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            ByteArrayDeserializer.class.getName());
    props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

    try (KafkaConsumer<String, byte[]> consumer =
                 new KafkaConsumer<>(props)) {
        consumer.subscribe(List.of("orders"));

        while (running) {
            ConsumerRecords<String, byte[]> records =
                    consumer.poll(Duration.ofMillis(500));

            for (ConsumerRecord<String, byte[]> record : records) {
                try {
                    OrderEvent event = decoder.decode(record.value());
                    process(event);
                }
                catch (InvalidPayloadException ex) {
                    publishToDeadLetter(record, ex);
                    // Mark done only after DLT acknowledges.
                }
            }
            // Commit synchronously only after all records in the poll
            // are processed or quarantined per application policy.
            consumer.commitSync();
        }
    }

This example only shows the core idea. Production code must handle rebalances, partition assignments, per-partition offset commits, and DLT publish failures. If calling `commitSync` once per poll, ensure every record in that poll was processed or safely quarantined; if one record fails mid-loop, committing too high can skip unprocessed records.

With raw Kafka clients where a deserializer throws directly inside `poll()`, certain client versions expose `RecordDeserializationException` carrying the topic-partition and offset. You can use that metadata to investigate or seek/commit past per policy. However, skipping a failing offset drops the record from normal flow; do so only after capturing raw bytes or an explicit business decision. Reading `byte[]` and decoding in application code generally simplifies error control and payload preservation.

## 7. Preserving originals and operating a DLT

A useful DLT retains enough metadata for investigation and replay:

| Field | Purpose |
|---|---|
| Original value bytes | Re-decode after fixing serializer, schema, or parser |
| Original key | Preserve business identity and partitioning rules |
| Source topic, partition, offset | Trace back to the original record |
| Source timestamp and headers | Restore context and correlation |
| Exception class and error message | Classify root cause |
| Consumer group and failure timestamp | Identify which consumer stream quarantined the record |
| Event id / correlation id | Deduplicate during replay |

Never dump full payloads into application logs if they contain PII, secrets, or payment data. Logs should record identifiers, byte size, hashes, and necessary metadata; original bytes stay inside the DLT protected by strict access controls and retention.

DLT operating workflow:

1. Group failures by exception, source topic, schema id, and producer version.
2. Identify root cause: configuration, registry, schema evolution, corrupted bytes, or malicious input.
3. Fix the deserializer/schema or validation logic and test against controlled sample records.
4. Confirm new consumers can decode both old and new records across the retention window.
5. Replay from DLT to the target topic or a dedicated replay topic, preserving event ids and provenance.
6. Verify business outcomes to confirm replay caused no duplicate side effects.
7. Retire DLT entries per retention and archival policy once resolved.

Never automatically pipe a DLT straight back into the source topic upon arrival. If the bug is unfixed, records loop endlessly. Never replay the same event multiple times concurrently if the target consumer lacks idempotency.

## 8. Checking malicious payloads and parser limits

Kafka does not execute payloads, yet applications pass untrusted bytes to parsers and deserializers. Treat all bytes from topics as untrusted input, even on internal topics.

Safeguards to consider:

- Bound message sizes at producer, broker, and consumer to fit business needs; do not simply raise limits upon seeing abnormally huge records.
- Set parser limits for nesting depth, element count, string length, and collection size if supported by your library.
- Validate data types, mandatory fields, value ranges, and versions before invoking business logic.
- Never use Java native deserialization on untrusted payloads. Prefer schema-governed, typed data formats.
- Never let payloads control arbitrary Java class names or types to instantiate; configure explicit trusted packages.
- Keep parser and serializer/deserializer libraries patched for security vulnerabilities.
- Restrict DLT read access because raw payloads may hold sensitive data or exploit inputs.
- Avoid pasting full payloads into logs, dashboards, or support tickets.

If a record is oversized, identify which producer emitted it, its actual byte size, and limits across every layer. Kafka enforces separate message/fetch limits; raising one setting does not guarantee producers, brokers, and consumers can all handle the message.

## 9. Real-world diagnostic scenarios

**Scenario A: consumer stalls at one offset with a JSON error.** Record topic, partition, and offset; extract raw bytes using a `byte[]` consumer or DLT; inspect the JSON and producer version. If the payload is permanently malformed, quarantine the record and confirm committed offsets advance only after the DLT accepts it.

**Scenario B: new consumer fails to read old records after a schema change.** Identify the schema id of the older records, the current reader schema, and the subject's compatibility mode. Test reading records across all schemas still within retention; fix the schema or deploy a compatible reader before replaying.

**Scenario C: Schema Registry is unreachable.** Check DNS, TLS, credentials, subject permissions, and registry health. If transient, retry with backoff; avoid assuming payloads are corrupt or routing batches of valid records to the DLT during a registry outage.

**Scenario D: one event causes a parser to consume abnormal CPU or memory.** Quarantine the record, restrict access to raw bytes, and inspect payload size and structure in an isolated environment. Add parser bounds and validation prior to replay.

## 10. Prevention checklist

- [ ] Producer and consumer agree on serializers/deserializers and wire format.
- [ ] Schemas pass compatibility checks in CI before registration or release.
- [ ] New consumers can read all schemas still within retention and replay windows.
- [ ] Alerts exist for deserialization errors by topic, partition, and exception class.
- [ ] Spring Kafka uses `ErrorHandlingDeserializer` when deserialization errors must reach container error handlers.
- [ ] DLT preserves original bytes, key, headers, source offset, and exception details.
- [ ] DLT producer can serialize both raw `byte[]` and valid objects if sharing one template.
- [ ] Retries are bounded and separate transient errors from permanent data errors.
- [ ] Offsets commit only after a record is processed or safely quarantined.
- [ ] Replays preserve event ids and enforce business-level idempotency.
- [ ] Parsers enforce size and structural bounds; Java native deserialization is never used for untrusted data.
- [ ] Sensitive payloads are excluded from verbatim logs and DLTs have restricted access.

When deserialization fails, preserve the original record and pinpoint whether the fault lies in the serializer, schema, parser, or validation. A controlled DLT and replay workflow keeps partitions moving, retains failing payloads for investigation, and recovers consumers without losing traces or duplicating business side effects.
