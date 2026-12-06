# MockProducer, MockConsumer, and Simulation Limits

Kafka provides `MockProducer` and `MockConsumer` in the Java client to test application logic without running a broker. They are useful when you want to verify that a producer creates the right records and handles callbacks properly, that a consumer coordinates polling and offsets correctly, or how an application reacts when a send fails.

A mock is not a miniature Kafka broker. `MockProducer` and `MockConsumer` do not perform real network protocol operations, replication, partition leader election, or group coordination. Therefore, use them for unit tests at the application boundary; use a real broker in integration tests when you need to verify Kafka behavior.

## 1. When Should You Use MockProducer and MockConsumer?

| Tool | What It Simulates | Suitable for Testing |
|---|---|---|
| `MockProducer` | Producer API and test-controlled send outcomes | Topic/key/value/header, callbacks, send errors, transaction flows at the API-call level |
| `MockConsumer` | Consumer API with records injected directly in the test | Poll loop, handler, seek, commit, pause/resume, logic when partitions are assigned/revoked |
| Embedded Kafka / Testcontainers | Actual Kafka broker in tests | Protocol, serialization, group coordination, transactions, and integration |
| Multi-broker test cluster | Multiple brokers with replication | ISR, leader failover, replication, and durability behavior |

Use a mock when the question is "how does my application call the Kafka API and handle the results?". Use a real broker when the question is "does Kafka perform the protocol, coordination, or replication as configured?".

## 2. Adding Test Dependencies

`MockProducer` and `MockConsumer` reside in the `kafka-clients` artifact, in the same package as the producer/consumer API. If the project already depends on the Kafka client to run the application, tests can usually use that same version directly.

Gradle example:

~~~kotlin
dependencies {
    implementation("org.apache.kafka:kafka-clients:<kafka-version>")
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
}
~~~

Maven example:

~~~xml
<dependency>
  <groupId>org.apache.kafka</groupId>
  <artifactId>kafka-clients</artifactId>
  <version>VERSION_PLACEHOLDER</version>
</dependency>
~~~

Version placeholders must be replaced with the version the application is using. Avoid compiling tests against a different Kafka client version than runtime because mock APIs and behavior can change across releases.

Main classes:

~~~java
import org.apache.kafka.clients.producer.MockProducer;
import org.apache.kafka.clients.consumer.MockConsumer;
import org.apache.kafka.clients.consumer.OffsetResetStrategy;
~~~

## 3. How Does MockProducer Work?

`MockProducer<K, V>` implements Kafka's `Producer<K, V>` while keeping state in memory. A test can:

- Send a `ProducerRecord` and inspect sent records via `history()`.
- Choose auto-complete mode or wait for the test to trigger completion.
- Call `completeNext()` to complete the pending send.
- Call `errorNext(exception)` so the next send completes with an error.
- Verify whether the callback receives `RecordMetadata` or an exception.
- Verify some flush, close, and transaction states supported by the mock.

Commonly used constructor:

~~~java
MockProducer<String, String> producer =
    new MockProducer<>(
        true,
        new StringSerializer(),
        new StringSerializer()
    );
~~~

The parameter `autoComplete=true` causes the mock to complete sends automatically. With `false`, the test explicitly controls when completion occurs using `completeNext()`, or triggers failure using `errorNext()` combined with completing the pending send.

When testing a producer service, depend on the `Producer<K,V>` interface rather than instantiating `KafkaProducer` directly inside business logic. That way, production uses KafkaProducer while unit tests pass in MockProducer.

## 4. Unit Testing Successful Record Sends

Example event-publishing service:

~~~java
public final class OrderPublisher {
    private final Producer<String, String> producer;

    public OrderPublisher(Producer<String, String> producer) {
        this.producer = producer;
    }

    public void publish(String orderId, String payload) {
        ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", orderId, payload);
        producer.send(record);
    }
}
~~~

Test verifying topic, key, and value:

~~~java
class OrderPublisherTest {
    @Test
    void publishesOrderEvent() {
        MockProducer<String, String> producer =
            new MockProducer<>(
                true,
                new StringSerializer(),
                new StringSerializer()
            );
        OrderPublisher publisher = new OrderPublisher(producer);

        publisher.publish("order-42", "{\"status\":\"CREATED\"}");

        assertEquals(1, producer.history().size());
        ProducerRecord<String, String> sent = producer.history().get(0);
        assertEquals("orders", sent.topic());
        assertEquals("order-42", sent.key());
        assertEquals("{\"status\":\"CREATED\"}", sent.value());
    }
}
~~~

The example above verifies that the application constructs the right record and calls the producer. It does not prove that the broker received the record, replicas acknowledged it, or another consumer can read the event.

`history()` is the mock's record history, not the Kafka log. If the application sends multiple records, you can verify call order and headers. Example reading a header:

~~~java
MockProducer<String, String> producer =
    new MockProducer<>(true, new StringSerializer(), new StringSerializer());
ProducerRecord<String, String> record =
    new ProducerRecord<>("orders", "order-42", "created");
record.headers().add(
    "correlation-id",
    "order-42".getBytes(StandardCharsets.UTF_8)
);
producer.send(record);
ProducerRecord<String, String> sent = producer.history().get(0);
Header header = sent.headers().lastHeader("correlation-id");
assertNotNull(header);
assertEquals(
    "order-42",
    new String(header.value(), StandardCharsets.UTF_8)
);
~~~

## 5. Testing Callbacks and Asynchronous Send Errors

The Producer API returns a `Future<RecordMetadata>` and can accept a callback. With a non-auto-completing mock, the test can control when the callback is invoked.

~~~java
class ProducerCallbackTest {
    @Test
    void completesSendAndInvokesCallback() {
        MockProducer<String, String> producer =
            new MockProducer<>(
                false,
                new StringSerializer(),
                new StringSerializer()
            );
        AtomicReference<Exception> callbackError = new AtomicReference<>();
        AtomicReference<RecordMetadata> metadata = new AtomicReference<>();

        producer.send(
            new ProducerRecord<>("orders", 0, "order-42", "created"),
            (result, error) -> {
                metadata.set(result);
                callbackError.set(error);
            }
        );

        assertNull(metadata.get());
        assertNull(callbackError.get());
        assertTrue(producer.completeNext());
        assertNull(callbackError.get());
        assertNotNull(metadata.get());
    }
}
~~~

Error test:

~~~java
class ProducerFailureTest {
    @Test
    void callbackReceivesSendFailure() {
        MockProducer<String, String> producer =
            new MockProducer<>(
                false,
                new StringSerializer(),
                new StringSerializer()
            );
        AtomicReference<Exception> callbackError = new AtomicReference<>();

        producer.errorNext(new TimeoutException("simulated timeout"));
        producer.send(
            new ProducerRecord<>("orders", 0, "order-42", "created"),
            (metadata, error) -> callbackError.set(error)
        );

        assertTrue(producer.completeNext());
        assertInstanceOf(TimeoutException.class, callbackError.get());
    }
}
~~~

The example uses an explicit partition `0` so it does not depend on broker metadata or a partitioner. The detailed behavior of `errorNext`, `completeNext`, and callbacks should be verified against the `kafka-clients` version your project uses.

### Testing Application-Level Retries

If the service has its own retry policy, you can use the mock to fail a send and verify whether the application schedules a retry, records a metric, or transitions to the proper error path. However, `MockProducer` does not reproduce internal retries, backoff, request timeouts, network reconnects, or the idempotent sequence handling of a real `KafkaProducer`.

Do not write unit tests asserting that the broker will return a specific error type in a given network scenario. Test error-handling branches with mocks; test real retries and protocol behavior with integration tests.

## 6. Testing flush, close, and Transactions at the API Level

MockProducer tracks state to support testing application calls to `flush()` and `close()`. You can verify the producer lifecycle during service shutdown:

~~~java
@Test
void closesProducerOnShutdown() {
    MockProducer<String, String> producer =
        new MockProducer<>(true, new StringSerializer(), new StringSerializer());

    producer.close();

    assertTrue(producer.closed());
}
~~~

For transactions, the mock can support calls such as `initTransactions`, `beginTransaction`, `sendOffsetsToTransaction`, `commitTransaction`, and `abortTransaction`, depending on the client version. Tests can verify that the code takes the right commit/abort branch and does not forget to close the transaction.

~~~java
@Test
void executesTransactionalApiFlow() {
    MockProducer<String, String> producer =
        new MockProducer<>(true, new StringSerializer(), new StringSerializer());

    producer.initTransactions();
    producer.beginTransaction();
    producer.send(new ProducerRecord<>("orders", 0, "order-42", "created"));
    producer.commitTransaction();

    assertEquals(1, producer.history().size());
}
~~~

This tests the API call flow inside the mock. It does not prove the transaction coordinator, producer ID/epoch, fencing, transaction timeout, commit markers, `read_committed` isolation, or atomicity between output topics and consumer offsets on a real broker.

## 7. How Does MockConsumer Work?

`MockConsumer<K, V>` implements `Consumer<K, V>` with test-controlled records and state. A test can:

- Assign partitions with `assign()` or simulate assignment with `subscribe()` and `rebalance()`.
- Inject records with `addRecord()`.
- Set beginning/end offsets with `updateBeginningOffsets()` and `updateEndOffsets()`.
- Call `poll()` to retrieve records.
- Inspect `position()`, `seek()`, and committed offsets.
- Call `pause()`/`resume()` and check paused partitions.
- Register poll tasks with `schedulePollTask()` to control actions during the next poll.

Initialization:

~~~java
MockConsumer<String, String> consumer =
    new MockConsumer<>(OffsetResetStrategy.EARLIEST);
~~~

`MockConsumer` does not connect to a broker. The test feeds `ConsumerRecord` objects that already contain keys and values directly into the mock; therefore, it does not perform the fetch protocol or deserialize bytes like a real consumer.

## 8. Unit Testing Poll and Record Processing

Example of a handler that receives a record and updates order status:

~~~java
interface OrderService {
    void applyEvent(String orderId, String event);
}

public final class OrderRecordHandler {
    private final OrderService orderService;

    public OrderRecordHandler(OrderService orderService) {
        this.orderService = orderService;
    }

    public void handle(ConsumerRecord<String, String> record) {
        orderService.applyEvent(record.key(), record.value());
    }
}
~~~

Test using MockConsumer to supply the record:

~~~java
class OrderRecordHandlerTest {
    @Test
    void processesPolledRecord() {
        MockConsumer<String, String> consumer =
            new MockConsumer<>(OffsetResetStrategy.EARLIEST);
        TopicPartition partition = new TopicPartition("orders", 0);
        consumer.assign(List.of(partition));
        consumer.updateBeginningOffsets(Map.of(partition, 0L));
        consumer.addRecord(
            new ConsumerRecord<>("orders", 0, 0L, "order-42", "CREATED")
        );

        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(1));

        assertEquals(1, records.count());
        ConsumerRecord<String, String> record = records.iterator().next();
        assertEquals("order-42", record.key());
        assertEquals("CREATED", record.value());
        AtomicReference<String> handledEvent = new AtomicReference<>();
        OrderRecordHandler handler = new OrderRecordHandler(
            (orderId, event) -> handledEvent.set(orderId + ":" + event)
        );
        handler.handle(record);
        assertEquals("order-42:CREATED", handledEvent.get());
    }
}
~~~

This test verifies record-reading logic and can be extended to call a handler/service. If you need to verify that the application commits after the handler succeeds, verify offset commits in the poller/service adapter rather than only asserting the number of returned records.

### Adding Multiple Records and Multiple Partitions

`addRecord()` accepts a `ConsumerRecord` with a specific topic/partition. The partition must be assigned to the mock before adding records. You can add multiple records to test processing order within a partition:

~~~java
consumer.addRecord(new ConsumerRecord<>("orders", 0, 0L, "order-1", "CREATED"));
consumer.addRecord(new ConsumerRecord<>("orders", 0, 1L, "order-2", "CREATED"));
consumer.addRecord(new ConsumerRecord<>("orders", 0, 2L, "order-1", "PAID"));

ConsumerRecords<String, String> batch = consumer.poll(Duration.ofMillis(1));
assertEquals(3, batch.count());
~~~

The record order fed by the test does not prove that a Kafka broker will store the same order when multiple producers send concurrently. It is merely the unit test's input data.

## 9. Testing Offset Commits and Seek

A consumer should commit the next offset after a successfully processed record. For example, once record offset `10` completes, the committed offset is usually `11`.

~~~java
@Test
void commitsNextOffsetAfterProcessing() {
    MockConsumer<String, String> consumer =
        new MockConsumer<>(OffsetResetStrategy.EARLIEST);
    TopicPartition partition = new TopicPartition("orders", 0);
    consumer.assign(List.of(partition));
    consumer.updateBeginningOffsets(Map.of(partition, 10L));
    consumer.addRecord(
        new ConsumerRecord<>("orders", 0, 10L, "order-42", "CREATED")
    );

    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(1));
    assertEquals(1, records.count());

    consumer.commitSync(
        Map.of(partition, new OffsetAndMetadata(11L))
    );

    Map<TopicPartition, OffsetAndMetadata> committed =
        consumer.committed(Set.of(partition), Duration.ofSeconds(1));
    assertEquals(11L, committed.get(partition).offset());
}
~~~

The mock stores committed offsets in memory for testing. It does not write to `__consumer_offsets`, call the group coordinator, or verify whether the commit is replicated.

To test replay logic, you can use `seek()` to move the position back to a chosen offset and verify the consumer position:

~~~java
consumer.seek(partition, 10L);
assertEquals(10L, consumer.position(partition));
~~~

The mock helps test offset-selection code. It does not test broker retention, out-of-range offsets after segment deletion, or actual group coordinator reset behavior.

## 10. Testing Pause/Resume and Backpressure

An application may pause partitions when downstream is overloaded and resume when processing catches up. MockConsumer lets you test the control flow:

~~~java
@Test
void pausesAndResumesPartition() {
    MockConsumer<String, String> consumer =
        new MockConsumer<>(OffsetResetStrategy.EARLIEST);
    TopicPartition partition = new TopicPartition("orders", 0);
    consumer.assign(List.of(partition));

    consumer.pause(Set.of(partition));
    assertTrue(consumer.paused().contains(partition));

    consumer.resume(Set.of(partition));
    assertFalse(consumer.paused().contains(partition));
}
~~~

Unit tests verify that the application calls pause/resume under the right conditions. They do not fully simulate fetch buffers, network traffic, heartbeats, `max.poll.interval.ms`, or the impact of pausing on group membership.

## 11. Simulating Assignment and Rebalance Callbacks

For topic-subscribed consumers, tests can attach a `ConsumerRebalanceListener` and instruct MockConsumer to simulate an assignment:

~~~java
@Test
void invokesAssignmentCallback() {
    MockConsumer<String, String> consumer =
        new MockConsumer<>(OffsetResetStrategy.EARLIEST);
    TopicPartition partition = new TopicPartition("orders", 0);
    AtomicReference<Collection<TopicPartition>> assigned =
        new AtomicReference<>();

    consumer.subscribe(
        List.of("orders"),
        new ConsumerRebalanceListener() {
            @Override
            public void onPartitionsRevoked(
                Collection<TopicPartition> partitions) {
            }

            @Override
            public void onPartitionsAssigned(
                Collection<TopicPartition> partitions) {
                assigned.set(partitions);
            }
        }
    );

    consumer.rebalance(List.of(partition));

    assertNotNull(assigned.get());
    assertTrue(assigned.get().contains(partition));
}
~~~

You can use `schedulePollTask()` to queue an action to run on the next poll, for instance simulating an assignment change while the poll loop continues running. However, the mock's `rebalance()` only runs simulated logic; it does not execute the JoinGroup/SyncGroup protocol, cooperative revocation, heartbeat timeouts, or real coordinator failover.

## 12. Testing Processing Errors and Not Committing on Failure

An important invariant is never committing an offset past a record that has not been successfully processed. You can test poller logic by injecting a fake handler that throws an exception:

~~~java
@FunctionalInterface
interface ConsumerRecordHandler {
    void handle(ConsumerRecord<String, String> record);
}

public final class OrderPoller {
    private final Consumer<String, String> consumer;
    private final ConsumerRecordHandler handler;

    public OrderPoller(
        Consumer<String, String> consumer,
        ConsumerRecordHandler handler
    ) {
        this.consumer = consumer;
        this.handler = handler;
    }

    public void pollOnce() {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(100));
        Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

        for (ConsumerRecord<String, String> record : records) {
            handler.handle(record);
            TopicPartition tp =
                new TopicPartition(record.topic(), record.partition());
            offsets.put(tp, new OffsetAndMetadata(record.offset() + 1));
        }

        if (!offsets.isEmpty()) {
            consumer.commitSync(offsets);
        }
    }
}
~~~

The simple example above processes records sequentially. If multiple records from the same partition are processed asynchronously, do not commit the highest offset while earlier records remain unfinished. You must manage contiguous completed offsets or an equivalent checkpointing mechanism.

A test can feed records, configure the handler to throw an exception, and verify that the committed offset has not advanced. This tests poller logic; it does not verify broker commit/rebalance race conditions.

## 13. Separating Adapters to Make Unit Testing Easier

Do not let business logic depend directly on the entire Kafka Consumer API. A thin adapter layer can translate records into commands or domain events:

~~~java
public interface EventPublisher {
    void publish(String topic, String key, String payload);
}

public interface EventHandler {
    void handle(String key, String payload);
}
~~~

Production adapters use KafkaProducer/KafkaConsumer. Unit tests for business services can use simple fakes or mock interfaces; only tests focused on how the adapter interacts with the Kafka API need MockProducer/MockConsumer.

This prevents tests from being coupled to `poll()`, `ConsumerRecord`, or `ProducerRecord` details when business logic does not need to know about them.

## 14. What MockProducer Does Not Simulate

| Real Kafka Behavior | Why Mocks Are Not Enough |
|---|---|
| Broker network and protocol | No sockets, request/response exchange, or network failures |
| Partition metadata and leader | No real controller/metadata refresh |
| Cluster-aware partitioner | Without supplying appropriate metadata/cluster state, mocks do not prove cluster partition mapping |
| Replication and ISR | No followers, high watermark, or leader election |
| `acks=all` and `min.insync.replicas` | No broker to enforce durability policies |
| Idempotent producer protocol | No real producer ID/epoch or broker sequence validation |
| KafkaProducer retry/backoff | `errorNext()` only injects errors for tests; it does not run the network retry engine |
| Transaction coordinator | No real coordinator, transaction markers, or fencing |
| ACL/TLS/SASL | No authentication/authorization handshake |
| Broker quota/throttling | No real quota manager or throttle time |

You can use MockProducer to test how the application handles callback exceptions, but a real broker is needed to verify producer retries, idempotence, transactions, and durability.

## 15. What MockConsumer Does Not Simulate

| Real Kafka Behavior | Why Mocks Are Not Enough |
|---|---|
| Fetch protocol and broker responses | Records are injected directly by the test |
| Group coordinator | No JoinGroup/SyncGroup/Heartbeat protocol |
| Partition assignment algorithm | The test calls assign/rebalance directly or controls assignment |
| Rebalance timing | Does not simulate timeouts, network delays, or member failures |
| `__consumer_offsets` | Commits are stored in mock memory |
| Retention and offset out of range | No log segments deleted by retention |
| Read committed/isolation | No transaction markers or broker LSO |
| Actual consumer lag | No cluster log end offset |
| Deserializer/network errors | `ConsumerRecord` already contains object key/value |
| Cooperative rebalance and fencing | Does not run the real group protocol |

MockConsumer is suitable for testing poll loops, handlers, and offset decisions. Use a real broker to verify consumer groups, rebalances, commit timing, isolation levels, and behavior when brokers or consumer members fail.

## 16. Common Pitfalls When Writing Mock Tests

- **Asserting mock history and concluding the record was stored by Kafka:** history is only state inside the mock.
- **Using autoComplete for every test:** fails to test pending callbacks and completion order.
- **Not controlling send errors:** skips callback failure branches and application retry logic.
- **Using MockConsumer to prove real rebalances:** `rebalance()` does not run the group coordinator.
- **Adding records before assigning partitions:** the mock may reject records because the partition is not yet assigned.
- **Committing the highest offset during parallel processing:** may skip unfinished records in between.
- **Using mocks to test serializers:** MockConsumer receives already-deserialized objects; test serializers separately or use broker integration tests.
- **Assuming mocks are thread-safe like real clients:** interact only from the test thread according to the mock API; do not use mocks to prove concurrency or network behavior.
- **Not pinning the Kafka client version:** tests may compile or run differently from production.
- **Mocking everything:** tests only verify simulated implementations and leave no evidence of Kafka integration.

## 17. Choosing the Right Testing Level

| Testing Level | Tool | Primary Question |
|---|---|---|
| Domain unit test | Fake service/interface | Are the business rules correct? |
| Kafka adapter unit test | MockProducer/MockConsumer | Does the application call the API and handle callbacks/offsets properly? |
| Serialization test | Direct Serializer/Deserializer | Are payloads, headers, and schemas encoded/decoded properly? |
| Broker integration test | Embedded Kafka or Testcontainers | Do clients, brokers, protocol, groups, and transactions interact properly? |
| Cluster/system test | Multiple brokers, controllers, and real dependencies | Do replication, failover, ACLs, quotas, and recovery meet requirements? |

Spring Kafka provides `spring-kafka-test` and `@EmbeddedKafka` to run a broker in integration tests. Testcontainers can spin up a Kafka container closer to deployment and is useful when testing real images/configurations. To test replication factor, ISR, or broker failures, a multi-broker topology is required; a single broker does not prove those behaviors.

Kafka Streams provides `TopologyTestDriver` for testing topology and state logic at the test level. It serves a different purpose from MockProducer/MockConsumer and likewise does not replace broker integration tests.

## 18. Example Test Strategy for an Order Service

An order-processing service can divide tests as follows:

| Behavior | Appropriate Test Level |
|---|---|
| Transitioning status from CREATED to PAID | Domain unit test |
| Publisher builds record with right topic/key/header | MockProducer |
| Publisher reacts properly to callback error | MockProducer |
| Consumer handler invokes right domain service | MockConsumer or EventHandler adapter |
| No commit when handler fails | MockConsumer + poller unit test |
| JSON/Avro serializer schema compatibility | Serializer test and schema integration |
| Consumer group rebalance when scaling members | Broker integration test |
| Producer transactions and `read_committed` | Broker integration test |
| RF=3, ISR shrink, and leader failover | Multi-broker cluster test |
| ACL/TLS/SASL | Security integration test |

A balanced test suite does not need to turn every test into an integration test. Keep most business logic tests fast and add focused integration tests for the Kafka behaviors that truly need verification.

## 19. Production-Oriented Checklist

- [ ] Service receives `Producer`/`Consumer` via constructor or adapter so mocks can be injected.
- [ ] Unit tests verify topic, key, value, headers, and callbacks.
- [ ] Tests cover both send success and send failure.
- [ ] Tests verify the application calls flush/close/transaction methods per required lifecycle.
- [ ] MockConsumer has partitions assigned before adding records.
- [ ] Tests cover poll, handler, seek, commit, pause/resume, and assignment callbacks if used by the application.
- [ ] Offset is never committed when a handler fails or an earlier record has not finished.
- [ ] Test Kafka client version matches the chosen runtime version.
- [ ] Serializers/deserializers are tested separately with realistic payloads.
- [ ] Integration tests use a real broker for protocol, group coordination, transactions, and security.
- [ ] Multi-broker tests are used when verifying replication, ISR, or failover.
- [ ] Mock history or committed maps are not treated as proof that the broker stored data.
- [ ] Mock tests are not treated as evidence of real Kafka performance or concurrency.

`MockProducer` and `MockConsumer` allow quick verification of how an application uses the Kafka API and handles controllable success/failure branches. They do not replace brokers, controllers, replication, or group coordinators. Choosing mocks for unit tests, a real broker for integration tests, and a multi-broker cluster for durability/failover yields appropriate evidence at each layer.