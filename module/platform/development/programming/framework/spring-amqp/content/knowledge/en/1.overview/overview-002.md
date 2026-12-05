# Roles of Producer, Broker, Consumer, and Business Applications

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between **producer**, **message broker**, and **consumer**, and identify each component's responsibilities in an asynchronous processing flow.
- Explain why, when using **Spring AMQP with RabbitMQ**, the producer sends messages to an **exchange**, the exchange routes to a **queue** via a **binding**, and the consumer receives messages from the queue.
- Recognize the difference between **one queue with multiple consumers** and **multiple queues receiving the same event**, as well as between an **event** and a **command**.
- Connect the architecture to real-world business requirements and identify the points needed to ensure reliability: publisher confirms, consumer acknowledgements, retries, dead-lettering, and idempotency.

## 1. Why Separate Producer, Broker, and Consumer?

Suppose a customer places an order on an e-commerce system. After the order is recorded, the system needs to send a confirmation email, update analytics metrics, and possibly create a warehouse task. If the order service calls each service directly over HTTP within the same request, response time depends on every downstream service. When the email service is slow or temporarily down, order placement can also be affected.

Another way to organize this is for the order service to **publish a message** stating that the order has been created; interested services will **process the message** at their own pace and according to their own responsibilities:

1. **Producer** (order service) emits the order-created event.
2. **Broker** (RabbitMQ) receives the message, routes it, and holds it in the appropriate queues.
3. **Consumer** (notification service, analytics service, etc.) receives the message from the queue and executes the work.

This model reduces runtime temporal coupling between services, enables background processing, and allows scaling consumer groups. It **does not automatically guarantee** that every task succeeds exactly once; the application still has to design confirmation, retry, and deduplication mechanisms.

**Spring AMQP** is the Java/Spring application integration library providing components such as **RabbitTemplate** for sending messages and **@RabbitListener** for receiving them. **RabbitMQ** is the actual message broker responsible for exchanges, queues, bindings, and message delivery. These two names do not refer to the same component.

## 2. The Three Core Roles

| Role | Example in Order System | Primary Responsibilities | Responsibility Boundaries |
| --- | --- | --- | --- |
| **Producer / Publisher** | Order Service | Construct messages aligned with business semantics; choose exchange and routing key; send via RabbitTemplate; track publish results when needed | Does not directly select which consumer instance processes the message; does not by default know whether the email was sent successfully |
| **Broker** | RabbitMQ | Accept publishes, route into queues using exchanges and bindings, store/deliver messages per configuration, manage delivery and acknowledgements | Does not execute ordering business logic, send emails, or update application databases |
| **Consumer** | Notification Service, Audit Service | Receive messages from a queue, validate data, execute business tasks, handle errors and deduplication; acknowledge after successful processing | Does not decide when the original message should be published; does not treat receiving a message as proof the overall task succeeded |

In RabbitMQ, three common infrastructure concepts accompany these roles:

- **Exchange:** the entry point that accepts messages published by producers and determines target queues based on exchange type and bindings.
- **Queue:** where messages wait to be delivered to consumers; a queue can have multiple consumers competing for work.
- **Binding:** a rule connecting an exchange to a queue. With a topic exchange, the binding key can contain wildcards.

A **routing key** is a string attached by the producer on publish. For a **direct exchange**, a binding typically matches the routing key exactly; for a **topic exchange**, **\*** matches exactly one dot-separated segment and **#** matches zero or more segments. A **fanout exchange** forwards to all bound queues without considering the routing key. A **headers exchange** can route based on headers.

## 3. Flow of a Message in RabbitMQ

Example: Order Service emits an event with routing key **order.created.v1** to the topic exchange **commerce.events**. Both queues **notification.order-created** and **audit.order-created** have matching bindings.

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer<br/>RabbitTemplate"]
    subgraph RMQ["RabbitMQ broker"]
        X{"Topic exchange<br/>commerce.events"}
        Q1[("notification.order-created")]
        Q2[("audit.order-created")]
        X -->|"binding: order.created.v1"| Q1
        X -->|"binding: order.created.v1"| Q2
    end
    N["Notification Service<br/>Consumer<br/>@RabbitListener"]
    A["Audit Service<br/>Consumer<br/>@RabbitListener"]
    P -->|"publish: order.created.v1"| X
    Q1 --> N
    Q2 --> A
~~~

Exact steps to understand:

1. Order Service constructs a message containing the required data, such as order ID and event ID.
2. RabbitTemplate publishes the message to exchange **commerce.events** with routing key **order.created.v1**. Producers normally **do not publish directly to a consumer**.
3. The exchange evaluates bindings and places **one copy into each matching queue**. Therefore, the two queues above can process the same event independently.
4. Spring AMQP's listener container receives the message from the queue and invokes the method annotated with **@RabbitListener**.
5. When the listener succeeds, an acknowledgement tells the broker that the delivery can be completed. If the consumer fails before acknowledging, the message may be redelivered depending on configuration.

Exchanges and queues serve two distinct purposes. **Exchanges route**, while **queues hold messages awaiting processing**. If there is no matching binding, a message can become *unroutable*; whether it is retained or returned to the producer depends on settings such as **mandatory**, **returns**, or an **alternate exchange**. Never assume that calling publish guarantees a consumer will receive the message.

### One Queue with Multiple Consumers vs. Multiple Queues

| Organization | Behavior | When to Use |
| --- | --- | --- |
| **One queue, multiple consumer instances** | Normally each message in the queue is delivered to **one** consumer at a time; instances share the load | Multiple workers generating thumbnails, sending notifications, or running background tasks |
| **Multiple queues bound to the same exchange/routing key** | Each matching queue receives its **own copy** of the message; each business group processes independently | Notification, Audit, and Analytics all need to know an order was created |

Consumer redelivery due to errors or reconnects can still occur. Thus, "each message is delivered to one consumer" in the load-sharing case **does not mean** "processed only once".

## 4. Mapping Roles to Business Language: Event vs. Command

RabbitMQ transports **messages**, but message content should reflect the right business meaning:

| Message Type | Meaning | Examples | Common Topology |
| --- | --- | --- | --- |
| **Event** | A fact that **has already happened**; the producer does not command a specific service | **OrderCreated**, **PaymentCompleted** | Published to an exchange; multiple business queues can subscribe via bindings |
| **Command / Job** | A request for a task that **needs to be performed** | **SendOrderConfirmation**, **GenerateInvoicePdf** | Routed to a work queue, possibly with multiple workers sharing the load |

Naming reflects intent. **OrderCreated** indicates that an order has been formed and may be used by multiple systems. **SendOrderConfirmation** assigns a specific responsibility to the notification subsystem. Both types can still be sent with RabbitTemplate and received with @RabbitListener; the difference lies primarily in the business contract and topology design.

For events, producers should publish **stable facts** and avoid coupling tightly to a single consumer's behavior. For commands, producers must accurately describe the desired task, input requirements, and success/failure conditions.

## 5. Minimal Spring AMQP Example from Producer to Consumer

The example below uses Java with **spring-boot-starter-amqp**, assuming RabbitMQ is running locally on the development machine and the application has permission to declare exchanges and queues. To focus on message routing, the payload starts as a plain String **orderId**; in real systems, use an event with a dedicated identifier and clear schema as shown in the next section.

### 5.1. Declaring the Topology

~~~xml
<!-- pom.xml -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;

@Configuration
@EnableRabbit
public class OrderAmqpConfig {
    @Bean
    public Declarables orderTopology() {
        TopicExchange exchange = new TopicExchange("commerce.events", true, false);
        Queue notificationQueue =
                QueueBuilder.durable("notification.order-created").build();
        Queue auditQueue =
                QueueBuilder.durable("audit.order-created").build();

        return new Declarables(
                exchange,
                notificationQueue,
                auditQueue,
                BindingBuilder.bind(notificationQueue)
                        .to(exchange).with("order.created.v1"),
                BindingBuilder.bind(auditQueue)
                        .to(exchange).with("order.created.v1")
        );
    }
}
~~~

Here the **topic exchange** is declared durable, both **queues** are also durable, and both bind with routing key **order.created.v1**. Spring AMQP can declare these components via the RabbitAdmin mechanism when connectivity and permissions allow. **Durable** means the exchange/queue definitions can survive a broker restart; protecting message data additionally requires considering **message persistence**, publish confirms, and appropriate broker configuration.

### 5.2. Producer Sending Messages

~~~java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(UUID orderId) {
        rabbitTemplate.convertAndSend(
                "commerce.events",      // exchange
                "order.created.v1",     // routing key
                orderId.toString()      // String payload for illustration
        );
    }
}
~~~

The **convertAndSend(exchange, routingKey, payload)** method converts the payload into an AMQP message and sends it. Returning from the call **does not mean** Notification Service has finished processing. If the producer needs to know whether the broker accepted the publish or whether the message failed to match a target queue, it must configure and **handle** publisher confirms/returns.

### 5.3. Consumer Receiving Messages

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(NotificationConsumer.class);

    @RabbitListener(queues = "notification.order-created")
    public void onOrderCreated(String orderId) {
        log.info("Received order created event: {}", orderId);
        // In a real application: invoke the business layer to create/send notifications
        // and apply duplicate-processing protection.
    }
}
~~~

A similar consumer in Audit Service can listen on the **audit.order-created** queue. When an event matching the binding is published, **both queues** receive their own message. If one service is offline, its queue can accumulate pending messages; retaining messages across failures depends on durability, persistence, and broker policies.

### 5.4. Basic Connection and Confirmation Configuration

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
~~~

The **guest/guest** account is only suitable for local RabbitMQ examples under default settings; deployed environments require dedicated accounts, secrets management, and secured connections. The confirms/returns properties above **enable signal reception**; the application still needs to register callbacks or await confirmations and take appropriate action when publishing fails. The minimal code example above does not implement that step yet.

With the listener container's **acknowledge-mode: auto**, Spring AMQP normally ACKs after the listener method completes successfully; when the method throws an error, reject/nack/requeue behavior depends on container settings and error handling. **AUTO here does not mean the broker acknowledges before business code runs.**

## 6. Designing Message Content as a Contract

An orderId-only payload keeps the example short, but is insufficient for systems requiring observability, evolution, and deduplication. A realistic **event envelope** might look like:

~~~json
{
  "eventId": "a17cc0da-6974-4dce-a2ef-73d2a98de712",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-26T01:00:00Z",
  "orderId": "7607b2cf-a2f7-41c2-a60d-3c46dbe39df4",
  "customerId": "customer-1042",
  "correlationId": "checkout-8dd4"
}
~~~

In this scenario, the **routing key** can be **order.created.v1**; **eventType** states what happened; **schemaVersion** supports data evolution; **eventId** is used to detect duplicate messages; and **correlationId** helps trace an operation from the request through consumers.

When using Java/JSON objects instead of String, configure a compatible **MessageConverter** on both sender and receiver, and agree on data types, timestamp formats, and schema compatibility rules across services. Avoid relying on Java serialization as an inter-service contract, and avoid putting unnecessary sensitive data into messages. Consumers must validate incoming data and handle unsupported versions gracefully.

A good contract answers: who emits the message, what happened, can the message be redelivered, which fields does the consumer need, and how will schema changes affect legacy systems?

## 7. Three Very Different Levels of "Done"

In asynchronous processing, distinguish:

| Signal | Who Emits It? | What Can Be Concluded | What Cannot Be Concluded Yet |
| --- | --- | --- | --- |
| **RabbitTemplate send call completed** | Producer-side library | The application executed the publish call as invoked | That the broker definitely stored/routed the message |
| **Publisher confirm (ACK)** | Broker to producer | The broker accepted the publish under its confirm mechanism | That the consumer finished processing; that the message definitely reached a target queue without checking routing |
| **Publisher return** when mandatory and unroutable | Broker to producer | The message was not routed to any matching queue | That this is a consumer processing failure |
| **Consumer acknowledgement (ACK)** | Consumer/container to broker | The delivery was acknowledged and the broker may remove it from the queue | That the producer received business feedback; that an external side effect definitely never ran twice |

For example, the order service may receive a publisher confirm while the email service's task is still waiting in the queue. Conversely, the email may have been sent already, yet the consumer crashes before ACKing: the broker redelivers the message, and the email risks being sent twice without idempotency.

**By default, design consumers to tolerate redelivery (at-least-once)** when using acknowledgements and retries. Do not build business logic assuming end-to-end "exactly once" across the database, broker, and email or external APIs.

## 8. Handling Errors and Ensuring Reliability by Role

| Problem | Where to Handle | Solution Direction |
| --- | --- | --- |
| Order committed to DB but event not yet published | Producer and DB | **Transactional outbox**: save the event to publish in the same transaction as the order, then a worker sends it and marks it delivered |
| Publish rejected, connection lost, or routing mismatch | Producer + broker | Publisher confirms, returns/mandatory, monitoring, and republishing with an appropriate policy |
| Consumer crashes before ACK | Broker + consumer | Allow redelivery; consumer detects duplicate messages using **eventId** |
| Downstream API temporarily fails, processing incomplete | Consumer | Bounded retries, backoff intervals, or delayed retries; avoid infinite requeuing causing hot loops |
| Malformed payload or unrecoverable error | Consumer + broker | Route to a **dead-letter queue (DLQ)**, record the reason, alert, and establish a replay workflow |
| Queue accumulates large message backlog | Broker + consumer operations | Monitor queue depth, publish/consume rates, unacked count, processing time; tune concurrency/prefetch appropriately |

**Transactional outbox** closes the gap between committing business data and publishing: a single transaction saves both the order and an outbox record. Another process sends unsent records to RabbitMQ. The outbox can still send duplicates if that process crashes after publishing but before marking the record sent, so **consumers still require idempotency**.

**Idempotency** means receiving the same message again produces no additional business side effects. For example, the consumer inserts `eventId` into a table with a unique key in the same transaction as creating the notification record. If `eventId` already exists, the duplicate write is skipped. For side effects outside the DB—such as sending emails or calling payment providers—additional design is needed, such as using a provider's idempotency key or a workflow tracking delivery status.

**Retries** should only apply to recoverable errors, such as transient timeouts. Poison messages, unsupported schemas, or missing required fields generally need to move to an error branch/DLQ rather than retrying forever. A dead-letter exchange and dead-letter queue must be declared and bound, and the source queue configured with dead-letter policies so messages actually have a destination.

Additionally, when running multiple consumers, increasing concurrency, or sending messages through retries, **never assume that all events related to an order will always be processed strictly in order**. If business logic depends on ordering, design partition keys, state versioning, or an appropriate serialization mechanism.

## 9. Suitable Business Use Cases

| Use Case | What Does Producer Emit? | What Does Queue/Consumer Do? | Value Gained |
| --- | --- | --- | --- |
| **Sending order notifications** | **OrderCreated** event | Notification Service creates email/SMS requests | Fast checkout response; notification service scales independently |
| **Recording audit logs** | **PaymentCompleted** event | Audit Service persists business audit trails | Dedicated observation channel without coupling audit logic into payment processing |
| **File/image processing** | **GenerateThumbnail** command | Multiple workers share load on one queue | Workers can scale with processing volume |
| **Synchronizing search index** | **ProductUpdated** event | Search Indexer updates the index | Source data mutations do not wait on indexing |
| **Multi-step workflows** | Step-by-step events/commands | Consumers coordinate state, handle errors/compensation | Fits long-running workflows, though requires state, timeout, and compensation design |

Not every operation should be moved to messaging. If a caller strictly requires an **immediate result** to decide the next step, synchronous communication like HTTP/gRPC or in-transaction operations can be clearer. When choosing asynchronous processing, APIs should reflect state explicitly: for instance, order creation returns `orderId` and status **PENDING**, while email delivery or fulfillment status is tracked separately. Clearly define which data is the source of truth and what level of **eventual consistency** is acceptable.

## 10. Operational Signals to Monitor

- **Ready messages:** count of waiting messages; continuous growth may indicate slow or stopped consumers.
- **Unacked messages:** messages delivered but not yet ACKed; unusually high counts may indicate slow processing, hung consumers, or improper prefetch/concurrency settings.
- **Publish, deliver, acknowledge rates:** ingress, delivery, and completion rates; helps spot bottlenecks.
- **Redeliveries and dead-letters:** signs of recurring errors, invalid data, or unstable downstream services.
- **Publisher confirms/returns and logs by correlationId:** helps separate publish/routing errors from business processing failures.

A queue length of 0 is **not sufficient** to conclude the workflow succeeded: messages may still be unacked, moved to a DLQ, or ACKed without properly controlled business effects. Define metrics for both broker health **and** business outcomes, such as notifications sent successfully/failed.

## 11. Comprehension Check Exercises

1. Start RabbitMQ, declare the topology in Section 5, and publish an `orderId`. Identify which queue receives the message; add a listener for **audit.order-created** and observe both groups processing.
2. Run a second consumer instance listening to **notification.order-created**, then publish multiple messages. Observe how instances share load in **one queue**; contrast this with **two queues** bound to the same exchange.
3. Pause Notification Service while still publishing. Observe messages waiting in the queue; restart the consumer and verify processing resumes. Repeat with an exception thrown before ACK and analyze why redelivery can occur.
4. Remove a binding, republish, and test the unroutable case; distinguish a **publisher return** from a **consumer exception**.
5. Design a payload with **eventId**, simulate receiving the same event twice, and describe how to use a unique key in the database to prevent duplicate business records. Also identify a scenario that requires an outbox.

**Self-assessment questions:** If Order Service publishes successfully while Notification Service is down, who holds the message? If two Notification Service instances listen to the same queue, does each instance receive a copy? If the publisher received a confirm, can you tell the user the email has been sent successfully? Answer using the roles of exchange, queue, producer, broker, and consumer in the model above.

---

**Takeaway:** Producers emit business messages; RabbitMQ routes them via exchanges and bindings into queues; consumers receive and execute business logic. **RabbitTemplate** and **@RabbitListener** are Spring AMQP's integration points at both ends of the flow. To build a reliable asynchronous system, you must design the entire path across **publish**, **route**, **process**, **ack/retry**, and **deduplication**.
