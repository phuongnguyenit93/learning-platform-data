# End-to-End Flow from Message Creation to Processing and Confirmation

In a Spring application, a task does not always have to run directly inside the HTTP request thread. For example, after recording an order, the system can emit a message for another service to generate notifications, update statistics, or synchronize data. **Spring AMQP** connects Java applications to RabbitMQ: the sending side typically uses `RabbitTemplate`, while the receiving side typically uses `@RabbitListener`.

This lesson traces **a single message from creation, publishing, routing, queuing, and processing through to confirmation**. The goal is to clearly distinguish three events that are frequently confused:

1. The sending application invoked the publish call.
2. RabbitMQ accepted the message on the broker side.
3. The receiving application successfully processed and acknowledged that delivery.

These three events happen at different moments; the success of an earlier event **does not automatically prove** the success of a later one.

## 1. Components in a Single Message Delivery

| Component | Responsibility in the Flow |
| --- | --- |
| **Producer** | Creates the message content and invokes `RabbitTemplate.convertAndSend(...)`. |
| **RabbitTemplate** | Converts the payload into an AMQP message and publishes it over a connection/channel to the broker. |
| **Exchange** | Receives new messages and decides routing based on exchange type, routing key, and bindings. |
| **Binding** | Rule connecting an exchange to a queue; with a direct exchange, the binding key is compared against the routing key. |
| **Queue** | Holds messages ready for delivery to consumers, per queue durability and policy settings. |
| **Consumer / @RabbitListener** | Receives deliveries and executes business logic; may succeed or fail. |
| **Publisher confirm** | Signal sent by the broker **to the producer** confirming the publish was handled by the broker. |
| **Consumer acknowledgment (ack)** | Signal sent by the consumer **to the broker** after processing a delivery so the broker can clear it from unacknowledged state. |

For example, suppose a system uses:

- Exchange `orders.events` (type `direct`).
- Routing key `order.created`.
- Binding from that exchange to queue `orders.created.q` with binding key `order.created`.
- Listener reading from `orders.created.q` to handle order-created events.

With a **direct exchange**, messages carrying routing key `order.created` are routed to queues with matching binding keys. One exchange can route to multiple queues; one queue can also have multiple bindings. Consumers read from **queues**, never directly from exchanges.

## 2. End-to-End Sequence Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant A as API / OrderService
    participant P as RabbitTemplate
    participant B as RabbitMQ broker
    participant C as @RabbitListener
    A->>A: Create event with ID, payload
    A->>P: convertAndSend(exchange, key, event)
    P->>B: basic.publish
    B->>B: Exchange + binding -> queue
    opt Publisher confirms enabled
        B-->>P: Publisher basic.ack / basic.nack
    end
    B->>C: Deliver message from queue
    C->>C: Process business logic
    alt Processing succeeds
        C-->>B: Consumer basic.ack
    else Processing fails
        C-->>B: basic.nack / basic.reject
        B->>B: Requeue / dead-letter / discard per config
    end
~~~

**Read the diagram as two separate confirmation loops:**

- **Publish loop**: `producer → broker → producer`. Publisher confirms indicate that the broker handled the publish; they **do not confirm** that the listener's business logic ran.
- **Consume loop**: `broker → consumer → broker`. Consumer acks indicate that a delivery was accepted by the consumer after processing; they **do not replace** publisher confirms.

The `basic.return` path is another distinct case: if the `mandatory` flag is enabled and the broker cannot route the message to any queue, the broker can return the message to the producer. A publish **can receive a publisher-confirm ACK and still be returned because no queue matched**. Therefore, when routing assurance is required, the application must check both confirms and returned messages.

## 3. Tracing Each Stage in Detail

### Step 1 — Create the Message

The producer determines **what event occurred**, the **event identifier key**, the content, and any necessary metadata. For example:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "orderId": "ORD-1001",
  "occurredAt": "2026-11-26T01:30:00Z"
}
~~~

The payload does not have to be JSON; `RabbitTemplate` can send strings, bytes, or objects via a `MessageConverter`. When sending objects as JSON, both sides must agree on format, data types, and compatibility rules as the schema evolves. `eventId` is particularly useful for deduplicating repeated side effects when a message is redelivered.

### Step 2 — Producer Publishes via RabbitTemplate

Common call:

~~~java
rabbitTemplate.convertAndSend(
    "orders.events",
    "order.created",
    "ORD-1001"
);
~~~

Here `orders.events` is the **exchange**, `order.created` is the **routing key**, and `ORD-1001` is a sample payload. The call returning does not mean the listener finished processing. If the application needs to know whether the broker confirmed the publish, configure and track **publisher confirms**.

### Step 3 — Exchange Routes via Bindings

The broker receives the publish, inspects the exchange's bindings, and selects target queues. With the direct exchange in the example:

~~~text
basic.publish(exchange="orders.events", routingKey="order.created")
                     |
                     v
                orders.events
                     |
           binding key "order.created"
                     |
                     v
               orders.created.q
~~~

If no matching binding exists, the message may reach no queue. When `mandatory=false` (the default in many configurations), an unroutable message can be dropped without the producer receiving `basic.return`. With `mandatory=true`, monitor returned messages to catch topology/routing issues.

### Step 4 — Message Waits in the Queue

RabbitMQ tracks **ready** messages (waiting to be delivered) and **unacknowledged** messages (delivered but not yet confirmed by a consumer). A queue can have multiple consumers, and RabbitMQ distributes deliveries according to consumer availability, prefetch, and other conditions.

A **durable queue** keeps the queue definition across broker restarts; it is **not sufficient on its own** to guarantee all messages survive failures. Durability also depends on the message delivery mode, queue type, replication/persistence policies, and the exact point at which the broker confirmed the publish. For critical data, design appropriate queues, persistent messages, and publisher confirms together.

### Step 5 — Listener Receives and Executes Business Logic

Spring AMQP's container receives the message from the queue and invokes the `@RabbitListener` method. Processing may involve writing to a database, sending notifications, or updating state. Distinguish **receiving a delivery** from **completing side effects**: if the process crashes midway, the broker may not have received an ack, making redelivery possible.

### Step 6 — Acknowledge or Handle Failure

In Spring AMQP, key modes are:

| Listener Mode | Behavior |
| --- | --- |
| `AUTO` | **Spring listener container** sends an ack after the listener completes successfully. When the listener throws an error, the container decides reject/nack based on configuration and error type. This is not AMQP `autoAck=true`. |
| `MANUAL` | Application explicitly invokes `basicAck`, `basicNack`, or `basicReject` on the channel; must ensure every delivery is properly acknowledged. |
| `NONE` | RabbitMQ delivers messages with AMQP auto-ack; the broker treats the delivery as confirmed upon dispatch, even if business code has not finished yet. |

In `AUTO` mode, if the listener returns normally, Spring sends an ack; if it throws an exception, the message may be requeued under default or configured policies. Never let permanent errors create an **infinite requeue** loop.

## 4. Minimal Example with Spring Boot

The example below uses Java and `spring-boot-starter-amqp`. Start RabbitMQ at `localhost:5672` before running the application; a local instance with a development user works well. The illustrative classes are placed in the same package to share topology constants.

### 4.1. Dependencies and Connection Configuration

If using Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
~~~

In `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
~~~

The `guest` account is only suitable for local RabbitMQ environments and is typically restricted to connections from `localhost`. Real deployments should use dedicated accounts, permissions, and connection settings.

### 4.2. Declaring the Exchange, Queue, and Binding

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AmqpTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
            .to(ordersExchange)
            .with(ROUTING_KEY);
    }
}
~~~

Once connected and declared, Spring AMQP can register these topology beans with RabbitMQ through its admin mechanism. The `orders.created.q` queue now has a binding matching routing key `order.created`.

### 4.3. Sending Messages

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
            AmqpTopology.EXCHANGE,
            AmqpTopology.ROUTING_KEY,
            orderId
        );
    }
}
~~~

To trigger event publishing via HTTP during practice:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderDemoController {
    private final OrderEventPublisher publisher;

    public OrderDemoController(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/demo/orders/{orderId}")
    public ResponseEntity<String> publish(@PathVariable String orderId) {
        publisher.publishCreated(orderId);
        return ResponseEntity.accepted().body("Publish requested: " + orderId);
    }
}
~~~

The HTTP `202 Accepted` response here only indicates that the sample app executed the send call; it **does not promise** the consumer has finished processing. Real APIs must design status reporting that accurately reflects the guarantees the system provides.

### 4.4. Receiving and Processing Messages

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = AmqpTopology.QUEUE)
    public void handle(String orderId) {
        // Simple example; in production, business logic must be idempotent.
        System.out.println("Processed order created event: " + orderId);
    }
}
~~~

Try calling:

~~~bash
curl -X POST http://localhost:8080/demo/orders/ORD-1001
~~~

Observe the log line from the listener. With `acknowledge-mode: auto`, when `handle` returns normally, the container sends a consumer ack. If you add `throw new IllegalStateException("fail");` to the listener, observe whether the message is redelivered; exact behavior depends on active retry/requeue policies.

## 5. Two Confirmation Layers: Publisher Confirm and Consumer Ack

An application must clearly distinguish the signals it observes:

| Signal | Sender → Receiver | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| `convertAndSend` returns | Client code → producer | The publish call completed locally without throwing a synchronous exception. | That the broker accepted/routed it, or that a consumer processed it. |
| **Publisher confirm ACK** | Broker → producer | The broker handled the publish and confirmed per queue/broker semantics. | That the listener completed business logic; or that the message reached a queue unless returns are checked. |
| **Publisher confirm NACK** | Broker → producer | The broker could not confirm that publish. | That the consumer received or processed it. |
| **Returned message** | Broker → producer | The message was unroutable under `mandatory` semantics. | Whether the listener ran, since the message never entered the intended queue. |
| **Consumer ACK** | Consumer → broker | The consumer confirmed the delivery and the broker can clear its unacked state. | That the publisher has deduplication, or that consumer side effects ran exactly once. |
| **Consumer NACK/REJECT** | Consumer → broker | The delivery was rejected; broker acts per `requeue` and DLX configuration. | That the message will definitely be retried successfully. |

### 5.1. Enabling Publisher Confirms and Returned Messages

Additional `application.yml` configuration:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Merge the snippet above into the existing `spring.rabbitmq` configuration tree—do not create two separate `spring` blocks in one file. With publisher confirms enabled, the producer can attach `CorrelationData` to correlate confirms with sent messages:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData data = new CorrelationData("evt-1001");
rabbitTemplate.convertAndSend(
    AmqpTopology.EXCHANGE,
    AmqpTopology.ROUTING_KEY,
    "ORD-1001",
    data
);

data.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        // Could not obtain confirm result: record and reconcile.
        return;
    }
    if (confirm.isAck()) {
        // Broker confirmed publish; still check for returned messages.
    } else {
        // Broker NACK: log the reason from confirm.getReason().
    }
});
~~~

This snippet belongs **inside a method of a bean that holds `rabbitTemplate`**. In real flows, log with `eventId`, track timeouts or missing confirms, and configure `RabbitTemplate.ReturnsCallback` to handle returned messages. With correlated confirms, returned message info can also be attached to `CorrelationData`. **Do not blindly retry every missing confirm as a brand-new business record**: the broker may have received the publish while the confirmation was lost, causing duplicate emission.

### 5.2. When Is Manual Ack Needed?

`MANUAL` mode is useful when an application needs to decide ack/nack after a custom sequence of operations. Illustrative example:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = AmqpTopology.QUEUE, ackMode = "MANUAL")
public void handleManually(Message message, Channel channel) throws IOException {
    long deliveryTag = message.getMessageProperties().getDeliveryTag();
    try {
        processBusinessOperation(message);
        channel.basicAck(deliveryTag, false);
    } catch (TemporaryFailure ex) {
        channel.basicNack(deliveryTag, false, true);  // requeue
    } catch (PermanentFailure ex) {
        channel.basicReject(deliveryTag, false);     // do not requeue
    }
}
~~~

`processBusinessOperation`, `TemporaryFailure`, and `PermanentFailure` are illustrative names to be implemented per business logic. In the example, `false` for the `multiple` parameter means confirming only the **current delivery tag**, not a batch. When rejecting with `requeue=false`, the message goes to a dead-letter queue only if a matching dead-letter mechanism is declared; otherwise, it can be discarded. Never both ack and nack the same delivery, or reuse a delivery tag on a closed channel.

For typical workloads, `AUTO` combined with retries, error handling, dead-lettering, and idempotency can be easier to operate than `MANUAL`. Consumer error handling must be designed consistently with the chosen ack mode.

## 6. What Happens If the System Fails Mid-Flight?

| Failure Point | Possible Symptom | Appropriate Handling |
| --- | --- | --- |
| Producer fails before publishing | No message exists on the broker yet. | Persist state and retry according to policy. |
| Broker receives publish but producer loses confirm | Producer does not know whether the publish succeeded. | Reconcile using a stable `eventId` and idempotent consumers. |
| Wrong exchange/routing key/binding | Publish may not enter the expected queue. | Verify topology; enable `mandatory` and handle returned messages. |
| Consumer fails mid-processing | Unacked delivery may be requeued or dead-lettered. | Bounded retries; classify transient vs. permanent errors. |
| Consumer commits DB then disconnects before ACK | Broker may redeliver the exact same event. | Record processed `eventId` within the business transaction. |
| Listener fails permanently and keeps requeuing | Message loops repeatedly, wasting resources and blocking progress. | Bounded retry with backoff; route to DLQ for investigation. |

### Why Must Duplicates Be Handled?

Suppose a listener deducts inventory in the database, but the RabbitMQ connection drops before `basic.ack` reaches the broker. After the consumer reconnects, the broker may **redeliver the same message**. If the listener deducts inventory a second time, data becomes corrupted even though the message broker is operating correctly.

A practical safeguard is assigning a unique `eventId`, recording processed markers with a unique constraint, and placing **marker insertion + business mutation** inside the same database transaction whenever possible. That way, redeliveries can be safely detected and skipped. The standard delivery pattern is therefore **at-least-once + idempotent consumer**—never assume the broker alone guarantees exactly-once business side effects.

### When Updating the DB and Publishing Together

Another scenario is when the application commits an order to the DB but stops before publishing the event. A database transaction does not automatically encompass publishing to RabbitMQ. When both actions must go together for business integrity, use a **transactional outbox**: save the order and an event record in the same DB transaction; a separate process publishes from the outbox, tracks confirms, and marks records sent. This still requires handling duplicate sends and idempotent consumers.

## 7. Observing the Flow and Finding Bottlenecks

When debugging, correlate **message ID/event ID**, routing key, target queue, and key metrics:

- **Publish / confirm / return**: did the app publish, did the broker ACK/NACK, were any messages returned due to misrouting?
- **Messages ready**: messages waiting to be delivered, possibly due to missing or slow consumers.
- **Messages unacknowledged**: delivered messages not yet acked, possibly due to slow listeners or misconfigured prefetch/concurrency.
- **Consumer count, redelivered**: are consumers active, are messages being redelivered repeatedly?
- **Retries, dead-letter queue**: are errors resolving or looping indefinitely, is the DLQ accumulating?

For example, if publishes are confirmed yet `messages_ready` rises steadily, verify whether listeners are connected and consuming from the exact queue name. If `messages_unacknowledged` rises, inspect processing time, timeouts, blocking I/O, and prefetch settings. If the queue stays empty while the producer receives returned messages, check exchange, bindings, and routing key first.

The RabbitMQ Management UI (when enabled) lets you view queues, ready/unacked counts, consumers, and ingress/egress rates. In production systems, set up dashboards, DLQ alerts, and logs tagged with `eventId` across producer and consumer.

## 8. Hands-On Exercise Tracing a Single Message

Execute sequentially in a development environment:

1. Start RabbitMQ and the Spring Boot application; confirm exchange `orders.events`, queue `orders.created.q`, and binding `order.created` exist.
2. Call `POST /demo/orders/ORD-1001`; verify the listener receives `ORD-1001` and the message does not remain unacknowledged.
3. Stop the listener or consumer application (if producer/consumer are split) and publish more messages; watch `messages_ready` climb, then restart the consumer to see messages delivered.
4. Intentionally make the listener throw an exception; note the existing requeue behavior, then configure bounded retries and a dead-letter queue to avoid infinite loops.
5. Test an unbound routing key with `mandatory=true` and a returns callback enabled; compare **returned message**, **publisher confirm**, and **consumer ack**.
6. Simulate processing the same `eventId` twice and add an idempotency check; the final business outcome must match processing it once.

**Self-check question:** If a producer received a publisher confirm ACK yet no listener log appears, where should you check first? The answer should progress from returned messages and topology to queue ready/unacked counts, consumer connectivity, and error logs; a publisher confirm ACK alone does not guarantee the listener ran.

## 9. Takeaways on the Delivery Chain

`RabbitTemplate → exchange → binding → queue → @RabbitListener → consumer ack` is the fundamental message delivery flow. Publisher confirms live on the **publish** side; consumer acks live on the **delivery processing** side; returned messages catch a class of **routing** errors. To turn this flow into reliable asynchronous processing, applications also need retry/dead-letter strategies, idempotency, proper durability configuration, and end-to-end observability.
