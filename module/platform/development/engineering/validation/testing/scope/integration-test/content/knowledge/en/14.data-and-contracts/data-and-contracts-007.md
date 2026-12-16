# Aligning Producers, Consumers, and Shared Contracts

## 1. The Problem: One Message, Two Different Interpretations

An ordering system may have two independent services:

- **Ordering Service** is the *producer*: once an order is confirmed, it emits an `OrderPlaced` event to Kafka.
- **Fulfillment Service** is the *consumer*: it reads `OrderPlaced` to create pick/pack requests and update processing state.

The producer may pass unit tests checking only that `kafkaTemplate.send(...)` was called. The consumer may pass tests using JSON it fabricated itself. Yet the two services still fail to integrate if the producer emits `order_id` while the consumer expects `orderId`, or if the producer sends money in whole currency units while the consumer interprets it as minor cents.

An even subtler bug: JSON parses cleanly and every field is present, yet the consumer uses `eventId` as an idempotency key while the producer regenerates `eventId` on every retry of the same event. The data is syntactically valid, yet **the business contract is broken**.

Therefore, contract testing does not ask merely "is this JSON format valid?", it asks:

> Does the producer actually produce messages satisfying the agreed contract, does the consumer actually read and process those messages properly, and do version changes preserve supported consumers?

This lesson belongs to the **Data and Contracts** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **schema**, **semantic**, **transport**, **lifecycle**, and **error-policy** contracts.
2. Identify the roles of producer, consumer, and shared contract sources, avoiding "testing the same wrong assumption on both sides".
3. Design JSON event contracts with clear identities, timestamps, keys, versions, and units.
4. Verify producers emit accurate bytes, headers, keys, topics, and real event payloads.
5. Verify consumers deserialize independent canonical payloads, handle data accurately, and commit state.
6. Apply JSON Schema, Avro/Protobuf, OpenAPI, or Pact within their proper scope without equating schema validation with business proof.
7. Analyze backward/forward compatibility when adding, renaming, removing fields, or changing meanings.
8. Build Spring Kafka + PostgreSQL Testcontainers integration tests with per-`eventId` fixtures.
9. Establish contract gates in CI so breaking changes are caught before deployment.
10. Recognize risks around redelivery, idempotency, schema registries, consumer lag, and multi-version rollouts.

## 2. What Are Producer, Consumer, and "Shared Contract"?

A **producer** creates or returns data across a boundary: a Kafka publisher, HTTP API provider, outbox publisher, file exporter, or event-emitting service.

A **consumer** depends on that data: a Kafka listener, HTTP client, downstream worker, or file reader. One service can be both a consumer of one API and a producer of another event.

A **contract** is the set of requirements both parties must satisfy at an integration boundary. A contract is not identical to a Java class inside a shared library: a class describes only part of the data types, whereas HTTP statuses, broker topics, headers, transaction timing, ordering, and monetary interpretations can live outside it.

### 2.1. Contract Layers to Align

| Contract Layer | Question | Example |
| --- | --- | --- |
| **Structure/schema** | Which fields are required, what types, nullable? | `orderId: UUID string`, `amountMinor: integer` |
| **Semantics** | What do values mean, in what units? | `amountMinor` is currency minor units, not a float |
| **Transport/envelope** | Where is it sent, with what key/headers/content type? | Topic `orders.placed.v1`, Kafka key equals `orderId` |
| **Timing/lifecycle** | When is the event emitted and observable? | Emitted only after the order transaction commits via outbox |
| **Version compatibility** | Can old and new versions read each other? | Consumer v1 still handles event v2 with added optional field |
| **Error policy** | What happens on invalid payloads or processing errors? | Bounded retries, DLT, never commit offset before DB state |
| **Observability** | Can failures be traced/investigated? | `eventId`, `correlationId`, schema ID/version, logs |
| **Security/data** | Who may receive data and what sensitive data is forbidden? | Never emit unnecessary tokens/PII in events |

Passing a schema check does not prove all remaining rows. Tests must separate evidence levels appropriately.

### 2.2. Visualizing the Path

~~~mermaid
flowchart LR
    A[Ordering API] --> DB[(PostgreSQL)]
    DB --> OB[Outbox publisher]
    OB --> K[(Kafka: orders.placed.v1)]
    K --> FC[Fulfillment consumer]
    FC --> FDB[(Fulfillment database)]
    CC[[Shared contract: schema + semantics + topic/key]] -. verify .-> OB
    CC -. verify .-> FC
    VT[Contract verification in CI] -. gate .-> CC
~~~

The contract serves to **align both sides**; it does not automatically turn an integration test into an end-to-end test. When proving real data flows across Kafka into the consumer's database, an additional broker integration test is required.

## 3. A Concrete Contract Example: `OrderPlaced` v1

Suppose Ordering Service emits an event after an order commits. Typical message payload:

~~~json
{
  "eventId": "b33be727-2459-4ea1-bd09-186e1845be54",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T03:00:00Z",
  "correlationId": "it-req-7b93",
  "orderId": "625c36bd-aa6a-41f7-9e50-4ddd876d1313",
  "currency": "VND",
  "amountMinor": 259900,
  "items": [
    {
      "sku": "BOOK-001",
      "quantity": 2,
      "unitPriceMinor": 129950
    }
  ]
}
~~~

This is an **illustrative event** of a hypothetical system, not a mandatory standard for every enterprise.

### 3.1. Accompanying Transport Contract

| Component | Agreed Convention | Rationale |
| --- | --- | --- |
| Kafka topic | `orders.placed.v1` | Consumers and brokers can route events |
| Kafka key | `orderId` as UUID string | Events for the same order typically land in the same partition if partition count/key strategy stay constant |
| Value serialization | UTF-8 JSON | Producer/consumer share encoding/format |
| Header `event-type` | `OrderPlaced` | Helps intermediaries classify events if needed |
| Header `content-type` | `application/json` | Declares representation |
| Header `schema-version` | `1` or agreed schema identifier | Aids routing/diagnostics; does not replace validation |
| Event ID | Stable UUID for retries of the same business event | Supports idempotency |
| Correlation ID | From originating request/trace | Correlates processing across services |
| Timestamp | RFC 3339 UTC instant | Avoids time-zone ambiguity |

**Kafka ordering note:** identical keys are normally routed to the same partition by the partitioner under compatible configuration/partition counts, and Kafka preserves record order **within a partition** in the log. There is no global ordering across partitions; changing partition counts or producer configurations can alter key → partition mapping. Never treat a Kafka key as proof of topic-wide total ordering.

### 3.2. Semantic Contracts Matter More Than Field Names

- `eventId` identifies a single business event; when retrying **the same event**, retain the same event ID instead of regenerating it on every publish attempt.
- `orderId` identifies the created order; consumers must not treat it as `customerId`.
- `occurredAt` is when the event occurred per contract, not when the consumer received it.
- `amountMinor` is an integer in minor currency units; for `currency=VND`, define the exact unit and rounding policy. Never use floats for money.
- `items[].quantity` is a positive integer; `unitPriceMinor` shares the unit consistent with `currency`.
- For this event, assume `amountMinor` equals the sum of `quantity × unitPriceMinor` after adjustments defined in business policy. If discounts/taxes/shipping exist, the contract must specify calculations rather than leaving them to guesswork.
- `schemaVersion=1` merely labels payload version under this convention; it does not mean consumers automatically update code when the version increments.

**Testing takeaway:** two parties can agree on `amountMinor: integer` and still fail if one sends "dollars" and the other reads "cents". Schemas alone do not express all semantics.

## 4. Defining a JSON Schema to Realize Part of the Contract

The example below uses JSON Schema 2020-12 for the payload above:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderPlacedV1",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "occurredAt",
    "orderId",
    "currency",
    "amountMinor",
    "items"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "format": "uuid"
    },
    "eventType": {
      "const": "OrderPlaced"
    },
    "schemaVersion": {
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "correlationId": {
      "type": "string",
      "minLength": 1
    },
    "orderId": {
      "type": "string",
      "format": "uuid"
    },
    "currency": {
      "type": "string",
      "pattern": "^[A-Z]{3}$"
    },
    "amountMinor": {
      "type": "integer",
      "minimum": 0
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPriceMinor"],
        "properties": {
          "sku": {
            "type": "string",
            "minLength": 1
          },
          "quantity": {
            "type": "integer",
            "minimum": 1
          },
          "unitPriceMinor": {
            "type": "integer",
            "minimum": 0
          }
        },
        "additionalProperties": true
      }
    }
  },
  "additionalProperties": true
}
~~~

### 4.1. Why Allow Additional Fields?

`"additionalProperties": true` expresses a strategy where **consumers can receive extra fields** not listed in the current schema, aiding *additive* evolution. However, it **does not force Jackson or real consumer code to ignore unknown fields**. A consumer configured for strict deserialization will still reject the new payload; this is why testing the real consumer—not just the schema—is essential.

A project may choose `additionalProperties: false` for a tight contract. The trade-off is that adding fields breaks the old contract unless a new schema ID/version is used. This decision must align with versioning and consumer rollout policies.

### 4.2. Constraints This Schema Does Not Prove

The JSON Schema above does not guarantee:

- `amountMinor` equals the line-item sum after taxes/discounts.
- `eventId` remains stable across retries and is never reused for another event.
- `orderId` actually exists in the producer's database.
- `occurredAt` aligns with transaction commit per business rules.
- The Kafka record carries key `orderId` on the right topic.
- The consumer processes two deliveries of the same event ID only once.
- A schema registry approves new versions under the right compatibility policy.

Additionally, in JSON Schema 2020-12, whether a validator **enforces** `format` such as `uuid` or `date-time` depends on configuration/vocabulary support. Never assume every validator rejects `"not-a-date"` solely because `format` is declared. Verify the exact behavior of your CI validator library version.

### 4.3. Contract Artifacts Must Have Owners

A contract management layout might look like:

~~~text
contracts/
└── events/
    └── ordering/
        └── OrderPlaced/
            ├── v1.schema.json
            ├── example-valid-v1.json
            ├── example-invalid-missing-order-id.json
            └── README-semantics.md
~~~

This is solely an illustrative layout diagram, **not a file path inside the module currently being edited**.

Contracts need owners, review processes, versions, consumer support windows, and release processes. Never treat the first JSON someone writes in a test as "truth" without aligning with real consumers.

## 5. Two Contract Models: Shared Schema vs. Consumer-Driven Contract

### 5.1. Shared / Schema-First Contract

Both parties share a central contract document such as:

- JSON Schema for JSON events.
- Avro or Protobuf schemas for message serialization.
- OpenAPI for HTTP endpoints.
- AsyncAPI for event-driven API interfaces.
- Semantic/compatibility policy docs accompanied by sample payloads.

Pros: offers a versioned, reviewed, shared baseline. Cons: a producer-designed schema may **omit real consumer business expectations**, or both sides validate against a weak schema, pass, and still misunderstand each other.

### 5.2. Consumer-Driven Contract

The consumer publishes the exact interactions it actually needs: paths/headers/statuses/bodies or message payload/metadata shapes. The producer/provider runs **provider verification** to prove its current implementation meets those expectations.

A commonly referenced ecosystem is **Pact**:

1. Consumer tests author and export contracts from expectations actually exercised.
2. Contract artifacts are published to a shared store (e.g., broker/repository).
3. Producer/provider verification runs against the real implementation under appropriate provider states.
4. CI/deployment gates evaluate consumer/provider versions expected to coexist.

Pact does not replace schema registries or broker integration tests. For HTTP, provider verification typically focuses on HTTP interactions; for asynchronous messages, building verifiers and message providers depends on the capabilities of the library version in use.

### 5.3. Which Model to Choose?

| Need | Shared Schema | Consumer-Driven Contract |
| --- | --- | --- |
| Many services sharing an event schema | Very well suited | Can supplement |
| Strong payload typing and evolution rules | Schema registry/compatibility helpful | Captures consumer-needed subset |
| Testing HTTP API paths/statuses/headers | OpenAPI plus conformance tests | Pact fits specific consumer interactions |
| Catching producer dropping a field consumer needs | Requires tightly governed schemas/rules | Core strength of consumer-driven contracts |
| Verifying DB transactions and real Kafka delivery | Insufficient alone | Insufficient alone |
| Testing idempotency, retries, ordering | Needs supplementary behavioral tests | Needs supplementary behavioral tests |

Good practice usually **combines** both: schemas for format and evolution rules, consumer-driven checks for actual usage requirements, and integration tests for runtime wiring and business-state assertions.

## 6. Trap: Sharing One Java DTO on Both Sides and Assuming the Contract Is Tested

An internal library contains:

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long amountMinor) {}
~~~

Producer and consumer both import this class. Both unit suites serialize/deserialize objects of that class. When the producer team renames the Java field to `totalAmount` and bumps the dependency version, tests on both sides can be updated together and pass—while an **already-deployed older consumer** still expects `amountMinor`.

Separate two questions:

- **Compile-time shared model:** which dependency version does the code compile against?
- **Wire contract:** are actual bytes on Kafka/HTTP compatible with running consumers?

### 6.1. Avoiding Circular Verification (*Tautological Tests*)

Do not rely solely on:

~~~java
OrderPlaced event = sampleEvent();
String json = mapper.writeValueAsString(event);
OrderPlaced decoded = mapper.readValue(json, OrderPlaced.class);
assertThat(decoded).isEqualTo(event);
~~~

This test mostly proves the mapper can round-trip **one Java type of the same version**. It does not guarantee producers and consumers deployed at different versions stay compatible, nor that topics/keys/headers match.

More independent sources of evidence:

1. Versioned contract artifacts reviewed independently of a specific producer implementation.
2. **Wire examples** as raw JSON/Avro bytes representing old and new versions.
3. Producer tests sending real records, capturing them, and validating with a contract-reading validator.
4. Consumer tests receiving independent raw wire examples via broker/client and asserting final behavior.
5. Compatibility checks across schema versions.
6. Where needed, Pact verification across service versions expected to coexist.

### 6.2. Avoid Updating Both Fixtures and Implementation in One PR Without Semantic Review

If a producer renames `amountMinor` to `amount` and "fixes" the test by changing the fixture to match, the new test passes while a breaking change slips through without a migration plan.

Reviewers must inspect **contract diffs** and the active consumer list, not just green unit tests.

## 7. Producer Verification: Proving the Right Message Is Emitted

### 7.1. Producer Test Goals

Producer tests should verify:

- When order creation succeeds, the outbox/publisher emits the **right event type**.
- Event payload has required fields, types, encoding, and semantics per schema.
- Kafka key, topic, and headers match the contract.
- `eventId`/`orderId` and trace correlate with the originating transaction.
- When retrying publication of the same event, the event ID stays constant.
- Events **are not emitted prematurely** when the business transaction rolls back, when guaranteed by a transactional outbox design.

Tests should not hand-craft an expected JSON string and assert only that mocked `kafkaTemplate.send` was called with that string, because that skips the broker, serializer, and real code path.

### 7.2. Two Producer Test Levels

| Level | How Triggered | What Is Verified |
| --- | --- | --- |
| Serializer/contract test | Invoke producer mapper with domain event | Raw bytes satisfy schema, field names, formats |
| Broker integration test | Trigger real publisher using Kafka Testcontainers and a probe consumer | Topic, key, headers, serializer, and real bytes on broker |

Add PostgreSQL Testcontainers when verifying transactional outbox behavior and ensuring events emit only from committed rows.

### 7.3. Example Java Event Type

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderPlacedV1(
        UUID eventId,
        String eventType,
        int schemaVersion,
        Instant occurredAt,
        String correlationId,
        UUID orderId,
        String currency,
        long amountMinor,
        List<LineItem> items) {

    public record LineItem(
            String sku,
            int quantity,
            long unitPriceMinor) {}
}
~~~

This type requires Jackson's `JavaTimeModule` for `Instant`, typically managed by Spring Boot Jackson auto-configuration. Sharing the same class between producer and consumer **does not replace** independent wire payload testing.

### 7.4. Contract Validator in Tests

Skeleton code:

~~~java
String rawJson = objectMapper.writeValueAsString(actualEvent);

// schemaValidator wraps a JSON Schema library configured
// for the corresponding JSON Schema dialect.
Set<String> violations = schemaValidator.validate(
        "OrderPlaced/v1.schema.json", rawJson);

assertThat(violations).isEmpty();
~~~

`schemaValidator` is an illustrative abstraction, **not a standard Spring API name**; implement it using your team's chosen JSON Schema library. Tests must use an independent versioned **schema artifact**, never dynamically generating a schema from `OrderPlacedV1.class` and validating that same class's output against it.

Add semantic assertions:

~~~java
assertThat(actualEvent.eventType()).isEqualTo("OrderPlaced");
assertThat(actualEvent.schemaVersion()).isEqualTo(1);
assertThat(actualEvent.orderId()).isEqualTo(expectedOrderId);
assertThat(actualEvent.eventId()).isEqualTo(outboxEventId);
assertThat(actualEvent.amountMinor()).isEqualTo(259900L);
~~~

### 7.5. Capturing Real Kafka Records Without Competing with the Application Consumer

In broker integration tests, a **probe `KafkaConsumer`** should use its own `group.id` rather than sharing the application listener's group. `StringDeserializer` can capture raw JSON even when production consumers use a different deserializer.

Java JUnit skeleton:

~~~java
Map<String, Object> props = new HashMap<>();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
          kafkaBootstrapServers);
props.put(ConsumerConfig.GROUP_ID_CONFIG,
          "contract-probe-" + UUID.randomUUID());
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class);
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class);

try (KafkaConsumer<String, String> probe =
        new KafkaConsumer<>(props)) {
    probe.subscribe(List.of("orders.placed.v1"));

    // Poll until partitions are assigned before triggering the
    // producer, or use an explicit seek/offset strategy.
    await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                probe.poll(Duration.ofMillis(100));
                assertThat(probe.assignment()).isNotEmpty();
            });

    // Trigger production publisher/application action here.

    // Bounded poll filtering records by test eventId/orderId;
    // never assume the first record belongs to your scenario.
}
~~~

This is a **probe setup skeleton**, not a full runnable test: imports, `kafkaBootstrapServers`, and the publisher trigger must be wired by the project; implement a deadline-bounded polling loop matching records by correlation ID.

After capturing your test's record, assert:

~~~java
assertThat(record.topic()).isEqualTo("orders.placed.v1");
assertThat(record.key()).isEqualTo(expectedOrderId.toString());

JsonNode body = objectMapper.readTree(record.value());
assertThat(body.path("eventType").asText())
        .isEqualTo("OrderPlaced");
assertThat(body.path("eventId").asText())
        .isEqualTo(expectedEventId.toString());

// Validate raw record.value() against the shared schema artifact.
~~~

For headers, use `record.headers().lastHeader("...")` and decode bytes per agreed encoding. When topics contain records from other tests, **never** assume `getSingleRecord` belongs to your scenario.

### 7.6. Testing Publishers After Commit

When business logic uses a **transactional outbox**:

~~~mermaid
sequenceDiagram
    participant T as Integration Test
    participant API as Ordering Service
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka

    T->>API: Create Order X
    API->>DB: TX: INSERT order + outbox(E)
    DB-->>API: Commit successful
    PUB->>DB: Read committed outbox(E)
    PUB->>K: Publish OrderPlaced(E, X)
    K-->>PUB: Broker acknowledgement
    PUB->>DB: Mark outbox(E) delivered
    T->>K: Probe raw record by E
~~~

A negative rollback test should induce an error inside the service transaction and verify:

- Order X does not exist.
- Outbox E is not committed.
- No valid `"OrderPlaced(E,X)"` event was published from the rolled-back transaction, per outbox design.

Note that "absence of a message" is inherently hard to prove definitively with a short timeout; combine transaction/outbox assertions with the publisher architecture reading only committed rows, plus a deadline-bounded observation window where needed. Never wait one second and conclude the system will **never** emit a message.

## 8. Consumer Verification: Proving Consumers Understand Contracts, Not Just Parse JSON

### 8.1. Verification Approach

Consumer tests should start from **versioned wire payloads** belonging to the contract, rather than DTOs serialized by the consumer's own serializer.

Baseline level:

1. Load raw JSON payload from an independent fixture/contract artifact.
2. Deserialize using the consumer's actual code or Spring Kafka deserializer.
3. Assert mapping/semantics: IDs, currency, amount, timestamps, and line items.
4. Invoke the handler/service with that data.
5. Assert post-transaction business state, idempotency, and error handling.

Broker integration level:

1. Start Kafka + PostgreSQL Testcontainers.
2. Start the real consumer listener with the configuration under test.
3. Publish the raw wire payload with the right topic/key/headers.
4. Wait for consumer readiness and business outcomes by `eventId`.
5. Assert committed database state and retry/offset policy.

### 8.2. Do Not Let Test Fixtures Mask Version Differences

A current consumer DTO:

~~~java
public record OrderPlacedV1(
        UUID eventId,
        String eventType,
        int schemaVersion,
        Instant occurredAt,
        String correlationId,
        UUID orderId,
        String currency,
        long amountMinor,
        List<LineItem> items) {}
~~~

If a test only calls `objectMapper.writeValueAsString(new OrderPlacedV1(...))` and parses it back, it fails to catch a producer sending `occurred_at` or an old deployed consumer failing on a new field.

Maintain a set of raw examples for supported versions. You may substitute unique test `eventId` and `orderId` values before publishing, while avoiding **altering the schema and semantics the fixture is meant to lock down**.

### 8.3. Illustrative Kafka Listener

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class FulfillmentOrderListener {

    private final ObjectMapper mapper;
    private final FulfillmentService service;

    public FulfillmentOrderListener(
            ObjectMapper mapper, FulfillmentService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @KafkaListener(
            topics = "orders.placed.v1",
            groupId = "fulfillment-service")
    public void handle(ConsumerRecord<String, String> record)
            throws JsonProcessingException {

        OrderPlacedV1 event =
                mapper.readValue(record.value(), OrderPlacedV1.class);

        if (!event.orderId().toString().equals(record.key())) {
            throw new IllegalArgumentException(
                    "Kafka key must equal orderId");
        }

        service.createTaskIdempotently(event);
    }
}
~~~

In this example, `FulfillmentService` uses a real database and an appropriate transaction to create the task/idempotency ledger. Never swallow exceptions and return success if policy expects Kafka retries. Spring Kafka acknowledgement/error handling **depends on listener container configuration**; never assume thrown exceptions automatically trigger infinite retries or offset commits as expected.

### 8.4. Consumer Broker Integration Test

Assume Spring test configures Kafka/PostgreSQL Testcontainers, the listener is running, and migrations created `fulfillment_tasks`. A test can do:

~~~java
@Test
void consumesContractV1AndCreatesExactlyOneTask() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String wireJson = """
            {
              "eventId": "%s",
              "eventType": "OrderPlaced",
              "schemaVersion": 1,
              "occurredAt": "2026-12-12T03:00:00Z",
              "correlationId": "it-contract-consumer",
              "orderId": "%s",
              "currency": "VND",
              "amountMinor": 259900,
              "items": [
                {
                  "sku": "BOOK-001",
                  "quantity": 2,
                  "unitPriceMinor": 129950
                }
              ]
            }
            """.formatted(eventId, orderId);

    // Optionally validate raw wireJson against shared schema before publishing.
    kafkaTemplate.send(
            "orders.placed.v1",
            orderId.toString(),
            wireJson).get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            Integer tasks = jdbc.queryForObject(
                    """
                    SELECT COUNT(*)
                    FROM fulfillment_tasks
                    WHERE source_event_id = ?
                    """,
                    Integer.class,
                    eventId);

            assertThat(tasks).isEqualTo(1);
        });
}
~~~

This is an **illustrative JUnit test body**: supply `KafkaTemplate<String,String>`, `JdbcTemplate`, Testcontainers, imports, schemas, and listener setup per project. To avoid test startup races, wait for the listener container to receive partition assignments or configure an appropriate offset strategy **before sending**.

Sending one event is **insufficient** to prove idempotency. Test resending the same `eventId`, wait for both deliveries to be processed per policy, and then assert the effect count stays one.

### 8.5. Consumers Must Not Depend on Test Execution Order

- Each scenario uses its own `orderId` and `eventId`.
- Consumer tests never wait for producer integration tests to run beforehand.
- Probe consumers do not share a Kafka group with application listeners.
- Assert `WHERE source_event_id = ?` instead of table-wide `COUNT(*)`.
- Clean up by fixture ownership and wait for async processing to finish.
- Never reset entire topics or truncate databases while suites run in parallel.

## 9. Version Compatibility: Backward, Forward, and Full

Two services are not always deployed simultaneously. When a new producer ships, consumers may still be on the old version; when a new consumer launches, producers may still emit old events. Contract testing must cover **the set of coexisting versions**.

### 9.1. Definitions to Apply Consistently

Let the old schema/data version be **V1**, and the new one **V2**:

- **Backward compatibility:** a V2 consumer/reader reads data written under V1.
- **Forward compatibility:** a V1 consumer/reader reads data written under V2.
- **Full compatibility:** both directions above are satisfied.

This reflects common *reader/writer schema evolution* phrasing. When using a specific schema registry, modes `BACKWARD`, `FORWARD`, `FULL` and `_TRANSITIVE` suffixes have tool-specific verification semantics across schema versions; read your configured policy.

### 9.2. Matrix Illustration

| Emitted Data | Consumer V1 | Consumer V2 |
| --- | --- | --- |
| Producer V1 → wire V1 | Baseline case, must pass | Backward test |
| Producer V2 → wire V2 | Forward test | New case, must pass |

Safe rollouts depend on **which cells in the matrix must be supported**. For instance:

- Deploy consumer V2 first so it reads both V1 and V2.
- Deploy producer V2 afterward.
- Only once zero V1 consumers remain in the support window, consider retiring old compatibility paths.

Never treat `schemaVersion` inside a payload as an automatic compatibility handler. Real consumers must include code/decoders for the versions they receive.

### 9.3. Typical Changes

| Change from V1 to V2 | Potentially Breaking? | Analysis |
| --- | --- | --- |
| Add optional field `shippingPriority` | Can be safe | Old consumers must accept unknown fields; schema/serializer compatible |
| Add new **required** field without default | Usually risky | New consumer may fail reading V1 data |
| Rename `amountMinor` to `amount` | Usually breaking | Old consumer loses required field or semantics |
| Change type from integer to string | Potentially breaking | Parsers and numeric validation differ |
| Change unit from minor to major keeping name | Semantic breaking | Schema may pass since type matches |
| Add new enum value | Potentially breaking | Old consumer may fail handling new branch |
| Change timestamp from UTC instant to local datetime | Semantic breaking | Time zone/ordering and parsing differ |
| Remove field used by consumer | Breaking | Old consumer lacks needed data |
| Change Kafka topic or key | Transport breaking | Consumer misses messages or loses key ordering |
| Change event ID generation on retry | Behavioral breaking | Idempotency/ledgers may corrupt |
| Change Avro schema with proper default | Policy-dependent | Needs real schema resolution and compatibility checks |

You cannot declare a change safe purely by calling it "additive". Run compatibility checks **and** test real consumer implementations.

## 10. How Do JSON Schema, Avro, and Protobuf Differ?

### 10.1. JSON + JSON Schema

- Payload is JSON text.
- Schema describes structure/constraints.
- Can permit additional fields to support evolution.
- Producers/consumers often use Jackson or other JSON codecs; decoder config may be stricter than the schema.
- Schema registries may support JSON Schema, though serializers must follow expected conventions/encoding if schema IDs travel on the wire.

### 10.2. Avro

- Schemas describe types, fields, unions/defaults.
- Reader/writer schema resolution is central to compatibility.
- Field/default/union changes must satisfy Avro rules and registry policies.
- With registry-backed serializers, wire formats often carry provider-specific schema IDs/magic bytes; consumers cannot read "plain JSON" as an Avro record.

### 10.3. Protobuf

- Relies on message definitions and field numbers.
- Keep field numbers stable; never reuse removed field numbers incompatibly—use `reserved`.
- Type, field-presence, enum-value, or `oneof` semantic changes require compatibility testing.
- Binary bytes do not carry full business meaning by themselves; contracts must still specify units, time zones, idempotency, and transport.

### 10.4. Schema Registry Does Not Replace End-to-End Verification

A registry compatibility check verifies V2 follows rules **at the schema level**, yet does not prove:

- The producer actually uses schema V2 when sending events.
- Consumer configuration has the right registry URL/credentials and deserializer.
- Consumers survive new enum values.
- Business mapping from DTO to database remains accurate.
- Kafka keys, topics, and headers are preserved.
- Retry/idempotency and offset policies are right.

A registry is one protective layer, not the whole test strategy.

## 11. HTTP Contracts: An Important Variant Beyond Messaging

A producer does not have to emit events. For HTTP:

- **Provider** is the API server.
- **Consumer** is the API-calling client.
- Contract spans method, path, headers, request body, status, response headers/body, pagination/error models, authentication, and retry semantics.

Example `GET /api/orders/{orderId}` contract:

~~~http
GET /api/orders/625c36bd-aa6a-41f7-9e50-4ddd876d1313 HTTP/1.1
Accept: application/json
Authorization: Bearer <test-token>
~~~

Hypothetical response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "625c36bd-aa6a-41f7-9e50-4ddd876d1313",
  "status": "CREATED",
  "currency": "VND",
  "amountMinor": 259900
}
~~~

The consumer may require `status` and `amountMinor`, while the provider may add a new field. A consumer-driven contract protects **the fields the consumer actually depends on**, without necessarily locking down the entire response JSON.

### 11.1. Consumer HTTP Tests

Use the application's real `WebClient`/`RestClient`/`RestTemplate` against a real HTTP stub server (WireMock or MockWebServer). Assert:

- Method/path/query encoding.
- Headers such as `Accept` and `Authorization` per contract.
- Deserialization and response mapping.
- Behavior on `400`, `404`, `409`, `429`, `500`, or timeouts as applicable.
- Retries only on permitted errors, with idempotency keys for dangerous operations.

Do not mock only fluent `WebClient` interfaces; that skips JSON codecs, header encoding, and socket behavior.

### 11.2. Provider Verification

Provider verification must run **against the API provider implementation**, with provider states/fixtures matching the consumer-published interactions. Example:

~~~text
Given: order X exists with status CREATED.
When:  GET /api/orders/X; Accept: application/json.
Then: 200, JSON content-type, body has orderId, status,
      currency, and amountMinor per contract.
~~~

If provider state is not prepared, a provider test may fail with 404 despite accurate serialization, or false-pass by reading a stale order. Use clear, isolated fixtures.

### 11.3. How OpenAPI and Pact Work Together

- OpenAPI describes broad API contracts; schema/document conformance tests catch mismatched responses.
- Pact describes **specific consumer-expected interactions**; provider verification checks whether the provider implementation satisfies them.
- HTTP integration tests with Testcontainers/real DB verify producer side effects and real queries.
- Security/performance/network proxy/TLS tests cover additional scopes where required.

Never assume an OpenAPI document automatically matches deployed code; generate/verify or run conformance checks, and never assume Pact verified endpoints not described by consumers.

## 12. Error Contracts: Do Not Test Only the Happy Path

### 12.1. Producer Emits Schema-Invalid Payload

Example missing `orderId`:

~~~json
{
  "eventId": "b33be727-2459-4ea1-bd09-186e1845be54",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "amountMinor": 259900
}
~~~

Schema validator tests must fail on `required`. Consumers also need policies for invalid events: log correlation, reject/DLT/quarantine, or bounded error handlers—never committing offsets in a data-losing way if policy expects reprocessing.

### 12.2. Unknown Enum Value

Producer V2 emits `fulfillmentStatus="PARTIAL"`; consumer V1 only knows `NEW`, `READY`.

Handling must follow an explicit contract:

- Accept unknown and map to a controlled fallback.
- Reject and route to DLT/quarantine.
- Ensure producers do not emit the new enum within the compatibility window.

**Never** fall back to "success" for a state the consumer has not actually handled. That easily masks business bugs.

### 12.3. HTTP Error Responses Change

Provider changes:

~~~json
{"code":"ORDER_NOT_FOUND","message":"Missing"}
~~~

to:

~~~json
{"error":"NOT_FOUND","detail":"Missing"}
~~~

Even though status `404` stays unchanged, a consumer branching on `code` breaks. Contract tests must include error interactions and body assertions whenever consumers rely on them.

### 12.4. Undeserializable Messages (*Poison Pills*)

If a Kafka listener throws inside the deserializer before entering `@KafkaListener`, method-level error handlers may never see a domain object. Understand Spring Kafka deserialization error handling (e.g., `ErrorHandlingDeserializer` or compatible setups), retries, and dead-letter strategies.

Never configure a consumer to loop forever on the same partition without observability or bounds. Likewise, never auto-commit offsets before handling contracts/errors per agreed policy.

## 13. Idempotency, Ordering, and Transactions Are Part of the Behavioral Contract

### 13.1. A Message May Be Delivered Multiple Times

In event-driven systems, producer retries or consumer redeliveries can process the same event repeatedly. Checking only "one Kafka record arrived" or "task row count increased" does not prove idempotency.

A behavioral contract might state:

> For any `eventId`, Fulfillment Service creates at most one fulfillment task and persists durable processing state; redelivering the same event ID creates no second side effect.

### 13.2. Protecting with Database Constraints

Use an event-processing table:

~~~sql
CREATE TABLE processed_events (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE fulfillment_tasks (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    source_event_id UUID NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL
);
~~~

Inside **one database transaction**:

1. Attempt to insert `eventId` into `processed_events` with proper atomic/conflict handling.
2. If already processed, do not create a second task.
3. If new, create the order's task.
4. Commit the transaction.
5. Only after commit succeeds, acknowledge/commit the Kafka offset per policy.

PostgreSQL example:

~~~sql
INSERT INTO processed_events(event_id, processed_at)
VALUES (:eventId, now())
ON CONFLICT (event_id) DO NOTHING
RETURNING event_id;
~~~

If one row returns, this transaction claimed first-time processing under DB rules; if no row returns, the event was already recorded by unique key. **Never** use a separate `SELECT if exists` followed by `INSERT` without constraints, because concurrent consumers will race.

### 13.3. Offset Commit Is Not Business Commit

- Kafka record polled: proves only broker delivery to the client.
- DB update executed uncommitted: business state not yet durable.
- DB commit: database side effects persisted.
- Kafka offset commit: broker/group records consumption position.
- These two commits belong to **two separate systems**; they do not form an atomic distributed transaction automatically.

Thus practical designs accept redelivery and make consumers **idempotent**. Kafka "exactly-once" within Kafka-only transactions does not automatically guarantee exactly-once against external databases or HTTP providers.

### 13.4. Per-Order Ordering and Event Versions

If a producer emits `OrderPlaced` followed by `OrderCancelled`, consumers must know ordering contracts:

- Setting Kafka key to `orderId` routes same-order records to the same partition under the active partitioner.
- Never assume topic-wide ordering across all partitions.
- Add `aggregateVersion` or a business sequence when stale/out-of-order detection is needed.
- Consumers must decide whether to ignore, wait, retry, or reconcile out-of-order events.

Schema validation alone never catches business ordering errors.

## 14. Contract Fixtures: Independent Testing on Both Sides

A good fixture set includes:

| Fixture | Producer Test Usage | Consumer Test Usage |
| --- | --- | --- |
| `OrderPlaced-v1-valid.json` | Compare semantics/output per schema | Deserialize raw bytes and process normally |
| `OrderPlaced-v1-with-extra-field.json` | Not necessarily emitted in V1 | Verify unknown-field policy during evolution |
| `OrderPlaced-v1-missing-orderId.json` | Validator must reject | Error handling/DLT behavior |
| `OrderPlaced-v1-duplicate-event.json` | Retries preserve eventId | Idempotency across two deliveries |
| `OrderPlaced-v2-valid.json` | Verify producer V2 | Consumer V1/V2 compatibility per support matrix |
| `OrderPlaced-v1-invalid-amount.json` | Semantic validator catches if ruled | Consumer creates no bad side effects |

When UUIDs must vary per run, keep a **template** or builder substituting only permitted variable fields. Tests must still validate the rendered wire payload to confirm the final fixture conforms to the schema.

### 14.1. Shared Reference Data vs. Test-Owned Data

An order event may reference a shared SKU `BOOK-001` only when that SKU is **immutable reference data** in test context. If consumers decrement that SKU's stock, it becomes mutable state prone to cross-test contention; allocate dedicated product/warehouse/tenant fixtures instead.

Event IDs and order IDs belong **exclusively to each scenario**. Never hardcode one shared `eventId` across integration test classes.

### 14.2. Why Consumer Fixtures Must Never Be Copied from Producer Tests at Runtime

If consumer tests grab the exact JSON produced by producer tests in the same suite, results become order-dependent and mask breaking changes together. Test both sides independently:

- Producer tests trigger production producers and validate records against contract artifacts.
- Consumer tests use known versioned wire examples or corresponding contracts.
- Add a broker end-to-end test when confirming real producer-consumer interoperability.

This yields **independent, complementary** evidence rather than repeating the same code path twice.

## 15. Testcontainers for Message Contract Integration

### 15.1. Which Real Dependencies Should Run?

Suppose you want to protect Kafka consumer → PostgreSQL:

- Real Kafka broker in Testcontainers (or equivalent test broker with pinned version).
- Real PostgreSQL via Testcontainers to test constraints/transactions/idempotency.
- Real Spring Kafka listener container and deserializer configuration.
- Migrations creating `processed_events` and `fulfillment_tasks`.
- Raw event JSON adhering to the versioned contract.
- JUnit publisher/probe and bounded waiting steps.

There is no need to boot the entire Ordering Service in a **consumer contract test** when you have a canonical raw wire fixture. Conversely, **producer broker contract tests** do not have to run Fulfillment Service.

### 15.2. Proper Readiness

A started broker container **does not** mean Kafka topics exist, listeners are subscribed, and partition assignments are finished. Use Spring Kafka test utilities to await listener container assignment where accessible, or explicit deadline-bounded readiness probes. Never rely on `Thread.sleep(5000)` and assume listeners are ready.

PostgreSQL started does not mean migrations ran. Let application context/migrations finish and seed fixtures commit before consumers read.

### 15.3. Topic, Consumer Group, and Data Ownership

| Resource | Shareable? | Isolation Strategy |
| --- | --- | --- |
| Kafka broker container | Can share per class/JVM | Cuts startup cost, yet manage offsets/topics |
| Kafka contract topic | Can share if tests isolate events | Dedicated event ID/key; never delete topics while other tests run |
| Application consumer group | Per service contract | Never hijack for probe consumers |
| Probe consumer group | Should be independent | Unique group ID; close consumer post-test |
| PostgreSQL schema | Shareable if data isolated | Dedicated transactions, event IDs/tenants, scoped cleanup |
| HTTP stub server | Shareable if mappings do not collide | Dedicated correlations or per-test server |
| Spring TestContext | Cached by config | Keep container alive long enough; avoid stale URLs |

Watch out when mixing per-class static `@Container` with Spring context caching across classes: cached contexts can hold connections to stopped containers. Keep lifecycles aligned, e.g., context-scoped container beans or test-JVM singletons where suitable.

## 16. CI/CD: Contract Gates Must Protect Coexisting Versions

### 16.1. Multi-Layer Verification Pipeline

~~~mermaid
flowchart TD
    PR[Producer or consumer PR] --> SC[Schema lint + diff + compatibility]
    SC --> PC[Producer contract tests]
    SC --> CC[Consumer contract tests]
    PC --> PV[Broker integration: producer raw record]
    CC --> CV[Broker integration: consumer + DB]
    PV --> M[Version compatibility matrix]
    CV --> M
    M --> G{Supports all versions needing coexistence?}
    G -- No --> F[BLOCK MERGE / RELEASE]
    G -- Yes --> D[Allow release per policy]
~~~

This is a target architecture; organizations may split steps into separate CI jobs. Not every test must run on doc edits, yet breaking changes affecting services must be caught at the appropriate gate.

### 16.2. Consumer/Provider Version Matrix

Concrete example:

| Producer Running or Deploying | Consumer Running or Deploying | Verification Check |
| --- | --- | --- |
| Ordering 1.3 → event V1 | Fulfillment 2.0 reads V1 | Baseline |
| Ordering 1.4 → event V2 | Fulfillment 2.0 reads V1 only | Forward compatibility or block rollout |
| Ordering 1.3 → event V1 | Fulfillment 2.1 reads V1/V2 | Backward compatibility |
| Ordering 1.4 → event V2 | Fulfillment 2.1 reads V1/V2 | New target |

If consumer 2.0 cannot read V2 and remains deployed, producer V2 cannot be deemed safe simply because the schema registry approved V2 under backward compatibility. Verify **the compatibility direction matching actual rollout order**.

### 16.3. Essential Gates

1. **Schema check:** JSON Schema/Avro/Protobuf parsing and compatibility pass.
2. **Golden examples:** raw payloads of all supported versions validate.
3. **Producer verification:** producer implementation emits right payload/topic/key/headers.
4. **Consumer verification:** consumer implementation parses and produces right business state.
5. **Behavioral tests:** idempotency, retries, DLQ/error handling, transactions.
6. **Matrix/version gate:** new producer version stays compatible with active consumers.
7. **Artifact traceability:** contract/commit versions recorded in build/deploy metadata.

If CI is "green" by running only a schema parser on a fixture just generated by the producer, that result **is not equivalent** to the gates above.

### 16.4. Releasing Contract Changes Under Control

A generally safe workflow:

1. Propose schema/semantic changes and classify breaking vs. additive.
2. Identify affected consumer versions and owners.
3. Add V2 fixtures alongside V1/V2 compatibility cases.
4. Update consumers to read both old and new data if required by rollout.
5. Verify the new consumer against V1 and V2 payloads.
6. Deploy consumers first if strategy relies on backward readers.
7. Deploy producer V2 and monitor metrics/schema errors.
8. Retire V1 support only after old consumer versions exceed their support window.

For major breaking changes, creating a separate V2 topic/endpoint and running side-by-side is often cleaner than silently altering semantics under the same contract identifier.

## 17. Debugging Contract Failures with Structured Traces

| Symptom | Likely Cause | Evidence to Collect |
| --- | --- | --- |
| Producer test passes yet consumer throws JSON mapping exception | Field rename/type, format, unknown-field strictness | Raw record bytes, schema ID, consumer Jackson config |
| Consumer test passes yet production receives no events | Topic/key/headers, group, ACL, serialization mismatch | Kafka metadata, logs, probe record |
| JSON valid yet total amount wrong | Unit/rounding/semantic mismatch | Raw `amountMinor`, currency, line items, business rules |
| Event processed twice | Retry/redelivery, changing eventId, missing unique constraint | Event IDs, ledger, duplicate records, offset history |
| Consumer waits indefinitely | Listener unassigned or message routed to wrong topic | Assignment, topic/partition/offset, group ID |
| Update breaks old consumers | Forward compatibility untested | Version matrix, V1 reader test on V2 wire |
| New consumer fails historical events | Backward compatibility untested | V2 reader test on V1 fixtures |
| Kafka decode fails before listener | Deserializer/schema registry config | Error handler logs, schema ID, raw bytes |
| Fails only in full suite | Fixture collision, global cleanup, shared consumer group | Correlation IDs, parallel CI logs, DB/queries |
| Producer emits before commit then rolls back | Missing outbox/transaction boundary | DB transaction/outbox trace, emitted event ID |
| HTTP consumer receives wrong field post-release | Contract drift, changed server serialization | Pact/OpenAPI verification, HTTP response wire |
| Schema registry passes yet business fails | Semantic contract untested | Domain assertions, currency/timestamp policies |

### 17.1. Do Not Inspect Only the Deserialized Object

When a consumer fails to parse, capture (with proper redaction):

- Topic, partition, offset.
- Key and essential headers.
- Schema identifier/`schemaVersion`.
- Raw bytes or a sanitized representation protecting sensitive fields.
- Consumer/service version, contract version.
- Correlation ID, `eventId`.
- Root exception class/stack trace.
- DB state before/after processing.

Never dump full PII/token payloads into CI or production logs if data policies forbid it. Use synthetic test payloads, never real sensitive data.

## 18. Common Anti-Patterns

| Anti-Pattern | Why Dangerous | Improvement |
| --- | --- | --- |
| Sharing one DTO class across producer/consumer tests and round-tripping | Both can drift together from deployed wire contracts | Independent raw fixtures and versioned contract artifacts |
| Mocking `kafkaTemplate.send` as sole producer proof | Skips real topic/serializer/broker | Broker integration probe capturing raw records |
| Consumer serializing its own fixture then deserializing | Circular test; misses renamed fields | Independent versioned raw payloads |
| Testing only the happy path | Lacks contracts for 4xx, malformed, retry/duplicate | Negative/error interactions and behavioral tests |
| Adding required field without default and calling "additive" safe | New readers may reject old events | Backward compatibility matrix |
| Changing money unit while keeping integer type | Schema passes yet business breaks | Semantic examples and unit assertions |
| Changing enum values without notifying consumers | Old readers may crash or fall back wrongly | Consumer compatibility tests |
| Taking first record from shared topic | May grab another test's record | Correlation/eventId matching, dedicated probe group |
| Committing offset before DB transaction | Records lost if DB fails | Ack/commit after business success, idempotency |
| `SELECT then INSERT` dedup without unique constraint | Races under concurrent consumers | Atomic DB upsert + constraint |
| Assuming Kafka exactly-once covers external DBs | External side effects can still duplicate | Outbox/inbox/idempotency |
| `Thread.sleep` waiting for listener/consumer | Flaky and slow | Assignment readiness + bounded business polling |
| Changing contract and fixture together without review | Masks breaking changes | Schema diff + owner/version review |
| Testing only latest producer against latest consumer | Misses rolling coexistence | Compatibility matrix |
| Skipping runtime tests once schema registry passes | Misses config/serializer/DB bugs | Broker + consumer/producer integration |
| Contract locking down unused fields | Increases inter-service coupling | Consumer-driven subsets or lean contracts with clear semantics |

## 19. Workflow for Designing a New Contract Test Suite

Suppose the feature is "OrderPlaced → Fulfillment":

1. **List parties:** Ordering Service emits, Fulfillment Service consumes; any secondary consumers?
2. **Define the event:** is it a fact that already happened or a command? `OrderPlaced` must not shift semantics to "might place order".
3. **Lock down wire contract:** topic, key, encoding, version, required fields, headers, timestamp, currency/amount units.
4. **Lock down behavior:** post-commit emission, retry event ID stability, consumer idempotency/offset/error policy.
5. **Save versioned artifacts:** schema + valid/invalid raw examples + semantic notes.
6. **Test producer:** trigger real code, capture real records, and validate raw bytes/keys/headers.
7. **Test consumer:** send independent known wire examples, assert DB business state.
8. **Test negatives:** missing fields, unknown enums, duplicates, DB failures, redeliveries, unknown fields.
9. **Test version matrix:** V1↔V2 per rollout order and support window.
10. **Run in CI:** schema diffs, tests, contract verification/broker integration, collect reports.
11. **Monitor runtime:** schema errors, DLT, consumer lag, duplicates, version distribution.
12. **Deprecate old versions only** after proving all affected consumers migrated.

### 19.1. Given–When–Then Design Sheet

~~~text
Contract:
  Event type: OrderPlaced
  Producer: Ordering
  Consumer: Fulfillment
  Version: V1
  Topic: orders.placed.v1
  Key: orderId
  Serialization: UTF-8 JSON

Given:
  Order X exists and is committed.
  Event E of order X has never been processed.
  Schema/consumer V1 is configured and ready.

When:
  Producer emits payload matching V1 contract to broker.
  Consumer receives record with key X.

Then:
  Raw record carries eventId E, orderId X, and right headers.
  Consumer creates exactly one fulfillment task.
  Database transaction has committed.
  Offset is handled per policy after business success.
  Republishing E creates no second task.

Finally:
  Wait for processing to finish, then clean up by X/E.
  Never reset brokers/schemas/DBs of other tests.
~~~

## 20. Practice Exercises

### Exercise 1 — Same Data Type, Wrong Semantics

Producer sends:

~~~json
{"currency":"VND","amountMinor":100000}
~~~

Consumer assumes `amountMinor` means "US cents" and converts it to VND.

**Question:** why can JSON Schema still pass, and what must be added to the contract?

**Hint:** schemas check only integers/strings; contracts must define monetary units, currency interpretation, rounding, and semantic examples with expected outcomes.

### Exercise 2 — Producer Tests Pass, Deployed Old Consumer Fails

V1:

~~~json
{"orderId":"...","amountMinor":50000}
~~~

V2:

~~~json
{"orderId":"...","totalAmountMinor":50000}
~~~

**Question:** is this an additive change? Which version matrix catches it early?

**Hint:** renaming/removing a V1 field breaks V1 readers. Test V1 consumers reading V2 payloads; consider keeping both fields during a migration window or creating a new version/topic.

### Exercise 3 — Adding an Optional Field

V2 adds:

~~~json
{"shippingPriority":"EXPRESS"}
~~~

**Question:** when is this safe for V1 consumers?

**Hint:** only when wire/schema policies and old consumer deserializers accept unknown fields without altering old field semantics; verify the V1 consumer against V2 payloads.

### Exercise 4 — Duplicate Delivery

The producer hits a timeout after a successful Kafka send and retries the same order. The retry generates a new `eventId`.

**Question:** why does consumer idempotency by event ID stop protecting business state? Where do you fix it?

**Hint:** the same business event must keep a stable event ID across retries; use a durable outbox record ID, consumer unique constraint, and publish-retry tests.

### Exercise 5 — Kafka Offset Committed Before DB Commit

Consumer:

~~~text
poll record E
commit offset E
INSERT fulfillment_task(E) into PostgreSQL
DB connection fail
~~~

**Question:** what can happen when the process restarts?

**Hint:** the offset advanced while the DB lacks the task, so the record may not be reprocessed under that group position. Commit offsets after business success plus idempotency.

### Exercise 6 — Schema Registry Passes Yet Deployment Fails

Schema V2 is approved by the registry under `BACKWARD` mode; producer V2 deploys while consumer V1 is still running.

**Question:** why can this still break?

**Hint:** backward usually checks **V2 reader reading V1 writer**, not necessarily V1 reader reading V2 writer. You need forward compatibility or V1 consumer tests under the coexistence matrix.

### Exercise 7 — Consumer Test Generates Its Own JSON from Current DTO

A consumer test uses:

~~~java
String json = mapper.writeValueAsString(
        new OrderPlacedV2(...));
assertThat(mapper.readValue(json, OrderPlacedV2.class))
        .isNotNull();
~~~

**Question:** what evidence is missing, and what should replace it?

**Hint:** independent raw V1/V2 wire examples, real consumer deserializer, broker integration, business state assertions, and contract schema validation.

### Exercise 8 — Designing an HTTP Contract

Fulfillment calls `GET /api/orders/{id}` and needs `status` and `amountMinor`. Producer API adds `shippingAddress` and changes 404 errors from `{"code":"ORDER_NOT_FOUND"}` to `{"error":"NOT_FOUND"}`.

**Question:** which change can be safe, and which can be breaking?

**Hint:** adding a response field can be safe if consumers ignore unknowns; changing the error body breaks clients branching on `code`. Use Pact/OpenAPI conformance tests for both happy and error paths.

### Exercise 9 — Optimizing CI Without Losing Evidence

A suite has 200 consumer tests, each starting fresh Kafka + PostgreSQL. The team wants to share both containers per JVM.

**Question:** which conditions must hold?

**Hint:** dedicated `eventId`/`orderId`s, scoped cleanup, consumer readiness, proper group/offset isolation, no full topic/schema resets, consistent context/container lifecycles; measure runtime and flakiness before/after.

## 21. Producer/Consumer Contract Review Checklist

- [ ] Producer, consumer, and contract owner explicitly identified.
- [ ] Contract includes schema **and** semantics, not just a DTO class.
- [ ] Contract artifacts versioned with valid/invalid raw wire examples stored.
- [ ] Required/optional/null/default/unknown-field rules clearly agreed.
- [ ] Currency/amount units, timestamps/time zones, and ID semantics documented.
- [ ] Topic/path, Kafka key, headers, encoding, and event type exact.
- [ ] Producer tests trigger real implementations and inspect emitted raw bytes.
- [ ] Consumer tests use raw wire fixtures independent of the serializer under test.
- [ ] Error codes/poison pills/unknown enums or fields tested per policy.
- [ ] Schema validator dialect/format assertions properly configured.
- [ ] If using Avro/Protobuf, schema resolution/field numbering/defaults checked.
- [ ] If using a registry, compatibility mode matches **actual rollout order**.
- [ ] Backward/forward matrix tested across coexisting versions.
- [ ] Not relying solely on latest producer vs. latest consumer.
- [ ] Event IDs stay stable across retries; consumers enforce idempotency per contract.
- [ ] Business DB commits finish before offset acknowledgments per policy.
- [ ] Producer outbox emits from committed data without erroneous double-publishing.
- [ ] Consumer error handling/retries/DLT never silently drop records.
- [ ] Kafka listener/topic/partition readiness verified before scenarios.
- [ ] Fixtures use unique `eventId`/`orderId`s, querying and cleaning up by ownership.
- [ ] No full topic/cache/database resets during parallel tests.
- [ ] Spring TestContext and Testcontainers stay alive long enough for clients.
- [ ] Pact/OpenAPI/AsyncAPI used in their proper roles; docs never treated as automatic runtime tests.
- [ ] CI enforces schema diffs, producer/consumer verification, integration, and version gates.
- [ ] Reports/logs include correlation IDs, contract/schema IDs, service versions, and usable diagnostics.
- [ ] No sensitive data or real tokens placed into wire fixtures/logs.

## 22. Summary

**Aligning producers, consumers, and shared contracts is bidirectional verification, not sharing a single DTO.** Producers must emit real messages with the right schemas, semantics, topics/keys/headers, and commit timing; consumers must read independent payloads, update business state accurately, tolerate retries/redeliveries, and handle errors per policy.

JSON Schema, Avro/Protobuf, Schema Registry, OpenAPI, and Pact provide distinct protective layers. No single tool replaces **producer verification + consumer verification + integration tests on real Kafka/HTTP/PostgreSQL** at high-risk boundaries.

When contracts are versioned, compatibility matrices track real deployed versions, fixtures isolate each scenario, and CI verifies both schema and behavioral changes, teams can evolve producers and consumers independently while protecting data integrity, communication, and integration suite reliability.
