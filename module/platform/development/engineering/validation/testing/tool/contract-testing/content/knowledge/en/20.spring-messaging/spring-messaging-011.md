# Combining Contract Testing and Transport Testing with Testcontainers

In Java/Spring systems using Kafka or RabbitMQ, a message can match its schema and still fail to reach the consumer. Conversely, a broker can deliver a message to the right topic or queue while its payload or metadata is no longer compatible with the consumer. Messaging testing must therefore protect two distinct questions:

- **Contract testing:** do the producer and consumer agree on the structure, metadata, and meaning of the message?
- **Transport integration testing:** does the application genuinely publish, route, consume, acknowledge, and process messages through the broker as configured?

Testcontainers spins up real brokers in containers for tests rather than relying only on mocks of `KafkaTemplate`, `RabbitTemplate`, or listeners. Combined with Pact message contracts or Spring Cloud Contract messaging contracts, teams verify both message compatibility and transport paths. These two layers complement each other: contracts do not prove brokers are configured properly; broker tests do not automatically prove all consumers interpret payloads under a shared contract.

This lesson belongs to the **Spring Messaging** chapter of the hands-on Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. It covers test layering, designing Testcontainers test suites, Kafka examples with Spring Boot, testing payloads/headers/keys, acknowledgements and retries, combining with provider/consumer message verification, data isolation, and CI integration. Version/API examples must be adapted to the Spring Boot, Spring Kafka, Testcontainers, and broker images pinned in your project.

## 1. Two Test Layers Answer Two Different Questions

Suppose `orders-api` emits an `OrderCreated` event to Kafka topic `orders.created`; `billing-service` consumes the event to create a receivable.

A message might look like:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ord-100",
  "customerId": "cust-123",
  "amountMinor": 12500,
  "currency": "VND"
}
```

Metadata might contain:
- Kafka key: `ord-100`.
- Header `event-type`: `OrderCreated`.
- Header `schema-version`: `1`.
- Header `content-type`: `application/json`.
- Correlation/trace ID to link processing.

**Contract tests** check that producers build messages consumers can read: required fields, data types, formats, metadata, and semantics consumers depend on. With Pact message testing, consumers define message expectations and provider verification checks real producer messages. With Spring Cloud Contract messaging, contracts can generate provider tests/stubs matching your project's messaging setup.

**Transport tests with Testcontainers** check that messages traverse a real broker: whether the app publishes to the right topic/exchange, preserves keys/headers, serializes valid bytes, receives and ACKs properly on the consumer, and operates retries/DLQs properly.

| Layer | Real components | Components that can be simulated | Evidence |
|---|---|---|---|
| Consumer message contract | Consumer code/expectations | Message delivery | Consumer understands messages per contract |
| Provider verification | Producer code building messages | Message trigger or harness | Producer emits contract-compliant messages |
| Transport integration | Broker container and Spring app | Out-of-scope external dependencies | Routing, serialization, ack/retry across broker |
| Multi-service end-to-end | Multiple apps and broker | Containers for dependencies | Integrated business flows in test environment |

Never call a JSON-only check a transport test. Likewise, never call sending a message through a Kafka container contract verification unless consumer expectations/schemas/contracts are actually verified.

## 2. Combined Testing Architecture

A pipeline can split into three steps:

1. Consumers and providers verify message contracts with Pact or SCC.
2. Producer/consumer integration tests start broker containers to verify transport.
3. CI stores outcomes and publishes verification evidence tied only to the tested contracts/builds.

```mermaid
flowchart TD
    C["Consumer message contract"] --> PC["Consumer contract test"]
    P["Provider message implementation"] --> PV["Provider message verification"]
    PC --> E["Contract evidence"]
    PV --> E
    E --> B["Versioned contract / Broker or CI records"]
    K["Testcontainers broker"] --> T["Transport integration test"]
    P --> T
    C --> T
    T --> R["Routing / serialization / ack / retry assertions"]
    E --> G["CI verification gate"]
    R --> G
```

Broker containers are ephemeral test infrastructure. They do not replace Pact Broker. Pact Broker stores Pact contracts and verification/deployment records; Kafka/RabbitMQ containers are message brokers used by applications to exchange events during tests.

### 2.1. Why Not Use Only Embedded Brokers or Mocks?

Mocking `KafkaTemplate` verifies the service called `send()` with the expected topic/key/payload, yet does not verify:
- The broker accepts the connection and protocol.
- Real serialization/deserialization.
- Topics/partitions/queues/exchanges exist.
- Headers propagate through client and broker.
- Consumer groups, offsets, and acknowledgements.
- Retries, redeliveries, or dead-letter routing.

Embedded brokers can help for certain quick tests, yet can differ in version, configuration, and lifecycle from real brokers. Testcontainers lets you pin exact broker images/versions and exercise the exact client/protocol your app uses. It remains a test environment and does not replicate every feature of cloud-managed Kafka/RabbitMQ services.

## 3. Picking the Right Broker Container

Match the production broker type and protocol.

| Production transport | Suitable test container | What to check |
|---|---|---|
| Apache Kafka | Kafka Testcontainers module | Kafka protocol, topics, partitions, groups, offsets |
| Confluent Kafka | Compatible container image/variant | Broker/client versions and settings |
| RabbitMQ | RabbitMQ container | Exchanges, queues, bindings, routing keys, acks |
| ActiveMQ Artemis | Artemis container if used | Addresses/queues, JMS semantics, redelivery |
| Pulsar | Pulsar Testcontainers support if used | Topics, subscriptions, acks, and schemas |

Never use a Kafka container to conclude RabbitMQ routing works. Every broker carries its own semantics.

### 3.1. Pinning Image and Dependency Versions

In Gradle, illustrative dependencies might include:

```groovy
dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.kafka:spring-kafka-test"

    testImplementation "org.testcontainers:junit-jupiter:<testcontainers-version>"
    testImplementation "org.testcontainers:kafka:<testcontainers-version>"
}
```

Module/package names and versions must match your active Testcontainers release. Align Testcontainers modules via BOM if your project uses one. Never use the `latest` image tag in CI because broker version shifts make tests non-reproducible.

### 3.2. Docker Is a Prerequisite

Testcontainers requires a Docker-compatible runtime accessible from the test process. CI runners must allow starting containers and pulling images with adequate CPU, memory, and networking. If Docker is unavailable, tests must fail or skip under an explicit policy—never silently fall back to mocks and record a transport verification PASS.

## 4. Starting Kafka with Testcontainers

The example below uses the Kafka Testcontainers module with `org.testcontainers.kafka.KafkaContainer`. Package/class names and images must match your pinned Testcontainers version; older projects may use different classes/packages.

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderEventTransportTest {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
```

This is an illustrative skeleton for Spring Boot / Spring Kafka. Image tags must match your Testcontainers version and runner architecture. When using Confluent or another broker image, use the matching container class/compatibility setup.

Static `@Container` shares the container across the class lifecycle via the JUnit 5 extension. `@DynamicPropertySource` injects the container's dynamic bootstrap server into the Spring context. Never hardcode `localhost:9092`: Testcontainers maps brokers to random host ports.

### 4.1. Why Use the Container-Provided Bootstrap Server?

A containerized broker exposes an arbitrary host port. Tests must call `getBootstrapServers()` to retrieve the Testcontainers-configured endpoint. If the Spring app still points to `localhost:9092`, tests may accidentally hit a broker running locally on a developer machine or fail in CI.

### 4.2. Container Lifecycles and the Spring Context

When Spring caches application contexts across multiple test classes, ensure the container stays alive as long as the context uses its bootstrap address. Do not shut down the container prematurely while Spring listeners are still polling. Follow a consistent lifecycle pattern:
- Static container on the test class when scoped to one class.
- Suitable singleton base test/container when multiple classes share a context.
- Testcontainers-managed lifecycles instead of asynchronous manual start/stop.
- Avoid static mutable bootstrap properties overwritten during parallel runs.

## 5. Configuring Spring Producer and Consumer

A simple producer using `KafkaTemplate`:

```java
public record OrderCreated(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long amountMinor,
    String currency
) {}

@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event) {
        return kafkaTemplate.send(
            "orders.created",
            event.orderId(),
            event
        );
    }
}
```

The example depends on Spring Kafka version since `KafkaTemplate.send()` changed its return type across versions. If your project uses an API returning `ListenableFuture`, adjust the future type accordingly. The point is waiting on the send result in tests to confirm the producer client received a broker acknowledgement rather than calling `send()` and exiting immediately.

Consumer:

```java
@Component
public class BillingOrderListener {

    @KafkaListener(
        topics = "orders.created",
        groupId = "billing-service"
    )
    public void onOrderCreated(OrderCreated event) {
        // Validate and process the event.
    }
}
```

To test the listener, inject an application service or a test observer capturing processed events. Avoid testing private methods directly; tests should traverse the real listener container and broker container when transport integration is the goal.

### 5.1. Serializers and Deserializers Are Part of the Test

Spring Kafka can use JSON serializers/deserializers, String serializers, or schema-based serialization. If production configures JSON, tests must use the same serializer and type mappings. Sending a raw String and asserting the consumer received an object does not prove production `JsonSerializer` settings work.

Verify:
- Key serializer/deserializer.
- Value serializer/deserializer.
- Trusted packages / type mappings if using JSON deserializers.
- Content type / type headers if emitted by the framework.
- Schema registry configuration if using Avro/Protobuf/JSON Schema.
- Error handling on deserialization failures.

## 6. Creating Topics and Isolating Test Data

Some brokers enable auto topic creation; do not rely on it if production requires explicit topic provisioning. You can create topics via the Kafka Admin API during test setup:

```java
Map<String, Object> adminConfig = Map.of(
    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
    kafka.getBootstrapServers()
);

try (AdminClient admin = AdminClient.create(adminConfig)) {
    NewTopic topic = new NewTopic("orders.created", 1, (short) 1);
    admin.createTopics(List.of(topic))
         .all()
         .get(10, TimeUnit.SECONDS);
}
```

This example suits simple test brokers with one partition and replication factor 1. Production configurations differ; if behavior depends on partition count or replication, create matching test topologies.

Data isolation:
- Use per-suite or namespaced topics.
- Use unique consumer group IDs per test.
- Use unique event IDs.
- Set `auto.offset.reset=earliest` when tests must read from the start of a topic.
- Never reuse offsets/groups from earlier tests.
- Clean up topics/containers after suites per lifecycle.
- Never assume one consumer `poll` drains every record.

### 6.1. Do Not Assert Fixed Partitions Unnecessarily

Partition assignment can vary with partition counts, key partitioners, and broker settings. If the contract only requires key `orderId`, assert the key. Assert specific partition numbers only when partition placement is an explicit consumer design requirement.

## 7. A Minimal Transport Test Through Kafka

Example test publishing via the application publisher and reading records from the broker via a Kafka consumer. It exercises serialization and metadata rather than mocking method calls.

```java
@Test
void publishesOrderCreatedToKafka() throws Exception {
    Properties props = new Properties();
    props.put(
        ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        kafka.getBootstrapServers()
    );
    props.put(ConsumerConfig.GROUP_ID_CONFIG, "transport-test-" + UUID.randomUUID());
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
    props.put(
        ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class
    );
    props.put(
        ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class
    );

    try (KafkaConsumer<String, String> consumer =
             new KafkaConsumer<>(props)) {
        consumer.subscribe(List.of("orders.created"));

        long assignmentDeadline =
            System.nanoTime() + Duration.ofSeconds(10).toNanos();

        while (consumer.assignment().isEmpty()
                && System.nanoTime() < assignmentDeadline) {
            consumer.poll(Duration.ofMillis(100));
        }

        assertFalse(consumer.assignment().isEmpty());

        OrderCreated event = new OrderCreated(
            "evt-1001",
            "OrderCreated",
            1,
            "ord-100",
            "cust-123",
            12500L,
            "VND"
        );

        publisher.publish(event).get(10, TimeUnit.SECONDS);

        ConsumerRecord<String, String> received = null;
        long receiveDeadline =
            System.nanoTime() + Duration.ofSeconds(10).toNanos();

        while (received == null
                && System.nanoTime() < receiveDeadline) {
            ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(200));

            for (ConsumerRecord<String, String> record : records) {
                if ("evt-1001".equals(readEventId(record.value()))) {
                    received = record;
                    break;
                }
            }
        }

        assertNotNull(received);
        assertEquals("ord-100", received.key());
        assertEquals("orders.created", received.topic());
        assertEquals("OrderCreated", readHeader(received, "event-type"));
        assertEquals(1, Integer.parseInt(
            readHeader(received, "schema-version")
        ));
    }
}
```

This is a skeleton needing `readEventId`/`readHeader` helpers, topic setup, publisher bean, and matching JSON serializer. Consumer polling must stay on the thread owning `KafkaConsumer`. Awaiting partition assignment before publishing avoids races when the consumer group has not subscribed yet. In production tests, you can use Awaitility or bounded-poll helpers to cut boilerplate, always keeping timeouts finite.

### 7.1. What the Test Above Proves

If it passes, it demonstrates:
- The Spring publisher connected using the container's bootstrap address.
- The Kafka client sent the record and received a send result.
- The record appeared on the expected topic.
- Keys and headers traversed the broker.
- The value is readable as a serialized JSON string.

It **does not yet prove** `BillingOrderListener` deserialized and processed the message properly, because the consumer here is a separate test `KafkaConsumer`. To verify the consumer path, add a test sending a record through the broker and verifying the real listener processes it.

## 8. Testing the Real Spring Listener

You can inject a test observer/sink to confirm the listener handled the message:

```java
@Component
public class OrderEventProbe {

    private final BlockingQueue<OrderCreated> received =
        new LinkedBlockingQueue<>();

    public void record(OrderCreated event) {
        received.add(event);
    }

    public OrderCreated await(Duration timeout)
            throws InterruptedException {
        return received.poll(
            timeout.toMillis(),
            TimeUnit.MILLISECONDS
        );
    }
}
```

The listener invokes the application service and the probe in a test profile or test observer:

```java
@KafkaListener(
    topics = "orders.created",
    groupId = "billing-transport-test"
)
public void onOrderCreated(OrderCreated event) {
    billingService.handle(event);
    probe.record(event);
}
```

This illustrates the structure. In production code, avoid bundling test-only observers into application artifacts; use spies, test configuration beans, or assert side effects on repositories/outbound ports. What matters is exercising the real listener container, serializer/deserializer, and broker container.

### 8.1. Await Asynchrony with Timeouts, Not Fixed Sleeps

Never use `Thread.sleep(5000)` for synchronization. It slows suites down and still fails to guarantee processing finished. Use bounded queue polls, Awaitility, or finite eventually conditions. On timeout, include topic, group ID, event ID, and consumer state in failure messages.

### 8.2. Verify the Exact Event, Not Just "Any Event"

Topics may retain records from earlier tests or retries. Use unique event IDs and filter for the exact ID. Separate consumer groups reduce offset interference, while separate topics/containers isolate parallel runs completely.

## 9. Contract Tests for Messages: Payload and Metadata

Transport tests need a contract assertion layer. Two common paths in this module:

- **Pact message contracts:** consumers define needed message contents and metadata; provider message verification invokes the message producer to check actual payloads.
- **Spring Cloud Contract messaging:** DSL describes inbound/outbound messages and generates verification/stubs per the project's messaging setup.

Never assert merely that JSON parses. Contracts must express what consumers truly rely on.

Example expectation:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ord-100",
  "customerId": "cust-123",
  "amountMinor": 12500,
  "currency": "VND"
}
```

Metadata contracts might include:
- `event-type` is `OrderCreated`.
- `schema-version` is `1`.
- `content-type` is `application/json`.
- Correlation ID follows a defined format, without requiring an exact random value.
- Key is `orderId` if consumers depend on per-order ordering.

### 9.1. Checking Meaningful Fields

| Field | What to protect | Why |
|---|---|---|
| `eventId` | String/UUID format | Deduplication and tracing |
| `eventType` | Exact discriminator or allowed set | Handler selection |
| `schemaVersion` | Version semantics | Deserializer/compatibility selection |
| `orderId` | Required, stable format | Aggregate correlation |
| `amountMinor` | Integer in minor currency units | Prevent semantic unit shifts |
| `currency` | Valid currency code | Amount interpretation |
| Metadata `content-type` | JSON/Avro/Protobuf per system | Decoder format selection |
| Kafka key | Order ID if ordering needed | Partitioning/ordering |

If a provider renames `amountMinor` or shifts to `amountMajor` while staying a JSON number, type-only matching would pass while consumers miscalculate amounts. Contracts and semantic tests must protect units and meaning.

## 10. Pact Message Verification and Broker Transport Tests Do Not Replace Each Other

Pact message testing generally has two parts:
- Consumer message tests specify needed content/metadata and generate Pact message contracts.
- Provider message verification calls the message producer to verify actual payload compatibility.

Testcontainers adds a layer:
- Provider event publisher emits messages through a broker container.
- Consumer listener receives messages through the broker.
- Tests verify broker-level headers/keys/topics/acks/retries.
- Captured payloads can be checked against Pact contracts.

Pact provider verification does not have to run through a Kafka broker to prove payload contracts. When the contract concern is payload, direct message verification may suffice. When concerns include topics, keys, headers, or routing outside Pact's model or requiring proof, add transport assertions.

### 10.1. Spring Cloud Contract Messaging

SCC messaging contracts describe sent/received messages and generate tests/stubs per the app's messaging integration (Spring Integration, Stream/binders, or triggers). Testcontainers can supply brokers for dedicated integration tests or for generated tests if base classes/test harnesses are wired to broker containers.

Never assume SCC launches Kafka automatically just because message contracts exist. Configure test bases, channels/binders, topics, and provider states. Inspect generated tests to verify whether messages trigger via stub mechanisms or real brokers.

## 11. Combining Contract Assertions with Kafka Records

You can build reusable contract-checking helpers inside transport tests:

```java
void assertOrderCreatedContract(
        JsonNode payload,
        Headers headers,
        String key) {

    assertEquals("evt-1001", payload.path("eventId").asText());
    assertEquals("OrderCreated", payload.path("eventType").asText());
    assertEquals(1, payload.path("schemaVersion").asInt());
    assertEquals("ord-100", payload.path("orderId").asText());
    assertEquals(12500L, payload.path("amountMinor").asLong());
    assertEquals("VND", payload.path("currency").asText());

    assertEquals("ord-100", key);
    assertEquals(
        "OrderCreated",
        new String(
            headers.lastHeader("event-type").value(),
            StandardCharsets.UTF_8
        )
    );
}
```

This helper illustrates assertions inside an integration test. To avoid maintaining two drifting contract sources, drive expectations/schemas/matchers from contract artifacts or shared test utilities derived from contracts instead of maintaining unsynchronized JSON and assertion copies. With Pact/SCC, provider verification must run against the same contract source; transport tests supplement with broker-specific assertions like topics, keys, and headers.

### 11.1. Contract Versions in Message Envelopes

When envelopes carry `schemaVersion`, do not just check it equals `1`. Define compatibility policies:
- Can current consumers read that version?
- Can producers emit new versions while older consumers are still live?
- Are new fields optional/defaulted?
- Are field renames/removals breaking?
- Is migration or dual-publishing needed?

Schema registry compatibility, when used, is a separate control layer. A Testcontainers broker does not replace a schema registry or its compatibility rules.

## 12. Checking Metadata, Keys, and Routing

A record with the right payload and wrong key can break ordering or partition balance. An event on the right topic missing a header can prevent consumers from picking the right handler.

Valuable transport assertions include:

| Property | When tests should verify |
|---|---|
| Topic | Topic is a public integration contract or consumers subscribe statically |
| Key | Ordering/dedup/partitioning depends on key |
| Headers | Consumers pick handlers/schemas/correlation via metadata |
| Partition | Only when specific partition placement is an explicit requirement |
| Timestamp | When event-time semantics belong to the contract |
| Content type | Consumer decoder depends on it |
| Correlation ID | Workflow tracing or request/event causality |
| Schema version | Consumer dispatches/deserializes by version |

Never assert fixed partition numbers unless cluster topology guarantees them. Never assert millisecond-exact timestamps generated by runtime clocks; assert bounds or invariants.

## 13. Acknowledgements, Retries, and Dead-Letter Queues

Contract testing centers on message content/metadata; transport tests can verify delivery mechanics.

### 13.1. Acknowledgements

In Kafka, consumer offset commits track consumer group progress; in RabbitMQ, acknowledgements confirm message processing. Their semantics differ. Tests must establish:
- Does ack/commit happen after business processing succeeds or before?
- When handlers throw exceptions, are records redelivered?
- Can duplicate processing happen?
- Are handlers idempotent?

Do not merely assert a listener method was called. Observe side effects or offset/redelivery behavior per configuration.

### 13.2. Retries

Retry tests need controlled failures:
- Consumer handler throws an exception on the first attempt.
- Subsequent attempts succeed or keep failing per scenario.
- Verify delivery/retry counts and intervals per policy.
- Ensure tests carry timeouts and never hang.

Never use fixed sleeps to time retries. Poll state with bounded waits and use clocks/test hooks if exact backoff verification is needed.

### 13.3. Dead-Letter Topics/Queues

Once messages exceed retry policies, they may route to DLT/DLQ. Testcontainers can verify:
- Messages arrive at the right dead-letter destination.
- Original payloads and critical headers stay intact or receive expected additions.
- Error metadata is traceable.
- Main consumers do not loop endlessly.
- DLQ consumers/operations can read the messages.

Never assume all brokers share dead-letter semantics. Kafka DLTs are usually topics published by application/error handlers; RabbitMQ DLX/DLQs use exchange/queue bindings and broker policies. Write tests matching the system's real mechanism.

## 14. Serialization/Deserialization and Schema Evolution

A message contract can look valid on the object model yet break on the wire due to serializer configuration.

Example Java record:

```java
public record OrderCreated(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long amountMinor,
    String currency
) {}
```

The object may store `amountMinor` as a `long`, while a JSON serializer alters naming strategy, drops nulls, or adds type headers. Transport tests should read actual bytes off the broker and inspect the exact representation consumers receive.

### 14.1. Consumer Deserialization Tests

Send raw bytes/payloads to the topic using the application's real consumer listener container/deserializer. Verify:
- Valid payloads deserialize.
- Unknown optional fields follow policy.
- Missing required fields reject or enter error handling.
- Unsupported schema versions are handled safely.
- Poison messages do not cause infinite retry loops.

### 14.2. Schema Registry

If using Avro, Protobuf, or JSON Schema with a registry, a standalone broker container is not enough. Test registry/client integration or spin up a matching registry container. Verify subject naming, schema IDs, compatibility modes, and serializers/deserializers. Never use raw JSON tests to claim schema registry integration works.

### 14.3. Backward/Forward Compatibility

Transport tests sending old and new event versions verify the real consumer deserializer. Yet backward/forward compatibility decisions must stem from schema/contract policies and supported consumer versions. Testcontainers only provides a broker to transmit data; it does not decide whether a schema change is safe.

## 15. Combining Spring Cloud Contract Messaging with Testcontainers

In SCC, message contracts describe input/output events and generate tests per the app's messaging integration. To incorporate broker containers:

1. Declare message contracts in source DSL.
2. Configure generated provider tests and base class.
3. In the base class/test harness, start or connect to the broker container.
4. Configure channels/topics/bindings per application settings.
5. Trigger provider messages or publish inbound events via the broker depending on contract direction.
6. Capture output messages from the broker/consumer channel.
7. Compare payloads and metadata against contract expectations.
8. Record generated test results and transport integration results separately.

Example flow:

```text
SCC messaging contract
  -> generated provider test
  -> provider state / message trigger
  -> application publishes event
  -> Kafka Testcontainer
  -> test consumer captures record
  -> assert contract payload + broker metadata
```

This describes harness design; not every SCC messaging module integrates Testcontainers automatically. Check the SCC integration/binder and trigger API for your exact version. When generated provider tests simply call a message producer callback returning an object, they can verify contracts without sending through Kafka; transport testing then runs as a separate test reusing the same contract fixtures/expectations.

## 16. Combining Pact Message Contracts with Testcontainers

Pact message testing generally has two parts:
- Consumer defines needed message content/metadata, creating a Pact message contract.
- Provider message verification calls the message producer to confirm real payload compatibility.

Testcontainers adds a layer:
- Provider event publisher emits messages through the broker container.
- Consumer listener receives messages through the broker.
- Tests verify broker-level headers/keys/topics/acks/retries.
- Captured payloads can be verified against Pact contracts.

Pact verifiers are not required to route through a Kafka broker to prove payload contracts. Keep boundaries clear:
- Pact verification proves producer messages satisfy consumer expectations.
- Testcontainers transport tests prove app/broker integration works properly.
- If end-to-end proof is needed, run real producer and consumer applications rather than isolated callbacks or raw `KafkaConsumer`s.

### 16.1. Do Not Confuse Pact Broker with Kafka

Pact Broker stores contracts and verification records; Kafka transports business events. Both may be referred to as "brokers," yet neither replaces the other.

## 17. Testing RabbitMQ with Testcontainers

When applications use RabbitMQ, transport concerns differ from Kafka:
- Exchange types: direct, topic, fanout, headers.
- Queues and bindings.
- Routing keys.
- Publisher confirms/returns.
- Consumer acknowledgements.
- Requeue/reject behavior.
- Dead-letter exchanges/queues.
- Prefetch and concurrency.

A RabbitMQ container can be configured with `RabbitMQContainer` if supported by your project's module/version. Point Spring Boot connection properties to container-provided hosts/ports using `@DynamicPropertySource` or appropriate service connection support.

Conceptual configuration example:

```java
@Container
static final RabbitMQContainer rabbit =
    new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:3.13-management")
    );

@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbit::getHost);
    registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
    registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
}
```

Exact classes, packages, and getter APIs depend on your Testcontainers RabbitMQ module/version. Validate this against pinned dependencies. In tests, declare exchanges/queues/bindings mirroring production topology, publish via `RabbitTemplate`, and await/consume messages or verify listener side effects.

Never use a Kafka test to claim RabbitMQ exchange bindings work. Contract payloads can be shared, yet routing and delivery semantics must be tested on the real broker.

## 18. Test Isolation: Topics, Groups, Queues, and Data

Testcontainers creates ephemeral brokers, yet tests can still interfere if topics/groups or state are shared.

Principles:
1. Use unique event IDs per test.
2. Use isolated consumer group IDs or controlled offset resets.
3. Create topics/queues/exchanges per suite or test.
4. Use isolated test routing keys/tenants.
5. Control retention/cleanup to avoid reading stale records.
6. Never share a static consumer across test methods.
7. Close consumers/admins/clients per lifecycle.
8. Avoid parallel runs if test resources still share un-isolated state.
9. Control clocks/timestamps when event ordering relies on time.
10. When testing outbox flows, add a dedicated database container and test transaction/publisher relays.

### 18.1. When Do You Need an Additional Database Container?

If a producer writes orders to a database and emits events via a transactional outbox, a Kafka container alone cannot prove atomicity. Run a matching Testcontainers database container alongside Kafka:
- Write the business row and outbox row in one transaction.
- Commit.
- Outbox relay publishes the message.
- Verify Kafka receives the event.
- Simulate publish failures/retries if needed.
- Verify zero lost events and duplicates within allowed semantics.

This is a multi-dependency integration test; keep it separate from fast contract verification so CI can tier execution time.

### 18.2. Shared Containers and Parallel Tests

Reusing one container across multiple test classes saves startup time, yet requires disciplined topic/group isolation. Creating unique topics per test increases metadata overhead; unique groups per test require cleanup or resets. Choose container-per-class, container-per-suite, or shared containers based on cost and isolation needs.

## 19. CI Pipelines: Separating Contract Gates from Transport Gates

A pipeline can organize stages as:

| Stage | Checks | Infrastructure | Outcome |
|---|---|---|---|
| Consumer contract | Consumer expectations/message contracts | Pact/SCC artifacts, mock/contract harness | Consumer contract passes |
| Provider verification | Producer messages satisfy contracts | Provider test context/fixtures | Verification evidence |
| Transport integration | Publish/consume across real broker | Kafka/RabbitMQ Testcontainer | Routing/serialization/ack pass |
| Combined flow | Producer and consumer running across broker | Broker + required apps/dependencies | Cross-service behavior |
| Release | Version compatibility per environment | Pact Broker or release policy | Deploy decision |

Never collapse everything into a single boolean when diagnostics matter. For instance, provider contract PASS with Kafka transport FAIL means payloads match yet transport failed. Conversely, transport PASS with contract FAIL means messages arrived yet schemas/semantics drifted.

### 19.1. CI Runners Need Docker

For Testcontainers to run:
- Runners need an accessible Docker daemon/socket or compatible runtime.
- Permissions to pull broker images.
- Sufficient CPU/RAM to boot brokers.
- Permitted networking/port mapping.
- Reasonable test timeouts.
- Pinned and controlled cached image versions.

If Docker is unavailable, transport integration jobs must report infrastructure/test-setup failures. Never mark transport PASS by falling back to mocks.

### 19.2. Reports Must Stay Separate

Record:
- Contract source version/digest.
- Consumer/provider participants and application versions.
- Pact/SCC verification reports.
- Testcontainers broker image/version.
- Test class and transport scenario.
- Topic/queue/group and test run ID.
- JUnit XML.
- Redacted container startup failures/logs.

If using Pact Broker, publish verification results under exact Pact/provider versions. Testcontainers results do not create Pact Broker verification records unless the pipeline explicitly publishes the appropriate results.

## 20. Troubleshooting Combined Contract and Testcontainers Runs

| Symptom | Possible failing layer | How to investigate |
|---|---|---|
| Container fails to start | Docker/image/runtime | Check Docker availability, image pulls, logs |
| Spring connects to `localhost:9092` while container uses another port | Dynamic property | Use the container-provided bootstrap address |
| Producer send timeout | Broker/topic/network/serializer | Check startup, topic metadata, send future |
| Consumer misses record | Subscription/group/offset/key | Check assignment, auto offset reset, topic |
| Record exists yet listener fails to process | Deserializer/handler/error handler | Inspect listener logs and deserialization |
| JSON payload valid yet contract fails | Field/metadata/matcher | Compare contract source and message |
| Contract PASS yet transport fails | Routing/connection/ack | Check broker topology and client config |
| Transport PASS yet contract fails | Schema/semantic drift | Run provider message verification |
| Flaky due to stale records | Shared topic/group | Unique event IDs, group/topic isolation |
| Retries never finish | Error handler/backoff | Bound attempts and wait durations |
| DLQ stays empty | Routing/error policy | Check DLT/DLQ setup and publish path |
| Fails in CI, passes locally | Docker/network/resources/versions | Pin images, log runtime, check runner |
| Pact Broker lacks results | Publish verification step | Check participant/version and publisher |

### 20.1. Connection Refused vs. Consumer Timeout

- Connection refused: client could not reach the broker endpoint.
- Send timeout: connection may exist yet broker/metadata/acks never completed.
- Consumer timeout: broker likely received the record yet consumer missed it, read stale offsets, or joined the wrong group.
- Contract mismatch: message was captured yet payload/metadata violated expectations.

Pinpoint where the flow stops before changing code.

## 21. Example: Contract Passes, Broker Routes Wrong

Pact message provider verification passes: the producer builds valid `OrderCreated` payloads and metadata. Yet the Testcontainers Kafka test shows records going to topic `orders.events` while the billing consumer subscribes to `orders.created`.

Outcome:
- Contract payload PASS.
- Provider message verification PASS.
- Transport integration FAIL due to topic mismatch.

Fix:
1. Determine whether the topic is part of the integration contract or internal implementation routing.
2. Align topic/route between publisher and consumer.
3. Configure producer and listener.
4. Rerun the broker test.
5. If consumers depend on topic metadata/bindings, update contracts/evidence accordingly.
6. Never tweak payload matchers to hide routing bugs.

## 22. Example: Transport Passes, Message Contract Fails

The producer sends JSON onto the topic and the consumer reads the record. However, the provider renamed `amountMinor` to `amount` and sent `125.0`. The broker does not inspect business schemas; Kafka delivers the record cleanly.

Outcome:
- Broker connectivity PASS.
- Serialization/deserialization may PASS if the consumer uses generic JSON.
- Message contract FAIL due to changed field/unit semantics.

Resolution:
1. Confirm whether the event API intentionally changed units.
2. Update schemas/versions or retain compatible fields.
3. Check consumers still running older versions.
4. Add semantic assertions for currency/units.
5. Rerun provider verification and consumer contract tests.
6. Publish new evidence only after compatibility is confirmed.

## 23. Example: Faulty Acknowledgements and Retries

The consumer listener deserializes the message properly yet fails calling a downstream database. If the listener acks/commits before processing completes, the event is lost. If it is non-idempotent and retries, the same event creates two receivables.

Transport integration tests should:
- Send a deterministic event ID through the broker container.
- Configure the handler to fail controllably on the first attempt.
- Observe redelivery/retries per policy.
- Confirm side effects commit exactly once per idempotency key.
- Verify the event eventually succeeds or moves to the DLQ.
- Verify offset/ack behavior matches the broker.

Message contracts must ensure events include `eventId` and fields consumers need for deduplication. Testcontainers verifies broker/listener delivery; database assertions verify side effects. You cannot conclude exactly-once simply because one test observed one record; true semantics require inspecting transactions, consumer groups, and idempotency design.

## 24. Test Strategy: Keeping Tests Fast and Scoped

Not every test needs a container. A balanced test pyramid:

| Layer | Tools | Goal | Frequency |
|---|---|---|---|
| Unit | JUnit/Mockito | Event creation/consumption logic, validation | Every change |
| Message contract | Pact/SCC | Payload, metadata, compatibility | PR/CI |
| Transport integration | Testcontainers Kafka/RabbitMQ | Broker protocol, routing, serialization, acks | PR or CI stage |
| Multi-service integration | Testcontainers + multiple apps | Cross-service flows | CI/release |
| Environment smoke | Deployed brokers/services | Config, credentials, network, ops | Pre-release/post-deploy |

Contract tests should stay fast enough to run frequently. Testcontainers brokers carry higher startup costs than unit/mock tests yet provide stronger transport confidence. Full multi-service stacks should run selectively for high-risk flows.

## 25. Implementation Checklist

### Contract Layer
- [ ] Consumer message expectations are clearly defined.
- [ ] Provider message verification runs on real message producers.
- [ ] Payload fields, types, and requiredness are protected.
- [ ] Metadata/header/key semantics are described when consumers depend on them.
- [ ] Units, amounts, timestamps, enums, and schema versions have clear meanings.
- [ ] Contract versions/digests are recorded.
- [ ] Pact/SCC verification results are published/stored under the right versions.

### Testcontainers Transport Layer
- [ ] Broker container matches production broker type.
- [ ] Broker image/version is pinned.
- [ ] Testcontainers dependencies are mutually compatible.
- [ ] Docker runtime is available locally and in CI.
- [ ] Spring bootstrap/connection properties use dynamic endpoints.
- [ ] Topics/queues/exchanges/bindings are provisioned properly.
- [ ] Producers use real serializers/config.
- [ ] Consumers use real deserializers/listeners.
- [ ] Keys, headers, and topics/routing keys are checked.
- [ ] Consumer groups/offsets are isolated.
- [ ] Acks/retries/DLQs are tested if required.
- [ ] Async assertions use timeouts, never fixed sleeps.
- [ ] Containers/clients close properly per lifecycle.
- [ ] No silent fallback to external brokers when containers fail.

### CI/Evidence
- [ ] Contract verification and transport tests produce separate reports.
- [ ] Generated provider tests actually execute (never 0 tests).
- [ ] Testcontainers images, test runs, and broker configs are recorded.
- [ ] Artifacts/verification evidence attach to exact contract/provider versions.
- [ ] Docker failures classify as infrastructure failures.
- [ ] Transport PASS is never reported as contract PASS or vice versa.
- [ ] If publishing depends on verification, CI gates are configured explicitly.
- [ ] Logs contain no secrets or PII.

## Conclusion

Combining contract testing with Testcontainers verifies both sides of messaging integration. Pact or Spring Cloud Contract verifies **whether messages emitted by producers satisfy consumer expectations**; Testcontainers runs real brokers to verify **whether Spring applications transport messages properly across protocols, topics/queues, keys/headers, serialization, acknowledgements, and retries**.

A green broker test does not replace provider message verification because brokers do not understand business payload semantics. Conversely, a green contract test does not prove broker topology, credentials, ports, listeners, offsets, or DLQs are configured right. Keep both evidence streams separate, share contracts/versions and reproducible fixtures, pin broker images, isolate topics/groups, and exercise real consumer/provider code through containers. For Java/Spring teams, this layering delivers fast feedback at the contract layer and trustworthy transport evidence at the integration layer, helping CI pinpoint immediately whether failures stem from message compatibility or transport.
