# Splitting Queues by Service So Every Party Receives All Events

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **multiple consumers on the same queue** from **multiple independent queues receiving events from one exchange**.
- Design a RabbitMQ topology so Billing, Notification, and Analytics receive **all the event types each party subscribes to**, without competing and losing messages to one another.
- Choose exact or wildcard bindings on a **topic exchange**, and use a **fanout exchange** when every group truly needs all events.
- Practice declaring exchanges, queues, and bindings using **RabbitMQ Java Client** and **Spring AMQP**, observing one publish reaching multiple queues.
- Understand the limits of delivery guarantees: queues must exist at the right time, publisher confirms differ from consumer acknowledgements, redeliveries can cause duplicate processing, and separate queues do not automatically provide historical replay.
- Plan adding new consumer groups, scaling instances, rolling out new schemas, and operating retry/dead-lettering, quorum queues, security, and load limits.

## 1. The Problem: One Event, Multiple Parties Need to Know

In an e-commerce system, **Order Service** records a successful order and emits the event `commerce.order.created.v1`. Three independent services need to process it:

1. **Billing Service:** generates an invoice based on `orderId` and amount.
2. **Notification Service:** sends an email or notification to the customer.
3. **Analytics Service:** updates aggregate order reports.

Each service has a different purpose and processing time. Billing may pause for database maintenance; Notification still needs to operate; Analytics may consume large volumes in batches.

**Business requirement:** when an `order.created` event is validly published, all three **processing groups** must have the opportunity to receive and process that message independently, according to their subscription contracts. Billing taking a message must never leave Notification or Analytics without a message to read.

The easy mistake lies in how RabbitMQ operates a queue. **A queue stores and distributes deliveries to that queue's consumers.** If multiple consumers read from the same queue, they normally **share the work**, rather than each consumer receiving its own copy.

## 2. Wrong Design: Three Services Reading the Same Queue

Suppose a publisher sends a message through an exchange and RabbitMQ places it into a single queue `lab.shared.order-events`. Billing, Notification, and Analytics all consume from this queue:

```mermaid
flowchart LR
    P["Order Service"] --> E{"Exchange"}
    E --> Q[("lab.shared.order-events")]
    Q --> B["Billing"]
    Q --> N["Notification"]
    Q --> A["Analytics"]
```

In this model, the three services are **competing consumers**. For each delivery, RabbitMQ typically delivers the message to **one consumer** among those ready to receive. For example:

| Event enqueued | Consumer receiving first delivery | Consequence |
|---|---|---|
| `evt-101` | Billing | Notification and Analytics do not automatically get a copy |
| `evt-102` | Notification | Billing and Analytics do not automatically get a copy |
| `evt-103` | Analytics | Billing and Notification do not automatically get a copy |

The table illustrates one possible outcome and **does not claim RabbitMQ rotates strictly round-robin** among the three consumers. Delivery order depends on consumer state, prefetch, acknowledgements, and actual load.

If Billing receives `evt-101` and ACKs after creating the invoice, the message is considered processed for the **shared queue**. Notification cannot go back to that queue to fetch a "copy reserved for Notification" of the same delivery.

**Do not try to fix this by having consumers call `basicNack(requeue=true)` after processing to "pass it on to another service".** The broker can redeliver to any consumer, creating loops, duplicate side effects, and backlog. Requeue is a mechanism for handling failures/redelivery, not group-based pub/sub.

### When Is One Queue with Multiple Consumers Correct?

When multiple instances **share the same responsibility**. For example, three instances of Billing Service read queue `lab.billing.order-created` to share invoice-generation load. Each message only needs **one instance** to create the invoice, while the Billing group as a whole still processes every job routed to its queue under the configured distribution mode.

```mermaid
flowchart LR
    Q[("lab.billing.order-created")] --> B1["Billing instance 1"]
    Q --> B2["Billing instance 2"]
    Q --> B3["Billing instance 3"]
```

**One queue per task group; multiple instances can serve that queue.** This rule differs from creating a separate queue for **each instance**: giving each instance its own queue causes an event to be processed repeatedly across all instances if every queue is bound.

## 3. Right Design: One Queue Per Service/Consumer Group

We create a **topic exchange** named `lab.topology.events` and three separate queues:

- `lab.billing.order-created` for the Billing group.
- `lab.notification.order-events` for the Notification group.
- `lab.analytics.commerce-events` for the Analytics group.

Each queue has its **own binding** to the same exchange:

```mermaid
flowchart LR
    P["Order Service<br/>publisher"] -->|"commerce.order.created.v1"| E{"Topic exchange<br/>lab.topology.events"}
    E -->|"commerce.order.created.v1"| QB[("lab.billing.order-created")]
    E -->|"commerce.order.*.v1"| QN[("lab.notification.order-events")]
    E -->|"commerce.#"| QA[("lab.analytics.commerce-events")]
    QB --> B["Billing instances"]
    QN --> N["Notification instances"]
    QA --> A["Analytics instances"]
```

**A single publish** with routing key `commerce.order.created.v1` matches all three bindings. The broker routes the event to **each matching queue**. Each processing group has its own backlog, ACK state, and consumer count independent of the others.

### Comparing Both Topologies

| Criterion | One shared queue for three services | Three queues for three consumer groups |
|---|---|---|
| Who gets a message delivered? | Typically only one consumer on the queue | Each matching queue gets a copy |
| Billing finishes and ACKs | Message completes in the shared queue | Completes only the delivery in the Billing queue |
| Notification pauses | Other services can pick up messages Notification needs | Notification queue keeps its own backlog per limits/config |
| Analytics wants more workers | New workers compete on the shared queue, breaking task isolation | Add workers to the **Analytics queue** to scale the right group |
| Each group needs custom retry/DLQ policy | Hard to separate with only one queue | Easy to manage per queue |
| Storage resources | One queue | Multiple queues hold logical copies, increasing cost |
| Adding a new group | Does not automatically get copies of events | Create a new queue/binding for **upcoming** events |

Having separate queues **does not by itself guarantee** every event is processed. It establishes **independent delivery boundaries**; reliability still depends on exchanges/bindings existing at the right time, broker health, queue types, publisher confirms, acknowledgements, retries, and duplicate handling.

### Does a Message Matching Two Bindings on the Same Queue Get Duplicated?

Suppose `lab.notification.order-events` is bound with both `commerce.order.*.v1` and `commerce.order.created.v1`. When a publisher sends `commerce.order.created.v1` **once**, RabbitMQ normally **does not place two copies into the same queue just because both bindings match**.

This differs from a publisher publishing twice, a producer retrying after missing a confirm, or a consumer receiving redelivery after connection loss. Those scenarios **can still cause duplicate messages or duplicate processing**.

## 4. Choosing Exchanges and Bindings Per Service Needs

### 4.1. Topic When Groups Subscribe to Different Event Sets

For the topology above, routing key convention:

```text
<domain>.<entity>.<event>.<schemaVersion>
commerce.order.created.v1
commerce.order.cancelled.v1
commerce.payment.failed.v1
```

In a **topic exchange**:

- `*` matches **exactly one component** between dots.
- `#` matches **zero or more components**.
- A binding without wildcards matches the routing key string exactly.

| Published routing key | Billing binding `commerce.order.created.v1` | Notification binding `commerce.order.*.v1` | Analytics binding `commerce.#` |
|---|:---:|:---:|:---:|
| `commerce.order.created.v1` | ✓ | ✓ | ✓ |
| `commerce.order.cancelled.v1` | – | ✓ | ✓ |
| `commerce.payment.failed.v1` | – | – | ✓ |
| `commerce.order.created.v2` | – | – | ✓ |
| `commerce.order.fulfillment.shipped.v1` | – | – | ✓ |
| `warehouse.stock.low.v1` | – | – | – |

Binding `commerce.order.*.v1` does **not** match `commerce.order.fulfillment.shipped.v1` because that key has an extra component. Binding `commerce.#` is broader and **can deliver V2 to Analytics**, even if Analytics does not yet support schema V2. Each group should only bind the message types its code knows how to read and process properly.

### 4.2. Fanout When Every Group Truly Wants All Events

If **every consumer group** must receive **every message** published to the exchange, using a **fanout exchange** is simpler: fanout ignores the routing key and delivers each publish to all bound queues.

```mermaid
flowchart LR
    P["Publisher"] --> E{"Fanout exchange"}
    E --> QB[("Group B queue")]
    E --> QN[("Group N queue")]
    E --> QA[("Group A queue")]
```

You still need **one queue per group**. Fanout does not magically turn one shared queue into three independent receiving streams. If later only some groups need a given event type, fanout can generate unnecessary traffic and backlog; in that case **topic/direct** is better for filtering at the exchange.

### 4.3. Can Direct and Default Exchanges Substitute?

A **direct exchange** matches the routing key exactly against the binding key, yet **can still route to multiple queues** when those queues bind the same key. Thus splitting queues per group does not strictly require fanout or topic. Choose direct when event types are few and each group registers specific keys.

The **default exchange** with empty name `""` routes by **queue name**. It is handy for sending directly to a known queue, but couples the producer to queue names; it is less suitable than a named exchange when you want to add independent consumer groups without modifying publishers.

## 5. Conditions for Each Group to "Receive All" Per Contract

The phrase "each service receives all events" must be understood accurately:

1. **Right event types:** each group's bindings must cover **all and only the event types that group supports**. Billing only needs `order.created.v1`, not necessarily `payment.failed.v1`.
2. **Right timing:** queues and bindings must exist **before** events are published if those events are expected through standard queues. Creating a queue afterward does not make the broker replay full history.
3. **Right delivery state:** publishers need to monitor confirms/returns; consumers process and ACK in a controlled manner. Messages can be redelivered if not ACKed.
4. **Right data contract:** payload bytes/JSON, content type, schema version, and business meaning must be agreed upon by publisher and consumer.
5. **Right fault tolerance:** queue type, durability, persistence, and cluster setup must meet data requirements.
6. **Right operational limits:** backlog, TTL, queue length, overflow, retries, and dead-lettering must not drop data contrary to business commitments.

In particular, **a standard RabbitMQ queue is not an infinite replay event store**. When Billing creates a new queue a week later, Billing does not automatically receive events published earlier. If history is needed, there must be a **deliberate replay source** such as an event store, a transactional outbox retaining sufficient data, or a stream mechanism with appropriate retention and offsets; do not infer replay from creating a new binding.

### Timing Diagram

```mermaid
sequenceDiagram
    participant O as Order Service
    participant E as Exchange
    participant B as Billing queue
    participant N as Notification queue
    participant A as Analytics queue
    Note over E,A: Queues/bindings already exist before publish
    O->>E: Publish evt-101 / order.created.v1
    E->>B: Copy for Billing
    E->>N: Copy for Notification
    E->>A: Copy for Analytics
    Note over B,A: Each queue stores and delivers independently
    Note over B: Billing pauses -> backlog in Billing queue
    Note over N: Notification ACK does not delete message in Billing/Analytics
```

**Do not confuse ACKs across queues:** the Notification consumer ACKing a delivery in the Notification queue **does not delete** the corresponding deliveries in the Billing or Analytics queues.

## 6. Hands-On with RabbitMQ Java Client

The example below uses **RabbitMQ Java Client** (dependency `com.rabbitmq:amqp-client`) and AMQP 0-9-1. Assume RabbitMQ is running at `localhost:5672`, virtual host `rabbitmq_lab`, user `lab_student` granted configure, write, and read permissions on resources prefixed with `lab.`. The password is provided via environment variable `RABBITMQ_PASSWORD`.

**Purpose:** declare one topic exchange, three queues/bindings, publish **one event**, and read from **each queue** to verify independent delivery paths.

### 6.1. One Publish, Three Receiving Queues

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class PerServiceQueuesLab {
    private static final String EXCHANGE = "lab.topology.events";
    private static final String BILLING = "lab.billing.order-created";
    private static final String NOTIFICATION = "lab.notification.order-events";
    private static final String ANALYTICS = "lab.analytics.commerce-events";
    private static final String KEY = "commerce.order.created.v1";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Topology: one exchange and three independent queues.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(BILLING, true, false, false, null);
            channel.queueDeclare(NOTIFICATION, true, false, false, null);
            channel.queueDeclare(ANALYTICS, true, false, false, null);

            channel.queueBind(
                    BILLING, EXCHANGE, "commerce.order.created.v1");
            channel.queueBind(
                    NOTIFICATION, EXCHANGE, "commerce.order.*.v1");
            channel.queueBind(ANALYTICS, EXCHANGE, "commerce.#");

            // Use mandatory to detect if no queue receives the message.
            channel.addReturnListener((code, text, exchange, routingKey,
                    properties, body) ->
                    System.err.println("Unroutable: " + routingKey
                            + ", reason: " + text));

            String event = """
                    {"eventId":"evt-101",
                     "orderId":"ord-9001",
                     "schemaVersion":1,
                     "totalVnd":125000}
                    """;
            byte[] body = event.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId("evt-101")
                            .deliveryMode(2)
                            .build();

            channel.confirmSelect();
            channel.basicPublish(EXCHANGE, KEY, true, props, body);
            channel.waitForConfirmsOrDie(5_000);

            // DEMO: three reads from three different queues.
            readOneAndAck(channel, BILLING);
            readOneAndAck(channel, NOTIFICATION);
            readOneAndAck(channel, ANALYTICS);
        }
    }

    private static void readOneAndAck(
            Channel channel, String queue) throws Exception {
        GetResponse received = channel.basicGet(queue, false);
        if (received == null) {
            System.out.println(queue + " has no ready message");
            return;
        }

        String text = new String(
                received.getBody(), StandardCharsets.UTF_8);
        System.out.println(queue + " received: " + text);

        // Only ack after illustrative processing completes.
        channel.basicAck(
                received.getEnvelope().getDeliveryTag(), false);
    }
}
```

**Explanation:**

1. `exchangeDeclare(..., TOPIC, true)` creates a durable **topic exchange**. The three queues have different names and are declared durable in the example.
2. `queueBind` declares **three subscription rules** for the three groups. All three match `commerce.order.created.v1`.
3. `basicPublish(EXCHANGE, KEY, true, ...)` sends **once** with the specific routing key. The `mandatory=true` flag enables `basic.return` if the message is not routed to any queue along applicable routing paths.
4. `waitForConfirmsOrDie` waits for the **publisher confirm**; it does not prove consumers completed business processing and does not replace returned-message handling.
5. `basicGet(queue, false)` reads in **manual acknowledgement** mode. ACKing the Billing queue does not remove copies in the Notification/Analytics queues.

**Expected result in a clean lab:** each queue gets one new message from this publish. If queues already held messages from earlier runs, `basicGet` may read older messages first; running the code multiple times changes total counts and observed ordering. This example is **not a synchronous request-reply protocol** and does not assert that the just-published message is the very next message read on each queue.

In production, **do not let the publisher directly consume and ACK on behalf of other services** as in the demo. Each service deploys its own consumer, authenticates with its own credentials, and owns processing, ACK/retry, and dead-lettering for its group's queue.

### 6.2. Verifying on the Broker and Stopping One Group Independently

If the lab broker runs in container `rabbitmq-lab`, after declaring topology you can observe:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

To observe independent backlogs, run **consumers in separate programs/services** instead of `readOneAndAck` from the demo, then stop **only** the Notification consumer and continue publishing matching events:

- The Notification queue can grow `messages_ready` because no consumer is receiving/ACKing.
- Billing and Analytics can continue receiving/ACKing normally if the system is healthy.
- When Notification comes back online, it processes the backlog of the **Notification queue**, without taking messages from the Billing queue.

Actual behavior depends on TTL, max length, overflow, DLX, broker health, and queue configuration. **Separate queues do not mean backlogs are retained indefinitely.**

### 6.3. What If You Want Consumers Running Continuously?

Java Client provides the `basicConsume` API to register a consumer instead of polling `basicGet`. On the Billing group queue, a conceptual example:

```java
channel.basicQos(10);
channel.basicConsume(
        "lab.billing.order-created",
        false, // manual acknowledgement
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            try {
                String json = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                // Parse JSON, validate, process idempotently, commit data.
                System.out.println("Billing event: " + json);
                channel.basicAck(tag, false);
            } catch (Exception processingFailure) {
                // Do not infinitely requeue an always-invalid payload.
                channel.basicReject(tag, false);
            }
        },
        consumerTag -> System.out.println(
                "Billing consumer cancelled: " + consumerTag)
);
```

This is an **illustrative snippet within the lifecycle of an open channel**, not a complete standalone program. When a consumer is registered, the app must keep the connection/channel alive and manage shutdown and error recovery. `basicQos(10)` limits unacked deliveries within the QoS scope applied by client/broker; tune it alongside concurrency and processing load.

In the example, `basicReject(tag, false)` rejects **without requeueing**; messages only reach a DLQ when the queue has an appropriate **dead-letter exchange**. Real applications must separate transient errors (which can retry/backoff) from permanent schema errors (controlled reject/dead-letter), rather than handling every exception identically.

## 7. Spring AMQP: Each Service Has Its Own Queue and Listener

Spring Boot with `spring-boot-starter-amqp` can express exchanges/queues/bindings as beans. The configuration below creates **one broker-shared topology** while keeping **separate queues per business responsibility**.

### 7.1. Declaring Topology

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderEventTopology {
    @Bean
    Declarables eventSubscriptions() {
        TopicExchange exchange =
                new TopicExchange("lab.topology.events", true, false);

        Queue billing =
                QueueBuilder.durable("lab.billing.order-created").build();
        Queue notification =
                QueueBuilder.durable("lab.notification.order-events").build();
        Queue analytics =
                QueueBuilder.durable("lab.analytics.commerce-events").build();

        return new Declarables(
                exchange, billing, notification, analytics,
                BindingBuilder.bind(billing).to(exchange)
                        .with("commerce.order.created.v1"),
                BindingBuilder.bind(notification).to(exchange)
                        .with("commerce.order.*.v1"),
                BindingBuilder.bind(analytics).to(exchange)
                        .with("commerce.#")
        );
    }
}
```

Spring AMQP can use `RabbitAdmin` to declare `Declarables` when a connection is established if automatic declaration is enabled/appropriate. **Do not duplicate conflicting topology declarations across every service**: establish a single topology owner or ensure every party declares identical attributes. A queue with the same name declared by another service with incompatible `durable`, queue type, or arguments can cause the broker to return `PRECONDITION_FAILED` and close the channel.

In operations, this config can belong to a dedicated topology deployment module or be centrally managed. **Each consumer only needs permissions on its own group's queue**, not permissions to declare/delete every queue in the system if infrastructure pre-provisions them.

### 7.2. Publisher Emits the Event Once

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedPublisher {
    private final RabbitTemplate template;

    OrderCreatedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String eventId, String orderId) {
        // Demo: illustrative data; production should serialize from a DTO.
        String json = """
                {"eventId":"%s","orderId":"%s","schemaVersion":1}
                """.formatted(eventId, orderId);

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setType("commerce.order.created.v1");

        template.send(
                "lab.topology.events",
                "commerce.order.created.v1",
                new Message(
                        json.getBytes(StandardCharsets.UTF_8), props)
        );
    }
}
```

This example demonstrates the `RabbitTemplate.send` API. **Do not manually concatenate JSON from untrusted input in production**: use a serializer such as Jackson to escape, validate, enforce schema versions, and handle special characters properly.

If the publisher needs delivery-status assurance, configure publisher confirms, a returned-message callback when appropriate, timeouts, and safe retries; `send` does not guarantee that Billing/Notification/Analytics consumers have processed the message.

### 7.3. Billing and Notification Consumers in Two Different Services

Example **in the Billing Service application**:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingOrderListener {
    @RabbitListener(queues = "lab.billing.order-created")
    public void onOrderCreated(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        // Production: parse/validate; deduplicate eventId; commit invoice.
        System.out.println("Billing: " + json);
    }
}
```

Example **in the Notification Service application**:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class NotificationOrderListener {
    @RabbitListener(queues = "lab.notification.order-events")
    public void onOrderEvent(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        // Production: parse/validate event type; send notification idempotently.
        System.out.println("Notification: " + json);
    }
}
```

These two listener classes reside in **two separately deployed applications** in a real model. Even if combined in a single demo app, each listener still reads its **explicitly specified queue**, rather than sharing one queue. Adding three instances of Billing Service increases the consumer count on `lab.billing.order-created`, **without creating three copies of the event for Billing**.

With the default **AUTO** acknowledgement mode in Spring listener containers, Spring typically ACKs after the listener completes normally and handles exceptions per configured container/retry policy. **Spring's AUTO does not mean** AMQP `autoAck=true` (ACK immediately upon delivery). For data-sensitive systems, inspect DB commit timing, error handlers, default requeue behavior, and DLX; if an exception causes infinite requeue loops, add bounded retries and an error branch.

### 7.4. Spring Boot Connection Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

In real deployments, each service should use its **own account**, granted `read` permission on its own queue and other required permissions. If Spring Boot runs in a different container from RabbitMQ, `localhost` refers to the app container, so replace it with the RabbitMQ hostname reachable over the internal network.

## 8. Adding a New Service: New Queue Does Not Automatically Receive Old History

Suppose after three months, the **Fraud Detection** team wants to receive all order-creation events to detect risky transactions. Proper design for an independent group:

1. Create queue `lab.fraud.order-created` and binding `commerce.order.created.v1` from `lab.topology.events`.
2. Deploy the Fraud consumer reading the **Fraud queue**, not the Billing queue.
3. Define JSON/version contracts and duplicate-handling policies for Fraud.
4. Verify the queue and binding exist **before** new events need to be received.
5. Determine whether **historical events** need to be processed.

**Important:** creating a queue/binding today **does not make RabbitMQ automatically copy into the Fraud queue** the events the exchange routed to Billing three months ago. Once classic/quorum queue deliveries are ACKed and removed from a queue, history cannot be retrieved merely by adding a binding.

If the business needs past data:

- Build a **backfill** pipeline from an event store, business database, or transactional outbox that still holds the required data.
- Or use **RabbitMQ Streams**/an event log platform with retention and offset-based replay if long-term replay is required.
- Define event IDs and deduplication policies when **backfill overlaps with live event streams**.
- Account for event ordering, pagination, checkpoints, rate limits, and the possibility of consumers receiving the same event twice.

Splitting queues solves **independent delivery from the moment the queue/binding is established**, not historical replay requirements.

## 9. Ensuring Reliability Separately for Each Service Group

### 9.1. Publisher Confirms and Returned Messages Do Not Replace Each Other

Publishers need to know whether a send operation was confirmed by the broker. **Publisher confirms** tell you the broker confirmed the publish per the relevant queue mechanisms and conditions; however:

- They do not prove all **business services have processed** the message.
- They do not guarantee queues for **every expected group** exist and are bound properly.
- They do not replace `mandatory`/return callbacks or alternate exchanges for handling unroutable messages.

**Critical scenario:** in a three-group system, if Billing's binding is deleted by mistake while Notification and Analytics still have matching bindings, the message is still **routed to the remaining two queues**. `mandatory=true` **will not return** just because Billing's queue is missing, since the message had at least one valid destination. To ensure topology correctness, manage configuration and **test/monitor the target binding list**, rather than relying solely on publisher confirms/returns.

### 9.2. Each Queue Has Its Own Acknowledgements and Lifecycle

```mermaid
flowchart LR
    E{"Exchange"} --> QB[("Billing queue")]
    E --> QN[("Notification queue")]
    E --> QA[("Analytics queue")]
    QB --> B["Billing: process + ack"]
    QN --> N["Notification: transient error"]
    QA --> A["Analytics: process + ack"]
    N --> R["Bounded retry<br/>or Notification DLQ"]
```

When Billing and Analytics ACK, copies in their respective queues are considered done. If Notification fails to ACK before its connection/consumer drops, the broker can **redeliver** the delivery from the Notification queue; the other two queues do not have to "start over" just because Notification failed.

Handling bad schemas, expired email gateway credentials, or temporary database outages needs separate policies:

| Consumer group | Example failure | Suggested handling |
|---|---|---|
| Billing | Database temporarily unavailable | Retry with backoff, max attempts; idempotency before invoicing |
| Notification | Email provider timeout | Bounded retry; avoid sending duplicate emails when outcome is uncertain |
| Analytics | Unsupported schema version | Controlled reject, DLQ/investigation flow; avoid infinite immediate requeue |

Each queue can configure its own **dead-letter exchange (DLX)** and error branch, e.g., `lab.billing.dlq` and `lab.notification.dlq`. These queues **do not appear automatically** when code throws an exception. You must declare the exchanges/queues/bindings and configure appropriate dead-letter policies.

### 9.3. Idempotency: Receiving All Does Not Mean Receiving Exactly Once

RabbitMQ is commonly used with **at-least-once** processing when applications configure confirms/ACKs and retries properly. An event can be re-sent if the producer misses a confirm, or a delivery can be redelivered after a consumer finishes business logic yet disconnects before ACKing.

Therefore:

- Publishers generate a stable `eventId` for the same business event.
- Each consumer group stores processing state under an appropriate key, e.g., `(consumerGroup, eventId)` or a separate table per service.
- Place recording the processed marker and modifying business data **in the same transaction** whenever feasible.
- Only then ACK, per consumer policy.

**Do not share one system-wide dedupe table across both Billing and Notification keyed solely by `eventId` if it causes Billing processing first to make Notification treat the event as "already processed".** Each independent group must determine whether **it itself** has processed the event.

#### Per-Group Deduplication Example

```text
eventId = evt-101
  Billing store:      (billing, evt-101)      -> invoice created
  Notification store: (notification, evt-101) -> notification sent
  Analytics store:    (analytics, evt-101)    -> metrics recorded
```

Deduplication storage must also account for retention periods and replay cycles so valid events are not skipped or old events reprocessed after too short a window.

### 9.4. When Broker Fault Tolerance Is Needed

For critical workloads, consider **quorum queues** for the appropriate groups and deploy on a cluster with enough replicas to meet fault-tolerance goals. Example declaring a new queue with Java Client:

```java
channel.queueDeclare(
        "lab.billing.order-created.quorum",
        true, false, false,
        java.util.Map.of("x-queue-type", "quorum"));
```

You cannot convert an existing classic queue to quorum simply by re-declaring the same name with `x-queue-type=quorum`; you need a new queue and a migration plan. Even with quorum queues, producers need publisher confirms, consumers need acknowledgements, and applications still need idempotency.

## 10. Load Limits: Independent Queues Also Have Costs

Splitting queues prevents a slow group from **stealing deliveries** from other groups. However, when one event routes to multiple queues, the broker must manage logical copies in each queue. For example, 1,000 events/sec entering 5 queues generates **total queue ingress around 5,000 enqueues/sec**, even though the producer only publishes 1,000 events/sec (do not assume disk usage always grows exactly 5x, as storage mechanisms differ).

| Risk | Symptom | Mitigation |
|---|---|---|
| Notification down for hours | Notification queue grows `messages_ready` | Monitor queue depth, scale consumers when appropriate, set alerts |
| One group has too many workers | DB/mail provider overloaded even as queue drains fast | Cap concurrency, prefetch, and throughput |
| Overly broad binding | Consumer receives unsupported events | Narrow bindings, versioning, validation |
| All queues sharing an overloaded broker | RAM/disk alarms impact other connections/groups | Capacity planning, resource monitoring, backpressure, and infrastructure partitioning if needed |
| TTL/max-length too small | Messages expire/drop before the group can process them | Size retention for worst-case backlog, DLX, and business policy |
| Continuous redelivery | Queue stalls, burns CPU and network | Delayed retry, appropriate delivery limit, DLQ, error classification |

**Queue-level independence does not equal absolute resource isolation**: queues on the same node/cluster still share CPU, RAM, disk, network, and broker limits. One slow consumer group building a massive backlog can impact other groups via resource alarms; monitor and bound total load.

Do not arbitrarily impose `x-max-length` or TTL just to "stop queues from filling up" if business rules require zero event loss. Once limits are reached, overflow/TTL can drop or dead-letter messages depending on settings. Define data policies intentionally.

## 11. Naming Conventions, Permissions, and Topology Ownership

### 11.1. Name by Consumer Group, Not by Pod/Instance

A manageable convention:

```text
Exchange: lab.topology.events
Queue:    lab.<consumer-group>.<event-family>

lab.billing.order-created
lab.notification.order-events
lab.analytics.commerce-events
```

**Do not** name queues `lab.billing.pod-1`, `lab.billing.pod-2` so each pod gets a copy, unless the business requires **every pod to genuinely process the same event independently**. With autoscaling, a queue-per-pod design also leaves behind orphan queues and stranded backlogs once pods terminate.

### 11.2. Manage Topology as System Configuration

Before going to production, clarify who creates/modifies:

- Exchanges and parameters like `type`, `durable`, alternate exchange.
- Queues and parameters like `x-queue-type`, DLX, TTL, max length.
- Each consumer group's bindings.
- Policies for retry/dead-letter/quorum/limits.
- Permissions on vhosts, exchanges, queues, and routing patterns where needed.

A dedicated topology deployment component or consistent declarations across services helps avoid conflicts. If the same queue is declared by another app with non-equivalent attributes, RabbitMQ can close the channel with `PRECONDITION_FAILED`. **Do not delete a queue holding messages just to "make declarations run cleanly again".**

### 11.3. Least-Privilege Permissions

For AMQP 0-9-1, RabbitMQ authorizes by vhost and `configure`/`write`/`read` permissions. A practical permission layout:

| Role | Primary permissions | Should not grant by default |
|---|---|---|
| Order Publisher | Publish to allowed exchange and allowed routing patterns | Full permission to delete all queues |
| Billing Consumer | Read Billing queue, additional ops if needed | Read Notification/Analytics queues |
| Notification Consumer | Read Notification queue | Delete Billing queue, administer broker |
| Topology management component | Declare/bind authorized resources only | Remote `guest` account or unnecessary cluster-wide permissions |

For **topic exchanges**, RabbitMQ offers **topic permissions** to further restrict routing keys per user when appropriate. Never leave default credentials in source code; use TLS over untrusted networks and manage secrets per service.

## 12. Safe Procedures for Expanding or Changing Topology

### 12.1. Adding a New Consumer Group

Recommended order:

1. Define the event requirements and schema/version supported by the new group.
2. Create the queue, binding, and related DLQ/policies per infrastructure workflow.
3. Verify permissions, queue type, binding state, and load capacity.
4. Start the new consumer group; verify with a test event carrying an `eventId`.
5. Only then enable any new publishers or event streams needed by that group.
6. If historical data is required, run a backfill from an appropriate source with checkpoints and deduplication.

If the system was already publishing continuously before step 2 finished, past events **will not automatically enter the new queue**. This is why migrations require a snapshot/backfill plan.

### 12.2. Moving the Same Group from One Queue to Another

When changing queue type, policy, or queue name:

- Create the new queue and matching bindings/consumers.
- Determine when to switch publishers/bindings or run parallel phases.
- Monitor the old queue's backlog until drained or use a verified message-transfer process.
- Deduplicate if an event can appear in both old and new queues.
- Verify rollback, retry/DLQ, and event ID boundaries before deleting the old queue.

**No `queueDeclare` command or DQT change automatically moves messages from an old queue to a new queue.**

### 12.3. Changing Routing Keys/Schemas

When a publisher moves from `commerce.order.created.v1` to `commerce.order.created.v2`:

- Billing's exact V1 binding **will not receive V2**.
- Notification's `commerce.order.*.v1` binding **will not receive V2**.
- Analytics's `commerce.#` binding **can receive V2** even if the consumer does not yet understand V2.

To prevent messages from landing in queues unable to handle them, deploy V2-capable consumers first, or create a separate V2 queue/binding. Also test **V2 consumers reading older V1 messages** if the same queue holds a V1 backlog. Ensure body format and metadata like `contentType`, `schemaVersion`, and `messageId` align with the routing key.

## 13. Topology Test Matrix

| Test | Action | Expected result |
|---|---|---|
| One event for three groups | Publish `commerce.order.created.v1` once | All three matching queues receive one logical copy |
| Notification stops processing | Stop only Notification listener, keep publishing | Notification backlog grows; Billing/Analytics keep processing |
| Billing scales to three instances | Three consumers all read `lab.billing.order-created` | Instances share deliveries; not every instance gets every event |
| Unmatched routing key | Publish `warehouse.stock.low.v1` | Enters none of the three sample queues; unroutable handling triggers if enabled |
| Missing one binding | Delete Billing binding in isolated lab | Billing misses new events while the other two queues receive; `mandatory` alone does not catch missing Billing |
| Two bindings match same queue | Add exact binding for Notification alongside wildcard | One publish does not duplicate messages due to two bindings to the same queue |
| Consumer finishes then loses ACK | Simulate disconnect after business commit | May redeliver; idempotency blocks duplicate side effects |
| New queue added after events | Publish first, then create queue/binding | New queue does not automatically receive previously published history |
| Schema V2 | Publish `commerce.order.created.v2` | Analytics can receive; other groups do not per bindings |
| Backlog exceeds threshold | Slow down consumer / set queue limit in lab | Observe ready/unacked, alerts, TTL/overflow per config |

Each test should record **event ID, routing key, expected destination queue count, ACK count, and business processing status**. Do not rely solely on queue depth at a single instant: when consumers are running, messages may be picked up and ACKed immediately so `messages_ready=0` is normal.

## 14. Self-Check Questions

**Q1.** Billing and Notification both read queue `orders.events`. Why do some events reach only one service?

**Answer:** The two services are competing consumers on a single queue; each delivery is normally given to one consumer, not duplicated per service group.

**Q2.** To make both Billing and Notification process every `order.created.v1`, is a fanout exchange mandatory?

**Answer:** No. You can use a topic/direct exchange with **two separate queues** and bindings matching the same routing key. Fanout fits when all bound groups truly need every message sent to the exchange.

**Q3.** Should you create one queue per Billing instance to increase throughput?

**Answer:** Usually no. Multiple instances of the same group should consume from **one group queue** to share load. A separate queue per instance easily causes duplicate event processing across all instances.

**Q4.** If Billing ACKs an event, does Notification lose its copy of the event?

**Answer:** No. ACK applies to that delivery/queue; the Notification queue is independent.

**Q5.** A publisher receives a confirm and no `basic.return`. Does that prove all three groups got the message?

**Answer:** No. As long as the message is routed to at least one queue, `mandatory` does not report that Billing's queue is missing a binding. You must inspect topology and individual queues/consumers.

**Q6.** Will a Fraud Service creating a new queue today automatically receive all Order events from last month?

**Answer:** No. You need a backfill or a history/stream system supporting replay.

**Q7.** Notification consumer receives the same `eventId` twice due to disconnecting before ACK. Did RabbitMQ create two copies because queues were split?

**Answer:** Not necessarily. This can be a redelivery from the same queue; a per-group idempotency mechanism is needed.

**Q8.** Why can a `commerce.#` binding be dangerous when publishers add schema V2?

**Answer:** The consumer starts receiving V2 events before its code supports them; versions, data contracts, and upgrade plans must be coordinated.

## 15. Summary

To ensure **every service receives all the events it subscribes to**, use **one independent queue per consumer group** and bind that queue to the appropriate exchange. One topic exchange can distribute a **single publish** to multiple queues; each group has its own backlog, consumers, acknowledgements, and error policies. Conversely, multiple consumers on the same queue **share processing**, rather than each receiving its own copy.

In real RabbitMQ systems, splitting queues provides **routing and responsibility separation**, not exactly-once delivery or historical replay. Combine topology management, publisher confirms/returns, consumer acknowledgements, retry/dead-lettering, idempotency, schema versioning, quorum queues when needed, load limits, permissions, and broker/cluster monitoring so data reaches the right groups and is processed reliably.
