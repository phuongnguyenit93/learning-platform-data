# Queue Testing

## Why test queues with a real broker?

A queue is where messages are held for one or more consumers to receive and process according to the broker's policies. In an event-driven architecture, a producer may publish a message successfully yet the message still fails to reach the right queue, the listener is never triggered, acknowledgement behaves incorrectly, or messages are redelivered unexpectedly.

A unit test that only mocks `RabbitTemplate` or a message publisher can verify that code calls the expected method. It does not prove that the broker received the message, the exchange routed along the right binding, the queue retains messages across restarts, the consumer acknowledges properly, or dead-letter handling is configured accurately.

Queue testing must verify both the application contract and the actual broker behavior:

1. The producer sends the right message to the exchange/destination and routing key.
2. The broker routes the message to the expected queue.
3. The consumer receives, deserializes, and processes the message.
4. Acknowledgement, retry, redelivery, and dead-letter handling follow policy.
5. Multiple competing consumers or multiple independent subscriptions follow the expected semantics.
6. Tests can run repeatedly without leaving behind messages or queues that interfere with later runs.

~~~mermaid
flowchart LR
    P[Producer / Spring Modulith adapter] -->|publish| X[(Exchange)]
    X -->|routing key + binding| Q[(Queue)]
    Q --> C1[Consumer instance 1]
    Q --> C2[Consumer instance 2]
    C1 -->|ack / nack| Q
    C2 -->|ack / nack| Q
    Q -->|reject / dead-letter| D[(Dead-letter queue)]
~~~

This diagram illustrates RabbitMQ's exchange-and-queue model. With other brokers, concepts such as destination, subscription, offset, and acknowledgement may differ; tests must follow the semantics of the broker in use.

## Distinguishing queue tests from application event tests

Application events in Spring run inside the `ApplicationContext`. An internal listener can be invoked without any broker or queue involved.

Queue tests verify the communication leg across messaging infrastructure. When Spring Modulith externalizes an event, an adapter converts the event into a message sent to the broker. With RabbitMQ, the logical target is usually mapped to an exchange; the exchange routes messages to queues based on bindings and routing keys.

| Scope | What is verified |
|---|---|
| Application event test | Event is published within `ApplicationContext` and internal listeners are invoked |
| Externalization adapter test | Event is converted into a message with the right payload, headers, and target |
| Queue integration test | Broker receives the message, routes it to the queue, and retains it per configuration |
| Consumer integration test | Listener receives the message, processes it, and acknowledges per policy |
| End-to-end messaging test | Producer, broker, queue, and consumer coordinate across process boundaries |

An internal publisher test does not prove that the queue received the message. A test that reads messages directly from a queue also does not prove that the production listener is registered and processes properly. Choose tests based on the goal, then combine a few integration tests to verify the full critical path.

## Choosing the right test broker

For RabbitMQ, use a real broker in integration tests, typically via Testcontainers. The container provides an isolated broker for tests and allows testing exchanges, queues, bindings, acknowledgements, and dead-letter handling with production-like behavior.

Example container declaration:

~~~java
@Testcontainers
@SpringBootTest
class OrderQueueIntegrationTests {

    @Container
    static RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:3.13-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }
}
~~~

This example requires the Testcontainers RabbitMQ dependency and corresponding Spring Boot AMQP configuration. Pick the broker image matching the version supported in production; do not assume the illustrative tag fits every environment.

You can use a shared broker in an integration test environment, but you must isolate virtual hosts, queue names, or namespaces by build/test run. If multiple tests write to the same queue, results become noisy and it is hard to tell which test owns which message.

Do not use a mock broker for tests that need to verify routing, persistence, acknowledgement, or dead-letter handling. Mocks are suitable for producer/consumer unit tests when you only want to verify collaborator invocation logic.

## Configuring connection and test environment

Tests must supply connection details via properties or a test service connection:

- Broker host and port.
- Username/password or the corresponding authentication mechanism.
- Virtual host or namespace.
- Exchange, queue, and routing key.
- TLS if the test needs to verify security configuration.
- Client timeouts and retries.

Do not put production credentials in tests. Test containers should use dedicated credentials scoped to the test execution environment.

If tests use Testcontainers, define the lifecycle explicitly so the broker starts before `ApplicationContext` creates connection factories. When Spring Boot supports service connections for the container type in use, you can use that mechanism; otherwise, `DynamicPropertySource` is an explicit choice.

Tests need reasonable startup and teardown timeouts. If the broker cannot start, tests should fail with a clear cause rather than silently skipping the entire queue test suite.

## Verifying queues, exchanges, and bindings

A message only reaches a queue if the topology is declared properly. With RabbitMQ, confirm:

- The exchange exists with the right name and type.
- The queue exists with the right durability, exclusivity, and auto-delete policy.
- The binding connects the right exchange to the queue.
- The binding key matches the producer's routing key.
- The queue has the proper dead-letter exchange or TTL if required by the use case.

Example declaring topology with Spring AMQP:

~~~java
@Configuration
class OrdersRabbitTopology {

    static final String EXCHANGE = "commerce.orders";
    static final String QUEUE = "fulfillment.orders";
    static final String ROUTING_KEY = "order.confirmed";

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue fulfillmentQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding fulfillmentBinding(
            Queue fulfillmentQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(fulfillmentQueue)
            .to(ordersExchange)
            .with(ROUTING_KEY);
    }
}
~~~

Tests should verify that the queue and exchange were declared successfully, then publish a message and verify the queue receives the expected message. Asserting only that a `Queue` bean exists does not prove the broker declared the topology; interact through `RabbitAdmin` or send messages through a real broker.

With topic exchanges, also test wildcard bindings such as `*` and `#`. With direct exchanges, the routing key must match exactly. With fanout exchanges, the routing key does not determine which queues receive the message. Do not apply the same routing assumptions to every exchange type.

## Verifying producer publishing to a queue

In RabbitMQ, producers typically publish to an exchange; queues receive messages via bindings. Tests should invoke the exact sending path used by the production application, such as `RabbitTemplate` or the externalization adapter.

Example publishing a message:

~~~java
@SpringBootTest
class OrderQueuePublishTests {

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Test
    void routesOrderConfirmedToFulfillmentQueue() {
        OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            UUID.randomUUID()
        );

        rabbitTemplate.convertAndSend(
            "commerce.orders",
            "order.confirmed",
            event
        );

        Object received = rabbitTemplate.receiveAndConvert(
            "fulfillment.orders",
            5_000
        );

        assertThat(received).isInstanceOf(OrderConfirmed.class);
    }
}
~~~

This is an illustrative example for a direct queue test. In a real project, payloads may be serialized as JSON or wrapped in an envelope; assertions should check the event ID, aggregate ID, event type, and key business fields.

Do not merely check that a message exists. Confirm:
- The message arrives in the right queue.
- The message does not appear in unrelated queues.
- The payload deserializes according to contract.
- Headers such as content type, correlation ID, and event ID are preserved properly.
- The routing key or metadata is forwarded by the adapter as designed.

If a publisher sends to an exchange without a matching binding, the message may become unroutable. Configuring mandatory publishing and publisher returns/confirms helps catch that case; tests should verify return or error behavior according to client configuration.

## Publisher confirms and publish outcomes

Returning from a publish API call does not always mean the broker confirmed the message. With RabbitMQ, publisher confirms indicate that the broker accepted responsibility for the publish under confirm semantics; returned messages detect unrouted messages when using mandatory mode.

Publisher tests should distinguish:

- Client sent the request.
- Broker confirmed the publish.
- Whether the message was routed to at least one queue.
- Whether the message was durably stored according to the durability policy.

If a use case requires zero message loss, verify durable exchanges/queues, persistent delivery mode, and publisher confirms according to production configuration. These factors work together; enabling only a durable queue does not automatically make every message persistent.

When a publisher confirm times out, the state may be uncertain: the broker may have received the message while the confirm was lost on the return path. Producer retries can produce duplicates. Consumers therefore still need idempotency.

## Testing consumer listeners

Consumer tests should verify that the listener is actually registered and processes messages delivered to the queue by the broker. With Spring AMQP, listeners are typically declared using `@RabbitListener`.

~~~java
@Component
@RequiredArgsConstructor
class FulfillmentQueueListener {

    private final FulfillmentService fulfillmentService;

    @RabbitListener(queues = "fulfillment.orders")
    public void on(OrderConfirmed event) {
        fulfillmentService.prepareShipment(event.orderId());
    }
}
~~~

The integration test sends a message via `RabbitTemplate` and waits for the committed side effect:

~~~java
@Test
void consumesOrderConfirmedAndCreatesShipment() {
    UUID orderId = UUID.randomUUID();

    rabbitTemplate.convertAndSend(
        "commerce.orders",
        "order.confirmed",
        new OrderConfirmed(UUID.randomUUID(), orderId)
    );

    await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
        assertThat(shipmentRepository.existsByOrderId(orderId))
            .isTrue()
    );
}
~~~

Use Awaitility or a bounded wait mechanism to wait for the final state. Do not use a fixed `Thread.sleep` because processing time depends on load, schedulers, and the broker.

Prefer asserting business side effects rather than only checking that the listener method was called. That confirms the message was deserialized, the listener was dispatched, and the processing transaction committed.

## Testing acknowledgement

Acknowledgement tells the broker how far the consumer has progressed in processing a message. With Spring AMQP, the container can manage acknowledgement based on the configured mode; `AUTO` mode typically acknowledges when the listener completes successfully and handles exceptions per the error handler/requeue policy. `MANUAL` lets the listener explicitly ack or nack through `Channel` or the equivalent mechanism.

Tests should confirm:
- When the listener succeeds, the message is acknowledged and no longer awaits processing.
- When the listener fails, the message is requeued, rejected, or dead-lettered per policy.
- Acknowledgement occurs only after required side effects have completed.
- The consumer does not ack before the business transaction commits if doing so could lose work.

With `MANUAL` acknowledgement, test ack, nack, and reject paths. An unacknowledged message may be requeued by the broker when the channel or connection closes; this behavior must be factored into idempotency design.

Do not assume ack means the message was processed correctly from a business standpoint. Ack is only a broker-level delivery signal; data and transaction assertions are still required.

## Testing requeue and redelivery

When a listener fails, the broker may redeliver the message. Tests should verify that redelivery occurs per configuration and does not create duplicate effects.

Scenarios to verify:

| Scenario | What to verify |
|---|---|
| Transient failure, requeue enabled | Message is redelivered |
| Data error, requeue disabled | Message does not loop infinitely |
| Consumer process stops before ack | Message can be redelivered when channel closes |
| Duplicate delivery | Idempotent consumer; side effect occurs only once |
| Retries exceed limit | Message is moved to dead-letter per policy |

RabbitMQ may set the `redelivered` flag on a redelivered message, but this flag is only a delivery hint. Do not rely on it as the sole deduplication mechanism; consumers should rely on stable event IDs or business keys.

Retry tests must bound time and attempt counts. Do not create infinite loops that hang the suite when a listener always fails.

## Testing dead-letter queues

A dead-letter exchange/queue typically receives messages that are rejected without requeuing, have expired TTL, or exceed queue limits according to broker configuration.

Example queue with a dead-letter exchange:

~~~java
@Bean
Queue fulfillmentQueue() {
    return QueueBuilder.durable("fulfillment.orders")
        .deadLetterExchange("commerce.dead")
        .deadLetterRoutingKey("orders.failed")
        .build();
}

@Bean
DirectExchange deadLetterExchange() {
    return new DirectExchange("commerce.dead", true, false);
}

@Bean
Queue fulfillmentDeadLetterQueue() {
    return QueueBuilder.durable("fulfillment.orders.dlq").build();
}

@Bean
Binding deadLetterBinding() {
    return BindingBuilder.bind(fulfillmentDeadLetterQueue())
        .to(deadLetterExchange())
        .with("orders.failed");
}
~~~

Tests should:
1. Send a message to the source queue.
2. Make the listener reject or throw an exception under a non-requeue policy.
3. Wait for the message to appear in the DLQ.
4. Verify that the payload, event ID, and investigation metadata remain intact.
5. Verify that the message is no longer repeatedly processed in the source queue.

Distinguish a broker DLQ from a retry queue. A retry queue typically holds messages to retry after a TTL or delay; a DLQ holds messages removed from normal processing flow. Topologies and plugins supporting delayed messages may vary across environments.

## Testing TTL and expiration

Queues or messages can be configured with a TTL. Upon expiration, messages may be discarded or dead-lettered depending on configuration.

Tests should confirm:
- Whether TTL is applied at the queue or message level.
- Unexpired messages can still be consumed.
- Expired messages do not appear in the normal destination queue.
- If dead-lettering is configured, expired messages are routed to the DLQ properly.
- Test timing covers the TTL without relying on non-deterministic sleeps.

TTL depends on the broker's clock and scheduler; avoid asserting right on millisecond boundaries. Pick a wait window with a safe margin and check final state using bounded polling.

## Testing competing consumers

A queue can be consumed concurrently by multiple consumer instances. This is the competing consumers model: each message is normally delivered to one consumer in that queue group, rather than broadcast to all instances.

Tests should confirm:
- Multiple consumers receive messages from the same queue.
- Each message is processed successfully by one consumer under normal semantics.
- Total processed messages match total sent messages, after accounting for duplicates/redelivery.
- A slow consumer does not cause other messages to be lost.
- Prefetch and concurrency do not exceed resource limits.

Do not assert exactly which message must go to which instance unless the broker guarantees strict round-robin under concurrency, prefetch, and consumer availability conditions. Verify aggregate side effects and ensure no messages are lost or processed twice outside policy.

If multiple independent systems all need to receive every event, each system needs its own queue/subscription. Sharing a competing queue divides messages across consumers instead of broadcasting each message to all systems.

## Testing ordering and prefetch

A queue may preserve enqueue order, but processing completion order at the consumer does not always match receive order. Multiple consumers, large prefetch, redelivery, and parallel processing can cause completion order to diverge.

If ordering is a business requirement:
- Limit concurrency or use a single sequential consumer for the required scope.
- Use aggregate version/sequence to detect out-of-order events.
- Avoid multiple consumers concurrently writing the same aggregate without optimistic locking.
- Verify redelivery and requeue behavior.
- Clarify whether ordering is required at the queue, aggregate, or system-wide level.

Prefetch controls how many unacknowledged messages the broker can deliver to a consumer. A large prefetch can increase throughput but also traps more messages at a slow consumer. A small prefetch reduces outstanding messages but can lower throughput when network round-trip latency is high.

Performance tests should measure throughput, queue depth, unacked counts, and processing time rather than checking only a single message.

## Testing queue durability and restarts

If a queue must survive broker restarts, test durable topology and message persistence according to configuration.

Factors to distinguish:
- Durable queues preserve the queue declaration across restarts.
- Persistent messages are marked with the appropriate delivery mode.
- Publisher confirms tell you the broker accepted responsibility for the message.
- Replication/quorum queues provide fault tolerance characteristics per RabbitMQ configuration.
- Storage and broker recovery can still affect readiness time.

Broker restart tests take longer than regular integration tests. They can be placed in a dedicated group running on a schedule or before major releases. Do not conclude message durability solely from an in-memory queue test or a broker container that has never restarted.

If using quorum queues, verify the node count and cluster configuration match. A single RabbitMQ container cannot prove the fault tolerance of a production quorum cluster.

## Testing queues through Spring Modulith externalization

Spring Modulith can externalize application events through an integration adapter. With RabbitMQ, the logical target maps to an exchange; routing keys and bindings decide which queue receives the message.

An integration test should verify:
- The event is selected for externalization per annotation or configuration.
- The adapter serializes the event according to contract.
- The target and routing key are mapped accurately.
- The broker receives the message and routes it to the bound queue.
- The consumer receives a schema-valid payload and processes it.
- The publication registry reflects the externalization outcome under the adapter's semantics.

Do not treat the Event Publication Registry as a queue or broker. The registry tracks application event publications inside the application; the queue holds messages on the broker side. Publication completion does not prove downstream listeners have finished business processing.

If a test only needs to verify that Spring Modulith selects the right event, you can use a test application context and check the adapter mapping. If you need to verify routing, acknowledgement, or DLQ, a real broker is required.

## Isolating queues across tests

A queue retaining messages after a test ends can cause the next test to read stale data. Topology and message lifecycles must be managed:

- Use a dedicated queue name per test class or test run when appropriate.
- Use a dedicated virtual host or broker container per suite.
- Purge queues before/after tests when queues are shared and purging is safe.
- Delete test-specific queues/exchanges after tests.
- Do not delete shared topology that other tests are actively using.
- Use unique event IDs and aggregate IDs per test.
- Wait for consumers to finish before tearing down the broker.

If Spring context caching keeps a `RabbitListener` container alive across multiple tests, deleting a queue too early can cause the listener to log errors. Teardown must coordinate with the lifecycle of listener containers and the `ApplicationContext`.

Parallel tests need independent namespaces. A shared queue holding messages from multiple tests can let one test's consumer grab another test's messages.

## Testing with RabbitListenerTestHarness

Spring AMQP provides test support to observe and spy on listeners declared with `@RabbitListener`. `RabbitListenerTestHarness` can help capture invocation results or verify listeners under test configuration.

Conceptual example:

~~~java
@SpringBootTest
@RabbitListenerTest(spy = true, capture = true)
class FulfillmentListenerTests {

    @Autowired
    RabbitListenerTestHarness harness;

    @Test
    void invokesListenerWithExpectedPayload() throws Exception {
        // Publish a message to the real queue beforehand.

        InvocationData invocation =
            harness.getNextInvocationDataFor(
                "fulfillmentListener",
                5,
                TimeUnit.SECONDS
            );

        assertThat(invocation).isNotNull();
        assertThat(invocation.getArguments()[0])
            .isInstanceOf(OrderConfirmed.class);
    }
}
~~~

This is an illustrative example; the listener needs an appropriate ID and test configuration must enable the harness. The harness API may vary across Spring AMQP versions.

The harness helps verify listener invocations and arguments. It does not replace persistence, acknowledgement, or broker routing assertions. For end-to-end tests, you still need to verify side effects and queue state.

## Queue testing matrix

The following matrix helps identify key branches:

| Scenario | Producer/Broker | Consumer | Expected outcome |
|---|---|---|---|
| Valid publish | Confirm succeeds, routed properly | Processes successfully | Side effect is committed |
| Wrong routing key | Unroutable or routed elsewhere per topology | Target listener does not receive | Test catches wrong binding |
| Transient listener failure | Message remains in retry/requeue flow per policy | Bounded retries | Eventually succeeds or DLQ |
| Invalid payload | Broker may still accept message | Reject/quarantine | No invalid side effect created |
| Consumer stops before ack | Broker retains/requeues per connection state | Receives message again | Idempotency prevents duplicate effect |
| Expired TTL | Broker expires message | Not processed on source queue | Dead-lettered if configured |
| Multiple consumers | Single queue with multiple consumers | Load shared | No message lost |
| Two independent subscriptions | Each queue has its own binding | Each system gets a copy | Proper fan-out |
| Broker restart | Durable queue/message per policy | Consumer reconnects | Remaining messages are processed |
| Parallel tests | Separate namespaces/queues | No cross-reading | Independent tests |

Not every project needs the entire matrix on every run. Pick scenarios corresponding to your actual queue configuration and risks.

## Avoiding common pitfalls

- **Only mocking `RabbitTemplate`:** does not verify broker routing or acknowledgement.
- **Reading messages directly from the queue in a consumer test:** the test steals the message before the listener so the listener cannot process it.
- **Sharing a queue across tests:** leftover messages cause flaky results.
- **Only asserting that the queue exists:** does not prove bindings or routing keys are right.
- **Using fixed sleeps:** tests depend on machine speed and become flaky.
- **Not testing ack/nack:** messages may be lost or redelivered endlessly.
- **Not testing duplicates:** retries may create side effects multiple times.
- **Confusing queues with broadcasts:** competing consumers split messages rather than each consumer receiving a copy.
- **Treating durable queues as sufficient:** you also need persistent messages, confirms, and replication.
- **Not bounding retries:** one poisoned message can consume resources indefinitely.

## Workflow for building queue integration tests

When adding a new queue or consumer, follow this order:

1. Define the broker, exchange/destination, queue, and routing/binding contract.
2. Pick a test broker matching the production version and topology.
3. Initialize connection properties and an explicit test lifecycle.
4. Declare topology matching production for the attributes being verified.
5. Publish messages through the actual producer or externalization adapter.
6. Verify the broker routes messages to the expected queue.
7. Wait for consumer processing and verify committed side effects.
8. Verify acknowledgement, requeue, retry, and DLQ.
9. Verify duplicates, ordering, prefetch, and competing consumers where relevant.
10. Isolate queues, data, and consumers across tests.
11. Add separate restart/durability tests if operational requirements demand that guarantee.

Testing queues against a real broker uncovers topology, routing, listener, acknowledgement, and recovery defects that unit tests cannot fully simulate. When tests are isolated, wait using bounded conditions, and verify both side effects and delivery state, messaging systems gain much stronger evidence before deployment.

## References

- Spring AMQP Reference — Testing: https://docs.spring.io/spring-amqp/reference/testing.html
- Spring AMQP Reference — Listener Container Configuration: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/listener-annotation.html
- RabbitMQ Documentation — Queues: https://www.rabbitmq.com/docs/queues
- RabbitMQ Documentation — Exchanges and Bindings: https://www.rabbitmq.com/tutorials/amqp-concepts
- RabbitMQ Documentation — Publisher Confirms and Consumer Acknowledgements: https://www.rabbitmq.com/docs/confirms
- Testcontainers — RabbitMQ Module: https://java.testcontainers.org/modules/rabbitmq/
- Spring Modulith Reference — Event Externalization: https://docs.spring.io/spring-modulith/reference/events.html
