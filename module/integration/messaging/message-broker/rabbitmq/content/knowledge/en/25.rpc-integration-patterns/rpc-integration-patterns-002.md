# Publish-subscribe for events with multiple interested parties

In an e-commerce platform, when an order is created, multiple systems want to know about that event: the notification service sends emails, analytics updates reports, audit records trails, and fulfillment prepares to process the order. If the order service calls each service directly over HTTP, it must know the list of recipients, manage each party's errors and timeouts, and change source code whenever a new subscriber appears.

**Publish-subscribe (pub/sub)** solves this by having the producer **publish an event to an exchange**, while RabbitMQ distributes the event to **multiple queues** based on bindings. Each business group owns its own queue and processes its copy of the message independently; the producer does not need to know how many consumers each group has. This pattern differs from **request-reply/RPC**, where one party sends a request and expects a response for a specific call.

This lesson belongs to the **RPC and integration patterns** chapter of the RabbitMQ module. We will design exchanges, queues, bindings, and routing with Java/Spring AMQP, then discuss ACKs, publisher confirms, retries, DLQs, quorum queues, load limiting, and operations to avoid confusing pub/sub with unguaranteed broadcasting.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish pub/sub from competing-consumer work queues and from RPC request-reply.
2. Explain why each subscriber group needs an **independent queue**, while instances in the same group usually read from **one shared queue**.
3. Choose the appropriate `fanout`, `direct`, or `topic` exchange; explain routing keys and binding keys (`*`, `#`).
4. Build a Spring Boot topology with multiple subscribers receiving an event according to different rules.
5. Configure a producer with message IDs, publisher confirms, and mandatory returns; distinguish **accepted by the broker** from **processed by business logic**.
6. Design each subscriber with its own ACK/retry/DLQ and idempotency, preventing one party's failure from breaking another's logic.
7. Choose between durable queues and ephemeral/anonymous queues, accounting for subscription timing and backlog retention.
8. Diagnose scenarios such as subscribers not receiving messages, duplicates, misconfigured bindings, slow consumers, and growing backlogs.

## 2. The essence: one publish, multiple queues, multiple processing flows

Suppose the producer publishes the event `orders.created.v1`. Three groups need to receive it: Notification, Analytics, and Audit. A fourth group, Fulfillment, only cares about `orders.paid.v1`.

```mermaid
flowchart TB
    P["Order service: Publisher"] -->|"orders.created.v1"| E["Topic exchange: commerce.events"]
    E -->|"orders.created.*"| N["commerce.notifications.q"]
    E -->|"orders.#"| A["commerce.analytics.q"]
    E -->|"#"| U["commerce.audit.q"]
    E -.->|"orders.paid.* (does not match this event)"| F["commerce.fulfillment.q"]
    N --> N1["Notification consumer"]
    A --> A1["Analytics consumer"]
    U --> U1["Audit consumer"]
    F --> F1["Fulfillment consumer"]
```

An exchange is a **routing point**, not a shared backlog queue that every subscriber reads in turn. When an event matches three bindings to three queues, RabbitMQ places **one copy into each queue**. The queues have independent Ready/Unacked states, consumers, latencies, and error-handling policies.

| Component | Role | Example |
|---|---|---|
| Publisher | Creates the event and sends it to the exchange | Order service publishes `orders.created.v1` |
| Exchange | Routes to queues matching bindings | `commerce.events` of type `topic` |
| Routing key | Classifies the event by topic | `orders.created.v1` |
| Binding key | Rule specifying what a subscriber wants to receive | `orders.created.*` or `orders.#` |
| Queue | Dedicated backlog for one interested group | `commerce.notifications.q` |
| Consumer | Worker processing each delivery from the queue | Notification instance #1, #2... |

**Keep in mind:** The same queue can have multiple bindings that match a message, but RabbitMQ does not store the message twice in **the same queue** because of that. Conversely, if two different queues match the same event, each queue receives a copy.

## 3. How pub/sub, competing consumers, and RPC differ

| Model | Routing | Who receives? | When to use |
|---|---|---|---|
| **Publish-subscribe** | One exchange → multiple queues | Each business group has its own queue and can receive the same event | `OrderCreated` for Email, Analytics, Audit |
| **Competing consumers / work queue** | One queue → multiple consumers | Normally each delivery is processed by **one** consumer in the group | Multiple workers sharing email-sending tasks |
| **Request-reply / RPC** | Request to server; reply via reply queue or direct reply-to | Client waits for a result correlated with the request | Querying credit limit status or getting an immediate quote |

For example, if two `notification-service` instances both consume `commerce.notifications.q`, they **share the workload** rather than each instance receiving every event. Meanwhile, `analytics-service` consumes a different queue, so it still receives a copy of events sent to Notification.

Do not interpret pub/sub as "each `@RabbitListener` automatically gets its own copy" if two listeners point to the same queue. For business fan-out, **multiple bound queues are required**.

### Pub/sub is an event, not a command for a specific recipient

An event should express **something that happened**, such as `OrderCreated` or `PaymentSettled`; subscribers decide how to react on their own. In contrast, `SendWelcomeEmail` is a command with a clear processing responsibility, usually suited for a work queue. An event producer should not wait for business ACKs from every subscriber inside the initial HTTP request, because that reintroduces synchronous coupling.

A **Correlation ID** or trace ID in headers is useful for tracing an event's journey, but they **do not** turn pub/sub into RPC. A `replyTo` property is only meaningful when the application deliberately builds request-reply.

## 4. Choosing an exchange type for pub/sub

RabbitMQ routes based on exchange type and bindings. Three types are especially useful:

| Exchange | Rule | Best suited when | Notes |
|---|---|---|---|
| `fanout` | Sends to every bound queue; **ignores routing key** | Broadcasting logs/config/events to all subscribers | Subscribers cannot filter events via binding keys |
| `direct` | Routing key **exactly equals** binding key | A few fixed event types, each key can bind multiple queues | Still supports pub/sub if multiple queues bind the same key |
| `topic` | Matches routing keys with `.`-separated words | Many event types, subscribers select by pattern | Design event names and wildcards carefully |

**Topic patterns:**

- `*` matches **exactly one** segment of the routing key.
- `#` matches **zero or more** segments.
- `orders.created.*` matches `orders.created.v1` but **does not** match `orders.created` or `orders.created.eu.v1`.
- `orders.#` matches `orders`, `orders.created.v1`, `orders.paid.v1`, but does not match `inventory.low.v1`.
- `#` can match every routing key.

### Sample routing table

| Event routing key | Notification: `orders.created.*` | Analytics: `orders.#` | Fulfillment: `orders.paid.*` | Audit: `#` |
|---|---|---|---|---|
| `orders.created.v1` | Yes | Yes | No | Yes |
| `orders.paid.v1` | No | Yes | Yes | Yes |
| `orders.cancelled.v1` | No | Yes | No | Yes |
| `inventory.low.v1` | No | No | No | Yes |

**A common misconception:** `fanout` does not require publishing multiple times. The producer calls `basicPublish` or `RabbitTemplate.send` **once**, and the exchange can route to multiple queues. With `topic`, the result is similar, except it only reaches queues with matching patterns.

## 5. Minimal example with a fanout exchange

If two systems, Search Index and Audit, need **every** event published within a domain, fanout is the simplest option:

```text
                      +--> Queue search.indexing --> Search indexer
Event producer --> fanout exchange
                      +--> Queue audit.events  --> Audit processor
```

Java RabbitMQ client:

```java
try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {
    channel.exchangeDeclare("demo.broadcast", "fanout", true);

    channel.queueDeclare("demo.search.indexing", true, false, false, null);
    channel.queueDeclare("demo.audit.events", true, false, false, null);

    channel.queueBind("demo.search.indexing", "demo.broadcast", "");
    channel.queueBind("demo.audit.events", "demo.broadcast", "");

    byte[] body = "order-created:O-1001".getBytes(StandardCharsets.UTF_8);
    channel.basicPublish(
            "demo.broadcast",
            "ignored.by.fanout",
            MessageProperties.PERSISTENT_TEXT_PLAIN,
            body);
}
```

The snippet assumes `Connection`, `Channel`, `MessageProperties`, and `StandardCharsets` are imported and `ConnectionFactory factory` points to the broker; the block above uses the **Java AMQP 0-9-1 Client**, which differs from the full Spring Boot example later. Both queues receive a copy even though the routing key is set to `ignored.by.fanout`.

**Limitation of this minimal example:** `PERSISTENT_TEXT_PLAIN` and durable queues only configure storage properties; to know the broker accepted the publish, you must enable publisher confirms. If no queue/binding exists at publish time, messages cannot be stored for replay to future subscribers.

## 6. Durable queues or temporary queues?

Pub/sub has two very different needs:

| Requirement | Usually appropriate queue type | What happens when the subscriber is offline? |
|---|---|---|
| Business consumer must process **every event since subscribing** | Named durable queue; persistent messages; confirms | Backlog can be retained in the queue while no consumer is attached, subject to broker/policies |
| Live monitoring only cares about events **while connected** | Exclusive, auto-delete, non-durable queue with generated name | Queue is deleted when the owning subscriber/context ends; no history retained |

An example temporary queue with the Java client:

```java
String temporaryQueue = channel.queueDeclare().getQueue();
channel.queueBind(temporaryQueue, "demo.broadcast", "");
// Each monitoring instance creates its own queue.
// When the connection owning the exclusive queue closes, that queue is deleted.
```

In Spring AMQP, `AnonymousQueue` can be used to create a randomly named, non-durable/exclusive/auto-delete queue. However, for Email, Billing, or Audit that must guarantee processing after restarts, use **stably named** queues provisioned before publishing.

**Two important limitations:**

1. A durable queue **cannot retain events published before the queue/binding existed**. Standard RabbitMQ queues do not automatically replay history from an exchange.
2. Durable queue + persistent message still require publisher confirms, appropriate replicas, proper ACKs, and checks on TTL/queue-length policies to improve reliability; there is no absolute guarantee if configuration or infrastructure is inadequate.

If a new subscriber needs to read months of history, consider an event log/stream, events persisted in a database, or a backfill process; a standard pub/sub queue only holds messages **that were routed to that queue** and remain under retention/policy limits.

## 7. Spring Boot hands-on: four different subscribers

We build an example with **Spring Boot 3.5 + Java 17+**, using Spring AMQP with AMQP 0-9-1. With Spring Boot 3.5, the dependency is `spring-boot-starter-amqp`; with Spring Boot 4.x, use `spring-boot-starter-rabbitmq` for RabbitMQ AMQP 0-9-1. Do not mistakenly use AMQP 1.0 starters when implementing this example.

### 7.1. Running RabbitMQ

```bash
docker run -d --name rabbitmq-pubsub-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Local connections use AMQP port `5672` and Management UI `http://localhost:15672`; the `guest/guest` account is only for loopback labs. If a broker is already running on the same port, use that instance or change the port mapping. Do not run queue deletion operations from the lab on a production broker.

### 7.2. Maven and application.yml

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Other dependencies are managed by the Spring Boot BOM. Configuration:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

- `publisher-confirm-type: correlated` enables publisher confirms with `CorrelationData` to know whether the broker ACKed/NACKed the publish.
- `publisher-returns: true` and `mandatory: true` allow the producer to be notified when a message cannot be routed **to any queue**.
- Spring AMQP's `acknowledge-mode: auto` means the container ACKs **after the listener succeeds**; do not confuse it with the Java client's broker `autoAck=true`.
- `default-requeue-rejected: false` prevents errors from being requeued infinitely right away; when the queue has a valid DLX, the broker moves rejected messages to the DLQ.

Outside local environments, use dedicated accounts, proper vhosts, TLS, and secrets; never commit credentials.

## 8. Declaring the topic exchange, four queues, and separate DLQs

Create `CommerceEventTopology.java`:

```java
package example.pubsub;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CommerceEventTopology {
    public static final String EVENTS = "commerce.events";
    public static final String DLX = "commerce.events.dlx";

    public static final String NOTIFICATIONS = "commerce.notifications.q";
    public static final String ANALYTICS = "commerce.analytics.q";
    public static final String FULFILLMENT = "commerce.fulfillment.q";
    public static final String AUDIT = "commerce.audit.q";

    @Bean
    Declarables commerceDeclarables() {
        TopicExchange events = new TopicExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        Queue notifyQ = QueueBuilder.durable(NOTIFICATIONS)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("notifications.failed")
                .build();
        Queue analyticsQ = QueueBuilder.durable(ANALYTICS)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("analytics.failed")
                .build();
        Queue fulfillmentQ = QueueBuilder.durable(FULFILLMENT)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("fulfillment.failed")
                .build();
        Queue auditQ = QueueBuilder.durable(AUDIT)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("audit.failed")
                .build();

        Queue notifyDlq = QueueBuilder
                .durable("commerce.notifications.dlq").build();
        Queue analyticsDlq = QueueBuilder
                .durable("commerce.analytics.dlq").build();
        Queue fulfillmentDlq = QueueBuilder
                .durable("commerce.fulfillment.dlq").build();
        Queue auditDlq = QueueBuilder
                .durable("commerce.audit.dlq").build();

        return new Declarables(
                events, dead,
                notifyQ, analyticsQ, fulfillmentQ, auditQ,
                notifyDlq, analyticsDlq, fulfillmentDlq, auditDlq,

                BindingBuilder.bind(notifyQ).to(events)
                        .with("orders.created.*"),
                BindingBuilder.bind(analyticsQ).to(events)
                        .with("orders.#"),
                BindingBuilder.bind(fulfillmentQ).to(events)
                        .with("orders.paid.*"),
                BindingBuilder.bind(auditQ).to(events)
                        .with("#"),

                BindingBuilder.bind(notifyDlq).to(dead)
                        .with("notifications.failed"),
                BindingBuilder.bind(analyticsDlq).to(dead)
                        .with("analytics.failed"),
                BindingBuilder.bind(fulfillmentDlq).to(dead)
                        .with("fulfillment.failed"),
                BindingBuilder.bind(auditDlq).to(dead)
                        .with("audit.failed")
        );
    }
}
```

**Why create a queue and binding for each group?** The Analytics subscriber receives `orders.#` events, whereas Notification only selects created events. If Analytics processes slowly, the backlog builds up in `commerce.analytics.q` without causing messages already routed to the Notification queue to disappear. However, both still share the same broker and physical resources, so a very large backlog can trigger memory/disk alarms and affect the entire cluster.

**Note:** To make the example runnable immediately, DLX is set via x-arguments in code. In production, RabbitMQ recommends using **policies** for DLX/TTL and maintaining clear topology ownership; hard-coded x-arguments are difficult to change on an existing queue without triggering inequivalent declaration errors.

### When two features in the same domain need the same event

If you add a Fraud Detector for `orders.paid.*`, create a new queue `commerce.fraud.q` and bind it with the same `orders.paid.*` pattern. Both Fraud and Fulfillment receive the event without changing the producer; you only deploy the new subscriber's topology.

However, if Fraud and Fulfillment share **the same queue** `commerce.fulfillment.q`, they are no longer two independent subscribers: the broker will split deliveries between consumers on that queue.

## 9. Producer knows only the event, not the subscribers

Create `CommerceEventPublisher.java`. The example sends text messages so it runs with the default converter, while still setting `messageId` so consumers can implement idempotency.

```java
package example.pubsub;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CommerceEventPublisher {
    private final RabbitTemplate template;

    public CommerceEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String publish(String eventRoutingKey, String payload) {
        String eventId = UUID.randomUUID().toString();

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        props.setContentEncoding("UTF-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader("eventType", eventRoutingKey);

        Message event = new Message(
                payload.getBytes(StandardCharsets.UTF_8), props);

        template.send(
                CommerceEventTopology.EVENTS,
                eventRoutingKey,
                event,
                new CorrelationData(eventId));

        // The send call only completes the client's send operation;
        // broker confirmation arrives asynchronously via ConfirmCallback.
        return eventId;
    }
}
```

An `orders.created.v1` event typically includes business fields: `eventId`, `occurredAt`, `orderId`, `customerId`, `schemaVersion`. To preserve compatibility, production systems should use a standardized JSON/Avro/Protobuf envelope and manage schema evolution. In this text example, the event ID is stored in message properties and the payload is an easily observable string.

**An event is a fact that has happened:** the publisher should emit events after the business transaction is secured. If you need to update a database and publish together, consider a **transactional outbox**: write the state and outbox record in the same DB transaction, then have a worker publish to RabbitMQ with publisher confirms. If the DB commit succeeds and the publish is lost, the outbox allows resending; subscribers must be idempotent because retries can produce duplicates.

## 10. Consumer: one queue per business group

Create `CommerceSubscribers.java`:

```java
package example.pubsub;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CommerceSubscribers {
    private String body(Message message) {
        return new String(message.getBody(), StandardCharsets.UTF_8);
    }

    private void trace(String subscriber, Message message) {
        System.out.printf(
                "[%s] messageId=%s routingKey=%s payload=%s%n",
                subscriber,
                message.getMessageProperties().getMessageId(),
                message.getMessageProperties().getReceivedRoutingKey(),
                body(message));
    }

    @RabbitListener(
            id = "notifications-events",
            queues = CommerceEventTopology.NOTIFICATIONS)
    public void sendNotification(Message event) {
        trace("NOTIFICATIONS", event);
        if (body(event).startsWith("FAIL_NOTIFICATION:")) {
            throw new IllegalArgumentException("Invalid notification data");
        }
        // Production: idempotent email/SMS send, persist delivery outcome.
    }

    @RabbitListener(
            id = "analytics-events",
            queues = CommerceEventTopology.ANALYTICS)
    public void updateAnalytics(Message event) {
        trace("ANALYTICS", event);
        // Production: update projection, deduplicate eventId.
    }

    @RabbitListener(
            id = "fulfillment-events",
            queues = CommerceEventTopology.FULFILLMENT)
    public void scheduleFulfillment(Message event) {
        trace("FULFILLMENT", event);
        // Production: guard fulfillment state with transaction/version.
    }

    @RabbitListener(
            id = "audit-events",
            queues = CommerceEventTopology.AUDIT)
    public void writeAudit(Message event) {
        trace("AUDIT", event);
        // Production: durably persist audit record with deduplication key.
    }
}
```

**ACK behavior:** under `AcknowledgeMode.AUTO`, the container ACKs after the handler returns normally. When Notification throws an exception, due to `default-requeue-rejected=false`, the container rejects/NACKs with `requeue=false`; `commerce.notifications.q` has a DLX, so the message moves to `commerce.notifications.dlq`. The exact same event can still be processed and ACKed normally by Analytics and Audit; ACKs on those queues **do not depend on Notification's ACK**.

**However, note the limitation:** `FAIL_NOTIFICATION:...` simulates a permanent error, so it goes straight to the DLQ. For transient errors like email service timeouts, attach bounded retries with backoff before sending to the DLQ. Do not use infinite requeue, as a poison message can trap the queue in a hot loop.

## 11. `RabbitTemplate` publisher confirms and returns

When an exchange receives an event, we need to know at minimum whether the broker accepted the publish and routed it to **any queue**.

In the lab profile, attach callbacks and send test events using `ApplicationRunner`:

```java
package example.pubsub;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("pubsub-lab")
public class PubSubLabSender implements ApplicationRunner {
    private final RabbitTemplate template;
    private final CommerceEventPublisher publisher;

    public PubSubLabSender(
            RabbitTemplate template, CommerceEventPublisher publisher) {
        this.template = template;
        this.publisher = publisher;
    }

    @Override
    public void run(ApplicationArguments args) {
        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null ? "(none)" : correlation.getId();
            System.out.printf(
                    "[CONFIRM] eventId=%s ack=%s cause=%s%n", id, ack, cause);
        });

        template.setReturnsCallback(returned -> {
            System.err.printf(
                    "[UNROUTABLE] exchange=%s key=%s code=%d reason=%s%n",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode(),
                    returned.getReplyText());
        });

        publisher.publish("orders.created.v1", "order=O-1001");
        publisher.publish(
                "orders.created.v1", "FAIL_NOTIFICATION:order=O-1002");
        publisher.publish("orders.paid.v1", "order=O-1001");
        publisher.publish("inventory.low.v1", "sku=SKU-7");
    }
}
```

This is a simple way to attach callbacks to **a single RabbitTemplate** in a lab. In a production application, configure callbacks centrally and let only one component be responsible for setting callbacks on a shared template; avoid multiple places calling `setConfirmCallback` and overwriting each other. A dedicated Correlation ID per event maps confirms back to outbox records or send attempts.

### Confirm ACK does not mean every subscriber has finished processing

Distinguish three levels of success:

| Level | Observation mechanism | What can be concluded? |
|---|---|---|
| Java publish call returns | `RabbitTemplate.send(...)` does not throw an exception | Client sent/queued the publish per client rules; **not enough** to assert the broker confirmed |
| Broker confirm ACK | Publisher confirm | Broker took responsibility for the publish per destination queue semantics; **does not** mean consumers finished processing |
| Consumer succeeds | Consumer ACK and business metrics | One queue completed a delivery; **does not** imply all other subscribers finished |

A message **that routes to no queues** can still receive a publisher confirm ACK because the exchange finished routing evaluation. When `mandatory=true`, the broker sends `basic.return` for unroutable messages, unless special mechanisms like an alternate exchange change the outcome. Returns are sent before the corresponding confirm under AMQP 0-9-1 semantics.

**Critical limitation:** if an event routes to Analytics, while Notification's binding is missing, the publisher can still receive a confirm ACK and **no mandatory return** — because at least one queue received it. Topology/contract verification and per-subscriber monitoring are mandatory; `mandatory` does not prove **all expected subscribers** are connected.

If the business needs to know each party has completed, design **per-subscriber processing state**, callback events, or a progress table by event ID; do not turn publisher confirms into cross-service business ACKs.

## 12. Expected results when running the lab

Run the application with the `pubsub-lab` profile once the broker and topology are ready. Spring AMQP's `RabbitAdmin` declares the `Declarables` when the connection opens if the account has sufficient permissions and auto-declaration is enabled.

| Publish | Receiving queues | Copies routed |
|---|---|---:|
| `orders.created.v1` — `order=O-1001` | Notifications, Analytics, Audit | 3 |
| `orders.created.v1` — `FAIL_NOTIFICATION:order=O-1002` | Notifications, Analytics, Audit | 3 |
| `orders.paid.v1` — `order=O-1001` | Analytics, Fulfillment, Audit | 3 |
| `inventory.low.v1` — `sku=SKU-7` | Audit | 1 |
| **Total** | | **10 deliveries across four queues** |

In the Notifications group, the failing event ends up with one copy in `commerce.notifications.dlq` (after failing processing). The copies of **that same event ID** in Analytics and Audit are still processed and ACKed normally. If a subscriber is shut down, its copy in its durable queue can remain Ready until a consumer returns, subject to TTL, length limits, queue type, and broker availability.

To inspect:

```bash
docker exec rabbitmq-pubsub-lab \
  rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

docker exec rabbitmq-pubsub-lab \
  rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Open Management at `http://localhost:15672` and inspect the topic exchange `commerce.events`, the four queues, and the four routing patterns. To observe messages staying in a queue, temporarily stop one listener before publishing; do not conclude an event was not routed simply because Ready is 0 when fast consumers drain it immediately.

## 13. Adding a new subscriber without modifying the producer

Suppose a new Fraud service needs to receive every completed payment:

1. Create a stable queue `commerce.fraud.q`.
2. Bind this queue to `commerce.events` with the pattern `orders.paid.*`.
3. Deploy the Fraud consumer to read **only its own queue**.
4. Configure dedicated retries and DLQ, schema handling, idempotency, and monitoring.
5. Verify new publishes reach the Fraud queue; arrange a backfill for **historical events** if required by the business.

Only topology and the new subscriber change; the producer continues publishing `orders.paid.v1` as before.

**What about past events?** A new queue cannot read messages that passed through the exchange **before its binding was created**. To backfill, you need an external historical event source such as an outbox/event store, a retaining stream, or the source-of-truth data system. Do not assume a durable exchange stores history automatically.

### When removing a subscriber

Deliberately unbind or delete the queue after handling/backfilling/draining the backlog appropriately. Do not delete a queue containing data just because a service temporarily stopped. Use provisioning pipelines and topology contracts instead of letting multiple applications race to declare the same queue with differing arguments.

## 14. One subscriber fails: reliability is per-queue responsibility

Suppose Analytics loses its database connection for 20 minutes:

- New events can still enter `commerce.analytics.q` as long as the queue/broker accepts writes.
- Notification, Fulfillment, and Audit can continue processing copies from their own queues.
- The Analytics queue accumulates Ready/Unacked backlog; if memory/disk/queue limits are exceeded, the broker may trigger backpressure or reject publishes, affecting the whole system.
- When Analytics recovers, it processes the backlog. If messages expired via TTL, were dropped by queue-length policies, or the queue lacked durability guarantees, you cannot assume the backlog remained intact.

### Each queue should have its own error strategy

| Subscriber | Common error | Handling approach |
|---|---|---|
| Notification | Email/SMS API timeout | Retry with backoff, DLQ after limit, idempotent send |
| Analytics | Database/Kafka sink temporarily unavailable | Cap concurrency/prefetch, delayed retry, business checkpointing |
| Fulfillment | Order missing info or invalid stock | Separate data errors from dependency errors; DLQ + alert |
| Audit | Archive write failure | Prioritize durable storage, early alerts, safe replay |

In the example, each work queue has its own DLX and dead-letter routing key; an error in Notification **does not automatically** NACK the corresponding message in Analytics. This isolates business failures, though not physical resource isolation.

### Hot retries and DLQ

If a consumer repeatedly calls `basicNack(..., requeue=true)` on permanent errors, the same message can be redelivered almost instantaneously and consume resources. In Spring AMQP, use bounded retries and `default-requeue-rejected=false` for exhausted errors; for the broker to dead-letter, the queue needs a DLX + valid binding. In production, RabbitMQ recommends managing DLX via **policies** rather than hard-coded x-arguments.

If using quorum queues, delivery limits or at-least-once dead-letter configuration can change failure-handling policies; verify against your broker version and data requirements. Retry/DLQ **do not replace** an idempotent subscriber.

## 15. Idempotency and processing order across groups

RabbitMQ can redeliver a message when a consumer loses its connection after writing to the database but before ACKing, or when a producer resends due to an unclear confirm outcome. In pub/sub, **each subscriber** can encounter duplicates at different times.

One design approach:

```text
eventId: evt-abc-102

Notification DB:
  processed_events (subscriber="notification", event_id="evt-abc-102")

Analytics DB:
  processed_events (subscriber="analytics", event_id="evt-abc-102")

Audit DB:
  processed_events (subscriber="audit", event_id="evt-abc-102")

Within each subscriber's transaction:
  if (subscriber, eventId) does not exist:
      write side effect
      mark processed
  else:
      skip duplicate side effect
  commit
  ACK current delivery
```

**Do not use delivery tag as an idempotency key**: tags are numbered per channel and change after reconnects. `messageId` or a business `eventId` must remain stable across retries.

### Non-uniform ordering across subscribers

Two events `orders.created.v1` followed by `orders.paid.v1` may be received/processed by Analytics in sequence on one queue/consumer, whereas Fulfillment does not even see the created event because its binding only selects paid. Notification also does not receive paid. **There is no global processing clock** guaranteeing all subscribers update state at the same time.

When multiple producers or consumers run in parallel, side-effect ordering is further affected by concurrency/retries; preserving order per order ID requires sequencing, versioning, partitioning/routing by aggregate, or suitable sequential processing. Global order cannot be inferred from topic exchange routing keys.

## 16. Enforcing event contracts and schema compatibility

A public event is an **integration contract** between a producer and multiple consumers. Define:

- **Event name and version**: `orders.created.v1`, `orders.created.v2`; do not change the semantics of an existing key in a way that breaks old consumers.
- **Unique, stable Event ID** for tracing, dedup, outbox, and replay.
- **Aggregate ID** such as `orderId` so consumers update the right entity.
- **Timestamp** of the event with explicit timezone; do not rely solely on receipt time as the business timestamp.
- **Payload schema**: required fields, optional fields, data types, PII content, and schema evolution policy.
- **Ownership**: which service is the source of truth, who is responsible for emitting the event, and when the event is considered valid.
- **Delivery policy**: timeouts, retries, max attempts, DLQ, retention, and processing SLA per subscriber.

Example JSON envelope for a production design:

```json
{
  "eventId": "evt-abc-102",
  "eventType": "orders.created.v1",
  "occurredAt": "2026-11-28T03:30:00Z",
  "aggregateId": "O-1001",
  "payload": {
    "orderId": "O-1001",
    "customerId": "C-82",
    "totalMinorUnits": 159900,
    "currency": "VND"
  }
}
```

In the demo code, we used a text body for simplicity; when moving to real JSON, configure compatible message converters and validation for both publisher and consumers. Do not dump all sensitive customer details into events just because multiple systems listen; apply data minimization and role-based queue access control.

## 17. Observability, load limits, and broker capacity

**One publish does not mean only one stored copy.** If an event routes to 10 queues, the broker must manage copies across 10 queues. When messages are large or a subscriber is offline for a long time, disk/IO/replication costs can surge.

For example, 500 events/second, each 4 KiB and matching 5 queues on average:

```text
Publisher input: 500 events/s
Deliveries into queues: 500 × 5 = 2,500 copies/s
Body volume entering queues (approx): 2,500 × 4 KiB
  = 10,000 KiB/s ≈ 9.77 MiB/s
```

This figure is only a logical payload estimate, **excluding** metadata, replication, disk amplification, network, retention, and consumer overhead. If each queue is a quorum queue with multiple replicas, actual resource demand is even higher.

| Metric | Monitor to detect |
|---|---|
| Publish rate into exchange | Producer rate, unusual traffic spikes |
| Queue `messages_ready` per subscriber | Subscriber lag or offline status |
| Queue `messages_unacknowledged` | Slow consumers, high prefetch, or stalled ACKs |
| Consumer count per queue | Missing consumers, insufficient instances, or bad deploy |
| Dead-letter rate / DLQ depth | Schema errors, exhausted retries, or broken dependencies |
| Publisher confirm NACK/latency | Broker or queue not accepting publishes cleanly |
| Returns/unroutable | Wrong exchange/binding or undeclared topology |
| Memory/disk alarms, connection blocked | Cluster-wide backpressure |
| End-to-end business latency | Event published on time, but subscriber completes late |

**Load-limiting design:** tune prefetch/concurrency per queue; set TTL/length policies appropriate to the data; scale workers only when downstream systems can handle it, avoiding simultaneous consumer increases that overload databases. A very slow subscriber can put pressure on the broker, so monitoring and response policies are necessary even though queues are logically independent.

## 18. Common issues

| Symptom | Possible cause | Check and fix |
|---|---|---|
| Only one of two services receives an event | Both services consume **the same queue** | Create separate queues per group and bind to exchange |
| Producer publishes successfully, no subscriber sees it | Exchange has no bindings, wrong vhost/routing key | Inspect exchange/bindings; enable mandatory returns |
| Notification doesn't receive, Analytics does | Wrong `orders.created.*` pattern or unbound queue | Check each queue's binding; mandatory won't catch a missing queue if another matches |
| Fanout ignores routing keys | Normal fanout semantics | Use topic/direct if filtering is needed |
| Topic `orders.*` misses `orders.created.v1` | `*` matches only one segment | Use `orders.#` or a more specific pattern |
| New subscriber sees no messages on deploy | Queue/binding created **after** events | Use an event store/backfill if history is required |
| Message processed by only one worker | Instances sharing a queue are competing consumers | Expected if they belong to the same business group |
| Notification error sends event to Notification DLQ | Queue has DLX, handler NACKs without requeue | Verify other queues still ACK their own copies |
| DLQ empty despite rejects | Missing DLX/binding, wrong policy/arguments | Check queue arguments, DLX, and routing key |
| Failed message loops infinitely | Unbounded `requeue=true` | Use bounded retries, backoff, and DLQ |
| Same event processed twice | Redelivery or producer retry on lost confirm | Use eventId/idempotency and outbox |
| One subscriber processes faster than another | Queues/consumers operate independently | Accept eventual consistency, monitor progress |
| One event spikes disk/network | Event routes to too many durable/quorum queues | Measure fan-out factor, shrink payload, trim subscribers |
| Spring reports `PRECONDITION_FAILED` on redeclare | Existing queue properties differ from new code | Align topology; migrate rather than deleting populated queues |
| `ACCESS_REFUSED` declaring bindings | User lacks topology permissions | Provision with dedicated account; grant proper configure/write/read |
| App runs but `@RabbitListener` receives nothing | Container not started, wrong queue name, or missing queue | Check consumer count, logs, queue/vhost, and RabbitAdmin |

## 19. Practice exercises

### Exercise A — From work queue to pub/sub

A system currently has queue `order.tasks`, and two consumers, Email and Analytics, both read from it. Why doesn't every event reach both? Design an exchange `orders.events` with two new queues and bindings so **each group receives a copy**; describe what happens when running three Email instances.

### Exercise B — Adding a topic rule

Add event `orders.refunded.v1`. Let the Risk service receive all `orders.paid.*` and `orders.refunded.*` events, but not `orders.created.*`. Propose two binding patterns and verify them against a decision table.

### Exercise C — New subscriber needs historical data

Analytics has been running since the start of the month, while Fraud is deployed today and needs all paid events from the past 30 days. Why is adding a queue/binding in RabbitMQ **not enough**? Propose a backfill strategy that avoids duplicate side effects or business ordering errors.

### Exercise D — Failure injection

Send `FAIL_NOTIFICATION:order=O-1002` via `orders.created.v1`. Observe Notification going to the DLQ while Analytics/Audit succeed. Next, stop Analytics, send more events, and measure the backlog; start Analytics back up to verify redelivery, ACK, and idempotency.

## 20. Self-check questions

1. A producer publishes once to a topic exchange, and three queues match the routing key. How many copies enter queues, and how many consumers receive them immediately?
2. Do two consumers both annotated with `@RabbitListener(queues="commerce.notifications.q")` each receive a copy of every event?
3. How does `fanout` differ from `topic` in using routing keys?
4. Does pattern `orders.*` match `orders.created.v1`? Why?
5. If a publisher receives a confirm ACK, while the Notification queue lacks a binding, is the client guaranteed to receive a mandatory return?
6. Do a durable exchange, durable queue, and persistent message automatically retain events published **before the queue was created**?
7. When the Notification handler NACKs an `OrderCreated` event, is Analytics also NACKed?
8. Why is an idempotency key needed per subscriber or scoped per subscriber identity?
9. What is the difference between a publisher confirm, a consumer acknowledgement, and a business ACK from a subscriber?
10. If 1,000 messages/second match 6 queues, roughly what is the logical enqueue rate in copies/second?
11. Why must a new Fraud group backfill from a historical store rather than re-reading the exchange?
12. When is pub/sub unsuitable, and when should RPC or a command queue be used instead?

**Suggested answers:** (1) Three copies into three queues; how many consumers process immediately depends on online consumers/prefetch, normally one consumer per delivery in each queue; (2) no, they compete; (3) fanout ignores the key, topic matches patterns; (4) no, there are three segments; (5) no, because another queue still receives it; (6) no; (7) no, ACKs are per queue independently; (8) prevents duplicate processing from redeliveries/retries; (9) respectively confirm broker acceptance of publish, consumer delivery settlement, and business completion; (10) about 6,000 copies/second; (11) exchanges do not store history; (12) when an immediate result, explicit handler, or single processing owner is needed.

## 21. Summary

- Pub/sub in RabbitMQ is implemented with **an exchange + multiple queues + bindings**; each queue corresponds to a **subscriber group** with its own backlog and ACKs.
- Two instances reading **one queue** are competing consumers; they do not both receive every message the way two separate queues do.
- `fanout` broadcasts to all queues, `topic` filters by `*`/`#` patterns, and `direct` matches exact keys while still supporting multiple queues for the same key.
- **There is no automatic replay** from an exchange for subscribers whose queues are created after events have passed. Pre-provision durable topology or use historical stores/backfill.
- Publisher confirms and mandatory returns verify publish/routing at the broker, **not** that all subscribers have processed the event.
- Design each subscriber with its own **retries, DLQ, idempotency, monitoring, load limits, and schema contract**.
- Events represent facts that occurred and allow adding interested parties without modifying the producer; do not abuse pub/sub to simulate synchronous RPC.

## References

- [RabbitMQ — Publish/Subscribe Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-three-java): fanout exchanges, bindings, and temporary queues.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): `direct`, `fanout`, `topic`, routing keys, wildcards.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete, consumers, and lifecycle.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable messages, `mandatory`, alternate exchanges, and publish failures.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer and publisher ACKs, multi-queue routing semantics.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): NACK/reject, DLX, TTL, and policies.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declarables, `RabbitAdmin`, bindings, and lifecycle.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and containers.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate` and `CorrelationData`.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): Spring Boot 3.5 AMQP 0-9-1 auto-configuration.
