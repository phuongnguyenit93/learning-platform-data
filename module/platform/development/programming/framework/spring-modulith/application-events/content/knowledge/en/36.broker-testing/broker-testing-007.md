# Dead-Letter Testing

Dead-lettering is a RabbitMQ mechanism that routes a message that can no longer be processed in its current queue to a dead-letter exchange (DLX). That exchange routes the message to one or more other queues, typically a dead-letter queue (DLQ), for retention, investigation, or later reprocessing.

Dead-letter testing verifies this entire behavior: which conditions cause a message to be dead-lettered, where the message is routed, what metadata is preserved or added, whether the source queue still holds the message, and whether the system can safely recover the message. Checking only that a consumer throws an exception is not enough to prove the DLX topology works properly.

In Spring Modulith, application events help modules publish business events across clear boundaries. When events are externalized via RabbitMQ, the producer adapter sends messages and consumers handle them on the receiving side. Dead-letter testing sits at the broker/consumer boundary: it verifies how RabbitMQ handles messages that are rejected, expired, or exceed queue limits. The Event Publication Registry on the producer side does not replace DLX, DLQ, or broker-level failed-message management.

## 1. Distinguishing DLX and DLQ

DLX and DLQ are two different components:

- **Dead-letter exchange (DLX):** the exchange that receives dead-lettered messages and routes them according to exchange type, routing key, and bindings.
- **Dead-letter queue (DLQ):** the queue that receives messages after the DLX routes them. This queue holds messages for inspection, quarantine, or redrive.

A source queue can configure a DLX and a dead-letter routing key. When a message is dead-lettered, RabbitMQ publishes that message to the DLX. The exchange routes the message to bound queues accordingly. A DLX is not a queue, and configuring a DLX does not automatically create the target queue.

Example topology:

~~~mermaid
flowchart LR
    P["Producer"] --> X["orders.exchange"]
    X --> Q["orders.main"]
    Q -->|"reject / nack"| D["orders.dlx"]
    D --> R["orders.dead"]
    R --> O["Operator / inspection"]
~~~

In this example, `orders.main` is the primary processing queue; `orders.dlx` is a direct exchange; `orders.dead` is the queue holding failed messages. An application can use separate DLQs by domain, event type, or sensitivity level.

One DLQ can receive messages from multiple source queues. In that case, preserve source metadata and the original routing key so operators know where each message originated. Avoid dumping all failed messages into a single shared queue if you cannot distinguish ownership, retention policy, or redrive method.

## 2. Conditions that dead-letter a message

RabbitMQ AMQP 0-9-1 defines several common dead-letter conditions:

| Condition | Behavior | Test case |
|---|---|---|
| Consumer rejects with `requeue=false` | Message is rejected; routed via DLX if configured on the queue | Invalid payload or non-retryable error |
| Consumer nacks with `requeue=false` | One or more deliveries are rejected; routed via DLX if configured | Listener fails per policy |
| Message expires via TTL in queue | Expired message can be dead-lettered if queue configures a DLX | TTL-based retry queue |
| Queue exceeds max length or max length bytes | Message is dropped per overflow policy; some policies dead-letter dropped messages | Backlog cap |
| Quorum queue exceeds delivery limit | Message is dead-lettered if matching DLX is configured; otherwise handled per queue policy | Poison message redelivered too many times |

Reject/nack with `requeue=true` instructs the broker to redeliver the message rather than sending it to the DLQ solely because the consumer rejected it. If a queue has no DLX, reject/nack with `requeue=false` may cause the message to be discarded. Therefore, tests must verify both topology and outcomes rather than relying solely on the listener not throwing an exception.

Dead-letter conditions and guarantees can vary by queue type, policy, and RabbitMQ version. In particular, quorum queue overflow and dead-lettering behavior must be configured and tested against the deployed broker version.

## 3. Designing topology for testing

A dead-letter test needs at minimum:

1. A source queue to receive messages.
2. A DLX with the appropriate exchange type.
3. A routing key used during dead-lettering.
4. A DLQ bound to the DLX.
5. A consumer or test action that triggers the dead-letter condition.
6. A mechanism to read the DLQ and verify results.

Direct exchange example:

~~~text
Main exchange: orders.exchange
Main queue:    orders.main
Main binding:  routing key orders.created

Dead-letter exchange: orders.dlx
Dead-letter queue:    orders.dead
Dead-letter binding:  routing key orders.dead
~~~

When `orders.main` configures `orders.dlx` as its dead-letter exchange and `orders.dead` as its dead-letter routing key, dead-lettered messages are routed to `orders.dead` when matching bindings exist.

Do not assume the original routing key is always used for the DLQ. If a dedicated dead-letter routing key is configured, assert the routed key according to that configuration. If no dedicated routing key is configured, the broker may use the message's current routing key under dead-letter rules.

In tests, topology should be declared explicitly for readability and to avoid depending on a developer machine's local setup. In production, DLX can be managed via RabbitMQ policies so changes do not require deleting and recreating queues. Tests should use the same configuration mechanism that the application actually deploys.

## 4. Declaring queues and DLX with Spring AMQP

Spring AMQP lets you declare exchanges, queues, and bindings as beans. Example:

~~~java
@Configuration
class DeadLetterTopology {

    static final String MAIN_QUEUE = "orders.main";
    static final String DLX = "orders.dlx";
    static final String DLQ = "orders.dead";
    static final String DEAD_ROUTING_KEY = "orders.dead";

    @Bean
    DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersMainQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey(DEAD_ROUTING_KEY)
            .build();
    }

    @Bean
    Queue ordersDeadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersDeadBinding(
            Queue ordersDeadQueue,
            DirectExchange ordersDeadLetterExchange) {
        return BindingBuilder
            .bind(ordersDeadQueue)
            .to(ordersDeadLetterExchange)
            .with(DEAD_ROUTING_KEY);
    }
}
~~~

This is an illustrative topology for testing. The real application must ensure the source queue is declared once consistently, the exchange and bindings exist, and producer/consumer permissions match.

If a queue already exists with different arguments, RabbitMQ may reject redeclaring it due to inequivalent args. Tests must not silently ignore this error. Use test-specific queue names or clean up test topology afterward.

In production, DLX may be configured via policies. In tests, if topology relies on policies, create the equivalent policy rather than only verifying beans that declare arguments. What matters is reproducing the active policy, including exchange, routing key, and queue type.

## 5. Testing consumer reject or nack

One of the most important tests verifies that the consumer rejects an unprocessable message and the broker moves it to the DLQ.

With Spring AMQP, a listener in `MANUAL` ack mode can reject explicitly:

~~~java
@Component
class OrdersListener {

    @RabbitListener(
        queues = "orders.main",
        ackMode = "MANUAL"
    )
    void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();

        try {
            orderHandler.handle(message);
            channel.basicAck(tag, false);
        } catch (InvalidOrderPayloadException ex) {
            channel.basicReject(tag, false);
        }
    }
}
~~~

This example treats an invalid payload as a non-retryable error and rejects with `requeue=false`. For transient errors, the application can nack/requeue or route through a retry queue according to policy. Do not use a single catch-all reject branch for every exception.

Tests must verify the message enters the DLQ and is no longer in the source queue. If the listener runs asynchronously, wait for the DLQ condition using Awaitility or an equivalent synchronization mechanism; do not use fixed sleeps.

Verify that the listener actually uses `MANUAL` ack mode. If the container runs in `AUTO`, exceptions and ack/reject are handled by container configuration; calling `basicReject` inside the listener is neither the only approach nor appropriate for every mode.

## 6. Using Testcontainers to test against real RabbitMQ

Mocking `RabbitTemplate` can verify that the application calls a publish method, but it does not prove RabbitMQ applies DLX, TTL, routing, or `x-death` headers accurately. Integration tests should use a real broker, typically via Testcontainers.

Test skeleton example:

~~~java
@Testcontainers
@SpringBootTest
class DeadLetterIntegrationTests {

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:3.13-management");

    @DynamicPropertySource
    static void rabbitProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add(
            "spring.rabbitmq.port",
            rabbit::getAmqpPort
        );
        registry.add(
            "spring.rabbitmq.username",
            rabbit::getAdminUsername
        );
        registry.add(
            "spring.rabbitmq.password",
            rabbit::getAdminPassword
        );
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Test
    void deadLettersRejectedMessage() {
        // Publish an invalid payload to the source queue.
        // Wait for the listener to reject it.
        // Read the DLQ and verify both body and metadata.
    }
}
~~~

This skeleton illustrates how to wire Spring Boot to the container; real tests must declare the matching topology and listener beans. The RabbitMQ image version should match the production broker version. If production uses quorum queues, plugins, or special policies, the test image must support that configuration as well.

Testcontainers gives each test suite an isolated broker, reducing reliance on a developer's local RabbitMQ installation. Do not use production queues or shared vhosts for tests. Use dedicated queue/exchange names or a dedicated vhost so tests do not consume messages from other environments.

## 7. Verifying messages in the DLQ

When the DLQ receives a message, do not merely assert that the queue has at least one message. Read the message and verify both its content and metadata.

Things to check:

- The body preserves the original event payload or content according to contract.
- The message ID or event ID remains stable.
- Content type and encoding match expectations.
- Correlation ID and required business headers are preserved.
- Routing key and exchange reflect the expected routing path.
- `x-death` contains the right source queue and reason.
- The message is not consumed or dropped from the DLQ before the test inspects it.

Example reading the DLQ:

~~~java
Message deadLetter = rabbitTemplate.receive(
    "orders.dead",
    5_000
);

assertThat(deadLetter).isNotNull();
assertThat(deadLetter.getBody())
    .isEqualTo(expectedBody);

assertThat(deadLetter.getMessageProperties().getHeaders())
    .containsKey("x-death");
~~~

This snippet illustrates reading a message with a timeout using the Spring AMQP API. When receiving via auto-ack `receive`, the message can be removed from the DLQ upon retrieval; this works fine on an isolated test queue, though keep it in mind if you want to inspect it multiple times. You can use `basicGet` with manual ack or read once and assert all properties in the same test.

If a message passes through multiple DLXs or retry queues, routing metadata can change at each hop. Tests should verify fields that are meaningful to the contract rather than locking onto every internal header if broker versions add different metadata.

## 8. Verifying `x-death` metadata

RabbitMQ adds the `x-death` header when a message is dead-lettered. It is a list of metadata tables describing dead-letter history, typically including:

| Field | Meaning |
|---|---|
| `queue` | Queue where the message was dead-lettered |
| `reason` | Reason, such as `rejected`, `expired`, `maxlen`, or `delivery_limit` |
| `count` | Number of dead-letter events per queue and reason |
| `exchange` | Exchange involved in that dead-letter event |
| `routing-keys` | Routing keys at the time of dead-lettering |
| `time` | Timestamp of dead-lettering |
| `original-expiration` | Original TTL if applicable |

RabbitMQ may collapse repeated dead-letter events for the same queue and reason into a single entry with an incrementing `count`. Therefore, do not assume every dead-letter event always appends a new element to `x-death`.

Example checking metadata in an order-independent way:

~~~java
@SuppressWarnings("unchecked")
List<Map<String, Object>> deaths =
    (List<Map<String, Object>>) deadLetter
        .getMessageProperties()
        .getHeaders()
        .get("x-death");

assertThat(deaths).isNotEmpty();

assertThat(deaths)
    .anySatisfy(death -> {
        assertThat(death.get("queue"))
            .isEqualTo("orders.main");
        assertThat(death.get("reason"))
            .isEqualTo("rejected");
    });
~~~

Tests must cast types according to the actual representation returned by the Rabbit client; AMQP table fields may map to different Java types depending on the client and serializer. Normalize values before asserting if needed rather than hard-casting to one specific implementation type.

Do not use `x-death` as an event ID or idempotency key. It is historical dead-letter metadata, not a stable business identifier.

## 9. Testing retry queues using TTL and DLX

A common retry pattern uses a retry queue with a TTL. When a consumer hits a transient failure, the message is dead-lettered to a retry exchange/queue. Once the TTL expires, the retry queue dead-letters the message back to the primary queue.

~~~mermaid
flowchart TD
    A["orders.main"] --> B["Consumer"]
    B -->|Success| C["ACK"]
    B -->|Transient failure| D["NACK requeue=false"]
    D --> E["orders.retry.dlx"]
    E --> F["orders.retry.30s"]
    F -->|TTL expired| G["orders.retry.return"]
    G --> A
    B -->|Permanent failure| H["orders.dead"]
~~~

Retry tests must distinguish an intermediate retry queue from the terminal DLQ. A message sitting in a retry queue does not mean it has been permanently quarantined. The terminal DLQ is normally reserved for messages that have exhausted retries or suffered unrecoverable failures.

Cases to test:

- Transient failure sends the message to the retry queue.
- Message stays in the retry queue for the configured TTL.
- Upon TTL expiration, the message routes back to the primary queue.
- After max attempts, the message moves to a parking/dead-letter queue.
- Retry count is not reset or mis-incremented as the message traverses multiple queues.
- Message ID, event ID, and correlation ID stay stable across retries.

TTL is the maximum time a message waits in a queue, not a millisecond-accurate timer. Expired messages may be processed after some delay depending on broker load and queue activity. Tests should use generous timeouts and verify final conditions instead of asserting exact wall-clock timestamps.

## 10. Testing dead-lettering due to message expiration

Messages can expire via per-message TTL or queue-level TTL. When a queue has a DLX, expired messages can be dead-lettered instead of simply discarded.

Tests should verify:

1. Message is published to a queue with an appropriate TTL or expiration.
2. Message is not consumed before expiring, or the consumer is intentionally paused.
3. After expiration, the message appears in the configured DLQ or target queue.
4. `x-death` `reason` reports `expired`.
5. `original-expiration` metadata is present if the broker supplies it for that case.

Do not leave a consumer running normally and assume the message will definitely expire before being consumed. For expiration tests, leave the queue without consumers or control consumer start timing to eliminate races between delivery and TTL.

If a queue contains multiple messages with different TTLs, RabbitMQ may only evaluate expiration when a message reaches the head of the queue or according to how the broker manages queues. Keep tests simple with one message or an isolated queue so outcomes are deterministic.

## 11. Testing max length and delivery limits

Queues can limit message count or total byte size. When limits are exceeded, the overflow policy decides how new or old messages are handled. When using a dead-letter policy, tests must verify exactly which messages are moved.

With quorum queues, a delivery limit caps how many times a message is redelivered before being dead-lettered or dropped per configuration. This is a useful way to stop poison messages from redelivering endlessly.

A test for max length or delivery limit should:

- Create a queue with type and policy matching production.
- Send messages with distinct IDs.
- Trigger the overflow or redelivery limit.
- Read the source queue and DLQ.
- Verify messages are dead-lettered strictly per overflow/delivery policy.
- Verify other messages are not misrouted or unexpectedly lost.

Do not assume every queue type shares the same semantics. Classic queues and quorum queues differ in delivery limits, dead-letter guarantees, and certain policies. Choose a broker version and queue type matching your deployment environment.

## 12. Testing poison messages and error classification

A poison message is a message that consistently causes the consumer to fail—such as a schema-invalid payload, invalid required fields, or unrecoverable corrupt data. If the consumer requeues immediately every time, the message can create a hot loop and stall processing.

A policy typically has three categories:

| Category | Examples | Behavior |
|---|---|---|
| Transient errors | Service timeout, broker overload | Retry with backoff |
| Unrecoverable errors | Malformed JSON, unsupported schema | Reject without requeue, send to DLQ |
| Errors needing intervention | Conflicting data, business approval needed | Quarantine and raise alert/ticket |

Tests should prove that a malformed payload does not trap the listener in infinite retries. After routing to the DLQ, the main consumer must continue processing the next valid message. This catches poison messages blocking the queue.

Do not treat every exception as a poison message. A timeout may be transient; a business rejection outcome may be a valid state. Listeners and retry policies must classify errors deliberately.

## 13. Testing redrive from the DLQ

Redrive is the operation of putting quarantined messages back into processing flow once the root cause has been fixed. Redrive can be done manually via operations tooling or automatically by a dedicated worker.

Redrive tests must verify:

- Only selected messages are resent.
- Payloads and event IDs remain intact unless there is an explicit contract migration procedure.
- New routing keys target the right destination queue.
- Dead-letter history headers are preserved or transferred to audit records per policy.
- Messages are not processed twice if an earlier attempt already produced side effects.
- Still-failing messages return to the DLQ per policy without creating an infinite redrive loop.

Do not redrive the entire DLQ immediately the moment a dependency recovers. That can cause a huge traffic burst or repeat failures. Operational tooling should support rate limiting, batch selection, dry runs, and operator auditing.

If a payload must be patched before redrive, preserve the original copy and record the transformation. Do not alter the event ID arbitrarily because consumers may rely on that ID for idempotency.

## 14. Isolating tests and managing topology

Dead-letter tests often create exchanges, queues, bindings, policies, and leftover messages. Sharing names with other environments can cause tests to read wrong data or delete someone else's resources.

Isolation principles:

- Use a dedicated broker container or vhost per test suite.
- Namespace queue/exchange names by suite or test.
- Declare topology explicitly before publishing.
- Clean up queues and bindings after tests if the broker is shared.
- Do not delete queues that another test may still be using.
- Do not run tests in parallel on the same queue without routing isolation.
- Put timeouts and cleanup inside `finally` blocks or lifecycle hooks.

Durable queues may persist after a test finishes if the broker container is reused. Tests must clean up topology or generate unique names. Do not rely on the container always being destroyed after each method if the test framework reuses containers at the class or suite level.

## 15. Verifying zero message loss and accurate acknowledgements

A dead-letter test must verify that messages do not vanish due to misconfiguration. When a DLX does not exist or bindings do not match, messages may fail to reach the DLQ as expected. If a test only checks that the source queue is empty, it can falsely conclude that dead-lettering succeeded.

Important assertions:

- The message appears in the exact expected DLQ.
- The message is no longer in the source queue after dead-lettering completes.
- Body and identifiers remain intact.
- `x-death` records the right queue and reason.
- Other queues did not receive the message by mistake.
- Subsequent valid messages are still processed by the consumer.
- When the DLQ or DLX is unavailable, behavior matches the active queue type and dead-letter strategy.

Delivery guarantees to a DLX depend on configuration and queue type. For high durability requirements, understand quorum queue dead-letter strategies and at-least-once dead-lettering if enabled. Tests must run against production-equivalent configuration to verify the real guarantee level.

Do not claim exactly-once merely because a test saw one message in the DLQ. Duplicates can arise during retries or recovery; consumers and redrive flows still need idempotency.

## 16. Spring AMQP integration testing

An integration test suite can include:

1. Start RabbitMQ via Testcontainers.
2. Declare source queue, DLX, DLQ, and bindings.
3. Start the listener with production-like ack mode and retry policy.
4. Publish valid or invalid payloads.
5. Wait for the message to arrive in the DLQ or retry queue.
6. Read body, headers, and `x-death`.
7. Verify source queue, retry queue, and DLQ match expected states.
8. Clean up topology and messages after the test.

You can use `RabbitTemplate` to publish messages and read the DLQ in tests. When testing consumer acknowledgement, let the listener container execute with its real configuration rather than calling the service method directly. If you need to verify protocol-level `basic.reject`/`basic.nack`, you can use `Channel` directly in a focused test.

Do not use mocks for the part that needs to prove broker routing. Mocks can verify that code calls reject or publish, but only a real broker verifies DLX, bindings, TTL, `x-death`, and queue semantics.

## 17. Minimum dead-letter test matrix

A test suite should cover the key conditions of your topology:

| Scenario | Given | When | Then |
|---|---|---|---|
| Permanent reject | Queue has DLX and DLQ | Reject `requeue=false` | Message moves to DLQ |
| Nack without requeue | Queue has DLX | Nack `requeue=false` | Message moves to DLQ |
| Requeue | Queue has DLX | Reject `requeue=true` | Message is redelivered, not yet in DLQ |
| No DLX | Queue has no DLX configured | Reject `requeue=false` | Message is discarded per broker semantics |
| TTL retry | Retry queue has TTL and DLX | Message expires | Message returns to main queue |
| Terminal TTL | TTL queue has terminal DLX | Message expires | Message moves to terminal DLQ |
| Poison message | Schema-invalid payload | Consumer rejects | No infinite retry loop |
| Max length | Queue has size limit | Limit exceeded | Message handled per overflow policy |
| Delivery limit | Quorum queue has limit | Redelivered past limit | Dead-lettered per policy |
| Redrive | Message sits in DLQ | Controlled resend | Message returns to right queue and is handled idempotently |

Not every application uses all conditions. Pick tests matching your deployed topology, queue types, and retry policy, but include at least one test proving non-requeued reject/nack actually lands in the DLQ.

## 18. Observing dead-lettering in operations

A dead-letter queue is a quarantine mechanism; it should not become an unowned graveyard for errors indefinitely.

Monitor:

- Ready and Unacknowledged message counts in the DLQ.
- Age of the oldest message in the DLQ.
- Rate of new messages entering the DLQ.
- Message counts by source queue and reason.
- Redrive counts and redrive success rate.
- Count of messages exceeding retry limits.
- Payload sizes and DLQ storage consumption.

Logs should include message ID, event ID, source queue, dead-letter reason, routing key, `x-death` count, correlation ID, and timestamp. Avoid logging full payloads if they contain personal data or secrets.

Alert when the DLQ spikes, messages sit past operational SLAs, or redrives repeatedly fail. Have a runbook specifying who investigates, how failures are triaged, how payloads may be repaired if allowed, and an audited redrive procedure.

## 19. Common mistakes in dead-letter testing

**Confusing DLX with DLQ.** The exchange routes messages; the queue stores them. Verify both components and their bindings.

**Only checking that the listener throws an exception.** That does not prove the broker dead-lettered the message. Read the message from the DLQ.

**Rejecting with `requeue=true` and waiting for the DLQ.** That asks for redelivery. Use `requeue=false` for cases that must dead-letter.

**Missing DLX or wrong queue binding.** Messages can be dropped without reaching the DLQ. Verify topology before checking outcomes.

**Treating a retry queue as the terminal DLQ.** A retry queue is a waiting stage; the DLQ is usually the final quarantine. Keep the two purposes distinct.

**Using sleep to wait for TTL.** Tests become flaky. Wait for conditions with generous timeouts and verify the final state.

**Strictly asserting the entire `x-death` structure.** The broker may collapse entries or vary representation. Check the meaningful queue, reason, and count.

**Using RabbitMQ mocks for routing tests.** Mocks do not simulate DLX, TTL, or broker headers. Use real RabbitMQ in integration tests.

**Not isolating queues across tests.** Stale messages or parallel tests can corrupt results. Use dedicated containers/vhosts/queues and explicit cleanup.

**Redriving without idempotency.** Messages can create duplicate side effects. Keep event IDs and verify deduplication guards at the consumer.

## Conclusion

Dead-letter testing must verify the entire message path from the source queue through the DLX to the DLQ, including dead-letter triggers, routing keys, body, headers, and `x-death` metadata. For TTL-based retries, test intermediate retry queues and the terminal DLQ separately; for poison messages, prove that messages do not create an infinite redelivery loop.

In Spring Modulith, producer publication, broker dead-lettering, and consumer business state are distinct boundaries. Using real RabbitMQ via Testcontainers, configuring production-equivalent topology, waiting on conditions, and verifying idempotency ensure tests reflect real broker behavior. The DLQ then becomes an observable, investigable, and recoverable quarantine mechanism rather than a black hole where failed messages disappear.
