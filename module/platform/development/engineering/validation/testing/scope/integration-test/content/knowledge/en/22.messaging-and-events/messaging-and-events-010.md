# Isolating Topics, Queues, and Cleaning Up Messages Between Tests

## 1. Problem: Stale Messages Break New Tests

A Spring Boot application receives `OrderCreated` events from Kafka, updates PostgreSQL, and sends notifications. Test A publishes event E1, checks that the producer send succeeded, and exits. Test B runs on the same topic and consumer group, sends E2, and expects the listener to handle exactly one event. However, E1 may not have been processed/offset-committed yet, or a copy may linger in a retry topic. As soon as B starts, it receives E1, causing wrong assertions, out-of-fixture data mutations, and flaky results.

With RabbitMQ, Test A can leave messages in `ready` or `unacked` state. When consumer A closes its channel without ACKing, the broker can redeliver them to Test B's consumer. Purging a queue before a test does not guarantee clearing in-flight deliveries or messages sitting in a dead-letter queue.

**Isolating messaging tests means managing every destination, reader identity, progress marker, in-flight event, and business side effect—not merely renaming a topic or deleting a few messages.**

This topic belongs to the **Messaging and Events** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module targets designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how Kafka topics/partitions/offsets/groups differ from RabbitMQ exchanges/queues/bindings/acks.
2. Choose isolation by broker, topic/queue, group, event ID, correlation ID, or tenant/resource fixture.
3. Understand what changing consumer groups, resetting offsets, purging queues, and deleting topics/queues do and do not accomplish.
4. Configure Testcontainers, Spring Kafka, and Spring AMQP so listeners only observe test-owned destinations.
5. Write asynchronous integration tests with explicit completion conditions and deadlines instead of sleeps.
6. Test duplicate deliveries, requeues, retries, DLQs, poison messages, and crash/commit boundaries.
7. Clean up test-owned resources accurately without breaking concurrent tests.
8. Capture diagnostic failure data so test suites run reliably in CI.

## 2. Why Can a Broker Running in Testcontainers Still Leak State?

Two test classes can share a broker container or a Spring `ApplicationContext`. If one class uses fixed topic `orders` and group `orders-handler`, another class can read leftover backlogs or compete for assignments.

~~~mermaid
sequenceDiagram
    participant A as Test A
    participant K as Kafka
    participant B as Test B
    A->>K: produce E1 to orders
    Note over A: A finishes before knowing listener processed E1
    B->>K: subscribe group G
    K-->>B: deliver E1
    B->>K: produce E2
    K-->>B: deliver E2
    Note over B: B expects one event, actually receives two
~~~

RabbitMQ shows a similar issue for different technical reasons:

~~~text
Test A → publish E1 → queue Q
Consumer A → receive E1 (unacked)
Consumer A closes channel → broker requeues E1
Test B → consumer B subscribes to Q
Broker → redelivers E1 before message E2
~~~

Passing alone yet failing across the full suite or in parallel is a symptom of **state contamination**. If the DB/Redis also lacks fixture ownership, stale messages leave persistent side effects long after the test ends.

### 2.1. Five Types of State to Manage

| Layer | Kafka | RabbitMQ | Question |
| --- | --- | --- | --- |
| Destination | Topic, partitions | Exchange, queue, bindings | Who owns this name? |
| Reader | Consumer group, assignment | Consumer, channel, queue | Are other consumers competing for messages? |
| Progress | Position and committed offsets | Ready, unacked, ACK/NACK | Are messages waiting or redelivering? |
| Failure path | Retry topics, dead-letter topic | Retry queues, DLX/DLQ | Where do failing messages sit? |
| Side effects | DB, cache, outbox, HTTP | DB, cache, outbox, HTTP | Do repeated events cause double mutations? |

Therefore, producer acknowledgment, consumer poll, listener invocation, and **business transaction commit** are distinct milestones. Tests must declare which milestone they measure.

## 3. Kafka Is a Log; RabbitMQ Is a Queue

| Feature | Kafka | RabbitMQ |
| --- | --- | --- |
| Publish target | Topic, partition chosen by key/partitioner | Exchange + routing key |
| Reading | Consumer group reads records from log | Consumer receives deliveries from queue |
| After processing | Records normally stay in log until retention/compaction | Successful ACK removes delivery from queue |
| Progress | Offset per group and topic-partition | Broker tracks ready/unacked |
| New reader | New group sets position via offset reset | New consumer can pull ready messages |
| Multiple readers | Different groups can read the same record | Separate queues bound to the same exchange receive copies |
| Cleanup | Delete topic, retention, fresh broker | Purge/delete queue, vhost, or fresh broker |

**Never treat a Kafka offset commit as a "delete message" command.** A record processed by group G1 can still be reread by group G2. Likewise, never apply Kafka replay semantics mechanically to RabbitMQ: an ACKed RabbitMQ message is normally gone from that queue.

### 3.1. `eventId` Is Not an Offset or Delivery Tag

- Kafka offsets locate a record inside **one topic-partition**; they are not global business event identifiers.
- RabbitMQ delivery tags belong to a channel and delivery; they are not durable event IDs.
- `eventId` must be generated by the producer with idempotency semantics per contract.
- `correlationId` traces one test run; it may equal or differ from `eventId`.
- Kafka message keys typically govern partition routing, not unique message identity.
- RabbitMQ `messageId` properties are only useful when publishers set them and consumers validate them per policy.

Tests should generate unique IDs and verify business state against them rather than inferring order from shared-broker IDs/offsets.

## 4. Pick the Isolation Level Matching the Risk

| Level | Isolation Scope | Pros | Limitations |
| --- | --- | --- | --- |
| Dedicated broker per class/suite | Kafka/RabbitMQ container | Minimal contamination from other suites | Startup cost, lifecycle |
| Dedicated Kafka topic + group | Separate log and offsets | Strong isolation in consumer flows | Topic creation/deletion |
| Dedicated RabbitMQ queue + binding | Separate message mailbox | No queue contention | Must clean up topology and DLQ |
| Dedicated RabbitMQ vhost | Exchanges, queues, permissions | Strong isolation on shared brokers | Needs vhost/user management |
| Dedicated Kafka group on shared topic | Independent offsets | No group contention | New group can still read old records |
| Dedicated event/correlation IDs | Independent business fixtures | Lightweight, fits multi-case runs | Does not stop consumers from seeing noise |
| Post-test purge/delete | Removes test-owned resources | Reduces leftover state | Races, async deletion, ownership tracking |

A pragmatic model for Spring listeners configured via startup topic properties is **one dedicated topic and group per test class/`ApplicationContext`**, with unique event IDs and DB rows per test method. If each method needs a different topic, you must manage listener/container binding/refresh accordingly; changing a property in `@BeforeEach` does not make an already-subscribed listener switch topics.

### 4.1. When Should a Dedicated Broker Be Provisioned?

Dedicated brokers make sense for tests breaking networks, restarting brokers, changing auth/ACLs, quotas, retention, or intentionally injecting poison messages that impact multiple consumers. When testing normal handlers, dedicated topics/queues on a test broker usually suffice as long as reader identities are never accidentally shared.

### 4.2. Naming Conventions

~~~text
runId:      8f2e6c7a
Kafka:      it.order-events.8f2e6c7a
Group:      it.order-consumer.8f2e6c7a
Kafka DLT:  it.order-events.8f2e6c7a.dlt

Rabbit exchange: it.order.exchange.8f2e6c7a
Rabbit queue:    it.order.queue.8f2e6c7a
Rabbit DLQ:      it.order.dlq.8f2e6c7a
Rabbit routing:  it.order.created.8f2e6c7a
~~~

UUIDs/suffixes contain no secrets, PII, or customer data. You can append a build ID/worker ID for diagnostics. Under parallel execution, **unique names and unique fixtures** matter far more than distinct test file names.

## 5. Kafka Offsets: Read Position and Record Existence Are Different Things

Kafka tracks:

- Log start offset: position of the earliest retained record.
- Log end offset: next offset at the tail of the partition.
- Consumer position: next offset a consumer instance will read.
- Committed offset: group checkpoint saved on the broker.
- Assignment: set of partitions currently owned by a consumer.

~~~text
Kafka topic T, partition 0:
  offset 0 -> E-old
  offset 1 -> E-1
  offset 2 -> E-2

Consumer group G1: committed offset 2
  → on resume, normally starts processing offset 2.

Consumer group G2: no offset yet
  earliest → may start from offset 0.
  latest   → starts at tail of log when initializing position.
~~~

### 5.1. Changing Groups Does Not Erase Old Records

If Test B uses a new group on a shared topic with `auto.offset.reset=earliest`, B can read all retained records from A. With `latest`, B can miss a newly sent message if the listener has not been assigned and initialized its position yet. `auto.offset.reset` never overrides an existing valid committed offset.

Therefore:

- A dedicated (empty) topic + dedicated group simplifies control.
- On shared topics, enforce assignment/seek barriers and explicit event filtering.
- Never toggle `latest`/`earliest` arbitrarily to mask flaky tests.

### 5.2. Seek-to-End Only Changes the Consumer's Position

`seekToEnd` does not delete topic data or other groups' offsets. It only updates a consumer's position for its assigned partitions. If a producer emits between assignment/seek or during rebalances, races still occur. Use explicit coordination and deadlines before sending.

### 5.3. Ordering Is Only Guaranteed Within a Partition

A multi-partition topic has no total order across partitions. If business rules require per-order-ID ordering, producers key by order ID and tests ensure identical keys route to the same partition under the config. Tests should never assert topic-wide order for messages with differing keys/partitions.

## 6. Configuring Spring Kafka with Dedicated Topics and Groups

Example for Spring Boot 3.x, Spring Kafka, and Testcontainers with compatible APIs. Maven fragment:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>kafka</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Manage versions via compatible Spring Boot/Testcontainers BOMs. `KafkaContainer` classes/packages and supported images change across versions; the example below uses the Testcontainers Kafka module with `org.testcontainers.kafka.KafkaContainer` and an Apache Kafka image.

### 6.1. One `KafkaContainer`, One Test Topic per Class

~~~java
@SpringBootTest
@Testcontainers
@Import(KafkaTopicTestConfig.class)
class OrderEventsKafkaIT {

    static final String RUN = UUID.randomUUID()
            .toString().replace("-", "");
    static final String TOPIC = "it.order.created." + RUN;
    static final String GROUP = "it.order.handler." + RUN;

    @Container
    static final KafkaContainer KAFKA =
            new KafkaContainer(
                DockerImageName.parse("apache/kafka:3.8.0"));

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
        registry.add("it.kafka.order-topic", () -> TOPIC);
        registry.add("it.kafka.group", () -> GROUP);
    }

    @Autowired KafkaTemplate<String, String> template;
    // Tests in section 7 (and later).
}
~~~

Include Testcontainers/JUnit/Spring Kafka/UUID imports matching the chosen API. `static @Container` lifecycles bind to the test class; if Spring caches the context across other classes after the container stops, the cached context holds a dead bootstrap address. For large suites, use a long-lived singleton container, Spring-managed lifecycle, or isolated contexts as appropriate.

### 6.2. Declare the Topic Before Listener Startup

~~~java
@TestConfiguration(proxyBeanMethods = false)
class KafkaTopicTestConfig {

    @Bean
    NewTopic orderTopic(
            @Value("${it.kafka.order-topic}") String name) {
        return TopicBuilder.name(name)
                .partitions(1)
                .replicas(1)
                .build();
    }
}
~~~

Spring property placeholders use the standard `${...}` syntax in saved code. Spring Kafka `KafkaAdmin` must be active and the broker ready to declare topics during context startup. Never rely on implicit broker auto-creation: it can apply unexpected partition counts or retention.

### 6.3. Listeners Also Use Dedicated Properties

~~~java
@Component
public class OrderCreatedListener {

    private final OrderEventHandler handler;

    public OrderCreatedListener(OrderEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${it.kafka.order-topic}",
        groupId = "${it.kafka.group}")
    public void onMessage(String payload) {
        handler.process(payload);
    }
}
~~~

The listener in this example is a real component-scanned bean. Ensure no other listener simultaneously subscribes to `orders.production` or a shared test topic by default. Inspect startup logs and registered listener container IDs when running full contexts.

### 6.4. Wait for Listener Readiness Before Sending

A started listener container does not guarantee partition assignment and position initialization have completed. When tests use a fresh group with `latest`, avoid sending events before assignment. Use `ContainerTestUtils.waitForAssignment` with `MessageListenerContainer` and expected partition count, or an appropriate readiness probe.

Even with a fresh empty topic and fresh group on `earliest`, readiness checks improve CI stability and clarify test preconditions.

## 7. RabbitMQ Topology Must Give Each Test Its Own Queue

A Kafka group differs from a RabbitMQ queue. An exchange can route to multiple queues, yet **two consumers on the same queue** normally split deliveries rather than receiving independent copies.

~~~mermaid
flowchart LR
    P[Producer] --> X[Exchange order.events]
    X -- created --> QA[Queue test A]
    X -- created --> QB[Queue test B]
    QA --> CA[Consumer A]
    QB --> CB[Consumer B]
    QA -- dead letter --> DLX[Dead letter exchange]
    DLX --> DLQ[DLQ test A]
~~~

If Test B must be isolated from A, give B its own queue (and matching routing/binding). If both queues bind to the same exchange and routing key, **each queue can receive A's messages**; separate queues prevent competing consumption, yet do not prevent receiving traffic outside the scenario. For complete isolation, use dedicated exchanges/routing keys or dedicated vhosts.

### 7.1. Ready, Unacked, and DLQ Are Different Places

| State | Meaning | Removed by Purge? |
| --- | --- | --- |
| Ready | Message awaiting consumer | Purge usually removes |
| Unacked | Message delivered, unacknowledged | **Not** cleared by purge alone |
| Requeued | Delivery NACKed/rejected/connection closed | May return to ready |
| DLQ | Message dead-lettered via exchange | Purging main queue does not clear DLQ |
| Retry/delay | Message waiting in TTL/delay queue | Purging main queue may not clear |

A queue with `ready = 0` can still have unacked or delayed messages waiting to return. When a test shuts down a listener, the broker can requeue unacked messages for the next test to receive.

### 7.2. Exclusive, Auto-Delete, and Non-Durable Differ

- Exclusive queues bind to one connection; suitable for temporary reply queues, unusable across multiple app connections.
- Auto-delete queues delete when the last consumer leaves per broker semantics and only if at least one consumer existed; not an automatic `@AfterEach`.
- Non-durable queues do not survive broker restarts, yet persist across test methods while the broker stays running.
- Durable queues retain declarations across restarts; message durability also depends on message properties and queue type.

For test-owned queues, manage lifecycle explicitly and verify deletion rather than expecting a flag to handle all cleanup.

## 8. When to Use a RabbitMQ Virtual Host?

A RabbitMQ vhost isolates exchanges, queues, bindings, and permissions by namespace. On a shared broker serving multiple suites, a per-run vhost prevents name collisions even when two teams both use queue `order.created`.

However:

- Creating/deleting vhosts requires management/admin credentials and permissions.
- Deleting a vhost destroys **every** resource inside it; only delete test-owned vhosts.
- Spring connection factories must target the exact vhost before listener startup.
- DLQs, retry queues, publisher confirms/returns, and topology recovery must be declared inside the right vhost.
- Never delete topology on the default `/` vhost if the broker is shared.

Inside a dedicated per-class broker container, unique queues/exchanges usually suffice; separate vhosts may add unnecessary overhead.

## 9. Spring AMQP + RabbitMQ Testcontainers: Truly Test-Owned Queues

In RabbitMQ, creating a unique queue is only step one; bindings and exchanges must also be controlled. The example below uses one `RabbitMQContainer` per test class with dedicated exchange/queue/routing key names.

### 9.1. Dependencies

Maven fragment for Spring Boot 3.x and Testcontainers:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Select versions via compatible dependency management. Testcontainers RabbitMQ provides `RabbitMQContainer`; check APIs/artifact versions against your actual project.

### 9.2. `DynamicPropertySource` for RabbitMQ

~~~java
@SpringBootTest
@Testcontainers
@Import(RabbitTopologyITConfig.class)
class OrderEventsRabbitIT {

    static final String RUN = UUID.randomUUID()
            .toString().replace("-", "");
    static final String EXCHANGE = "it.order.exchange." + RUN;
    static final String QUEUE = "it.order.queue." + RUN;
    static final String ROUTING = "it.order.created." + RUN;

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-alpine"));

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                RABBIT::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                RABBIT::getAdminPassword);

        registry.add("it.rabbit.exchange", () -> EXCHANGE);
        registry.add("it.rabbit.queue", () -> QUEUE);
        registry.add("it.rabbit.routing", () -> ROUTING);
    }

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitAdmin rabbitAdmin;
}
~~~

Across Testcontainers versions, credential getters or container configuration may vary; use your version's real API. The example uses test container credentials, **never** production secrets.

### 9.3. Spring Declarations: Exchange, Queue, Binding

~~~java
@TestConfiguration(proxyBeanMethods = false)
class RabbitTopologyITConfig {

    @Bean
    DirectExchange orderExchange(
            @Value("${it.rabbit.exchange}") String name) {
        return new DirectExchange(name, false, false);
    }

    @Bean
    Queue orderQueue(
            @Value("${it.rabbit.queue}") String name) {
        return QueueBuilder.nonDurable(name).build();
    }

    @Bean
    Binding orderBinding(
            Queue orderQueue,
            DirectExchange orderExchange,
            @Value("${it.rabbit.routing}") String key) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange).with(key);
    }

    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory factory) {
        return new RabbitAdmin(factory);
    }
}
~~~

Spring Boot may auto-configure `RabbitAdmin`/`AmqpAdmin`, so **do not define duplicate or conflicting beans** if the context already has an admin. This snippet illustrates declarations to adapt to your project's auto-configuration. Auto-declaration works only when admin/context is wired properly; verify readiness/bindings before publishing.

### 9.4. Listener Subscribes Only to the Test's Queue Property

~~~java
@Component
public class OrderRabbitListener {

    private final OrderEventHandler handler;

    public OrderRabbitListener(OrderEventHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(queues = "${it.rabbit.queue}")
    public void onMessage(String json) {
        handler.process(json);
    }
}
~~~

Ensure the listener factory/converter is configured to handle String/JSON as expected. If production has additional listeners outside the scenario, they may also start under `@SpringBootTest` and trigger network or message side effects. Restrict listener topology via test profiles/configs.

### 9.5. Sending Messages to a Dedicated Exchange

~~~java
String eventId = UUID.randomUUID().toString();
String payload = """
    {"eventId":"%s","orderId":"%s"}
    """.formatted(eventId, orderId);

rabbitTemplate.convertAndSend(
    EXCHANGE,
    ROUTING,
    payload);
~~~

`RabbitTemplate.convertAndSend` does not guarantee the message routed to a queue or that the handler ACKed it. In RabbitMQ, to prove publish-to-queue, enable publisher confirms/returns with mandatory flag as appropriate and verify bindings and business outcomes. Never call `purge` right after `convertAndSend` and claim the handler processed it.

## 10. Kafka Listener Business Transactions and Idempotency

Isolation does not only avoid stale messages; it also lets you observe duplicate delivery accurately. Kafka commonly yields at-least-once behavior along processing paths with database side effects: if the DB commits while the offset has not committed, an event can be reread.

### 10.1. SQL Schema for an Event-Processing Consumer

~~~sql
CREATE TABLE processed_order_events (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    last_event_id UUID NOT NULL,
    state VARCHAR(30) NOT NULL
);
~~~

`processed_order_events.event_id` is the idempotency ledger. In real systems, decide `eventId` scope (e.g., domain-wide vs per producer/tenant), retention, and ledger lifecycle. Never hardcode the same `eventId` across all tests.

### 10.2. Handler Updating Ledger and Projection in One DB Transaction

~~~java
@Service
public class OrderEventHandler {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderEventHandler(
            JdbcTemplate jdbc,
            ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public void process(String json) {
        OrderCreated event = readEvent(json);

        int inserted = jdbc.update("""
            INSERT INTO processed_order_events(event_id)
            VALUES (?)
            ON CONFLICT (event_id) DO NOTHING
            """, event.eventId());

        if (inserted == 0) {
            return; // Repeated delivery creates no new business effect.
        }

        jdbc.update("""
            INSERT INTO order_projection(
                order_id, last_event_id, state)
            VALUES (?, ?, 'CREATED')
            ON CONFLICT (order_id)
            DO UPDATE SET
                last_event_id = EXCLUDED.last_event_id,
                state = EXCLUDED.state
            """, event.orderId(), event.eventId());
    }

    private OrderCreated readEvent(String json) {
        try {
            return mapper.readValue(json, OrderCreated.class);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                "Invalid OrderCreated JSON", ex);
        }
    }
}

public record OrderCreated(UUID eventId, UUID orderId) {}
~~~

This Java example needs imports for `JdbcTemplate`, `ObjectMapper`, `JsonProcessingException`, `@Transactional`, and `UUID`. When business logic includes event versions, tenants, and complex state transitions, validate event schemas, ordering, and tenant context; this snippet only illustrates an idempotency ledger.

**Transaction note:** `@Transactional` on the handler works only when the listener invokes a **Spring-proxied bean**. Never self-invoke `this.process(...)` inside the same bean and assume the annotation creates a DB transaction.

### 10.3. Why Must the Idempotency Ledger Share the Same Transaction?

Anti-pattern:

~~~text
T1: INSERT processed_event COMMIT
T2: begin UPDATE business projection
T3: crash before UPDATE
Replay: eventId already exists → skip → business effect lost
~~~

Better: ledger insert and business update commit/roll back in the same PostgreSQL transaction. If the handler fails mid-way, the transaction rolls back the ledger too, allowing retried events to reprocess.

### 10.4. Committing Offset After DB Commit Does Not Turn DB + Kafka into XA

In typical flows:

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant L as Listener
    participant DB as PostgreSQL
    K-->>L: Poll event E1
    L->>DB: BEGIN + ledger INSERT + projection UPDATE
    DB-->>L: COMMIT
    L->>K: Offset commit / ACK per container policy
    Note over L,K: Crash before ACK → E1 may be redelivered
~~~

Spring Kafka provides various ack modes, transactions/error handlers, and retry semantics per configuration. **Never equate** DB `@Transactional` with Kafka transactions; inspect the actual listener container configuration. Idempotency tolerates duplicate deliveries, rather than replacing isolation between tests.

## 11. Kafka Integration Test: Observing Processing Through Real PostgreSQL

Add a PostgreSQL Testcontainer to observe consumer side effects. A Kafka test running only `Mockito.verify(handler)` proves neither real DB commits, serialization, nor consumer retries.

### 11.1. Dual Kafka + PostgreSQL Infrastructure

In `OrderEventsKafkaIT`, add:

~~~java
@Container
static final PostgreSQLContainer<?> POSTGRES =
    new PostgreSQLContainer<>("postgres:16-alpine");

@DynamicPropertySource
static void databaseProps(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
            POSTGRES::getJdbcUrl);
    registry.add("spring.datasource.username",
            POSTGRES::getUsername);
    registry.add("spring.datasource.password",
            POSTGRES::getPassword);
}

@Autowired JdbcTemplate jdbc;
~~~

Spring supports multiple static `@DynamicPropertySource` methods on one test class when configured properly. Migrations must create `processed_order_events`/`order_projection`, and the listener must subscribe only to the test topic. Both containers must be ready before context startup; if Spring context cache reuses a stopped container, subsequent tests hit connection refused.

### 11.2. Send Message and Await Business Condition

~~~java
@Test
void eventIsConsumedAndCommitted() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String json = """
        {"eventId":"%s","orderId":"%s"}
        """.formatted(eventId, orderId);

    template.send(TOPIC, orderId.toString(), json)
            .get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            String state = jdbc.queryForObject("""
                SELECT state FROM order_projection
                WHERE order_id = ?
                """, String.class, orderId);
            assertThat(state).isEqualTo("CREATED");

            Integer ledgerCount = jdbc.queryForObject("""
                SELECT COUNT(*) FROM processed_order_events
                WHERE event_id = ?
                """, Integer.class, eventId);
            assertThat(ledgerCount).isEqualTo(1);
        });
}
~~~

This snippet assumes `OrderEventsKafkaIT` provides `template`/`jdbc` and Awaitility/AssertJ imports, Kafka String serializers/deserializers, created topic, and subscribed listener. Right after sending, `queryForObject` may throw `EmptyResultDataAccessException` before the listener inserts; Awaitility `untilAsserted` retries assertions/errors per config, though check exception types to avoid masking real errors like missing schemas. A steadier approach queries `COUNT(*)` first, then queries `state` once the row exists.

### 11.3. Do Not Assert Immediately After Producer ACK

~~~java
template.send(TOPIC, key, json).get(10, TimeUnit.SECONDS);
assertThat(jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_projection WHERE order_id=?",
        Integer.class, orderId)).isEqualTo(1);
~~~

This has a race: producer completion does not mean the consumer committed PostgreSQL. Tests can fail on slow CI even when the app works. Use bounded polling on a **business-meaningful outcome**, not fixed sleeps.

### 11.4. Testing Idempotency and Replay

Send two records with the same `eventId`:

~~~java
template.send(TOPIC, orderId.toString(), json)
        .get(10, TimeUnit.SECONDS);
template.send(TOPIC, orderId.toString(), json)
        .get(10, TimeUnit.SECONDS);
~~~

Only after confirming both deliveries were observed by the listener should ledger row count equal 1 and the projection show zero duplicate business effects. **Asserting `count=1` right after the second send is insufficient**: the duplicate may still be pending. Use a test-specific attempt counter/completion probe, listener instrumentation, or verify the consumer advanced past both records before final assertions. Never use a global listener invocation count if multiple tests share a topic.

### 11.5. When Using a Kafka DLT

If the listener uses `DeadLetterPublishingRecoverer` or retry-topic configurations, ensure DLT/retry topics also have unique names per test. Spring Kafka `@RetryableTopic` can generate retry/DLT destinations per naming strategy; never assume only the main topic must be unique.

Poison-message tests must verify:

1. Failing message retries per exact max attempts/backoff.
2. Message lands in the **test-owned DLT** once exhausted.
3. Main topic consumer does not stall indefinitely.
4. No stale failure records from prior tests appear in the new DLT.
5. Main/retry/DLT topics are cleaned up by owner when sharing a broker.

## 12. RabbitMQ Integration Test: From Queue to DB Outcome

A RabbitMQ listener with default ack mode normally ACKs when the handler method returns cleanly, depending on Spring AMQP container configuration. If the method throws, error handler/requeue/DLX behavior varies by `defaultRequeueRejected`, retry advice, manual vs AUTO ack, and message converter.

### 12.1. Publish and Await DB Effect

~~~java
@Test
void rabbitMessageIsProcessed() {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String json = """
        {"eventId":"%s","orderId":"%s"}
        """.formatted(eventId, orderId);

    rabbitTemplate.convertAndSend(
        EXCHANGE, ROUTING, json);

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*) FROM processed_order_events
                WHERE event_id=?
                """, Integer.class, eventId);
            assertThat(count).isEqualTo(1);
        });
}
~~~

This example assumes `OrderEventsRabbitIT` also configures PostgreSQL Testcontainers, `JdbcTemplate`/migrations, and the real handler from section 10. If only RabbitMQ container is present, swap the DB probe for a suitable test-owned app state/probe, without claiming DB transactions were verified.

### 12.2. Queue `ready=0` Does Not Mean Processing Succeeded

When a consumer pulls a message, ready count drops, yet the message may remain unacked or the handler may hang. Tests should rely on business outcomes/ack evidence matching the scenario. RabbitMQ Management API distinguishes ready/unacked counts; passive queue declaration normally returns only ready message count, which is insufficient to prove zero in-flight messages remain.

### 12.3. Publisher Confirms and Unroutable Messages

If an exchange lacks a matching binding, `convertAndSend` may finish cleanly on the publisher side while the message never reaches the expected queue. To guard routing, enable publisher confirms/returns with mandatory flag or assert queue/handler outcomes. Never see an empty queue and conclude the message was ACKed; it may never have routed to the queue at all.

## 13. Cleaning Up Kafka Properly

Three options based on ownership.

### 13.1. Disposable Broker: Container Teardown Is the Final Cleanup

If `KafkaContainer` belongs to a single class and every test inside uses dedicated topics/groups, stopping the container after the class removes all Kafka data in that disposable container. This is the simplest option when brokers are not reused/shared in CI.

Even before the container stops, still:

- Wait for processing of events being asserted.
- Stop listeners/producers cleanly per lifecycle.
- Clean up test DB/Redis fixtures (if other dependencies outlive the container).
- Avoid leaving background async tasks trying to reconnect to a stopped container.

### 13.2. Shared Broker: Delete Only Owned Topics

Procedure:

~~~text
1. Stop test-owned publishers and background schedulers.
2. Wait for in-flight processing/offset commits/DB effects per contract.
3. Stop owned Kafka listener containers.
4. Close test-owned producers/consumers.
5. Delete exact owned main topic, retry topics, and DLT by name.
6. Await delete completion and metadata disappearance with a deadline.
7. Clean up owned consumer groups if genuinely needed and APIs allow.
8. Never touch shared topics/groups.
~~~

With `AdminClient`:

~~~java
try (AdminClient admin = AdminClient.create(adminProperties)) {
    admin.deleteTopics(List.of(ownedTopic, ownedDlt))
            .all().get(20, TimeUnit.SECONDS);
}
~~~

This fragment uses `adminProperties`, `ownedTopic`, and `ownedDlt` established in test scope. Verify the topics are genuinely test-owned and exist; if broker policies forbid deletion, surface the failure explicitly. Topic deletion is asynchronous across metadata/replicas; verify removal via `listTopics`/`describeTopics` with bounded polling before reusing names. Never delete production/shared topics based on vague prefix matching.

### 13.3. Retention Is Not Immediate Cleanup

Setting a short retention eventually ages out records, yet Kafka log retention/compaction runs asynchronously and does not wipe cleanly between two `@Test` methods. Never write tests relying on "sleep N seconds for Kafka to clean itself".

### 13.4. Never Delete a Real Service's Consumer Group

`deleteConsumerGroups` and `alterConsumerGroupOffsets` can cause other services to replay or skip records. Use them only for test-assigned groups; APIs require inactive groups and permissions. Often, using unique groups and letting broker retention age out metadata suffices without immediate deletion.

## 14. Cleaning Up RabbitMQ Properly

### 14.1. Why Purging a Queue May Not Be Enough

~~~text
Q holds 1 ready message, 1 unacked message.
Test calls purge(Q) → ready message deleted.
Consumer channel closes → unacked message requeued.
Q has a ready message again after purge.
~~~

Purging clears only ready messages per semantics; it does not stop other producers from publishing, cancel active deliveries, or clear separate DLQs/retry queues. Before purging/deleting, stop **test-owned producers and consumers** and let in-flight work settle.

### 14.2. Deleting Owned Queues/Exchanges After Stopping Consumers

Example using Spring `RabbitAdmin`:

~~~java
listenerContainer.stop(); // Owned listener only.

rabbitAdmin.purgeQueue(ownedQueue, false);
rabbitAdmin.deleteQueue(ownedQueue);
rabbitAdmin.deleteExchange(ownedExchange);
~~~

In this fragment, `listenerContainer` must be the test's own listener and `ownedQueue`/`ownedExchange` must be created by the test. `purgeQueue(name, false)` behavior/overloads vary by Spring AMQP version; if deleting the queue right after, purging may be redundant. If dedicated DLQs, retry queues, and DLXs exist, clean them up in proper order and never delete another test's shared DLX.

Deleting a RabbitMQ queue normally removes both its messages and its bindings. Confirm the topology vanished if suites reuse names, especially when auto-declaration/recovery can recreate queues.

### 14.3. Auto-Delete Is Not an `@AfterEach` Contract

An auto-delete queue deletes itself when its last consumer leaves, yet that depends on whether a consumer ever attached, connection state, and broker semantics. It does not guarantee the queue disappears right when a test method ends, nor does it clean up separate DLQs/exchanges. For test isolation, use unique resources + explicit test-controlled lifecycles.

### 14.4. Delete a Vhost Only When the Test Owns the Whole Vhost

If each run creates a dedicated vhost holding all its clients/queues/exchanges, deleting the vhost is an effective namespace cleanup. However, never delete the default/shared vhost or any vhost holding external resources. Verify admin permissions and disable connection auto-recovery before deletion so clients do not recreate topology during teardown.

## 15. Completion Signals: Producer Ack, Consumer Ack, and DB Commit

A messaging integration test must distinguish five milestones:

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant B as Broker
    participant L as Listener
    participant D as Database
    T->>B: Publish event E
    B-->>T: Producer ack / confirm
    B-->>L: Deliver E
    L->>D: BEGIN / business write
    D-->>L: COMMIT
    L-->>B: Offset commit / ACK
    T->>D: Query committed outcome E
    D-->>T: Expected state
~~~

**Which milestone proves what?**

| Milestone | Proves | Does Not Prove |
| --- | --- | --- |
| Producer `send` returned | Client API queued the operation | Broker received event |
| Kafka send future/producer ack | Broker accepted record per `acks` policy | Consumer processed it |
| Rabbit publisher confirm | Broker accepted publish per confirm semantics | Matching queue exists / consumer ACKed |
| Listener invoked | Handler received delivery | Database committed or succeeded |
| DB row committed | Database side effect succeeded | Broker offset/ACK committed |
| Kafka offset commit / Rabbit ACK | Reader reported delivery done per policy | Downstream HTTP/other stores converged |
| Business outcome + idempotency | Test's business condition satisfied | Entire log/queue permanently clean |

With Kafka at-least-once or RabbitMQ redelivery, **successful message processing** usually also requires duplicate protection. Tests must not assume exactly-once across both broker and PostgreSQL without supporting protocol/transaction design.

### 15.1. Do Not Use Sleep as a Readiness Check

~~~java
Thread.sleep(2000);
assertThat(jdbc.queryForObject(...)).isEqualTo(...);
~~~

Broker latency, consumer group assignment, CI load, and DB pools vary. Use readiness checks at startup and bounded polling on business outcomes after publishing.

### 15.2. Polling Must Also Be Read-Only

If assertion polling accidentally consumes directly from the same queue/group as the service listener, the test **steals messages from the consumer under test**, causing wrong passes/failures. Probe database state, test-owned metrics, or an observer with its own group/queue. Remember a fresh Kafka observer group may read the whole topic; a RabbitMQ observer needs its own queue or management API—never call `basicGet` on the service's queue just to "peek".

## 16. Message Identity and Fixtures Are the Second Layer of Isolation

Even with dedicated topics/queues, each test should use:

~~~java
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();
~~~

`eventId` serves idempotency; `orderId` queries business state; `correlationId` links logs/traces and scenario assertions. When multi-tenant, add a test-owned tenant ID and verify handlers reject cross-tenant messages.

A helpful fixture layout:

~~~text
Test CreateOrderEvent:
  owned Kafka topic: it.order.created.<classRun>
  owned consumer group: it.order.handler.<classRun>
  eventId: E-a
  orderId: O-a
  expected DB projection: O-a CREATED
  expected outbox: none

Test DuplicateOrderEvent:
  same class topic and group
  eventId: E-b, sent twice
  orderId: O-b
  expected ledger: 1 row E-b
  expected projection: 1 row O-b
~~~

Clean up by IDs, not across all rows:

~~~sql
DELETE FROM order_projection
WHERE order_id = :ownedOrderId;

DELETE FROM processed_order_events
WHERE event_id = :ownedEventId;
~~~

If the handler is still processing/retrying after cleanup, it may reinsert deleted rows. Therefore, **wait for in-flight processing to finish before cleanup**, or isolate disposable environments with stopped listeners and controlled ownership.

## 17. Spring TestContext Cache and Broker Lifecycle

A classic CI failure:

~~~text
Class A:
  @Container KafkaContainer starts on port P
  Spring context creates Kafka consumers/producers pointing to P
  Class A ends → container stops

Class B:
  Spring TestContext cache hit (reuses old context)
  Kafka listeners still point to stopped port P
  Connection refused, infinite retries
~~~

When using `@DynamicPropertySource`, values tied to static containers and context caching may need separation across classes. Strategies:

1. Containers managed by Spring/application test context with aligned lifetime.
2. Singleton broker container shared by a set of contexts, shut down after all finish.
3. Dedicated test class/context using `@DirtiesContext` intentionally when the container stops per class.
4. Avoid running two contexts on the same topic/group unless intentionally testing competition.

Never use `@DirtiesContext` as a way to wipe messages or fixtures; it only affects the Spring context cache.

### 17.1. Listener Auto-Start

`@KafkaListener` and `@RabbitListener` can auto-start when the Spring context refreshes. For tests configuring topics/queues beforehand, ensure Spring properties, admin declarations, and broker readiness exist before listener startup.

When tests want explicit listener control:

~~~text
Set listener autoStartup=false in test profile.
Start broker and declare topology.
Start selected listener container.
Wait for assignment/subscription readiness.
Publish owned event.
Wait for business outcome.
Stop selected listener container.
~~~

This is a general pattern; exact configs and APIs differ between Kafka and RabbitMQ. **Never stop the entire `RabbitListenerEndpointRegistry` or `KafkaListenerEndpointRegistry`** if the context is shared with parallel tests, unless the whole class/suite genuinely owns its lifecycle.

## 18. Dead-Letter, Retry, and Poison Messages Need Dedicated Destinations

Negative tests frequently emit invalid schemas, missing fields, or trigger DB constraint failures. Without isolated retry/DLT resources, failing messages can:

- Continuously redeliver and slow down all tests.
- Land in a shared DLQ, surprising unrelated tests.
- Return to the main queue after retry delay right while another test runs.
- Poison a partition/rebalance and stall listeners.
- Get picked up by another deployment's consumer if topic/queue names are shared.

### 18.1. Kafka Retry Topics and DLT

Spring Kafka retry/DLT naming can derive from the main topic, suffix, attempt count, delays, and concurrency. Even with a unique main topic, verify **all generated retry/DLT topics are unique too**. If the app uses one hardcoded DLT `orders.dlt`, independent tests can still leak through that DLT.

Test structure:

~~~text
Given:
  Test-owned main topic and DLT, listener ready.
  Event E-invalid with unique eventId.
When:
  Produce E-invalid.
Then:
  Listener retries right max attempts/backoff.
  Event is published to owned DLT.
  Main consumer does not block infinitely.
  DB has zero invalid business writes.
Finally:
  Stop listener + DLT consumer, clean up owned topics/DB.
~~~

Merely verifying an exception does not prove the event reached the DLT. Use a DLT observer with a separate group and `eventId` filtering or matching Spring Kafka test utilities, without competing for offsets with the production handler group.

### 18.2. RabbitMQ Retry/DLQ

A queue can configure a dead-letter exchange and TTL:

~~~text
Main queue Q
  error → dead-letter exchange DLX
  route → retry queue QR
  TTL expires → route back to Q
  after final failure → DLQ
~~~

Exact behavior depends on RabbitMQ policies, TTLs, quorum-queue `delivery-limit`, reject/requeue flags, and application retry settings; **never assume** every NACK lands in the DLQ. Name `Q`, `QR`, `DLQ`, and `DLX` with the same test run ID; during cleanup, stop publishers/consumers and clean up retry + DLQ as well, not just the main queue.

### 18.3. Never Reuse Poison Messages Across Tests

If Test A sent a poison record to test DLT, Test B should not share that destination to verify happy paths. Separate topics/queues/classes or clear ownership scopes. A clean negative test prepares its own poison event, proves handling, and cleans up the state it created.

## 19. Verifying Messages Are Not Misconsumed Between Two Tests

### 19.1. Kafka: Isolation by Topic and Group

~~~text
Test A:
  topic T-A, group G-A
  eventId E-A, order O-A
  expect projection O-A CREATED

Test B:
  topic T-B, group G-B
  eventId E-B, order O-B
  expect projection O-B CREATED

Negative assertions:
  Listener A never processed E-B.
  Listener B never processed E-A.
  No business side effects outside owned order IDs.
~~~

If you only assert projection `O-A` exists, the test can pass even if listener A mistakenly processed `E-B`. Use test-owned attempt probes or database event ledgers keyed by `eventId` to catch unexpected processing. Never rely on a global listener count when the context hosts multiple listeners.

### 19.2. New Kafka Group on an Old Topic

A test can intentionally create a **dedicated topic with `E-old`**, then create group `G-new` with `auto.offset.reset=earliest` and observe it receiving `E-old`. This is a negative demonstration: **a new group does not create an empty log**. Never run this on a real service's topic; delete the owned topic/broker container afterward per lifecycle.

### 19.3. RabbitMQ: Dedicated Queues Can Still Share Input Messages

If `Q-A` and `Q-B` bind to the same exchange `X` with the same routing key `order.created`, publishing to `X` delivers to **both queues**. Dedicated queues avoid competing consumption, yet do not automatically isolate inputs. For independence, use dedicated exchanges, unique routing keys, or test-owned vhosts; to test fan-out, assert intentionally that both receive copies.

## 20. Cleanup Must Stop Producers/Consumers Before Deleting Resources

A wrong teardown sequence creates new races:

~~~text
T1: Test A purges/deletes queue.
T2: Outbox publisher still running → publishes E1.
T3: RabbitAdmin redeclares queue on reconnect.
T4: Test B starts → receives leftover E1.
~~~

### 20.1. Kafka Teardown Sequence

1. Stop schedulers, outbox relays, and test producers belonging to the scenario.
2. Await business outcomes and in-flight deliveries under test.
3. Stop the exact owned Kafka listener containers.
4. Close test-owned producers/consumers without leaving background retries.
5. On shared brokers, delete the **exact** owned main/retry/DLT topics.
6. Wait for topic deletion/metadata disappearance with a bounded deadline.
7. Clean up DB/Redis fixtures by `eventId`/`orderId`.
8. Close context/broker per ownership.

In tests intentionally building backlogs, step 2 may use an alternate policy condition rather than waiting forever. Preserve both primary failure causes and cleanup exceptions if teardown errors.

### 20.2. RabbitMQ Teardown Sequence

1. Stop publishers and dispatchers.
2. Await or cancel in-flight work with a timeout.
3. Stop owned listener containers/channels.
4. Inspect ready/unacked counts if needed for diagnostics.
5. Delete owned queue, retry queues, DLQ, and bindings.
6. Delete owned exchanges/DLX or entire vhost **only if test-owned**.
7. Clean up DB/Redis and close connections/context per lifecycle.

A queue holding unacked messages when a channel closes can requeue before deletion. Never run `purge` while consumers remain active and treat that as a clean barrier between two tests.

### 20.3. Cleanup Inside `finally`

~~~java
@Test
void ownedScenario() {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    try {
        publishOwnedEvent(eventId, orderId);
        awaitExpectedBusinessOutcome(eventId, orderId);
    } finally {
        stopOwnedBackgroundWork();
        cleanupOwnedData(eventId, orderId);
    }
}
~~~

These methods are pseudocode representing the test's contract. If the listener is shared across parallel tests, `stopOwnedBackgroundWork()` **must never** stop the global registry indiscriminately. Cleaning up the DB before stopping the listener allows the handler to reinsert rows after deletion.

## 21. Retention, TTL, and Expiration Are Not Cleanup Commands

### 21.1. Kafka Retention

`retention.ms`, `retention.bytes`, and compaction cap stored data per storage policy, yet log cleanup runs asynchronously by segments. Setting `retention.ms=5000` and sleeping 5 seconds **does not guarantee** an empty topic for the next test.

### 21.2. RabbitMQ Message TTL and Queue Expiration

Message TTL can expire messages and dead-letter them to another queue instead of vanishing. Queue expiration governs queue lifecycle under broker rules, not `@AfterEach` cleanup. Expiry tests need test-owned queues, small controlled TTLs, explicit deadlines, and assertions on routing/DLQ per topology.

### 21.3. Cleanup Timing Belongs to Test Ownership

If each class owns a disposable broker container, container teardown is final broker cleanup. On shared brokers, explicitly delete owned topics/queues. **Never rely on retention/TTL to guarantee test isolation between two consecutive methods.**

## 22. Parallel Execution: Avoid Unintended Group/Queue Contention

| Configuration | Parallel Safety | Watch Out For |
| --- | --- | --- |
| Dedicated broker container per class | High when configured right | Docker resources/startup |
| Shared Kafka broker, per-class topic+group | Fairly high | Admin cleanup and context lifecycle |
| Shared RabbitMQ broker, dedicated vhost | Fairly high | Permissions, deleting right vhost |
| Shared Kafka topic, shared group | Low | Group rebalances and partition assignments |
| Shared RabbitMQ queue with multiple consumers | Low | Competing consumers |
| Shared topic/queue, distinct `eventId` | Conditional | Consumers still see noise |
| Poison tests sharing retry/DLT | Low | Retry loops/late deliveries |
| Single class with one listener, per-method IDs | Possible | Completion and no-side-effect assertions |

A single-partition Kafka topic is assigned to at most one consumer in the same group at a time. If Test B expects listener B to receive an event while listener A in the same group holds the partition, B can time out even with a healthy broker. In RabbitMQ, sharing a queue delivers messages to any attached consumer without promising copies to each.

When a topology cannot support parallel isolation, running that suite sequentially is pragmatic—still maintain dedicated IDs and cleanup.

## 23. Tenants, Security, and Synthetic Event Payloads

Message fixtures must never contain real customer data or secrets. Example:

~~~json
{
  "eventId": "8ef0583e-f138-47f3-83ba-2a50a42e1c5b",
  "tenantId": "f2b1b931-f654-49c1-882c-4a1181a9d0b0",
  "orderId": "ed3b57e5-5f85-4b32-96a5-f4ecb5548782",
  "customerEmail": "customer@test.invalid",
  "eventType": "OrderCreated"
}
~~~

Handlers running with elevated service credentials must still enforce tenant scope from trusted sources: a `tenantId` inside the payload does not prove the producer was authorized for that tenant. Test cross-tenant misrouting against the DB using distinct tenant IDs. Never use production brokers/credentials as defaults; inject Testcontainers bootstrap URLs/AMQP hosts in test properties and fail if missing.

If handlers call HTTP, email, or payment providers after broker delivery, broker isolation alone does not block those external side effects. Use local HTTP stubs or network egress denial per test scope.

## 24. Diagnosing Failures Using Real Broker State

| Symptom | Suspect | Data to Collect |
| --- | --- | --- |
| Kafka receives `E-old` | Fresh group `earliest` + shared topic | Topic, partition, offset, group |
| Send succeeds yet DB unchanged | Consumer not ready/uncommitted | Assignment, listener logs, DB |
| Kafka event processed twice | At-least-once replay, producer duplicate | Event ID, offset, DB ledger |
| Rabbit queue `ready=0` yet test fails | Unacked or unroutable message | Management counts, bindings, DB |
| Rabbit purge ran yet `E1` returns | In-flight unacked requeued | Channel/consumer lifecycle |
| Rabbit `Q-A` receives `B`'s message | Shared exchange/routing key | Exchange bindings |
| Poison message hangs suite | Infinite retry/requeue loop | Retry/DLT/DLQ config |
| DLT holds another test's message | Shared dead-letter destination | DLT name, `eventId` |
| Deleted Kafka topic still visible | Async deletion/metadata propagation | Admin future, topic metadata |
| Passes alone, fails in full suite | Shared ID/topic/group/context | Resource ownership |
| Consumer connects to dead port | TestContext reused stopped container | Container/context lifetime |
| Deleted queue reappears | Auto-declare/recovery still active | `RabbitAdmin`/listener lifecycle |
| Test offset reset impacts other app | Shared consumer group | Group ownership and admin audit |
| Handler writes DB twice | Missing idempotency/split transactions | Event ledger, DB commits |
| CI hangs at end | Unstopped listeners/executors | Thread dump, in-flight operations |

### 24.1. Logging with Correlation IDs

Kafka:

~~~text
run=it-42 topic=it.orders.a1 partition=0 offset=12
group=it.handler.a1 eventId=E1 orderId=O1
phase=listener-received
phase=db-commit
phase=offset-commit-attempt
~~~

RabbitMQ:

~~~text
run=it-42 queue=it.orders.a1 deliveryTag=23
redelivered=true eventId=E1 orderId=O1
phase=listener-received
phase=ack
~~~

Never log raw credentials, real customer emails, or full sensitive payloads. Logs should identify which message, which consumer, which transaction, and when ACK/commit occurred.

## 25. Readiness and Deadlines in CI

| Milestone | Real Condition | How to Observe |
| --- | --- | --- |
| Broker ready | Kafka/RabbitMQ accepts connections | Testcontainers wait/health |
| Kafka topic ready | Topic has valid partitions | Admin create/describe result |
| Kafka consumer ready | Partitions assigned | `ContainerTestUtils`/registry probe |
| Rabbit queue ready | Queue/exchange/binding declared | `RabbitAdmin`/passive declare |
| DB ready | Migrations complete | Spring startup/schema checks |
| Handler complete | Business DB state committed | Awaitility with deadline |
| DLT ready | Failed message lands on target destination | Test-owned observer |
| Teardown complete | Listeners stopped, resources removed | Admin/registry checks |

Never replace assignment barriers with `Thread.sleep(3000)`. For Kafka, await consumer assignment before sending in scenarios relying on `latest`. For RabbitMQ, queue existence does not mean the consumer processed or ACKed.

### 25.1. Polling Must Not Steal Messages

If a test runs `basicGet` on the **same RabbitMQ queue** to probe, it can steal messages meant for the service listener. If a Kafka observer shares the **same group ID**, it can steal partitions from the handler. Instead use read-only database probes, management metrics, or an explicitly isolated independent observer.

## 26. Minimum Test Matrix

| Test | Required Infra | Evidence |
| --- | --- | --- |
| Kafka happy path | Kafka + DB | Dedicated topic/group; DB state by ID |
| Kafka new-group `earliest` | Kafka | Old records can replay |
| Kafka listener readiness | Kafka | No missed records from `latest` race |
| Kafka replay duplicate | Kafka + DB | Idempotency ledger has 1 row |
| Kafka DLT | Kafka | Dedicated retry and DLT |
| Kafka cleanup | Owned/shared test broker | Deletes only owned topics |
| Rabbit happy path | Rabbit + DB | Dedicated queue/binding; DB commit |
| Rabbit competing consumers | Rabbit | Same queue splits deliveries |
| Rabbit fan-out | Rabbit | Two queues receive matching copies |
| Rabbit unacked requeue | Rabbit | Redelivery after channel close |
| Rabbit purge behavior | Rabbit | Does not treat unacked as gone |
| Rabbit DLQ | Rabbit | Poison message lands in owned DLQ |
| Cross-test isolation | Broker + DB | Never receives or processes `E-other` |
| Parallel classes | Broker + contexts | No group/queue contention |
| Context cache reuse | Spring + Testcontainers | Never reconnects to stopped port |
| Async cleanup | Broker + app | No late events after teardown |
| Tenant-scoped event | Broker + DB | Never writes wrong tenant |

Separate fast suites covering happy paths, duplicates, ownership, and cleanup from costly fault-injection/restart/stress suites. Not every test needs both Kafka and RabbitMQ: test the broker your application actually relies on.

## 27. Anti-Patterns to Avoid

- **One hardcoded Kafka topic/group:** invites assignment contention and reading stale backlogs from other tests. Use per-class topics/groups.
- **Changing only the group ID:** a new group with `earliest` still sees old records. Use topic isolation or controlled positions.
- **Setting `latest` and sending before listener readiness:** risks missing records. Wait for assignment before producing.
- **Rabbit purge while listener is active:** unacked deliveries may requeue after purge. Stop/settle consumers first.
- **Separate queues yet unintentionally shared exchange/routing:** queues still receive the same messages. Scope bindings too.
- **Shared DLT/DLQ:** poison events from earlier tests bleed into new ones. Scope retry/dead-letter topology.
- **Treating producer future completion as DB commit:** wrong boundary. Poll business outcomes.
- **Hardcoded IDs:** subsequent test ledgers may treat the event as already processed. Use fresh UUIDs.
- **Deleting every topic prefixed `it.`:** can wipe resources owned by another CI worker. Track an exact ownership registry.
- **Assuming DB rollback deletes broker messages:** local transaction rollback never rolls back Kafka/Rabbit publishes. Clean up each system.
- **Using sleep for readiness:** flaky in CI. Use barriers/deadlines.
- **Stopping containers while reusing Spring contexts:** stale bootstrap/AMQP ports. Align lifecycles.
- **Asserting queue empty by ready count:** does not prove zero unacked/delayed messages. Check business state.
- **Cleaning up fixtures before stopping listeners:** handlers can recreate deleted rows. Reverse the order.
- **Calling Mockito-only listener tests "broker integration tests":** misses wire serialization, offsets/routing, and acks. Use real Testcontainers.

## 28. Hands-On Exercises

### Exercise 1 — New Group Still Receives `E-old`

Topic `T` holds `E-old`. The test creates group `G-new` with `auto.offset.reset=earliest` and sends `E-new`.

**Question:** why can `G-new` receive both? **Hint:** a new committed offset position does not empty the log.

### Exercise 2 — `latest` Drops an Event

The listener has not been assigned partitions yet; the test sends `E1` and only then waits for readiness.

**Question:** why can `E1` be missed? **Hint:** the initial `latest` position is established after the send.

### Exercise 3 — Rabbit Purge Followed by `E1` Reappearing

Consumer A holds unacked `E1`, the test purges `Q`, and then A closes its channel.

**Question:** what happens? **Hint:** the broker requeues unacked deliveries.

### Exercise 4 — Two Listeners, One Rabbit Queue

The test expects both consumers A and B to receive `E1` from queue `Q`.

**Question:** what is the right test design for fan-out? **Hint:** two queues intentionally bound to the same exchange.

### Exercise 5 — Idempotency Ledger Commits Too Early

The handler inserts `eventId` and commits; the subsequent business write fails.

**Question:** can replay recover? **Hint:** ledger and write must share one transaction.

### Exercise 6 — Shared Kafka DLT

Two tests use separate main topics yet share `orders.dlt`.

**Question:** where is the isolation gap? **Hint:** scope retry/DLT too, not just the main topic.

### Exercise 7 — Dedicated Rabbit Queues, Shared Routing

`Q-A` and `Q-B` bind to the same exchange and routing key.

**Question:** when producer A sends `E-A`, does `Q-B` receive it? **Hint:** broker routing ignores "queue owner".

### Exercise 8 — Producer Ack Followed by Immediate Teardown

A test awaits producer send future completion, then immediately deletes the DB order and stops the broker.

**Question:** did the listener definitely finish? **Hint:** producer ACK differs from DB commit.

### Exercise 9 — Spring Context Holds a Dead Kafka Port

Class A stops its `@Container`; Class B reuses the context.

**Question:** how do you fix the lifecycle? **Hint:** container must live at least as long as the context, or isolate contexts.

### Exercise 10 — Parallel Kafka Group

Two tests share one group on a single-partition topic. Test B never receives its event.

**Question:** why? **Hint:** group membership shares partition assignments.

### Exercise 11 — Rabbit DLQ Still Holds Old Poison

A test purges the main queue while the DLQ retains messages.

**Question:** which resource cleanup was missed? **Hint:** DLQ/retry queues are part of the topology.

### Exercise 12 — Retention as Cleanup

A test sets short Kafka retention and sleeps until the next test starts.

**Question:** is the topic guaranteed empty? **Hint:** async log cleanup/segments.

### Exercise 13 — Test Asserts Only Its Own Event

The listener processes both `E-own` and `E-other`, while `own` DB rows stay right.

**Question:** how does the test detect contamination? **Hint:** instrumentation/event ledger/no-side-effect assertions.

### Exercise 14 — Deleting All Topics Starting with `it.`

A cleanup script breaks tests running on another CI worker.

**Question:** how do you fix ownership? **Hint:** maintain a registry of exact names keyed by run UUID.

## 29. Pre-Completion Message Isolation Checklist

- [ ] Clearly knows whether testing a Kafka log or a RabbitMQ queue.
- [ ] Recorded owners for broker, main topic/queue, consumer group, and retry/DLT/DLQ.
- [ ] Never defaults to production/staging brokers or real credentials.
- [ ] Kafka topics+groups have dedicated namespaces when avoiding contamination.
- [ ] Never mistakes a new group for a clean topic, or offset commit for record deletion.
- [ ] Understands `auto.offset.reset` and awaits assignment/position before sending.
- [ ] Never assumes total order across multi-partition topics.
- [ ] Never resets/deletes offsets for groups not owned by the test.
- [ ] RabbitMQ exchanges/queues/bindings are scoped properly, not just queue names.
- [ ] Understands differences among ready, unacked, requeued, and DLQ states.
- [ ] Never treats purge as clearing in-flight messages.
- [ ] When using auto-delete/exclusive, tests match real broker lifecycles.
- [ ] Retry topics/queues and DLT/DLQ have test-owned namespaces.
- [ ] Producer acknowledgment and consumer business commit are verified separately.
- [ ] Bounded polling awaits DB/business outcomes without arbitrary sleeps.
- [ ] Polling never competes for queues/groups with the consumer under test.
- [ ] `eventId`/`orderId`/`correlationId` are unique per scenario, never hardcoded mutable IDs.
- [ ] Handlers are idempotent under duplicate delivery with ledgers sharing the DB transaction when needed.
- [ ] When testing Kafka offset/requeue races, simulations preserve accurate semantics.
- [ ] Cleanup stops owned publishers/consumers before deleting resources.
- [ ] Never deletes shared topics/queues/vhosts belonging to other tests.
- [ ] Metadata/deletion is verified within a deadline before reusing destination names.
- [ ] Spring TestContext cache never holds broker clients pointing to stopped ports.
- [ ] Parallel tests never contend on groups/queues unintentionally.
- [ ] Async handlers stop completely before cleaning up DB fixtures.
- [ ] Event tenant context is verified without accidental cross-tenant processing.
- [ ] Broker logs capture topic/group/offset or queue/delivery tag and `eventId`.
- [ ] No unbounded retry/requeue loops that hang CI.
- [ ] Maven/Gradle test discovery actually executes configured `*IT` tests.
- [ ] Reports only claim what tests actually observed, never inferring a clean broker from one flag.

## 30. Summary

**Isolating topics, queues, and cleaning up messages between integration tests means managing state across the entire path—not just calling purge or changing a group ID.** Kafka stores records in logs per topic-partition with per-group checkpoints; RabbitMQ manages deliveries in queues across ready/unacked/requeued states plus retry/DLQs. Any test that fails to isolate those layers risks consuming the wrong event, reprocessing stale data, or breaking neighboring tests.

The practical strategy is **dedicated broker or namespace → listener readiness → unique `eventId`/`correlationId` and fixtures → bounded business-outcome assertions → stop producers/consumers → clean up exact owned destinations**. Test idempotency against real PostgreSQL for duplicates/replays; scope dead-letter/retry topologies for poison messages; and avoid unintentional shared groups/queues or global admin sweeps during parallel runs.

Using JUnit, Spring Kafka/Spring AMQP, Spring TestContext, Testcontainers, and independent test data, you can verify API–service–broker–database interactions reliably in CI. **No misread events, no duplicate side effects, no accidental deletions, and no leftover background mutations** are the core criteria of a stable messaging integration test suite.
