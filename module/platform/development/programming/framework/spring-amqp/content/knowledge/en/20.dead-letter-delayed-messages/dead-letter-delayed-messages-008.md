# Distinguishing application republish from broker dead-lettering

In an asynchronous processing system using **RabbitMQ and Spring AMQP**, an unprocessable message often needs to move elsewhere for inspection, reprocessing, or failure evidence capture. Two approaches are easily confused:

- **Application republish:** the application actively sends a message via `RabbitTemplate` (or via `RepublishMessageRecoverer`) to a target exchange, then completes the original message consumption.
- **Broker dead-letter:** the application or a RabbitMQ mechanism causes a message to become a *dead letter*; RabbitMQ automatically transfers it from the source queue through a **dead-letter exchange (DLX)** to a routed destination queue.

Both can deliver failed messages into a storage queue, yet they differ in **who initiates the send, trigger conditions, ACK/NACK handling, metadata, retries, and delivery guarantees**. Distinguishing the two accurately is foundational for designing bounded retries, error queues, and safe replay workflows.

## 1. The core difference

Suppose a service receives order-creation events from `orders.work` and needs to move unprocessable orders to an inspection queue.

### Application republish

```text
orders.work --deliver message--> @RabbitListener
                                      |
                                      | error handling / retries exhausted
                                      v
                          RabbitTemplate.publish(...)
                                      |
                                      v
                          orders.errors (exchange)
                                      |
                                      v
                            orders.parking (queue)

Consumer completes/ACKs the original delivery after republish succeeds.
```

The application decides **whether to forward**, where to send, and how to package the body and headers. The destination is chosen in application code or app config. A brand-new publish operation originates from the client; application republish **does not automatically generate the `x-death` header**.

### Broker dead-letter

```text
orders.work (configured with DLX)
          |
          | basic.reject / basic.nack with requeue=false
          | or TTL expired, queue limit exceeded, ...
          v
  RabbitMQ moves message through orders.dlx
          |
          v
      orders.dead

No RabbitTemplate.publish(...) from the consumer for this transfer.
```

The consumer may inform the broker that the delivery is **rejected without requeue**. RabbitMQ looks up the **source queue's** DLX, republishes internally, and updates dead-letter metadata such as `x-death`. Other dead-letter reasons, such as TTL expiration, can occur even when no consumer is running.

> **Key point:** Internally, dead-lettering also involves publishing to an exchange, but that action is executed by the **broker** per queue policy. Throughout this lesson, "republish" refers to the **application actively publishing** via a messaging API.

## 2. Comparison table

| Criterion | Application republish | Broker dead-letter |
|---|---|---|
| Who initiates the send? | Application code: `RabbitTemplate`, recoverer, or service | RabbitMQ, based on delivery outcome or queue state |
| Trigger condition | Business rules, exceptions, exhausted retries, manual trigger... | Reject/NACK with `requeue=false`, message TTL expiry, queue length limit exceeded, quorum queue `delivery-limit` exceeded |
| Target exchange | Specified by the app at publish time | `x-dead-letter-exchange` or DLX policy on the source queue |
| Target routing key | Specified by the app | Uses `x-dead-letter-routing-key` if set; otherwise RabbitMQ uses original routing key per dead-letter rules |
| Original delivery | App must conclude with appropriate ACK; in `AUTO` listener mode, returning normally leads to ACK | Reject/NACK `requeue=false` ends the delivery; broker handles dead-lettering |
| Default trace | Can attach exception details, original exchange, original routing key; implementation-dependent | Broker adds/updates `x-death` and related dead-letter headers |
| Payload transformation | Easy to build a new payload, normalize error info, mask sensitive data | Keeps original body; mainly updates metadata during dead-lettering |
| Retry control | In-listener retry, retry interceptor, or app publishing to a retry queue | DLX combined with TTL/retry queues; must cap cycles and avoid loops |
| Primary risk | Publish fails or is unconfirmed yet original is ACKed; ACK fails after publish causing duplicates | Broken DLX/binding or destination refuses; default dead-lettering does not guarantee durable delivery |
| Best suited for | Need business-level decisions or custom failure context enrichment | Need uniform queue-level handling for rejected, expired, or overflowed messages |

**ACK, NACK, reject, and republish are distinct actions.** Sending a new message does not automatically ACK the old delivery. Conversely, ACKing the original delivery does not automatically create a new message on an error queue.

## 3. Broker dead-letter: configuration and flow

### 3.1. Reasons RabbitMQ dead-letters

A message in a queue can become a dead letter when:

1. Consumer sends `basic.reject(deliveryTag, false)` or `basic.nack(deliveryTag, false, false)`. The final `false` parameter means **do not requeue**.
2. The message's time-to-live (TTL) expires in the queue.
3. The queue exceeds its length limit and the message is evicted per limit configuration.
4. On a **quorum queue**, the message exceeds its delivery limit (`delivery-limit`).

Note: `basic.nack(deliveryTag, false, true)` requests **requeue**, so it is not a direct move to the DLX. Calling `basicAck` on failure likewise never triggers a DLX.

### 3.2. Defining the Spring AMQP topology

The example below uses two direct exchanges and two queues. `orders.work` is declared with a DLX. Bindings route messages with key `orders.created` to the work queue, and dead-lettered messages with key `orders.failed` to the dead queue.

```java
@Configuration
public class OrderDlxTopology {
    @Bean
    Declarables orderTopology() {
        DirectExchange main = new DirectExchange("orders.main");
        DirectExchange dlx = new DirectExchange("orders.dlx");

        Queue work = QueueBuilder.durable("orders.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();
        Queue dead = QueueBuilder.durable("orders.dead").build();

        return new Declarables(
                main, dlx, work, dead,
                BindingBuilder.bind(work).to(main).with("orders.created"),
                BindingBuilder.bind(dead).to(dlx).with("orders.failed")
        );
    }
}
```

The classes used come from Spring AMQP, notably `Declarables`, `QueueBuilder`, `DirectExchange`, and `BindingBuilder`. Application-level RabbitMQ declaration must be enabled with permissions to create the corresponding exchanges, queues, and bindings.

This example illustrates **queue arguments**. In operations, you can configure DLX using a **RabbitMQ policy** to change rules without redeclaring queues or redeploying the app. If a queue already exists with incompatible arguments, redeclaration may be rejected by the broker; plan topology changes deliberately.

### 3.3. Consumer rejecting so the broker dead-letters

With a default listener using `AUTO` acknowledgment mode, the application can throw `AmqpRejectAndDontRequeueException` for errors that should not be retried:

```java
@Component
public class OrderConsumer {
    private final OrderService orderService;

    public OrderConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.work")
    public void receive(Message message) {
        try {
            orderService.process(message.getBody());
        } catch (InvalidOrderException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order", ex);
        }
    }
}
```

`OrderService` and `InvalidOrderException` are hypothetical business components. When the listener throws that exception, the container rejects the delivery with `requeue=false`; RabbitMQ transfers the message from `orders.work` to `orders.dlx`, then into `orders.dead` via the declared binding. The example never calls `RabbitTemplate.convertAndSend`.

If the application selects `ackMode = MANUAL`, the equivalent call is:

```java
// deliveryTag obtained from message.getMessageProperties().getDeliveryTag()
channel.basicReject(deliveryTag, false); // no requeue -> eligible for dead-letter
```

**Reject alone is not enough:** the source queue must have a valid DLX, the target exchange must exist, and a route to the destination queue must exist. Without a DLX, a message rejected without requeue is discarded from the source queue without appearing in an error queue.

### 3.4. Broker-added metadata

For messages passing through a DLX, RabbitMQ manages the `x-death` header. This is dead-letter history recording fields such as queue, reason (`rejected`, `expired`, `maxlen`, `delivery_limit`), count, exchange, and related routing keys. The broker may aggregate matching events into a counter rather than appending a new entry each time.

Conceptual structure example:

```yaml
x-death:
  - queue: orders.work
    reason: rejected
    count: 1
    exchange: orders.main
x-first-death-queue: orders.work
x-first-death-reason: rejected
```

This structure is illustrative only; AMQP data types, additional headers, and exact representation may vary across broker/client versions. `x-death` reflects **broker dead-letter events**, not total business execution attempts inside the application.

## 4. Application republish: active re-sending from Spring AMQP

Application republish is commonly used when an application needs to send a copy of a failed message to a dedicated exchange after exhausting local retries. It also fits when you want to construct a new *failure event* containing business data, error reasons, or tracing context chosen by the application.

### 4.1. Using `RepublishMessageRecoverer` after retries

Spring AMQP provides `RepublishMessageRecoverer`. The recoverer receives the original message and exception once retries are exhausted, then uses `RabbitTemplate` to publish to a configured exchange/routing key.

```java
@Configuration
public class AppRepublishConfig {
    @Bean
    Declarables errorTopology() {
        DirectExchange errors = new DirectExchange("orders.errors");
        Queue parking = QueueBuilder.durable("orders.parking").build();

        return new Declarables(
                errors, parking,
                BindingBuilder.bind(parking)
                        .to(errors).with("orders.failed")
        );
    }

    @Bean
    RetryOperationsInterceptor republishRecovery(RabbitTemplate template) {
        return RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(500L, 2.0, 2000L)
                .recoverer(new RepublishMessageRecoverer(
                        template, "orders.errors", "orders.failed"))
                .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory republishFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor republishRecovery) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAdviceChain(republishRecovery);
        return factory;
    }
}
```

Listener using this factory:

```java
@RabbitListener(
        queues = "orders.work",
        containerFactory = "republishFactory")
public void receiveOrder(byte[] body) {
    orderService.process(body); // May throw an exception
}
```

Flow in this configuration:

1. Container receives delivery from `orders.work` and invokes the listener.
2. Listener fails; the retry interceptor retries up to three attempts per config. These invocations are **application-side retries** and do not automatically create `x-death`.
3. Once retries are exhausted, `RepublishMessageRecoverer` publishes the message to exchange `orders.errors` with routing key `orders.failed`.
4. If the recoverer finishes normally, the failure is considered recovered; in `AUTO` ack mode, the container completes/ACKs the original delivery.
5. The broker routes the newly published message to `orders.parking` via the error exchange binding.

`RepublishMessageRecoverer` typically adds headers carrying exception and origin details, such as `x-exception-message`, `x-exception-stacktrace`, `x-original-exchange`, and `x-original-routingKey`. This metadata is added by the **application/recoverer**; it does not mean the message went through a DLX.

> The broker DLX and application republish configs above are **two illustrative options for comparison**. When applying to `orders.work`, define the error path clearly. A recoverer that publishes successfully and ACKs the original delivery will not trigger the DLX for that delivery; the DLX may still apply to other rejections or TTL expirations.

### 4.2. Manual republishing with `RabbitTemplate`

If business logic must transform the message content, you can call directly:

```java
rabbitTemplate.convertAndSend(
        "orders.errors",
        "orders.failed",
        failedOrderEvent,
        outbound -> {
            outbound.getMessageProperties()
                    .setHeader("failure-code", "ORDER_VALIDATION");
            return outbound;
        }
);
```

`failedOrderEvent` is failure data constructed by the app. With a listener in `MANUAL` mode, only after confirming the publish to the destination per your reliability requirements should the app send `basicAck` for the source delivery. In `AUTO` mode, normal listener completion generally leads to ACK. Calling `convertAndSend` and ACKing immediately without checking publisher confirms and routing results risks losing messages if publishing fails.

## 5. Reliability: publish, ACK, and dead-lettering are not an atomic transaction by default

### 5.1. Application republish has a gap between two operations

A common sequence is **publish failed message → ACK source message**. These two actions do not automatically form an atomic transaction:

| Failure timing | Possible consequence | Risk mitigation |
|---|---|---|
| Publish fails but original delivery is ACKed | Failed message may be lost | Only ACK after appropriate publish confirmation |
| Publish to broker succeeds but source ACK fails | Source message may be redelivered, producing a duplicate | Destination consumer and handler must be **idempotent** by message/business ID |
| Exchange accepts publish but has no matching binding | Broker publish confirm may ACK yet the message never reaches a target queue | Enable and handle **publisher returns** with `mandatory` when detecting unroutables |
| Recoverer/consumer crashes between the two steps | State of the two message copies can diverge | Safe retry, deduplication; use an outbox when coupling to DB state |

Spring Boot config snippet to enable send verification:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This config **only enables receiving confirms/returns**. Your application or chosen recoverer must actually wait for and check the outcome before treating republish as successful. Publisher confirm verifies the broker handled the publish per confirm semantics; it does not replace routing checks or guarantee downstream business completion.

When business logic both updates a database and emits a message, a **transactional outbox** helps keep emitted events consistent with committed state; this still requires duplicate handling at the consumer.

### 5.2. Broker dead-lettering also has limits

A DLX offloads publishing responsibility from the consumer, yet **does not unconditionally guarantee every dead letter lands in the target queue**. A missing target exchange, wrong binding, unavailable target queue, or broker transfer failure are all scenarios to consider.

Under standard dead-letter configurations, RabbitMQ may transfer with **at-most-once** semantics and risk message loss if the destination cannot accept it. Certain **quorum queue** setups support **at-least-once** dead-lettering with their own prerequisites and resource trade-offs; do not assume every queue carries this guarantee.

Consequently, both approaches require monitoring error queues, verifying topology, catching unrouted/returned messages, and designing deduplication downstream.

## 6. Relation to retries and delayed messages

A message can be retried **without** dead-lettering: a retry interceptor re-invokes the handler, or a consumer NACKs with `requeue=true` for broker redelivery. However, continuous requeuing without caps/backoff can cause a hot loop, spiking CPU and clogging the queue.

RabbitMQ also supports the **TTL + DLX retry queue** pattern:

```text
orders.work --reject/requeue=false--> orders.retry.exchange
                                         |
                                         v
                                  orders.retry.10s
                                    (TTL 10 seconds)
                                         |
                                   TTL expired, DLX
                                         v
                                    orders.main
                                         |
                                         v
                                    orders.work
```

In this pattern, **both DLX hops are executed by the broker**. The retry queue's TTL creates the delay; the message returns to the work queue upon expiration. You must define a maximum retry count and a final path to a parking/dead queue. Improper circular routing can cause infinite retries; RabbitMQ also detects certain dead-letter loops to prevent endless cycling lacking consumer rejections.

If the application wants to choose delay durations per error type or customize payloads, it can **republish to a retry exchange/queue**. Here the publish is an app action, while the TTL expiration from the retry queue back to the work queue remains a broker dead-letter. A pipeline can **combine both**, provided retry-count conventions and ACK responsibilities are clearly defined.

Do not rely solely on `x-death.count` as business attempt count in every case: this counter tracks **dead-letter events** and reasons, excluding local Java retries. If the app manually republishes a message that was previously dead-lettered, watch out for carried-over history headers; use a dedicated business retry counter if needed.

## 7. Choosing the right mechanism per scenario

| Scenario | Preferred option | Why |
|---|---|---|
| Message expires by TTL while waiting in a queue | Broker dead-letter | Consumer does not need to run to detect expiration |
| Consumer flags invalid payload and just needs raw message moved to error queue | Reject/NACK without requeue + DLX | Simple rule applied uniformly at queue level |
| Need to attach stack trace, business error code, or build a custom failure event | Application republish | App has business context to craft payload and headers |
| Short transient retry with backoff in-JVM, then route to parking queue | Retry interceptor + `RepublishMessageRecoverer` | Controls attempt count and fallback inside Spring AMQP |
| Delay via queue TTL then return message to original queue | TTL + DLX | Broker handles expiration and re-routing |
| Need tight control over error publish and source ACK | Evaluate both per queue and business guarantees | Must assess publisher confirms, returns, quorum dead-lettering, idempotency, and recovery |

### Common misconceptions

- **"NACK guarantees it enters the DLQ."** False: `requeue=true` returns the message to consumption; `requeue=false` only leads to the DLQ when DLX and bindings are properly configured and working.
- **"`RabbitTemplate.convertAndSend` creates `x-death`."** False: the dead-letter header is managed by the broker upon dead-letter events; an app might carry over historical headers if copying messages.
- **"`RepublishMessageRecoverer` returning means the error queue finished processing."** False: the recoverer only performs the publish; consuming the error queue is a separate process.
- **"Publisher confirm ACK means the message reached the intended queue."** Incomplete: check routing and publisher returns if a message might have no destination.
- **"Having a DLX means zero message loss."** False: check the limits of the specific queue type and dead-letter strategy.
- **"Retried three times in Spring so `x-death.count` must be three."** False: in-listener retries do not necessarily pass the message through a DLX.

## 8. Verification lab

Run two isolated scenarios in a test RabbitMQ environment; give each scenario a distinct message ID for easy tracking.

1. **Verify broker DLX:** Declare `orders.main`, `orders.work`, `orders.dlx`, `orders.dead`, and bindings as in section 3. Publish an invalid message to `orders.main` with routing key `orders.created`. Have the listener throw `AmqpRejectAndDontRequeueException`. Confirm the message leaves the source queue and appears in `orders.dead`; check that `x-death` shows reason `rejected`.
2. **Verify app republish:** Configure `orders.errors`, `orders.parking`, and the retry factory from section 4; have the listener fail across all three attempts. Confirm the message lands in `orders.parking` with exception details added by the recoverer; the original delivery completes. Do not expect a new `x-death` merely from republishing.
3. **Change one variable:** In the broker scenario, try `requeue=true` and compare; in the app scenario, test an unbound routing key with publisher returns enabled. Observe where the message resides, whether the consumer is re-invoked, and how the app receives publish-failure signals.
4. **Verify duplicate handling:** Reuse the same business ID while simulating a successful publish followed by an incomplete source ACK; confirm the destination consumer ignores the already-processed event.

When observing, distinguish **messages ready**, **messages unacknowledged**, redeliveries (`redelivered`), error-queue messages, `x-death`, and application logs/publisher confirms. These metrics describe different stages and do not substitute for one another.

## 9. Summary

**Application republish** is Spring AMQP code actively sending a new message—ideal when you need in-app retries, destination selection, and custom error context. **Broker dead-letter** is RabbitMQ moving a message based on delivery/queue state and DLX configuration—ideal for rejections, TTL expirations, and queue limits. With either approach, verify routing paths, assign clear ACK/NACK ownership, cap retries, monitor failed messages, and design for duplicate handling so asynchronous processing remains reliable.
