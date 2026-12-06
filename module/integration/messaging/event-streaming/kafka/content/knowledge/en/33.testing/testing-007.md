# Contract Testing for Schemas and Producer/Consumer Compatibility

In event-streaming systems, producers and consumers are often developed, deployed, and scaled independently. A producer may release a new event version while multiple consumers still run older versions; consumers may also replay historical data written days or months earlier. Consequently, successfully writing a message to Kafka does not prove that remaining services can understand and process it.

Contract testing defines and verifies the agreement between event-exchanging parties: topics, keys, value schemas, headers, data semantics, and behaviors consumers are allowed to depend on. With Kafka, contracts must also account for partitions, per-partition ordering, consumer groups, retries, and event replayability. This lesson belongs to the **Testing** chapter of the **KAFKA** module and focuses on verifying schemas and compatibility between producers and consumers in Java/Spring Kafka applications.

## 1. Where Does the Contract Live in a Kafka Flow?

Kafka stores keys, values, headers, and record metadata as bytes alongside distribution metadata. The broker does not understand the business meaning of JSON, Avro, Protobuf, or Java objects. Structural validation typically lives in serializers/deserializers, Schema Registry, or application logic.

An event contract should document at least these elements:

| Element | Agreement to Establish | Example |
|---|---|---|
| Topic | Topic name and event purpose | `orders.created` |
| Key | Identifier used for partition selection and per-entity ordering | `orderId` |
| Value | Schema, data types, required fields, and field semantics | `OrderCreated` |
| Headers | Metadata consumers need to read | `event-type`, `correlation-id` |
| Ordering | Scope of ordering guarantees | Events with the same `orderId` go to the same partition |
| Errors | How invalid records are handled | Bounded retries then routed to DLQ |
| Evolution | Schema compatibility policy | `BACKWARD_TRANSITIVE` |

For instance, the order service producer emits `OrderCreated` to `orders.created`. The inventory service consumer expects `orderId` to be a stable identifier, `items` to contain confirmed items, `occurredAt` to represent when the event occurred, and `currency` to define the unit of `totalAmount`. If the producer changes `totalAmount` from VND to thousands of VND while keeping the decimal type, the schema might still validate while the semantic contract is broken. Therefore, contract tests must verify both structure and key business conventions.

Schemas and canonical sample records should be stored in the repository alongside source code, with reviews and explicit versioning. Contract documentation should specify the Schema Registry subject, subject naming strategy, compatibility policy, and supported consumer versions.

## 2. Separating Three Layers of Verification

Do not lump every producer/consumer bug into a single test. Verify three distinct layers separately:

1. **Schema validity:** does the record conform to the structure, data types, required fields, bounds, and formatting rules?
2. **Schema compatibility:** can the new schema work alongside older schemas under the system's deployment order and data replay requirements?
3. **Runtime contract:** does the producer actually send to the right topic, key, headers, and payload; can the consumer deserialize and handle that record?

Schema Registry manages schema versions and rejects registering incompatible schemas per configured policies. However, Registry compatibility checks do not verify the business meaning of fields, Kafka key selection, retry rules, or whether the consumer handles the event correctly. Those still require application-level tests.

## 3. Understanding Schema Compatibility Modes

With Schema Registry, common compatibility modes are defined in terms of reading data:

| Mode | Guarantee | Typical Suitable Deployment Scenario |
|---|---|---|
| `BACKWARD` | Consumers using the new schema can read data written with the latest old schema | Deploy new consumers before new producers |
| `BACKWARD_TRANSITIVE` | New schema can read data from all prior versions | Consumers may replay data across full history |
| `FORWARD` | Consumers using the old schema can read data written with the latest new schema | Deploy new producers before new consumers |
| `FORWARD_TRANSITIVE` | Old schemas are compatible with data from all newer versions within Registry's check scope | Need cross-version reading across multiple releases |
| `FULL` | Satisfies both backward and forward against the compared version | Two service teams upgrade independently |
| `FULL_TRANSITIVE` | Satisfies both directions across all previous versions | Need bidirectional compatibility over long history |
| `NONE` | Registry performs no compatibility check | Use only intentionally with separate controls |

Non-transitive modes compare the new schema only against the latest version of the subject. Transitive modes check against all prior versions. For topics with long retention or consumers that frequently replay data, compatibility only with the latest version may not suffice: the current schema might read recent records while failing on very old ones.

The two directions are often confused:

- **Backward:** new readers can read old data. Needed when upgrading consumers first while old producers are still emitting events.
- **Forward:** old readers can read new data. Needed when upgrading producers first while old consumers are still running.
- **Full:** supports both directions, enabling more flexible deployment ordering.

For example, on subject `orders.created-value`, if the new schema adds a `currency` field with an appropriate default in Avro, new readers can read old records lacking that field—supporting backward compatibility. Yet for old readers to read new records, the old reader schema must also handle the new data under format rules; forward compatibility cannot be inferred merely because the new schema has a default value.

Choose a policy based on actual deployment practices. If deploying new consumers before new producers, test backward compatibility. If producers may emit new records while old consumers remain active, enforce forward compatibility. If both occur, use `FULL`. If old data may be replayed across multiple schema changes, consider transitive modes.

## 4. Evolving Schemas Without Breaking Consumers

Compatibility rules depend on the serialization format. Do not mechanically apply Avro rules to JSON Schema or Protobuf.

### Avro Example: Adding a Field with a Default

Schema version 1:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "totalAmount", "type": "double" }
  ]
}
~~~

Version 2 adds `currency`:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "totalAmount", "type": "double" },
    { "name": "currency", "type": "string", "default": "VND" }
  ]
}
~~~

When a reader using version 2 reads a record written with version 1, Avro uses the `currency` default to fill in the missing value. This is a common evolution pattern for maintaining backward compatibility. Avro defaults serve schema resolution at read time; producers should still explicitly populate the field when creating new events so new data carries accurate meaning.

Notes when changing Avro schemas:

- When adding a field, provide a default if new readers must read old records.
- When removing a field, verify whether old readers can still read new records; forward compatibility may require a default in the old reader schema.
- Renaming a field requires checking aliases and compatibility with all deployed consumers.
- Changing field types is safe only in cases supported by Avro schema resolution rules; test against the Registry rather than guessing.
- Never change a field's meaning while keeping its name and type. Changing units, timezones, rounding conventions, or status semantics breaks the business contract.

### JSON Schema and Protobuf

With JSON Schema, carefully check `required`, data types, enums, value constraints, and `additionalProperties`. For example, a consumer rejecting unknown properties with `additionalProperties: false` may break when a producer adds a field. Changing an optional field to required can also invalidate older records.

With Protobuf, field numbers are part of the wire format. Never reuse field numbers of deleted fields; reserve deprecated numbers and names. Avoid changing field types unless you thoroughly understand wire compatibility and data semantics. Schema Registry can check format-level compatibility, while application tests must still confirm consumers interpret values accurately.

## 5. Checking Subjects and Schema Registry Configuration

Schema Registry checks compatibility per **subject**. Under the common default `TopicNameStrategy`, the value subject is **&lt;topic&gt;-value** and the key subject is **&lt;topic&gt;-key**. For example, the value of `orders.created` is managed under subject `orders.created-value`.

Other strategies such as `RecordNameStrategy` or `TopicRecordNameStrategy` derive subjects from the record name or a combination of topic and record name. Producers and consumers must agree on this strategy. If a producer registers schemas under a different subject than the one operations checks, compatibility tests may pass while real deployments fail.

When defining a contract, document:

- Exact topic name and key/value subjects.
- Schema format: Avro, Protobuf, or JSON Schema.
- Subject naming strategy configured on serializers.
- Compatibility policy applied globally or at the subject level.
- Registry URL and authentication mechanism for test environments.
- Schema registration management: auto-register at runtime or pre-register via deployment pipeline.

Never test or mutate compatibility settings on production Schema Registry from CI tests. Use a dedicated test Registry or ephemeral container. The pipeline should submit candidate schemas to the proper subject, verify the Registry accepts them under the chosen policy, and fail the build if incompatible.

## 6. Building Producer Contract Tests

Producer tests must verify that payloads are constructed accurately and records are sent according to the published contract.

At the unit test layer, check mappers and event-creation logic:

- Identifier fields are populated and not altered unexpectedly.
- Timestamp fields follow the agreed convention, e.g., UTC and ISO-8601.
- Monetary amounts include currency; do not only check numeric types.
- Required fields are never null or omitted.
- Event type and schema version are placed where the contract specifies.
- Sensitive data is excluded if prohibited by the contract.

At the schema test layer, serialize the event to wire format and validate against the published schema. For JSON Schema, convert the object to a `JsonNode` and run it through a validator. For Avro or Protobuf, use the real serializer to catch mapping, field name, union, enum, or schema configuration bugs.

Illustrative JSON Schema test:

~~~java
@Test
void orderCreatedMustMatchPublishedSchema() throws Exception {
    OrderCreated event = new OrderCreated(
        "order-1001",
        new BigDecimal("125000"),
        "VND"
    );

    JsonNode payload = objectMapper.valueToTree(event);

    Set<ValidationMessage> violations =
        schemaValidator.validate(payload);

    assertThat(violations).isEmpty();
}
~~~

`schemaValidator` in the example is a project adapter initialized from the versioned schema contract. Do not generate the schema from the Java class under test, because if both the class and generated schema change incorrectly in tandem, the test will miss the broken contract.

Next, verify the record is sent to the right topic with a stable key. The example below illustrates integration using Spring Kafka, `EmbeddedKafka`, and JSON string values; `KafkaTemplate`, `ObjectMapper`, `schemaValidator`, and `TOPIC` are configured in the test fixture:

~~~java
@Test
void producerPublishesRecordWithContractKey() throws Exception {
    OrderCreated event = new OrderCreated(
        "order-1001",
        new BigDecimal("125000"),
        "VND"
    );
    String payload = objectMapper.writeValueAsString(event);

    Map<String, Object> consumerProps =
        KafkaTestUtils.consumerProps("contract-test", "false", embeddedKafka);
    consumerProps.put(
        ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
        "earliest"
    );

    try (Consumer<String, String> consumer =
             new DefaultKafkaConsumerFactory<String, String>(
                 consumerProps,
                 new StringDeserializer(),
                 new StringDeserializer()
             ).createConsumer()) {

        embeddedKafka.consumeFromAnEmbeddedTopic(consumer, TOPIC);

        kafkaTemplate.send(TOPIC, event.orderId(), payload)
            .get(10, TimeUnit.SECONDS);

        ConsumerRecord<String, String> record =
            KafkaTestUtils.getSingleRecord(consumer, TOPIC);

        assertThat(record.key()).isEqualTo(event.orderId());
        assertThat(record.topic()).isEqualTo(TOPIC);

        JsonNode actualPayload = objectMapper.readTree(record.value());
        assertThat(schemaValidator.validate(actualPayload)).isEmpty();
    }
}
~~~

This test verifies the real path through the broker and confirms key, topic, and payload. If the application uses Avro, Protobuf, or JSON Schema serializers integrated with Schema Registry, test configuration must use the matching serializer/deserializer and a dedicated test Schema Registry. `EmbeddedKafka` alone does not replace Schema Registry.

For producers emitting multiple event types, write tests per contract and inspect headers as well. Never just call the publish method and assert no exception was thrown: a record can land in the wrong topic, lack a key, or carry a schema-invalid payload without throwing.

## 7. Building Consumer Contract Tests

Consumer tests must confirm the application can read valid data from all producer versions the contract commits to supporting. A useful fixture suite includes:

- Sample records from the current schema version.
- Records produced under one or more older versions still within retention.
- Records with missing optional fields or default values.
- Records with enums or extended fields per the format's compatibility rules.
- Invalid records to verify the error-handling path.

Historical fixtures must be kept verbatim as originally published. Never re-serialize old fixtures using newer Java classes, because doing so silently turns old data into new data and defeats replay testing.

A consumer contract test should pass through the application's real deserializer, then verify:

1. The record deserializes into the expected event or domain object.
2. Newly added fields receive proper defaults when reading old records.
3. Deprecated fields are handled per the agreed policy.
4. Events missing required data are rejected or routed to a controlled error flow.
5. The consumer preserves keys, event IDs, or metadata needed for idempotency and tracing.
6. Reprocessing the same event causes no unintended duplicate business side effects.

You can organize tests using parameterized tests to run the consumer against each fixture:

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "contracts/orders-created/v1.json",
    "contracts/orders-created/v2.json"
})
void consumerMustReadEverySupportedEventVersion(String fixturePath) {
    String rawRecord = loadFixture(fixturePath);

    OrderCreated event = productionEventDeserializer.deserialize(rawRecord);

    assertThat(event.orderId()).isNotBlank();
    assertThat(event.totalAmount()).isPositive();
    assertThat(event.currency()).isNotBlank();
}
~~~

This is an illustrative skeleton; `loadFixture` and `productionEventDeserializer` are project test helpers. If the deserializer uses Schema Registry, the test Registry must contain the matching schema IDs, or fixtures must be created in the test environment in a way that preserves schema metadata. Plain JSON alone does not fully represent Avro wire format with schema IDs.

Beyond reading capability, consumer tests must verify business behavior and error handling. For instance, when a record hits a transient downstream dependency error, the consumer retries per policy; when a record has an unrecoverable schema or data error, the consumer moves it to the dead-letter topic (DLT/DLQ) with the necessary original metadata. Tests must confirm retries are bounded, errors are logged, and malformed records do not trap the consumer in an infinite loop.

## 8. Testing Producer and Consumer Compatibility Matrices

Schema compatibility and application-version interoperability are related but not identical. Build a matrix based on actual deployment order:

| Producer | Consumer | Test Goal |
|---|---|---|
| v1 | v1 | Baseline flow works |
| v1 | v2 | New consumer reads old data; requires backward compatibility |
| v2 | v1 | Old consumer reads new data; requires forward compatibility |
| v2 | v2 | New versions interoperate normally |
| v1 and v2 concurrently | v2 | New consumer handles data from rolling-deploying producers |
| Replayed v1 data | Current consumer | Current consumer reads supported historical data |

Not every system must support every cell in the matrix. Document which versions may run concurrently, which historical data remains within retention, and the supported replay window. If producers and consumers upgrade independently, test the version combinations that can occur during rolling deployments.

A typical rollout sequence:

- With backward compatibility: deploy new consumers first, wait for old consumers to drain/retire, then deploy new producers.
- With forward compatibility: deploy new producers first, verify old consumers read new records, then deploy new consumers.
- With full compatibility: both directions are verified, yet concurrent-execution behavior must still be tested.

Do not treat the schema matrix as sufficient for the whole system. Two versions may deserialize the same payload yet interpret it differently—for instance, one treats `CANCELLED` as already refunded while the other treats it only as order cancelled. Statuses, units, time conventions, and field meanings must be verified with business assertions.

## 9. Kafka Contracts Also Cover Keys, Partitions, and Delivery

A valid schema does not guarantee event ordering. Kafka guarantees ordering only within a single partition. If events for the same order must be processed sequentially, the producer must use a stable key like `orderId` so records for that order land in the same partition.

Contract tests should verify:

- Keys are present, properly typed, and consistent across events for the same entity.
- Events requiring ordering share the same partitioning rule.
- Consumers do not assume global ordering across multiple partitions.
- Partition count changes are evaluated because they can alter key-to-partition mapping and disrupt ordering while old and new data coexist.
- Important headers such as event type, correlation ID, or trace context are preserved across producer and consumer.
- Consumers handle duplicates using agreed event IDs or idempotency keys.
- Retries, DLT/DLQ, and transactions are tested according to the application's actual semantics.

Kafka is commonly used with at-least-once delivery semantics; hence a consumer may receive a record again if processing or offset commit fails. If the contract requires business effects to occur only once, the application needs idempotency or an appropriate transactional mechanism. Do not conclude end-to-end exactly-once merely because producer idempotence or transactions are enabled: end-to-end guarantees also depend on how consumers commit offsets and update target systems.

If events pass through Kafka Connect or are processed by Kafka Streams, check contracts at integration boundaries: input/output topic names, schemas, keys, headers, and behavior when tasks or streams restart. Testing a single transform in isolation does not replace testing actual records flowing through the connector or topology.

## 10. Organizing Contract Tests in CI/CD

A pipeline can execute stages in this order:

1. **Schema validation:** parse schemas, verify naming conventions, required fields, and lint rules.
2. **Compatibility check:** submit candidate schemas to test Schema Registry and confirm the subject accepts them under policy.
3. **Producer unit tests:** check mapping, validation, keys, and headers.
4. **Consumer unit tests:** check mapping, business rules, idempotency, and error handling.
5. **Integration tests:** start a test Kafka broker (and Schema Registry if serializers require it); publish real records and read them back with consumers.
6. **Version matrix:** run the current consumer against historical fixtures and supported producer/consumer combinations.
7. **Deployment config checks:** verify topics, partitions, security, Registry URL, and subject strategy in target environments.

For example, the build must fail if the Registry rejects a new schema, a producer emits a record missing a required key, or the current consumer fails to read a supported historical fixture. Failures must report the exact subject, schema version, fixture, and violated assertion so developers can act immediately.

Integration tests should use Kafka and Schema Registry versions compatible with deployment. If the cluster runs KRaft, use a KRaft-enabled Kafka image in tests; record contracts must still be verified independently of how the broker manages metadata. You do not need a full production cluster for every test, though some production-like checks are needed for security, replication, transactions, and Registry connectivity.

Never let tests depend on leftover topics or schemas from prior runs. Use dedicated test topics, consumer groups, and subjects, or clean up test state deterministically. When running tests in parallel, avoid sharing group IDs and topics where tests could consume each other's records.

## 11. Troubleshooting Common Failures

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Registry rejects schema registration | Change incompatible with subject policy | Inspect schema diff, backward/forward direction, and compared version |
| Consumer throws deserialization error | Serializer and deserializer differ in format, subject strategy, or Registry URL | Inspect both sides' configs and the record's schema ID |
| Consumer reads JSON yet processes wrongly | Schema checks types only; business meaning changed | Add assertions for units, statuses, timestamps, and domain rules |
| New consumer reads new records yet fails replaying old ones | Policy only checks `latest`, lacks transitive mode, or lacks historical fixtures | Test all older schema versions still within retention |
| Events for same entity processed out of order | Unstable key, changed partition count, or consumer assumes global order | Inspect keys, partitions, and parallel processing |
| Failing record retried infinitely | Unclear error classification and retry limits | Inspect retry policy, DLT/DLQ, and offset commits |
| Test passes alone yet fails in CI | Shared topics/groups, dirty Registry state, or mismatched environment configs | Isolate test resources and pin service versions |

On failure, capture the raw record, key, headers, topic, partition, offset, schema ID, and root exception. These details distinguish schema bugs, configuration mismatches, and business logic errors.

## 12. Pre-Release Checklist

- [ ] Contract defines topic, key, value, headers, and business semantics.
- [ ] Schemas are versioned and bound to the right subjects.
- [ ] Producer and consumer use matching serializers/deserializers and subject strategy.
- [ ] Compatibility policy aligns with deployment order and replay requirements.
- [ ] Candidate schemas passed checks against a test Schema Registry.
- [ ] Producer tests verify payload, key, headers, and topic.
- [ ] Consumer tests read fixtures for all still-supported versions.
- [ ] Integration tests run through a Kafka broker (plus Registry when required by serializers).
- [ ] Retries, duplicates, idempotency, and DLT/DLQ are tested.
- [ ] Partition count or key changes have been evaluated for ordering impact.
- [ ] CI clearly reports subject, schema version, and fixture on contract test failures.

Contract tests are effective when they reflect what producers actually send and what consumers actually read. Combining schema validation, compatibility matrices, historical fixtures, and Kafka integration tests catches event-evolution bugs early before they reach live processing pipelines.