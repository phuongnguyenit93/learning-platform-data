# Distinguishing Stub Messaging from a Real Message Broker

In Java/Spring applications, a consumer can receive messages from Kafka, RabbitMQ, or another messaging system. When writing tests, teams generally want to avoid spinning up full infrastructure just to verify a single handler. Instead, they use message stubs, mock producers, Spring Cloud Stream Test Binder, or Spring Cloud Contract Stub Runner to feed sample messages into processing flows.

These tools help test consumers quickly and deterministically, yet **a message stub is not a real broker**. A stub can supply payloads, headers, and destinations per predefined scenarios; it does not automatically replicate how a broker stores messages, distributes them across consumer groups, manages offsets/acknowledgements, retries, dead-letters, partitions, orders, persists, replicates, or enforces connection security.

Within contract testing using Java/Spring, Pact, Pact Broker, and Spring Cloud Contract, three questions must be kept distinct:

- **How does the consumer interpret the message?** Verifiable with message stubs or test binders.
- **Does the producer emit messages matching the contract?** Requires running provider/producer verification against real message-producing code and checking payloads, headers, and destinations against the contract.
- **How does a real broker transport and manage messages?** Requires integration tests against a real broker or equivalent environment, because stubs cannot prove operational broker properties.

This lesson focuses on differences between stub messaging and real message brokers, the roles of Spring Cloud Contract Stub Runner and Spring Cloud Stream Test Binder, semantics requiring verification on Kafka/RabbitMQ, choosing the right test layer, and reporting evidence into CI/CD.

## 1. Message Stubs and Message Brokers Are Two Different Components

A **message stub** simulates a message or messaging interaction using predefined data. It usually lives inside the test process or a test server without requiring real queues or topics.

A **message broker** is infrastructure that accepts, routes, stores, and distributes messages between producers and consumers. Brokers carry their own topology, access permissions, delivery semantics, retry behavior, and operational state.

| Characteristic | Message stub / test binder | Real broker |
|---|---|---|
| Purpose | Isolate producers/consumers in tests | Transport messages between applications |
| Where it runs | Usually inside the JVM or test process | Broker service/container/cluster |
| Message storage | May exist only in memory | Broker storage/retention policies |
| Routing | Simulates destination/label | Based on topics, partitions, exchanges, queues, bindings |
| Consumer groups | Usually not fully simulated | Real broker-specific group semantics |
| Acknowledgements/offsets | May be absent or simplified | Core operational mechanism |
| Retry/DLQ | Can simulate simple scenarios | Requires broker/framework configuration and real testing |
| Ordering | Whatever the test harness provides | Specific guarantees, e.g., per Kafka partition |
| Replication/failover | Cannot prove | Property of broker deployment |
| Security/ACLs/TLS | Usually unrepresentative of production | Testable with real configuration |
| Speed | Fast, deterministic | Slower, infrastructure-dependent |
| Evidence | Application logic processes sample messages | Integration with broker and tested semantics |

A stub can return valid JSON solely because the test defined that JSON. It does not need a broker to persist the message, a consumer group to commit offsets, or a producer to receive broker acknowledgements.

## 2. Three Layers of Messaging Testing

A solid contract testing program does not force every test to boot Kafka or RabbitMQ. Layer tests according to the question being answered.

```mermaid
flowchart TD
    A[Message contract source] --> B[Consumer stub / test binder]
    A --> C[Producer contract verification]
    B --> D[Consumer handler/client tests]
    C --> E[Real producer code emits message]
    E --> F[Verify payload, headers, destination]
    D --> G[Consumer behavior evidence]
    F --> H[Producer contract evidence]
    I[Real broker integration tests] --> J[Delivery, routing, ack, retry, ordering]
    G --> K[Combined release evidence]
    H --> K
    J --> K
```

**Layer 1 — Consumer tests with stubs/test binders:** verify handlers parse payloads, map domain objects, and handle states and errors. These run fast and fit every pull request.

**Layer 2 — Producer contract verification:** triggers real producer code, captures emitted messages through a test harness, and compares against contracts. This verifies the producer emits the payloads, headers, and destinations consumers require.

**Layer 3 — Broker integration tests:** use real Kafka/RabbitMQ to check publishing, routing, consumption, acknowledgements, retries, DLQs, and operational semantics.

These three layers complement one another. Never treat a Layer 1 PASS as proof that Layer 2 or Layer 3 is verified.

## 3. Running Example: ReservationCreated Event

Suppose Inventory Service emits an event upon successfully reserving stock. Order Service consumes the event to update order status.

Sample payload:

```json
{
  "eventId": "evt-test-801",
  "eventType": "ReservationCreated",
  "reservationId": "res-test-801",
  "orderId": "ord-test-801",
  "sku": "SKU-TEST-801",
  "quantity": 2,
  "occurredAt": "2026-12-12T10:30:00Z"
}
```

Message metadata:

| Metadata | Example value | What the consumer may use it for |
|---|---|---|
| Destination/topic | `inventory.reservations` | Subscribe to the right channel |
| Message key | `ord-test-801` | Partitioning/correlation |
| Content type | `application/json` | Select deserializer |
| Event type | `ReservationCreated` | Select handler |
| Schema/version | `1` | Select payload parsing logic |
| Correlation ID | `corr-test-801` | Trace workflow |
| Event ID | `evt-test-801` | Deduplication/idempotency |

Stubs can supply this payload and headers to Order Service tests. Yet proving Inventory Service actually publishes to the right Kafka topic, sets the right key, and lets the broker distribute messages to the consumer group requires testing against a real broker or the matching producer boundary.

## 4. How Do Standalone Message Stubs Work?

A test can pass a sample message directly into a handler:

```java
@Test
void handlesReservationCreated() {
    ReservationCreated event =
        new ReservationCreated(
            "evt-test-801",
            "res-test-801",
            "ord-test-801",
            "SKU-TEST-801",
            2
        );

    reservationHandler.handle(event);

    verify(orderRepository).markReserved(
        "ord-test-801",
        "res-test-801"
    );
}
```

This is a unit test calling the handler directly—with no broker, serialization, or message envelope.

One step higher, Spring Cloud Stream Test Binder sends messages through functions/bindings inside the application. Still, Test Binder remains an in-memory test implementation; it is not equivalent to a Kafka/RabbitMQ cluster.

Message stubs are helpful when you want to:

- Produce exact, repeatable payloads.
- Test handlers on valid and invalid events.
- Test optional fields, new enum values, or missing fields.
- Simulate duplicate events.
- Test deserialization or validation failures.
- Test business logic independent of broker timing.
- Keep tests fast without Docker or clusters.

## 5. What Is Spring Cloud Stream Test Binder?

Spring Cloud Stream provides a test binder to run bindings and message channels in tests without connecting to an external broker. Tests can send messages into input destinations and read messages from output destinations.

Conceptual example with a consumer function:

```java
@Bean
Consumer<Message<ReservationCreated>> reservationCreated(
        ReservationHandler handler) {
    return message -> handler.handle(message.getPayload());
}
```

In tests, you can use abstractions like `InputDestination` and `OutputDestination` from Spring Cloud Stream Test Binder:

```java
@SpringBootTest
@EnableTestBinder
class ReservationConsumerTest {

    @Autowired
    InputDestination input;

    @Test
    void processesReservationCreated() {
        byte[] payload = """
            {
              "eventId": "evt-test-801",
              "eventType": "ReservationCreated",
              "reservationId": "res-test-801",
              "orderId": "ord-test-801",
              "sku": "SKU-TEST-801",
              "quantity": 2
            }
            """.getBytes(StandardCharsets.UTF_8);

        input.send(
            MessageBuilder.withPayload(payload)
                .setHeader("contentType", "application/json")
                .build(),
            "reservationCreated-in-0"
        );

        // Assert processing outcome via repository/test probe.
    }
}
```

This is an illustrative example; annotations, binding names, function configurations, and destination autowiring depend on your Spring Cloud Stream version. Some setups place `@EnableTestBinder` on a test configuration class; match your active dependency/test binder version.

Test Binder exercises Spring Cloud Stream binding mechanics and test-configured serialization/conversion. Yet it does not check Kafka partitions, broker acknowledgements, replication, consumer group rebalancing, or Rabbit exchange/queue bindings on a real broker.

### 5.1. What Can Test Binder Verify?

- Functions bind to the right logical input/output destinations.
- Message payloads reach the consumer function.
- Handlers process messages and produce expected outputs.
- Application headers pass through the binder abstraction.
- Certain conversion/serialization behaviors per test config.

### 5.2. What Can Test Binder Not Prove?

- Kafka brokers receive and store records per replication policies.
- Producers receive acknowledgements per configured `acks`.
- Consumer groups commit offsets.
- Rebalancing behaves properly when instances scale up or down.
- RabbitMQ exchanges route into queues via real bindings.
- Durable queues/messages survive restarts.
- Production TLS, SASL, ACLs, or network policies work.
- Retry topics/DLQs are configured properly in clusters.

## 6. Spring Cloud Contract Messaging Stubs

Spring Cloud Contract supports contracts for message interactions. Depending on messaging integration configuration, contracts can specify:

- Triggers or preconditions causing producers to emit messages.
- Destinations/channels messages are sent to.
- Payload bodies.
- Message headers.
- Matching rules for dynamic data.
- Consumer/producer sides of message contracts.

Illustrative Groovy contract:

```groovy
Contract.make {
    description 'Publish ReservationCreated event'

    label 'reservation-created'

    input {
        triggeredBy('publishReservationCreated()')
    }

    outputMessage {
        sentTo('inventory.reservations')
        headers {
            header('contentType', 'application/json')
            header('eventType', 'ReservationCreated')
        }
        body(
            eventId: 'evt-test-801',
            eventType: 'ReservationCreated',
            reservationId: 'res-test-801',
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }
}
```

This illustrates the SCC Groovy messaging DSL. Trigger syntax, headers, destinations, and test base classes must match your provider's SCC version and messaging module/binder.

SCC can generate producer-side tests that call triggers in test base classes, capture messages through an abstraction/message verifier, and compare them with output message contracts. Contracts can also generate stub behaviors for supported consumer workflows.

**Still, that alone does not prove a real broker transports the message.** If the message verifier uses a test binder or in-memory channel, passing results prove the producer emits messages properly through the configured test abstraction—not that a broker cluster routes, persists, and acknowledges them.

## 7. Provider/Producer Verification Must Trigger the Real Producer

With message contracts, the provider is typically the message-emitting application. Generated tests must trigger the business flow or producer hook and then observe the generated message.

Example base test class exposing a contract trigger method:

```java
@SpringBootTest
public abstract class MessagingContractBase {

    @Autowired
    ReservationPublisher reservationPublisher;

    public void publishReservationCreated() {
        reservationPublisher.publish(
            new ReservationCreatedCommand(
                "evt-test-801",
                "res-test-801",
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );
    }
}
```

Method names must match `triggeredBy` in the contract. This illustrates triggering producer code; an actual SCC test base also needs message verifier/binder configuration to capture outgoing messages.

Never write trigger methods that construct a hardcoded payload and feed it straight into the test output channel, bypassing the producer implementation. Doing so makes generated tests verify only the base test method instead of the business code under protection.

Meaningful producer verification must execute the real message-producing path: domain event mapping, serialization, metadata, destination routing abstraction, and application-owned headers.

## 8. Stub Runner for Messaging Differs from a Real Broker

Spring Cloud Contract Stub Runner can download stub artifacts and provide a mechanism to trigger stub messages for consumer tests. Consumer tests can invoke a label/trigger and receive messages through test messaging infrastructure.

Conceptual example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderEventConsumerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Test
    void handlesReservationCreatedStub() {
        boolean triggered =
            stubTrigger.trigger("reservation-created");

        assertThat(triggered).isTrue();

        // Verify Order Service updated state.
    }
}
```

This is an illustrative example; configure an appropriate messaging binder/message verifier so stub messages reach the destination the consumer test listens on. Exact trigger APIs and packages depend on your SCC Stub Runner version.

Stub Runner adds capabilities hand-written mock messages lack:

- Resolving stub artifacts by Maven coordinates/version.
- Downloading stubs from repositories.
- Picking reproducible stub versions.
- Triggering messages by label.
- Managing stub lifecycles inside tests.
- Reusing identical contract-derived message examples across multiple consumer tests.

Yet Stub Runner is not a Kafka broker. When a trigger succeeds, it does not prove Kafka stored records, RabbitMQ routed messages, or consumer groups committed offsets.

## 9. What Real Kafka Semantics Need Verification?

Kafka is a distributed event log. Producers write records to topics/partitions; consumers read records and track progress with offsets. The following properties are not proven by simple message stubs.

### 9.1. Topics and Partitions

Topics split into partitions. Ordering holds within a single partition, not across the entire topic. If a producer chooses keys by order ID, events for the same order generally route to the same partition per partitioner/config, yet real keys and partitioning require testing.

Example Spring Kafka producer:

```java
kafkaTemplate.send(
    "inventory.reservations",
    "ord-test-801",
    reservationCreatedEvent
);
```

Stubs can assert destinations and keys if contract abstractions model them, yet cannot prove the broker picked partitions properly under cluster config or replicated records.

### 9.2. Acknowledgements and Durability

The producer `acks` property controls when sends count as complete. `acks=all` awaits acknowledgements from in-sync replicas per broker configuration; effective durability also depends on replication factor, `min.insync.replicas`, and broker settings.

A stub returning immediate future success does not prove the producer receives broker acknowledgements or achieves desired durability.

### 9.3. Consumer Groups and Offsets

Kafka consumer groups divide partitions across consumer instances. Offsets track read positions. Test binders do not fully simulate:

- Rebalances when instances join or leave.
- Auto or manual offset commits.
- Redelivery when processes crash before committing.
- Offset resets and replays.
- Consumer lag.
- Multiple instances sharing a group.

These behaviors require broker integration tests with multiple consumer instances or representative environments.

## 10. What Real RabbitMQ Semantics Need Verification?

RabbitMQ routes messages via exchanges, bindings, and queues. Producers typically publish to exchanges with routing keys; exchanges determine which queues receive messages.

Example:

```java
rabbitTemplate.convertAndSend(
    "inventory.events",
    "reservation.created",
    reservationCreatedEvent
);
```

Aspects to test with a real broker:

- Exchange types: direct, topic, fanout, or headers.
- Binding keys and routing patterns.
- Durable/auto-delete/exclusive queue flags.
- Persistent delivery mode and broker persistence.
- Publisher confirms and returned messages when unroutable.
- Consumer acknowledgements and nack/requeue behavior.
- Prefetch and consumer concurrency.
- Dead-letter exchanges (DLX) and dead-letter queues.
- TTL, expiration, and retry topologies.
- Connection recovery and channel lifecycles.

A test stub can return a message as if routed to a consumer without checking whether exchange/queue bindings are actually configured properly.

### 10.1. Kafka and RabbitMQ Do Not Share the Same Model

| Concept | Kafka | RabbitMQ |
|---|---|---|
| Routing | Topics/partitions and keys | Exchanges, routing keys, bindings, queues |
| Consumer progress | Per-partition offsets | Per-delivery acknowledgements |
| Ordering | Within a partition | Depends on queue and consumer/concurrency |
| Retries | Typically via retry topics / consumer logic | Nack/requeue, TTL/DLX, retry queues |
| Replay | Re-read from offsets | Not built in like Kafka; needs dedicated queue/replay design |
| Retention | Topic retention/compaction | Queue lifecycle, ack/delete, and persistence |
| Consumer groups | Foundational concept | Competing consumers on queues; different semantics |

Never extrapolate from an in-memory test that two brokers behave identically.

## 11. Delivery Semantics: At-Most-Once, At-Least-Once, and Idempotency

Message stubs typically emit once and await handler completion. They do not generate duplicates, crash windows, or broker-driven redelivery.

Three common delivery models:

- **At-most-once:** messages may be lost, yet never processed twice under chosen semantics.
- **At-least-once:** messages may be redelivered; consumers must tolerate duplicates.
- **Exactly-once / effectively-once:** requires narrowly defined scope. Kafka transactions can support exactly-once across certain Kafka-to-Kafka streams; side effects into databases or HTTP services still need idempotency or external coordination.

Consumers need an idempotency strategy when events can arrive more than once—for instance, recording processed event IDs in a database with a unique constraint or inbox table.

Example idempotent handler check:

```java
@Transactional
public void handle(ReservationCreated event) {
    if (processedEventRepository.existsById(event.eventId())) {
        return;
    }

    orderRepository.markReserved(
        event.orderId(),
        event.reservationId()
    );

    processedEventRepository.save(
        new ProcessedEvent(event.eventId())
    );
}
```

This illustrates the logic; check, side effect, and event ID insertion must be guarded inside a transaction with an appropriate unique constraint. Unit tests calling the handler twice check idempotency logic, while broker integration tests check redelivery and ACK behavior in the configured topology.

## 12. Retries, Backoff, and Dead-Letter Queues

Consumers can fail due to transient errors (database unavailable) or permanent errors (invalid payload). How brokers/frameworks handle retries directly governs delivery behavior.

| Situation | Expected behavior | What to test? |
|---|---|---|
| Dependency timeout | Bounded retries with backoff | Retry count, delays, no duplicate side effects |
| Invalid payload schema | Do not retry forever | Reject/quarantine/DLQ per policy |
| Temporary business conflict | Retry or defer | Retry conditions and idempotency |
| Consumer process crash | Message may be redelivered | ACK/offset timing |
| Retries exhausted | Route to DLQ or trigger alert | DLQ routing and preserved payloads/headers |

Stubs can simulate delivering the same payload twice or throwing dependency errors. They cannot prove a real broker moved messages to a DLQ, attached original routing metadata, preserved TTLs, or retried on schedule.

Use broker integration tests for these policies, especially when modifying binders, listener containers, or broker topology.

## 13. Ordering and Concurrency

If business logic requires events for the same order to stay ordered, determine:

- Which key/correlation the producer sets.
- Whether the Kafka partitioner maps the same key to one partition.
- Whether consumer concurrency alters execution order.
- Whether RabbitMQ runs multiple consumers on the same queue.
- Whether retries/requeues cause older messages to process after newer ones.
- Whether event timestamps are authoritative order or mere metadata.

A stub test emitting event A then B sequentially checks sequential handler logic, not whether broker/consumer concurrency maintains order under load.

Broker tests should send multiple events sharing a key and verify per-partition ordering; across multiple partitions, explicitly define the scope of ordering expectations.

## 14. Serialization and Message Headers

Messaging contracts must describe not only payloads, but metadata consumers use:

- Content type/serializer.
- Event type/name.
- Schema version.
- Message key/correlation ID.
- Partition/routing key if committed.
- Timestamps/trace context.
- Tenant or source identifiers if needed.
- Headers used to select deserializers or handlers.

Test binders can verify Spring-configured conversion. Yet real Kafka serializers/deserializers, schema registry compatibility, Rabbit converters, and broker header mappings require appropriate integration tests.

Example Spring message envelope:

```java
Message<ReservationCreated> message =
    MessageBuilder.withPayload(event)
        .setHeader("eventType", "ReservationCreated")
        .setHeader("schemaVersion", "1")
        .setHeader("correlationId", "corr-test-801")
        .build();
```

If consumers depend on `schemaVersion`, contracts must protect that field/header. If a header is purely infrastructure-added and not a consumer commitment, avoid locking it needlessly.

## 15. Message Contracts Are Not Broker Topology Contracts

Message contracts generally protect payloads, headers, and semantics exchanged by producers and consumers. They do not describe full infrastructure:

| Item | Message contract | Broker integration test |
|---|---|---|
| Payload fields | Yes | Can add supplemental checks |
| Field types / required / optional | Yes | Can add supplemental checks |
| Event type / schema version | Yes if consumer uses | Can add supplemental checks |
| Logical destination/channel | Possibly | Yes, against real topology |
| Kafka topic partition count | Usually no | Yes |
| Replication factor / min ISR | No | Yes |
| Rabbit exchange/queue bindings | Incomplete | Yes |
| Consumer group rebalancing | No | Yes |
| Offset/ack behavior | Incomplete | Yes |
| Retry/DLQ routing | Describes payload expectations if needed | Yes |
| TLS/SASL/ACLs | No | Yes |
| Broker failover | No | Yes |

Never bloat contracts with cluster settings. Manage and test infrastructure properties through configuration/topology-as-code and broker integration tests.

## 16. Testing Producers with Contracts and Test Binder

With Spring Cloud Contract messaging, generated provider tests can trigger producer code and use a message verifier / test binder to capture output messages. Tests compare destination, headers, and payload against contracts.

Example producer:

```java
@Component
class ReservationPublisher {

    private final StreamBridge streamBridge;

    ReservationPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    void publish(ReservationCreated event) {
        streamBridge.send(
            "reservationCreated-out-0",
            MessageBuilder.withPayload(event)
                .setHeader("eventType", "ReservationCreated")
                .setHeader("schemaVersion", "1")
                .build()
        );
    }
}
```

Contract tests must trigger methods that invoke the real publisher and capture output from the binding. If the test base builds a sample message itself and pushes it straight to the output destination, the producer implementation goes untested.

Depending on Spring Cloud Stream/SCC version, configure the matching binder and message verifier. Test Binder is a lightweight option for verifying message contracts at the application boundary, though its scope excludes broker cluster semantics.

## 17. Testing Consumers with Stub Runner Messaging

Consumers can use stub artifacts to trigger messages by label. A test flow:

1. Start the Spring consumer context.
2. Stub Runner resolves the pinned artifact version.
3. Stub trigger sends the message by label.
4. Consumer listener receives the message via the binder/test messaging setup.
5. Handler deserializes and processes the payload.
6. Test verifies domain side effects.

Conceptual example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class ReservationEventConsumerTest {

    @Autowired
    StubTrigger trigger;

    @Test
    void consumesReservationCreated() {
        boolean sent = trigger.trigger("reservation-created");

        assertThat(sent).isTrue();

        // Await/verify order state in test database.
    }
}
```

This example depends on messaging binder setup and Stub Runner version APIs. Ensure consumer subscriptions are ready before triggering messages; triggering too early causes flakiness.

Stub Runner reuses exact message examples from contract sources. Yet if the binder is in-memory, passing results only prove the consumer handles messages over that test transport—not that it subscribes to production Kafka/Rabbit topology.

## 18. Broker Integration Tests with Testcontainers

When verifying broker semantics, you can run real brokers inside tests using Testcontainers. This balances reproducibility with avoiding dependence on a shared cluster.

Example Kafka container (illustrative; image/API must match your Testcontainers version):

```java
@Testcontainers
@SpringBootTest
class ReservationKafkaIntegrationTest {

    @Container
    static KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    // Test publishing and consuming through a real Kafka broker.
}
```

Class names and container images vary across Testcontainers versions; some projects use another Kafka module or Confluent/Apache-compatible images. Pin versions and configure listeners/serializers properly.

For RabbitMQ, use the corresponding RabbitMQ container, declare exchanges/queues/bindings, and run real producers and consumers.

Broker integration tests verify:

- Producers connect and publish successfully.
- Records/messages route to the right topic/queue.
- Consumers actually receive messages.
- ACKs/offsets commit per configuration.
- Retry/DLQ behavior.
- Durable messages/queues if required.
- Keys/routing keys and metadata.
- Restart/reconnect behavior within test scope.

### 18.1. Testcontainers Alone Does Not Prove Production Clusters

A single broker container does not replicate a multi-broker production cluster with replication, failover, complex ACLs, or network partitions. Use it for baseline broker semantics; cluster properties require representative environments or targeted chaos/resilience tests.

## 19. Example Broker Integration Test with Kafka

An integration test can create an isolated topic, publish an event, and wait for the consumer to receive it:

```java
@Test
void publishesReservationCreatedToKafka() {
    ReservationCreated event =
        new ReservationCreated(
            "evt-test-801",
            "res-test-801",
            "ord-test-801",
            "SKU-TEST-801",
            2
        );

    kafkaTemplate.send(
        "inventory.reservations",
        "ord-test-801",
        event
    ).join();

    ReservationCreated received =
        testConsumer.poll(Duration.ofSeconds(5));

    assertThat(received.eventId()).isEqualTo("evt-test-801");
    assertThat(received.orderId()).isEqualTo("ord-test-801");
}
```

This illustrative snippet omits topic setup, consumer properties, serialization, and cleanup. In real implementation:

- Provision topics before tests or use controlled auto-creation.
- Use fresh consumer groups/offsets to avoid reading stale messages.
- Poll with bounded deadlines instead of fixed sleeps.
- Close consumers/producers and clean up.
- Use isolated topics per test run for parallel safety.
- Verify keys/partitions/headers when required.

## 20. Example Broker Integration Test with RabbitMQ

With RabbitMQ, tests must verify real exchanges and bindings. One flow:

1. Declare durable topic exchange `inventory.events`.
2. Declare queue `order.reservation-created`.
3. Bind queue with routing key `reservation.created`.
4. Producer publishes message to the exchange.
5. Consumer receives message from the queue.
6. Verify payload and acknowledgement.
7. If a message matches no binding, verify unroutable/mandatory return or alternate exchange behavior per policy.

Example publish:

```java
rabbitTemplate.convertAndSend(
    "inventory.events",
    "reservation.created",
    event,
    message -> {
        message.getMessageProperties()
            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        message.getMessageProperties()
            .setHeader("eventType", "ReservationCreated");
        return message;
    }
);
```

Real-broker tests verify persistent delivery mode is set and messages reach the queue. True durability, however, also depends on durable queues, broker persistence, publisher confirms, quorum/replicated queues, and deployment configuration. A header or delivery mode in a test does not prove full production resilience by itself.

## 21. Acknowledgements and Error Handling Differ Between Stubs and Brokers

In Kafka, offset commits and consumer processing can decouple. If a consumer commits before side effects finish, a crash can drop processing. If it commits afterward, messages may redeliver, requiring consumer idempotency.

In RabbitMQ, consumer ack/nack confirms delivery. If a process dies before acking, messages may requeue/redeliver per configuration. Repeatedly nacking with requeue can create a hot loop.

Message stubs typically call the handler once and wait for return. They do not verify timing between side effects and ack/commit. To test those semantics:

- Send messages through a real broker.
- Inject controlled failures before/after side effects.
- Restart consumers or close channels.
- Observe redelivery/offsets.
- Verify idempotency and zero lost side effects.
- Verify retry/DLQ behavior per policy.

Never invoke a handler twice in a unit test and conclude broker acknowledgements are configured properly.

## 22. Transactional Outbox and Broker Boundaries

Many applications must update a database and emit an event as one logical operation. If code commits the database first and publishing fails, new state exists without an event. If it publishes first and rolls back the database, consumers receive events for uncommitted changes.

Transactional outbox solves this by writing business data and an outbox row in the same database transaction; a relay later publishes outbox records to the broker.

Stub messaging does not prove the outbox relay, database transaction, and broker publish coordinate properly.

Appropriate tests can include:

- Unit tests mapping outbox events.
- Database integration tests verifying business rows and outbox rows commit/roll back together.
- Broker integration tests verifying the relay publishes records and marks outbox rows sent.
- Failure tests stopping the relay after publishing but before marking sent to check duplicates/idempotency.
- Consumer tests verifying duplicate events create no duplicate side effects.

End-to-end exactly-once cannot be inferred solely from a stub or a Kafka transaction flag. Define transaction boundaries explicitly and design clear idempotency.

## 23. Schema Registry Compatibility Is Not Broker Delivery

Kafka may use Avro, Protobuf, or JSON Schema alongside a schema registry. Brokers accept records, while the schema registry governs schema registration/lookup and compatibility policies.

Message stubs may hold already-deserialized JSON; they do not automatically check:

- Schema ID, subject, or version.
- Which schema the real serializer registers.
- `BACKWARD`/`FORWARD`/`FULL` compatibility policies.
- Whether consumers read newer schema versions.
- Registry authentication/authorization.
- Schema evolution across multiple deployed consumer versions.

When using a schema registry, add tests with real serializers/deserializers and a test registry instance or schema compatibility checks. Message contracts protect payload semantics; schema registries enforce another compatibility layer.

## 24. Security: Stubs Do Not Replace Broker Authentication

In-memory test binders or stubs rarely require TLS, SASL, certificates, ACLs, or broker credentials. Passing tests therefore do not prove production connections work.

Broker integration/security tests should verify relevant aspects:

- Kafka SASL/TLS or mTLS if used.
- Topic ACLs for producer/consumer identities.
- RabbitMQ vhosts/users/permissions.
- TLS certificate trust/rotation.
- Secret injection without logging credentials.
- Message-level signatures/encryption if applicable.
- Tenant isolation and authorization.

Never store broker passwords, client secrets, private keys, or production tokens in contract messages, fixtures, stub artifacts, or CI logs. Use isolated test credentials with least privilege.

## 25. When Is Test Binder Enough, and When Is a Real Broker Needed?

| Question | Test binder/stub sufficient? | Real broker needed? |
|---|---|---|
| Does the handler parse payloads properly? | Yes | Not mandatory |
| Does domain object mapping work? | Yes | Not mandatory |
| Are optional fields/nulls handled properly? | Yes | Not mandatory |
| Does the consumer handle duplicate events at the business layer? | Possibly, with controlled repeated calls | Broker tests still needed to verify redelivery |
| Does the producer generate the right payload/headers? | Possibly, via producer verification and message verifier | Supplement with broker tests when transport metadata matters |
| Are Kafka partitions/keys right? | Incomplete | Yes |
| Are Rabbit exchange/queue bindings right? | No | Yes |
| Are offset/ack behaviors right? | No | Yes |
| Do real retries/DLQs work? | Incomplete | Yes |
| Does broker restart/reconnect/failover work? | No | Yes |
| Do TLS/SASL/ACLs work? | No | Yes |
| Does consumer group rebalancing work? | No | Yes |

Do not start a real broker for every handler unit test. Yet never skip broker integration tests when releases depend on delivery guarantees, routing, ordering, or security.

## 26. CI/CD: Layering Fast and Slow Tests

A sound pipeline can look like:

```mermaid
flowchart TD
    A[Pull request] --> B[Unit tests]
    B --> C[Message stub / Test Binder]
    C --> D[Consumer contract tests]
    D --> E[Producer contract verification]
    E --> F[Merge/release candidate]
    F --> G[Broker integration tests with containers]
    G --> H[Retry/DLQ/ack/security checks]
    H --> I[Compatibility and deployment gates]
    I --> J[Deploy and record version]
```

Layering:

- **Every PR:** fast unit tests, test binder/stub tests, contract source validation, producer/consumer contract tests.
- **Main branch / nightly:** Testcontainers broker integration tests, retries/DLQs, serialization, and routing.
- **Release candidate:** security/ACLs, broker config validation, deployment compatibility, and smoke tests in production-like environments.
- **Production:** observability and monitoring for lag, redeliveries, DLQs, publish failures, and consumer errors.

Do not let slow broker tests destroy fast PR feedback for small edits; yet assign clear owners and schedules so broker suites never get skipped indefinitely.

### 26.1. Only Publish Evidence for Tests That Actually Ran

Reports must distinguish:

- Consumer stub test PASS.
- Producer message contract verification PASS.
- Kafka/Rabbit broker integration PASS.
- Security/topology checks PASS.
- Deployment compatibility PASS.

Never roll everything into a generic "messaging contract verified" label if certain layers did not run.

## 27. Diagnosing When Stub Tests Are Green but Broker Tests Fail

| Symptom | Possible cause | What to check |
|---|---|---|
| Consumer Test Binder PASS, Kafka consumer misses messages | Topic/subscription/consumer group config | Topic, group ID, bootstrap servers |
| Stub emits messages, Rabbit queue stays empty | Wrong exchange/binding/routing key | Exchange type, binding, queue name |
| Stub payload parses, broker payload fails | Serializer/deserializer/schema mismatch | Content type, schema ID, trusted packages |
| Message arrives yet processes twice | At-least-once/redelivery, ack timing | Offsets/acks, idempotency |
| Messages lost after restart | Commit/persistence/ack policy | Producer acks, replication, durable queues |
| Test Binder retry PASS, DLQ receives nothing | Wrong retry/DLX topology | Retry topic, DLX, TTL, routing |
| Ordering works in tests, scrambles in production | Partitions/concurrency/requeues | Kafka keys/partitions, consumer concurrency |
| CI broker container passes, staging fails | Different ACL/TLS/network/config | Credentials, certificates, broker config |
| Consumer receives events yet new schema fails | Schema registry/version compatibility | Subject/version/serializer |
| Outbox stub test passes, events never publish | Relay/transaction/broker failure | Outbox poller, DB state, publisher result |

Start by pinpointing which tests passed and which failed. Never alter a message contract merely to work around a topology bug when payloads and headers are already valid.

## 28. Anti-Patterns When Substituting Stubs for Brokers

**Calling Test Binder a Kafka test.** In-memory binders do not prove broker semantics.

**Using one JSON fixture for both producer and consumer and concluding two-way contracts are verified.** Producer code may not have run at all.

**Sending sample messages straight from the test base in producer verification.** Generated tests stop exercising the real producer implementation.

**Ignoring destinations, keys, and headers.** Consumers may parse payloads while producers misroute them.

**Testing only single delivery.** Duplicates, redeliveries, and idempotency remain unprotected.

**Ignoring ACKs and offsets.** Handlers pass while production messages risk loss or double processing.

**Assuming topic-wide ordering.** Kafka ordering holds only per partition; Rabbit ordering depends on queues, concurrency, and redelivery.

**Mocking DLQs as in-memory lists.** Does not prove real routing or retention.

**Sharing un-isolated brokers across tests.** Consumer groups, offsets, and leftover messages trigger flakiness.

**Failing to pin broker/image versions.** CI and local runs experience drifting semantics.

**Putting credentials into test fixtures.** Stub artifacts and reports can circulate widely.

## 29. Practice Exercise: Testing ReservationCreated Across Three Layers

Suppose Inventory Service emits `ReservationCreated` and Order Service consumes it.

### Layer A — Consumer Handler Tests

- Construct a sample message with synthetic event ID, reservation ID, order ID, and quantity.
- Call the handler or send via Spring Cloud Stream Test Binder.
- Verify Order Service marks the right order/reservation.
- Resend the same event ID to test idempotency logic.
- Test unknown event types or unsupported schema versions.

Outcome: evidence that consumer logic handles sample messages.

### Layer B — Producer Contract Verification

- Write a message contract describing label, destination, headers, and payload.
- Base class trigger method calls the real `ReservationPublisher`.
- Test binder / message verifier captures the output message.
- Compare destination, event type, schema version, keys/headers if contracted, and payload fields/types.
- Use matchers for dynamic IDs/timestamps and exact matches for critical event types and enums.

Outcome: evidence that producer code emits contract-compliant messages at the application boundary.

### Layer C — Broker Integration Tests

- Start a pinned-version Kafka or RabbitMQ container.
- Create required topics/partitions or exchanges/queues/bindings.
- Publish events via the real producer.
- Consume via the real listener.
- Verify keys/routing, headers, serialization, delivery, and ACKs/offsets.
- Simulate consumer restarts/failures to verify redelivery/idempotency if required.
- Test retries/DLQs when policy applies.

Outcome: evidence of broker integration within the tested configuration.

### Report Matrix

| Layer | What PASS means | What must not be inferred |
|---|---|---|
| Consumer stub | Handler/client handles sample messages properly | Real producer emitted the message |
| Producer contract | Producer builds contract-compliant messages | Broker persisted, routed, or ACKed them |
| Broker integration | Broker and app integrate properly in tested scenarios | All cluster failures or production loads are safe |

## 30. Checklist for Choosing Stubs vs. Real Brokers

- [ ] Is the goal testing handler logic or broker transport semantics?
- [ ] Does the test use WireMock/message stubs, Spring Cloud Stream Test Binder, or SCC Stub Runner?
- [ ] Do test reports label the test type accurately?
- [ ] Does producer verification trigger the real producer implementation?
- [ ] Do message contracts check payloads, headers, and destinations consumers need?
- [ ] Do stub examples use synthetic data without secrets/PII?
- [ ] Are test binder versions and binding names pinned/configured explicitly?
- [ ] Do broker integration tests cover topics/partitions or exchanges/queues?
- [ ] Are keys/routing keys tested when routing depends on them?
- [ ] Is serialization/deserialization tested with real serializers?
- [ ] Are acknowledgements/offsets tested when delivery guarantees matter?
- [ ] Are duplicates/redeliveries and idempotency tested?
- [ ] Is retry/DLQ topology tested when policy requires it?
- [ ] Are ordering requirements scoped precisely to partition/queue semantics?
- [ ] Are durable/persistent messages checked when needed?
- [ ] Are TLS/SASL/ACLs tested in an appropriate environment?
- [ ] Are broker image/config versions pinned?
- [ ] Are test data/topics/queues/consumer groups isolated for parallel runs?
- [ ] Is Test Binder PASS never substituted for broker integration evidence?
- [ ] Are stub messages never substituted for provider/producer verification?
- [ ] Does CI tier fast/slow tests and assign an owner for broker suites?
- [ ] Do reports separate consumer, producer, broker, and deployment evidence?

## 31. Conclusion

Message stubs, Spring Cloud Stream Test Binder, and Spring Cloud Contract Stub Runner enable fast, isolated, repeatable testing of consumer/producer message interactions. They excel at protecting payloads, headers, logical destinations, and event-handling logic. However, they do not replace real message brokers.

Kafka and RabbitMQ have distinct semantics for routing, partitions/queues, ordering, offsets/acknowledgements, retries, DLQs, persistence, replication, transactions, and security. Those behaviors require integration tests against real brokers or equivalent environments. A passing consumer test with stubs does not prove the producer emitted the message; a passing producer contract test through an in-memory verifier does not prove the broker stored or distributed the message.

**Use stubs/test binders for logic and contract interactions; use provider verification to check producer code; and use broker integration tests to verify transport and operations.** When CI/CD reports these three evidence streams separately, Java/Spring teams catch contract drift while protecting real messaging risks before release.
