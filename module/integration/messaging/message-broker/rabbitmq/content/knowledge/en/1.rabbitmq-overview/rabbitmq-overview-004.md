# Publisher, Broker, and Consumer in RabbitMQ: Each Party's Responsibilities

## Lesson Objectives

In an asynchronous messaging system, one application does not necessarily call another directly. The **publisher** sends messages to the **RabbitMQ broker**; the broker routes and holds messages in a **queue**; the **consumer** receives and processes messages when capable. After this lesson, you can:

- Explain the responsibilities and boundaries of publisher, broker, and consumer.
- Trace a message's path through **exchange → binding → queue → consumer**.
- Distinguish **publisher confirm** from **consumer acknowledgement** (ack).
- Identify which party handles errors when sending fails, routing fails, or business processing fails.
- Read a Java/Spring AMQP example containing a publisher, broker configuration, and consumer.

Running example: **Order Service** emits an `order.created` event when an order is created. **Billing Service** receives the event to create a payment request. RabbitMQ allows both services not to run at the same time and not to know each other's direct network addresses.

## 1. Three Roles and Responsibility Boundaries

| Component | What Is It? | Primary Responsibilities | What Not to Assume |
| --- | --- | --- | --- |
| **Publisher (producer)** | Application that emits messages; e.g., Order Service | Build payload and metadata matching the contract, choose exchange and routing key, send message, track publish outcome, and handle cases where broker receipt is uncertain | Calling `publish()` successfully means the consumer has processed the order |
| **Broker (RabbitMQ)** | RabbitMQ server/cluster managing exchanges, bindings, queues, and connections | Accept publishes, route per configuration, store/buffer messages in queues, deliver to consumers, manage delivery state and operational policies | The broker understands or executes Billing Service's invoicing business logic |
| **Consumer** | Application subscribed to receive messages from a queue; e.g., Billing Service | Receive, validate, and decode payload, execute business logic, handle duplicates/errors, send appropriate ack/nack, and control processing rate | Merely receiving data allows acking, even before the business task is complete |

**Roles are tied to a message flow, not fixed to an application.** Billing Service is a consumer of `order.created`, yet may simultaneously be a publisher of the `invoice.created` event. A queue can also serve multiple consumers.

### Parts *Inside* the Broker

- **Exchange:** the point publishers send messages to in the AMQP 0-9-1 model. The exchange decides which queue(s) receive the message based on exchange type and bindings.
- **Binding:** a link between an exchange and a queue (or another exchange), optionally with a binding key/routing conditions.
- **Queue:** where messages wait to be delivered; consumers read from queues, not directly from exchanges.
- **Routing key:** a string attached by the publisher when publishing; how it is used depends on exchange type. With a **direct exchange**, the routing key must match the binding key to route to the corresponding queue. With a **fanout exchange**, the routing key is typically ignored; with a **topic exchange**, patterns like `orders.*` and `orders.#` are used for matching.

> **Common pitfall:** Publishers do not always "send straight to a queue." In AMQP 0-9-1, publishers send to an **exchange**. Cases that look like sending straight to a queue are usually using the **default exchange** (empty-name exchange `""`), which automatically routes by queue name.

## 2. Path of a Message

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"publish: orders.created"| X["Exchange<br/>orders.events (direct)"]
    X -->|"binding key: orders.created"| Q["Queue<br/>billing.orders.q"]
    Q -->|"deliver"| C["Billing Service<br/>Consumer"]
    C -. "ack / nack" .-> Q
    X -. "no matching route" .-> U["Unroutable<br/>return or drop per config"]
```

The example uses direct exchange `orders.events`, queue `billing.orders.q`, and binding key `orders.created`. Typical sequence:

1. **Publisher** creates an event with order data and sends it to exchange `orders.events` with routing key `orders.created`.
2. **Broker** receives the publish and inspects the exchange's bindings.
3. **Exchange** routes a copy of the message to matching queues. A publish can reach **zero, one, or multiple queues**; "having an exchange" does not guarantee there is always a receiving queue.
4. **Queue** holds the message if it cannot be delivered immediately; with an active consumer that has available capacity, the broker can deliver it right away.
5. **Broker** delivers the message from `billing.orders.q` to a consumer subscribed to that queue.
6. **Consumer** executes business logic (for example, recording a payment request in the database).
7. If using **manual acknowledgement**, the consumer sends `basic.ack` *after* successful processing; on failure, the consumer can call `basic.nack`/`basic.reject` with a decision to requeue or not.

There is no direct HTTP call from Order Service to Billing Service in this flow. **Asynchronous** means the time the publisher sends and the time the consumer finishes the work can be significantly separated. RabbitMQ decouples the operating times of the two applications, though it does not automatically guarantee the system never loses data or processes duplicates.

## 3. What Is the Publisher Responsible For?

The publisher is the **owner of emitting messages**.

**Preparing messages matching the contract**

- Choose message/event type and schema version; e.g., `OrderCreatedV1`.
- Pass sufficient data for the consumer to process without putting unnecessary sensitive information into the payload.
- Attach a unique `eventId`, `orderId`, creation timestamp, and `correlationId` (when tracing a transaction across services is needed).
- Select exchange, routing key, and required properties (e.g., `contentType`, persistent mode when durable storage is desired).

**Publishing and tracking outcomes**

- Manage connections to the broker, publish permissions, and connection errors.
- Use **publisher confirms** to know whether the broker has accepted responsibility for the publish according to the queue's semantics. Writing successfully to a socket **is not** enough to infer the broker received and safely stored it.
- When you need to detect messages **with no matching queue**, use `mandatory` along with the `basic.return` receiver mechanism (and handle the corresponding callback) in AMQP 0-9-1. Publisher confirm **does not replace** unroutable detection: the broker can still confirm a publish that cannot be routed.
- Design controlled retries and a stable `eventId`: if connection drops before receiving a confirm, the publisher may not know whether the broker received it. Republishing can create duplicate messages.

**Consistency with business data:** When a business action both writes to a database and emits an event, two separate operations can succeed/fail independently. The **transactional outbox** pattern (writing the event record in the same business transaction, then a separate process publishing it) is one way to reduce that risk. The publisher still needs to track confirms and handle resends.

## 4. What Is the Broker Responsible For?

RabbitMQ is the **owner of message transport and delivery infrastructure**. The broker manages exchanges, bindings, queues, consumer registrations, and delivery states. The broker:

- Checks access permissions within the virtual host, accepting or rejecting connections and operations.
- Routes based on exchange type and bindings; a single message can be copied into multiple queues if multiple routes match.
- Retains messages according to **queue type**, durability policies, memory/disk state, and configured replication mechanisms.
- Coordinates delivery among consumers watching the same queue. Under **competing consumers**, each specific message delivery goes to one consumer at a time; on failure it can be redelivered.
- Limits the number of unacknowledged messages via **prefetch**, performs redelivery when appropriate, and applies dead-lettering when configured.
- Provides logs/metrics for operations: ready/unacked message counts, publish/deliver/ack rates, consumer count, resources, and connection errors.

**The broker does not decide whether a business transaction succeeded.** It only knows protocol delivery signals. Nor does the broker guarantee every message survives server failures solely by queue name: durability also depends on queue type, durable declarations, message persistence, publisher confirms, and cluster configuration.

**A queue is not a copy of a consumer.** Consumers can disconnect while the queue still exists; when they return, they continue receiving remaining messages according to the queue's policy. Conversely, once a message has been acked/deleted, the broker has no responsibility to re-run business logic.

## 5. What Is the Consumer Responsible For?

The consumer is the **owner of business processing after receipt**:

1. Subscribe to the right queue with `read` permission.
2. Validate format, data version, and message validity.
3. Execute business logic: call APIs, write to database, compute; place transactions where appropriate.
4. Make processing **idempotent** when possible, such as using `eventId` and a unique constraint so a redelivered event does not create two invoices.
5. Only **ack** after required business effects have completed or been safely recorded.
6. Classify transient vs. unrecoverable errors; use bounded retries, a dead-letter queue (DLQ), and alerts instead of infinite requeuing.
7. Limit concurrent tasks/prefetch appropriately for resources, monitor processing duration, and shut down the application gracefully.

In AMQP 0-9-1, the broker usually **pushes** deliveries to long-lived consumers via `basic.consume`. Repeatedly polling the queue with `basic.get` is usually inefficient, especially when the queue is empty.

### What About One Queue with Multiple Consumers?

With multiple consumers competing on the **same queue**, each message is delivered to one consumer per delivery attempt; the consumers share load. This **differs** from wanting two services to both receive every event: in that case, typically create **two queues**, each bound appropriately to the same exchange. Systems with retries and parallel consumers should not blindly rely on processing order matching publish order.

## 6. Two Very Different Types of Confirmation

| Signal | Who Sends to Whom? | What Does It Indicate? | What Is **Not** Guaranteed |
| --- | --- | --- | --- |
| **Publisher confirm** | Broker → publisher | Broker has accepted responsibility for the publish per AMQP/routed destination semantics; can be `ack` or `nack` | Consumer has received, finished running, or committed the task |
| **Consumer acknowledgement** (`basic.ack`) | Consumer → broker | Consumer reports the delivery is processed and the broker may remove the message from the queue as appropriate | Publisher is notified that business logic succeeded |
| **Negative acknowledgement** (`basic.nack`/`basic.reject`) | Consumer → broker | Consumer rejects the delivery; can request `requeue=true` or `false` | Error will fix itself or will necessarily be routed to a DLQ |
| **Publish return** (`basic.return`) | Broker → publisher, if a `mandatory` publish cannot be routed | No queue matched this publish | Consumer processing outcome |

Publisher confirms and consumer acknowledgements are **two independent flows**. For instance, the broker may confirm once a message is accepted into a queue, while the consumer is shut down and has processed nothing. When the consumer finishes processing and sends an ack, that ack is also not a business response sent directly to the publisher. If Order Service needs to know the invoice was created, Billing Service should emit **a result event** or implement a separate request/reply pattern.

**Ack trap:** In Spring AMQP, `acknowledge-mode: auto` means the **Spring listener container** decides to send an ack after the listener method finishes successfully; it is not equivalent to AMQP `autoAck=true` (where the broker considers a message acked immediately upon delivery). To decide timing yourself, use `acknowledge-mode: manual`.

## 7. Java Example with Spring AMQP

The following example uses Spring Boot with the `spring-boot-starter-amqp` dependency. To illustrate the flow clearly, the payload is just `orderId` as a `String`. In real applications, use events with a schema/version and unique identifier. The example assumes RabbitMQ is running and connections are configured properly.

### Step 1: Declare Routing Paths on the Broker

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {
    @Bean
    public Declarables orderMessaging() {
        DirectExchange events = new DirectExchange("orders.events", true, false);
        DirectExchange deadLetters = new DirectExchange("orders.dlx", true, false);

        Queue queue = QueueBuilder.durable("billing.orders.q")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("billing.failed")
                .build();
        Queue deadQueue = QueueBuilder.durable("billing.orders.dlq").build();

        return new Declarables(
                events, deadLetters, queue, deadQueue,
                BindingBuilder.bind(queue).to(events).with("orders.created"),
                BindingBuilder.bind(deadQueue).to(deadLetters).with("billing.failed")
        );
    }
}
```

Spring AMQP declares exchanges, queues, and bindings on RabbitMQ. This lesson configures dead-lettering via queue arguments to make the flow explicit; in production operations, RabbitMQ recommends using **policies** for many DLX settings so they can be changed without redeclaring queues.

### Step 2: Publisher Emits the Event

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void orderCreated(String orderId) {
        // exchange, routing key, payload
        rabbitTemplate.convertAndSend("orders.events", "orders.created", orderId);
    }
}
```

`convertAndSend()` instructs `RabbitTemplate` to **send** the message; the call itself does not prove Billing Service succeeded. To detect failed publishes in real systems, configure **correlated publisher confirms**, handle `ConfirmCallback`, enable `mandatory`, and handle `ReturnsCallback` if you need to catch unroutable cases; add a safe retry strategy.

### Step 3: Consumer Processes and Acknowledges

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.AmqpHeaders;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    @RabbitListener(queues = "billing.orders.q")
    public void onOrderCreated(
            String orderId,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag) throws IOException {
        try {
            // Illustration: replace with an idempotent transaction creating the payment request.
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing orderId");
            }
            System.out.println("Create billing request for " + orderId);

            // Acknowledge only after real business logic has completed safely.
            channel.basicAck(deliveryTag, false);
        } catch (Exception processingError) {
            // Do not requeue; broker routes to the DLQ declared above.
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
```

Key takeaways from the example:

- **Publisher:** chooses the logical destination and sends the `orderId` content.
- **Broker:** uses binding `orders.created` to put the message into `billing.orders.q`; if the consumer rejects with `requeue=false`, the broker routes it through `orders.dlx` to `billing.orders.dlq` as configured above.
- **Consumer:** decides whether business processing succeeded or failed, and only then calls `basicAck` or `basicNack`. `prefetch: 10` limits the number of unacknowledged deliveries the broker can issue to each consumer under listener configuration.

The example intentionally **does not** implement automatic retries. Real systems need error classification: transient errors can use bounded retries with backoff; invalid data should go to a DLQ for investigation. A consumer that only executes `System.out.println` does not represent real data commits. Avoid acking before writing durable data.

## 8. When Failures Happen, Who Handles Them?

| Situation | Symptom | Responsibility / Handling Approach |
| --- | --- | --- |
| Publisher loses connection while publishing | Unknown whether broker received it | **Publisher** uses confirms, tracks uncertain states, and resends in a controlled way; **consumer** must tolerate duplicate events |
| Published to exchange but no queue matches | Message is unroutable | **Broker** handles per config; **publisher** uses `mandatory`/return or alternate exchange if messages must not be dropped |
| Consumer not running yet | Queue ready message count grows | **Broker** retains messages per queue policy; **operations/consumer** restores processing, monitors backlog and capacity |
| Consumer fails before ack | Message may be redelivered after channel/connection closes | **Consumer** must process idempotently; **broker** redelivers per queue and acknowledgement mechanics |
| Consumer hits permanent error | Retrying repeatedly does not help | **Consumer** classifies errors, uses nack or retry strategy; **broker** dead-letters when configured; **operations** monitors DLQ |
| Consumer processes slower than publish rate | Queue backs up, latency increases | **Consumer** optimizes processing and limits prefetch/concurrency; **publisher** throttles rate; **broker** supports back-pressure and resource alarms |
| Broker/node failure | Connection loss or delivery interruption may occur | **Operations** configures durability, monitoring, and cluster recovery; **publisher/consumer** reconnects and ensures redelivery handling |

### No Automatic "Exactly Once" for Business Logic

When the network is unstable, the publisher may republish after missing a confirm; the consumer may commit to the database but crash before acking. In both cases, the event may be processed again. A practical design is **at-least-once delivery + idempotent consumer**, paired with storing processed `eventId`s or using a unique constraint in the same business transaction.

Setting `durable=true` on queues and `persistent` on messages improves durability, **but does not replace** publisher confirms, consumer acknowledgements, and error-handling design. With quorum queues, replication and confirmation depend on quorum; those details belong to advanced RabbitMQ reliability and operations topics.

## 9. Knowledge Self-Check

**Scenario A:** Order Service receives a successful publisher confirm, while Billing Service is turned off. Has the invoice been created?  
**Answer:** Cannot be confirmed. Confirm only reflects broker responsibility for the publish, not consumer business outcomes.

**Scenario B:** Two replicas of Billing Service both consume from `billing.orders.q`. Does each replica receive a copy of every order?  
**Answer:** No. They are competing consumers on the same queue. If two independent services both need every event, create a separate queue for each subscriber group with appropriate bindings.

**Scenario C:** Billing Service writes the invoice to the database successfully, then loses connection before acking. What can happen when it reconnects?  
**Answer:** The message may be redelivered. Check `eventId` or business keys to avoid creating duplicate invoices.

**Scenario D:** Publisher sends `orders.cancelled` to a direct exchange that only has a binding for `orders.created`. Will the consumer receive it?  
**Answer:** Not via that binding. Unroutable publishes must be detected and handled if the data is important.

## Takeaways

**The publisher is responsible for creating and emitting messages; the broker is responsible for routing, retaining, and delivering them; the consumer is responsible for business processing and confirming the outcome.** These responsibilities collaborate but do not replace each other. The `publisher → exchange → queue → consumer` flow is the foundation for understanding subsequent lessons on publisher confirms, acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

### References

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
