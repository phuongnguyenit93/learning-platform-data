# Distinguishing Payload Contracts from Kafka or RabbitMQ Testing

A Pact message contract test can stay green while the real application receives no messages at all. Conversely, an integration test can confirm Kafka moved a message from a topic to a consumer while still missing that the producer renamed `orderId` to `id`, leaving the consumer unable to decode the data. This is not a contradiction: **payload contracts** and **message-transport testing** answer two different sets of questions.

In module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, this lesson belongs to the **Pact Messaging** chapter. The focus is Pact JVM on Java/Spring, compatibility between message consumers and message providers, and Pact's limits when systems use Kafka or RabbitMQ. It also connects Pact Broker, version management, environment isolation, Spring Cloud Contract, and separating test layers in CI/CD.

**Key takeaway:** Pact message tests protect **declared message contents and metadata** agreed between two applications. They do not automatically prove the broker is running, the application publishes to the right topic/exchange, the consumer subscribes to the right queue, or retries/acknowledgements work properly.

## 1. Three Questions to Separate from the Start

Consider an asynchronous flow:

```mermaid
flowchart LR
    A[Order Service] -->|Creates event| B[Serializer / Publisher]
    B -->|Publishes| C[Kafka topic or RabbitMQ exchange]
    C -->|Delivers| D[Consumer adapter / Listener]
    D -->|Deserializes + validates| E[Billing application service]
```

Here there are three distinct groups of evidence:

1. **Payload contract:** Does `Order Service` emit an `order.created` event with the fields, types, semantics, and metadata `Billing Service` requires? Can the consumer read a contract-compliant sample payload?
2. **Transport integration:** Does `Order Service` put bytes onto the right topic/exchange, and does `Billing Service` receive bytes through the right configured topic/queue, serializer, and binding?
3. **Delivery behavior:** When messages are duplicated, fail, arrive late, lose connections, or the consumer restarts, does the system retry, acknowledge, deduplicate, preserve required ordering, and use the DLQ properly?

A Pact message test typically focuses on **question 1**. Supplementary Kafka/RabbitMQ and integration/E2E tests prove **questions 2 and 3**.

### 1.1. Responsibility Matrix

| What to verify | Pact message contract | Kafka/RabbitMQ integration |
|---|---|---|
| JSON has `orderId` and `total.currency` with right types | Yes, if matchers declared | Can additionally verify |
| Consumer deserializes/handles contract-compliant payload | Yes, if test calls real consumer code | Can verify via listener |
| Provider generates payload matching Pact | Yes, if provider verifier calls real message-generation path | Can inspect after publish |
| Published to right Kafka topic | Not proven automatically | Yes |
| Kafka message key/partition and consumer group | Not proven automatically | Yes |
| RabbitMQ exchange/routing key/queue binding | Not proven automatically | Yes |
| RabbitMQ ack/nack, requeue, and DLQ | Not proven automatically | Yes |
| Timeouts, redelivery, retries, offset commits | Not proven automatically | Yes |
| Behavior across broker restarts | No | Integration/resilience test |
| Compatibility across application versions | Yes, with properly managed Pacts and verification results | Complementary, does not replace version matrix |

**Pact is not a replacement for Kafka or RabbitMQ.** A Pact message verification suite may start no broker at all, and that is intentional rather than an omission when the goal is strictly the payload.

## 2. What Does a Message Contract Define?

A message in a system typically has two layers:

- **Payload:** bytes transferred by the application, which may represent JSON, Avro, Protobuf, XML, or a custom format.
- **Envelope/metadata:** headers, content type, type, correlation ID, routing information, timestamp, key, or attributes managed by the broker/framework.

However, *not every envelope attribute is Pact metadata*, and not every transport header automatically enters Pact. Pact only matches the **content and metadata declared in the interaction**, within the capabilities of the Pact specification and libraries in use.

Example of business meaning the consumer needs:

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T03:00:00Z",
  "order": {
    "orderId": "ORD-42",
    "customerId": "CUS-42",
    "total": {
      "amount": 250000,
      "currency": "VND"
    }
  }
}
```

This payload describes **which order, what total amount, and which event type**. It does not itself state:

- Whether the Kafka topic is `orders.events.v1` or `orders.events.v2`.
- Whether the Kafka record key is `ORD-42`.
- Whether RabbitMQ exchange `orders.events` is bound to queue `billing.order-created`.
- Whether the message was acknowledged.
- Whether the consumer has permission to read the topic/queue.

Those belong to **transport configuration and behavior**, except parts deliberately modeled as **metadata** and verified with suitable tooling.

## 3. Running Example: Order Service and Billing Service

Assumptions:

- **Provider (message producer):** `order-service` emits `order.created` after an order is saved.
- **Consumer:** `billing-service` receives the event to create a payment record.
- **Format:** UTF-8 JSON.
- **Deployment transport channel:** Kafka; another system might use RabbitMQ for the same payload meaning.
- **Contract boundary:** billing needs `eventType`, `schemaVersion`, `eventId`, `order.orderId`, and `order.total`; it does not use order's internal admin details.

A Java record representing the payload:

```java
record OrderCreated(
    String eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    OrderData order
) {}

record OrderData(
    String orderId,
    String customerId,
    Money total
) {}

record Money(
    BigDecimal amount,
    String currency
) {}
```

Spring/Jackson must be configured to support `Instant` and JSON numbers for `BigDecimal`. In Spring Boot, the project's actual Jackson configuration and modules determine wire bytes; never assume every `new ObjectMapper()` supports dates/times identically to the production mapper.

### 3.1. Field-by-Field Contract Rules

| Path | Illustrative constraint | Reason |
|---|---|---|
| `$.eventType` | Exact `order.created` | Consumer dispatches by event type |
| `$.schemaVersion` | Exact `1` | Format supported by consumer |
| `$.eventId` | String in stable format | Consumer uses for deduplication |
| `$.occurredAt` | Parseable ISO-8601 timestamp | Consumer needs occurrence time |
| `$.order.orderId` | Non-empty string / defined format | Business key |
| `$.order.total.amount` | JSON number | Used for billing calculation |
| `$.order.total.currency` | `VND` for this scenario | Prevents unit misinterpretation |
| `$.order.customerId` | Per billing's actual need | Links customer |
| `$.producerBuild` | Unused | Exclude from Pact if debug-only |

Conditions like **`amount > 0`** are not automatically enforced by a `numberType` matcher. If that is a business invariant, write supplementary validator/unit/integration tests or use a supported matcher capable of expressing the exact rule.

### 3.2. Contracts Are Not Copies of the Full Event DTO

The provider might add:

```json
{
  "producerBuild": "ab12cd",
  "order": {
    "marketingTags": ["priority"]
  }
}
```

If billing does not read those new fields, a contract requiring only the needed fields lets the system evolve without creating false coupling. With Pact JSON response/message matching, extra-key rules depend on interaction type, specification, and matching rules; check your pinned Pact JVM version rather than assuming every payload matches as a closed object.

On the other hand, if a formerly required field disappears or changes type, provider verification must catch the error. Never switch matchers to "any object" just to let the new event pass.

## 4. Structure of a Pact Asynchronous Message Interaction

In HTTP Pact, consumer tests usually state **which request will be sent** and **which response will be received**. In asynchronous message Pact, consumer tests describe **which message it expects to receive**, then verify consumption of sample content.

An interaction can carry:

```text
Provider: order-service
Consumer: billing-service
Provider state: order ORD-42 has been created
Description: an order.created event for billing
Contents: JSON event payload
Metadata: content type and agreed keys
Matching rules: field, type, regex, object/array structure
```

**Provider state** in message Pact means the same as in HTTP Pact: preparing state so the provider emits a valid message. It does not make a broker deliver messages and does not start listeners.

### 4.1. Pact Specification and API Depend on Version

Pact JVM provides APIs for message Pacts, such as `MessagePactBuilder` in certain lines and Pact specification V4 asynchronous message APIs in supported lines. Do not mix DSL snippets from different Pact JVM versions. When applying to a project, align:

- Pact JVM consumer/provider modules and JUnit extension.
- The actual Pact specification generated (V3/V4, interaction type).
- How content type/metadata are declared.
- How provider verification returns bytes and metadata.
- How Pacts are published and selected from Pact Broker.

Do not assume "Pact JVM 4.x" means every interaction is generated under Pact specification V4.

## 5. Consumer Test: Testing the Actual Payload-Reading Code

A good message Pact test must invoke the **real consumer decoder/handler**, not merely compare two JSON strings inside test code.

Pure Java adapter example, broker-independent:

```java
final class OrderCreatedHandler {
    private final BillingApplicationService billing;
    private final ObjectMapper mapper;

    OrderCreatedHandler(
            BillingApplicationService billing,
            ObjectMapper mapper) {
        this.billing = billing;
        this.mapper = mapper;
    }

    void consume(byte[] jsonPayload) throws IOException {
        OrderCreated event =
            mapper.readValue(jsonPayload, OrderCreated.class);

        if (!"order.created".equals(event.eventType())) {
            throw new IllegalArgumentException(
                "Unsupported event: " + event.eventType()
            );
        }

        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema version"
            );
        }

        billing.recordOrder(
            event.eventId(),
            event.order().orderId(),
            event.order().total().amount(),
            event.order().total().currency()
        );
    }
}
```

`BillingApplicationService` is an interface from the example system. In production, the handler also needs null validation, safe logging, retries/idempotency, and deserialization error classification. This example focuses on the path **bytes → Jackson → event → application service**.

The key point is that **the Pact consumer test passes the message bytes generated by Pact from the interaction** into `OrderCreatedHandler`, instead of manually constructing an `OrderCreated` object bypassing the serializer.

### 5.1. Illustrative Message Pact DSL

A message Pact definition pattern in Pact JVM lines with `MessagePactBuilder`:

```java
@Pact(consumer = "billing-service")
MessagePact orderCreatedPact(MessagePactBuilder builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher(
            "eventId",
            "^evt-[0-9]+$",
            "evt-1001"
        )
        .stringValue("eventType", "order.created")
        .integerValue("schemaVersion", 1)
        .stringType(
            "occurredAt",
            "2026-12-12T03:00:00Z"
        )
        .object("order")
            .stringValue("orderId", "ORD-42")
            .stringValue("customerId", "CUS-42")
            .object("total")
                .numberType("amount", 250000)
                .stringValue("currency", "VND")
            .closeObject()
        .closeObject();

    return builder
        .given("order ORD-42 has been created")
        .expectsToReceive("an order.created event for billing")
        .withMetadata(Map.of(
            "contentType", "application/json"
        ))
        .withContent(body)
        .toPact();
}
```

**Implementation note:** this is a DSL example explaining the interaction, not a guarantee that every Pact JVM/JUnit version shares the exact same imports, overloads, or metadata handling. Consult version-specific docs for `MessagePactBuilder`, `PactDslJsonBody`, and `MessagePact`; Pact specification and V4 APIs may use different builder forms.

This sample protects meaningful fields, with one caveat: `stringType("occurredAt")` only checks it is a **string**, not that the timestamp is parseable. Use an appropriate regex/format matcher or parsing checks in consumer code. Numeric matchers also do not automatically enforce positivity.

### 5.2. Test Invoking the Handler with Sample Payload

Depending on Pact JVM version, the JUnit extension may provide a message object or list of messages generated from the interaction. **Illustrative verification flow** example:

```java
@Test
@PactTestFor(pactMethod = "orderCreatedPact")
void billingCanConsumeOrderCreated(
        List<Message> messages) throws Exception {

    byte[] payload =
        messages.get(0).getContents().getValue();

    BillingApplicationService billing =
        mock(BillingApplicationService.class);

    OrderCreatedHandler handler = new OrderCreatedHandler(
        billing,
        applicationObjectMapper
    );

    handler.consume(payload);

    verify(billing).recordOrder(
        "evt-1001",
        "ORD-42",
        new BigDecimal("250000"),
        "VND"
    );
}
```

`Message` type names, payload retrieval methods, and test injection depend on Pact JVM/JUnit 5 version; check versioned docs before copying. `applicationObjectMapper` is the production mapper or an equivalent config assumed to be created in test setup.

From this test we can conclude **billing reads a contract-compliant payload and forwards data to the application service**. We cannot conclude that `@KafkaListener` subscribed to the right topic or `@RabbitListener` acked the message. Those two lie outside the test path above.

### 5.3. Which Decoder Must Consumer Tests Actually Exercise?

If the real application receives an `OrderCreated` DTO already converted by a Spring Kafka deserializer, while the test calls `handle(OrderCreated)` directly, it has not tested reading JSON bytes. You can choose to:

- Move decoding logic into an application-owned adapter so Pact tests call it directly.
- Add an integration test configuring real Spring Kafka/RabbitMQ converters.
- Test serializers/deserializers in dedicated unit tests when using Avro/Protobuf.

Never present `handle(dto)` as proof that JSON wire format is compatible if decoding was skipped.

## 6. Provider Verification: Checking Bytes Produced by the Producer

Consumer tests generating a Pact do not yet prove `order-service` can actually create the event as expected. Provider verification must invoke the **production payload-generation path**, e.g., a serializer/factory called by the real publisher.

Simple design:

```java
@Service
class OrderEventEncoder {
    private final ObjectMapper mapper;

    OrderEventEncoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    byte[] encode(OrderCreated event)
            throws JsonProcessingException {
        return mapper.writeValueAsBytes(event);
    }
}
```

The real producer can call `OrderEventEncoder.encode(...)` before invoking `KafkaTemplate` or `RabbitTemplate`.

Illustrative provider verification:

```java
@Provider("order-service")
@PactFolder("pacts")
class OrderMessagePactProviderTest {

    @Autowired
    OrderEventEncoder encoder;

    @Autowired
    OrderContractFixtures fixtures;

    @State("order ORD-42 has been created")
    void existingOrder() {
        fixtures.prepareCreatedOrder("ORD-42");
    }

    @PactVerifyProvider("an order.created event for billing")
    byte[] produceMessageForVerification()
            throws JsonProcessingException {
        OrderCreated event =
            fixtures.toOrderCreated("ORD-42");

        return encoder.encode(event);
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

In a real Spring project, add the necessary Spring test context and dependencies; `@PactVerifyProvider` signatures, returning bytes or `MessageAndMetadata`, metadata-attachment methods, and provider state injection must adhere to your Pact JVM version. Specifically, if the Pact requires metadata, the provider must return the right metadata via a supported API, rather than returning only `byte[]` and expecting the verifier to conjure headers.

**What the test genuinely protects:** an event created from provider data and serialized by production code has content matching the message Pact. **What remains unprotected:** whether the publisher invokes `KafkaTemplate.send(...)`/`RabbitTemplate.convertAndSend(...)` to the right destination, and whether transactions/outbox work.

### 6.1. A Very Common False-Green Test

```java
@PactVerifyProvider("an order.created event for billing")
String fakeProviderMessage() {
    return """
        {"eventType":"order.created",
         "schemaVersion":1,
         "order":{"orderId":"ORD-42"}}
        """;
}
```

If the method just returns hand-written JSON, the verifier stays green even if the real producer emits `"order_id"` instead of `"orderId"`. Use the **serializer/factory used by the production publisher**, while keeping provider states and fixtures meaningful.

### 6.2. Do Not Mock Away All Producer Behavior

You can stub upstream dependencies behind `order-service` to build stable data states. However, if tests replace the function converting domain events into JSON with a stub returning "pretty" bytes, verification no longer tests the producer's promise. State boundaries clearly and add supplementary tests for any stubbed parts.

## 7. Pact Metadata Differs from Kafka Headers and RabbitMQ Properties

Some metadata carries meaning across both message and transport yet is not always mapped automatically.

| Information | Pact message metadata | Kafka | RabbitMQ |
|---|---|---|---|
| Content type | Can be declared in Pact | Header or serde/config depending on system | Message property `contentType` |
| Event type | Can be declared or placed in payload | Header or field inside value | Header/property or field in body |
| Correlation ID | Can be contracted if consumer needs it | Record header | Message property/header |
| Aggregate/order ID | Usually in payload | Often also **record key** | May be in payload/routing logic |
| Destination | Not proven by metadata alone | Topic | Exchange, queue |
| Routing | Not proven by metadata alone | Partition, key | Routing key, binding |
| Delivery guarantee | Not a payload matcher | Producer/consumer config | Ack, confirm, durable queue |
| Ordering | Cannot be inferred from one interaction | Partition and consumer processing | Queue/consumer/concurrency constraints |

If the Pact states `contentType=application/json`, that does not mean Kafka records always carry a `contentType` header or RabbitMQ message properties are always set that way. That is the responsibility of **publisher adapters and transport integration tests**.

### 7.1. Event Identity and Kafka Key

`order.orderId` in the payload and Kafka record key `ORD-42` may need to match so events for one order go to the same partition (given consistent partitioner and config). A Pact message payload test only checks `orderId` inside JSON; **it does not prove the Kafka key is right**.

Write adapter tests verifying the publisher calls `KafkaTemplate` with the chosen key, and broker integration tests assessing partitioning/consumption as required. If the payload-to-key relationship is a cross-application contract, document that policy explicitly and guard it with suitable tests, rather than assuming Pact infers it.

## 8. Kafka: Testing What Lies Outside the Payload Contract

Kafka is a distributed log organized by topics and partitions. With an identical valid payload, the flow can still fail because:

- The producer sends to `orders.audit.v1` instead of `orders.events.v1`.
- The consumer uses the wrong group ID or is not assigned expected partitions.
- A null key leaves events for the same order unpartitioned as designed.
- The producer uses `StringSerializer` instead of `ByteArraySerializer` or an Avro serializer.
- The consumer auto-commits offsets before DB updates succeed.
- Retries/redeliveries cause billing to create two records due to missing idempotency.
- ACLs/topic retention/configurations do not match the environment.

Pact message verification does not automatically start a Kafka broker, run group coordinators, or prove any of these scenarios.

### 8.1. An Illustrative Publisher Adapter

```java
@Component
class KafkaOrderEventPublisher {
    private final KafkaTemplate<String, byte[]> kafka;
    private final OrderEventEncoder encoder;
    private final String topic;

    KafkaOrderEventPublisher(
            KafkaTemplate<String, byte[]> kafka,
            OrderEventEncoder encoder,
            @Value("${events.order-created.topic}")
            String topic) {
        this.kafka = kafka;
        this.encoder = encoder;
        this.topic = topic;
    }

    CompletableFuture<SendResult<String, byte[]>> publish(
            OrderCreated event) throws JsonProcessingException {

        byte[] payload = encoder.encode(event);

        return kafka.send(
            topic,
            event.order().orderId(),
            payload
        );
    }
}
```

`KafkaTemplate`, serializer settings, and send return types depend on Spring Kafka version. The example shows how **payload encoder** can be tested by Pact provider verification, while `topic`, record key, and delivery belong to the Kafka adapter.

Do not assume `publish(...)` was called or the `KafkaTemplate` future succeeded just because Pact tests are green. Test send behavior, error handling, and retries at another layer.

### 8.2. What Must a Kafka Integration Test Do?

A separate Kafka integration test (e.g., Testcontainers or an isolated test broker) can:

1. Start Kafka and create topic `orders.events.v1` for testing.
2. Start real producer/consumer adapters with exact serializers.
3. Publish events via the application service or production publisher.
4. Read records from the topic and assert topic, record key, headers, and bytes/decoding.
5. Let `@KafkaListener` process them, then assert the billing DB updated.
6. Send the same `eventId` twice and test deduplication when required.
7. For transient failures, verify retries/offset commits/error handlers per policy.

Do not just assert that `send` returned a future: that does not prove the consumer receives/deserializes/commits properly. And do not just send JSON directly via `KafkaTemplate` in the test if the goal is verifying **the production publisher picks destination/key**.

### 8.3. Containers Do Not Replace Production Clusters

A Testcontainers Kafka broker tests real integration paths yet does not replicate every multi-broker config, replication setting, ACL, failover, or production throughput characteristic. Those requirements need staging/environment tests or appropriate chaos/resilience tests.

## 9. RabbitMQ: Testing Exchanges, Routing Keys, Bindings, and Acks

RabbitMQ typically follows this flow:

```mermaid
flowchart LR
    P[Publisher] -->|exchange + routing key| E[Exchange]
    E -->|binding| Q[Queue]
    Q --> L[Listener]
    L --> H[Application handler]
    Q -.->|reject / TTL / dead-letter policy| DLQ[Dead-letter queue]
```

The JSON payload can be completely valid yet never reach `billing-service` because:

- The exchange is misconfigured.
- The routing key does not match queue bindings.
- The queue does not exist or is not durable as required.
- The message converter sets a different content type so the listener fails to deserialize.
- The consumer acks too early or `nack(requeue=true)` triggers an error loop.
- Dead-letter exchanges/queues are undeclared or misbound.
- Publisher confirms/returns are unhandled for unroutable messages.

These bugs belong to **RabbitMQ integration/configuration**, not Pact payload mismatches.

### 9.1. Illustrative Rabbit Publisher Adapter

```java
@Component
class RabbitOrderEventPublisher {
    private final RabbitTemplate rabbit;
    private final OrderEventEncoder encoder;

    RabbitOrderEventPublisher(
            RabbitTemplate rabbit,
            OrderEventEncoder encoder) {
        this.rabbit = rabbit;
        this.encoder = encoder;
    }

    void publish(OrderCreated event)
            throws JsonProcessingException {

        byte[] bytes = encoder.encode(event);

        MessageProperties properties =
            new MessageProperties();

        properties.setContentType(
            MessageProperties.CONTENT_TYPE_JSON
        );

        Message message = new Message(
            bytes,
            properties
        );

        rabbit.send(
            "orders.events",
            "order.created",
            message
        );
    }
}
```

Here the encoder produces JSON while the Rabbit adapter decides exchange/routing key/content type. Pact provider verification can protect the bytes encoder, yet **does not prove exchange `orders.events` is declared/bound correctly**.

### 9.2. What Must a RabbitMQ Integration Test Cover?

A dedicated RabbitMQ test can:

1. Create exchanges, queues, and bindings matching the target configuration.
2. Call the production publisher rather than sending raw JSON from the test.
3. Verify messages arrive in the right queue/listener.
4. Inspect `contentType`, headers/correlation IDs, and body bytes.
5. Confirm the real listener deserializes and calls the application service.
6. Inject controlled failures to test ack/nack/requeue per policy.
7. Verify dead-letter routing when messages cannot be processed.

If the system uses **manual ack**, tests must verify when acks are sent; if using container/listener auto-ack, verify behavior through real configuration and scenarios. Never assume all RabbitMQ consumers share the same acknowledgement mode.

## 10. Connecting Pact Message Contracts to Spring Listeners Without Mixing Responsibilities

A testable architecture separates broker-receiving adapters from event-processing handlers:

```mermaid
flowchart TD
    A[KafkaListener or RabbitListener] --> B[Payload decoder]
    B --> C[OrderCreatedHandler]
    C --> D[BillingApplicationService]
    E[Pact message consumer test] -->|Bytes from Pact| B
    F[Broker integration test] -->|Real record/message| A
```

### 10.1. Simple Kafka Listener

```java
@Component
class BillingKafkaListener {
    private final OrderCreatedHandler handler;

    BillingKafkaListener(OrderCreatedHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${events.order-created.topic}",
        groupId = "${events.billing.group}"
    )
    void onEvent(ConsumerRecord<String, byte[]> record)
            throws IOException {
        handler.consume(record.value());
    }
}
```

`ConsumerFactory` configuration must use a byte-array deserializer or matching type to receive `byte[]`. The example listener omits detailed retry/error-handler/idempotency code, as those belong to Spring Kafka config and separate integration tests.

### 10.2. Simple Rabbit Listener

```java
@Component
class BillingRabbitListener {
    private final OrderCreatedHandler handler;

    BillingRabbitListener(OrderCreatedHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = "${events.order-created.queue}"
    )
    void onEvent(byte[] body) throws IOException {
        handler.consume(body);
    }
}
```

Pact consumer tests can invoke the same `handler.consume(...)` with Pact bytes, yet still remain unaware of topic/queue configs and message converters. Broker integration tests must go through the **real listener**. If the application reads metadata from Kafka headers/Rabbit properties, decoders/adapters must receive and validate that metadata; tests passing only `byte[]` cannot check metadata.

### 10.3. Do Not Duplicate Event-Processing Logic Inside Tests

A test that parses JSON and asserts `orderId` matches without calling the production handler does not prove `billing-service` handles the payload. Assert callbacks/application services are called with accurate data, and add failure-path tests for unknown schema versions.

Conversely, testing a listener with hand-written fixed payloads proves binding/deserialization, yet is **not evidence** that the producer actually emits contract-compliant payloads. That is why the two test layers complement each other.

## 11. Delivery Semantics: Retries, Ordering, Duplicates, and Idempotency

Message brokers generally aim for reliable delivery, yet **a message can be redelivered** depending on broker/configuration and failure scenarios.

| Concern | Does Pact payload contract check this? | Required testing |
|---|---|---|
| `eventId` has expected format and presence | Yes, when declared | Consumer/provider Pact |
| Receiving same `eventId` twice creates only one record | Not via a standalone interaction | Handler/integration idempotency tests |
| Kafka preserves ordering within a partition | No | Kafka integration and key/partition checks |
| Global ordering across entire Kafka topic | Should not be assumed | Partition design and workflow tests |
| Rabbit message requeued after error | No | Listener/broker integration |
| Consumer offset committed after success | No | Kafka integration/error-handler tests |
| Rabbit DLQ receives poison messages | No | Rabbit integration with DLX bindings |
| Publisher retries cause duplicate publishes | No | Integration/resilience + dedup policy |
| Broker disconnect and reconnect | No | Resilience/staging tests |

### 11.1. Idempotency Is Business Logic, Not Just a Field

`eventId` in the payload provides a basis for deduplication, yet Pact only verifies the field is present and well-formatted. To prove idempotency, tests can:

1. Send the same event twice through the consumer handler.
2. Verify only one billing record is created.
3. Retry across restarts/transaction boundaries if required by the system.
4. Ensure dedup markers and business writes sit at the right transaction level.

You cannot infer "exactly-once business effect" just because a Kafka producer enables idempotence or a Pact contains `eventId`.

### 11.2. Ordering Depends on Partition Keys and Concurrency

Kafka guarantees record order **within each partition** by offset, yet concurrent consumer processing, key distribution, and error retries can make *business effect* ordering differ from expectations. RabbitMQ likewise does not guarantee business-processing order across multiple consumers/requeues by default.

If `order.created` must be processed before `order.cancelled`, test out-of-order handling logic and proper routing/partition configuration; this is not something a single message Pact proves on its own.

## 12. JSON, Avro, Protobuf, and Schema Registry Boundaries

Not all payloads are JSON text.

- **JSON:** can use Pact matching rules on parsed objects when Pact/message interactions are configured properly.
- **Avro:** bytes depend on schemas and serializers; may include a schema ID in wire format when using a schema registry.
- **Protobuf:** bytes encode tag numbers and wire types, not JSON objects by default.
- **CloudEvents:** may have standard envelopes and transport bindings; distinguish event `data` from envelopes/headers.

**Pact does not automatically convert Avro/Protobuf to JSON and verify the entire serialization protocol.** If consumers truly receive binary bytes, test with production serdes, schema registry compatibility, and decoded message shapes; do not declare a JSON Pact and assume real binary Kafka bytes are guaranteed readable.

### 12.1. Schema Registry Solves a Different Problem from Pact Broker

| Tool | What does it manage? | Does not guarantee on its own |
|---|---|---|
| Pact Broker | Pacts across consumer/provider versions and verification results | Kafka topics/queues, acks, record keys, schema registry enforcement |
| Kafka schema registry | Schemas, schema IDs, compatibility rules per format/policy | Consumer business logic understands field meanings, routing/delivery |
| Pact message tests | Contents and metadata expected by consumers/providers | Broker wiring and resilience |
| Kafka/Rabbit integration tests | Transport configuration and behavior within test scope | All application version pairs are compatible |

An Avro schema can remain structurally compatible while changing `amount` meaning from VND to cents without changing type. Pact likewise will not catch unit changes unless the contract describes/checks semantics. **Structural compatibility and business compatibility are two distinct matters.**

## 13. Versioning and Breaking Changes in Messages

Asynchronous events often have **multiple consumer versions running simultaneously**. Producers cannot assume all consumers upgrade in lockstep.

Example V1 event:

```json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "order": {
    "orderId": "ORD-42",
    "total": {
      "amount": 250000,
      "currency": "VND"
    }
  }
}
```

Provider plans to replace with:

```json
{
  "eventType": "order.created",
  "schemaVersion": 2,
  "order": {
    "id": "ORD-42",
    "totalInMinorUnits": 250000
  }
}
```

This can be a **breaking change** because:

- `order.orderId` was renamed to `order.id`.
- `total.amount` and `currency` disappeared.
- `totalInMinorUnits` has unclear meaning if currency/units are unspecified.
- Consumer V1 may not handle `schemaVersion=2`.

Transition approaches can include:

1. Retaining V1 fields during transition and only adding new fields.
2. Emitting two clearly identified event types/versions so consumers migrate gradually.
3. Including schema version in events and having consumers handle supported versions.
4. Verifying Pacts of **consumer versions still supported** before releasing the producer.
5. Testing routing/topics/queues aligned with rollout policy; Pact does not check destinations automatically.

### 13.1. New Fields Are Not Always Harmless

Even when Pact response/message matching allows extra fields, a consumer using Jackson with strict unknown-fields handling or schema decoders rejecting evolution can still fail. Test consumers decoding payloads with new fields, and check schema compatibility when using Avro/Protobuf.

Adding sensitive fields can also create security risks even if consumers do not read them. Pact is not a data-leakage detector for fields outside the contract. Add data-policy checks on the producer side.

### 13.2. Pact Specification Version Differs from Application Event schemaVersion

`schemaVersion: 1` inside the payload is your system's **business event version**. It differs from Pact specification V3/V4 and from `order-service`/`billing-service` artifact versions. Do not conflate these version axes.

## 14. Failure Triage: Payload Mismatch or Transport Error?

When an event is not processed, ask **whether the failure happened before or after bytes reached the consumer**.

| Symptom | First suspect | Check/diagnosis |
|---|---|---|
| Pact provider verification reports missing `order.orderId` | Producer serializer / DTO / matching rule | Provider Pact verification |
| Pact consumer test fails deserializing `schemaVersion=2` | Consumer decoder lacks support | Consumer Pact + decoder test |
| Pact tests green, no record on Kafka | Publisher never called or wrong topic/config | Kafka publisher integration |
| Record on topic yet listener silent | Group, assignment, ACLs, deserializer | Kafka integration/logs |
| Kafka listener receives yet DB unchanged | Handler exception, transaction, offset/retry | Handler + Kafka integration |
| Rabbit publish green yet queue empty | Exchange/routing key/binding, confirms | Rabbit integration |
| Rabbit message loops infinitely | Nack/requeue/error-handler policy | Rabbit listener/queue test |
| Message lands in DLQ | Parse error, validation, or business failure | DLQ payload/headers + handler logs |
| Event has right JSON yet wrong amount unit | Insufficient semantic contract | Domain validation + contract rules |
| Missing verification result on Pact Broker | Wrong result publish/versions/selectors | CI metadata/pipeline |

### 14.1. Do Not "Fix" a Pact to Cure the Wrong Topic

If the producer publishes to `orders.audit` instead of `orders.events`, changing expected `eventType` or deleting the `orderId` matcher will not make the consumer receive data. Fix the publisher destination and test broker integration.

Conversely, if the broker delivers messages to the right queue yet the consumer cannot parse `amount` because the producer switched number to string, increasing timeouts or retries can create a **poison message loop**. Fix the schema/payload contract compatibly and define clear error handling.

### 14.2. Retry Errors Must Be Classified

A permanent deserialization error usually cannot be resolved by infinite retries. Transient downstream errors may warrant retries. Kafka/Rabbit workflows must distinguish retryable from non-retryable failures, bound retries, apply backoff, and specify where failed messages go.

Pact payload tests can catch schema mismatches before deployment, yet **do not prove DLQ policies work**.

## 15. Isolating Data and Brokers Across Test Types

A key goal of contract tests is **repeatability and speed**. Do not force every consumer/provider Pact test onto a shared staging Kafka or RabbitMQ cluster.

### 15.1. Test Data for Message Pacts

- Consumer side: use sample payloads generated by Pact, no broker needed.
- Provider side: fixtures create deterministic domain objects/state; invoke production event factory and serializer.
- Avoid random un-matched timestamps; when testing dynamic times, use a test clock or appropriate format matcher.
- Use non-sensitive IDs/tenants like `ORD-42`, `tenant-test`.
- Never store access tokens, real customer emails, or production payment data in Pacts and logs.

### 15.2. Independent Broker Integration Tests

- Run Kafka/RabbitMQ via containers or dedicated test brokers.
- Create isolated topics/exchanges/queues/bindings, and clean up after tests.
- Pin serializers/deserializers and Spring configs under test.
- Use condition-based asynchronous timeouts/assertions instead of arbitrary `Thread.sleep(...)`.
- Do not depend on topics/queues created by a prior test.
- Never delete topics, queues, or data in shared environments.

### 15.3. Provider State Is Not Broker Setup

Provider state `order ORD-42 has been created` ensures the producer can build a valid payload. Whether topic `orders.events` exists, a Rabbit exchange is bound, or a consumer group is active is **integration test setup**, not the default responsibility of `@State` in Pact provider verification.

If a workflow intentionally publishes a real message from a provider verifier to capture payload, ensure tests cause no side effects and state the scope explicitly. Still, **starting a broker inside provider verification does not prove broker behavior** if the verifier simply inspects bytes returned from a method.

## 16. Relation to Spring Cloud Contract Messaging

Spring Cloud Contract can also define messaging contracts and generate provider-side tests/stubs depending on the integration. With Spring Cloud Stream/Message channels or your SCC version's equivalent mechanism, contracts can describe message bodies and headers to verify.

Still, distinguish:

- **Contract DSL:** expectations for message contents and metadata/headers.
- **Generated producer/provider tests:** check message generation and sending within the configured framework adapter's test scope.
- **Stub/test binder:** simulates message interactions without automatically proving a real broker.
- **Kafka/RabbitMQ integration:** checks bindings, routing, deserializers, and delivery on a real or equivalent test broker.

Do not assume SCC messaging contracts and Pact message contracts share the same DSL, default matchers, or test scope. Read documentation **for your pinned SCC and Pact JVM versions** and pick tools matching your architecture. A test using the Spring Cloud Stream test binder may still bypass a real Kafka/RabbitMQ broker.

### 16.1. When to Use Pact, When to Use Spring Cloud Contract?

Pact fits consumer-driven contracts and the Pact Broker compatibility matrix. Spring Cloud Contract can fit when teams author contracts near the provider and want generated tests/stubs tightly coupled to the Spring ecosystem. In both cases, sufficient evidence for async operations still includes **transport integration, retries/dedup, and monitoring**.

## 17. Designing CI/CD Without Conflating Test Layers

A sound pipeline separates gates with independent evidence.

```mermaid
flowchart TD
    A[Consumer commit] --> B[Pact message consumer tests]
    B --> C[Publish Pact + consumer version]
    C --> D[Pact Broker]
    E[Provider commit] --> F[Pact message provider verification]
    F -->|Publish result + provider version| D
    E --> G[Kafka / Rabbit integration tests]
    G --> H[Delivery + routing checks]
    D --> I[can-i-deploy compatibility gate]
    H --> J[Release gate]
    I --> J
    J --> K[Deploy + record application version]
```

Example CI layers:

| Layer | When it runs | Primarily catches |
|---|---|---|
| Unit: domain/serializer/handler | Every commit | JSON mapping, validation, business effects |
| Pact consumer message | Every consumer PR | Consumer can read contract payload |
| Pact provider verification | Every provider PR/build | Producer emits payloads matching supported Pacts |
| Kafka/Rabbit integration | Key PRs or official builds | Topics/exchanges/queues/keys/headers/serdes/listeners |
| Retry/idempotency/resilience | Scheduled CI or release gate | Duplicates, DLQ, restarts, recovery |
| Staging smoke/end-to-end | Before/after deployment as appropriate | Environment wiring and business observability |

Do not turn `can-i-deploy` into a promise that the Kafka cluster is healthy: it relies strictly on version/application deployment metadata and verification evidence of published contracts. Conversely, green broker-based Kafka integration tests do not prove every older consumer version can still read events when the producer changes schemas.

### 17.1. Information to Keep for Traceability

```text
Consumer application version + commit SHA
Provider application version + commit SHA
Pact interaction descriptions and specification version
Pact JVM/Spring test dependency versions
Result of consumer contract tests
Provider verification results published to Pact Broker
Serializer/schema registry versions and schema IDs when relevant
Kafka topic/key/consumer group or Rabbit exchange/routing/queue config
Broker integration test result and CI build ID
Target deployment environment and deployed versions
```

Not all of this has to live inside the Pact file. The goal is being able to answer, when an error occurs, **which contract was verified, on which versions, and which transport configuration was tested**.

## 18. Common Mistakes and How to Fix Them

**Testing payloads only by comparing hand-written JSON strings.** That test may invoke neither the production decoder nor serializer. Test with Pact-supplied bytes and the real provider encoder.

**Using green Pact results to conclude Kafka/RabbitMQ are integrated.** Pact does not create/use topics, queues, and acks by default. Add integration tests through a real/test broker.

**Adding Kafka topic to Pact metadata and assuming routing is verified.** A matched metadata value does not prove the publisher used that value when calling `KafkaTemplate`. Test the publisher adapter.

**Creating messages directly in broker tests, bypassing the production publisher.** Tests may verify the listener without knowing whether `order-service` chooses the right destination/key. Maintain a dedicated publisher-path test.

**Mocking the business handler in every test.** Listeners may receive valid bytes without proving billing updates are idempotent. Keep handlers real in appropriate business/integration tests.

**Setting infinite Kafka retries to cure JSON parse errors.** Schema errors do not vanish on retry; implement DLQ/error classification and schema compatibility.

**Conflating `schemaVersion` with Pact specification version.** These are independent version axes; changing Pact does not make the producer support a new event schema.

**Treating Kafka's exactly-once settings as exactly-once business effects.** Effects on DB/downstream systems require tested transactions/idempotency.

**Locking specific timestamps/eventIds even though they are generated dynamically.** Use format-appropriate matchers while keeping business invariants exact.

**Skipping checks on still-running consumers when changing payloads.** Publish/verify Pacts for supported versions before deploying producers and update rollout plans.

## 19. Practical Exercise: One Event, Three Tests

A `shipment-service` emits an event:

```json
{
  "eventType": "shipment.dispatched",
  "schemaVersion": 2,
  "eventId": "evt-881",
  "shipment": {
    "shipmentId": "SHIP-42",
    "orderId": "ORD-42",
    "carrier": "VNPOST",
    "dispatchedAt": "2026-12-12T03:00:00Z"
  }
}
```

`notification-service` receives the event and sends a confirmation email. Expected production setup:

- Kafka topic: `shipments.events.v2`.
- Record key: `SHIP-42`.
- Consumer group: `notifications`.
- Events may be redelivered; notification must never send duplicate emails.
- Events missing `shipment.orderId` must be rejected or routed to the defined error path.

Design **three non-overlapping tests**:

1. **Pact consumer message test:** declare fields notification-service needs and invoke the production decoder/handler with Pact payloads. Verify the application service receives the right shipment/order.
2. **Pact provider verification:** use state to prepare a shipment and the production encoder to generate payloads verifying the contract; never write a fixed JSON response on behalf of the producer.
3. **Kafka integration:** call the production publisher, assert topic/key/headers and consumer group receipt via a test broker; send duplicate `eventId` to test idempotency and exercise invalid-schema handling.

Self-assessment questions:

- If the topic changes to `shipments.audit`, which test must fail?
- If `orderId` is renamed to `id`, which test should detect the mismatch before deployment?
- If `@KafkaListener` fails to subscribe due to ACLs, will Pact see it?
- If the event remains valid JSON yet `schemaVersion` bumps from 2 to 3, what should the consumer do?
- If the producer emits the right payload without a record key, what happens to ordering?
- If consumer retries send two emails, why is a standalone Pact test insufficient?
- If using RabbitMQ instead of Kafka, which test should verify exchange, routing key, queue, and acks?
- If the publisher uses Avro, can schema registry compatibility completely replace Pact business matching?

**Solution direction:** topic changes must be caught by Kafka integration; payload field renames must be caught by Pact provider verification and/or consumer decoder tests; ACLs/routing/acks belong to broker integration; idempotency requires handler/integration tests; schema registry checks structural schema compatibility without replacing all business constraints.

## 20. Checklist Before Considering a Message Flow Tested

- [ ] Identified who is producer/provider and who is consumer of the message.
- [ ] Have a message Pact describing **contents the consumer actually reads**.
- [ ] Distinguished contract metadata from Kafka/Rabbit transport headers/properties.
- [ ] Consumer Pact tests invoke the production decoder/handler, not just compare two JSON strings.
- [ ] Provider verification uses the production event factory/serializer, not hardcoded JSON.
- [ ] Verified matching rules for nested fields, types, timestamps, `schemaVersion`, and business values.
- [ ] Selected the right Pact JVM/specification version for asynchronous messages.
- [ ] Have integration tests proving the producer publishes to the right Kafka topic/key or Rabbit exchange/routing.
- [ ] Have integration tests proving listeners receive and decode bytes via the broker.
- [ ] Tested retries, offsets/acks, duplicates, ordering, and DLQ when required by the system.
- [ ] Distinguished schema/payload errors from network/routing/delivery errors.
- [ ] If using Avro/Protobuf, verified serdes and schema compatibility outside Pact.
- [ ] Never stored secrets or sensitive production data in Pacts, logs, or fixtures.
- [ ] Broker tests use isolated environments independent of prior test state.
- [ ] Pact Broker has consumer/provider versions and verification results tied to exact builds.
- [ ] CI/CD does not substitute Pact compatibility gates for Kafka/RabbitMQ integration gates.
- [ ] When changing event schemas, accounted for still-running consumer versions and rollout plans.
- [ ] Documented each test's scope clearly to avoid overclaiming reliability.

**Payload contracts answer "Do two applications understand the same message?". Kafka or RabbitMQ testing answers "Is the message transported and processed by the designed mechanics?".** Both are essential in asynchronous systems. Combining Pact consumer/provider verification with serializer tests, broker integration, idempotency/retry checks, and version management in CI/CD creates solid evidence against integration-breaking changes.
